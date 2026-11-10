"""Per-model specs (vocabulary, rules, vision prompt).

Each model module exposes SPEC; register new ones in _SPECS below.
"""

from .base import ModelSpec
from . import hmf as _hmf
from . import fth as _fth


_SPECS = {
    "HMF": _hmf.SPEC,
    "FTH": _fth.SPEC,
}


from ..model_names import normalize_model_name as _normalize_model_name


def get_spec(name):
    """Spec for "FTH", "fth", "FT-H" etc. None means the project names a model we don't know."""
    key = _normalize_model_name(name)
    if key is None:
        return None
    return _SPECS.get(key)


AVAILABLE_SPECS = sorted(_SPECS.keys())


__all__ = ["ModelSpec", "get_spec", "AVAILABLE_SPECS"]