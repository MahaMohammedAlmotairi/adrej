"""Verification and password reset emails: Arabic subject, plain text, and HTML.

The HTML is built for email clients, not browsers: table layout, inline styles only
(Gmail drops <style> blocks), a system font stack, and no external images.
"""

from dataclasses import dataclass
from html import escape

BRAND = "أدرِج"

# Navy palette, matching the web app's theme tokens.
NAVY_900 = "#0f1f4b"
NAVY_700 = "#1e3a8a"
NAVY_100 = "#dfe6f5"
BG_TINT = "#e9eef8"
MUTED = "#5b6b8c"
FONT = "Tahoma, Arial, sans-serif"


@dataclass(frozen=True)
class OutgoingEmail:
    subject: str
    text: str
    html: str


@dataclass(frozen=True)
class _Wording:
    subject: str
    heading: str
    purpose: str


WORDING = {
    "register": _Wording(
        subject=f"رمز التحقق الخاص بك – {BRAND}",
        heading="تفعيل الحساب",
        purpose=f"استخدم الرمز التالي لتفعيل حسابك في {BRAND}.",
    ),
    "login": _Wording(
        subject=f"رمز التحقق الخاص بك – {BRAND}",
        heading="تسجيل الدخول",
        purpose=f"استخدم الرمز التالي لتسجيل الدخول إلى حسابك في {BRAND}.",
    ),
    "reset": _Wording(
        subject=f"إعادة تعيين كلمة المرور – {BRAND}",
        heading="إعادة تعيين كلمة المرور",
        purpose="استخدم الرمز التالي لإعادة تعيين كلمة المرور الخاصة بحسابك.",
    ),
}

GREETING = "مرحبًا،"
IGNORE_NOTICE = "إذا لم تطلب هذا الرمز، تجاهل هذه الرسالة."
RESET_IGNORE_NOTICE = "إذا لم تطلب هذا الرمز، تجاهل هذه الرسالة، ولن تتغير كلمة مرورك الحالية."


def minutes_text(minutes: int) -> str:
    """Arabic number agreement: دقيقة واحدة, دقيقتين, 3-10 دقائق, 11+ دقيقة."""
    if minutes == 1:
        return "دقيقة واحدة"
    if minutes == 2:
        return "دقيقتين"
    if 3 <= minutes <= 10:
        return f"{minutes} دقائق"
    return f"{minutes} دقيقة"


def group_code(code: str, size: int = 3) -> str:
    """Splits the code into groups for reading, e.g. "482913" -> "482 913"."""
    return " ".join(code[i : i + size] for i in range(0, len(code), size))


def render_otp_email(code: str, valid_minutes: int, purpose: str) -> OutgoingEmail:
    """Builds the email for a challenge purpose ("register", "login" or "reset")."""
    wording = WORDING.get(purpose, WORDING["login"])
    validity = f"الرمز صالح لمدة {minutes_text(valid_minutes)}."
    ignore = RESET_IGNORE_NOTICE if purpose == "reset" else IGNORE_NOTICE

    text = "\n".join([
        GREETING,
        "",
        wording.purpose,
        "",
        f"رمز التحقق: {group_code(code)}",
        "",
        validity,
        ignore,
        "",
        f"— فريق {BRAND}",
    ])
    return OutgoingEmail(subject=wording.subject, text=text, html=_html(code, wording, validity, ignore))


def _html(code: str, wording: _Wording, validity: str, ignore: str) -> str:
    # Non-breaking space, so the two groups never wrap onto separate lines.
    code = escape(group_code(code)).replace(" ", "&nbsp;")
    heading, purpose = escape(wording.heading), escape(wording.purpose)
    validity, ignore, brand, subject = escape(validity), escape(ignore), escape(BRAND), escape(wording.subject)
    return f"""<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{subject}</title>
</head>
<body style="margin:0; padding:0; background-color:{BG_TINT};">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" dir="rtl" style="background-color:{BG_TINT};">
  <tr>
    <td align="center" style="padding:32px 16px;">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" dir="rtl" style="max-width:560px; background-color:#ffffff; border:1px solid {NAVY_100}; border-radius:12px;">
        <tr>
          <td align="center" style="background-color:{NAVY_700}; border-radius:12px 12px 0 0; padding:24px; font-family:{FONT}; font-size:26px; font-weight:bold; color:#ffffff;">{brand}</td>
        </tr>
        <tr>
          <td dir="rtl" style="padding:32px 32px 8px; text-align:right; font-family:{FONT}; color:{NAVY_900};">
            <p style="margin:0 0 4px; font-size:20px; font-weight:bold;">{heading}</p>
            <p style="margin:16px 0 0; font-size:15px; line-height:1.8;">{escape(GREETING)}</p>
            <p style="margin:4px 0 0; font-size:15px; line-height:1.8;">{purpose}</p>
          </td>
        </tr>
        <tr>
          <td align="center" style="padding:20px 32px;">
            <table role="presentation" cellpadding="0" cellspacing="0" border="0">
              <tr>
                <td dir="ltr" align="center" style="background-color:{BG_TINT}; border:1px solid {NAVY_100}; border-radius:10px; padding:16px 28px; font-family:'Courier New', Courier, monospace; font-size:34px; font-weight:bold; letter-spacing:8px; color:{NAVY_900};">{code}</td>
              </tr>
            </table>
          </td>
        </tr>
        <tr>
          <td dir="rtl" style="padding:8px 32px 32px; text-align:right; font-family:{FONT}; font-size:14px; line-height:1.8; color:{MUTED};">
            <p style="margin:0;">{validity}</p>
            <p style="margin:4px 0 0;">{ignore}</p>
          </td>
        </tr>
        <tr>
          <td align="center" style="border-top:1px solid {NAVY_100}; padding:16px 32px; font-family:{FONT}; font-size:12px; color:{MUTED};">{brand} · تقييم الجاهزية للطرح العام</td>
        </tr>
      </table>
    </td>
  </tr>
</table>
</body>
</html>
"""
