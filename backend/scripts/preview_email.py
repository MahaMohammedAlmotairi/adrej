"""Render the verification emails to HTML files you can open in a browser.

Run from backend/:  python -m scripts.preview_email
Writes backend/email_previews/{register,login,reset}.html (git-ignored) with a sample code.
"""

from pathlib import Path

from app.routes.auth import CODE_TTL_MINUTES
from app.services.email_templates import render_otp_email

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "email_previews"
SAMPLE_CODE = "482913"


def main() -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    for purpose in ("register", "login", "reset"):
        email = render_otp_email(SAMPLE_CODE, CODE_TTL_MINUTES, purpose)
        html_path = OUTPUT_DIR / f"{purpose}.html"
        html_path.write_text(email.html, encoding="utf-8")
        (OUTPUT_DIR / f"{purpose}.txt").write_text(f"Subject: {email.subject}\n\n{email.text}\n", encoding="utf-8")
        print(html_path)


if __name__ == "__main__":
    main()
