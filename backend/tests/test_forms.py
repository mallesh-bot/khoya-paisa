import io
from datetime import date
from pathlib import Path

import pytest
from docx import Document

from app.core.rules import evaluate
from app.docs.forms import available_drafts, make_draft
from tests.test_rules import fixed_case

GOLDEN = Path(__file__).parent / "golden"
TODAY = date(2026, 12, 25)


def words(data):
    doc = Document(io.BytesIO(data))
    parts = [p.text for s in doc.sections for p in s.header.paragraphs + s.footer.paragraphs]
    parts += ["".join(t.text or "" for t in b.iter() if t.tag.endswith("}t")) for b in doc.element.body]
    return "\n".join(x for x in parts if x) + "\n"


def draft(case, code):
    return words(make_draft(code, case, evaluate(case, TODAY), is_sample=True))


def test_the_sample_file_has_exactly_these_papers():
    case = fixed_case()
    assert available_drafts(case, evaluate(case, TODAY)) == ["D2", "D3", "D4", "D5", "D6"]


@pytest.mark.parametrize("code", ["D1", "D2", "D3", "D4", "D5", "D6", "D7"])
def test_draft_matches_the_approved_sample_word_for_word(code):
    path = GOLDEN / f"{code}.txt"
    text = draft(fixed_case(), code)
    if not path.exists():
        GOLDEN.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        pytest.fail(f"Wrote {path.name}. Read it, then run the tests again.")
    assert text == path.read_text(encoding="utf-8")


def test_every_page_says_draft_and_not_legal_advice():
    for code in ("D2", "D3", "D4", "D5", "D6"):
        text = draft(fixed_case(), code)
        assert "Draft. Review before signing." in text and "not legal advice" in text and "SPECIMEN" in text


def test_nothing_but_the_letter_is_offered_before_the_file_is_ready():
    case = fixed_case()
    case["facts"]["location"] = "unknown"
    case["documents"] = [d for d in case["documents"] if d["id"] != "owner_licence"]
    assert available_drafts(case, evaluate(case, TODAY)) == ["D1"]


def test_unconfirmed_details_print_as_a_blank_and_never_leak():
    case = fixed_case()
    folio = next(d for d in case["documents"] if d["id"] == "certificate_front")["fields"]["folio_number"]
    folio["confirmed"], folio["value"] = False, "SECRET-GUESS"
    text = draft(case, "D1")
    assert "SECRET-GUESS" not in text and "______" in text


def test_small_claims_use_the_quick_form_and_large_ones_name_the_succession_paper():
    case = fixed_case()
    case["facts"]["price_paise"] = 2000
    assert "Quick Transmission Processing" in draft(case, "D2")
    case = fixed_case()
    case["facts"].update(price_paise=41250000, succession_paper="legal_heirship")
    assert "☑ Legal Heirship Certificate" in draft(case, "D4")


def test_a_court_paper_means_other_heirs_do_not_sign():
    case = fixed_case()
    case["facts"].update(price_paise=41250000, succession_paper="probate")
    text = draft(case, "D4")
    assert "Signature(s) of Non-Claimant" not in text


def test_owner_alive_file():
    case = fixed_case()
    case["facts"].update(owner_alive="yes", signature_changed="no")
    case["documents"] = [d for d in case["documents"] if d["type"] in ("share_certificate", "driving_licence")]
    case["documents"].append({**next(d for d in fixed_case()["documents"] if d["id"] == "owner_licence"), "id": "second", "type": "passport"})
    result = evaluate(case, TODAY)
    assert result["ready"], [i for i in result["items"] if not i["done"]]
    assert available_drafts(case, result) == ["D5", "D8", "D6"]
    assert "My name is written differently" in draft(case, "D5") and "ISR-2" in draft(case, "D8")


def test_heirs_never_swear_to_someone_elses_address():
    text = draft(fixed_case(), "D4")
    sworn = next(line for line in text.splitlines() if line.startswith("I/We Kondapalli Arun"))
    assert "Lake View" not in sworn and "Part D" in sworn
    assert "18 Station Road" in text and "Lake View" in text


def test_the_registrar_letter_is_offered_when_the_count_or_price_is_unknown():
    for facts in ({"shares_changed": "unknown"}, {"shares_changed": "yes"}, {"traded": "no", "price_paise": None}):
        case = fixed_case()
        case["facts"].update(facts)
        assert available_drafts(case, evaluate(case, TODAY)) == ["D1"]


def test_forms_show_todays_count_and_the_count_on_the_paper():
    case = fixed_case()
    case["facts"].update(shares_changed="yes", shares_now=1500)
    assert "1500 (500 on the certificate)" in draft(case, "D2")
    case["facts"]["shares_now"] = 500
    assert "on the certificate)" not in draft(case, "D2")
