"""Generate the synthetic "Munjid" test documents.

Munjid Furnishing Company is a FICTIONAL limited liability company that plans to list on the Main Market.
Its documents were written to test the Adrej evaluator with a known answer key: some requirements
are met, some are partially met, some are not met. Every page carries a "synthetic test document" footer.

Output (backend/data/tests/munjid/):
  01_commercial_registration.pdf ... 13_related_persons_list.pdf  one PDF per document, named by its type below
  Munjid_data_room.pdf                                               all documents in one PDF, for evaluate_test_set

Run from backend/:  python -m scripts.make_munjid_docs
"""
from pathlib import Path

import pymupdf
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = Path(__file__).resolve().parents[1] / "data" / "tests" / "munjid"
COMPANY = "Munjid Furnishing Company (LLC)"
FOOTER = "Synthetic test document. Munjid Furnishing Company is a fictional company created to test Adrej."

ss = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=ss["Heading1"], fontSize=15, spaceAfter=8, textColor=colors.HexColor("#1F3864"))
H2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=12, spaceBefore=8, spaceAfter=4, textColor=colors.HexColor("#1F3864"))
P = ParagraphStyle("p", parent=ss["BodyText"], fontSize=10, leading=14, spaceAfter=5)
SMALL = ParagraphStyle("s", parent=P, fontSize=8.5, leading=11)
CENTER = ParagraphStyle("c", parent=P, alignment=TA_CENTER)


def table(rows, widths, head=True):
    t = Table([[Paragraph(str(c), SMALL) for c in r] for r in rows], colWidths=[w * cm for w in widths], repeatRows=1)
    style = [("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP")]
    if head:
        style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#D9E1F2")))
    t.setStyle(TableStyle(style))
    return t


def ps(*texts):
    return [Paragraph(t, P) for t in texts]


# ---------------------------------------------------------------- documents
def commercial_registration():
    return [Paragraph("Ministry of Commerce - Commercial Registration Certificate", H1),
            table([["Field", "Value"],
                   ["Company name", "Munjid Furnishing Company (Limited Liability Company)"],
                   ["Commercial registration number", "1010999001"],
                   ["Date of issue", "14/03/2012"],
                   ["Expiry date", "13/03/2027"],
                   ["Head office", "Al Sulay District, Riyadh, Kingdom of Saudi Arabia"],
                   ["Capital", "SAR 150,000,000"],
                   ["Main activity", "Manufacture of upholstered furniture, mattresses and curtains; retail sale of furniture "
                                     "and home furnishings through company showrooms"],
                   ["Managers", "Khalid Saad Al-Munjid (General Manager)"]], [5, 11])]


def bylaws():
    return [Paragraph("Draft Bylaws of Munjid Furnishing Company (a Saudi Joint Stock Company)", H1),
            *ps("Approved by the partners of Munjid Furnishing Company (LLC) on 02/09/2026 as the bylaws that will apply "
                "once the company is converted into a joint stock company.",
                "<b>Article 1 - Conversion.</b> Munjid Furnishing Company, a limited liability company registered under "
                "commercial registration number 1010999001, shall be converted into a Saudi joint stock company in "
                "accordance with the Companies Law and these Bylaws.",
                "<b>Article 2 - Name.</b> Munjid Furnishing Company (a Saudi Joint Stock Company).",
                "<b>Article 3 - Objects.</b> The company manufactures upholstered furniture, mattresses and curtains and "
                "sells furniture and home furnishings through its showrooms and online store.",
                "<b>Article 4 - Head Office.</b> The head office of the company is in the city of Riyadh.",
                "<b>Article 7 - Capital.</b> The capital of the company is one hundred and fifty million (150,000,000) "
                "Saudi Riyals, divided into fifteen million (15,000,000) ordinary shares of equal value, each with a "
                "nominal value of ten (10) Saudi Riyals, all of which are fully paid."),
            Paragraph("Article 9 - Transfer of Shares", H2),
            *ps("(a) A shareholder who wishes to sell or otherwise transfer any of his shares shall first offer them to "
                "the other shareholders by written notice to the Board of Directors. The other shareholders shall have a "
                "right of pre-emption over the offered shares, pro rata to their shareholdings, for a period of thirty (30) "
                "days from the date of the notice.",
                "(b) Shares may be transferred to a person who is not a shareholder only if the other shareholders do not "
                "exercise their right of pre-emption within the period set out in paragraph (a), and only with the prior "
                "approval of the Board of Directors.",
                "(c) Any transfer made in breach of this Article shall not be recorded in the shareholders register and "
                "shall have no effect towards the company."),
            Paragraph("Article 15 - Board of Directors", H2),
            *ps("(a) The company shall be managed by a Board of Directors consisting of seven (7) members elected by the "
                "Ordinary General Assembly for a term not exceeding four (4) years. Directors may be re-elected.",
                "(b) The General Assembly shall ensure, when electing directors, that the composition of the Board complies "
                "with the Corporate Governance Regulations.",
                "<b>Article 16 - Vacancy.</b> If the office of a director becomes vacant, the Board may appoint a temporary "
                "member until the next Ordinary General Assembly.",
                "<b>Article 21 - Chairman.</b> The Board shall appoint from among its members a Chairman and a Vice Chairman.",
                "<b>Article 35 - Financial Year.</b> The financial year of the company begins on 1 January and ends on "
                "31 December of each year.")]


