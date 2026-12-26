"""Findings and readiness. Pure code: no AI, no network, no database. See PRD sections 8.2, 8.5 and 8.6.

A case is a plain dict:
  facts:     answers from the questions screen
  heirs:     [{name, age, relation, address, is_claimant}]
  attached:  paper types the family ticked as "I'll attach this"
  reviews:   {subject: "same" | "different"} decisions made by a person
  documents: [{id, type, side, role, status, fields: {name: {id, value, read, latin, confirmed, bbox}}}]
"""
import re
from datetime import date

from .names import compare_names
from .route import COURT_PAPERS, SIGNABLE, count_may_differ, decide_route, required_papers, shares_today, value_paise

ID_TYPES = {"aadhaar", "passport", "driving_licence", "pan", "photo_id"}
SUPPORTING_TYPES = ID_TYPES | {"marriage_certificate"}
MASTER = "SEBI Master Circular, 6 February 2026, page "
CIRCULAR = "SEBI circular, 23 July 2026, page "

NEEDED_FIELDS = {
    ("share_certificate", "front"): ["company_name", "holder_name", "folio_number", "certificate_number", "distinctive_ranges", "number_of_shares"],
    ("share_certificate", "back"): ["transfers"],
    ("death_certificate", "front"): ["name", "date_of_death"],
    ("client_master_list", "front"): ["name"],
    **{(kind, "front"): ["name"] for kind in ID_TYPES},
}
NAME_FIELD = {"share_certificate": "holder_name"}
ABOVE_LIMIT_PAPERS = COURT_PAPERS | {"will", "legal_heirship"}


def confirmed(doc, field):
    f = doc["fields"].get(field) if doc else None
    return f["value"] if f and f["confirmed"] else None


def name_of(doc):
    """The confirmed name in Latin letters, plus what is needed to draw it on the board."""
    field = NAME_FIELD.get(doc["type"], "name")
    f = doc["fields"].get(field)
    if not f or not f["confirmed"] or not f["value"]:
        return None
    return {"document_id": doc["id"], "type": doc["type"], "field": field, "value": f["value"], "latin": f.get("latin") or f["value"], "bbox": f.get("bbox")}


def second_detail(a, b):
    """A second detail that agrees, or None. A one-letter name difference can be two people."""
    rel_a, rel_b = confirmed(a, "relative_name"), confirmed(b, "relative_name")
    if rel_a and rel_b and compare_names(rel_a, rel_b)[0] in ("MATCH", "MINOR"):
        return "relative_name"
    dob_a, dob_b = confirmed(a, "date_of_birth"), confirmed(b, "date_of_birth")
    if dob_a and dob_a == dob_b:
        return "date_of_birth"
    pins = [set(re.findall(r"\b\d{6}\b", confirmed(d, k) or "")) for d, k in ((a, "holder_address" if a["type"] == "share_certificate" else "address"), (b, "address"))]
    return "pin_code" if pins[0] & pins[1] else None


def parse_date(text):
    try:
        return date.fromisoformat(text or "")
    except ValueError:
        return None


def shares_from_ranges(ranges):
    total = 0
    for r in ranges or []:
        first, last = re.sub(r"\D", "", str(r.get("from", ""))), re.sub(r"\D", "", str(r.get("to", "")))
        if not first or not last or int(last) < int(first):
            return None
        total += int(last) - int(first) + 1
    return total or None


def item(code, severity, done, source, subject="", **extra):
    return {"code": code, "severity": severity, "done": done, "source": source, "key": f"{code}:{subject}" if subject else code, **extra}


class Case:
    def __init__(self, data):
        self.facts, self.heirs = data["facts"], data["heirs"]
        self.attached, self.reviews = set(data["attached"]), data["reviews"]
        self.documents = data["documents"]

    def find(self, kind, side="front", role=None):
        return next((d for d in self.documents if d["type"] == kind and d["side"] == side and (role is None or d["role"] == role)), None)

    @property
    def claimant(self):
        return next((h for h in self.heirs if h["is_claimant"]), None)


