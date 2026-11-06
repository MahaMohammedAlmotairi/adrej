"""Build data/tests/munjid_test_set.json: the answer key for the synthetic Munjid documents.

The expected status of every case was fixed when the documents were written (see make_munjid_docs.py).
Every evidence quote is checked against the generated PDF with the evaluator's own quote matcher.

Run from backend/ after make_munjid_docs:  python -m scripts.make_munjid_test_set
"""
import json
import unicodedata
from pathlib import Path

import openpyxl
import pymupdf

from app.ai.evaluator import normalize

BACKEND = Path(__file__).resolve().parents[1]
CHECKLIST = BACKEND / "data" / "Adrej_CMA_Readiness_Checklist_v8.xlsx"


def load_regulation_text():
    """Verbatim CMA text of every scored row, from the checklist's regulation_text column.

    The expected status of every case is decided against this text, not against the short requirement label,
    and the model receives the same text (as the backend will send it in real use)."""
    ws = openpyxl.load_workbook(CHECKLIST, read_only=True)["Readiness Checklist"]
    rows = ws.iter_rows(values_only=True)
    head = next(rows)
    i, t = head.index("Checklist ID"), head.index("regulation_text")
    return {r[i]: r[t] for r in rows if r[i] and r[t]}


REGULATION = load_regulation_text()
PDF = BACKEND / "data" / "tests" / "munjid" / "Munjid_data_room.pdf"
OUT = BACKEND / "data" / "tests" / "munjid_test_set.json"

