





"""Warning collection — pure derivation from an ``Extraction``.

A view typically wants a flat list of human-readable warning strings to
display in a banner / strip; the domain object exposes warnings at two
levels (top-level + per-finding). This module flattens them into one
list with component prefixes on the per-finding warnings.

No side effects, no state — just a transform.
"""

from typing import List

from ...notation import resolve_component
from ...models import get_spec


def get_warnings(extraction, spec=None) -> List[str]:
    """Return all warnings from ``extraction`` as a flat list of strings.

    Per-finding warnings get prefixed with the finding's component name
    (e.g. ``"PIN Body: ambiguous condition marker"``) so the user can
    tell which component a warning applies to without scrolling.

    ``spec`` controls the per-model component vocabulary. Defaults to
    HMF when not provided. Pass the project's spec so FT-H-specific
    components (none today, but room for the future) render correctly.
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