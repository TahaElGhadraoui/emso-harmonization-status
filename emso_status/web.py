"""The public website. Read-only: everything shown comes from the nightly job's database."""
import csv
import io
import json
import os
import re
import sqlite3
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .hints import hint

HERE = Path(__file__).parent
ALMOST = 95  # percent of required tests
# Bar colours: (from this percentage, CSS class, label). Cut-offs follow the harmonizer's own bars, except that
# 100% has its own colour and 60-95% is one band.
BANDS = ((100, "full", "100%"), (ALMOST, "high", f"{ALMOST}% or more"), (60, "good", f"60% to {ALMOST}%"),
         (40, "low", "40% to 60%"), (0, "poor", "Below 40%"))
STALE_AFTER = timedelta(hours=36)
LEVELS = {"harmonized": "Harmonized", "almost": "Almost there",
          "work": "Needs work", "unknown": "Not assessed"}
STRUCTURE = {"passed": "Correct", "failed": "Has problems", "unreachable": "Data unavailable",
             "error": "Could not be checked", "skipped": "Not checked"}
# What the SeaDataNet vocabulary codes in the harmonizer's messages stand for
VOCABULARIES = {"P01": "parameters", "P02": "parameter groups", "P06": "units", "P07": "standard names",
                "L05": "device types", "L06": "platform types", "L22": "instruments", "L35": "manufacturers"}
EXPORT = ("dataset_id", "title", "facility", "facility_source", "institution", "doi", "level", "required",
          "req_passed", "req_total", "optional", "opt_passed", "opt_total", "metadata_status",
          "operational_status", "message")

app = FastAPI(title="EMSO dataset status", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=HERE / "templates")
templates.env.globals.update(LEVELS=LEVELS, BANDS=BANDS, STRUCTURE=STRUCTURE, year=lambda: datetime.now().year)
templates.env.filters["path"] = lambda s: quote(s, safe="")
# Round down, so 99.7% is never shown as 100%
templates.env.filters["pct"] = lambda v: "–" if v is None else f"{int(v * 10 + 1e-9) / 10:.1f}%"
templates.env.filters["band"] = lambda v: next((name for start, name, _ in BANDS if (v or 0) >= start), "poor")
templates.env.filters["day"] = lambda s: (s or "–")[:10]


def plain(message: str) -> str:
    """The harmonizer's most common messages in everyday words."""
    if message == "not found":
        return "Missing"
    m = re.fullmatch(r"Not a valid '(\w+)' (?:pref\w+ label|alternative label|URN|URI)", message)
    if m and m[1] in VOCABULARIES:
        return f"Not in the official list of {VOCABULARIES[m[1]]} ({m[1]})"
    return message


def rejected_values(message: str) -> list[str]:
    """
    For fields holding a list, the harmonizer joins one message per value. Returns the values it
    rejected, or nothing when the message is not such a list.
    """
    values = []
    for part in message.split("; "):
        if part == "ok":
            continue
        m = re.fullmatch(r"(?:role |email )?'(.*)' not valid!*|Unexpected value '(.*)'", part)
        if not m:
            return []
        values.append((m[1] or m[2] or "").strip(",; "))
    return list(dict.fromkeys(v for v in values if v))


templates.env.filters["plain"] = plain


def query(sql: str, args=()) -> list[dict]:
    path = Path(os.environ.get("EMSO_STATUS_DB", "data/status.db")).resolve()
    try:
        db = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
    except sqlite3.OperationalError:
        return []  # the job has never run
    try:
        db.row_factory = sqlite3.Row
        return [dict(r) for r in db.execute(sql, args)]
    finally:
        db.close()


def percent(passed, total):
    return 100 * passed / total if total else None


def describe(row: dict) -> dict:
    row["required"] = percent(row["req_passed"], row["req_total"])
    row["optional"] = percent(row["opt_passed"], row["opt_total"])
    if row["metadata_status"] != "checked":
        row["level"] = "unknown"
    elif row["harmonized"]:
        row["level"] = "harmonized"
    else:
        row["level"] = "almost" if row["required"] >= ALMOST else "work"
    return row


def latest_run() -> dict:
    runs = query("SELECT * FROM runs WHERE full=1 AND status='finished' ORDER BY id DESC LIMIT 1")
    if not runs:
        raise HTTPException(503, "No complete check has finished yet. Please come back later.")
    run = runs[0]
    finished = datetime.fromisoformat(run["finished_at"].replace("Z", "+00:00"))
    run["stale"] = datetime.now(timezone.utc) - finished > STALE_AFTER
    return run


def results(run_id: int) -> list[dict]:
    return [describe(r) for r in query("SELECT * FROM results WHERE run_id=? ORDER BY dataset_id", (run_id,))]


def summarize(rows: list[dict]) -> dict:
    scores = [r["required"] for r in rows if r["required"] is not None]
    return {"total": len(rows), "average": sum(scores) / len(scores) if scores else None,
            "levels": {k: sum(r["level"] == k for r in rows) for k in LEVELS},
            "operational": sum(r["operational_status"] == "passed" for r in rows)}


