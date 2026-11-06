"""Generate the synthetic "Munjid" test documents.

Munjid Furnishing Company is a FICTIONAL limited liability company that plans to list on the Main Market.
Its documents copy the structure and wording style of real Saudi filings (auditor's report layout of a
Saudi audit firm, Ministry of Commerce model bylaws chapters, Corporate Governance Regulations based
manual, partners' and board resolutions with Hijri dates), so the evaluator meets the same kind of text
it will meet in real use. Some requirements are deliberately met, some partially met, some not met:
the answer key is data/tests/munjid_test_set.json.

Every page carries a "synthetic test document" footer, and government-issued documents (the CR) carry no
official logo, seal or QR code: they must never be mistaken for real records.

Output (backend/data/tests/munjid/):
  NN_<name>.pdf          one PDF per document, as a company would upload it
  Munjid_data_room.pdf   all documents in one PDF, for scripts.evaluate_test_set
  index.json             page range and document type of every document inside the data room

Run from backend/:  python -m scripts.make_munjid_docs
"""
import json
from pathlib import Path

import pymupdf
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = Path(__file__).resolve().parents[1] / "data" / "tests" / "munjid"
FOOTER = "Synthetic test document - Munjid Furnishing Company is a fictional company created to test Adrej. Not a real record."

# Hijri equivalents, computed once with hijridate (Umm al-Qura)
H = {"14/03/2012": "21/04/1433H", "02/09/2026": "20/03/1448H", "15/10/2026": "04/05/1448H",
     "20/10/2026": "09/05/1448H", "10/08/2026": "27/02/1448H", "18/03/2026": "29/09/1447H",
     "20/03/2025": "20/09/1446H", "21/03/2024": "11/09/1445H", "14/03/2026": "25/09/1447H",
     "01/11/2026": "21/05/1448H", "25/08/2026": "12/03/1448H"}


def dt(g):
    return f"{g}G (corresponding to {H[g]})"


ss = getSampleStyleSheet()
TITLE = ParagraphStyle("t", parent=ss["Title"], fontSize=17, leading=22, textColor=colors.HexColor("#1F3864"))
H1 = ParagraphStyle("h1", parent=ss["Heading1"], fontSize=14, spaceAfter=6, textColor=colors.HexColor("#1F3864"))
H2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=11.5, spaceBefore=8, spaceAfter=3, textColor=colors.HexColor("#1F3864"))
H3 = ParagraphStyle("h3", parent=ss["Heading3"], fontSize=10.5, spaceBefore=6, spaceAfter=2)
P = ParagraphStyle("p", parent=ss["BodyText"], fontSize=9.8, leading=13.6, spaceAfter=5)
SMALL = ParagraphStyle("s", parent=P, fontSize=8.5, leading=11, spaceAfter=0)
CEN = ParagraphStyle("c", parent=P, alignment=TA_CENTER)
CENB = ParagraphStyle("cb", parent=CEN, fontName="Helvetica-Bold", fontSize=11, leading=15)
NUM = ParagraphStyle("n", parent=SMALL, alignment=TA_RIGHT)


def ps(*texts, style=P):
    return [Paragraph(t, style) for t in texts]


def bullets(*items):
    return [Paragraph(f"&bull;&nbsp;&nbsp;{t}", ParagraphStyle("b", parent=P, leftIndent=14, firstLineIndent=-9)) for t in items]


def table(rows, widths, head=True, numeric_from=None, bold_rows=()):
    data = []
    for i, r in enumerate(rows):
        cells = []
        for j, c in enumerate(r):
            style = NUM if numeric_from is not None and j >= numeric_from and i > 0 else SMALL
            text = f"<b>{c}</b>" if (i == 0 and head) or i in bold_rows else str(c)
            cells.append(Paragraph(text, style))
        data.append(cells)
    t = Table(data, colWidths=[w * cm for w in widths], repeatRows=1 if head else 0)
    style = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#A6A6A6")), ("VALIGN", (0, 0), (-1, -1), "TOP")]
    if head:
        style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#D9E1F2")))
    t.setStyle(TableStyle(style))
    return t


def money(v):
    return f"({-v:,})" if v < 0 else f"{v:,}"


def letterhead(name, lines):
    return [Paragraph(f"<b>{name}</b>", ParagraphStyle("lh", parent=P, fontSize=11, spaceAfter=1)),
            *ps(*lines, style=ParagraphStyle("lh2", parent=SMALL, textColor=colors.HexColor("#595959"))), Spacer(1, 12)]


MUNJID_HEAD = letterhead("Munjid Furnishing Company", [
    "A Limited Liability Company - Unified National Number 7099990001 - Capital SAR 150,000,000",
    "National address: 4821 Al Sulay District, Riyadh 14322, Kingdom of Saudi Arabia - www.munjid.example"])

# ---------------------------------------------------------------- 01 commercial registration
def commercial_registration():
    rows = [["Field", "Details"],
            ["Unified national number", "7099990001"],
            ["Trade name", "Munjid Furnishing Company"],
            ["Legal form", "Limited Liability Company"],
            ["Registration date", dt("14/03/2012")],
            ["Date of annual confirmation", dt("14/03/2026")],
            ["Status", "Active"],
            ["Capital", "SAR 150,000,000"],
            ["National address", "4821 Al Sulay District, Riyadh 14322, Kingdom of Saudi Arabia"],
            ["Activities", "3100 - Manufacture of furniture (upholstered furniture, mattresses, curtains)<br/>"
                           "4759 - Retail sale of furniture and household furnishing articles in specialised stores<br/>"
                           "4791 - Retail sale via the internet"],
            ["Branches", "One factory (Second Industrial City, Riyadh) and 23 showrooms, registered under the same unified number"],
            ["Managers", "Khalid Saad Al-Munjid - General Manager"],
            ["Partners", "Khalid Saad Al-Munjid (40%), Fahad Saad Al-Munjid (30%), Al-Munjid Family Holding Company (20%), "
                         "Saleh Ibrahim Al-Dosari (10%)"]]
    return [Paragraph("Commercial Registration Certificate", TITLE),
            *ps("Extract of commercial registration data issued electronically on " + dt("01/11/2026") + ".", style=CEN),
            Spacer(1, 8), table(rows, [5, 12]), Spacer(1, 10),
            *ps("Under the Commercial Register Law, the commercial registration does not expire; the registrant confirms "
                "its data annually. The data in this extract is valid as at the date of issue.", style=SMALL)]