def financial_statements():
    def report(year, signed):
        return [Paragraph(f"Independent Auditor's Report - Financial Year Ended 31 December {year}", H1),
                *ps("To the partners of Munjid Furnishing Company (A Limited Liability Company)",
                    "<b>Opinion.</b> We have audited the financial statements of Munjid Furnishing Company (the \"Company\"), "
                    f"which comprise the statement of financial position as at 31 December {year}, and the statement of profit "
                    "or loss and other comprehensive income, statement of changes in equity and statement of cash flows for "
                    "the year then ended, and notes to the financial statements, including material accounting policy information.",
                    "In our opinion, the accompanying financial statements present fairly, in all material respects, the "
                    f"financial position of the Company as at 31 December {year}, and its financial performance and its cash "
                    "flows for the year then ended in accordance with International Financial Reporting Standards that are "
                    "endorsed in the Kingdom of Saudi Arabia and other standards and pronouncements that are endorsed by the "
                    "Saudi Organization for Chartered and Professional Accountants (SOCPA).",
                    "<b>Basis for Opinion.</b> We conducted our audit in accordance with International Standards on Auditing "
                    "that are endorsed in the Kingdom of Saudi Arabia. Our responsibilities under those standards are further "
                    "described in the Auditor's Responsibilities section of our report.",
                    f"For Najd Valley Chartered Accountants - Signed on {signed}")]

    return [*report(2025, "18/03/2026"), PageBreak(), *report(2024, "20/03/2025"), PageBreak(), *report(2023, "21/03/2024"),
            PageBreak(),
            Paragraph("Statement of Financial Position as at 31 December (SAR thousands)", H1),
            table([["", "2025", "2024", "2023"],
                   ["Cash and cash equivalents", "96,400", "71,200", "54,900"],
                   ["Trade receivables", "88,300", "79,600", "70,100"],
                   ["Inventories", "142,700", "131,500", "118,200"],
                   ["Total current assets", "341,900", "295,400", "254,600"],
                   ["Property, plant and equipment", "268,500", "251,300", "239,800"],
                   ["Total assets", "638,300", "573,100", "518,700"],
                   ["Trade payables and accruals", "104,600", "96,800", "88,400"],
                   ["Short-term borrowings", "40,000", "45,000", "50,000"],
                   ["Total current liabilities", "158,900", "153,700", "146,300"],
                   ["Long-term borrowings", "60,000", "75,000", "90,000"],
                   ["Total equity", "396,700", "323,700", "262,400"]], [7, 3, 3, 3]),
            Spacer(1, 10),
            Paragraph("Statement of Profit or Loss (SAR thousands)", H1),
            table([["", "2025", "2024", "2023"],
                   ["Revenue", "612,400", "548,900", "487,300"],
                   ["Cost of revenue", "(398,100)", "(362,300)", "(326,500)"],
                   ["Gross profit", "214,300", "186,600", "160,800"],
                   ["Operating profit", "101,800", "84,900", "70,400"],
                   ["Net profit for the year", "88,000", "71,300", "58,600"]], [7, 3, 3, 3]),
            PageBreak(),
            Paragraph("Notes to the Financial Statements", H1),
            Paragraph("1. General Information", H2),
            *ps("Munjid Furnishing Company (the \"Company\") is a limited liability company registered in Riyadh under "
                "commercial registration number 1010999001 dated 14/03/2012. Since its establishment in 2012 the Company has "
                "been engaged in the manufacture of upholstered furniture, mattresses and curtains and the retail sale of "
                "furniture and home furnishings. The Company operates one factory in the Second Industrial City in Riyadh "
                "and 23 showrooms across the Kingdom.",
                "There has been no change in the principal activity of the Company during the years presented."),
            Paragraph("2. Basis of Preparation", H2),
            *ps("These financial statements have been prepared in accordance with International Financial Reporting Standards "
                "that are endorsed in the Kingdom of Saudi Arabia and other standards and pronouncements that are endorsed by "
                "SOCPA. Comparative figures for 2024 and 2023 were audited by the same auditor.")]


