"""Lets file writers drop a joint's cached status without holding AppState.

Writers call `cache_bus.invalidate(short)` right after writing; AppState
registers its own `invalidate` on startup. Registering twice is a no-op.
"""

import logging
from typing import Callable, List

logger = logging.getLogger(__name__)

_listeners: List[Callable[[str], None]] = []


def register(fn: Callable[[str], None]) -> None:
    """Add a listener (no-op if it's already there)."""
    if fn not in _listeners:
        _listeners.append(fn)


def unregister(fn: Callable[[str], None]) -> None:
    """Remove a listener if it's there."""
    try:
        _listeners.remove(fn)
    except ValueError:
        pass


def invalidate(short: str) -> None:
    """Tell every listener that `short` changed on disk. A failing listener is just logged."""
    for fn in list(_listeners):
        try:
            fn(short)
        except Exception:
            logger.exception("cache_bus listener failed for %s", short)