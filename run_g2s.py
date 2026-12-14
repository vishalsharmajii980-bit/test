#!/usr/bin/env python3
"""run_g2s.py — live test harness for the proxy-free get2short resolver."""
import asyncio
import sys
import time

from g2s.lite_http import solve_get2short


async def main(aliases):
    overall = []
    for a in aliases:
        print(f"\n=== {a} ===")
        t = time.monotonic()
        res = await solve_get2short(a, log=lambda m: print("   ", m))
        print(f"    ok={res.get('ok')} reason={res.get('reason')}")
        print(f"    destination={res.get('destination')}")
        print(f"    ad_hop={res.get('ad_hop')}")
        print(f"    took={time.monotonic()-t:.1f}s")
        overall.append((a, res))
        await asyncio.sleep(1.2)
    print("\n--- summary ---")
    for a, r in overall:
        print(f"{a:8s} ok={r.get('ok')!s:5s} {r.get('destination') or r.get('reason')}")


if __name__ == "__main__":
    aliases = sys.argv[1:] or ["y0aK", "TMe8", "I9kE"]
    asyncio.run(main(aliases))