# ---------------------------------------------------------------- 02 draft bylaws (MoC model structure)
def bylaws():
    A = []

    def chapter(t):
        A.append(Paragraph(t, H1))

    def art(n, title, *paras):
        A.append(Paragraph(f"Article ({n}): {title}", H3))
        A.extend(ps(*paras))

    A += [Paragraph("Bylaws of Munjid Furnishing Company<br/>(A Saudi Joint Stock Company)", TITLE),
          *ps("Draft approved by the Partners' Assembly on " + dt("02/09/2026") + ", to take effect on the registration of "
              "the conversion of the company into a joint stock company.", style=CEN), Spacer(1, 6)]
    chapter("Chapter One: Company Conversion")
    art(1, "Conversion", "Munjid Furnishing Company, a limited liability company registered under unified national number "
        "7099990001, shall be converted into a Saudi joint stock company in accordance with the provisions of the Companies "
        "Law and its implementing regulations and these Bylaws.")
    art(2, "Company's Name", "Munjid Furnishing Company (a Saudi joint stock company).")
    art(3, "Purposes of the Company", "The company shall carry out the following purposes: manufacture of furniture, "
        "including upholstered furniture, mattresses and curtains; retail and wholesale sale of furniture and household "
        "furnishing articles; and sale via the internet. The company shall carry out its activities in accordance with the "
        "applicable laws and after obtaining the necessary licences from the competent authorities, if any.")
    art(4, "Participation and Companies Ownership", "The company may establish limited liability or closed joint stock "
        "companies on its own, and may own shares and stakes in other existing companies or merge with them.")
    art(5, "Company Headquarters", "The head office of the company shall be in the city of Riyadh. The Board of Directors "
        "may establish branches, offices or agencies inside or outside the Kingdom.")
    art(6, "The Period of the Company", "The company shall have an unlimited term.")
    chapter("Chapter Two: Capital and Shares")
    art(7, "Capital", "The capital of the company is set at one hundred and fifty million (150,000,000) Saudi Riyals, divided "
        "into fifteen million (15,000,000) ordinary shares of equal value, each with a nominal value of ten (10) Saudi Riyals.")
    art(8, "Subscription of Shares", "The shareholders have subscribed to all the shares of the company, the value of which "
        "has been paid in full through the conversion of the partners' capital in the limited liability company.")
    art(9, "Sale of the Unpaid Value Shares", "The shareholder shall pay the value of the share on the dates specified. If "
        "the shareholder fails to pay on the due date, the Board may sell the share in accordance with the Companies Law.")
    art(10, "Shares Issuance", "The shares shall be nominal and may not be issued for less than their nominal value. The "
        "share shall be indivisible vis-a-vis the company.")
    art(11, "Shares Trading",
        "1. A shareholder who wishes to sell or otherwise transfer any of his shares shall first offer them to the other "
        "shareholders by written notice to the Board of Directors. The other shareholders shall have a right of pre-emption "
        "over the offered shares, pro rata to their shareholdings, for a period of thirty (30) days from the date of the notice.",
        "2. Shares may be transferred to a person who is not a shareholder only if the other shareholders do not exercise "
        "their right of pre-emption within the period set out in paragraph (1), and only with the prior approval of the "
        "Board of Directors.",
        "3. Any transfer made in breach of this Article shall not be recorded in the shareholders register and shall have "
        "no effect towards the company.")
    art(12, "Shareholders Register", "The company shall keep a register of shareholders in accordance with the Companies Law.")
    art(13, "Capital Increase", "The Extraordinary General Assembly may resolve to increase the capital of the company, "
        "provided that the capital has been paid in full.")
    art(14, "Decrease of Capital", "The Extraordinary General Assembly may resolve to decrease the capital if it exceeds "
        "the needs of the company or if the company incurs losses.")
    chapter("Chapter Three: Board of Directors")
    art(15, "Company Management", "The company shall be managed by a Board of Directors consisting of seven (7) members "
        "elected by the Ordinary General Assembly for a term not exceeding four (4) years. Directors may be re-elected.")
    art(16, "The Board Membership Termination", "Membership of the Board shall terminate upon the expiry of its term, the "
        "resignation, death or incapacity of the director, or his dismissal by the Ordinary General Assembly.")
    art(17, "Vacant Position in the Board", "If the office of a director becomes vacant, the Board may appoint a temporary "
        "member, provided that the appointment is presented to the next Ordinary General Assembly.")
    art(18, "The Board of Directors Prerogatives", "The Board shall have the widest powers to manage the company and achieve "
        "its purposes, except for the powers reserved for the General Assembly.")
    art(19, "Remuneration of the Members of the Board of Directors", "The remuneration of the Board shall consist of a fixed "
        "amount and attendance allowances, within the limits set out in the Companies Law and the remuneration policy.")
    art(20, "Authorities of the Chairman, Vice-Chairman, Managing Director and Secretary", "The Board shall appoint from among "
        "its members a Chairman and a Vice-Chairman, and may appoint a Managing Director. The Chairman shall represent the "
        "company before the courts and third parties.")
    art(21, "Meetings of the Board of Directors", "The Board shall meet at least four (4) times a year upon the invitation "
        "of the Chairman.")
    art(22, "The Meeting Quorum of the Board of Directors", "A Board meeting shall be valid only if attended by at least "
        "half of its members, in person or by proxy.")
    art(23, "Deliberations of the Board of Directors", "The deliberations and resolutions of the Board shall be recorded in "
        "minutes signed by the Chairman, the attending members and the secretary.")
    chapter("Chapter Four: Shareholders Assemblies")
    art(24, "Assemblies Attendance", "Every shareholder shall have the right to attend the General Assemblies of shareholders.")
    art(25, "Ordinary General Assembly", "The Ordinary General Assembly shall be convened at least once a year within the "
        "six months following the end of the financial year.")
    art(26, "Extraordinary General Assembly", "The Extraordinary General Assembly shall be competent to amend these Bylaws, "
        "except for the provisions that may not be amended under the Companies Law.")
    art(27, "Voting in the Assemblies", "Each share shall entitle its holder to one vote. Cumulative voting shall be used in "
        "the election of the Board of Directors.")
    chapter("Chapter Five: Audit Committee")
    art(28, "Audit Committee Formation", "An Audit Committee shall be formed by a resolution of the Ordinary General Assembly, "
        "consisting of not less than three (3) and not more than five (5) members.")
    art(29, "Powers of the Audit Committee", "The Audit Committee shall monitor the business of the company and shall have "
        "the right to review its records and documents.")
    chapter("Chapter Six: Accounts Auditor")
    art(30, "Appointment of the Accounts Auditor", "The company shall have one or more auditors licensed to practise in the "
        "Kingdom, appointed annually by the Ordinary General Assembly.")
    chapter("Chapter Seven: Company Accounts and Distribution of Profits")
    art(31, "Fiscal Year", "The fiscal year of the company shall start on the first of January and end on the thirty-first of "
        "December of each year.")
    art(32, "Distribution of Profits", "The Ordinary General Assembly may resolve to distribute profits to the shareholders "
        "upon the recommendation of the Board of Directors.")
    chapter("Chapter Eight: Dissolution and Liquidation of the Company")
    art(33, "Expiration of the Company", "Upon its expiration, the company shall enter into liquidation in accordance with "
        "the Companies Law.")
    chapter("Chapter Nine: Final Provisions")
    art(34, "Applicable Law", "The Companies Law and its implementing regulations shall apply to all matters not provided "
        "for in these Bylaws.")
    art(35, "Publication", "These Bylaws shall be filed and published in accordance with the Companies Law.")
    return A


# ---------------------------------------------------------------- 03 audited financial statements (one set per year)
FS = {  # SAR '000
    2022: dict(cash=41300, rec=63800, inv=109500, pre=10200, ppe=228600, rou=22100, pay=80100, stb=50000, lc=5300, zak=2500,
               ltb=105000, lnc=16200, eosb=2000, cap=150000, re=64400, rev=431600, cogs=-291700, sd=-55400, ga=-27100,
               fin=-7600, zk=-2600, div=-10000, cfo=64000, cfi=-25900, loans=-15000, leases=-5000, cash_open=33200),
    2023: dict(cash=54900, rec=70100, inv=118200, pre=11400, ppe=239800, rou=24300, pay=88400, stb=50000, lc=5600, zak=2300,
               ltb=90000, lnc=17700, eosb=2300, cap=150000, re=112400, rev=487300, cogs=-326500, sd=-61200, ga=-29200,
               fin=-8900, zk=-2900, div=-10600, cfo=72300, cfi=-27700, loans=-15000, leases=-5400),
    2024: dict(cash=71200, rec=79600, inv=131500, pre=13100, ppe=251300, rou=26400, pay=96800, stb=45000, lc=5900, zak=6000,
               ltb=75000, lnc=17900, eosb=2800, cap=150000, re=173700, rev=548900, cogs=-362300, sd=-70800, ga=-30900,
               fin=-8100, zk=-5500, div=-10000, cfo=81300, cfi=-29400, loans=-20000, leases=-5600),
    2025: dict(cash=96400, rec=88300, inv=142700, pre=14500, ppe=268500, rou=27900, pay=104600, stb=40000, lc=6200, zak=8100,
               ltb=60000, lnc=19400, eosb=3300, cap=150000, re=246700, rev=612400, cogs=-398100, sd=-78600, ga=-33900,
               fin=-6700, zk=-7100, div=-15000, cfo=97500, cfi=-31800, loans=-20000, leases=-5500),
}
AUDIT_DATE = {2025: "18/03/2026", 2024: "20/03/2025", 2023: "21/03/2024"}


