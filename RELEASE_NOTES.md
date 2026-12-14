# g2s-bot-update-2026.12.14.3

## Round 3 — production log `logs.1797239540970.log` ke 3 critical bugs

### 1. `✔ /links/go` milne ke baad bhi job FAIL (capture丢失 / lost)
**Log proof:** `04:59:33 ✔ /links/go -> …c5c874c5aba0` → `05:01:13 ✖ … did not reach /links/go`
(wahi haal 05:31 run me: ✔ 231.5s → FAIL 287.8s)

Walk ne destination **capture kar liya** tha, par uske baad `page.close()`/
`ctx.close()` ek **wedge hue browser par hang** ho gaya — result kabhi resolver
tak pahuncha hi nahi, budget+15s par cancel hua, aur job fail ho gayi.

**Fix:** cleanup me sab close `asyncio.wait_for` ke andar (page 5s / ctx 5s /
driver 6s) — capture ke baad walk ≤16s me return karta hai, destination kabhi
nahi phasta.

### 2. Boot crash-loop — headed browser bina X server ke
**Log proof:** `05:05:38` aur `05:05:44` — `BypassError: Could not start browser`
→ `Missing X server or $DISPLAY` → poora server restart → dobara crash.

**Fix:** launch fail ho aur error X/DISPLAY se ho → `headless=True` par auto
fallback + retry. Server kabhi crash-loop me nahi girega.

### 3. 28-minute silent hang (09:09 run)
**Log proof:** `09:09:17 open failed: Error` ke baad log me **kuch nahi** — walk
`page.content()` (unbounded) par wedge ho gaya; watchdog chal hi nahi paya.

**Fix:** walk ke SAARE awaits bounded ab:
`page.content()` 8s · `new_page` 15s · `evaluate` 6s · `click/count/is_visible`
4-6s · `resp.text()` 8s · `add_init_script`/headers 5s · `playwright.start()` 30s.
Koi bhi ek operation hang kare toh walk aage badhta hai ya rotate karta hai —
kabhi silent nahi.

### Plus (isi round me)
- **Stalled-transfer detect (6s):** page fully self-contained hai (inline JS,
  zero external resources) → DOM me `csrfToken` = HTML **poori aayi**. Free proxy
  pehla KB bhejkar stall kare toh 6s me hi drop (pehle 55s+ ghumta tha).
- **Manual browser-check:** page ka apna auto-POST (3s countdown → verifyBrowser)
  flaky exit par hang ho toh walk **khud** `/links/protection-browser-check`
  submit karta hai (API-path contract: braveJs=0 + brands, 10s abort) → nextUrl
  par goto. Fail ho toh ek reload (doosra connection), phir rotate.
- **Dead proxy 3h ban:** `egress_dead` reason par ab proxy pool se 3h ke liye
  ban — agla solve wahi mara proxy dobara nahi pick karega.
- **API crash → ban:** 502/conn-error wala proxy turant 3h ban.
- **API cap 50→40s** (slow egress walk ka budget na khaye).
- **`--disable-quic`:** QUIC (UDP) proxy bypass karke DOMContentLoaded rok sakta
  tha — off.

### Test log (sandbox)
- `run13.log` — SUCCESS 193s: decoy gate + stages + `✔ /links/go -> …9750eca37f6f`
- `run17.log` — diagnostic: stall page head = **asli protection page** (proxy ne
  HTML beech me chhoda) → isi se marker-gate + manual-check bane.
- `run14-19` — aaj ke free proxies Chromium-par systematically fail (aiohttp pass
  → browser timeout); rotation + watchdog + ban ne har baar **clean return**
  kiya (koi hang nahi, koi silent nahi).

### Deploy
```bash
unzip g2s-bot-update-2026.12.14.3.zip -d /tmp/upd
cp -r /tmp/upd/g2s /tmp/upd/server.py /tmp/upd/Dockerfile /tmp/upd/requirements.txt \
      /tmp/upd/cli.py /tmp/upd/run_g2s.py /tmp/upd/test_engine_route.py <DEPLOY_ROOT>/
```
1. Restart → admin me **Sync codebase**.
2. `config.json` zip me nahi hai.
3. Verify: `LOOP MODE: this link gets its own exit — <ip>`, `egress: NEW proxy <ip>`,
   `✔ /links/go -> …` ke **1-2 second baad** `✔ Destination found` (pehle yahi
   100s tak atak jaata tha), boot par `no working X display — retrying headless`
   jaisi crash kabhi nahi.

### Note — proxy quality
Aaj ke free pool me Chromium-success rate low hai (aiohttp pass par browser
timeout). Rotation/watchdog/ban isko jhelne ke liye banaye hain — har dead
proxy ab 16-30s me drop hoti hai, 200s nahi. Reliable chahiye toh admin me
**Proxy** field me ek rotating residential endpoint daalo — har solve usi se
naya exit lega (wo bhi "naye IP per solve" contract follow karega).