def interim():
    return [Paragraph("Interim Management Accounts - Six Months Ended 30 June 2026", H1),
            *ps("<b>These management accounts have not been audited or reviewed by the Company's external auditor.</b> They "
                "were prepared by the Finance Department for internal monitoring and were presented to the Board on 10/08/2026."),
            table([["SAR thousands", "H1 2026", "H1 2025"],
                   ["Revenue", "331,200", "296,800"],
                   ["Gross profit", "117,900", "103,400"],
                   ["Net profit", "49,100", "42,700"],
                   ["Cash and cash equivalents (30 June)", "104,800", "83,500"]], [8, 4, 4])]


def working_capital():
    return [Paragraph("Working Capital Forecast - 12 Months from 1 January 2027", H1),
            *ps("Prepared by the Chief Financial Officer and approved by the Board of Directors on 15/10/2026. The forecast "
                "covers the twelve months following the expected publication of the prospectus in the first quarter of 2027."),
            table([["SAR thousands", "Q1 2027", "Q2 2027", "Q3 2027", "Q4 2027"],
                   ["Opening cash", "98,000", "103,600", "112,900", "118,400"],
                   ["Cash from operations", "28,100", "31,800", "27,400", "36,900"],
                   ["Capital expenditure", "(12,500)", "(12,500)", "(12,000)", "(14,000)"],
                   ["Loan repayments", "(10,000)", "(10,000)", "(10,000)", "(10,000)"],
                   ["Closing cash", "103,600", "112,900", "118,300", "131,300"],
                   ["Undrawn revolving facility", "80,000", "80,000", "80,000", "80,000"]], [5, 2.7, 2.7, 2.7, 2.7]),
            Spacer(1, 8),
            *ps("<b>Conclusion.</b> Based on this forecast, the Board is of the opinion that the Company has sufficient working "
                "capital for at least the twelve months following the date of publication of the prospectus. Closing cash "
                "remains above SAR 100 million in every quarter, before the undrawn revolving facility of SAR 80 million.",
                "Key assumptions: revenue growth of 8% in 2027, gross margin of 35%, no dividends paid during the forecast period.")]


