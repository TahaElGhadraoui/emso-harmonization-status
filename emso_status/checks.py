"""Run the official harmonizer tests on one dataset and return plain data."""
import threading

from emso_metadata_harmonizer import WaterFrame
from emso_metadata_harmonizer.metadata.waterframe import operational_tests

# The harmonizer keeps per-test state and the NetCDF library is not thread-safe
_lock = threading.Lock()


def check_metadata(tester, metadata: dict) -> dict:
    with _lock:
        # verbose=True would count every unlisted attribute as a passed required test
        _, df = tester.validate_dataset(metadata, verbose=False, quiet=True)
    required = df[df["required"]]
    optional = df[~df["required"]]
    issues = [
        {"variable": row.variable, "attribute": row.attribute, "required": bool(row.required),
         "message": str(row.message), "value": str(row.value)[:500]}
        for row in df[~df["passed"]].itertuples()
    ]
    return {
        "req_passed": int(required["passed"].sum()), "req_total": len(required),
        "opt_passed": int(optional["passed"].sum()), "opt_total": len(optional),
        "issues": issues,
    }


def check_operational(path) -> dict:
    with _lock:
        waterframe = WaterFrame.from_netcdf(str(path), permissive=True)
        passed, result = operational_tests(waterframe, quiet=True)
    report = result["report"]
    return {"passed": bool(passed), "errors": [str(e) for e in report["errors"]],
            "warnings": [str(w) for w in report["warnings"]]}
