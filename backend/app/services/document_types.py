"""Allowed upload document types, derived from the checklist."""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Requirement

# "none" = not proven by a document; "company_profile" = values typed in the company form.
EXCLUDED_TYPES = {"none", "company_profile"}


def get_allowed_document_types(db: Session) -> list[str]:
    """Distinct evidence_document values from the requirements table that can be uploaded."""
    stmt = (
        select(Requirement.evidence_document)
        .where(Requirement.evidence_document.is_not(None))
        .where(Requirement.evidence_document.not_in(EXCLUDED_TYPES))
        .distinct()
        .order_by(Requirement.evidence_document)
    )
    return list(db.scalars(stmt))


@dataclass
class DocumentTypeInfo:
    code: str
    name_ar: str
    description_ar: str
    icon: str
    display_order: int
    # Scored requirements (not INFO) proven by this document, and how many of them are critical.
    condition_count: int
    critical_count: int
    # An assessment cannot start without it: a critical requirement depends on it.
    required: bool
    # Nothing is scored on it before the company hires its advisors (shown as optional).
    after_advisors: bool
    allow_multiple: bool = True


# How each document type is shown on the upload screen (text from the frontend's first mock).
# A type missing here is still listed, under its code.
LABELS: dict[str, tuple[str, str, str]] = {
    "financial_statements": ("📊", "القوائم المالية", "القوائم المدققة لآخر 3 سنوات + تقارير المدقق + القوائم الأولية + إقرار رأس المال العامل"),
    "advisor_documents": ("👔", "مستندات المستشارين", "خطابات تعيين المستشار المالي والقانوني، ورخصهم، وتقارير العناية المهنية"),
    "governance_documents": ("📜", "لوائح الحوكمة", "دليل الحوكمة، ولوائح اللجان، وسياسة تعارض المصالح والمكافآت"),
    "disclosure_and_insider_policies": ("📢", "سياسات الإفصاح والتداول", "سياسة الإفصاح، وسياسة فترات الحظر"),
    "board_information": ("👥", "معلومات المجلس والتنفيذيين", "السير الذاتية، وقائمة الأعضاء، والإقرارات"),
    "corporate_approvals": ("✅", "القرارات والموافقات", "قرارات المجلس والجمعية، والموافقات الحكومية، وتفويض الممثلين"),
    "filing_documents": ("📝", "مستندات الطلب", "عرض هيكل الشركة وشركاتها التابعة، ومستندات ملف الطلب"),
    "prospectus": ("📘", "مسودة النشرة", "نشرة الإصدار بالعربي"),
    "underwriting_agreements": ("🤝", "التعهد بالتغطية", "خطابات واتفاقيات التغطية"),
    "articles_of_association": ("📄", "النظام الأساسي", "النظام الأساسي وتعديلاته"),
    "commercial_registration": ("🏢", "السجل التجاري", "شهادة السجل التجاري"),
    "ownership_records": ("📋", "سجل المساهمين", "سجل المساهمين وهيكل الملكية"),
}


def name_ar(code: str) -> str:
    """The Arabic name of a document type, as the upload screen shows it (its code when it has none)."""
    return LABELS[code][1] if code in LABELS else code


def describe_document_types(db: Session) -> list[DocumentTypeInfo]:
    """Every uploadable document type with its label and the requirements that depend on it."""
    scored = list(db.scalars(select(Requirement).where(Requirement.evaluated_by != "INFO")))
    order = list(LABELS)
    types = []
    for code in get_allowed_document_types(db):
        icon, name, description = LABELS.get(code, ("📄", code, ""))
        depending = [r for r in scored if r.evidence_document == code]
        critical = sum(bool(r.is_critical) for r in depending)
        types.append(DocumentTypeInfo(
            code=code,
            name_ar=name,
            description_ar=description,
            icon=icon,
            display_order=order.index(code) + 1 if code in order else len(order) + 1,
            condition_count=len(depending),
            critical_count=critical,
            required=critical > 0,
            after_advisors=not depending,
        ))
    return sorted(types, key=lambda t: (t.display_order, t.code))