def board_information():
    rows = [["#", "Name", "Position", "Capacity", "Board committees"],
            ["1", "Khalid Saad Al-Munjid", "Chairman of the Board and Chief Executive Officer", "Executive", "-"],
            ["2", "Fahad Saad Al-Munjid", "Vice Chairman", "Non-executive", "Nomination and Remuneration Committee"],
            ["3", "Nora Khalid Al-Munjid", "Director", "Non-executive", "Audit Committee"],
            ["4", "Omar Abdulaziz Al-Harbi", "Director", "Independent", "Audit Committee (Chair); Nomination and "
                                                                          "Remuneration Committee (Chair)"],
            ["5", "Saleh Ibrahim Al-Dosari", "Director", "Non-executive", "Nomination and Remuneration Committee"],
            ["6", "Majed Turki Al-Otaibi", "Director and Chief Operating Officer", "Executive", "Audit Committee"],
            ["7", "Reem Hamad Al-Qahtani", "Director and Chief Commercial Officer", "Executive", "-"]]
    return [Paragraph("Board of Directors and Senior Executives", H1),
            *ps("The partners resolved on 02/09/2026 that the following persons will form the first Board of Directors of the "
                "company after its conversion into a joint stock company. The Board consists of seven (7) members."),
            table(rows, [0.7, 4, 4.5, 2.4, 4.4]),
            Spacer(1, 8),
            Paragraph("Senior Executives", H2),
            table([["Name", "Position", "Joined"],
                   ["Khalid Saad Al-Munjid", "Chief Executive Officer", "2012"],
                   ["Yousef Nasser Al-Shehri", "Chief Financial Officer", "2019"],
                   ["Majed Turki Al-Otaibi", "Chief Operating Officer", "2015"],
                   ["Reem Hamad Al-Qahtani", "Chief Commercial Officer", "2017"]], [6, 6, 3]),
            PageBreak(),
            Paragraph("Curriculum Vitae - Khalid Saad Al-Munjid, Chief Executive Officer", H1),
            *ps("Founder of Munjid Furnishing Company in 2012 and its General Manager since then. Over 22 years of experience "
                "in furniture manufacturing and retail. Previously Production Manager at a furniture manufacturer in Riyadh "
                "(2004-2011). Bachelor's degree in Industrial Engineering, King Saud University (2003)."),
            Paragraph("Curriculum Vitae - Yousef Nasser Al-Shehri, Chief Financial Officer", H1),
            *ps("Chief Financial Officer since 2019. Over 16 years of experience in finance. Previously Finance Manager at a "
                "listed Saudi retail company (2013-2019) and auditor at an international audit firm (2009-2013). Bachelor's "
                "degree in Accounting, King Abdulaziz University (2009). SOCPA fellowship (2014) and CMA (US) certificate."),
            PageBreak(),
            Paragraph("Curriculum Vitae - Majed Turki Al-Otaibi, Chief Operating Officer", H1),
            *ps("Chief Operating Officer since 2015, responsible for the factory, supply chain and logistics. Over 18 years of "
                "experience in manufacturing operations. Previously Plant Manager at a building materials manufacturer (2008-2015). "
                "Master's degree in Operations Management, King Fahd University of Petroleum and Minerals (2008)."),
            Paragraph("Curriculum Vitae - Reem Hamad Al-Qahtani, Chief Commercial Officer", H1),
            *ps("Chief Commercial Officer since 2017, responsible for the showroom network, online sales and marketing. Over 14 "
                "years of experience in retail. Previously Retail Operations Manager at a home furnishings retailer (2012-2017). "
                "Bachelor's degree in Marketing, Prince Sultan University (2011).")]


