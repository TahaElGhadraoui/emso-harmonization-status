"""Nightly job: check every dataset on an ERDDAP server and store the results."""
import argparse
import fcntl
import logging
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from emso_metadata_harmonizer import __version__ as harmonizer_version
from emso_metadata_harmonizer.metadata import EmsoMetadata
from emso_metadata_harmonizer.metadata.tests import EmsoMetadataTester

from . import facilities, store
from .checks import check_metadata, check_operational
from .erddap import Client, Unreachable

SOURCE = "https://erddap.emso.eu/erddap"
log = logging.getLogger("emso_status")


def is_harmonized(result: dict) -> int | None:
    """All required metadata plus a passed operational test. None if that cannot be decided."""
    if result["metadata_status"] != "checked":
        return None
    if result["req_passed"] < result["req_total"] or result["operational_status"] == "failed":
        return 0
    return 1 if result["operational_status"] == "passed" else None


def check_dataset(client, tester, dataset_id: str, rules: dict, workdir: Path,
                  operational: bool = True) -> tuple[dict, dict]:
    """Never raises: whatever goes wrong with one dataset is recorded as its result."""
    result = {"dataset_id": dataset_id, "metadata_status": "checked", "operational_status": "skipped"}
    details = {"metadata": [], "errors": [], "warnings": []}
    messages = []
    attrs = {}

    try:
        metadata = client.dataset_metadata(dataset_id)
        attrs = dict(metadata["global"])
        checked = check_metadata(tester, metadata)
        details["metadata"] = checked.pop("issues")
        result.update(checked)
    except Unreachable as e:
        result["metadata_status"] = "unreachable"
        messages.append(f"Metadata: {e}")
    except Exception as e:
        log.exception("Metadata check crashed on %s", dataset_id)
        result["metadata_status"] = "error"
        messages.append(f"Metadata: {type(e).__name__}: {e}")

    if operational and result["metadata_status"] != "unreachable":
        fd, path = tempfile.mkstemp(suffix=".nc", dir=workdir)
        os.close(fd)
        try:
            client.download_recent(dataset_id, attrs.get("time_coverage_end"), path)
            checked = check_operational(path)
            result["operational_status"] = "passed" if checked["passed"] else "failed"
            details.update(errors=checked["errors"], warnings=checked["warnings"])
        except Unreachable as e:
            result["operational_status"] = "unreachable"
            messages.append(f"Data: {e}")
        except Exception as e:
            log.exception("Operational check crashed on %s", dataset_id)
            result["operational_status"] = "error"
            messages.append(f"Data: {type(e).__name__}: {e}")
        finally:
            os.unlink(path)

    group = facilities.resolve(dataset_id, attrs, rules)
    result.update(
        title=attrs.get("title"), institution=attrs.get("institution"), doi=attrs.get("doi"),
        time_end=attrs.get("time_coverage_end"), facility=group["facility"],
        facility_declared=group["declared"], facility_source=group["source"],
        message="\n".join(messages) or None)
    result["harmonized"] = is_harmonized(result)
    return result, details


def run(db, source: str, only=(), operational=True, workers=3) -> int:
    full = not only and operational
    run_id = store.start_run(db, source, harmonizer_version, full)
    specs_version = None
    try:
        EmsoMetadata.set_version("latest")
        tester = EmsoMetadataTester()
        specs_version = tester.metadata.specs_version
        rules = facilities.load_rules()
        client = Client(source)
        ids = list(only) or client.dataset_list()
        if not ids:
            raise RuntimeError(f"{source} lists no datasets")
        log.info("Run %s: %s datasets, harmonizer %s, specs %s",
                 run_id, len(ids), harmonizer_version, specs_version)

        with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(workers) as pool:
            jobs = [pool.submit(check_dataset, client, tester, i, rules, Path(tmp), operational) for i in ids]
            for n, job in enumerate(as_completed(jobs), 1):
                result, details = job.result()
                store.save_result(db, run_id, result, details)
                log.info("[%s/%s] %s: required %s/%s, operational %s", n, len(ids), result["dataset_id"],
                         result.get("req_passed"), result.get("req_total"), result["operational_status"])
    except BaseException as e:
        store.finish_run(db, run_id, specs_version, f"{type(e).__name__}: {e}")
        raise
    store.finish_run(db, run_id, specs_version)
    return run_id


def log_summary(db, run_id: int) -> None:
    for r in db.execute("""SELECT facility, count(*) n, sum(harmonized=1) ok, sum(harmonized IS NULL) unknown,
                           avg(100.0*req_passed/req_total) req FROM results WHERE run_id=?
                           GROUP BY facility ORDER BY facility""", (run_id,)):
        score = "-" if r["req"] is None else f"{r['req']:.1f}%"
        log.info("%-28s %3d datasets, %3d harmonized, %3d undecided, required %s",
                 r["facility"], r["n"], r["ok"] or 0, r["unknown"], score)
    before = store.previous_run(db, run_id)
    if before and db.execute("SELECT full FROM runs WHERE id=?", (run_id,)).fetchone()["full"]:
        old, new = store.dataset_ids(db, before["id"]), store.dataset_ids(db, run_id)
        log.info("New datasets: %s", sorted(new - old) or "none")
        log.info("Removed datasets: %s", sorted(old - new) or "none")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default=SOURCE, help="ERDDAP address")
    parser.add_argument("--data-dir", type=Path, default=Path("data"), help="database and vocabulary cache")
    parser.add_argument("--only", nargs="+", default=[], metavar="ID", help="check only these datasets")
    parser.add_argument("--metadata-only", action="store_true", help="skip the slower operational test")
    parser.add_argument("--workers", type=int, default=3, help="datasets checked at the same time")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("emso_metadata_harmonizer").setLevel(logging.CRITICAL)

    args.data_dir.mkdir(parents=True, exist_ok=True)
    os.chdir(args.data_dir)  # the harmonizer keeps its vocabulary cache in ./.emso
    with open("run.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            log.error("Another run is already in progress")
            return 1
        db = store.connect("status.db")
        try:
            run_id = run(db, args.source, args.only, not args.metadata_only, args.workers)
            log_summary(db, run_id)
        except Exception:
            log.exception("Run failed")
            return 1
        finally:
            db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
