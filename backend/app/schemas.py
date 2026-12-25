"""What Document AI is asked to read, by paper type. See PRD appendix A."""


def _text(description):
    return {"type": "string", "description": description}


def _object(**properties):
    return {"type": "object", "properties": properties}


RELATIVE = _text("Father's or husband's name, as printed")
DOB = _text("Date of birth, as YYYY-MM-DD")

CERTIFICATE_FRONT = _object(
    company_name=_text("Name of the company that issued the shares, as printed"),
    holder_name=_text("Name of the first registered holder, exactly as written, including initials"),
    joint_holder_names={"type": "array", "description": "Names of any other registered holders", "items": _text("One joint holder's name")},
    relative_name=_text("Father's or husband's name of the holder, if printed"),
    holder_address=_text("Address of the holder, if printed"),
    folio_number=_text("Register folio number, as printed"),
    certificate_number=_text("Certificate number, as printed"),
    distinctive_ranges={"type": "array", "description": "Each range of distinctive numbers", "items": _object(
        **{"from": _text("First distinctive number, digits only"), "to": _text("Last distinctive number, digits only")})},
    number_of_shares={"type": "integer", "description": "Number of shares, as a whole number"},
    issue_date=_text("Date of issue, as YYYY-MM-DD"),
)
CERTIFICATE_BACK = _object(transfers={
    "type": "array", "description": "Each row in the table of transfers or endorsements. Empty if the table is blank",
    "items": _object(date=_text("Transfer date, as YYYY-MM-DD"), new_holder_name=_text("Name of the person the shares were transferred to"),
                     new_folio_number=_text("Folio number of the new holder"))})
DEATH = _object(
    name=_text("Name of the person who died, exactly as printed"), relative_name=RELATIVE, date_of_death=_text("Date of death, as YYYY-MM-DD"),
    address=_text("Address at the time of death, if printed"), registration_number=_text("Registration number, as printed"))
IDENTITY = _object(
    name=_text("Holder's full name, as printed"), relative_name=RELATIVE, date_of_birth=DOB,
    id_number=_text("PAN, passport, licence or client number. For Aadhaar, only the last 4 digits"), address=_text("Address, if printed"))

ID_TYPES = ("pan", "aadhaar", "passport", "driving_licence", "photo_id", "client_master_list")
SCHEMAS = {("share_certificate", "front"): CERTIFICATE_FRONT, ("share_certificate", "back"): CERTIFICATE_BACK, ("death_certificate", "front"): DEATH,
           **{(kind, "front"): IDENTITY for kind in ID_TYPES}}
KEPT_ONLY = ("bank_proof", "marriage_certificate", "gazette_notice", "relationship_proof", "succession_document", "other")
TYPES = {kind for kind, _ in SCHEMAS} | set(KEPT_ONLY)


def fields_for(kind, side):
    return list(SCHEMAS.get((kind, side), {"properties": {}})["properties"])


LEADS = {
    "type": "object", "required": ["leads"], "additionalProperties": False,
    "properties": {"leads": {"type": "array", "items": {
        "type": "object", "required": ["kind", "value", "quote", "certain"], "additionalProperties": False,
        "properties": {
            "kind": {"type": "string", "enum": ["company", "bank", "employer", "place", "year", "person", "name_spelling"]},
            "value": {"type": "string"}, "quote": {"type": "string"}, "certain": {"type": "boolean"}}}}},
}
