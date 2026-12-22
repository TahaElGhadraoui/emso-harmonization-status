import pytest
from fastapi.testclient import TestClient

from emso_status import store, web


def result(dataset_id, passed, operational="passed", harmonized=0, **extra):
    return {"dataset_id": dataset_id, "title": "T", "facility": "Black Sea", "facility_source": "old",
            "metadata_status": "checked", "req_passed": passed, "req_total": 1000, "opt_passed": 1,
            "opt_total": 2, "operational_status": operational, "harmonized": harmonized, **extra}


@pytest.fixture
def client(tmp_path, monkeypatch):
    path = tmp_path / "status.db"
    monkeypatch.setenv("EMSO_STATUS_DB", str(path))
    db = store.connect(path)
    client = TestClient(web.app)
    client.db = db
    yield client
    db.close()


def fill(db):
    run = store.start_run(db, "https://example.org/erddap", "1.1.2", True)
    issue = {"variable": "global", "attribute": "doi", "required": True, "message": "not found",
             "value": "<script>alert(1)</script>"}
    details = {"metadata": [issue], "errors": [], "warnings": []}
    store.save_result(db, run, result("done", 1000, harmonized=1), details)
    store.save_result(db, run, result("near", 999), details)
    store.save_result(db, run, result("edge", 950, "failed"), details)
    store.save_result(db, run, result("low", 949), details)
    store.save_result(db, run, {"dataset_id": "gone", "facility": "Facility not declared",
                                "facility_source": "none", "metadata_status": "unreachable",
                                "operational_status": "skipped", "message": "HTTP 502"}, details)
    store.finish_run(db, run, "v1")


def test_no_finished_run(client):
    store.start_run(client.db, "s", "1", True)
    assert client.get("/").status_code == 503
    assert client.get("/health").status_code == 503


def test_levels_and_partial_runs_ignored(client):
    fill(client.db)
    partial = store.start_run(client.db, "s", "1", False)
    store.finish_run(client.db, partial, "v1")
    levels = {d["dataset_id"]: d["level"] for d in client.get("/api/status.json").json()["datasets"]}
    assert levels == {"done": "harmonized", "near": "almost", "edge": "almost", "low": "work", "gone": "unknown"}


def test_pages(client):
    fill(client.db)
    for url in ("/", "/facility/Black%20Sea", "/facility/Facility%20not%20declared", "/dataset/gone",
                "/status.csv", "/health", "/static/style.css"):
        assert client.get(url).status_code == 200, url
    page = client.get("/dataset/near").text
    assert "99.9%" in page and "<script>alert" not in page and "Rename it to" in page
    assert client.get("/dataset/nope").status_code == 404
    assert client.get("/facility/nope").status_code == 404


def test_old_results_are_flagged(client):
    fill(client.db)
    with client.db as db:
        db.execute("UPDATE runs SET finished_at='2020-01-01T00:00:00Z'")
    assert "out of date" in client.get("/").text
    assert client.get("/health").status_code == 503


@pytest.mark.parametrize("message, expected", [
    ("not found", "Missing"),
    ("Not a valid 'P06' alternative label", "Not in the official list of units (P06)"),
    ("Not a valid 'P07' prefered label", "Not in the official list of standard names (P07)"),
    ("'x' is not a valid EDMO code", "'x' is not a valid EDMO code"),
])
def test_plain_messages(message, expected):
    assert web.plain(message) == expected


@pytest.mark.parametrize("message, expected", [
    ("Unexpected value 'good_value,'; Unexpected value 'bad_value,'; ok", ["good_value", "bad_value"]),
    ("role 'Data' not valid!!; role 'Steward;' not valid!!; role 'Data' not valid!!", ["Data", "Steward"]),
    ("ok; 'arc' not valid!", ["arc"]),
    ("not found", []),
    ("'a' not valid!; something else entirely", []),
])
def test_rejected_values(message, expected):
    assert web.rejected_values(message) == expected


@pytest.mark.parametrize("value, band", [
    (100, "full"), (99.99, "high"), (95, "high"), (94.99, "good"), (60, "good"), (59.99, "low"),
    (40, "low"), (39.99, "poor"), (0, "poor"), (None, "poor"),
])
def test_bar_colours(value, band):
    assert web.templates.env.filters["band"](value) == band