def governance_manual():
    return [Paragraph("Corporate Governance Manual", H1),
            *ps("Approved by the partners on 02/09/2026, to apply from the date of conversion into a joint stock company.",
                "<b>Contents:</b> 1. Conflict of interest policy. 2. Standards and procedures for Board membership. "
                "3. Audit Committee charter. 4. Nomination and Remuneration Committee. 5. Remuneration policy. "
                "6. Internal control and risk management. 7. Code of professional conduct."),
            Paragraph("1. Conflict of Interest Policy", H2),
            *ps("A director shall disclose to the Board any direct or indirect interest in the business and contracts made for "
                "the company's account. The director concerned shall not vote on any resolution in which he has an interest. "
                "Business and contracts in which a director has an interest require the approval of the Ordinary General Assembly."),
            Paragraph("2. Standards and Procedures for Board Membership", H2),
            *ps("Candidates shall have the competence, experience and time needed to perform their duties. The Nomination and "
                "Remuneration Committee reviews candidates and recommends them to the General Assembly. Directors are elected "
                "by cumulative voting. A director may not be a member of the boards of more than five listed companies."),
            Paragraph("3. Audit Committee Charter", H2),
            *ps("The Audit Committee is formed by the General Assembly and consists of three members: Omar Abdulaziz Al-Harbi "
                "(Chair, independent director, chartered accountant), Nora Khalid Al-Munjid (non-executive director) and Majed "
                "Turki Al-Otaibi (director and Chief Operating Officer).",
                "The Committee monitors the company's business, reviews the interim and annual financial statements before "
                "they are presented to the Board, oversees the external auditor and reviews the internal control system."),
            PageBreak(),
            Paragraph("4. Nomination and Remuneration Committee", H2),
            *ps("The Board has formed a combined Nomination and Remuneration Committee of three members: Omar Abdulaziz "
                "Al-Harbi (Chair, independent director), Fahad Saad Al-Munjid (non-executive director) and Saleh Ibrahim "
                "Al-Dosari (non-executive director). No executive director is a member of the Committee.",
                "The charter of the Nomination and Remuneration Committee, setting out its duties, rules and procedures, "
                "has not yet been prepared. It will be submitted to the first General Assembly after conversion."),
            Paragraph("5. Remuneration Policy", H2),
            *ps("Directors receive an annual fixed fee of SAR 200,000 and a fee of SAR 5,000 for each meeting attended, within "
                "the limits of the Companies Law. Senior executives receive a fixed salary and an annual bonus linked to the "
                "company's net profit and individual performance targets set by the Board. The Nomination and Remuneration "
                "Committee reviews this policy every year and recommends any changes to the Board."),
            Paragraph("6. Internal Control and Risk Management", H2),
            *ps("The Board approved the internal control framework on 15/10/2026. The framework sets authority limits, "
                "segregation of duties and monthly reconciliations. A risk management unit headed by the Risk Manager reports "
                "to the Chief Executive Officer and maintains the company's risk register.",
                "The company does not yet have an internal audit unit. The Board plans to appoint an internal auditor during "
                "2027."),
            Paragraph("7. Code of Professional Conduct", H2),
            *ps("All directors, executives and employees shall act honestly and in good faith, protect confidential information, "
                "avoid situations where their personal interests conflict with those of the company, refuse gifts that could "
                "influence their decisions, and comply with the laws of the Kingdom. Breaches are reported to the Chief "
                "Executive Officer and may lead to disciplinary action.")]


def corporate_approvals():
    return [Paragraph("Resolution of the Partners of Munjid Furnishing Company (LLC)", H1),
            *ps("Date: 02/09/2026. Present: all partners, holding 100% of the capital.",
                "The partners unanimously resolved:",
                "1. To convert the company from a limited liability company into a Saudi joint stock company, and to approve "
                "the draft bylaws attached to this resolution.",
                "2. To approve the Corporate Governance Manual and the composition of the first Board of Directors.",
                "3. The partners note the company's intention to offer 30% of its shares to the public and list them on the "
                "Main Market of the Saudi Exchange. The decision to offer the shares to the public will be presented to the "
                "first Extraordinary General Assembly of the company after the conversion is registered.",
                "4. Indicative timeline: registration of the conversion in December 2026, filing with the Capital Market "
                "Authority in the first quarter of 2027, expected approval of the application in the second quarter of 2027."),
            PageBreak(),
            Paragraph("Resolution of the Board of Directors - Representatives before the Capital Market Authority", H1),
            *ps("Date: 20/10/2026. The Board resolved to appoint the following persons as the company's representatives before "
                "the Capital Market Authority for all matters relating to the Capital Market Law, the Companies Law and their "
                "implementing regulations:"),
            table([["Name", "Position", "Office phone", "Mobile", "E-mail"],
                   ["Fahad Saad Al-Munjid", "Vice Chairman (director)", "011 000 0101", "050 000 0101", "f.almunjid@munjid.example"],
                   ["Yousef Nasser Al-Shehri", "Chief Financial Officer (senior executive)", "011 000 0102", "050 000 0102",
                    "y.alshehri@munjid.example"]], [3.6, 4, 2.6, 2.6, 4.2]),
            Spacer(1, 6),
            *ps("Office address of both representatives: Munjid Furnishing Company, Al Sulay District, Riyadh.")]


