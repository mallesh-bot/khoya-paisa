"""Which claim route applies. Pure code. See PRD section 8.3."""
import json
from pathlib import Path

LIMITS = json.loads((Path(__file__).parent / "limits.json").read_text(encoding="utf-8"))
QUICK = LIMITS["transmission"]["quick_paise"]
SIMPLIFIED = LIMITS["transmission"]["simplified_paise"]
IMMEDIATE_RELATIVES = {"parent", "spouse", "child", "parent_in_law"}
COURT_PAPERS = {"succession_certificate", "probate", "letter_of_administration", "court_decree"}
SIGNABLE = {"QUICK", "SIMPLIFIED", "ABOVE_LIMIT", "UPDATE_DETAILS", "SURVIVOR"}

PROFESSIONAL_REASONS = {
    "dispute": "The family or someone else disputes this claim.",
    "certificate_lost": "The original share certificate is lost.",
    "minor_heir": "One of the heirs is a minor or cannot manage their own affairs.",
    "foreign": "The owner died abroad, or an heir lives abroad.",
    "nominee": "The owner had registered a nominee.",
}


def value_paise(shares, price_paise):
    return shares * price_paise if shares and price_paise else None


def count_may_differ(facts):
    """After a split, bonus or merger the paper no longer shows how many shares the family has."""
    return facts.get("shares_changed") in ("yes", "unknown")


def shares_today(facts, on_paper):
    """The registrar's count when the number may have changed, otherwise the certificate's."""
    return (count_may_differ(facts) and facts.get("shares_now")) or on_paper


def decide_route(facts, value, claimant_relation=None):
    """First match wins. `facts` answers are "yes", "no", "unknown" or missing."""
    for key in ("dispute", "certificate_lost", "minor_heir", "foreign"):
        if facts.get(key) == "yes":
            return {"code": "PROFESSIONAL", "reason": key}
    alive = facts.get("owner_alive")
    if alive == "yes":
        return {"code": "UPDATE_DETAILS"}
    if alive != "no":
        return {"code": "NEED_ANSWERS", "reason": "owner_alive"}
    if facts.get("joint_holder_alive") == "yes":
        return {"code": "SURVIVOR"}
    if facts.get("nominee") == "yes":
        return {"code": "PROFESSIONAL", "reason": "nominee"}
    for key in ("joint_holder_alive", "nominee", "dispute", "certificate_lost", "minor_heir", "foreign"):
        if facts.get(key) != "no":
            return {"code": "NEED_ANSWERS", "reason": key}
    if value is None:
        return {"code": "NEED_PRICE"}
    if value <= QUICK and claimant_relation in IMMEDIATE_RELATIVES:
        return {"code": "QUICK", "limit_paise": QUICK}
    if value <= SIMPLIFIED:
        return {"code": "SIMPLIFIED", "limit_paise": SIMPLIFIED}
    return {"code": "ABOVE_LIMIT", "limit_paise": SIMPLIFIED}


def required_papers(route, facts):
    """Papers the family must supply. See PRD section 8.4."""
    if route == "SURVIVOR":
        return ["death_certificate"]
    if route == "UPDATE_DETAILS":
        return ["share_certificate"]
    if route not in ("QUICK", "SIMPLIFIED", "ABOVE_LIMIT"):
        return []
    papers = ["share_certificate", "death_certificate", "client_master_list"]
    if route == "QUICK":
        papers.append("relationship_proof")
    if route == "ABOVE_LIMIT" or (route == "SIMPLIFIED" and facts.get("succession_paper") in COURT_PAPERS | {"family_settlement"}):
        papers.append("succession_document")
    return papers


def required_drafts(route, facts):
    """Forms we prepare for this route."""
    paper = facts.get("succession_paper")
    court = paper in COURT_PAPERS
    if route == "QUICK":
        return ["D2"]
    if route == "SIMPLIFIED":
        if court:
            return ["D2"]
        return ["D2", "D3"] + ([] if paper == "family_settlement" else ["D4"])
    if route == "ABOVE_LIMIT":
        return ["D2"] + ([] if court else ["D3"]) + ["D4"]
    return []
