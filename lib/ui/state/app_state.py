"""App-wide state: the loaded project, joints in memory, Merit login and the status cache.

Joint status comes from files on disk (cached), not in-memory flags, so it
stays right when something else writes the files.
"""

from collections import namedtuple
from datetime import datetime
import logging
import queue
import threading
import time
from typing import Dict

from .joint_state import JointState
from .reconcile import complete_from_types, missing_from_types
from ... import cache_bus
from ...output_paths import scan_joint_status, scan_joint_detail
from ...slow_io import DriveTimeout, call_with_timeout

logger = logging.getLogger(__name__)


# What the review tab needs per joint, built from the cache so it needs no
# disk reads. Same fields as scanner.JointFolder, minus the paths.
CachedJoint = namedtuple("CachedJoint", "short_number photo_count")


class AppState:
    """Global UI state."""

    def __init__(self):
        self.project = None
        self.joints: Dict[str, JointState] = {}
        self.merit_auth = None
        # {short: record}. A record is "light" (just status from
        # scan_joint_status) or "full" (plus the dashboard fields from
        # scan_joint_detail; has a "findings" key). cache_bus calls
        # invalidate() whenever a joint's files are written.
        self._cache: Dict[str, dict] = {}
        # prime() progress, for the "Scanning N/total" notification
        self._prime_total = 0
        self._prime_done = 0
        # Config joints plus folders found on disk, from the last full prime()
        self._known_shorts: list = []
        # When prime() last finished, and the joints it couldn't scan
        # (Drive too slow), so the UI can flag them instead of showing them empty.
        self._primed_at = None
        self._unscanned: list = []

        # The UI registers its tab refreshes and the tab-count setter here.
        self._refresh_callbacks: list = []
        self._tab_count_setter = None

        cache_bus.register(self.invalidate)

    # Scan timeouts, so one folder Drive won't serve can't freeze Load/Refresh.
    _PRIME_STALL_SECS = 30      # no joint answered for this long: stop waiting
    _PRIME_DEADLINE_SECS = 120  # the whole scan never takes longer than this
    _ROOT_LIST_SECS = 30        # listing the project folder itself

    def get_joint(self, short: str) -> JointState:
        """Get the JointState for short, creating it if needed."""
        if short not in self.joints:
            self.joints[short] = JointState(short)
        return self.joints[short]

    # --- Disk status cache ---

    _EMPTY_STATUS = {
        "extracted": False, "generated": False,
        "uploaded": False, "photo_count": 0, "sheets": [],
    }

    def _record(self, short: str) -> dict:
        """Cached status record for short; scans disk on a miss."""
        rec = self._cache.get(short)
        if rec is None:
            if not self.project:
                return self._EMPTY_STATUS
            rec = scan_joint_status(
                self.project.output_dir,
                self.project.project_root,
                short,
            )
            self._cache[short] = rec
        return rec

    _EMPTY_DETAIL = {
        "extracted": False, "generated": False, "uploaded": False,
        "photo_count": 0, "findings": 0, "max_cond": 0, "last_mtime": None,
        "last_generated": None, "review_new": 0,
        "present_types": [], "new_photos": 0, "missing_sources": 0,
        "sheets": [],
    }

    def detail_of(self, short: str) -> dict:
        """Cached full record for short (status plus dashboard fields).

        Upgrades a light record with the slower detail scan if needed. Only full
        records have "findings", which is how we tell them apart.
        """
        rec = self._cache.get(short)
        if rec is None or "findings" not in rec:
            if not self.project:
                return self._EMPTY_DETAIL
            rec = scan_joint_detail(
                self.project.output_dir,
                self.project.project_root,
                short,
            )
            self._cache[short] = rec
        return rec

    def present_types_of(self, short: str) -> list:
        """Photo types already extracted for short."""
        return list(self.detail_of(short).get("present_types", []))

    def is_complete(self, short: str) -> bool:
        """True when all four photo types are extracted (needed for Merit upload)."""
        return complete_from_types(self.present_types_of(short))

    def missing_sides(self, short: str) -> set:
        """Photo types still missing for short."""
        return missing_from_types(self.present_types_of(short))

    def invalidate(self, short: str) -> None:
        """Forget one joint's record so it's re-scanned next time (cache_bus calls this on writes)."""
        self._cache.pop(short, None)

    def invalidate_all(self) -> None:
        """Clear the whole cache, on Load and Refresh."""
        self._cache.clear()

    def _apply_detail(self, short: str, rec: dict) -> None:
        """Store a full record for short."""
        self._cache[short] = rec

    # --- View refresh and tab counts ---

    def on_refresh(self, fn) -> None:
        """Add a no-arg callback for refresh_views()."""
        if fn not in self._refresh_callbacks:
            self._refresh_callbacks.append(fn)

    def refresh_views(self) -> None:
        """Redraw every tab, for actions that change more than one (like a Merit upload)."""
        for fn in list(self._refresh_callbacks):
            try:
                fn()
            except Exception:
                logger.exception("refresh callback failed")

    def register_tab_count_setter(self, fn) -> None:
        """Set the function that updates a tab's count badge."""
        self._tab_count_setter = fn

    def set_tab_count(self, key: str, n: int) -> None:
        """Update a tab's count badge, if a setter is registered."""
        if self._tab_count_setter:
            self._tab_count_setter(key, n)

    def prime(self, shorts=None) -> None:
        """Scan joints into the cache in one go (all of them if shorts is None).

        Runs off the UI thread. With None it also picks up folders on disk that
        aren't in the config. Stops waiting on Drive folders that don't answer
        and lists them in _unscanned so Refresh can retry.
        """
        if not self.project:
            return
        out = self.project.output_dir
        root = self.project.project_root

        if shorts is None:
            from ...scanner import list_joint_folder_names
            names = set(self.project.joint_dict.keys())
            try:
                names.update(call_with_timeout(
                    list_joint_folder_names, root,
                    timeout=self._ROOT_LIST_SECS, what="project folder",
                ))
            except DriveTimeout:
                # Project folder not answering: just use the config's joints for now.
                logger.warning("prime: listing %s timed out", root)
            shorts = sorted(names)
            self._known_shorts = shorts

        self._prime_total = len(shorts)
        self._prime_done = 0
        self._unscanned = []
        if not shorts:
            self._primed_at = datetime.now()
            return

        # Daemon workers pull joints off a shared list. We stop waiting after
        # _PRIME_STALL_SECS with no result or _PRIME_DEADLINE_SECS overall;
        # stuck workers are just left behind (daemons won't block exit).
        todo = list(shorts)
        lock = threading.Lock()
        stop = threading.Event()
        results: "queue.Queue" = queue.Queue()

        def worker():
            while not stop.is_set():
                with lock:
                    if not todo:
                        return
                    short = todo.pop(0)
                try:
                    rec = scan_joint_detail(out, root, short)
                except Exception:
                    rec = dict(self._EMPTY_DETAIL)
                results.put((short, rec))

        for _ in range(min(32, max(4, len(shorts)))):
            threading.Thread(target=worker, daemon=True, name="scan joint").start()

        deadline = time.monotonic() + self._PRIME_DEADLINE_SECS
        scanned = set()
        try:
            while self._prime_done < len(shorts):
                left = deadline - time.monotonic()
                if left <= 0:
                    break
                try:
                    short, rec = results.get(timeout=min(left, self._PRIME_STALL_SECS))
                except queue.Empty:
                    break
                self._apply_detail(short, rec)
                scanned.add(short)
                self._prime_done += 1
        finally:
            stop.set()

        # Empty placeholders for joints we missed, so views don't try a
        # (possibly hanging) scan of them on the UI thread.
        unscanned = [s for s in shorts if s not in scanned]
        for short in unscanned:
            self._apply_detail(short, dict(self._EMPTY_DETAIL))
        self._unscanned = unscanned
        if unscanned:
            logger.warning(
                "prime: %d joint(s) could not be scanned — their folders "
                "are slow or unavailable (e.g. mid-sync on Google Drive). "
                "Showing them as empty until the next Refresh: %s",
                len(unscanned), ", ".join(map(str, unscanned)),
            )
        self._primed_at = datetime.now()

    def rescan(self, short: str) -> dict:
        """Re-scan one joint and return the fresh record.

        Scans first, then swaps the entry, so a UI read never finds it missing
        and blocks on a scan. Call it off the UI thread.
        """
        if not self.project:
            return dict(self._EMPTY_DETAIL)
        rec = scan_joint_detail(
            self.project.output_dir, self.project.project_root, short,
        )
        self._apply_detail(short, rec)
        return rec

    def known_joints(self):
        """Joints for the review tab, as CachedJoint, from the last prime().

        Goes through detail_of so a just-invalidated joint gets re-scanned and
        shows its real photo count instead of 0.
        """
        if not self.project:
            return []
        shorts = self._known_shorts or list(self.project.joint_dict.keys())
        return [CachedJoint(s, self.detail_of(s).get("photo_count", 0))
                for s in shorts]

    def is_extracted(self, short: str) -> bool:
        """Joint has an EXTRACT_*.json on disk (new or old folder layout)."""
        return self._record(short)["extracted"]

    def is_generated(self, short: str) -> bool:
        """Joint has at least one generated sheet on disk."""
        return self._record(short)["generated"]

    def is_uploaded(self, short: str) -> bool:
        """Joint has a MERIT_*.json upload marker on disk."""
        return self._record(short)["uploaded"]

    def status_of(self, short: str) -> str:
        """Joint status key; the furthest step reached wins.

        ready means 4+ photos, incomplete means some, not_started means none.
        """
        rec = self._record(short)
        extracted = rec["extracted"]
        if rec["uploaded"]:
            return "uploaded"
        if rec["generated"]:
            return "generated"
        if extracted:
            return "extracted"
        photos = rec["photo_count"]
        if photos >= 4:
            return "ready"
        if photos:
            return "incomplete"
        return "not_started"