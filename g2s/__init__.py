"""g2s package.

IMPORTANT: do not add implicit submodule imports here. `server.py` boots this package and
imports the modules it needs explicitly; adding side-effect imports only risks circular
imports at startup.
"""
import importlib
import os
import pkgutil

__version__ = "2026.12.14.4"


def iter_modules():
    """Yield the importable submodule names (used by diagnostics/self-check)."""
    for info in pkgutil.iter_modules([os.path.dirname(__file__)]):
        yield info.name


def _embed_in_engine_if_missing(name: str) -> bool:
    """Self-heal: make `<name>` importable even when the deploy image forgot the file.

    The production roll-out shipped `g2s/engine.py` without `g2s/lite_http.py`, so every
    get2short link logged `lite_http unavailable (ModuleNotFoundError)` and fell back to the
    40-600s browser path. The solver now lives inside `engine.py`; this hook simply exposes it
    as `g2s.lite_http` for any caller that still imports the old path.
    """
    if name != "lite_http":
        return False
    try:
        from types import ModuleType

        mod = ModuleType("g2s.lite_http")
        mod.__doc__ = "Compatibility shim -> Bypasser._solve_get2short_api (embedded in engine.py)."

        async def solve_get2short(alias, log=None, timeout=60.0):  # noqa: D401
            from g2s.engine import Bypasser

            return await Bypasser._solve_get2short_api(None, alias, log=log)

        mod.solve_get2short = solve_get2short
        import sys as _sys

        _sys.modules["g2s.lite_http"] = mod
        return True
    except Exception:
        return False


def __getattr__(name):  # PEP 562
    if _embed_in_engine_if_missing(name):
        return importlib.import_module("g2s.lite_http")
    raise AttributeError(name)
