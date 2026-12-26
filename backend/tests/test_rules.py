"""One passing and one failing case for each rule."""
from datetime import date

import pytest

from app.core.rules import evaluate, shares_from_ranges
from app.sample import as_case

TODAY = date(2026, 12, 25)


def fixed_case():
    """The sample family with every problem fixed."""
    case = as_case(extra=("owner_licence", "client_master_list"))
    case["facts"]["price_date"] = "2026-12-24"
    put(case, "certificate_front", number_of_shares=500)
    return case


def doc(case, doc_id):
    return next(d for d in case["documents"] if d["id"] == doc_id)


def put(case, doc_id, **values):
    for name, value in values.items():
        doc(case, doc_id)["fields"][name] = {"id": f"{doc_id}.{name}", "value": value, "read": value, "latin": None, "confirmed": True, "bbox": None}


def drop(case, doc_id):
    case["documents"].remove(doc(case, doc_id))


def add(case, doc_id, kind, role, **values):
    case["documents"].append({"id": doc_id, "type": kind, "side": "front", "role": role, "status": "done", "fields": {}})
    put(case, doc_id, **values)


def run(case):
    return evaluate(case, TODAY)


def open_codes(result):
    return sorted(i["code"] for i in result["items"] if not i["done"] and i["severity"] != "INFO")


def test_sample_family_starts_with_exactly_three_things_to_fix():
    result = run(as_case())
    assert open_codes(result) == ["R02", "R08", "R11"]
    assert result["open_items"] == 3 and not result["ready"]
    assert result["route"]["code"] == "SIMPLIFIED" and result["route"]["value_paise"] == 20625000


def test_fixing_all_three_makes_it_ready():
    result = run(fixed_case())
    assert open_codes(result) == [] and result["ready"]


def test_r01_unconfirmed_detail_blocks():
    case = fixed_case()
    doc(case, "certificate_front")["fields"]["folio_number"]["confirmed"] = False
    result = run(case)
    assert open_codes(result) == ["R01"] and not result["ready"]


def test_r02_any_paper_that_does_not_carry_the_name_is_not_support():
    case = fixed_case()
    put(case, "owner_licence", name="Peter D'Souza")
    assert "R02" in open_codes(run(case))


def test_minor_mismatch_without_a_second_detail_needs_a_person():
    case = fixed_case()
    put(case, "death_certificate", relative_name="Someone Else", address="Elsewhere 110001")
    assert open_codes(run(case)) == ["R05"]
    case["reviews"] = {"holder:share_certificate:death_certificate": "same"}
    assert open_codes(run(case)) == []
    case["reviews"] = {"holder:share_certificate:death_certificate": "different"}
    assert open_codes(run(case)) == ["R06"]


def test_r03_marriage():
    case = fixed_case()
    case["facts"]["name_changed_by_marriage"] = "yes"
    put(case, "certificate_front", holder_name="LAKSHMI DEVI")
    put(case, "death_certificate", name="LAKSHMI KONDAPALLI")
    drop(case, "owner_licence")
    assert "R03" in open_codes(run(case))
    add(case, "m", "marriage_certificate", "holder")
    assert "R03" in open_codes(run(case)), "still needs an ID in the old name"
    add(case, "old", "photo_id", "holder", name="LAKSHMI DEVI")
    assert open_codes(run(case)) == []


def test_r04_other_name_change():
    case = fixed_case()
    put(case, "death_certificate", name="K VENKAT REDDY")
    put(case, "owner_licence", name="K VENKAT RAO")
    assert open_codes(run(case)) == ["R04"]
    add(case, "g", "gazette_notice", "holder")
    assert open_codes(run(case)) == []


def test_r06_different_person():
    case = fixed_case()
    put(case, "death_certificate", name="ANITA SHARMA")
    assert open_codes(run(case)) == ["R06"]


def test_claimant_names_are_compared_too():
    case = fixed_case()
    put(case, "client_master_list", name="PETER JOHN")
    assert open_codes(run(case)) == ["R06"]


def test_r07_signature_changed():
    case = fixed_case()
    case["facts"].update(owner_alive="yes", signature_changed="yes")
    assert "R07" in open_codes(run(case))
    case["attached"] = ["bank_attestation"]
    assert "R07" not in open_codes(run(case))


def test_r08_share_count():
    case = fixed_case()
    put(case, "certificate_front", number_of_shares=490)
    assert open_codes(run(case)) == ["R08"]


def test_r09_later_owner():
    case = fixed_case()
    put(case, "certificate_back", transfers=[{"date": "1995-01-01", "new_holder_name": "ANITA SHARMA", "new_folio_number": "A-1"}])
    assert open_codes(run(case)) == ["R09"]


def test_r10_back_missing():
    case = fixed_case()
    drop(case, "certificate_back")
    assert open_codes(run(case)) == ["R10"]


def test_r11_missing_paper_can_be_ticked():
    case = fixed_case()
    drop(case, "client_master_list")
    assert open_codes(run(case)) == ["R11"]
    case["attached"] = ["client_master_list"]
    assert open_codes(run(case)) == []


@pytest.mark.parametrize("change", [{"heirs": []}, {"facts": {"heirs_complete": "no"}}])
def test_r12_heirs(change):
    case = fixed_case()
    case["heirs"] = change.get("heirs", case["heirs"])
    case["facts"].update(change.get("facts", {}))
    assert open_codes(run(case)) == ["R12"]


