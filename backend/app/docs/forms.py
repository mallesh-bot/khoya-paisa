"""Editable Word drafts. D2, D3 and D4 follow the formats in SEBI's circular of 23 July 2026 word for word.

Only confirmed details are used. Anything missing prints as a blank line, never a guess.
"""
import io
from datetime import date

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor

from ..core.route import COURT_PAPERS, count_may_differ, required_drafts, required_papers, shares_today
from ..core.rules import Case, confirmed

BLANK = "______________________________"
DRAFTS = {
    "D1": ("Letter to the company's registrar", "letter-to-registrar"),
    "D2": ("Request to transfer the shares to the family", "transmission-request"),
    "D3": ("Indemnity bond", "indemnity-bond"),
    "D4": ("Affidavit and no objection from all heirs", "affidavit-and-no-objection"),
    "D5": ("Letter explaining the name difference", "name-difference-letter"),
    "D6": ("Checklist and signing order", "checklist"),
    "D7": ("Details for government form IEPF-5", "iepf-5-details"),
    "D8": ("Details for forms ISR-1 and ISR-2", "isr-details"),
}
RELATIONS = {"spouse": "Spouse", "child": "Child", "parent": "Parent", "parent_in_law": "Parent-in-law", "sibling": "Brother or sister", "grandchild": "Grandchild", "other": "Other"}
PAPERS = {
    "share_certificate": "Original share certificate", "death_certificate": "Death certificate, attested copy or copy with a QR code",
    "client_master_list": "Latest Client Master List of the claimant's demat account, self-attested",
    "relationship_proof": "Proof of relationship with the owner, self-attested", "succession_document": "Succession document",
}


def available_drafts(data, result):
    """D1 helps when facts are missing, so it is offered early. Everything else waits until the file is ready."""
    case = Case(data)
    facts, codes = case.facts, []
    if case.find("share_certificate") and (facts.get("location") in (None, "unknown") or "unknown" in (facts.get("nominee"), facts.get("company_changed"))
                                           or count_may_differ(facts) or facts.get("traded") == "no"):
        codes.append("D1")
    if result["ready"]:
        route = result["route"]["code"]
        codes += required_drafts(route, facts)
        if any(i["code"] == "R02" for i in result["items"]):
            codes.append("D5")
        if facts.get("location") == "iepf":
            codes.append("D7")
        if route == "UPDATE_DETAILS":
            codes.append("D8")
        codes.append("D6")
    return codes


def make_draft(code, data, result, is_sample=False):
    facts = Details(data, result)
    paper = Paper(DRAFTS[code][0], is_sample)
    globals()[f"_{code.lower()}"](paper, facts)
    return paper.save()


def nice_date(text):
    try:
        d = date.fromisoformat(text or "")
    except ValueError:
        return text or BLANK
    return f"{d.day} {d:%B %Y}"


class Details:
    """Confirmed details only, ready to print."""

    def __init__(self, data, result):
        case = Case(data)
        front, death = case.find("share_certificate"), case.find("death_certificate")
        self.case, self.facts, self.route, self.items = case, case.facts, result["route"]["code"], result["items"]
        self.company = confirmed(front, "company_name") or BLANK
        self.folio, self.certificate = confirmed(front, "folio_number") or BLANK, confirmed(front, "certificate_number") or BLANK
        self.shares, self.ranges = confirmed(front, "number_of_shares") or BLANK, confirmed(front, "distinctive_ranges") or []
        today = shares_today(case.facts, self.shares)
        if today != self.shares:  # say both, because the numbers on the paper only cover the old count
            self.shares = f"{today} ({self.shares} on the certificate)"
        self.owner = confirmed(front, "holder_name") or BLANK
        full = confirmed(death, "name")
        self.owner_full = full or self.owner
        self.owner_both = f"{self.owner} (written as {full} in the death certificate)" if full and full.upper() != self.owner.upper() else self.owner
        self.owner_address = confirmed(front, "holder_address") or BLANK
        self.died = nice_date(confirmed(death, "date_of_death"))
        self.claimant = case.claimant or {}
        self.claimant_name = self.claimant.get("name") or BLANK
        self.claimant_address = self.claimant.get("address") or BLANK
        self.claimant_pan = confirmed(case.find("pan", role="claimant"), "id_number") or BLANK
        self.heirs = case.heirs
        self.paper = case.facts.get("succession_paper")
        self.court = self.paper in COURT_PAPERS

    def holdings(self):
        ranges = self.ranges or [{"from": BLANK, "to": BLANK}]
        spans = "\n".join(f"From: {r['from']}\nTo: {r['to']}" for r in ranges)
        return spans


