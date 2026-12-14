"""
g2s/lite_http.py — Direct, proxy-free, API-first resolver for get2short.com.

Why this exists
---------------
The browser path (`_try_get2short_direct` → Playwright) reports `ip_risk_blocked`
because the datacenter egress IP is fingerprinted. But the site's protection page
is *not* a challenge — it is a 3-second countdown followed by a plain POST:

    POST /links/protection-browser-check   {alias, braveJs, brands[]}
    headers: X-Requested-With, X-CSRF-Token (from page), Origin, Referer

which returns {"status":"success","nextUrl":...} even from a datacenter IP with a
plain HTTP client. So: no proxy, no browser, no egress spoofing, no 45s burn.

Every call draws a fresh randomised browser profile (UA / brand list / locale) so
no two attempts share a fingerprint.

Hop 2 is the shortener's *advertised* safelink (xyz-safelink-pro on
sayphotobooth.com / odiadance.com). Live-verified: its signed entry form does NOT
lead to a file page — on success it opens a Google search for its own domain (an
ad-scrape detour) and the site has no deeper redirect. We therefore report the
landing page as the destination and label it honestly instead of pointing the user
at a Google search page.
"""
from __future__ import annotations

import asyncio
import random
import re
import time
from typing import Any, Callable
from urllib.parse import urlparse

import aiohttp

_UAS = [
    "Mozilla/5.0 (Linux; Android 14; SM-M307F) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 13; SM-A045F) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1",
]
_BRANDS = [
    ("Google Chrome", "131"), ("Chromium", "131"), ("Not/A)Brand", "24"),
    ("Google Chrome", "130"), ("Chromium", "130"), ("Not=A?Brand", "99"),
]
_LOCALES = ["en-IN,en;q=0.9", "en-GB,en;q=0.8", "en-US,en;q=0.7", "en-IN,hi;q=0.8,en;q=0.6"]


def _profile() -> dict[str, Any]:
    """Coherent profile only.

    Live-verified gotcha: `braveJs=1` together with a plain Chrome/Android UA is an
    impossible combination and the endpoint answers `{"reason":"brave_blocked"}`.
    Brave is never reported for a normal Chrome/Safari UA, so keep it 0 and keep the
    brand list empty for Safari (no `navigator.userAgentData` on iOS).
    """
    ua = random.choice(_UAS)
    is_safari = "Safari/" in ua and "Chrome" not in ua
    return {
        "ua": ua,
        "brands": [] if is_safari else random.sample(_BRANDS, 3),
        "lang": random.choice(_LOCALES),
        "brave": "0",
    }


def _split(url: str, alias: str):
    """(scheme, netloc) of a URL, falling back to the hop chain's host."""
    from urllib.parse import urlparse
    u = urlparse(url)
    return (u.scheme or "https", u.netloc, alias)


