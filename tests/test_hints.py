import pytest

from emso_status.hints import COMMA, FIELDS, TYPE_FIRST, hint
from emso_status.web import group_issues

UNIT = "Not a valid 'P06' alternative label"


@pytest.mark.parametrize("args, expected", [
    # never tell people to change a correct coordinate that only lacks its type
    (("units", UNIT, "degrees_north", True), TYPE_FIRST),
    (("$name", "Parameter name not found in OceanSITES, P02 and Copernicus!", "time", True), TYPE_FIRST),
    (("units", UNIT, "degree_C", True), "Set variable_type first. If this is a measurement, use degC."),
    (("units", UNIT, "Decibars", False), "Use dbar."),
    (("units", UNIT, "something", False), FIELDS["units"]),
    (("sensor_manufacturer_name", "Not a valid 'L35' preferred label", "Apogee Instruments, Inc.", False), COMMA),
    (("doi", "not found", "", False), FIELDS["doi"]),
    (("unheard_of", "not found", "", False), None),
])
def test_hint(args, expected):
    assert hint(*args) == expected


def test_typed_and_untyped_variables_are_not_mixed():
    def issue(variable, attribute):
        return {"variable": variable, "attribute": attribute, "message": "not found", "value": "", "required": True}
    groups = group_issues([issue("a", "units"), issue("b", "units"), issue("a", "variable_type")])
    assert [(g["attribute"], g["variables"]) for g in groups] == [
        ("variable_type", ["a"]), ("units", ["a"]), ("units", ["b"])]
