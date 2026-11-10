"""One object per riser model (HMF, FT-H, ...): its spec, sheet configs and routing.

get_riser_model() refuses to build a model that's missing a part, so a
half-registered one fails right away by name. To add a model:
  1. lib/models/<name>.py with SPEC, registered in lib/models/__init__.py
  2. lib/sheet_configs/<name>_{box,pin,maintube}.py, registered in lib/sheet_configs/__init__.py
  3. lib/sheet_configs/routing/<name>.py with the six matrices, registered there too
  4. RISER_TYPE_FOR_MODEL in lib/merit/payload.py, only if it goes to Merit
"""

from __future__ import annotations

from . import models as _models
from . import sheet_configs as _sheet_configs
from .model_names import normalize_model_name as _normalize_model_name
from .sheet_configs import routing as _routing

__all__ = [
    "RiserModel",
    "get_riser_model",
    "available_riser_models",
    "UnknownRiserModel",
    "IncompleteRiserModel",
]


SIDES = ("Box", "Pin", "MainTube")
"""Sheet sides every riser model must provide a config for."""

REQUIRED_ROUTING_MATRICES = (
    "ROUTING_BOX_LINE",
    "ROUTING_BOX_MT",
    "ROUTING_BOX_LP",
    "ROUTING_PIN_LINE",
    "ROUTING_PIN_MT",
    "ROUTING_PIN_LP",
)
"""Routing matrices every model must have. No ROUTING_PIN_SS here: Seal Sub is
only on the FT-H Pin sheet and route_ss returns None elsewhere."""


class UnknownRiserModel(KeyError):
    """No registered riser model has this name."""


class IncompleteRiserModel(ValueError):
    """The model is in some registries but missing a required part."""


normalize_name = _normalize_model_name
"""Normalises a riser-model name. Lives in lib.model_names to avoid an import cycle."""


class RiserModel:
    """A complete riser model. Built and cached by get_riser_model(), don't mutate."""

    __slots__ = ("name", "spec", "_configs", "_routing_module")

    def __init__(self, name, spec, configs, routing_module):
        self.name = name
        self.spec = spec
        self._configs = configs
        self._routing_module = routing_module

    # --- sheet configs ---

    def config(self, side):
        """Sheet config for "Box", "Pin" or "MainTube". Any other side raises."""
        try:
            return self._configs[side]
        except KeyError:
            raise ValueError(
                f"Unknown sheet side {side!r} for riser model {self.name}; "
                f"expected one of {list(SIDES)}."
            ) from None

    # --- clause routing ---

    def route(self, side, is_mt, damage, location):
        """Sub-field keys for (damage, location), the ALL/NA sentinel, or None if not in the matrix."""
        mod = self._routing_module
        if side == "Box":
            matrix = mod.ROUTING_BOX_MT if is_mt else mod.ROUTING_BOX_LINE
        else:
            matrix = mod.ROUTING_PIN_MT if is_mt else mod.ROUTING_PIN_LINE
        return matrix.get((damage, location))

    def route_lp(self, side, damage, location=None):
        """Route an LP (Lower Pipe) clause."""
        mod = self._routing_module
        matrix = mod.ROUTING_BOX_LP if side == "Box" else mod.ROUTING_PIN_LP
        return matrix.get((damage, location))

    def route_ss(self, side, damage, location=None):
        """Route an SS (Seal Sub) clause. Only FT-H Pin has SS, otherwise None."""
        if side != "Pin":
            return None
        matrix = getattr(self._routing_module, "ROUTING_PIN_SS", None)
        if matrix is None:
            return None
        return matrix.get((damage, location))

    def __repr__(self):
        return f"<RiserModel {self.name}>"


def _build(canonical_name):
    """Build a RiserModel or raise IncompleteRiserModel listing what's missing."""
    missing = []

    spec = _models.get_spec(canonical_name)
    if spec is None:
        missing.append("spec (lib/models/__init__.py: _SPECS)")

    configs = {}
    for side in SIDES:
        cfg = _sheet_configs.get_config(canonical_name, side)
        if cfg is None:
            missing.append(
                f"{side} sheet config (lib/sheet_configs/__init__.py: _REGISTRY)"
            )
        else:
            configs[side] = cfg

    routing_module = _routing._MODULES.get(canonical_name)
    if routing_module is None:
        missing.append(
            "routing module (lib/sheet_configs/routing/__init__.py: _MODULES)"
        )
    else:
        for matrix_name in REQUIRED_ROUTING_MATRICES:
            if not hasattr(routing_module, matrix_name):
                missing.append(f"routing.{matrix_name}")

    if missing:
        raise IncompleteRiserModel(
            f"Riser model {canonical_name!r} is registered but incomplete. "
            f"Missing: {'; '.join(missing)}. "
            f"See lib/riser_model.py for the registration checklist."
        )

    return RiserModel(canonical_name, spec, configs, routing_module)


_CACHE = {}


def _known_names():
    """Names in any of the three registries.

    A union on purpose: a model in only one registry should raise
    IncompleteRiserModel, not UnknownRiserModel, which would look like a typo.
    """
    names = set(_models.AVAILABLE_SPECS)
    names |= {normalize_name(n) for n in _sheet_configs.AVAILABLE_MODELS}
    names |= set(_routing._MODULES)
    names.discard(None)
    return names


def available_riser_models():
    """Sorted names of every registered riser model."""
    return sorted(_known_names())


def get_riser_model(name):
    """Look up a riser model ("FT-H", "fth", "FTH" all work).

    Never returns None: raises UnknownRiserModel or IncompleteRiserModel instead.
    """
    canonical = normalize_name(name)
    if canonical is None:
        raise UnknownRiserModel(
            f"Riser model name must be a non-empty string, got {name!r}. "
            f"Known models: {available_riser_models()}."
        )
    cached = _CACHE.get(canonical)
    if cached is not None:
        return cached
    if canonical not in _known_names():
        raise UnknownRiserModel(
            f"Unknown riser model {name!r} (normalised to {canonical!r}). "
            f"Known models: {available_riser_models()}."
        )
    model = _build(canonical)
    _CACHE[canonical] = model
    return model