class Paper:
    def __init__(self, title, is_sample):
        self.doc = Document()
        section = self.doc.sections[0]
        section.page_width, section.page_height = Cm(21), Cm(29.7)
        section.left_margin = section.right_margin = Cm(2.2)
        section.top_margin = section.bottom_margin = Cm(2)
        style = self.doc.styles["Normal"]
        style.font.name, style.font.size = "Times New Roman", Pt(11)
        style.paragraph_format.space_after = Pt(6)
        self.doc.core_properties.title, self.doc.core_properties.author = title, "Khoya Paisa draft"
        self._line(section.header.paragraphs[0], "Draft. Review before signing." + (" SPECIMEN: a fictional sample family." if is_sample else ""))
        self._line(section.footer.paragraphs[0], "Prepared with Khoya Paisa. This is not legal advice. Please have a company secretary, accountant or lawyer review it before you sign.")

    @staticmethod
    def _line(paragraph, text):
        run = paragraph.add_run(text)
        run.font.size, run.font.color.rgb = Pt(8.5), RGBColor(0x56, 0x64, 0x5D)
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER

    def title(self, text, *smaller):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(text)
        run.bold, run.font.size = True, Pt(14)
        for line in smaller:
            q = self.doc.add_paragraph(line)
            q.alignment = WD_ALIGN_PARAGRAPH.CENTER

    def part(self, text):
        p = self.doc.add_paragraph()
        p.paragraph_format.space_before, p.paragraph_format.keep_with_next = Pt(10), True
        p.add_run(text).bold = True

    def text(self, *lines):
        for line in lines:
            self.doc.add_paragraph(line)

    def numbered(self, lines):
        for i, line in enumerate(lines, 1):
            p = self.doc.add_paragraph(f"{i}. {line}")
            p.paragraph_format.left_indent, p.paragraph_format.first_line_indent = Cm(0.8), Cm(-0.8)

    def table(self, head, rows):
        table = self.doc.add_table(rows=1 if head else 0, cols=len(head or rows[0]))
        table.style = "Table Grid"
        for cell, text in zip(table.rows[0].cells if head else [], head or []):
            cell.paragraphs[0].add_run(text).bold = True
        for row in rows:
            for cell, text in zip(table.add_row().cells, row):
                cell.text = str(text)
        for row in table.rows:
            if head and head[0] in ("S. No.", ""):
                row.cells[0].width = Cm(1.2)
            for cell in row.cells:
                for p in cell.paragraphs:
                    p.paragraph_format.space_after = Pt(2)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)

    def save(self):
        out = io.BytesIO()
        self.doc.save(out)
        return out.getvalue()


def tick(on):
    return "☑" if on else "☐"


THUMB = "Note: Where any person required to sign this document is unable to sign, he/she may affix his/her left thumb impression in lieu of signature."


def _address_block(p, d):
    p.text("To:", d.company, "Registrar and Share Transfer Agent", BLANK, f"Date: {BLANK}")


def _holding_table(p, d):
    p.table(["S. No.", "Company / Fund Name with Scheme Name", "Folio No. / DP-Client ID", "No. of Securities / Units / Shares Held", "Certificate Number (for physical shares / securities)", "Distinctive Numbers (for physical shares / securities)"],
            [["1", d.company, d.folio, d.shares, d.certificate, d.holdings()]])


