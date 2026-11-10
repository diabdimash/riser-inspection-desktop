"""Cache-invalidation bus.

A tiny decoupling layer so that the *act of writing* a joint's files
(saving an extraction, writing a Merit marker, generating sheets) can
invalidate the in-memory status/detail cache without every writer
needing a handle to the AppState singleton.

Why this exists
---------------
Before this, a write to disk and the matching ``state.invalidate(short)``
were two separate steps in the caller, so it was easy to write a file
and forget to invalidate — leaving the dashboard/rail showing stale
status until the next manual refresh. Routing writes through here makes
"write" and "invalidate" inseparable: the write functions call
``cache_bus.invalidate(short)`` themselves, and AppState registers its
own ``invalidate`` as a listener at construction time.

Usage
-----
    # AppState.__init__:
    from . import cache_bus
    cache_bus.register(self.invalidate)

    # any writer (persistence.save_extraction, status.write_merit_marker,
    # sheets.generate_joint_sheets), right after the file is written:
    from ..state import cache_bus      # adjust relative import to caller
    cache_bus.invalidate(short)

Listeners are held by identity; registering the same bound method twice
is a no-op, so re-instantiating AppState (tests) won't stack listeners.
"""

import logging
from typing import Callable, List

logger = logging.getLogger(__name__)

_listeners: List[Callable[[str], None]] = []


def register(fn: Callable[[str], None]) -> None:
    """Register a per-joint invalidation listener (idempotent)."""
    if fn not in _listeners:
        _listeners.append(fn)


def unregister(fn: Callable[[str], None]) -> None:
    """Remove a listener if present (no error if it isn't)."""
    try:
        _listeners.remove(fn)
    except ValueError:
        pass


def invalidate(short: str) -> None:
    """Notify every listener that ``short``'s on-disk state changed.

    A misbehaving listener never blocks the others or the write that
    triggered this — invalidation is best-effort by design.
    """
    for fn in list(_listeners):
        try:
            fn(short)
        except Exception:
            logger.exception("cache_bus listener failed for %s", short)