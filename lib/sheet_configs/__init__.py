






from .hmf_box import CONFIG as _HMF_BOX
from .hmf_pin import CONFIG as _HMF_PIN
from .hmf_maintube import CONFIG as _HMF_MT

from .fth_box import CONFIG as _FTH_BOX
from .fth_pin import CONFIG as _FTH_PIN
from .fth_maintube import CONFIG as _FTH_MT

AVAILABLE_MODELS = ["HMF", "FTH"]
AVAILABLE_PHOTO_TYPES = ["BOX", "PIN", "RH BOX", "RH PIN"]

_REGISTRY = {
    ("HMF", "Box"):      _HMF_BOX,
    ("HMF", "Pin"):      _HMF_PIN,
    ("HMF", "MainTube"): _HMF_MT,
    ("FTH", "Box"):      _FTH_BOX,
    ("FTH", "Pin"):      _FTH_PIN,
    ("FTH", "MainTube"): _FTH_MT,
}


from ..model_names import normalize_model_name as _normalize_model


def get_config(model, side):
    """Sheet config for (model, side), or None if not registered.

    Use get_riser_model(model).config(side) instead; this is what it reads.
    `side` must be exactly "Box", "Pin" or "MainTube".
    """
    key = _normalize_model(model)
    if key is None:
        return None
    return _REGISTRY.get((key, side))