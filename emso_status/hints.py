"""
Short "how to fix it" advice for each metadata field.

Based on the EMSO metadata specifications v1.0.8 and on what the harmonizer accepts. Review it when a new
version of the specifications is published.
"""

TYPE_FIRST = "Set variable_type first, then check this again."
COMMA = "Names cannot contain commas. If the official name has one, write a semicolon (;) instead."

# Without a variable_type, the harmonizer checks everything as a measurement. Even a correct "time" or
# "latitude" variable then fails these fields, so no other advice is safe.
DEPENDS_ON_TYPE = {"$name", "units", "standard_name", "coordinates", "ancillary_variables"}

# Units often used in EMSO datasets -> official P06 short form
UNITS = {
    "degree_c": "degC", "degree_celsius": "degC", "degrees c": "degC", "degrees celsius": "degC",
    "decibar": "dbar", "decibars": "dbar", "metres": "m", "metres per second": "m/s", "m s-1": "m/s",
    "meter/second": "m/s", "mg m-3": "mg/m^3", "milligram/m3": "mg/m^3", "ml l-1": "ml/l",
    "millilitres per litre": "ml/l", "siemens per metre": "S/m", "millisiemens per centimetre": "mS/cm",
    "micromoles per litre": "umol/l", "micromoles per kilogram": "umol/kg", "micromole/kg": "umol/kg",
    "micrograms per litre": "ug/l", "kilograms per cubic metre": "kg/m^3", "volts": "V", "percent": "%",
    "degree": "deg", "degrees": "deg", "nephelometric turbidity units": "NTU", "hectopascal": "hPa",
    "microatmosphere": "uatm", "microatmospheres": "uatm", "count": "counts",
    "dimensionless": "Dmnless", "not applicable": "NA", "n/a": "NA",
}

