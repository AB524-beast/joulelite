import smtplib
from email.message import EmailMessage
from app.config import settings

def send_verification_email(to_email: str, token: str) -> str | None:
    verify_url = f"{settings.app_base_url}/?verify_token={token}"
    if not settings.smtp_host:
        print(f"[DEV MAIL OUTBOX] Verify {to_email}: {verify_url}")
        return verify_url

    msg = EmailMessage()
    msg["Subject"] = "Verify your JouleLite account"
    msg["From"] = settings.smtp_from
    msg["To"] = to_email
    msg.set_content(f"Verify your email to unlock JouleLite:\n{verify_url}\n")

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
        server.starttls()
        if settings.smtp_user and settings.smtp_pass:
            server.login(settings.smtp_user, settings.smtp_pass)
        server.send_message(msg)
    return None