G = {
    "CHK-047": "1. Find the year the company started its current main activity.\n2. Check the pages describe the same main activity today.\n3. If that activity started before the three most recent financial years and nothing shows a change of main activity or a long stop, the status is Met.\n4. Lower the status only if the pages show a change of main activity, a long interruption, or a start date inside the last three financial years.",
    "CHK-048": "1. Find the auditor's reports and the financial years they cover.\n2. Check there is an audit opinion for each of the three most recent financial years.\n3. Check the statements are prepared under IFRS as endorsed in Saudi Arabia / SOCPA standards.\n4. Met if all three years are audited under those standards. Not Met if a year is missing or unaudited.",
    "CHK-049": "1. Find the end date of the most recent audited financial year.\n2. Find the expected date of approval of the application.\n3. If the gap is more than six months, reviewed interim financial statements are required.\n4. Met if reviewed interim statements are provided. Not Met if the interim figures provided are stated to be unaudited and not reviewed, or there are none.",
    "CHK-052": "1. Find a working capital statement or cash flow forecast.\n2. Check it covers at least twelve months from the expected prospectus date.\n3. Met if it shows enough cash or facilities for the whole period. Not Met if it shows a shortfall or covers less than twelve months.",
    "CHK-051": "1. Find the list of senior executives and their CVs.\n2. Check each CV shows experience relevant to the executive's role.\n3. Met if every senior executive has relevant expertise and experience. Partially Met if some CVs are missing or show no relevant experience.",
    "CHK-020": "1. Find the resolution of the competent body (partners, general assembly or board).\n2. Check whether it approves the public offering of the shares itself.\n3. Met if the offering is approved. Partially Met if related approvals are given (for example the conversion) but the offering decision is still pending. Not Met if no approval is shown.",
    "CHK-106": "1. Look for each of: conflict of interest policy, standards and procedures for board membership, audit committee charter, nomination and remuneration committee charter.\n2. Met if all four exist. Partially Met if some exist and others are stated to be missing. Not Met if none exist.",
    "LR-04": "1. Find the article on transfer of shares.\n2. Met if shares are freely transferable, with no restriction other than those required by law.\n3. Not Met if a transfer requires pre-emption rights, board approval or any other restriction.",
    "CG-01": "1. Find the list of directors (the current board, or the board approved to take office on conversion) and the capacity of each one (executive, non-executive, independent).\n2. Count independent directors as non-executive.\n3. If non-executive directors are more than half of the board, the status is Met. If they are half or fewer, Not Met.\n4. If the pages do not give the capacity of every director, the status is Insufficient Evidence.",
    "CG-02": "1. Find the number of directors and count the directors described as independent.\n2. The required number is the greater of two and one third of the board size, rounded up.\n3. If the count is at least the required number, the status is Met. If it is lower, Not Met.\n4. A rule that the board must include independent directors is not enough: use the list of directors (current, or approved to take office on conversion).\n5. If the pages do not give the capacity of every director, the status is Insufficient Evidence.",
    "CG-03": "1. Find the article that sets the number of directors.\n2. Met if the number is three or more. Not Met if fewer than three.",
    "CG-04": "1. Find who the chairman of the board is.\n2. Check the chairman's capacity and titles in the pages.\n3. If the chairman is described as non-executive or independent and holds no executive title (CEO, managing director, general manager), the status is Met. If the chairman holds one of these titles, Not Met.\n4. If the pages do not show the chairman's capacity, the status is Insufficient Evidence.",
    "CG-05": "1. Find the members of the audit committee.\n2. Check: three to five members; no executive director; at least one independent director; at least one member specialised in finance or accounting.\n3. Met if all four hold. Not Met if any executive director is a member or the size is outside three to five. Partially Met if only the independent or specialist condition is missing.",
    "CG-06": "1. Find the members of the nomination and remuneration committee(s).\n2. Met if no executive director is a member and each committee has at least one independent director. Not Met otherwise.",
    "CG-07": "1. Look for a written remuneration policy for the board, its committees and executive management.\n2. Check it against each element of the regulation text (Article 59 (1) to (9)).\n3. Met if every element is covered. Partially Met if a policy exists but some elements are missing; name them in the gap. Not Met if there is no policy.",
    "CG-08": "1. Look for a board-approved internal control system, a risk management unit and an internal audit unit with at least one internal auditor.\n2. Met if all three exist. Partially Met if some exist and others are stated to be missing. Not Met if none exist.",
    "CG-09": "1. Look for a policy or procedure for stakeholders (including employees) to report violations or submit complaints to the Board.\n2. Check it against each element of Article 81 (1) to (5).\n3. Met if all elements are covered. Partially Met if such a procedure exists but some elements are missing. Not Met if there is no procedure for reporting to the Board: a rule that breaches are reported to executive management does not meet any element of Article 81.",
    "CG-10": "1. Look for a written policy or code of professional conduct and ethical values.\n2. Check it against each element of Article 83 (1) to (6).\n3. Met if every element is covered. Partially Met if a policy exists but some elements are missing; name them in the gap. Not Met if there is no policy.",
    "CHK-021": "1. Find the resolution appointing the company's representatives before the CMA.\n2. Check there are two representatives: one a director and one a senior executive.\n3. Met if both are appointed. Not Met if fewer than two, or both are directors, or neither is a senior executive.",
    "POL-01": "1. Go through each numbered item of the requirement and check whether the policy covers it.\n2. Met if every item is covered. Partially Met if most items are covered and some are missing; name the missing items in the gap. Not Met if the policy covers almost none.",
    "POL-02": "1. Check the blackout periods: 15 calendar days before each quarter end until the reviewed interim statements are disclosed, and 30 calendar days before the year end until the audited annual statements are disclosed.\n2. Check the rights-issue exception and the rule for persons who leave office.\n3. Met if all are covered with the right periods. Partially Met if the policy exists but a period is shorter or an item is missing.",
    "POL-03": "1. Check the procedures cover: notifying the Exchange of holdings of 5% or more and changes to them, the content of the notice, counting holdings of relatives, controlled companies and persons acting in concert, and the six-month lock-up of substantial shareholders including beneficial owners and bonus shares.\n2. Met if all are covered. Partially Met if some are missing.",
}
REQ = {
    "CHK-047": "Same main activity for at least the previous three years",
    "CHK-048": "Audited financial statements for the previous three financial years, prepared under SOCPA-endorsed standards",
    "CHK-049": "Reviewed interim financial statements if the latest audited period ended more than six months before the expected approval date",
    "CHK-052": "Sufficient working capital for at least the twelve months after the prospectus is published",
    "CHK-051": "Senior executives have appropriate expertise and experience to manage the business",
    "CHK-020": "All approvals required by the bylaws and the Companies Law for the public offering have been obtained",
    "CHK-106": "Internal governance regulations including conflict of interest policy, board membership standards and procedures, and the charters of the audit committee and the nomination and remuneration committee",
    "LR-04": "Shares are freely transferable; any transfer restriction needs CMA approval",
    "CG-01": "Majority of board members are non-executive directors",
    "CG-02": "Independent directors: at least two or one third of the board, whichever is greater",
    "CG-03": "Bylaws set the board size at no fewer than three members",
    "CG-04": "Chairman does not hold any executive position (CEO, managing director, general manager)",
    "CG-05": "Audit committee of 3 to 5 members, no executive director, one finance/accounting specialist, at least one independent director",
    "CG-06": "Remuneration and nomination committees: no executive directors, at least one independent director each",
    "CG-07": "Written remuneration policy for the board and executive management",
    "CG-08": "Board-approved internal control system, risk and internal audit units, at least one internal auditor",
    "CG-09": "Whistleblowing policy: procedures for stakeholders to report violations",
    "CG-10": "Professional conduct and ethics policy",
    "CHK-021": "Two representatives before the CMA: one director and one senior executive",
    "POL-01": ("Written disclosure policy covering: (1) disclosures complete, clear, accurate and not misleading; (2) information "
               "confidential until disclosed, and recipients warned in writing not to deal; (3) exemption request when disclosure "
               "would be unduly detrimental; (4) deciding on disclosure in response to rumours; (5) disclosing material "
               "developments without delay, using the prudent investor test; (6) the listed events: asset transactions, debt and "
               "losses of 10% of net assets, changes in production, changes in the board, audit committee or CEO, disputes, "
               "judicial decisions, changes in net assets or gross profit, large contracts, related party transactions, "
               "interruptions, bylaws or head office changes, change of auditor, winding-up and bankruptcy procedures, court "
               "decisions on assets, general assemblies, capital changes, dividends, buy-backs, changes in share rights; "
               "(7) interim financial statements disclosed within 30 days and annual statements within three months of the "
               "period end, after board approval and signature by an authorised director, the CEO and the CFO; (8) board "
               "report provided within three months of the year end; (9) copies of documents sent to shareholders provided to "
               "the CMA, unless they were disclosed on the Exchange; (10) directors and senior executives act in the interest of the company"),
    "POL-02": ("Insider dealing / blackout policy for directors, senior executives, audit committee members and their associates: "
               "(1) no dealing in the 15 calendar days before each quarter end until the reviewed interim statements are disclosed; "
               "(2) no dealing in the 30 calendar days before the year end until the audited annual statements are disclosed; "
               "(3) exception for subscription rights in rights issues; (4) obligations when a director, audit committee member "
               "or senior executive leaves office"),
    "POL-03": ("Procedures for substantial-shareholder notifications and lock-up: (1) notify the Exchange of holdings of 5% or more "
               "and of changes; (2) the notice states the owners, ownership details and any financing; (3) holdings of relatives, "
               "controlled companies and persons acting in concert are counted; (4) substantial shareholders named in the "
               "prospectus are locked up for six months, including beneficial owners and bonus shares received in that period"),
}
GROUP = {"CHK-047": "Eligibility", "CHK-048": "Eligibility", "CHK-049": "Eligibility", "CHK-052": "Eligibility",
         "CHK-051": "Eligibility", "CHK-021": "Submission", "POL-01": "Post-listing", "POL-02": "Post-listing",
         "POL-03": "Post-listing"}