def disclosure_policy():
    return [Paragraph("Disclosure Policy and Material Events Procedure", H1),
            *ps("To apply from the date the company's shares are listed. Approved by the partners on 02/09/2026."),
            Paragraph("1. Principles", H2),
            *ps("All disclosures shall be complete, clear, accurate and not misleading, and shall be made through the means "
                "specified by the Exchange. Information about material developments is confidential until disclosed; before "
                "disclosure it may not be given to any third party except advisors and other persons who need it to perform "
                "their duties, who shall be informed in writing that the information is confidential and that they must not "
                "deal in the company's securities until it is public.",
                "If disclosure of a matter would be unduly detrimental to the company and omission is not likely to mislead "
                "investors, the company may apply to the Capital Market Authority for an exemption. The Disclosure Committee "
                "decides whether a public statement is needed in response to rumours."),
            Paragraph("2. Material Developments", H2),
            *ps("The company shall disclose to the Authority and the public without delay any material development in its "
                "sphere of activity that is not public knowledge and that may affect its assets, liabilities, financial "
                "position or the general course of its business, and that may lead to a change in the price of its shares. "
                "A development is material if a prudent investor would be likely to consider it in making an investment decision.",
                "Without limitation, the following events are disclosed: transactions to buy, sell, lease or mortgage assets "
                "of 10% or more of net assets; debt outside the ordinary course of business of 10% or more of net assets; "
                "losses of 10% or more of net assets; significant changes in production or activity; changes in the Board, "
                "the Audit Committee or the CEO; disputes of 5% or more of net assets; judicial decisions against the Board or "
                "a director; changes of 10% or more in net assets or gross profit; contracts of 5% or more of revenue; related "
                "party transactions of 1% or more of revenue; interruptions of principal activities of 5% or more of revenue; "
                "changes in the bylaws or head office; a change of external auditor; winding-up, dissolution and all "
                "procedures under the Bankruptcy Law; court decisions affecting assets; calls and results of general "
                "assemblies; proposed changes in capital; dividend decisions, including a decision not to pay expected "
                "dividends; share buy-backs; and changes in the rights attaching to shares."),
            PageBreak(),
            Paragraph("3. Board Report and Shareholder Documents", H2),
            *ps("The Board prepares an annual report in accordance with the Companies Law and the Corporate Governance "
                "Regulations. Copies of all notices and documents sent to shareholders are also sent to the Authority unless "
                "they were disclosed on the Exchange. Directors and senior executives shall exercise their powers in the "
                "interests of the company."),
            Paragraph("4. Responsibilities", H2),
            *ps("The Disclosure Committee consists of the CEO, the CFO and the Head of Legal. The CFO is responsible for "
                "preparing announcements; the CEO approves them before publication."),
            Paragraph("5. Financial Statements", H2),
            *ps("Interim and annual financial statements are disclosed after they are approved by the Board.")]


def insider_policy():
    return [Paragraph("Insider Dealing and Blackout Period Policy", H1),
            *ps("To apply from the date the company's shares are listed. Approved by the partners on 02/09/2026.",
                "<b>1. Scope.</b> This policy applies to the directors, senior executives and Audit Committee members of the "
                "company and their associates.",
                "<b>2. Blackout periods.</b> The persons covered by this policy may not deal in any securities of the company:",
                "(a) during the fifteen (15) calendar days before the end of each financial quarter and until the date the "
                "reviewed interim financial statements for that quarter are disclosed; and",
                "(b) during the fifteen (15) calendar days before the end of the financial year and until the date the audited "
                "annual financial statements are disclosed.",
                "<b>3. Exceptions.</b> The blackout periods do not apply to exercising subscription rights in a rights issue or "
                "to selling those rights.",
                "<b>4. Leaving the company.</b> When a director, Audit Committee member or senior executive leaves office, the "
                "company notifies the Exchange, and the person remains subject to this policy until the end of the blackout "
                "period in which he left.",
                "<b>5. Inside information.</b> No person may deal in the company's securities while in possession of inside "
                "information, or pass that information to another person.")]