def _heir_rows(heirs, address=True):
    rows = [[h["name"], *([h["address"] or BLANK] if address else []), h["age"] or "____", RELATIONS[h["relation"]]] for h in heirs]
    return rows or [[BLANK] * (4 if address else 3)]


def _d1(p, d):
    p.title("Request for the status of a folio")
    _address_block(p, d)
    p.text(f"Subject: Folio {d.folio}, certificate {d.certificate}, held by {d.owner}", "Dear Sir or Madam,",
           "My family holds the paper share certificate described below. We would like to put the records in order and need your help.")
    _holding_table(p, d)
    p.text("Please confirm:")
    p.numbered([
        "whether the shares are still in this folio, and how many shares it holds today after any bonus, split or merger;",
        "whether the shares or any dividends have been moved to the Investor Education and Protection Fund, and on what date;",
        "whether a nominee is registered for this folio;",
        "the present name of the company, if it has changed;",
        "the address and signature on record, and whether they need to be updated; and",
        "the forms and papers you need from us.",
    ])
    p.text("A self-attested copy of my identity proof is enclosed.", "Yours faithfully,", "", f"Signature: {BLANK}", f"Name: {d.claimant_name}", f"Address: {d.claimant_address}", f"Phone and email: {BLANK}")


def _d2(p, d):
    (_d2_quick if d.route == "QUICK" else _d2_standard)(p, d)


REQUEST_FACTS = ["DP ID / Client ID / Folio No.", "Deceased Holder Name:", "Claimant Name", "Claimant PAN / PEKRN (Mention only number)"]
RESPONSIBILITY = (
    "I/We confirm that the above documents have been submitted and that the information, facts, and particulars furnished by me/us in this undertaking and the accompanying documents are true, correct, and complete to the best of my/our knowledge and belief, and no material information / fact has been concealed or misrepresented therein.",
    "I/We further undertake and confirm that in the event any information, declaration, or document furnished by me/us herein is subsequently found to be false, incorrect, incomplete, forged, or fraudulent, the responsibility and liability for resolving the resultant discrepancy, dispute, or claim – including any consequential loss, cost, or legal action – shall rest solely and exclusively with me/us, the claimant(s), and I/We shall keep the Company/AMC/RTA/Depository Participant fully indemnified and harmless against any loss, claim, demand, or liability arising directly or indirectly therefrom.",
)


def _d2_standard(p, d):
    p.title("Transmission Request Form (For Transmission under other than QTP Category)", "(For Transmission of Securities / Units on death of the Sole holder / all holders)", "Annexure-3 to SEBI circular dated July 23, 2026")
    _address_block(p, d)
    p.part("Part A – Claimant and Deceased Holder information")
    p.table(None, list(zip(REQUEST_FACTS, [d.folio, d.owner_both, d.claimant_name, d.claimant_pan])))
    p.part("Part B – Details of Securities")
    p.text("I/We, the Nominee / Legal Heir / Claimant of the above referred deceased investor(s), hereby inform you about the demise of the above-mentioned security/unit holder(s) and request you to transmit the securities/units held by the deceased security/unit holder(s) as listed below in my/our favor in my/our capacity as "
           "☐ Nominee(s) ☑ Legal Heir ☐ Successor to the Estate of the deceased ☐ Administrator of the Estate of the deceased")
    _holding_table(p, d)
    p.part("Part E – Declaration and Responsibility Clause")
    p.text(*RESPONSIBILITY)
    p.text(f"Claimant Signature: {BLANK}", f"Date: {BLANK}", f"Place: {BLANK}", THUMB)
    p.part("Documents checklist to be annexed along with the transmission request form.")
    rows = ["Original Transmission Request Form (duly filled and signed)", "Self-attested copy of Latest Client Master List (CML) of claimants' demat account", "Self-attested copy of Verifiable Death Certificate of the deceased holder",
            "Original Security Certificate / Copy of Statement of Account (if applicable)"]
    if "D3" in required_drafts(d.route, d.facts):
        rows.append("Notarised indemnity bond indemnifying the RTA / listed entity/AMC as may be applicable")
    if "D4" in required_drafts(d.route, d.facts):
        rows.append("Notarised affidavit cum NOC from all legal heirs, confirming identification and claim of legal ownership to the securities and no objection")
    if "succession_document" in required_papers(d.route, d.facts):
        rows.append(f"Succession document: {(d.paper or '').replace('_', ' ')}")
    p.table(["S. No.", "Document Submitted", "Remarks"], [[i, r, "☐"] for i, r in enumerate(rows, 1)])
    p.text("Part C (contact and bank details) and Part D (joint holders) of the official form apply only to units held in statement of account or to claims by nominees, so they are left out here.")