def derived(y):
    d = dict(FS[y])
    d["ca"] = d["cash"] + d["rec"] + d["inv"] + d["pre"]
    d["nca"] = d["ppe"] + d["rou"]
    d["ta"] = d["ca"] + d["nca"]
    d["cl"] = d["pay"] + d["stb"] + d["lc"] + d["zak"]
    d["ncl"] = d["ltb"] + d["lnc"] + d["eosb"]
    d["tl"] = d["cl"] + d["ncl"]
    d["eq"] = d["cap"] + d["re"]
    d["gp"] = d["rev"] + d["cogs"]
    d["op"] = d["gp"] + d["sd"] + d["ga"]
    d["pbz"] = d["op"] + d["fin"]
    d["np"] = d["pbz"] + d["zk"]
    assert d["ta"] == d["tl"] + d["eq"], (y, "balance sheet does not balance")
    return d


def check_figures():
    for y in (2022, 2023, 2024, 2025):
        c = derived(y)
        if y == 2022:
            assert c["cash"] - c["cash_open"] == c["cfo"] + c["cfi"] + c["loans"] + c["leases"] + c["div"], "2022 cash flow"
            continue
        p = derived(y - 1)
        assert c["re"] == p["re"] + c["np"] + c["div"], (y, "retained earnings")
        assert c["cash"] - p["cash"] == c["cfo"] + c["cfi"] + c["loans"] + c["leases"] + c["div"], (y, "cash flow")
        assert (c["stb"] + c["ltb"]) - (p["stb"] + p["ltb"]) == c["loans"], (y, "borrowings")


AUDITOR = letterhead("Najd Valley Chartered Accountants", [
    "Professional limited liability company - Unified National Number 7099990077 - Licence No. 323/11/999",
    "Olaya Street, Al Olaya District, Riyadh 12214, Kingdom of Saudi Arabia - www.najdvalley.example"])