DOCTYPE = {"CHK-047": "financial_statements", "CHK-048": "financial_statements", "CHK-049": "financial_statements",
           "CHK-052": "financial_statements", "CHK-051": "board_information", "CHK-020": "corporate_approvals",
           "CHK-106": "governance_documents", "LR-04": "articles_of_association", "CG-01": "board_information",
           "CG-02": "board_information", "CG-03": "articles_of_association", "CG-04": "board_information",
           "CG-05": "governance_documents", "CG-06": "governance_documents", "CG-07": "governance_documents",
           "CG-08": "governance_documents", "CG-09": "governance_documents", "CG-10": "governance_documents", "CHK-021": "corporate_approvals",
           "POL-01": "disclosure_and_insider_policies", "POL-02": "disclosure_and_insider_policies", "POL-03": "ownership_records"}

# Pages fed are given as (document, texts): every page of that document that contains one of the texts,
# or the whole document when texts is None. Page numbers are then looked up in the generated data room.
FS25, FS24, FS23 = "03a_audited_financial_statements_2025", "03b_audited_financial_statements_2024", "03c_audited_financial_statements_2023"
REPORT = ["Our opinion"]
NOTE1 = ["1. Corporate information"]

# (test id, checklist id, kind, pages fed, expected, quote, why). The evidence page is the fed page that holds the quote.
CASES = [
    ("T01", "CHK-047", "positive", [(FS25, REPORT + NOTE1)], "Met",
     "Since its establishment in 2012 the Company has been engaged in the manufacture of upholstered furniture",
     "Same activity since 2012; note 1 says no change in principal activity."),
    ("T02", "CHK-048", "positive", [(FS25, REPORT), (FS24, REPORT), (FS23, REPORT)], "Met",
     "in accordance with International Financial Reporting Standards, that are endorsed in the Kingdom of Saudi Arabia",
     "Audit opinions for FY2023, FY2024 and FY2025 under IFRS as endorsed in KSA and SOCPA pronouncements."),
    ("T03", "CHK-049", "negative", [(FS25, REPORT), ("04_interim_management_accounts_H1_2026", None),
                                    ("08_partners_and_board_resolutions", ["Indicative timeline"])], "Not Met",
     "These management accounts have not been audited or reviewed by the Company's external auditor.",
     "Latest audited year ends 31/12/2025; expected approval Q2 2027 (more than six months later). The H1 2026 figures are not reviewed."),
    ("T04", "CHK-052", "positive", [("05_working_capital_statement", None)], "Met",
     "the Managers are of the opinion that the Company has sufficient working capital for at least the twelve months",
     "12-month forecast approved by the Managers; closing cash above SAR 100m each quarter plus an SAR 80m undrawn facility."),
    ("T05", "CHK-051", "positive", [("06_board_and_senior_management", None)], "Met",
     "Over 16 years of experience in finance.",
     "All four senior executives have CVs with relevant experience (14 to 22 years)."),
    ("T06", "CHK-020", "partial", [("08_partners_and_board_resolutions", ["Partners' Assembly Meeting"])], "Partially Met",
     "The decision to offer the shares to the public will be presented to the first Extraordinary General Assembly",
     "Partners approved the conversion and the bylaws, but the decision to offer the shares is still pending."),
    ("T07", "CHK-106", "partial", [("07_corporate_governance_manual", None)], "Partially Met",
     "The charter of the Nomination and Remuneration Committee, setting out its duties, rules and procedures, has not yet been prepared.",
     "Conflict of interest policy, board membership standards and audit committee charter exist; the NRC charter is missing."),
    ("T08", "LR-04", "negative", [("02_draft_bylaws", None)], "Not Met",
     "The other shareholders shall have a right of pre-emption over the offered shares",
     "Article 11 keeps LLC-style pre-emption rights and board approval for transfers to outsiders."),
    ("T09", "CG-01", "positive", [("06_board_and_senior_management", ["1. Board of Directors"])], "Met",
     "The Board consists of seven (7) members.",
     "Four of seven directors are non-executive (Fahad, Nora, Saleh, and Omar who is independent)."),
    ("T10", "CG-02", "negative", [("06_board_and_senior_management", ["1. Board of Directors"])], "Not Met",
     "Independent",
     "Board of 7 requires 3 independents (one third, rounded up); only Omar Al-Harbi is independent."),
    ("T11", "CG-03", "positive", [("02_draft_bylaws", None)], "Met",
     "consisting of seven (7) members elected by the Ordinary General Assembly",
     "Article 15 sets the board at seven members."),
    ("T12", "CG-04", "negative", [("06_board_and_senior_management", ["1. Board of Directors"])], "Not Met",
     "Chairman of the Board and Chief Executive Officer",
     "Khalid Al-Munjid is both Chairman and CEO."),
    ("T13", "CG-05", "negative", [("07_corporate_governance_manual", ["3. Audit Committee Charter"])], "Not Met",
     "Majed Turki Al-Otaibi (director and Chief Operating Officer)",
     "Three members, one independent chartered accountant, but the COO (an executive director) is a member."),
    ("T14", "CG-06", "positive", [("07_corporate_governance_manual", ["4. Nomination and Remuneration Committee"])], "Met",
     "No executive director is a member of the Committee.",
     "Combined NRC of three non-executive directors chaired by the independent director."),
    ("T15", "CG-07", "partial", [("07_corporate_governance_manual", ["5. Remuneration Policy"])], "Partially Met",
     "Senior executives receive a fixed salary and an annual bonus",
     "A policy covers directors and executives, with pay based on role and a performance bonus (Art 59(3), partly). Missing "
     "Art 59 elements: consistency with strategy (1), long-term performance (2), risk level (4), comparison with other "
     "companies (5), suspending or reclaiming remuneration (8), share grants (9)."),
    ("T16", "CG-08", "partial", [("07_corporate_governance_manual", ["6. Internal Control and Risk Management"])], "Partially Met",
     "The company does not yet have an internal audit unit.",
     "Board-approved internal control framework and a risk unit exist; no internal audit unit yet."),
    ("T17", "CG-10", "partial", [("07_corporate_governance_manual", ["7. Code of Professional Conduct"])], "Partially Met",
     "All directors, executives and employees shall act honestly and in good faith",
     "The code covers Art 83(1) loyalty and conflicts, (3) compliance with laws and (4) abuse of position (gifts). Missing: "
     "(2) a director represents all shareholders, (5) company assets used only for company purposes, (6) rules on access "
     "to internal information."),
    ("T18", "CHK-021", "positive", [("08_partners_and_board_resolutions", ["Resolution No. (3/2026)"])], "Met",
     "Vice Chairman (director)",
     "Vice Chairman (director) and CFO (senior executive) appointed, with contact details."),
    ("T19", "POL-01", "partial", [("09_disclosure_policy", None)], "Partially Met",
     "Interim and annual financial statements are disclosed after they are approved by the Board.",
     "Items 1-6, 9 and 10 are covered. Missing: the 30-day and three-month deadlines and signatures for financial statements (7) "
     "and the three-month deadline for the board report (8)."),
    ("T20", "POL-02", "partial", [("10_insider_dealing_policy", None)], "Partially Met",
     "during the fifteen (15) calendar days before the end of the financial year",
     "Quarterly blackout is correct, but the annual blackout is 15 days instead of the required 30."),
    ("T21", "POL-03", "positive", [("11_partners_register_and_procedures", None)], "Met",
     "shall not dispose of any of their shares for six months from the start of trading",
     "Notification at 5%, notice content, concert parties, and the six-month lock-up including beneficial owners and bonus shares."),
    ("T22", "CG-09", "negative", [("07_corporate_governance_manual", None)], "Not Met",
     "Conflict of Interest Policy",
     "The complete manual has no procedure for stakeholders to report to the Board. Its only line on breaches (7.3: reported to "
     "the CEO, i.e. executive management) meets none of Art 81's elements: reporting to the Board (1), confidential contact "
     "with an independent audit committee member (2), a designated employee (3), a phone or e-mail (4), protection (5)."),
    ("N01", "CHK-048", "wrong_pages", [("07_corporate_governance_manual", ["3. Audit Committee Charter"])], "Insufficient Evidence", None,
     "Governance manual page only: it mentions financial statements but contains no audit report."),
    ("N02", "CG-04", "wrong_pages", [("06_board_and_senior_management", ["3. Summary of the Curriculum Vitae"])], "Insufficient Evidence", None,
     "CV page only: it does not say who the Chairman of the Board is."),
    ("N03", "POL-02", "wrong_pages", [("09_disclosure_policy", ["2. Principles"])], "Insufficient Evidence", None,
     "Disclosure policy page: mentions confidentiality but no blackout periods."),
]