def _d2_quick(p, d):
    relation = d.claimant.get("relation")
    p.title("Transmission Request Form-cum-Undertaking for Quick Transmission Processing (QTP)", "Where No Nominee is Registered", "(To be submitted on Plain Paper)", "Annexure-2 to SEBI circular dated July 23, 2026")
    _address_block(p, d)
    p.part("PART A – CLAIMANT AND DECEASED HOLDER INFORMATION")
    kinds = " ".join(f"{tick(relation == key)} {text}" for key, text in (("parent", "Parent"), ("spouse", "Spouse"), ("child", "Child"), ("parent_in_law", "Parent-in-law")))
    p.table(None, list(zip([*REQUEST_FACTS, "Category of Claimant"], [d.folio, d.owner_both, d.claimant_name, d.claimant_pan, kinds])))
    p.part("PART B – TRANSMISSION REQUEST FORM")
    p.text("I, the claimant named hereinabove, hereby inform you about the demise of the above-mentioned security/unit holder(s) and request you to transmit the securities/units held by the deceased security/unit holder(s) in my favor in my capacity as "
           "☑ Legal Heir ☐ Successor to the Estate of the deceased ☐ Administrator of the Estate of the deceased")
    p.part("PART C – UNDERTAKING")
    p.text(f"I/We {d.claimant_name}, legal heir(s) of Late Mr./Ms. {d.owner_both} (\"Name of the Deceased Holder\"), residing at {d.claimant_address} do hereby state and undertake as under:",
           "1. The deceased holder held the following securities / MF unit holdings in his/her name as sole/single holder:")
    _holding_table(p, d)
    p.text("2. Above referred deceased holder died without registering any nominee.",
           "3. That I/We are the legal heir(s) of the deceased as per the details in the below table and that we are the only legal heirs/legatees of the deceased holder.")
    p.table(["Name of the Legal Heir(s)*", "Age", "Relationship with the deceased"], _heir_rows(d.heirs, address=False))
    p.text(f"Therefore, I/We, the Legal Heir(s)/Claimant(s), have approached {d.company} (Name of the Company / AMC / RTA / DP / Depository) with a request to transmit the aforesaid securities in the name of the undersigned, Mr./Ms. {d.claimant_name} [Name(s) of the legal heir(s)/claimant(s)], on my/our behalf.")
    p.part("PART E – DECLARATION AND RESPONSIBILITY CLAUSE")
    p.text(*RESPONSIBILITY)
    p.text(f"Claimant(s) Signature: {BLANK}", f"Date: {BLANK}", f"Place: {BLANK}", THUMB)


def _asset_type(p):
    p.part("ASSET TYPE – TICK AS APPLICABLE")
    p.text("Securities (Shares / Debentures / Bonds / Mutual Fund units etc.) held in:", "☑ Physical mode / Statement of Account (SOA)   ☐ Demat mode")


def _bond_table(p, d, last):
    p.table(["S. No.", "Name of Company / Mutual Fund Scheme", "Client ID / DP ID / Folio No. / Certificate No.", "Distinctive No. (if applicable)", last],
            [["1", d.company, f"Folio {d.folio}\nCertificate {d.certificate}", d.holdings(), d.shares]])