def fs_set(y):
    c, p = derived(y), derived(y - 1)
    date = AUDIT_DATE[y]
    fy, py = str(y), str(y - 1)
    E = [Spacer(1, 140),
         Paragraph("MUNJID FURNISHING COMPANY<br/>(A Limited Liability Company)", CENB),
         Spacer(1, 10),
         Paragraph(f"FINANCIAL STATEMENTS<br/>FOR THE YEAR ENDED DECEMBER 31, {fy}<br/>AND INDEPENDENT AUDITOR'S REPORT", CENB),
         PageBreak()]
    E += [Paragraph("MUNJID FURNISHING COMPANY (A Limited Liability Company)", H3),
          Paragraph(f"FINANCIAL STATEMENTS FOR THE YEAR ENDED DECEMBER 31, {fy}", H3),
          table([["Index", "Page"], ["Independent auditor's report", "1 - 3"], ["Statement of financial position", "4"],
                 ["Statement of profit or loss and other comprehensive income", "5"], ["Statement of changes in equity", "6"],
                 ["Statement of cash flows", "7"], ["Notes to the financial statements", "8 - 11"]], [12, 4]), PageBreak()]
    E += [*AUDITOR, Paragraph(f"Independent auditor's report to the partners of Munjid Furnishing Company", H2),
          Paragraph("Report on the audit of the financial statements", H3), Paragraph("Our opinion", H3),
          *ps(f"In our opinion, the financial statements present fairly, in all material respects, the financial position of "
              f"Munjid Furnishing Company (the \"Company\") as at December 31, {fy}, and its financial performance and its cash "
              "flows for the year then ended in accordance with International Financial Reporting Standards, that are endorsed "
              "in the Kingdom of Saudi Arabia, and other standards and pronouncements issued by the Saudi Organization for "
              "Chartered and Professional Accountants (SOCPA)."),
          Paragraph("What we have audited", H3),
          *ps("The Company's financial statements comprise:"),
          *bullets(f"the statement of financial position as at December 31, {fy};",
                   "the statement of profit or loss and other comprehensive income for the year then ended;",
                   "the statement of changes in equity for the year then ended;",
                   "the statement of cash flows for the year then ended; and",
                   "the notes to the financial statements, comprising material accounting policy information and other "
                   "explanatory information."),
          Paragraph("Basis for opinion", H3),
          *ps("We conducted our audit in accordance with International Standards on Auditing, that are endorsed in the Kingdom "
              "of Saudi Arabia. Our responsibilities under those standards are further described in the Auditor's "
              "responsibilities for the audit of the financial statements section of our report.",
              "We believe that the audit evidence we have obtained is sufficient and appropriate to provide a basis for our opinion."),
          Paragraph("Independence", H3),
          *ps("We are independent of the Company in accordance with the International Code of Ethics for Professional "
              "Accountants (including International Independence Standards), endorsed in the Kingdom of Saudi Arabia (the "
              "\"Code\"), that is relevant to our audit of the financial statements and we have fulfilled our other ethical "
              "responsibilities in accordance with the Code's requirements."),
          Paragraph("Responsibilities of management and those charged with governance for the financial statements", H3),
          *ps("Management is responsible for the preparation and fair presentation of the financial statements in accordance "
              "with International Financial Reporting Standards, that are endorsed in the Kingdom of Saudi Arabia and other "
              "standards and pronouncements issued by SOCPA, and the applicable requirements of the Companies Law and the "
              "Company's Articles of Association, and for such internal control as management determines is necessary to "
              "enable the preparation of financial statements that are free from material misstatement, whether due to fraud "
              "or error."), PageBreak()]
    E += [Paragraph("Independent auditor's report to the partners of Munjid Furnishing Company (continued)", H2),
          *ps("In preparing the financial statements, management is responsible for assessing the Company's ability to "
              "continue as a going concern, disclosing, as applicable, matters related to going concern and using the going "
              "concern basis of accounting unless management either intends to liquidate the Company or to cease operations, "
              "or has no realistic alternative but to do so.",
              "Those charged with governance, i.e. the Managers, are responsible for overseeing the Company's financial "
              "reporting process."),
          Paragraph("Auditor's responsibilities for the audit of the financial statements", H3),
          *ps("Our objectives are to obtain reasonable assurance about whether the financial statements as a whole are free "
              "from material misstatement, whether due to fraud or error, and to issue an auditor's report that includes our "
              "opinion. Reasonable assurance is a high level of assurance, but is not a guarantee that an audit conducted in "
              "accordance with International Standards on Auditing, that are endorsed in the Kingdom of Saudi Arabia, will "
              "always detect a material misstatement when it exists. Misstatements can arise from fraud or error and are "
              "considered material if, individually or in the aggregate, they could reasonably be expected to influence the "
              "economic decisions of users taken on the basis of these financial statements.",
              "As part of an audit in accordance with International Standards on Auditing, that are endorsed in the Kingdom of "
              "Saudi Arabia, we exercise professional judgement and maintain professional scepticism throughout the audit. We also:"),
          *bullets("Identify and assess the risks of material misstatement of the financial statements, whether due to fraud or "
                   "error, design and perform audit procedures responsive to those risks, and obtain audit evidence that is "
                   "sufficient and appropriate to provide a basis for our opinion.",
                   "Obtain an understanding of internal control relevant to the audit in order to design audit procedures that "
                   "are appropriate in the circumstances, but not for the purpose of expressing an opinion on the effectiveness "
                   "of the Company's internal control.",
                   "Evaluate the appropriateness of accounting policies used and the reasonableness of accounting estimates and "
                   "related disclosures made by management.",
                   "Conclude on the appropriateness of management's use of the going concern basis of accounting and, based on "
                   "the audit evidence obtained, whether a material uncertainty exists related to events or conditions that may "
                   "cast significant doubt on the Company's ability to continue as a going concern."), PageBreak()]
    E += [Paragraph("Independent auditor's report to the partners of Munjid Furnishing Company (continued)", H2),
          *bullets("Evaluate the overall presentation, structure and content of the financial statements, including the "
                   "disclosures, and whether the financial statements represent the underlying transactions and events in a "
                   "manner that achieves fair presentation."),
          *ps("We communicate with those charged with governance regarding, among other matters, the planned scope and timing "
              "of the audit and significant audit findings, including any significant deficiencies in internal control that we "
              "identify during our audit."),
          Spacer(1, 18),
          *ps("Najd Valley Chartered Accountants", "Abdulrahman S. Al-Fahad<br/>Licence Number 999",
              f"Riyadh, {dt(date)}"), PageBreak()]
    t = lambda k: [money(c[k]), money(p[k])]  # noqa: E731
    E += [Paragraph(f"MUNJID FURNISHING COMPANY (A Limited Liability Company)<br/>STATEMENT OF FINANCIAL POSITION AS AT "
                    f"DECEMBER 31, {fy}<br/>(All amounts in Saudi Riyals thousands unless otherwise stated)", H3),
          table([["", "Note", fy, py],
                 ["ASSETS", "", "", ""],
                 ["Property, plant and equipment", "4", *t("ppe")], ["Right-of-use assets", "", *t("rou")],
                 ["Total non-current assets", "", *t("nca")],
                 ["Inventories", "5", *t("inv")], ["Trade receivables", "", *t("rec")], ["Prepayments and other receivables", "", *t("pre")],
                 ["Cash and cash equivalents", "", *t("cash")], ["Total current assets", "", *t("ca")],
                 ["TOTAL ASSETS", "", *t("ta")],
                 ["EQUITY AND LIABILITIES", "", "", ""],
                 ["Share capital", "1", *t("cap")], ["Retained earnings", "", *t("re")], ["Total equity", "", *t("eq")],
                 ["Long-term borrowings", "6", *t("ltb")], ["Lease liabilities - non-current", "", *t("lnc")],
                 ["Employees' end-of-service benefits", "", *t("eosb")], ["Total non-current liabilities", "", *t("ncl")],
                 ["Trade payables and accruals", "", *t("pay")], ["Short-term borrowings and current portion", "6", *t("stb")],
                 ["Lease liabilities - current", "", *t("lc")], ["Zakat payable", "8", *t("zak")],
                 ["Total current liabilities", "", *t("cl")], ["Total liabilities", "", *t("tl")],
                 ["TOTAL EQUITY AND LIABILITIES", "", money(c["tl"] + c["eq"]), money(p["tl"] + p["eq"])]],
                [8.5, 1.5, 3, 3], numeric_from=2, bold_rows=(1, 4, 9, 10, 11, 14, 18, 23, 24, 25)), PageBreak()]
    E += [Paragraph(f"MUNJID FURNISHING COMPANY (A Limited Liability Company)<br/>STATEMENT OF PROFIT OR LOSS AND OTHER "
                    f"COMPREHENSIVE INCOME FOR THE YEAR ENDED DECEMBER 31, {fy}<br/>(All amounts in Saudi Riyals thousands)", H3),
          table([["", "Note", fy, py], ["Revenue", "3", *t("rev")], ["Cost of revenue", "", *t("cogs")],
                 ["Gross profit", "", *t("gp")], ["Selling and distribution expenses", "", *t("sd")],
                 ["General and administrative expenses", "", *t("ga")], ["Operating profit", "", *t("op")],
                 ["Finance costs", "6", *t("fin")], ["Profit before zakat", "", *t("pbz")], ["Zakat", "8", *t("zk")],
                 ["Net profit for the year", "", *t("np")], ["Other comprehensive income", "", "-", "-"],
                 ["Total comprehensive income for the year", "", *t("np")]],
                [8.5, 1.5, 3, 3], numeric_from=2, bold_rows=(3, 6, 10, 12)), PageBreak()]
    open_re_py = p["re"] - p["np"] - p["div"]  # retained earnings at January 1 of the comparative year
    cash_open_py = derived(y - 2)["cash"] if y - 2 in FS else p["cash_open"]
    E += [Paragraph(f"MUNJID FURNISHING COMPANY (A Limited Liability Company)<br/>STATEMENT OF CHANGES IN EQUITY FOR THE YEAR "
                    f"ENDED DECEMBER 31, {fy}<br/>(All amounts in Saudi Riyals thousands)", H3),
          table([["", "Share capital", "Retained earnings", "Total"],
                 [f"Balance at January 1, {py}", money(p["cap"]), money(open_re_py), money(p["cap"] + open_re_py)],
                 ["Net profit for the year", "-", money(p["np"]), money(p["np"])],
                 ["Dividends", "-", money(p["div"]), money(p["div"])],
                 [f"Balance at December 31, {py}", money(p["cap"]), money(p["re"]), money(p["eq"])],
                 ["Net profit for the year", "-", money(c["np"]), money(c["np"])],
                 ["Dividends", "-", money(c["div"]), money(c["div"])],
                 [f"Balance at December 31, {fy}", money(c["cap"]), money(c["re"]), money(c["eq"])]],
                [7, 3, 3.5, 3], numeric_from=1, bold_rows=(4, 7)), PageBreak()]
    pc = lambda k: [money(c[k]), money(p[k])]  # noqa: E731
    E += [Paragraph(f"MUNJID FURNISHING COMPANY (A Limited Liability Company)<br/>STATEMENT OF CASH FLOWS FOR THE YEAR ENDED "
                    f"DECEMBER 31, {fy}<br/>(All amounts in Saudi Riyals thousands)", H3),
          table([["", fy, py], ["Net cash generated from operating activities", *pc("cfo")],
                 ["Net cash used in investing activities", *pc("cfi")], ["Repayment of borrowings", *pc("loans")],
                 ["Payment of lease liabilities", *pc("leases")], ["Dividends paid", *pc("div")],
                 ["Net cash used in financing activities", money(c["loans"] + c["leases"] + c["div"]),
                  money(p["loans"] + p["leases"] + p["div"])],
                 ["Net increase in cash and cash equivalents", money(c["cash"] - p["cash"]),
                  money(p["cash"] - cash_open_py)],
                 ["Cash and cash equivalents at beginning of the year", money(p["cash"]), money(cash_open_py)],
                 ["Cash and cash equivalents at end of the year", money(c["cash"]), money(p["cash"])]],
                [9.5, 3, 3], numeric_from=1, bold_rows=(6, 7, 9)), PageBreak()]
    facility = ("The Company also has an unutilised revolving Murabaha facility of SAR 80 million available until "
                "December 31, 2028." if y == 2025 else "")
    E += [Paragraph("NOTES TO THE FINANCIAL STATEMENTS", H2),
          Paragraph("1. Corporate information", H3),
          *ps("Munjid Furnishing Company (the \"Company\") is a limited liability company registered in Riyadh, Kingdom of Saudi "
              "Arabia, under unified national number 7099990001 dated " + dt("14/03/2012") + ". Since its establishment in 2012 "
              "the Company has been engaged in the manufacture of upholstered furniture, mattresses and curtains and the retail "
              "sale of furniture and home furnishings. The Company operates one factory in the Second Industrial City in Riyadh "
              "and 23 showrooms across the Kingdom.",
              "There has been no change in the principal activity of the Company during the years presented.",
              f"The share capital of the Company is SAR 150 million divided into 15 million shares of SAR 10 each, fully paid."),
          Paragraph("2. Basis of preparation", H3),
          *ps("These financial statements have been prepared in accordance with International Financial Reporting Standards that "
              "are endorsed in the Kingdom of Saudi Arabia and other standards and pronouncements that are issued by SOCPA "
              "(collectively referred to as \"IFRS as endorsed in KSA\"). They have been prepared under the historical cost "
              "convention, except for employees' end-of-service benefits, which are measured at the present value of the "
              "defined benefit obligation. The financial statements are presented in Saudi Riyals, rounded to the nearest thousand."),
          Paragraph("3. Material accounting policy information", H3),
          *ps("<b>Revenue.</b> Revenue from the sale of furniture is recognised at the point in time when control of the goods "
              "passes to the customer, being on delivery. <b>Inventories.</b> Inventories are measured at the lower of cost and "
              "net realisable value, using the weighted average method. <b>Property, plant and equipment.</b> Stated at cost less "
              "accumulated depreciation, depreciated on a straight-line basis. <b>Zakat.</b> The Company is subject to zakat in "
              "accordance with the regulations of the Zakat, Tax and Customs Authority."), PageBreak(),
          Paragraph("NOTES TO THE FINANCIAL STATEMENTS (continued)", H2),
          Paragraph("4. Property, plant and equipment", H3),
          *ps(f"Property, plant and equipment comprise the factory buildings, machinery and showroom fit-out, with a net book value "
              f"of SAR {c['ppe']:,} thousand (December 31, {py}: SAR {p['ppe']:,} thousand)."),
          Paragraph("5. Inventories", H3),
          *ps(f"Inventories comprise raw materials, work in progress and finished goods of SAR {c['inv']:,} thousand "
              f"(December 31, {py}: SAR {p['inv']:,} thousand)."),
          Paragraph("6. Borrowings", H3),
          *ps(f"The Company has Murabaha facilities from local banks, secured by promissory notes. Total borrowings at December 31, "
              f"{fy} were SAR {c['stb'] + c['ltb']:,} thousand (December 31, {py}: SAR {p['stb'] + p['ltb']:,} thousand), repayable "
              f"in equal annual instalments of SAR 20 million. " + facility),
          Paragraph("7. Related party transactions", H3),
          *ps("Related parties comprise the partners, key management personnel and Al-Munjid Family Holding Company. Transactions "
              "with related parties during the year were limited to the remuneration of key management personnel."),
          Paragraph("8. Zakat", H3),
          *ps(f"The zakat charge for the year was SAR {-c['zk']:,} thousand. The Company has filed its zakat returns up to "
              f"{py} and obtained zakat certificates."),
          Paragraph("9. Subsequent events", H3),
          *ps("There were no events after the reporting date that require adjustment of, or disclosure in, these financial statements."),
          Paragraph("10. Approval of the financial statements", H3),
          *ps(f"These financial statements were approved by the Managers on {dt(date)}.")]
    return E


