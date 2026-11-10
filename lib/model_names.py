"""Riser model name cleanup, shared by every registry lookup.

The standard writes "FT-H", the registries use "FTH". No imports here, so anything can use it.
"""

__all__ = ["normalize_model_name"]


def normalize_model_name(name):
    """"FT-H", "ft-h", " FT-H " -> "FTH". None for non-strings or empty names."""
    if not isinstance(name, str):
        return None
    return name.replace("-", "").replace(" ", "").strip().upper() or None
