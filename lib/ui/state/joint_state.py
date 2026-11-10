"""In-memory photos for one joint, so we don't re-read them on every render.

No status flags here on purpose: status comes from disk via AppState, so it
can't drift from what's really there.
"""

from typing import List


class JointState:
    """Photos for one joint.

    photos is a list of dicts {filename, image, type, extraction, error};
    image and extraction can be None.
    """

    __slots__ = ("short", "photos")

    def __init__(self, short: str):
        self.short = short
        self.photos: List[dict] = []