def ownership_records():
    return [Paragraph("Partners Register and Substantial Shareholder Procedures", H1),
            table([["Partner", "Shares after conversion", "Ownership"],
                   ["Khalid Saad Al-Munjid", "6,000,000", "40%"],
                   ["Fahad Saad Al-Munjid", "4,500,000", "30%"],
                   ["Al-Munjid Family Holding Company", "3,000,000", "20%"],
                   ["Saleh Ibrahim Al-Dosari", "1,500,000", "10%"],
                   ["Total", "15,000,000", "100%"]], [7, 5, 3]),
            Spacer(1, 8),
            Paragraph("Procedures after listing", H2),
            *ps("1. Any person who becomes the owner of, or interested in, 5% or more of the company's voting shares, or whose "
                "holding changes, shall notify the Exchange by the end of the third trading day after the event, using the "
                "Exchange form. The notice states the names of the owners, details of the ownership and any loans or financial "
                "support received for it. Shares held by a person's relatives, companies he controls and persons acting in "
                "concert with him are counted as his.",
                "2. The Legal Department keeps the register of substantial shareholders up to date and checks it against the "
                "Depository Centre's report every month.",
                "3. Lock-up: the substantial shareholders named in the prospectus shall not dispose of any of their shares for "
                "six months from the start of trading. Where the registered owner differs from the beneficial owner, the "
                "beneficial owner undertakes that the registered holder will not dispose of the shares. Bonus shares received "
                "during the lock-up period are locked up for the remainder of that period.")]


def structure():
    return [Paragraph("Group Structure Presentation", H1),
            *ps("Munjid Furnishing Company has no subsidiaries. Its factory and its 23 showrooms are branches of the company "
                "registered under its commercial registration. The company has not undergone any restructuring in the last "
                "three years. After conversion, the shareholders will be as shown in the partners register.")]


def related_persons():
    return [Paragraph("List of Directors, Senior Executives, Shareholders and Their Relatives", H1),
            *ps("Civil registry numbers are placeholders for this synthetic test."),
            table([["Name", "Role", "Civil registry no.", "Relatives"],
                   ["Khalid Saad Al-Munjid", "Chairman, CEO, shareholder", "1000000001", "Fahad Saad Al-Munjid (brother); Nora Khalid Al-Munjid (daughter)"],
                   ["Fahad Saad Al-Munjid", "Vice Chairman, shareholder", "1000000002", "Khalid Saad Al-Munjid (brother)"],
                   ["Nora Khalid Al-Munjid", "Director", "1000000003", "Khalid Saad Al-Munjid (father)"],
                   ["Omar Abdulaziz Al-Harbi", "Independent director", "1000000004", "None"],
                   ["Saleh Ibrahim Al-Dosari", "Director, shareholder", "1000000005", "None"],
                   ["Majed Turki Al-Otaibi", "Director, COO", "1000000006", "None"],
                   ["Reem Hamad Al-Qahtani", "Director, CCO", "1000000007", "None"],
                   ["Yousef Nasser Al-Shehri", "CFO", "1000000008", "None"]], [4.2, 4, 3, 5.2])]


DOCS = [
    ("01_commercial_registration", "commercial_registration", commercial_registration),
    ("02_draft_bylaws", "articles_of_association", bylaws),
    ("03_audited_financial_statements_2023_2025", "financial_statements", financial_statements),
    ("04_interim_management_accounts_H1_2026", "financial_statements", interim),
    ("05_working_capital_forecast", "financial_statements", working_capital),
    ("06_board_and_executives", "board_information", board_information),
    ("07_governance_manual", "governance_documents", governance_manual),
    ("08_corporate_approvals", "corporate_approvals", corporate_approvals),
    ("09_disclosure_policy", "disclosure_and_insider_policies", disclosure_policy),
    ("10_insider_dealing_policy", "disclosure_and_insider_policies", insider_policy),
    ("11_ownership_records", "ownership_records", ownership_records),
    ("12_group_structure", "filing_documents", structure),
    ("13_related_persons_list", "board_information", related_persons),
]


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#7F7F7F"))
    canvas.drawString(2 * cm, 1.2 * cm, FOOTER)
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"{COMPANY} - page {doc.page}")
    canvas.restoreState()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    room = pymupdf.open()
    index = []
    for name, doc_type, build in DOCS:
        path = OUT / f"{name}.pdf"
        SimpleDocTemplate(str(path), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm,
                          bottomMargin=2 * cm, title=name, author="Adrej test data").build(build(), onFirstPage=footer,
                                                                                            onLaterPages=footer)
        with pymupdf.open(path) as d:
            index.append((name, doc_type, len(room) + 1, len(room) + len(d)))
            room.insert_pdf(d)
    room.save(OUT / "Munjid_data_room.pdf")
    for name, doc_type, a, b in index:
        print(f"pages {a:>2}-{b:<2} {doc_type:32} {name}")


if __name__ == "__main__":
    main()