def test_r13_lost_certificate_goes_to_a_professional():
    case = fixed_case()
    case["facts"]["certificate_lost"] = "yes"
    result = run(case)
    assert "R13" in open_codes(result) and result["route"]["code"] == "PROFESSIONAL" and not result["ready"]


def test_r14_company_changed():
    case = fixed_case()
    case["facts"]["company_changed"] = "yes"
    assert open_codes(run(case)) == ["R14"]
    case["attached"] = ["company_checked"]
    assert run(case)["ready"]


def test_r15_r16_r19_are_advice_and_never_block():
    case = fixed_case()
    case["facts"].update(location="iepf", price_date="2026-12-01")
    result = run(case)
    assert {"R15", "R16"} <= {i["code"] for i in result["items"]} and result["ready"]
    case["facts"]["location"] = "unknown"
    assert "R19" in {i["code"] for i in run(case)["items"]} and run(case)["ready"]


@pytest.mark.parametrize("died", ["2019-13-40", "2030-01-01", "1980-01-01"])
def test_r17_impossible_date(died):
    case = fixed_case()
    put(case, "death_certificate", date_of_death=died)
    assert open_codes(run(case)) == ["R17"]


def test_r17_bad_pan():
    case = fixed_case()
    put(case, "claimant_pan", id_number="ABC123")
    assert open_codes(run(case)) == ["R17"]


def test_r18_large_claims_need_a_succession_paper():
    case = fixed_case()
    case["facts"].update(price_paise=41250000)
    case["attached"] = ["succession_document"]
    assert open_codes(run(case)) == ["R18"]
    case["facts"]["succession_paper"] = "legal_heirship"
    assert run(case)["ready"]


@pytest.mark.parametrize("facts,code", [({"dispute": "unknown"}, "R20"), ({"price_paise": None}, "R20"), ({"dispute": "yes"}, "R21"), ({"nominee": "yes"}, "R21"), ({"owner_alive": None}, "R20")])
def test_when_a_file_cannot_be_made_the_reason_is_always_listed(facts, code):
    case = fixed_case()
    case["facts"].update(facts)
    result = run(case)
    assert open_codes(result) == [code] and result["open_items"] == 1


@pytest.mark.parametrize("answer", ["yes", "unknown"])
def test_r22_a_split_changes_the_value_and_the_route(answer):
    case = fixed_case()
    case["facts"]["shares_changed"] = answer
    assert open_codes(run(case)) == ["R22"]
    case["facts"]["shares_now"] = 5000
    result = run(case)
    assert result["route"]["value_paise"] == 5000 * 41250 and result["route"]["code"] == "ABOVE_LIMIT"
    assert "R22" not in open_codes(result) and "R18" in open_codes(result), "ten times the shares needs the full route"


def test_an_old_count_is_ignored_when_nothing_changed():
    case = fixed_case()
    case["facts"].update(shares_changed="no", shares_now=5000)
    assert run(case)["route"]["value_paise"] == 500 * 41250


def test_the_share_change_question_cannot_be_skipped():
    case = fixed_case()
    del case["facts"]["shares_changed"]
    result = run(case)
    assert open_codes(result) == ["R20"] and result["items"][0]["reason"] == "shares_changed"


def test_r23_no_market_price_is_not_a_dead_end():
    case = fixed_case()
    del case["facts"]["price_paise"]
    assert open_codes(run(case)) == ["R20"]
    case["facts"]["traded"] = "no"
    result = run(case)
    assert open_codes(result) == ["R23"] and not result["ready"]


def test_a_registrars_count_without_a_certificate_does_not_crash():
    case = fixed_case()
    drop(case, "certificate_front")
    case["facts"].update(shares_changed="yes", shares_now=5000)
    assert not run(case)["ready"]


def test_not_ready_always_means_something_is_listed():
    """Tries many answer combinations: the screen must never say "0 things to fix" and still refuse."""
    from itertools import product
    for alive, joint, nominee, dispute, price, front, death, changed, now in product(["yes", "no", "unknown"], ["yes", "no", "unknown"], ["yes", "no", "unknown"], ["yes", "no", "unknown"], [None, 100, 10**9], [0, 1], [0, 1], [None, "yes", "no"], [None, 5000]):
        case = fixed_case()
        case["facts"].update(owner_alive=alive, joint_holder_alive=joint, nominee=nominee, dispute=dispute, price_paise=price, shares_changed=changed, shares_now=now)
        if not front:
            drop(case, "certificate_front")
        if not death:
            drop(case, "death_certificate")
        result = run(case)
        assert result["ready"] == (result["open_items"] == 0)


def test_an_empty_case_is_never_ready():
    assert not run({"facts": {}, "heirs": [], "attached": [], "reviews": {}, "documents": []})["ready"]
    case = fixed_case()
    case["facts"].update(owner_alive="yes")
    case["documents"] = []
    case["attached"] = ["share_certificate"]
    assert not run(case)["ready"]


@pytest.mark.parametrize("ranges,total", [
    ([{"from": "0012501", "to": "0013000"}], 500), ([{"from": "1", "to": "100"}, {"from": "201", "to": "250"}], 150),
    ([{"from": "300", "to": "200"}], None), ([{"from": "", "to": "5"}], None), ([], None),
])
def test_share_counting(ranges, total):
    assert shares_from_ranges(ranges) == total