# ---------------------------------------------------------------- 04 interim management accounts
def interim():
    return [*MUNJID_HEAD, Paragraph("Interim Management Accounts<br/>For the six-month period ended June 30, 2026", TITLE),
            *ps("<b>These management accounts have not been audited or reviewed by the Company's external auditor.</b> They were "
                "prepared by the Finance Department for internal monitoring and were presented to the Managers on "
                + dt("10/08/2026") + ".", "(All amounts in Saudi Riyals thousands)"),
            table([["", "Six months ended June 30, 2026", "Six months ended June 30, 2025"],
                   ["Revenue", "331,200", "296,800"], ["Cost of revenue", "(213,300)", "(193,400)"],
                   ["Gross profit", "117,900", "103,400"], ["Operating expenses", "(59,600)", "(53,700)"],
                   ["Finance costs", "(3,100)", "(3,600)"], ["Zakat", "(6,100)", "(3,400)"],
                   ["Net profit for the period", "49,100", "42,700"]], [7, 4.5, 4.5], numeric_from=1, bold_rows=(3, 7)),
            Spacer(1, 8),
            table([["", "June 30, 2026", "December 31, 2025"], ["Cash and cash equivalents", "104,800", "96,400"],
                   ["Total current assets", "362,500", "341,900"], ["Total current liabilities", "164,200", "158,900"],
                   ["Total borrowings", "90,000", "100,000"], ["Total equity", "445,800", "396,700"]],
                  [7, 4.5, 4.5], numeric_from=1)]


# ---------------------------------------------------------------- 05 working capital forecast
def working_capital():
    return [*MUNJID_HEAD, Paragraph("Working Capital Statement and 12-Month Cash Flow Forecast", TITLE),
            *ps("Prepared by the Chief Financial Officer and approved by the Managers on " + dt("15/10/2026") + ". The forecast "
                "covers the twelve months from January 1, 2027, being the expected date of publication of the prospectus, to "
                "December 31, 2027.", "(All amounts in Saudi Riyals thousands)"),
            table([["", "Q1 2027", "Q2 2027", "Q3 2027", "Q4 2027", "Total"],
                   ["Opening cash", "98,000", "103,600", "112,900", "118,300", "98,000"],
                   ["Cash generated from operations", "28,100", "31,800", "27,400", "36,900", "124,200"],
                   ["Capital expenditure", "(12,500)", "(12,500)", "(12,000)", "(14,000)", "(51,000)"],
                   ["Repayment of borrowings", "(10,000)", "(10,000)", "(10,000)", "(10,000)", "(40,000)"],
                   ["Closing cash", "103,600", "112,900", "118,300", "131,200", "131,200"],
                   ["Undrawn revolving Murabaha facility", "80,000", "80,000", "80,000", "80,000", "80,000"]],
                  [5.3, 2.2, 2.2, 2.2, 2.2, 2.4], numeric_from=1, bold_rows=(5,)),
            Spacer(1, 8),
            Paragraph("Key assumptions", H2),
            *bullets("Revenue growth of 8% in 2027, in line with the growth achieved in 2025 and the first half of 2026.",
                     "Gross margin of 35%, in line with the audited results for 2025.",
                     "Capital expenditure for three new showrooms and the upholstery line upgrade.",
                     "No dividends are paid during the forecast period. No proceeds from the offering are assumed."),
            Paragraph("Statement", H2),
            *ps("Based on this forecast, the Managers are of the opinion that the Company has sufficient working capital for at "
                "least the twelve months following the date of publication of the prospectus. Closing cash remains above SAR 100 "
                "million in every quarter, before the undrawn revolving Murabaha facility of SAR 80 million.")]