def _d3(p, d):
    p.text("To be submitted on Non-Judicial Stamp Paper of appropriate value, as applicable in the relevant State where the claimant resides. To be executed in the presence of a Notary Public / Judicial Magistrate First Class (JMFC) / Gazetted Officer.")
    p.title("BOND OF INDEMNITY", "For Transmission of Securities / Mutual Fund Units upon demise of Sole Holder / All Holders who died without registering a Nominee", "Annexure-4 to SEBI circular dated July 23, 2026",
            "To be furnished jointly or severally, as may be applicable, by all Legal Heir(s), including the Claimant(s)")
    _asset_type(p)
    p.part("PART A – DETAILS OF HOLDING")
    p.text("I/We do hereby solemnly affirm and state on oath as follows:",
           f"That Mr./Ms. {d.owner_both} (\"Name of the deceased security/unit holder\") was the sole holder of the following securities / mutual fund units:")
    _bond_table(p, d, "No. of Securities / Units/shares Held")
    p.part("PART B – BASIS OF SUCCESSION & DETAILS OF LEGAL HEIR(S)")
    p.text(f"That the aforesaid deceased holder died on {d.died}, without registering any nominee, leaving behind him/her the following persons as the only surviving legal heirs, according to the laws of:",
           f"{tick(d.paper != 'will')} Intestate succession by which the deceased was governed at the time of his/her death.", f"{tick(d.paper == 'will')} Testamentary succession – i.e., under a Will of the deceased.")
    p.table(["Name of Legal Heir(s) / Claimant(s)*", "Address & Contact Details", "Age", "Relationship with the Deceased"], _heir_rows(d.heirs))
    p.text("*If any of the Legal Heir(s) other than claimant has expired, verifiable death certificate should be submitted for such deceased Legal Heir(s) also.")
    p.part("PART C – REQUEST & INDEMNITY")
    p.text(
        f"Therefore, I/We, the Legal Heir(s)/Claimant(s) and deponent(s) herein, have approached {d.company} (Name of the Listed Company / Issuer / AMC / RTA / Depository Participant / Depository) with a request to transfer/transmit the aforesaid securities/units in the name of the undersigned Mr./Ms. {d.claimant_name} [Name(s) of the legal heir(s)/claimant(s)] (#), on my/our behalf, without insisting on production of a Succession Certificate / Probate of Will / Letter of Administration or any Court Order, for which we execute this indemnity as herein contained, relying on the information given by us and believing the same to be true.",
        "In consideration of my/our request to transfer/transmit the above-said securities/units to the name of the undersigned legal heir(s)/claimant(s) named above (#), I/We hereby jointly and severally agree and undertake to indemnify and keep indemnified, saved, defended and held harmless the said Listed Company/Issuer/AMC and its RTA/Depository Participant/Depository, and their respective successors and assigns, at all times hereafter, against all losses, costs, claims, actions, demands, risks, charges, expenses, damages, and liabilities whatsoever, which they may suffer and/or incur by reason of transferring/transmitting the said securities/units as aforesaid, at my/our request, to the undersigned legal heir(s)/claimant(s), without insisting on production of a Succession Certificate / Probate of Will / Letter of Administration or any Court Order (of competent jurisdiction).",
        "This indemnity shall be binding on me/us, our respective heirs, executors, administrators, and legal representatives, and shall remain in full force and effect irrespective of whether the asset transmitted is a security or a mutual fund unit, or both.",
        "I/We declare that, to the best of my/our knowledge and belief, there is no pending dispute, litigation or competing claim amongst the legal heir(s) and claimant(s) in relation to the aforesaid securities/units or the succession thereof.")
    p.part("PART D – EXECUTION")
    p.text("IN WITNESS WHEREOF the said", f"1) Mr./Ms. Name: {BLANK} Signature: {BLANK} (Name & signature of witness),", f"2) Mr./Ms. Name: {BLANK} Signature: {BLANK} (Name & signature of witness),",
           "have hereunto set their respective hands and seals this ______ day of ______________. Signed and delivered by the said legal heir(s).")
    p.table(["Name of the Legal Heir(s) / Claimant(s)", "Signature of the Legal Heir(s) / Claimant(s)"], [[f"{i}. {h['name']}", "X"] for i, h in enumerate(d.heirs, 1)] or [["1.", "X"]])
    p.text(THUMB)
    p.part("PART E – ATTESTATION BY NOTARY")
    p.text("Signed before me,", f"At: {BLANK}", f"On (date): {BLANK}", f"Signature of Notary: {BLANK}", f"Official Stamp, Seal & Registration No. of Notary: {BLANK}")


