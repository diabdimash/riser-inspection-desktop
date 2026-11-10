"""Inspector initials -> full name, from inspectors.json.

Loaded on first use and cached. Inactive inspectors stay in the file so old
signatures still resolve; list_active() skips them, lookup() doesn't.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional, NamedTuple

logger = logging.getLogger(__name__)

_REGISTRY_PATH = Path(__file__).parent / "inspectors.json"

_cache: Optional[dict] = None


class Inspector(NamedTuple):
    """Initials, full name and active flag."""
    initials: str
    name: str
    active: bool


def _load() -> dict:
    """Read inspectors.json. Keys starting with _ are comments and get skipped."""
    if not _REGISTRY_PATH.exists():
        logger.warning(
            "Inspector registry not found at %s — proceeding with empty "
            "registry. Signatures will not resolve to names.",
            _REGISTRY_PATH,
        )
        return {}
    try:
        with _REGISTRY_PATH.open("r", encoding="utf-8") as f:
            raw = json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        logger.error(
            "Failed to load inspector registry from %s: %s — proceeding "
            "with empty registry.",
            _REGISTRY_PATH, e,
        )
        return {}

    cleaned = {}
    for k, v in raw.items():
        if k.startswith("_"):
            continue
        if not isinstance(v, dict) or "name" not in v:
            logger.warning(
                "Inspector registry entry %r is malformed (missing 'name' "
                "field); skipping.", k,
            )
            continue
        cleaned[k.upper()] = {
            "name": v["name"],
            "active": bool(v.get("active", True)),
        }
    return cleaned


def _registry() -> dict:
    global _cache
    if _cache is None:
        _cache = _load()
    return _cache


def reload_registry() -> None:
    """Re-read the JSON on next access, e.g. after editing it while the app runs."""
    global _cache
    _cache = None


def lookup(initials: str) -> Optional[Inspector]:
    """Case-insensitive lookup. None if unknown, the caller keeps the raw initials."""
    if not initials:
        return None
    key = initials.strip().upper()
    entry = _registry().get(key)
    if entry is None:
        return None
    return Inspector(initials=key, name=entry["name"], active=entry["active"])


def list_active() -> list[Inspector]:
    """Active inspectors, sorted by initials."""
    items = [
        Inspector(initials=k, name=v["name"], active=v["active"])
        for k, v in _registry().items()
        if v["active"]
    ]
    return sorted(items, key=lambda i: i.initials)


def list_all() -> list[Inspector]:
    """Every inspector, inactive too, sorted by initials."""
    items = [
        Inspector(initials=k, name=v["name"], active=v["active"])
        for k, v in _registry().items()
    ]
    return sorted(items, key=lambda i: i.initials)


def display_name(initials: Optional[str]) -> str:
    """Initials plus full name for display, "XY (unknown inspector)", or "(no signature)"."""
    if not initials:
        return "(no signature)"
    insp = lookup(initials)
    if insp is None:
        return f"{initials.upper()} (unknown inspector)"
    return f"{insp.initials} — {insp.name}"