# ---------------------------------------------------------------- 06 board and executives
def board_information():
    rows = [["No.", "Name", "Position", "Nationality", "Capacity", "Board committees"],
            ["1", "Khalid Saad Al-Munjid", "Chairman of the Board and Chief Executive Officer", "Saudi", "Executive", "-"],
            ["2", "Fahad Saad Al-Munjid", "Vice Chairman", "Saudi", "Non-executive", "Nomination and Remuneration Committee"],
            ["3", "Nora Khalid Al-Munjid", "Director", "Saudi", "Non-executive", "Audit Committee"],
            ["4", "Omar Abdulaziz Al-Harbi", "Director", "Saudi", "Independent",
             "Audit Committee (Chair); Nomination and Remuneration Committee (Chair)"],
            ["5", "Saleh Ibrahim Al-Dosari", "Director", "Saudi", "Non-executive", "Nomination and Remuneration Committee"],
            ["6", "Majed Turki Al-Otaibi", "Director and Chief Operating Officer", "Saudi", "Executive", "Audit Committee"],
            ["7", "Reem Hamad Al-Qahtani", "Director and Chief Commercial Officer", "Saudi", "Executive", "-"]]
    cv = lambda name, role, text: KeepTogether([Paragraph(f"{name} - {role}", H2), *ps(text)])  # noqa: E731
    return [*MUNJID_HEAD, Paragraph("Board of Directors and Senior Management", TITLE),
            Paragraph("1. Board of Directors", H1),
            *ps("The Partners' Assembly resolved on " + dt("02/09/2026") + " that the following persons will form the first Board "
                "of Directors of the company after its conversion into a joint stock company, for a term of four years from the "
                "date of registration of the conversion. The Board consists of seven (7) members."),
            table(rows, [0.8, 3.2, 3.4, 1.9, 2.5, 5.2]),
            Spacer(1, 4), *ps("Source: Partners' Assembly resolution and company information.", style=SMALL),
            Paragraph("2. Senior Management", H1),
            table([["Name", "Position", "Nationality", "Date of joining", "Age"],
                   ["Khalid Saad Al-Munjid", "Chief Executive Officer", "Saudi", "2012", "45"],
                   ["Yousef Nasser Al-Shehri", "Chief Financial Officer", "Saudi", "2019", "39"],
                   ["Majed Turki Al-Otaibi", "Chief Operating Officer", "Saudi", "2015", "43"],
                   ["Reem Hamad Al-Qahtani", "Chief Commercial Officer", "Saudi", "2017", "37"]], [4.5, 4.5, 2.4, 2.6, 2]),
            PageBreak(),
            Paragraph("3. Summary of the Curriculum Vitae of Senior Management", H1),
            cv("Khalid Saad Al-Munjid", "Chief Executive Officer",
               "Founder of Munjid Furnishing Company in 2012 and its General Manager since then. Over 22 years of experience in "
               "furniture manufacturing and retail. Previously Production Manager at a furniture manufacturer in Riyadh "
               "(2004-2011). Bachelor's degree in Industrial Engineering, King Saud University (2003)."),
            cv("Yousef Nasser Al-Shehri", "Chief Financial Officer",
               "Chief Financial Officer since 2019. Over 16 years of experience in finance. Previously Finance Manager at a "
               "listed Saudi retail company (2013-2019) and auditor at an international audit firm (2009-2013). Bachelor's degree "
               "in Accounting, King Abdulaziz University (2009). SOCPA fellowship (2014)."),
            PageBreak(),
            cv("Majed Turki Al-Otaibi", "Chief Operating Officer",
               "Chief Operating Officer since 2015, responsible for the factory, supply chain and logistics. Over 18 years of "
               "experience in manufacturing operations. Previously Plant Manager at a building materials manufacturer (2008-2015). "
               "Master's degree in Operations Management, King Fahd University of Petroleum and Minerals (2008)."),
            cv("Reem Hamad Al-Qahtani", "Chief Commercial Officer",
               "Chief Commercial Officer since 2017, responsible for the showroom network, online sales and marketing. Over 14 "
               "years of experience in retail. Previously Retail Operations Manager at a home furnishings retailer (2012-2017). "
               "Bachelor's degree in Marketing, Prince Sultan University (2011).")]


# ---------------------------------------------------------------- 07 governance manual
def governance_manual():
    S = lambda t: Paragraph(t, H1)  # noqa: E731
    return [*MUNJID_HEAD, Paragraph("Corporate Governance Manual", TITLE),
            *ps("Approved by the Partners' Assembly on " + dt("02/09/2026") + ". This manual applies from the date of registration "
                "of the conversion of the company into a joint stock company and is based on the Corporate Governance Regulations "
                "issued by the Capital Market Authority.", style=CEN),
            Paragraph("Table of Contents", H2),
            table([["Section", "Title"], ["1", "Conflict of Interest Policy"], ["2", "Standards and Procedures for Board Membership"],
                   ["3", "Audit Committee Charter"], ["4", "Nomination and Remuneration Committee"], ["5", "Remuneration Policy"],
                   ["6", "Internal Control and Risk Management"], ["7", "Code of Professional Conduct"]], [2.5, 13]),
            S("1. Conflict of Interest Policy"),
            *ps("1.1 A director shall disclose to the Board any direct or indirect interest in the business and contracts made for "
                "the company's account. The disclosure shall be recorded in the minutes of the Board meeting.",
                "1.2 The director concerned shall not vote on any resolution in which he has an interest.",
                "1.3 Business and contracts in which a director has an interest require the authorisation of the Ordinary General "
                "Assembly, renewed annually.",
                "1.4 A director may not engage in any business that competes with the company without the authorisation of the "
                "Ordinary General Assembly."),
            S("2. Standards and Procedures for Board Membership"),
            *ps("2.1 Candidates shall have the competence, professional experience and time needed to perform their duties, and "
                "shall not have been convicted of a crime involving dishonesty.",
                "2.2 The Nomination and Remuneration Committee reviews the candidates and recommends them to the General Assembly.",
                "2.3 Directors are elected by the General Assembly by cumulative voting for a term not exceeding four years.",
                "2.4 A director may not be a member of the boards of more than five listed joint stock companies at the same time."),
            PageBreak(),
            S("3. Audit Committee Charter"),
            *ps("3.1 <b>Formation.</b> The Audit Committee is formed by a resolution of the General Assembly and consists of three "
                "members: Omar Abdulaziz Al-Harbi (Chair, independent director, chartered accountant), Nora Khalid Al-Munjid "
                "(non-executive director) and Majed Turki Al-Otaibi (director and Chief Operating Officer).",
                "3.2 <b>Duties.</b> The Committee monitors the company's business, reviews the interim and annual financial "
                "statements before they are presented to the Board, recommends the appointment of the external auditor, "
                "oversees the auditor's independence and reviews the internal control system.",
                "3.3 <b>Meetings.</b> The Committee meets at least four times a year. A meeting is valid if attended by a majority "
                "of its members.",
                "3.4 <b>Reports.</b> The Committee submits an annual report on its work to the General Assembly."),
            S("4. Nomination and Remuneration Committee"),
            *ps("4.1 The Board has formed a combined Nomination and Remuneration Committee of three members: Omar Abdulaziz "
                "Al-Harbi (Chair, independent director), Fahad Saad Al-Munjid (non-executive director) and Saleh Ibrahim "
                "Al-Dosari (non-executive director). No executive director is a member of the Committee.",
                "4.2 The charter of the Nomination and Remuneration Committee, setting out its duties, rules and procedures, has "
                "not yet been prepared. It will be submitted to the first General Assembly after conversion."),
            S("5. Remuneration Policy"),
            *ps("5.1 Directors receive an annual fixed fee of SAR 200,000 and an attendance allowance of SAR 5,000 for each Board "
                "or committee meeting, within the limits set out in the Companies Law.",
                "5.2 Senior executives receive a fixed salary and an annual bonus linked to the company's net profit and to "
                "individual performance targets set by the Board.",
                "5.3 The Nomination and Remuneration Committee reviews this policy every year and recommends any changes to the Board."),
            PageBreak(),
            S("6. Internal Control and Risk Management"),
            *ps("6.1 The Board approved the internal control framework on " + dt("15/10/2026") + ". The framework sets authority "
                "limits, segregation of duties and monthly reconciliations.",
                "6.2 A risk management unit headed by the Risk Manager reports to the Chief Executive Officer and maintains the "
                "company's risk register, which is presented to the Audit Committee every quarter.",
                "6.3 The company does not yet have an internal audit unit. The Board plans to appoint an internal auditor during 2027."),
            S("7. Code of Professional Conduct"),
            *ps("7.1 All directors, executives and employees shall act honestly and in good faith, protect confidential "
                "information, and comply with the laws of the Kingdom.",
                "7.2 They shall avoid situations where their personal interests conflict with those of the company, and refuse "
                "gifts that could influence their decisions.",
                "7.3 Breaches of this code are reported to the Chief Executive Officer and may lead to disciplinary action."),
            Spacer(1, 10), *ps("End of manual.", style=SMALL)]


# ---------------------------------------------------------------- 08 corporate approvals
def signatures(names):
    return table([["Name", "Signature"]] + [[n, ""] for n in names], [8, 7])


