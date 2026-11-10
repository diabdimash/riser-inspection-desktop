"""Merit uploads: no inspection data left on disk, no inspection created
twice by a retry, and an unfinished upload remembered. No network: the
HTTP session is a fake."""

from types import SimpleNamespace

import pytest
import requests

from lib.merit.client import MeritAPIError, MeritClient
from lib.status import clear_pending_upload, read_pending_upload, write_pending_upload


class FakeSession:
    """Answers every request with ``reply``, or raises it; counts calls."""

    def __init__(self, reply):
        self.reply = reply
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url))
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def _client(session):
    auth = SimpleNamespace(
        is_authenticated=True,
        headers={},
        cookies={},
        timeout=1,
        session=session,
        base_url="https://merit.invalid/api",
    )
    client = MeritClient.__new__(MeritClient)
    client.auth = auth
    client.base_url = auth.base_url
    return client


def _ok(body):
    return SimpleNamespace(status_code=200, json=lambda: body, text="")


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr("lib.merit.client.time.sleep", lambda s: None)


def test_saving_writes_no_payload_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    session = FakeSession(_ok({"success": True}))
    payload = {"data": {"inspection": {"id": "0a73c5ea-0000"}}}

    _client(session).save_inspection(payload)

    assert list(tmp_path.iterdir()) == []


def test_creating_an_inspection_is_never_retried():
    session = FakeSession(requests.exceptions.Timeout("slow"))

    with pytest.raises(MeritAPIError):
        _client(session).create_inspection("riser-1")

    assert len(session.calls) == 1


def test_other_reads_are_still_retried():
    session = FakeSession(requests.exceptions.Timeout("slow"))

    assert _client(session).get_inspection("insp-1") is None
    assert len(session.calls) == 3


def test_an_unfinished_upload_is_remembered_until_cleared(tmp_path):
    assert read_pending_upload(tmp_path, "J17") is None

    write_pending_upload(tmp_path, "J17", "insp-9", "riser-1")
    assert read_pending_upload(tmp_path, "J17")["inspection_id"] == "insp-9"

    clear_pending_upload(tmp_path, "J17")
    assert read_pending_upload(tmp_path, "J17") is None