def check_names(case, a, b, person):
    """Compare the same person's name on two papers. Returns zero or one item."""
    left, right = name_of(a), name_of(b)
    if not left or not right:
        return []
    kind, reasons = compare_names(left["latin"], right["latin"])
    subject = f"{person}:{a['type']}:{b['type']}"
    extra = {"person": person, "left": left, "right": right, "name_class": kind, "reasons": reasons}
    if kind == "MATCH":
        return [item("NAME_OK", "INFO", True, None, subject, **extra)]
    if kind == "MINOR" and not second_detail(a, b):
        kind, extra["name_class"], extra["reasons"] = "UNSURE", "UNSURE", reasons + ["NO_SECOND_DETAIL"]
    if kind == "UNSURE":
        decision = case.reviews.get(subject)
        if decision == "different":
            return [item("R06", "BLOCK", False, None, subject, **extra)]
        if decision != "same":
            return [item("R05", "BLOCK", False, None, subject, **extra)]
        extra["reviewed"] = True
        kind = "MINOR"
    if kind == "DIFFERENT":
        return [item("R06", "BLOCK", False, None, subject, **extra)]

    papers = [d for d in case.documents if d["role"] == person and d["type"] in SUPPORTING_TYPES and d["id"] not in (a["id"], b["id"])]

    def agrees(doc, name):
        other = name_of(doc)
        return bool(other) and compare_names(other["latin"], name["latin"])[0] in ("MATCH", "MINOR")

    if kind == "MINOR":
        support = next((d for d in papers if agrees(d, left) and agrees(d, right)), None)
        return [item("R02", "ACTION", bool(support), MASTER + "163", subject, support=support and support["id"], **extra)]
    old_name = any(agrees(d, left) for d in papers)
    proof = {d["type"] for d in case.documents if d["role"] == person}
    if case.facts.get("name_changed_by_marriage") == "yes":
        return [item("R03", "BLOCK", old_name and bool(proof & {"marriage_certificate", "passport", "gazette_notice"}), MASTER + "164", subject, **extra)]
    return [item("R04", "BLOCK", old_name and "gazette_notice" in proof, MASTER + "164", subject, **extra)]


def check_reading(case):
    out = []
    for doc in case.documents:
        needed = NEEDED_FIELDS.get((doc["type"], doc["side"]), [])
        waiting = [f for f in needed if not (doc["fields"].get(f) or {}).get("confirmed")]
        if waiting == ["number_of_shares"] and confirmed(doc, "distinctive_ranges"):
            waiting = []  # R08 asks about this one, with the certificate's own numbers as proof
        if needed:
            out.append(item("R01", "BLOCK", not waiting, None, doc["id"], document_id=doc["id"], type=doc["type"], fields=waiting))
    return out


def check_certificate(case, front, back):
    out = []
    ranges = confirmed(front, "distinctive_ranges")
    if ranges:
        shares, counted = confirmed(front, "number_of_shares"), shares_from_ranges(ranges)
        field = front["fields"].get("number_of_shares") or {}
        out.append(item("R08", "BLOCK", bool(shares) and shares == counted, None, document_id=front["id"], field_id=field.get("id"),
                        shares=shares or field.get("read"), counted=counted, bbox=field.get("bbox")))
    if front:
        out.append(item("R10", "ACTION", bool(back), None, document_id=front["id"]))
    rows = [r for r in confirmed(back, "transfers") or [] if r.get("new_holder_name")]
    if back and front and confirmed(back, "transfers") is not None:
        holder, last = confirmed(front, "holder_name"), rows[-1]["new_holder_name"] if rows else None
        same = not last or (holder and compare_names(holder, last)[0] in ("MATCH", "MINOR"))
        out.append(item("R09", "BLOCK", bool(same), None, document_id=back["id"], value=last))
    return out


def check_details(case, front, today):
    """Dates and PAN numbers that cannot be right."""
    out = []
    death = case.find("death_certificate")
    died, issued = confirmed(death, "date_of_death"), confirmed(front, "issue_date")
    if died:
        when, start = parse_date(died), parse_date(issued)
        good = bool(when) and when <= today and not (start and when < start)
        out.append(item("R17", "BLOCK", good, None, "date_of_death", document_id=death["id"], value=died))
    for doc in case.documents:
        number = confirmed(doc, "id_number") if doc["type"] == "pan" else None
        if number:
            out.append(item("R17", "BLOCK", bool(re.fullmatch(r"[A-Z]{5}\d{4}[A-Z]", number)), None, doc["id"], document_id=doc["id"], value=number))
    return out


