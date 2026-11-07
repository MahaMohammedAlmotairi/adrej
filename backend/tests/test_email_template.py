import pytest

from app.services.email_sender import build_message
from app.services.email_templates import minutes_text, render_otp_email


@pytest.mark.parametrize("purpose", ["register", "login", "reset"])
def test_email_has_code_validity_and_ignore_notice_in_both_parts(purpose):
    email = render_otp_email("482913", 10, purpose)

    assert "482 913" in email.text
    assert "482&nbsp;913" in email.html
    for part in (email.text, email.html):
        assert "الرمز صالح لمدة 10 دقائق." in part
        assert "إذا لم تطلب هذا الرمز، تجاهل هذه الرسالة" in part
    assert "أدرِج" in email.subject


def test_subjects_name_the_purpose():
    assert render_otp_email("1", 10, "register").subject == "رمز التحقق الخاص بك – أدرِج"
    assert render_otp_email("1", 10, "reset").subject == "إعادة تعيين كلمة المرور – أدرِج"


def test_html_is_email_safe():
    html = render_otp_email("482913", 10, "login").html

    assert '<html dir="rtl" lang="ar">' in html
    assert "<style" not in html and "<img" not in html and "<link" not in html
    assert "max-width:560px" in html
    assert "Tahoma, Arial, sans-serif" in html
    assert 'dir="ltr"' in html  # the code box


def test_smtp_message_has_text_and_html_alternatives():
    email = render_otp_email("482913", 10, "register")
    message = build_message("noreply@example.com", "sara@example.com", email)

    assert message.get_content_type() == "multipart/alternative"
    parts = [part.get_content_type() for part in message.iter_parts()]
    assert parts == ["text/plain", "text/html"]
    assert message["Subject"] == email.subject


@pytest.mark.parametrize("minutes, expected", [(1, "دقيقة واحدة"), (2, "دقيقتين"), (10, "10 دقائق"), (15, "15 دقيقة")])
def test_minutes_agreement(minutes, expected):
    assert minutes_text(minutes) == expected
