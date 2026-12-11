from unittest.mock import patch

import cartography.intel.ubuntu.cves as cves

API_URL = "https://fake-ubuntu-api.example.com"
ANCHOR = "2024-02-01T10:00:00"


class _FakeSession:
    """Answers each request with a page whose first record has the `updated_at` mapped to its offset."""

    def __init__(self, first_updated_at_by_offset):
        self.first_updated_at_by_offset = first_updated_at_by_offset
        self.requested_offsets = []

    def get(self, url, params, timeout):
        offset = int(params["offset"])
        self.requested_offsets.append(offset)
        first_updated_at = self.first_updated_at_by_offset.get(offset)
        cves_page = (
            [{"id": "CVE-2024-0001", "updated_at": first_updated_at}]
            if first_updated_at
            else []
        )
        return _FakeResponse({"cves": cves_page})


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


def _locate(session, saved_offset):
    with patch.object(cves, "retryable_session", return_value=session):
        return cves._locate_resume_offset(
            API_URL,
            since="2024-01-01T00:00:00",
            saved_offset=saved_offset,
            anchor=ANCHOR,
        )


def test_resumes_one_overlap_before_the_saved_offset():
    session = _FakeSession({60: "2024-02-01T12:00:00"})
    assert _locate(session, saved_offset=100) == 60
    assert session.requested_offsets == [60]


def test_rewinds_when_the_first_record_shares_the_anchor_timestamp():
    # An equal timestamp may be inside the anchor's group, with unloaded members before it.
    session = _FakeSession({60: ANCHOR, 20: "2024-02-01T12:00:00"})
    assert _locate(session, saved_offset=100) == 20
    assert session.requested_offsets == [60, 20]


def test_rewinds_when_the_first_record_is_older_than_the_anchor():
    session = _FakeSession({60: "2024-02-01T09:00:00", 20: "2024-02-01T12:00:00"})
    assert _locate(session, saved_offset=100) == 20


def test_rewinds_when_the_page_is_empty():
    session = _FakeSession({20: "2024-02-01T12:00:00"})
    assert _locate(session, saved_offset=100) == 20
    assert session.requested_offsets == [60, 20]


def test_returns_zero_without_requests_when_the_overlap_reaches_the_start():
    session = _FakeSession({})
    assert _locate(session, saved_offset=40) == 0
    assert session.requested_offsets == []


def test_returns_zero_when_no_position_is_before_the_anchor():
    session = _FakeSession({60: ANCHOR, 20: ANCHOR})
    assert _locate(session, saved_offset=100) == 0
    assert session.requested_offsets == [60, 20]