def corporate_approvals():
    partners = ["Khalid Saad Al-Munjid", "Fahad Saad Al-Munjid",
                "Al-Munjid Family Holding Company, represented by Nora Khalid Al-Munjid", "Saleh Ibrahim Al-Dosari"]
    return [*MUNJID_HEAD, Paragraph("Minutes of the Partners' Assembly Meeting", TITLE),
            *ps("On Wednesday " + dt("02/09/2026") + ", at 10:00 a.m., the Partners' Assembly of Munjid Furnishing Company met "
                "at the company's head office in Riyadh, upon the invitation of the General Manager.",
                "<b>Attendance:</b> all partners attended, holding 100% of the capital. The quorum was therefore met. The meeting "
                "was chaired by Khalid Saad Al-Munjid, and Yousef Nasser Al-Shehri acted as secretary."),
            Paragraph("Resolutions", H2),
            *ps("After discussion, the partners unanimously resolved the following:",
                "1. To convert the company from a limited liability company into a Saudi joint stock company with a capital of SAR "
                "150,000,000 divided into 15,000,000 ordinary shares of SAR 10 each, and to approve the draft bylaws attached to "
                "these minutes.",
                "2. To approve the Corporate Governance Manual, the Disclosure Policy and the Insider Dealing and Blackout Period "
                "Policy, to take effect from the registration of the conversion.",
                "3. To approve the composition of the first Board of Directors after conversion, as set out in the attached list.",
                "4. The partners note the company's intention to offer 30% of its shares to the public and list them on the Main "
                "Market of the Saudi Exchange. The decision to offer the shares to the public will be presented to the first "
                "Extraordinary General Assembly of the company after the conversion is registered.",
                "5. To authorise the General Manager to complete the conversion procedures with the Ministry of Commerce."),
            Paragraph("Indicative timeline", H2),
            table([["Step", "Expected date"], ["Registration of the conversion", "December 2026"],
                   ["Filing of the application with the Capital Market Authority", "First quarter of 2027"],
                   ["Expected approval of the application", "Second quarter of 2027"]], [10, 6]),
            Spacer(1, 8), *ps("The meeting ended at 11:30 a.m.", "<b>Partners' signatures</b>"), signatures(partners),
            PageBreak(),
            Paragraph("Board of Directors Resolution No. (3/2026)", TITLE),
            *ps("Appointment of the company's representatives before the Capital Market Authority", style=CEN),
            *ps("On " + dt("20/10/2026") + ", the Board of Directors of Munjid Furnishing Company (under conversion into a joint "
                "stock company) met at the head office in Riyadh. Six of the seven directors attended; the quorum was met.",
                "The Board unanimously resolved to appoint the following persons as the company's representatives before the "
                "Capital Market Authority for all relevant purposes relating to the Capital Market Law, the Companies Law and "
                "their implementing regulations:"),
            table([["Name", "Position", "Office phone", "Mobile", "E-mail"],
                   ["Fahad Saad Al-Munjid", "Vice Chairman (director)", "+966 11 000 0101", "+966 50 000 0101",
                    "f.almunjid@munjid.example"],
                   ["Yousef Nasser Al-Shehri", "Chief Financial Officer (senior executive)", "+966 11 000 0102",
                    "+966 50 000 0102", "y.alshehri@munjid.example"]], [3.4, 4, 3, 3, 3.6]),
            Spacer(1, 6),
            *ps("Office address of both representatives: Munjid Furnishing Company, 4821 Al Sulay District, Riyadh 14322."),
            *ps("<b>Directors' signatures</b>"),
            signatures(["Khalid Saad Al-Munjid (Chairman)", "Fahad Saad Al-Munjid (Vice Chairman)", "Nora Khalid Al-Munjid",
                        "Omar Abdulaziz Al-Harbi", "Saleh Ibrahim Al-Dosari", "Majed Turki Al-Otaibi"])]


# ---------------------------------------------------------------- 09 disclosure policy
def disclosure_policy():
    S = lambda t: Paragraph(t, H1)  # noqa: E731
    return [*MUNJID_HEAD, Paragraph("Disclosure Policy and Material Events Procedure", TITLE),
            *ps("Approved by the Partners' Assembly on " + dt("02/09/2026") + ". Applies from the date the company's shares are "
                "listed on the Saudi Exchange.", style=CEN),
            S("1. Purpose and Scope"),
            *ps("This policy sets out how the company discloses information to the Capital Market Authority, the Exchange and the "
                "public. It applies to the directors, senior executives and employees of the company."),
            S("2. Principles"),
            *ps("2.1 All disclosures shall be complete, clear, accurate and not misleading, and shall be made through the means "
                "specified by the Exchange.",
                "2.2 Information about material developments is confidential until disclosed. Before disclosure it may not be given "
                "to any third party except advisors and other persons who need it to perform their duties, who shall be informed "
                "in writing that the information is confidential and that they must not deal in the company's securities until "
                "it is public.",
                "2.3 If disclosure of a matter would be unduly detrimental to the company and omission is not likely to mislead "
                "investors, the company may apply to the Capital Market Authority for an exemption.",
                "2.4 The Disclosure Committee decides whether a public statement is needed in response to rumours about material "
                "developments."),
            S("3. Material Developments"),
            *ps("3.1 The company shall disclose to the Authority and the public without delay any material development in its "
                "sphere of activity that is not public knowledge and that may affect its assets, liabilities, financial position "
                "or the general course of its business, and that may lead to a change in the price of its shares.",
                "3.2 A development is material if a prudent investor would be likely to consider it in making an investment decision.",
                "3.3 Without limitation, the following events are disclosed:"),
            *bullets("transactions to buy, sell, lease or mortgage assets of 10% or more of net assets;",
                     "debt outside the ordinary course of business of 10% or more of net assets; losses of 10% or more of net assets;",
                     "significant changes in the production environment or activity;",
                     "changes in the Board, the Audit Committee or the CEO;",
                     "disputes of 5% or more of net assets, and judicial decisions against the Board or a director;",
                     "increases or decreases of 10% or more in net assets or gross profit;",
                     "contracts of 5% or more of revenue, and related party transactions of 1% or more of revenue;",
                     "interruptions of principal activities of 5% or more of revenue;",
                     "changes in the bylaws or head office, and a change of external auditor;",
                     "winding-up, dissolution and all procedures under the Bankruptcy Law, and court decisions affecting assets;",
                     "the call for and outcome of general assemblies; proposed changes in capital;",
                     "dividend decisions, including a decision not to pay expected dividends; share buy-backs; and changes in "
                     "the rights attaching to shares."),
            PageBreak(),
            S("4. Board Report and Shareholder Documents"),
            *ps("4.1 The Board prepares an annual report in accordance with the Companies Law and the Corporate Governance Regulations.",
                "4.2 Copies of all notices and documents sent to shareholders are also sent to the Authority, unless they were "
                "disclosed on the Exchange.",
                "4.3 Directors and senior executives shall exercise their powers and carry out their duties in the interests of "
                "the company."),
            S("5. Financial Statements"),
            *ps("Interim and annual financial statements are disclosed after they are approved by the Board."),
            S("6. Responsibilities"),
            *ps("6.1 The Disclosure Committee consists of the Chief Executive Officer, the Chief Financial Officer and the Head of "
                "Legal. The Chief Financial Officer prepares announcements and the Chief Executive Officer approves them before "
                "publication.",
                "6.2 Any employee who becomes aware of a possible material development shall inform the Chief Financial Officer "
                "immediately."),
            S("7. Review"),
            *ps("The Board reviews this policy at least once every two years.")]


