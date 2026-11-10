

"""Routing matrices per model. Look them up via get_riser_model(...).route().

hmf.py and fth.py are separate copies even where they match, so an HMF
change can't leak into FT-H. Add new models to _MODULES.
ALL = fill every sub-field at the given zones, NA = invalid, dropped with a warning.
"""

from . import hmf as _hmf
from . import fth as _fth

ALL = _hmf.ALL
NA = _hmf.NA

# both files have to use the same sentinel values
assert _hmf.ALL == _fth.ALL == ALL, "ALL sentinel diverged between hmf and fth"
assert _hmf.NA == _fth.NA == NA, "NA sentinel diverged between hmf and fth"


_MODULES = {
    "HMF": _hmf,
    "FTH": _fth,
}