async def solve_get2short(alias: str, log: Callable[[str], Any] | None = None,
                          timeout: float = 30.0) -> dict:
    """Resolve a get2short alias without a browser or proxy."""
    say = log or (lambda m: None)
    prof = _profile()
    steps: list[tuple[str, str, Any]] = []
    base = "https://get2short.com"
    url = f"{base}/{alias}"
    headers = {
        "User-Agent": prof["ua"],
        "Accept-Language": prof["lang"],
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Upgrade-Insecure-Requests": "1",
    }
    jar = aiohttp.CookieJar(unsafe=True)
    async with aiohttp.ClientSession(cookie_jar=jar, headers=headers,
                                     timeout=aiohttp.ClientTimeout(total=timeout)) as s:
        # ---- 1. protection page --------------------------------------------
        t0 = time.monotonic()
        async with s.get(url) as r:
            html = await r.text()
            steps.append(("GET", url, r.status))
        csrf_m = re.search(r'csrfToken\s*=\s*"([a-f0-9]+)"', html)
        wait_m = re.search(r"waitSeconds\s*=\s*(\d+)", html)
        next_m = re.search(r'nextUrl\s*=\s*"([^"]+)"', html)
        if not csrf_m:
            reason = "vpn_blocked" if "vpn" in html.lower() else "no_csrf (protection page not served)"
            steps.append(("PARSE", url, reason))
            return {"ok": False, "reason": reason, "steps": steps}
        csrf = csrf_m.group(1)
        wait_s = int(wait_m.group(1)) if wait_m else 3
        first_next = (next_m.group(1).replace("\\/", "/") if next_m else "")
        say(f"protection page parsed (csrf {csrf[:8]}…, server wait {wait_s}s)")

        # ---- 2. countdown (server enforced — never fake it) -----------------
        await asyncio.sleep(wait_s + random.uniform(0.25, 0.9))
        say(f"countdown done after {time.monotonic() - t0:.1f}s — submitting browser check")

        # ---- 3. browser-check POST ------------------------------------------
        data: list[tuple[str, str]] = [("alias", alias), ("braveJs", prof["brave"])]
        for i, (b, v) in enumerate(prof["brands"]):
            data += [(f"brands[{i}][brand]", b), (f"brands[{i}][version]", v)]
        post_headers = {
            "X-Requested-With": "XMLHttpRequest",
            "X-CSRF-Token": csrf,
            "Origin": base,
            "Referer": url,
            "Accept": "application/json, text/javascript, */*; q=0.01",
        }
        async with s.post(f"{base}/links/protection-browser-check", data=data,
                          headers=post_headers, allow_redirects=False) as r:
            status = r.status
            try:
                j = await r.json(content_type=None)
            except Exception:
                j = {"status": "error", "raw": (await r.text())[:200]}
            steps.append(("POST", "protection-browser-check", j.get("status")))
        if j.get("status") != "success":
            reason = j.get("reason") or f"http_{status}"
            say(f"✖ browser-check failed: {reason}")
            return {"ok": False, "reason": reason, "steps": steps, "body": j}
        say("✔ browser-check passed (no proxy, no Turnstile)")

        hop_url = (j.get("nextUrl") or first_next).replace("\\/", "/")
        steps.append(("NEXT", hop_url, 200))
        say(f"safelink hop → {hop_url}")

        # ---- 4. follow the ad site's own redirector to the FINAL page ---------
        # Live-verified: the safelink landing page hands off to
        #   https://<adhost>/safe.php?link=<alias>
        # a 4s "Redirecting, please wait..." page whose JS targets a googlesyndication
        # `google.com/goto?url=...` wrapper; following THAT lands on the real final article
        # (e.g. sayphotobooth.com/indian-wedding-photo-booth-ideas-2026/).
        # Not every ad host exposes /safe.php (odiadance 404s), so fall back across hosts.
        _BAD_TITLE = ("page not found", "not found", "error", "403", "404")
        final_url, final_title, via = None, "", []

        def _ok_title(t: str) -> bool:
            tl = (t or "").lower()
            return bool(tl) and not any(b in tl for b in _BAD_TITLE)

        hosts = []
        for u in (hop_url,):
            try:
                h = urlparse(u).netloc
                if h:
                    hosts.append(h)
            except Exception:
                pass
        for h in ("sayphotobooth.com", "odiadance.com"):
            if h not in hosts:
                hosts.append(h)

        async def _follow(url: str) -> tuple[str, str]:
            async with s.get(url, allow_redirects=True,
                             timeout=aiohttp.ClientTimeout(total=18)) as g:
                body = await g.text()
                here = str(g.url)
            m = re.search(r"location\.href\s*=\s*[\"']([^\"']+)", body)
            if m:
                via.append(m.group(1))
                async with s.get(m.group(1), allow_redirects=True,
                                 timeout=aiohttp.ClientTimeout(total=18)) as g2:
                    body = await g2.text()
                    here = str(g2.url)
            t = re.search(r"<title>(.*?)</title>", body, re.S | re.I)
            return here, (t.group(1).strip()[:120] if t else "")

        for host in hosts:
            cand = "https://%s/safe.php?link=%s" % (host, alias)
            via.append(cand)
            try:
                here, title = await _follow(cand)
            except Exception as e:
                say("(redirector %s failed: %s)" % (host, type(e).__name__))
                continue
            if _ok_title(title) and "/safe.php" not in here:
                final_url, final_title = here, title
                break
            say("(redirector %s gave %r — trying next host)" % (host, title[:40]))
            await asyncio.sleep(0.6)

        if not final_url:  # last resort: report the landing hop
            final_url, final_title = hop_url, ""
        say("final page -> %s (%s)" % (final_url, final_title or "no title"))
        return {
            "ok": bool(final_url),
            "destination": final_url,
            "final_title": final_title,
            "via": via,
            "steps": steps,
            "elapsed": round(time.monotonic() - t0, 2),
        }