# ---------------------------------------------------------------- 10 insider dealing policy
def insider_policy():
    S = lambda t: Paragraph(t, H1)  # noqa: E731
    return [*MUNJID_HEAD, Paragraph("Insider Dealing and Blackout Period Policy", TITLE),
            *ps("Approved by the Partners' Assembly on " + dt("02/09/2026") + ". Applies from the date the company's shares are "
                "listed on the Saudi Exchange.", style=CEN),
            S("1. Scope"),
            *ps("This policy applies to the directors, senior executives and Audit Committee members of the company and their "
                "associates (the \"Covered Persons\")."),
            S("2. Blackout Periods"),
            *ps("The Covered Persons may not deal in any securities of the company:",
                "(a) during the fifteen (15) calendar days before the end of each financial quarter and until the date the reviewed "
                "interim financial statements for that quarter are disclosed; and",
                "(b) during the fifteen (15) calendar days before the end of the financial year and until the date the audited "
                "annual financial statements are disclosed."),
            S("3. Exceptions"),
            *ps("The blackout periods do not apply to exercising subscription rights in a rights issue or to selling those rights."),
            S("4. Leaving the Company"),
            *ps("When a director, Audit Committee member or senior executive leaves office, the company notifies the Exchange, and "
                "the person remains subject to this policy until the end of the blackout period in which he left."),
            S("5. Inside Information"),
            *ps("No person may deal in the company's securities while in possession of inside information, or pass that "
                "information to another person. The Legal Department keeps a list of persons who have access to inside information."),
            S("6. Breaches"),
            *ps("Breaches of this policy are reported to the Audit Committee and may also constitute violations of the Capital "
                "Market Law.")]


# ---------------------------------------------------------------- 11 ownership records
def ownership_records():
    return [*MUNJID_HEAD, Paragraph("Partners Register and Substantial Shareholder Procedures", TITLE),
            Paragraph("1. Partners register (after conversion)", H1),
            table([["Partner", "Nationality / place of registration", "Number of shares", "Ownership"],
                   ["Khalid Saad Al-Munjid", "Saudi", "6,000,000", "40%"],
                   ["Fahad Saad Al-Munjid", "Saudi", "4,500,000", "30%"],
                   ["Al-Munjid Family Holding Company", "Riyadh", "3,000,000", "20%"],
                   ["Saleh Ibrahim Al-Dosari", "Saudi", "1,500,000", "10%"],
                   ["Total", "", "15,000,000", "100%"]], [6, 4.5, 3.5, 2.5], bold_rows=(5,)),
            *ps("Al-Munjid Family Holding Company is owned by Khalid Saad Al-Munjid (50%) and Fahad Saad Al-Munjid (50%).", style=SMALL),
            Paragraph("2. Procedures after listing", H1),
            *ps("2.1 Any person who becomes the owner of, or interested in, 5% or more of the company's voting shares, or whose "
                "holding changes, shall notify the Exchange by the end of the third trading day after the event, using the "
                "Exchange form. The notice states the names of the owners, details of the ownership and any loans or financial "
                "support received for it.",
                "2.2 Shares held by a person's relatives, by companies he controls and by persons acting in concert with him are "
                "counted as his.",
                "2.3 The Legal Department keeps the register of substantial shareholders up to date and checks it against the "
                "Securities Depository Center's report every month.",
                "2.4 Lock-up: the substantial shareholders named in the prospectus shall not dispose of any of their shares for "
                "six months from the start of trading. Where the registered owner differs from the beneficial owner, the "
                "beneficial owner undertakes that the registered holder will not dispose of the shares. Bonus shares received "
                "during the lock-up period are locked up for the remainder of that period.")]


# ---------------------------------------------------------------- 12 group structure, 13 related persons
def structure():
    return [*MUNJID_HEAD, Paragraph("Presentation of the Company's Structure", TITLE),
            Paragraph("1. Legal structure", H1),
            *ps("Munjid Furnishing Company has no subsidiaries and no investments in other companies. Its factory and its 23 "
                "showrooms are branches registered under the company's unified national number."),
            table([["Level", "Entity"], ["Shareholders", "Khalid Saad Al-Munjid 40%, Fahad Saad Al-Munjid 30%, Al-Munjid Family "
                                                          "Holding Company 20%, Saleh Ibrahim Al-Dosari 10%"],
                   ["Company", "Munjid Furnishing Company"],
                   ["Branches", "Factory - Second Industrial City, Riyadh; 23 showrooms (Riyadh 11, Jeddah 6, Dammam 4, Madinah 2)"]],
                  [3.5, 13]),
            Paragraph("2. Restructuring", H1),
            *ps("The company has not undergone any restructuring, acquisition, merger or disposal in the last three years. The only "
                "planned change is its conversion into a joint stock company.")]


def related_persons():
    return [*MUNJID_HEAD, Paragraph("List of Directors, Senior Executives, Shareholders and Their Relatives", TITLE),
            *ps("Civil registry numbers are placeholders used only in this synthetic test.", style=SMALL),
            table([["Name", "Role", "Civil registry no.", "Relatives (name, relationship, civil registry no.)"],
                   ["Khalid Saad Al-Munjid", "Chairman, CEO, shareholder", "1000000001",
                    "Fahad Saad Al-Munjid, brother, 1000000002; Nora Khalid Al-Munjid, daughter, 1000000003"],
                   ["Fahad Saad Al-Munjid", "Vice Chairman, shareholder", "1000000002", "Khalid Saad Al-Munjid, brother, 1000000001"],
                   ["Nora Khalid Al-Munjid", "Director", "1000000003", "Khalid Saad Al-Munjid, father, 1000000001"],
                   ["Omar Abdulaziz Al-Harbi", "Independent director", "1000000004", "None"],
                   ["Saleh Ibrahim Al-Dosari", "Director, shareholder", "1000000005", "None"],
                   ["Majed Turki Al-Otaibi", "Director, COO", "1000000006", "None"],
                   ["Reem Hamad Al-Qahtani", "Director, CCO", "1000000007", "None"],
                   ["Yousef Nasser Al-Shehri", "CFO", "1000000008", "None"],
                   ["Al-Munjid Family Holding Company", "Shareholder", "Unified no. 7099990002",
                    "Owned by Khalid Saad Al-Munjid and Fahad Saad Al-Munjid"]], [4, 3.6, 2.8, 6.4])]


DOCS = [
    ("01_commercial_registration", "commercial_registration", commercial_registration),
    ("02_draft_bylaws", "articles_of_association", bylaws),
    ("03a_audited_financial_statements_2025", "financial_statements", lambda: fs_set(2025)),
    ("03b_audited_financial_statements_2024", "financial_statements", lambda: fs_set(2024)),
    ("03c_audited_financial_statements_2023", "financial_statements", lambda: fs_set(2023)),
    ("04_interim_management_accounts_H1_2026", "financial_statements", interim),
    ("05_working_capital_statement", "financial_statements", working_capital),
    ("06_board_and_senior_management", "board_information", board_information),
    ("07_corporate_governance_manual", "governance_documents", governance_manual),
    ("08_partners_and_board_resolutions", "corporate_approvals", corporate_approvals),
    ("09_disclosure_policy", "disclosure_and_insider_policies", disclosure_policy),
    ("10_insider_dealing_policy", "disclosure_and_insider_policies", insider_policy),
    ("11_partners_register_and_procedures", "ownership_records", ownership_records),
    ("12_company_structure_presentation", "filing_documents", structure),
    ("13_related_persons_list", "board_information", related_persons),
]


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(colors.HexColor("#8C8C8C"))
    canvas.drawString(2 * cm, 1.1 * cm, FOOTER)
    canvas.drawRightString(A4[0] - 2 * cm, 1.1 * cm, str(doc.page))
    canvas.restoreState()


def main():
    check_figures()
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.pdf"):
        old.unlink()
    room = pymupdf.open()
    index = []
    for name, doc_type, build in DOCS:
        path = OUT / f"{name}.pdf"
        SimpleDocTemplate(str(path), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm,
                          bottomMargin=2 * cm, title=name.split("_", 1)[1].replace("_", " "),
                          author="Adrej synthetic test data").build(build(), onFirstPage=footer, onLaterPages=footer)
        with pymupdf.open(path) as d:
            index.append({"document": name, "document_type": doc_type, "first_page": len(room) + 1,
                          "last_page": len(room) + len(d)})
            room.insert_pdf(d)
    room.save(OUT / "Munjid_data_room.pdf")
    (OUT / "index.json").write_text(json.dumps(index, indent=2) + "\n")
    for d in index:
        print(f"pages {d['first_page']:>2}-{d['last_page']:<2} {d['document_type']:32} {d['document']}")


if __name__ == "__main__":
    main()
