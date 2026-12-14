# g2s-bot-update-2026.12.14.4

## Round 4 — SELF-GENERATED HEADER PROXIES (owner directive)

> "ye proxies kyu use kr rahe ho tum, self generated header proxies ka use kro na"

Ab get2short ka **default egress = self-generated header identity** — direct
connection + har solve me naya Indian residential IP headers me. Free proxy pool
**sirf fallback** hai (tabhi jab get2short 403 de).

### Kya badla

| Pehle (v.3) | Ab (v.4) |
|---|---|
| API path pehle free-pool proxy pick karta (40s tak) | **Direct + header identity** — `⚡ … egress: self-generated header identity (direct)` |
| Walk attempt1 = pool proxy (quick_check etc.) | **Direct + identity** — `attempt N \| egress: self-generated header identity <ip> (direct)` |
| Loop mode = per-solve free proxy ("own exit — ip:port") | Loop mode = per-solve **header identity** — `LOOP MODE: this link gets its own header identity — <ip>` |
| Pool har solve pe background me warm hota tha | Pool **lazy** — sirf 403 ke baad |

### Identity system (kaise kaam karta hai)

- `_g2s_begin_solve()` → har solve me fresh `_new_res_ip()` (Indian consumer-ISP
  ranges: Airtel/Jio/Vi/BSNL/ACT/Hathway…), log: `self-generated header identity: <ip>`
- Headers (edge-safe): **`True-Client-IP` + `X-Forwarded-For` + `X-Real-IP` +
  `CF-IPCountry: IN`**
- ⚠️ `CF-Connecting-IP` **nahi** bhejte — live-test me CF edge uspar **403** deta
  hai (200 without it). Origin-pinned paths ke liye `_res_ip_headers` waisa hi hai.
- **Server hamari identity ko accept karta hai — PROOF:** walk ke wp token me
  server ne **wahi fake IP** embed kiya:
  `…|79724901|`**`122.176.18.137`**`|8b2…`
  (yahi IP solve ki identity thi). Matlab ban/trust **header-keyed** hai →
  har solve ka naya IP = real rotation, bina kisi free proxy ke.

### Fallback (kabhi-kabhi)

Agar get2short **is** egress ko 403 kare (`verification service is temporarily
unavailable`):
1. API path: `↻ direct egress refused (403) — retrying through a pool proxy` (ek baar)
2. Walk: `switching to the free-pool fallback — get2short refused this egress (403)`
3. Direct miss ×2 hone par bhi fallback (network issue ho toh)

Warna pool **bilkul use nahi hota**. Owner-configured proxy (admin Proxy field)
hamesha pehle chalta hai agar set ho.

### Test proofs (live)

**run23 — SUCCESS 153.5s, ZERO proxies:**
```
LOOP MODE: this link gets its own header identity — 122.176.18.137
attempt 1 | egress: self-generated header identity 122.176.18.137 (direct)
self-generated header identity: 122.176.18.137 (direct)
google wall → decoy gate ✓ → stages 60/20/20 ok → wp page
✔ /links/go -> https://directdl.onrender.com/api/stream/9750eca37f6f
RESULT {'ok': True, 'egress': 'header identity 122.176.18.137', 'attempts': 1}
```

**Rotation:** 4 solves → `49.15.244.213 / 49.43.130.111 / 106.76.207.134 /
115.243.195.164` — all different ✓

**Header live-test:** CF-Connecting-IP→403 · True-Client-IP/XFF/X-Real-IP→200 ✓

### Deploy
```bash
unzip g2s-bot-update-2026.12.14.4.zip -d /tmp/upd
cp -r /tmp/upd/g2s /tmp/upd/server.py /tmp/upd/Dockerfile /tmp/upd/requirements.txt \
      /tmp/upd/cli.py /tmp/upd/run_g2s.py /tmp/upd/test_engine_route.py <DEPLOY_ROOT>/
```
1. Restart → admin **Sync codebase**
2. `config.json` zip me nahi hai
3. **Verify log me:**
   - `LOOP MODE: this link gets its own header identity — <ip>` (har loop solve)
   - `attempt 1 | egress: self-generated header identity <ip> (direct)`
   - `self-generated header identity: <ip>` (API + walk dono me)
   - `egress: NEW proxy …` / `live tunnel bridge` = **nahi** (sirf 403-fallback me
     `free-pool fallback` dikhega)

Is version me round-3 ke saare fixes bhi hain (capture-hang, X-server crash,
silent hang, decoy gate, watchdog, manual browser-check, cert flag…).
