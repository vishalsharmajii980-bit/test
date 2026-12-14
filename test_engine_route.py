#!/usr/bin/env python3
"""Offline-safe wiring test: does the engine's tier-1 router reach the new API path
for a get2short link, without a browser, tunnel or proxy?"""
import asyncio
import sys
import types

import g2s.engine as E


def make_job(url):
    loop = asyncio.get_event_loop()
    job = E.Job(url, lambda m: print("   LOG:", m), loop)
    job.steps = []
    job.dest = None
    return job


class FakeEngine:
    """Minimal stand-in: only the two methods the router needs."""
    async def _try_get2short_api(self, job):
        return await E.Bypasser._try_get2short_api(self, job)

    async def _finalize_or_unwrap_dest(self, job, dest, src, via):
        print("   finalize called with:", dest, "via", via)
        return False


async def main():
    job = make_job("https://get2short.com/y0aK")
    fe = FakeEngine()
    ok = await fe._try_get2short_api(job)
    print("route ok:", ok, "| job.dest:", job.dest, "| reached_final:", job.reached_final)


if __name__ == "__main__":
    asyncio.run(main())
