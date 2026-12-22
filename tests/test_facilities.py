import pytest

from emso_status.facilities import UNDECLARED, load_rules, resolve

RULES = load_rules()


@pytest.mark.parametrize("dataset_id, attrs, facility, source", [
    ("x", {"emso_regional_facility_name": "Canarias", "emso_facility": "Other"}, "Canarias", "current"),
    ("x", {"emso_facility": "Black Sea"}, "Black Sea", "old"),
    ("x", {"emso_regional_facility_name": " ", "emso_facility": "Black Sea"}, "Black Sea", "old"),
    ("x", {"emso_facility": "Western Ligurian Sea"}, "Ligurian Sea", "old"),
    ("EMSO-AZORES_TCM3-1_2016-2017", {}, "Azores", "mapping"),
    ("Emso_Azores_Chemini_IRON", {}, "Azores", "mapping"),
    ("Emso_Ligure_Dyfamed_TSO2", {}, "Ligurian Sea", "mapping"),
    ("EMSO-LIGURE-NICE_ST4-PZ2L-03_2014-2018", {}, "Ligurian Sea", "mapping"),
    ("something_new", {}, UNDECLARED, "none"),
])
def test_resolve(dataset_id, attrs, facility, source):
    result = resolve(dataset_id, attrs, RULES)
    assert (result["facility"], result["source"]) == (facility, source)


def test_declared_name_is_kept_when_aliased():
    assert resolve("x", {"emso_facility": "Western Ligurian Sea"}, RULES)["declared"] == "Western Ligurian Sea"
