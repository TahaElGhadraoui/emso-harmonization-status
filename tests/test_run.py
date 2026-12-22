from types import SimpleNamespace

import pytest

from emso_status import run as job
from emso_status import store
from emso_status.erddap import Client, Unreachable


class FakeClient:
    """'broken' has no metadata, 'nodata' has metadata but its data download fails."""

    def __init__(self, source=None):
        pass

    def dataset_list(self):
        return ["good", "broken", "nodata", "crash"]

    def dataset_metadata(self, dataset_id):
        if dataset_id == "broken":
            raise Unreachable("HTTP 502")
        return {"global": {"title": dataset_id, "emso_facility": "Black Sea"}, "variables": {}}

    def download_recent(self, dataset_id, time_end, path):
        if dataset_id == "nodata":
            raise Unreachable("HTTP 404 from partner")


@pytest.fixture
def db(tmp_path, monkeypatch):
    def metadata(tester, meta):
        if meta["global"]["title"] == "crash":
            raise KeyError("boom")
        return {"req_passed": 5, "req_total": 5, "opt_passed": 1, "opt_total": 2, "issues": []}

    monkeypatch.setattr(job, "Client", FakeClient)
    monkeypatch.setattr(job, "EmsoMetadataTester",
                        lambda: SimpleNamespace(metadata=SimpleNamespace(specs_version="v1")))
    monkeypatch.setattr(job, "check_metadata", metadata)
    monkeypatch.setattr(job, "check_operational", lambda p: {"passed": True, "errors": [], "warnings": []})
    connection = store.connect(tmp_path / "status.db")
    yield connection
    connection.close()


def test_one_bad_dataset_does_not_stop_the_run(db):
    run_id = job.run(db, "https://example.org/erddap")
    rows = {r["dataset_id"]: r for r in db.execute("SELECT * FROM results WHERE run_id=?", (run_id,))}
    got = {k: (r["metadata_status"], r["operational_status"], r["harmonized"]) for k, r in rows.items()}
    assert got == {
        "good": ("checked", "passed", 1),
        "broken": ("unreachable", "skipped", None),
        "nodata": ("checked", "unreachable", None),
        "crash": ("error", "passed", None),
    }
    assert "404" in rows["nodata"]["message"]
    assert db.execute("SELECT status FROM runs").fetchone()["status"] == "finished"


@pytest.mark.parametrize("listing", [lambda self: [], lambda self: (_ for _ in ()).throw(Unreachable("down"))])
def test_unusable_catalogue_marks_the_run_failed(db, monkeypatch, listing):
    monkeypatch.setattr(FakeClient, "dataset_list", listing)
    with pytest.raises(Exception):
        job.run(db, "https://example.org/erddap")
    assert db.execute("SELECT status FROM runs").fetchone()["status"] == "failed"


def test_partial_runs_are_not_full_and_details_are_shared(db):
    first = job.run(db, "s", only=["good"])
    second = job.run(db, "s")
    assert [r["full"] for r in db.execute("SELECT full FROM runs ORDER BY id")] == [0, 1]
    assert store.previous_run(db, second) is None and first < second
    assert db.execute("SELECT count(*) FROM details").fetchone()[0] == 1


@pytest.mark.parametrize("passed, operational, expected", [
    (5, "passed", 1), (5, "failed", 0), (4, "passed", 0), (4, "unreachable", 0), (5, "unreachable", None),
])
def test_is_harmonized(passed, operational, expected):
    assert job.is_harmonized({"metadata_status": "checked", "req_passed": passed, "req_total": 5,
                              "operational_status": operational}) is expected


@pytest.mark.parametrize("time_end, expected", [
    ("2024-01-10T00:00:00Z", "2024-01-03T00:00:00Z"), (None, "now-7days"), ("garbage", "now-7days"),
])
def test_download_asks_for_the_last_week_and_reports_errors(monkeypatch, tmp_path, time_end, expected):
    asked = []

    class Response:
        status_code, url, text = 404, "https://partner.example/erddap/x", "Unknown datasetID"
        def __enter__(self): return self
        def __exit__(self, *a): pass

    monkeypatch.setattr("emso_status.erddap._get", lambda url, **kw: asked.append(url) or Response())
    with pytest.raises(Unreachable, match="HTTP 404 from partner.example: Unknown datasetID"):
        Client("https://example.org/erddap").download_recent("d", time_end, tmp_path / "x.nc")
    assert asked == [f"https://example.org/erddap/tabledap/d.nc?&time%3E={expected}"]
