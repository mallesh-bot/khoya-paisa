import pytest

from app.core.route import QUICK, SIMPLIFIED, decide_route, required_drafts, required_papers

DIED = dict(owner_alive="no", joint_holder_alive="no", nominee="no", dispute="no", certificate_lost="no", minor_heir="no", foreign="no")


@pytest.mark.parametrize("value,relation,expected", [
    (QUICK - 1, "child", "QUICK"), (QUICK, "child", "QUICK"), (QUICK + 1, "child", "SIMPLIFIED"),
    (QUICK, "sibling", "SIMPLIFIED"),
    (SIMPLIFIED - 1, "child", "SIMPLIFIED"), (SIMPLIFIED, "child", "SIMPLIFIED"), (SIMPLIFIED + 1, "child", "ABOVE_LIMIT"),
    (None, "child", "NEED_PRICE"),
])
def test_value_limits(value, relation, expected):
    assert decide_route(DIED, value, relation)["code"] == expected


@pytest.mark.parametrize("change,expected", [
    ({"dispute": "yes"}, "PROFESSIONAL"), ({"certificate_lost": "yes"}, "PROFESSIONAL"),
    ({"minor_heir": "yes"}, "PROFESSIONAL"), ({"foreign": "yes"}, "PROFESSIONAL"), ({"nominee": "yes"}, "PROFESSIONAL"),
    ({"owner_alive": "yes"}, "UPDATE_DETAILS"), ({"joint_holder_alive": "yes"}, "SURVIVOR"),
    ({"owner_alive": "unknown"}, "NEED_ANSWERS"), ({"nominee": "unknown"}, "NEED_ANSWERS"), ({"dispute": "unknown"}, "NEED_ANSWERS"),
])
def test_answers_decide_before_value(change, expected):
    assert decide_route({**DIED, **change}, 5000, "child")["code"] == expected


def test_a_dispute_wins_even_if_the_owner_is_alive():
    assert decide_route({**DIED, "owner_alive": "yes", "dispute": "yes"}, None)["code"] == "PROFESSIONAL"


@pytest.mark.parametrize("route,paper,papers,drafts", [
    ("QUICK", "none", {"relationship_proof"}, ["D2"]),
    ("SIMPLIFIED", "none", set(), ["D2", "D3", "D4"]),
    ("SIMPLIFIED", "probate", {"succession_document"}, ["D2"]),
    ("SIMPLIFIED", "family_settlement", {"succession_document"}, ["D2", "D3"]),
    ("ABOVE_LIMIT", "will", {"succession_document"}, ["D2", "D3", "D4"]),
    ("ABOVE_LIMIT", "legal_heirship", {"succession_document"}, ["D2", "D3", "D4"]),
    ("ABOVE_LIMIT", "court_decree", {"succession_document"}, ["D2", "D4"]),
])
def test_paper_grid(route, paper, papers, drafts):
    facts = {**DIED, "succession_paper": paper}
    assert set(required_papers(route, facts)) == {"share_certificate", "death_certificate", "client_master_list"} | papers
    assert required_drafts(route, facts) == drafts