def group_issues(issues: list[dict]) -> list[dict]:
    """One line per attribute and problem, with every variable it affects."""
    untyped = untyped_variables(issues)
    groups = defaultdict(list)
    for i in issues:
        key = i["attribute"], i["message"], i["value"], i["required"], i["variable"] in untyped
        groups[key].append(i["variable"])
    out = [{"attribute": a, "message": m, "rejected": rejected_values(m), "hint": hint(a, m, v, no_type),
            "value": v, "required": r, "variables": names}
           for (a, m, v, r, no_type), names in groups.items()]
    return sorted(out, key=lambda g: (g["attribute"] != "variable_type", -len(g["variables"]), g["attribute"]))


def untyped_variables(issues: list[dict]) -> set[str]:
    return {i["variable"] for i in issues if i["attribute"] == "variable_type"}


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(HTTPException)
def show_error(request: Request, error: HTTPException):
    if request.url.path.startswith("/api/"):
        return JSONResponse({"error": error.detail}, error.status_code)
    return templates.TemplateResponse(request, "error.html", {"message": error.detail},
                                      status_code=error.status_code)


@app.get("/")
def overview(request: Request):
    run = latest_run()
    rows = results(run["id"])
    groups = defaultdict(list)
    for r in rows:
        groups[r["facility"]].append(r)
    facilities = [{"name": n, "rows": g, **summarize(g)} for n, g in groups.items()]
    facilities.sort(key=lambda f: (-(f["average"] or 0), f["name"]))
    return templates.TemplateResponse(request, "overview.html", {
        "run": run, "summary": summarize(rows), "facilities": facilities, "almost": ALMOST})


@app.get("/facility/{name}")
def facility(request: Request, name: str):
    run = latest_run()
    rows = [r for r in results(run["id"]) if r["facility"] == name]
    if not rows:
        raise HTTPException(404, "There is no facility with this name in the latest check.")
    affected = defaultdict(set)
    for r in query("SELECT r.dataset_id, d.json FROM results r JOIN details d ON d.hash=r.details_hash "
                   "WHERE run_id=? AND facility=?", (run["id"], name)):
        for issue in json.loads(r["json"])["metadata"]:
            if issue["required"]:
                affected[issue["attribute"]].add(r["dataset_id"])
    top = sorted(((a, len(ids)) for a, ids in affected.items()), key=lambda x: (-x[1], x[0] != "variable_type", x[0]))[:10]
    rows.sort(key=lambda r: (r["required"] is None, r["required"], r["dataset_id"]))
    return templates.TemplateResponse(request, "facility.html", {
        "run": run, "name": name, "rows": rows, "summary": summarize(rows), "top": top})


@app.get("/dataset/{dataset_id}")
def dataset(request: Request, dataset_id: str):
    run = latest_run()
    found = query("SELECT r.*, d.json FROM results r LEFT JOIN details d ON d.hash=r.details_hash "
                  "WHERE run_id=? AND dataset_id=?", (run["id"], dataset_id))
    if not found:
        raise HTTPException(404, "This dataset was not in the latest check.")
    row = describe(found[0])
    details = json.loads(row.pop("json") or '{"metadata": [], "errors": [], "warnings": []}')
    issues = group_issues(details["metadata"])

    history, last = [], None
    for h in query("SELECT r.*, u.finished_at, u.specs_version, u.harmonizer_version FROM results r "
                   "JOIN runs u ON u.id=r.run_id WHERE dataset_id=? AND u.full=1 AND u.status='finished' "
                   "ORDER BY u.id", (dataset_id,)):
        h = describe(h)
        key = [h[k] for k in ("req_passed", "req_total", "operational_status", "level",
                              "specs_version", "harmonizer_version")]
        if key != last:  # only nights where something changed
            history.append(h)
            last = key
    return templates.TemplateResponse(request, "dataset.html", {
        "run": run, "d": row, "details": details, "history": history[::-1],
        "required": [i for i in issues if i["required"]],
        "optional": [i for i in issues if not i["required"]],
        "untyped": len(untyped_variables(details["metadata"]))})


@app.get("/api/status.json")
def status_json():
    run = latest_run()
    keep = ("started_at", "finished_at", "source", "harmonizer_version", "specs_version", "stale")
    return {"run": {k: run[k] for k in keep},
            "datasets": [{k: r[k] for k in EXPORT} for r in results(run["id"])]}


@app.get("/status.csv")
def status_csv():
    out = io.StringIO()
    writer = csv.DictWriter(out, EXPORT, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(results(latest_run()["id"]))
    return Response(out.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=emso-status.csv"})


@app.get("/health")
def health():
    """For monitoring: 503 when the nightly check has not finished recently."""
    run = latest_run()
    return JSONResponse({"last_check": run["finished_at"], "ok": not run["stale"]}, 503 if run["stale"] else 200)