FIELDS = {
    # Variables
    "variable_type": "Use one of: coordinate (time, depth, latitude, longitude, sensor_id, platform_id), environmental, "
                     "biological, quality_control, technical, sensor, platform.",
    "$name": "Use an OceanSITES code such as TEMP or PSAL. If there is none, use a code from the P02 list.",
    "long_name": "Add a readable name, for example “Sea water temperature”.",
    "standard_name": "Use the exact name from the CF standard names (P07), for example sea_water_temperature.",
    "units": "Use the short form from the official units list (P06), for example degC, dbar or m/s.",
    "coordinates": "Usually: time depth latitude longitude sensor_id platform_id",
    "ancillary_variables": "List the related variables, usually the quality control one, for example TEMP_QC.",
    "sdn_parameter_name": "Copy the exact name of the parameter from the P01 list.",
    "sdn_parameter_urn": "Use the parameter's P01 identifier, for example SDN:P01::PSLTZZ01.",
    "sdn_uom_name": "Copy the full name of the unit from the P06 list, for example Degrees Celsius.",
    "sdn_uom_urn": "Use the unit's P06 identifier, for example SDN:P06::UPAA for degrees Celsius.",
    "flag_meanings": "Use only these words, separated by spaces: unknown good_data probably_good_data "
                     "potentially_correctable_bad_data bad_data nominal_value interpolated_value missing_value",
    # Sensors and platforms
    "sensor_type_name": "Copy the exact name of the sensor type from the L05 list.",
    "sensor_type_urn": "Use the sensor type's L05 identifier, for example SDN:L05::130.",
    "sensor_type_uri": "Use the sensor type's L05 web address.",
    "sdn_instrument_name": "Copy the exact name of the instrument model from the L22 list.",
    "sensor_manufacturer_name": "Copy the exact name of the manufacturer from the L35 list.",
    "sensor_manufacturer_urn": "Use the manufacturer's L35 identifier, for example SDN:L35::MAN0373.",
    "sensor_manufacturer_uri": "Use the manufacturer's L35 web address.",
    "emso_platform_name": "Use the platform's exact name from the EMSO ontology (OSO).",
    "emso_platform_uri": "Use the platform's web address from the EMSO ontology (OSO).",
    "goos_passport_id": "Add the platform's GOOS Passport identifier.",
    # Whole dataset
    "emso_regional_facility_name": "Use the facility's exact name from the EMSO ontology (OSO), for example Ligurian Sea.",
    "emso_regional_facility_uri": "Use the facility's web address from the EMSO ontology (OSO), for example "
                                  "https://w3id.org/earthsemantics/OSO#Azores.",
    "emso_site_name": "Use the site's exact name from the EMSO ontology (OSO). Capital letters matter: SmartBay, not Smartbay.",
    "emso_site_uri": "Use the site's web address from the EMSO ontology (OSO). Capital letters matter, for example "
                     "https://w3id.org/earthsemantics/OSO#SmartBay.",
    "keywords": "Use exact names from the accepted vocabularies (GCMD, GEMET, EuroSciVoc, P02, P07, L05, L06, L22, OSO), "
                "separated by commas. Variable codes and free words are not accepted.",
    "keywords_uri": "Add the web address of each keyword, separated by spaces.",
    "keywords_type": "Add the category of each keyword, separated by commas, for example discipline, place, variable.",
    "keywords_vocabulary": "Name the vocabularies your keywords come from, separated by commas.",
    "keywords_vocabulary_uri": "Add the web address of each vocabulary used, separated by spaces.",
    "contributor_name": "List the contributors, separated by commas.",
    "contributor_role": "Give one role per contributor, separated by spaces, written as one word from the DataCite list, for "
                        "example DataCollector, DataCurator, DataManager, ProjectLeader or Researcher.",
    "principal_investigator": "Add the name of the principal investigator.",
    "principal_investigator_email": "Write a full address with @, for example name@example.org.",
    "institution_edmo_code": "Use the organisation's number from the EDMO directory. Separate several with spaces, not semicolons.",
    "institution_edmo_uri": "Use the organisation's EDMO address. Separate several with spaces, not semicolons.",
    "institution_ror_uri": "Use the organisation's ROR address, which starts with https://ror.org/.",
    "doi": "Add the dataset's DOI, for example https://doi.org/10.1234/abcd.",
    "license": "Use the short name from the SPDX list. EMSO recommends CC-BY-4.0.",
    "license_uri": "Use the SPDX address of the license, for example https://spdx.org/licenses/CC-BY-4.0.",
    "date_created": "Add the date the dataset was created.",
    "update_interval": "Use an ISO 8601 interval, for example P1D for daily, or void if it does not apply.",
    "network": "List the networks the dataset belongs to, for example EMSO.",
    "geospatial_lat_min": "Add the southernmost latitude, from -90 to 90.",
    "geospatial_lat_max": "Add the northernmost latitude, from -90 to 90.",
    "geospatial_lon_min": "Add the westernmost longitude, from -180 to 180.",
    "geospatial_lon_max": "Add the easternmost longitude, from -180 to 180.",
    "geospatial_vertical_min": "Add the smallest depth in metres. Use a negative number above sea level.",
    "geospatial_vertical_max": "Add the greatest depth in metres. Use a negative number above sea level.",
}

# These say more than the general advice for a variable name
NAME_MESSAGES = {
    "expected varname ending with _QC": "Name it after the variable it describes, ending in _QC, for example TEMP_QC.",
    "Quality Control not declared in any variable!": "List it in the ancillary_variables of the variable it describes.",
    "variable_type not found in metadata, cannot evalutate": "Set variable_type on every variable first.",
}


def hint(attribute: str, message: str, value: str, untyped: bool) -> str | None:
    """`untyped` means that the affected variables have no variable_type."""
    unit = UNITS.get(value.strip().lower()) if attribute == "units" and message != "not found" else None
    if untyped and attribute in DEPENDS_ON_TYPE:
        return f"Set variable_type first. If this is a measurement, use {unit}." if unit else TYPE_FIRST
    if unit:
        return f"Use {unit}."
    if attribute == "$name" and message in NAME_MESSAGES:
        return NAME_MESSAGES[message]
    if attribute != "sensor_type_name" and "label" in message and "," in value:
        return COMMA
    return FIELDS.get(attribute)