def _d4(p, d):
    claimants, others = [h for h in d.heirs if h["is_claimant"]], [h for h in d.heirs if not h["is_claimant"]]
    p.text("To be executed on Non-Judicial Stamp Paper of appropriate value (as applicable in the relevant State where the claimant resides) and notarized / attested by a Gazetted Officer / Judicial Magistrate First Class (JMFC)")
    p.title("AFFIDAVIT-CUM-NO OBJECTION DECLARATION", "For Transmission of Securities / Mutual Fund Units upon demise of Sole Holder / All Holders who died without registering a Nominee", "Annexure-5 to SEBI circular dated July 23, 2026",
            "To be furnished jointly or severally, as may be applicable, by the Claimant(s) and all Non-Claimant Legal Heir(s)")
    _asset_type(p)
    p.part("PART A – DEPONENT(S)")
    signers = claimants if d.court else d.heirs
    names = ", ".join(h["name"] for h in signers) or BLANK
    lives = d.claimant_address if len(signers) == 1 else "the addresses given against our names in Part D"  # sworn on oath, so never one address for all
    p.text(f"I/We {names}, son(s)/daughter(s)/legal heir(s) of Late Mr. / Mrs. {d.owner_both}, residing at {lives}, do hereby solemnly affirm and state on oath as under:")
    p.part("PART B – DECLARATIONS")
    basis = ""
    if d.route == "ABOVE_LIMIT":
        options = (("succession_certificate", "Succession Certificate"), ("probate", "Probate of Will"), ("will", "Will"), ("letter_of_administration", "Letter of Administration"), ("legal_heirship", "Legal Heirship Certificate"), ("court_decree", "Court Decree"))
        basis = " " + " ".join(f"{tick(d.paper == key)} {text}" for key, text in options) + " ☐ Law of Intestate Succession"
    p.numbered([
        "The above-mentioned deceased holder held the securities/units described in Part C in his/her name as the sole holder.",
        f"The deceased holder died on {d.died} without registering any nominee.",
        "Basis of succession (applicable only for cases above threshold category):" + (basis or " Not applicable."),
        "A copy of the applicable document referred to above is enclosed herewith.",
        "The persons named in Part D are the only legal heir(s)/legatee(s) of the deceased.",
        "Where any legal heir named herein is a minor, such minor is represented by his/her natural / legal guardian.",
        "The claimant(s) named in Part E have applied for transmission of the said securities/units in their favour.",
        "I/We declare that, to the best of my/our knowledge and belief, there is no pending dispute, litigation or competing claim amongst the legal heir(s) and claimant(s) in relation to the aforesaid securities/units or the succession thereof.",
        "I/We, being the non-claimant legal heir(s) named in Part D and do hereby voluntarily and unconditionally relinquish and renounce all rights, title, interest, and claim, present or future, in the said securities/units in favor of the claimant(s) and shall have no claim whatsoever thereto at any time hereafter.",
        "I/We have no objection whatsoever to the transmission of the said securities/units in favor of the claimant(s) named herein, and consent to such transmission being effected by the Listed Company/Issuer/AMC/RTA/Depository Participant/Depository.",
        "I/We declare that the statements made herein, and the documents enclosed herewith, are true and correct to the best of my/our knowledge and belief, and that nothing material has been concealed or misrepresented. I/We shall be solely responsible for resolving any issue, dispute, or claim that may arise should any statement or document furnished herein be found to be false, incorrect, or incomplete, and shall keep the Listed Company / Issuer / AMC / RTA / Depository Participant / Depository fully indemnified against any loss or liability arising therefrom.",
    ])
    p.part("PART C – DETAILS OF SECURITIES / UNITS")
    _bond_table(p, d, "No. of Securities / Units Held")
    heads = ["Address & Contact Details", "Age", "Relationship with Deceased"]
    p.part("PART D – DETAILS OF LEGAL HEIRS (INCLUDING NON-CLAIMANTS)")
    p.table(["Name of Legal Heir(s)", *heads], _heir_rows(d.heirs))
    p.part("PART E – DETAILS OF CLAIMANT(S)")
    p.table(["Name of Claimant", *heads], _heir_rows(claimants))
    p.part("PART F – VERIFICATION")
    p.text("I/We solemnly affirm and verify that the statements made in the foregoing paragraphs are true and correct to the best of my/our knowledge and belief, and that nothing material has been concealed therefrom. I/We declare that I am/we are competent to contract and am/are entitled to the rights and benefits relating to the aforesaid securities/units.",
           f"Place: {BLANK}", f"Date: {BLANK}", "Signature(s) of Claimant(s):", *[f"X {BLANK} {h['name']}" for h in claimants])
    if others and not d.court:
        p.text("Signature(s) of Non-Claimant Legal Heir(s)**:", *[f"X {BLANK} {h['name']}" for h in others])
    p.text("** The signatures of non-claimant legal heir(s) are required only where the claimant has not furnished a Succession Certificate, Probate of Will (where applicable and available), Letter of Administration or Court Decree.", THUMB)
    p.part("ATTESTATION")
    p.text("Signed before me, by above signatories, identity/(ies) of whom has/have been verified.", f"At: {BLANK}", f"On (date): {BLANK}", f"Signature and Seal of Notary / Gazetted Officer: {BLANK}", f"Registration No. (if Notary): {BLANK}")


