"""Per-joint state — the in-memory photo data for ONE joint.

A :class:`JointState` is a session-scoped cache of a single joint's
photos (PIL images + Extraction objects) so the UI doesn't re-read
them from disk on every render.

It deliberately carries NO status flags. The canonical "is this joint
extracted / generated / uploaded" answer comes from disk via
:class:`AppState`'s ``is_*`` / ``status_of`` methods (backed by the
status cache), which stay correct even when another process writes a
file behind our back. Keeping status out of here removes the old
dual-source-of-truth bug where an in-memory flag could silently
disagree with what is actually on disk.
"""

from typing import List


class JointState:
    """In-memory photo data for a single joint.

    Slots:

    * ``short``   — joint short number (e.g. "101")
    * ``photos``  — list of photo dicts: ``{filename, image, type,
                    extraction, error}``. ``image`` is a PIL.Image
                    (or None for missing files); ``extraction`` is
                    an :class:`Extraction` (or None pre-extraction).
    """

    __slots__ = ("short", "photos")

    def __init__(self, short: str):
        self.short = short
        self.photos: List[dict] = []