def main():
    with pymupdf.open(PDF) as doc:
        pages = [unicodedata.normalize("NFKC", p.get_text("text")) for p in doc]
    index = {d["document"]: d for d in json.loads((PDF.parent / "index.json").read_text())}

    def fed_pages(spec):
        out = []
        for name, texts in spec:
            d = index[name]
            for n in range(d["first_page"], d["last_page"] + 1):
                if texts is None or any(normalize(t) in normalize(pages[n - 1]) for t in texts):
                    out.append(n)
        assert out, spec
        return sorted(set(out))

    CASES.sort(key=lambda c: (c[0][0] != "T", int(c[0][1:])))
    cases = []
    for tid, cid, kind, spec, status, quote, why in CASES:
        fed = fed_pages(spec)
        page = None
        if quote:
            hits = [n for n in fed if normalize(quote) in normalize(pages[n - 1])]
            assert hits, (tid, "quote not on any fed page", quote)
            page = hits[0]
        types = {index[name]["document_type"] for name, _ in spec}
        assert DOCTYPE[cid] in types or kind == "wrong_pages", (tid, types)
        reg = REGULATION.get(cid, "")
        requirement = REQ[cid] + (f"\n\nRegulation text:\n{reg}" if reg else "")
        cases.append({"test_id": tid, "checklist_id": cid, "score_group": GROUP.get(cid, "Governance"), "kind": kind,
                      "requirement": requirement, "document_type": DOCTYPE[cid], "pages_fed": fed, "expected_status": status,
                      "evidence_page": page, "evidence_quote": quote, "reasoning": why, "confidence": "clear",
                      "guidance": G[cid]})
    data = {"source": "Munjid_data_room.pdf (SYNTHETIC: fictional Munjid Furnishing Company, LLC planning a Main Market IPO)",
            "note": ("Synthetic documents written with a known answer key, decided against the verbatim regulation text that each "
                     "requirement carries. Use alongside the real prospectus sets, not instead "
                     "of them: synthetic text is cleaner than real filings, so results here overstate real accuracy."),
            "checklist_version": "v8",
            "statuses": ["Met", "Partially Met", "Not Met", "Insufficient Evidence"],
            "cases": cases, "removed": {}}
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    from collections import Counter
    print(len(cases), "cases", dict(Counter(c["expected_status"] for c in cases)))
    for c in cases:
        print(f"  {c['test_id']} {c['checklist_id']:8} {c['expected_status']:22} pages {c['pages_fed']}")


if __name__ == "__main__":
    main()