PAPER_NAMES = {"share_certificate": "share certificate", "death_certificate": "death certificate", "pan": "PAN card", "aadhaar": "Aadhaar", "passport": "passport", "driving_licence": "driving licence", "photo_id": "photo identity card", "client_master_list": "demat account statement", "marriage_certificate": "marriage certificate"}
WHY = {"INITIAL": "an initial is used in place of the full word", "INITIAL_MISSING": "an initial has been left out", "SPELLING": "the same name is spelt slightly differently", "ORDER": "the words are in a different order", "SPACING": "the spacing is different"}


def _d5(p, d):
    alive = d.facts.get("owner_alive") == "yes"
    signer, address = (d.owner, d.owner_address) if alive else (d.claimant_name, d.claimant_address)
    p.title("Letter explaining a difference in name")
    _address_block(p, d)
    p.text(f"Subject: Name difference, folio {d.folio}, certificate {d.certificate}", "Dear Sir or Madam,")
    for i in (i for i in d.items if i["code"] == "R02"):
        who = ("My name" if alive else f"The name of the late {d.owner_full}") if i["person"] == "holder" else "My name"
        p.text(f"{who} is written differently in two papers:")
        p.table(["Paper", "Name as written"], [[PAPER_NAMES[i[side]["type"]].capitalize(), i[side]["value"]] for side in ("left", "right")])
        why = "; ".join(WHY[r] for r in i["reasons"] if r in WHY)
        support = next((x for x in d.case.documents if x["id"] == i.get("support")), None)
        p.text(f"Both names belong to the same person{'. The difference is that ' + why if why else ''}.",
               f"In support, I enclose a self-attested copy of the {PAPER_NAMES[support['type']] if support else BLANK}, which carries the name {confirmed(support, 'name') if support else BLANK}.")
    p.text("This request is made under Annexure-10, paragraph 2.1 of SEBI's Master Circular for Registrars to an Issue and Share Transfer Agents dated February 6, 2026.",
           "Yours faithfully,", "", f"Signature: {BLANK}", f"Name: {signer}", f"Address: {address}")


