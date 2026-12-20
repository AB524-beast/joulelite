import json
import os
import smtplib
import urllib.error
import urllib.request
import uuid
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from app.config import settings

RESEND_API_URL = "https://api.resend.com/emails"


def _format_from_header(raw_from: str) -> str:
    cleaned = (raw_from or "").strip()
    if not cleaned:
        return formataddr(("JouleLite", "noreply@example.invalid"))
    if "<" in cleaned and ">" in cleaned:
        return cleaned
    return formataddr(("JouleLite", cleaned))


def _build_verification_content(to_email: str, verify_url: str) -> tuple[str, str, str]:
    subject = "Verify your JouleLite account"
    text_body = (
        "Welcome to JouleLite.\n\n"
        f"Verify your email address ({to_email}) by opening this link:\n"
        f"{verify_url}\n\n"
        "If you did not request this account, you can ignore this email."
    )
    html_body = (
        "<p>Welcome to <strong>JouleLite</strong>.</p>"
        f"<p>Verify your email address (<code>{to_email}</code>) by clicking "
        f'<a href="{verify_url}">Verify JouleLite Account</a>.</p>'
        "<p>If you did not request this account, you can ignore this email.</p>"
    )
    return subject, text_body, html_body


def _send_via_resend(to_email: str, verify_url: str, api_key: str) -> None:
    subject, text_body, html_body = _build_verification_content(to_email, verify_url)
    from_header = _format_from_header(settings.smtp_from)
    payload = {
        "from": from_header,
        "to": [to_email],
        "subject": subject,
        "text": text_body,
        "html": html_body,
        "headers": {
            "Auto-Submitted": "auto-generated",
            "X-Entity-Ref-ID": str(uuid.uuid4()),
        },
    }
    req = urllib.request.Request(
        RESEND_API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "JouleLite-Mailer/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            print(f"[MAIL SENT:RESEND] to={to_email} status={resp.status} body={body}", flush=True)
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Resend API failed ({exc.code}): {err_body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Resend network error: {exc.reason}") from exc


def _send_via_smtp(to_email: str, verify_url: str) -> None:
    subject, text_body, html_body = _build_verification_content(to_email, verify_url)
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = _format_from_header(settings.smtp_from)
    msg["To"] = to_email
    msg["Message-ID"] = make_msgid(domain="joulelite.local")
    msg["Auto-Submitted"] = "auto-generated"
    msg["X-Auto-Response-Suppress"] = "OOF, DR, RN, NRN, AutoReply"
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

    use_ssl = os.getenv("SMTP_USE_SSL", "false").strip().lower() == "true"
    use_starttls = os.getenv("SMTP_STARTTLS", "true").strip().lower() == "true"

    smtp_cls = smtplib.SMTP_SSL if use_ssl else smtplib.SMTP
    with smtp_cls(settings.smtp_host, settings.smtp_port, timeout=15) as server:
        server.ehlo()
        if not use_ssl and use_starttls:
            server.starttls()
            server.ehlo()
        if settings.smtp_user and settings.smtp_pass:
            server.login(settings.smtp_user, settings.smtp_pass)
        refused = server.send_message(msg)
        if refused:
            raise RuntimeError(f"SMTP refused recipients: {refused}")
    print(f"[MAIL SENT:SMTP] to={to_email} host={settings.smtp_host}:{settings.smtp_port}", flush=True)


def send_verification_email(to_email: str, token: str) -> str | None:
    verify_url = f"{settings.app_base_url}/?verify_token={token}"
    resend_key = os.getenv("RESEND_API_KEY", "").strip()

    if resend_key:
        _send_via_resend(to_email, verify_url, resend_key)
        return None

    if settings.smtp_host:
        _send_via_smtp(to_email, verify_url)
        return None

    print(f"[DEV MAIL OUTBOX] Verify {to_email}: {verify_url}", flush=True)
    return verify_url


def send_password_reset_email(to_email: str, token: str) -> str | None:
    reset_url = f"{settings.app_base_url}/?reset_token={token}"
    subject = "Reset your JouleLite password"
    text_body = (
        "A password reset was requested for your JouleLite account.\n\n"
        f"Reset your password ({to_email}) by opening this link:\n"
        f"{reset_url}\n\n"
        "If you did not request this, you can ignore this email."
    )
    html_body = (
        "<p>A password reset was requested for your <strong>JouleLite</strong> account.</p>"
        f"<p>Reset your password (<code>{to_email}</code>) by clicking "
        f'<a href="{reset_url}">Reset JouleLite Password</a>.</p>'
        "<p>If you did not request this, you can ignore this email.</p>"
    )
    resend_key = os.getenv("RESEND_API_KEY", "").strip()
    if resend_key:
        payload = {
            "from": _format_from_header(settings.smtp_from),
            "to": [to_email],
            "subject": subject,
            "text": text_body,
            "html": html_body,
            "headers": {"Auto-Submitted": "auto-generated", "X-Entity-Ref-ID": str(uuid.uuid4())},
        }
        req = urllib.request.Request(
            RESEND_API_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {resend_key}",
                "Content-Type": "application/json",
                "User-Agent": "JouleLite-Mailer/1.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                body = resp.read().decode("utf-8", errors="replace")
                print(f"[MAIL SENT:RESEND] to={to_email} purpose=reset_password status={resp.status} body={body}", flush=True)
            return None
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"Resend API failed ({exc.code}): {exc.read().decode('utf-8', errors='replace')}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Resend network error: {exc.reason}") from exc

    if settings.smtp_host:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = _format_from_header(settings.smtp_from)
        msg["To"] = to_email
        msg["Message-ID"] = make_msgid(domain="joulelite.local")
        msg["Auto-Submitted"] = "auto-generated"
        msg.set_content(text_body)
        msg.add_alternative(html_body, subtype="html")
        use_ssl = os.getenv("SMTP_USE_SSL", "false").strip().lower() == "true"
        use_starttls = os.getenv("SMTP_STARTTLS", "true").strip().lower() == "true"
        smtp_cls = smtplib.SMTP_SSL if use_ssl else smtplib.SMTP
        with smtp_cls(settings.smtp_host, settings.smtp_port, timeout=15) as server:
            server.ehlo()
            if not use_ssl and use_starttls:
                server.starttls()
                server.ehlo()
            if settings.smtp_user and settings.smtp_pass:
                server.login(settings.smtp_user, settings.smtp_pass)
            refused = server.send_message(msg)
            if refused:
                raise RuntimeError(f"SMTP refused recipients: {refused}")
        print(f"[MAIL SENT:SMTP] to={to_email} purpose=reset_password host={settings.smtp_host}:{settings.smtp_port}", flush=True)
        return None

    print(f"[DEV MAIL OUTBOX] Reset {to_email}: {reset_url}", flush=True)
    return reset_url