def check_papers(case, route, front):
    out = []
    for kind in required_papers(route, case.facts):
        doc = case.find(kind)
        # Details from the certificate and death certificate go into the forms, so a tick is not enough for those.
        done = bool(doc) or (kind in case.attached and kind not in ("share_certificate", "death_certificate"))
        out.append(item("R11", "ACTION", done, CIRCULAR + "7", kind, paper=kind))
    if route == "ABOVE_LIMIT":
        out.append(item("R18", "ACTION", case.facts.get("succession_paper") in ABOVE_LIMIT_PAPERS, CIRCULAR + "9"))
    if route in ("QUICK", "SIMPLIFIED", "ABOVE_LIMIT"):
        listed = bool(case.claimant) and case.facts.get("heirs_complete") == "yes"
        out.append(item("R12", "ACTION", listed, CIRCULAR + "8", count=len(case.heirs)))
    if route == "UPDATE_DETAILS" and case.facts.get("signature_changed") in ("yes", "unknown"):
        out.append(item("R07", "ACTION", "bank_attestation" in case.attached, MASTER + "162", paper="bank_attestation"))
    if front and case.facts.get("company_changed") in ("yes", "unknown"):
        out.append(item("R14", "ACTION", "company_checked" in case.attached, None, paper="company_checked"))
    return out


def evaluate(data, today=None):
    today = today or date.today()
    case = Case(data)
    facts = case.facts
    front, back, death = case.find("share_certificate"), case.find("share_certificate", "back"), case.find("death_certificate")

    shares = confirmed(front, "number_of_shares") or shares_from_ranges(confirmed(front, "distinctive_ranges"))
    value = value_paise(shares_today(facts, shares), facts.get("price_paise"))
    route = decide_route(facts, value, (case.claimant or {}).get("relation"))
    code = route["code"]

    items = check_reading(case) + check_certificate(case, front, back) + check_details(case, front, today)
    owner_ids = [d for d in case.documents if d["role"] == "holder" and d["type"] in ID_TYPES]
    if front and death:
        items += check_names(case, front, death, "holder")
    elif front and owner_ids and facts.get("owner_alive") == "yes":
        items += check_names(case, front, owner_ids[0], "holder")
    claimant_id = next((d for d in case.documents if d["role"] == "claimant" and d["type"] in ID_TYPES), None)
    account = case.find("client_master_list")
    if claimant_id and account:
        items += check_names(case, claimant_id, account, "claimant")
    items += check_papers(case, code, front)

    if facts.get("certificate_lost") == "yes":
        items.append(item("R13", "BLOCK", False, MASTER + "54"))
    elif code == "PROFESSIONAL":
        items.append(item("R21", "BLOCK", False, CIRCULAR + "5" if route["reason"] == "dispute" else None, reason=route["reason"]))
    if code == "NEED_PRICE" and facts.get("traded") == "no":
        items.append(item("R23", "BLOCK", False, None))
    elif code in ("NEED_ANSWERS", "NEED_PRICE"):
        items.append(item("R20", "BLOCK", False, None, reason=route.get("reason", "price")))
    if code in ("QUICK", "SIMPLIFIED", "ABOVE_LIMIT"):  # the value picks between these three, so the count must be right
        if count_may_differ(facts):
            items.append(item("R22", "BLOCK", bool(facts.get("shares_now")), None, document_id=front["id"] if front else None))
        elif facts.get("shares_changed") != "no":
            items.append(item("R20", "BLOCK", False, None, reason="shares_changed"))
    if not front and code != "PROFESSIONAL" and not any(i["key"] == "R11:share_certificate" for i in items):
        items.append(item("R11", "ACTION", False, CIRCULAR + "7", "share_certificate", paper="share_certificate"))
    if facts.get("location") == "iepf":
        items.append(item("R15", "INFO", True, "Economic Advisory Council working paper on IEPFA, 2026, Box 2"))
    if facts.get("location") in (None, "unknown") and code != "PROFESSIONAL":
        items.append(item("R19", "INFO", True, None))
    priced = parse_date(facts.get("price_date"))
    if code in ("QUICK", "SIMPLIFIED", "ABOVE_LIMIT") and (not priced or (today - priced).days > 3):
        items.append(item("R16", "INFO", True, CIRCULAR + "6"))

    open_items = [i for i in items if not i["done"] and i["severity"] != "INFO"]
    order = {"BLOCK": 0, "ACTION": 1, "INFO": 2}
    items.sort(key=lambda i: (i["done"], order[i["severity"]]))
    return {
        "route": {**route, "value_paise": value},
        "items": items,
        "open_items": len(open_items),
        "ready": not open_items and code in SIGNABLE,
    }
