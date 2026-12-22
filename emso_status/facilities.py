"""Decide which regional facility a dataset is listed under."""
from fnmatch import fnmatchcase
from pathlib import Path

import yaml

UNDECLARED = "Facility not declared"
CURRENT_ATTR = "emso_regional_facility_name"
OLD_ATTR = "emso_facility"


def load_rules(path=Path(__file__).with_name("facilities.yaml")) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def resolve(dataset_id: str, attrs: dict, rules: dict) -> dict:
    """
    Returns the facility to group by, the name the dataset declared (or None), and where the
    facility came from: "current" attribute, "old" attribute, dataset ID "mapping", or "none".
    """
    for attr, source in ((CURRENT_ATTR, "current"), (OLD_ATTR, "old")):
        declared = str(attrs.get(attr) or "").strip()
        if declared:
            return {"facility": rules["aliases"].get(declared, declared),
                    "declared": declared, "source": source}

    for rule in rules["dataset_ids"]:
        if fnmatchcase(dataset_id.lower(), rule["pattern"].lower()):
            return {"facility": rule["facility"], "declared": None, "source": "mapping"}
    return {"facility": UNDECLARED, "declared": None, "source": "none"}
