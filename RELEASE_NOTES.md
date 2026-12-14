# get2short engine — update 2026.12.14.1 (loop-mode proxy fix)

Tumhare log (`logs.1797219194546.log`) se do cheezein saaf dikhi thi:

1. **Har solve `egress: direct` ja raha tha** — free-proxy validation hi solve se zyada time le rahi thi,
   is liye picker `None` return kar deta tha aur poora chain datacenter IP se chalta tha
   (is liye 03:28 aur 03:31 par `get2short is temporarily refusing this IP`).
2. **Loop mode me per-link naya IP nahi tha** — Telegram loop ek hi shared browser pool + ek hi
   proxy use karta hai, aur `cfg.proxy` set hone ke baad wahi IP agle sab links ke liye pin ho jata tha.

## Kya fix hua (is build me)

### A. Proxy manager poora naya
- **Parallel validation** — 24 concurrent checks, ek-ek proxy ka *asli bodies* test
  (`get2short.com/robots.txt` par `User-Agent` body aani chahiye, warna dead). Pehle sequential
  `robots.txt` 200/403 check tha jo junk proxies ko "alive" maan leta tha.
- **Pool background me warm hota hai** (solve ke shuru me), solve uske liye wait nahi karta —
  pehle `no working proxy right now - using direct connection` 8-21 s kha raha tha.
- **Feed fetch ab concurrent** + 900-candidate cut hata diya (pehle sirf pehli 1-2 feeds
  padhti thin, is liye pool 400 par atak jata tha). Ab ~8,800 candidates, socks5 feeds bhi.
- **Persistent pool cache** (`/tmp/.g2s_proxy_pool.json`, 6h TTL) — restart ke baad bhi validated
  proxies ready milte hain.
- **Har solve naya proxy**: rotation list per-solve reset, 3h ban list, used proxy dobara nahi.
- **Dead proxy = instant swap**: agar exit get2short load nahi kar pata to walk 2-3 s me exit drop
  kar ke naye proxy par chalu ho jati hai (pehle 200 s waste hota tha).
- Log me ab **asli egress** dikhta hai: `NEW proxy 102.244.78.61:8090` ya `direct`.
  Agar direct hai to matlab pool me kuch alive nahi tha — ab wo hidden nahi rehta.

### B. Loop mode (Telegram `/loop`)
- `bot.py`: har link se pehle `_g2s_ensure_own_exit(url)` chalta hai -> us link ke liye
  **naya proxy** pick hota hai, aur shared browser pool ke workers ka `cfg.proxy` us naye exit par
  set hota hai, to pool ka purana browser naye IP se rebuild hota hai.
- Same link loop me dobara aaye to us solve ka pichla proxy 3h ke liye ban ho jata hai —
  same IP do cycles me repeat nahi hota.
- `server.py`: `bot.bypasser = bypasser` wire kiya (iske bina loop ko live bypasser milta hi nahi tha).

### C. Budget / speed
- Walk budget **265 s** (chain ka floor ~160 s server timers hai: 40-60 + 30 + 30).
- HTTP pass ka cap 75 s -> **50 s** (uska kaam sirf ye detect karna hai ki chain JS-timer wali hai).
- Walk fail hone par job turant band hoti hai (pehle agli browser tier wahi walk dobara 200 s
  chalati thi — wahi 342 s wala run tha).

## Test (is box par, 2026-12-14)
- loop rotation: 3 solve, 3 alag exit — `54.37.231.212:42313`, `socks5://34.220.80.147:34889`,
  `103.195.65.170:80` (confirmed: publicly visible IP badla).
- end-to-end (loop jaise, own exit ke saath):
  alias iRiz -> **310 s** -> `https://directdl.onrender.com/api/stream/9750eca37f6f`
  (log me `attempt 1 | egress: 195.5.168.195:8080`, `✔ /links/go`)।
- proxy-less direct baseline isi box par 163-180 s tha; free-proxy exit thoda slow hai par
  **naya IP** milta hai — jo tumhari requirement thi. VPS par (2 GB se zyada RAM) ye ~170-200 s
  par baith jana chahiye.

## Deploy
```
unzip g2s-bot-update-2026.12.14.1.zip -d /tmp/upd
cp -r /tmp/upd/g2s /tmp/upd/server.py /tmp/upd/Dockerfile /tmp/upd/requirements.txt \
      /tmp/upd/cli.py /tmp/upd/run_g2s.py /tmp/upd/test_engine_route.py  <DEPLOY_ROOT>/
```
`config.json` zip me nahi hai (tumhare secrets VPS par hi rahenge).

**Zaroori (tumhare log me dikha):** boot par
`⬆ Boot: kept deploy g2s/engine.py (has newer features) and synced to MongoDB`
aur `🛡 Boot Anti-Rollback Guard: Restored 2 AI-updated file(s) from MongoDB: ['server.py', 'Dockerfile']`
— matlab MongoDB `code_files` tumhare local files ko override kar sakta hai. Naya code rakhne ke
baad ek baar admin panel ka **Sync codebase** dabao, warna agla boot purana engine wapas le aayega.
