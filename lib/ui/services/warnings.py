





"""Flatten an extraction's warnings into one list of strings."""

from typing import List

from ...notation import resolve_component
from ...models import get_spec


def get_warnings(extraction, spec=None) -> List[str]:
    """All warnings as strings; finding warnings get the component name in front.

    spec gives the component names and defaults to HMF.
    """
    if not extraction:
        return []
    if spec is None:
        spec = get_spec("HMF")
    warns = list(extraction.warnings or [])
    for f in (extraction.findings or []):
        if f.warnings:
            comp = spec.components.get(
                resolve_component(f.component, spec), f.component
            )
            for w in f.warnings:
                warns.append(f"{comp}: {w}")
    return warns