"""Global application state — the single source of truth.

One :class:`AppState` instance lives for the lifetime of the process.
It owns:

* The active project (None when no project is loaded)
* A ``{short → JointState}`` map of in-memory joint state
* Merit auth token (when the user has logged into the upload service)

Status queries (``is_extracted`` / ``is_generated`` / ``is_uploaded`` /
``status_of``) consult disk for the canonical answer rather than just
in-memory flags. That way the UI stays correct after another process
writes files behind our back, and after a fresh app start with no
joints loaded yet.

The status queries go through ``lib.output_paths`` so they recognize
both the current two-subfolder layout (spreadsheets/ + technical/)
and the legacy flat layout. Either one counts.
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


# Lightweight carrier for the review tab's joint list: just the fields
# the rail and bulk candidate grid read (short + source photo count),
# sourced entirely from the cache so building those views does no disk
# I/O. Mirrors the .short_number / .photo_count surface of
# scanner.JointFolder without carrying actual file paths.
CachedJoint = namedtuple("CachedJoint", "short_number photo_count")


class AppState:
    """Global UI state."""

    def __init__(self):
        self.project = None
        self.joints: Dict[str, JointState] = {}
        self.merit_auth = None
        # Single per-joint cache: {short → record}. A record is either
        # "light" (the cheap scan_joint_status fields: extracted /
        # generated / uploaded / photo_count / sheets) or "full" (light
        # PLUS the dashboard detail fields: findings / max_cond /
        # last_mtime / present_types / review_new / new_photos /
        # missing_sources). _record() fills light on a miss; detail_of()
        # upgrades to full on demand; prime() warms full in the
        # background. One dict, one invalidation path. cache_bus calls
        # our invalidate() whenever a joint's files are written.
        self._cache: Dict[str, dict] = {}
        # Live progress of the last/current prime() pass, polled by the
        # Load/Refresh UI for a "Scanning N/total" indicator.
        self._prime_total = 0
        self._prime_done = 0
        # Joint set discovered by the last full prime(): the config
        # joints UNION the folders actually on disk. The review tab
        # reads this (via known_joints) so it still shows on-disk-only
        # folders without walking the tree on the UI thread.
        self._known_shorts: list = []
        # When the cache was last warmed (end of the last prime), shown
        # in the UI so the user knows how fresh the overview is, and the
        # shorts the last prime could NOT scan (folder slow/unavailable
        # on Drive) so the UI can flag them instead of showing them as
        # empty with no explanation.
        self._primed_at = None
        self._unscanned: list = []

        # Cross-view refresh + tab-count wiring (registry, not
        # monkeypatch). The UI registers its per-tab refresh callbacks
        # and the tab-count setter at startup, so the contract lives on
        # this class rather than as attributes bolted on at runtime.
        self._refresh_callbacks: list = []
        self._tab_count_setter = None

        # Writes invalidate this cache without needing a handle to us:
        # register our invalidate() as a cache_bus listener.
        cache_bus.register(self.invalidate)

    # Give up waiting on the parallel scan if it makes ZERO progress for
    # this many seconds — i.e. every remaining worker is wedged on a
    # folder Google Drive won't serve. We then proceed with placeholders
    # so Load/Refresh never freezes on one bad folder.
    _PRIME_STALL_SECS = 30      # no joint answered for this long: stop waiting
    _PRIME_DEADLINE_SECS = 120  # the whole scan never takes longer than this
    _ROOT_LIST_SECS = 30        # listing the project folder itself

    def get_joint(self, short: str) -> JointState:
        """Return (creating if missing) the JointState for ``short``."""
        if short not in self.joints:
            self.joints[short] = JointState(short)
        return self.joints[short]

    # ------------------------------------------------------------------
    # Disk-status cache
    # ------------------------------------------------------------------

    _EMPTY_STATUS = {
        "extracted": False, "generated": False,
        "uploaded": False, "photo_count": 0, "sheets": [],
    }

    def _record(self, short: str) -> dict:
        """Return the cached disk-status record for ``short``,
        scanning once on a cache miss.

        The record holds ``extracted / generated / uploaded /
        photo_count`` and is produced by a single batched
        ``scan_joint_status`` pass. Subsequent calls (including the
        many made per render / per keystroke) read RAM until the
        entry is invalidated.
        """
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
        """Return the cached dashboard-detail record for ``short``
        (status fields + findings / max_cond / last_mtime), scanning
        once on a cache miss. Used by the dashboard's _compute_rows so
        the table is built from RAM rather than a per-joint disk walk.

        Shares the single cache with _record(): a "light" record (from
        the cheap status scan) is upgraded to "full" here on demand. The
        ``findings`` key — present only in full records — is the marker
        that distinguishes the two, so the hot status path never pays
        for the heavy detail scan.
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
        """The photo types successfully extracted for ``short`` (subset
        of EXPECTED_TYPES), read from the cached detail record."""
        return list(self.detail_of(short).get("present_types", []))

    def is_complete(self, short: str) -> bool:
        """True when all four expected photo types have been extracted
        for ``short`` — i.e. both the pin side and the box side are in.
        This is the gate for Merit upload."""
        return complete_from_types(self.present_types_of(short))

    def missing_sides(self, short: str) -> set:
        """The EXPECTED_TYPES still missing for ``short`` (empty when
        complete). Used to tell the user what a partial joint is waiting
        on."""
        return missing_from_types(self.present_types_of(short))

    def invalidate(self, short: str) -> None:
        """Drop one joint's cached record so the next query re-scans
        disk. Called automatically (via cache_bus) after the app writes
        to a joint — extraction saved, sheets generated, Merit upload —
        and directly when opening one."""
        self._cache.pop(short, None)

    def invalidate_all(self) -> None:
        """Drop the entire cache — call on project (re)load and from a
        manual Refresh control."""
        self._cache.clear()

    def _apply_detail(self, short: str, rec: dict) -> None:
        """Store one joint's full detail record (used by prime). The
        single cache means status_of()/_record() read the same entry —
        no separate light copy to keep in sync."""
        self._cache[short] = rec

    # ------------------------------------------------------------------
    # Cross-view refresh + tab counts (registry, wired by the UI shell)
    # ------------------------------------------------------------------

    def on_refresh(self, fn) -> None:
        """Register a no-arg callback to run when refresh_views() fires.
        The UI registers each tab's refresh here at startup, instead of
        assigning a refresh_views attribute onto this object."""
        if fn not in self._refresh_callbacks:
            self._refresh_callbacks.append(fn)

    def refresh_views(self) -> None:
        """Refresh every registered view. Called by actions whose effect
        spans tabs — e.g. a Merit upload changes a joint's status that
        the dashboard pill/count and the review rail must reflect."""
        for fn in list(self._refresh_callbacks):
            try:
                fn()
            except Exception:
                logger.exception("refresh callback failed")

    def register_tab_count_setter(self, fn) -> None:
        """Register the function that updates a tab's count badge."""
        self._tab_count_setter = fn

    def set_tab_count(self, key: str, n: int) -> None:
        """Update a tab's count badge, if the UI has wired a setter."""
        if self._tab_count_setter:
            self._tab_count_setter(key, n)

    def prime(self, shorts=None) -> None:
        """Warm the caches for many joints in one pass.

        Safe to call from a thread executor — it only does scandir /
        file reads + dict writes, no UI primitives. Pass an explicit
        list of ``shorts``, or ``None`` to prime the whole project.
        Entries are overwritten, so ``prime()`` doubles as the bulk
        re-scan behind a manual Refresh control.

        With ``shorts=None`` the joint set is the config joints UNION the
        folders found on disk (one cheap root listing), so the review tab
        keeps showing folders that aren't in the config — and that
        discovered set is remembered for ``known_joints()``.

        Resilience: one joint folder that Google Drive can't serve must
        never freeze Load/Refresh. Results are taken as they complete; if
        none arrives for ``_PRIME_STALL_SECS``, or the whole scan passes
        ``_PRIME_DEADLINE_SECS``, we stop waiting, seed placeholders for
        the joints not scanned (listed in ``_unscanned``) and let the UI
        proceed. The project folder listing has its own time limit.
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
                # The project folder itself is not answering: work from the
                # config's joints; folders not in the config show up after
                # the next Refresh.
                logger.warning("prime: listing %s timed out", root)
            shorts = sorted(names)
            self._known_shorts = shorts

        self._prime_total = len(shorts)
        self._prime_done = 0
        self._unscanned = []
        if not shorts:
            self._primed_at = datetime.now()
            return

        # Daemon worker threads take joints off a shared list and report
        # each result as it completes. We stop waiting when nothing has
        # finished for _PRIME_STALL_SECS (every remaining worker is stuck on
        # a folder Drive won't serve) or after _PRIME_DEADLINE_SECS overall
        # (Drive answering, but too slowly to wait for). Workers still busy
        # are left behind: they start no new joints, and as daemons they
        # cannot hold up the app or keep it from closing.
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

        # Safe placeholder for every joint we didn't actually scan, so the
        # cache-backed views read RAM and never trigger a synchronous,
        # possibly-hanging scan for it. Listed in _unscanned so the app can
        # say which joints Drive did not answer for; Refresh tries again.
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
        """Re-scan ONE joint from disk and atomically replace its cache
        entries, returning the fresh detail record.

        Atomic on purpose: it scans first, then swaps the cache in one
        step, so there's never a window where the entry is missing — a
        concurrent UI read can't fall into a blocking lazy scan. Meant to
        be called from a thread executor (e.g. when a joint is opened) so
        the joint you're working on always reflects current disk state
        without freezing the UI.
        """
        if not self.project:
            return dict(self._EMPTY_DETAIL)
        rec = scan_joint_detail(
            self.project.output_dir, self.project.project_root, short,
        )
        self._apply_detail(short, rec)
        return rec

    def known_joints(self):
        """Joint list for the review tab and bulk candidates.

        Returns the set discovered by the last full ``prime()`` (config
        joints UNION on-disk folders), each as a :class:`CachedJoint`
        with its source ``photo_count``.

        Counts come through ``detail_of`` so a joint whose cache entry was
        dropped by ``invalidate`` (every extract / generate / upload does
        this) re-scans on read and reports its TRUE count instead of 0 —
        the bug where a fully-photographed joint showed 0 right after you
        acted on it. After ``prime`` every joint is already cached, so on
        load this is pure RAM (no tree walk); only a just-invalidated
        joint — which you just touched, so its folder is healthy — gets a
        single quick re-scan. Joints ``prime`` couldn't reach are cached
        as placeholders, so they're returned without a (possibly hanging)
        re-scan.
        """
        if not self.project:
            return []
        shorts = self._known_shorts or list(self.project.joint_dict.keys())
        return [CachedJoint(s, self.detail_of(s).get("photo_count", 0))
                for s in shorts]

    def is_extracted(self, short: str) -> bool:
        """Joint has an EXTRACT_*.json on disk.

        Recognises both the technical/ subfolder location and the
        legacy joint-root location. The cache is the single source of
        truth for status; writes invalidate it (via cache_bus), so this
        no longer consults the in-session JointState flag.
        """
        return self._record(short)["extracted"]

    def is_generated(self, short: str) -> bool:
        """Joint has at least one generated Excel sheet on disk.

        Recognises both the spreadsheets/ subfolder location and the
        legacy joint-root location. Reads the cached status record.
        """
        return self._record(short)["generated"]

    def is_uploaded(self, short: str) -> bool:
        """Joint has a MERIT_*.json upload marker on disk.

        Recognises both the technical/ subfolder location and the
        legacy joint-root location. Reads the cached status record.
        """
        return self._record(short)["uploaded"]

    def status_of(self, short: str) -> str:
        """Return the joint's current pipeline status as a string key.

        Order matters: we check uploaded → generated → extracted →
        ready / incomplete / not_started, so the *furthest* state the
        joint has reached wins. ``ready`` means the source folder has
        the expected ≥4 photos, ``incomplete`` means some photos but
        not enough, ``not_started`` means an empty / missing folder.

        All four disk facts come from one cached record, so calling
        this per joint across a render (or per keystroke in search)
        no longer hits disk after the first scan.
        """
        rec = self._record(short)
        # The cache is the single source of truth; writes invalidate it
        # (cache_bus), so there's no in-memory flag to fold in here.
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