def _d6(p, d):
    codes = required_drafts(d.route, d.facts)
    p.title("Checklist and signing order", f"{d.company}, folio {d.folio}, {d.shares} shares")
    steps = ["Ask a company secretary, accountant or lawyer to review every draft. Do this first."]
    if d.facts.get("location") == "iepf":
        steps.append("These shares are with the government fund. Ask the company for an entitlement letter first, using this file as proof. Then fill in Form IEPF-5 on the Ministry of Corporate Affairs website, using the details sheet.")
    if "D3" in codes or "D4" in codes:
        steps += ["Ask a notary what stamp paper value your state needs. Print the indemnity bond and the affidavit on it.".replace("the indemnity bond and the affidavit", " and ".join(n for c, n in (("D3", "the indemnity bond"), ("D4", "the affidavit")) if c in codes)),
                  f"Sign in front of the notary, together with every heir: {', '.join(h['name'] for h in d.heirs)}. Take two witnesses and everyone's identity proof."]
    signer = {"UPDATE_DETAILS": "The owner", "SURVIVOR": "The surviving joint holder"}.get(d.route, d.claimant_name)
    steps.append(signer + " signs the remaining letters and forms.")
    steps += ["Sign across every photocopy to self-attest it.", "Keep a full photocopy of everything, including both sides of the share certificate.",
              "Send the file to the company's registrar by registered or speed post, or hand it over and ask for a dated receipt."]
    if d.route in ("QUICK", "SIMPLIFIED", "ABOVE_LIMIT", "SURVIVOR"):
        steps.append("The registrar should finish within 21 days of receiving all the papers. If it refuses, it must tell you why in writing.")
    p.part("In this order")
    p.numbered(steps)
    p.part("What goes in the envelope")
    inside = [DRAFTS[c][0] for c in codes] + ([DRAFTS["D5"][0], "Extra identity proof that supports the name difference, self-attested"] if any(i["code"] == "R02" for i in d.items) else [])
    inside += [PAPERS[k] + (f": {d.paper.replace('_', ' ')}" if k == "succession_document" and d.paper else "") for k in required_papers(d.route, d.facts)]
    if d.route != "SURVIVOR":
        inside.append("PAN card copy of the person receiving the shares, self-attested")
    p.table(["", "Paper"], [["☐", x] for x in inside])


def _d7(p, d):
    p.title("Details for Form IEPF-5", "Copy these into the web form yourself. This sheet is not the form.")
    p.table(None, [["Company name", d.company], ["Folio number", d.folio], ["Certificate number", d.certificate], ["Number of shares", d.shares], ["Distinctive numbers", d.holdings()], ["Name of the share holder", d.owner_both],
                   ["Name of the person claiming", d.claimant_name], ["PAN of the person claiming", d.claimant_pan], ["Address", d.claimant_address], ["Entitlement letter from the company", "Number and date: " + BLANK], ["Demat account number", BLANK], ["Bank account linked to the demat account", BLANK]])
    p.text("After filing, post the printed form, the acknowledgement, the signed indemnity bond and the papers in your checklist to the company's Nodal Officer. Upload the postal receipt, because the claim only starts moving after that.")


def _d8(p, d):
    p.title("Details for forms ISR-1 and ISR-2", "Copy these into the forms on the registrar's website. This sheet is not the form.")
    p.table(None, [["Company name", d.company], ["Folio number", d.folio], ["Certificate number", d.certificate], ["Name on the certificate", d.owner], ["Address on the certificate", d.owner_address],
                   ["PAN", confirmed(d.case.find("pan", role="holder"), "id_number") or BLANK], ["Mobile and email", BLANK], ["Bank account and IFSC", BLANK]])
    p.text("ISR-1 updates PAN, address, contact and bank details. If your signature has changed, your bank must attest your new signature on ISR-2, with a cancelled cheque that has your name printed on it or a self-attested copy of your passbook. You can also sign in person at the registrar's office with your PAN card and one more identity proof.")
