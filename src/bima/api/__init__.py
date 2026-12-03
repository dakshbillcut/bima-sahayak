"""HTTP surface for the laptop demo.

`router.dispatch` is the testable core: it takes a method, a path and a parsed
body and returns `(status, dict)`. `prototype/app.py` is the thin socket layer
around it.
"""
from .router import API_VERSION, ROUTES, dispatch

__all__ = ["API_VERSION", "ROUTES", "dispatch"]
