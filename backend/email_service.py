import hashlib
import secrets
import smtplib
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr, format_datetime, make_msgid

from app_timezone import local_now
from config import settings
from email_accent import inline_images_for
from email_template import render_action_email, render_plain_email


def generate_reset_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _from_email() -> str:
    """Gönderen adresi SMTP kullanıcısıyla aynı olmalı (DMARC/iCloud uyumu)."""
    if settings.smtp_align_from_user:
        return settings.smtp_user.strip()
    return (settings.smtp_from or settings.smtp_user).strip()


def _from_address() -> str:
    from_email = _from_email()
    from_name = (settings.smtp_from_name or "BehTech Sales Hub").strip()
    return formataddr((from_name, from_email))


def _reply_to() -> str:
    return (settings.smtp_reply_to or settings.smtp_user or settings.smtp_from).strip()


def _html_part(rendered_html: str) -> MIMEText | MIMEMultipart:
    """HTML gövdesi; vurgu görselleri (cid:) varsa multipart/related içinde satır içi eklerle."""
    html_part = MIMEText(rendered_html, "html", "utf-8")
    images = inline_images_for(rendered_html)
    if not images:
        return html_part
    related = MIMEMultipart("related")
    related.attach(html_part)
    for image in images:
        part = MIMEImage(image.png, "png")
        part.add_header("Content-ID", f"<{image.cid}>")
        part.add_header("Content-Disposition", "inline", filename=image.filename)
        related.attach(part)
    return related


def _send_email(to_email: str, subject: str, body: str, *, html_body: str | None = None) -> None:
    from_email = _from_email()
    domain = from_email.split("@")[-1] if "@" in from_email else "behtechlabs.com"

    msg = MIMEMultipart("alternative")
    msg["From"] = _from_address()
    msg["To"] = to_email
    msg["Subject"] = subject
    msg["Reply-To"] = _reply_to()
    msg["Date"] = format_datetime(local_now(), usegmt=False)
    msg["Message-ID"] = make_msgid(domain=domain)

    plain = body.strip()
    rendered_html = html_body or render_plain_email(subject, plain)
    msg.attach(MIMEText(plain, "plain", "utf-8"))
    msg.attach(_html_part(rendered_html))

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as server:
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(settings.smtp_user, settings.smtp_password)
        # Zarf göndereni = SMTP kullanıcısı (Google DMARC hizalaması)
        server.sendmail(settings.smtp_user, [to_email], msg.as_string())


def _send_plain_email(to_email: str, subject: str, body: str, *, html_body: str | None = None) -> None:
    _send_email(to_email, subject, body, html_body=html_body)


def send_password_reset_email(to_email: str, username: str, token: str) -> None:
    reset_url = f"{settings.app_url}/reset-password?token={token}"
    subject = "BehTech Sales Hub - Şifre Sıfırlama"
    body = f"""
Merhaba {username},

Şifre sıfırlama talebiniz alındı. Aşağıdaki bağlantıya tıklayarak yeni şifrenizi belirleyebilirsiniz:

{reset_url}

Bu bağlantı {settings.password_reset_expire_minutes} dakika geçerlidir.
Talebi siz yapmadıysanız bu e-postayı dikkate almayın.

BehTech Sales Hub
""".strip()
    html_body = render_action_email(
        subject=subject,
        kicker="Hesap güvenliği",
        greeting=f"Merhaba {username},",
        paragraphs=["Şifre sıfırlama talebiniz alındı. Aşağıdaki butona tıklayarak yeni şifrenizi belirleyebilirsiniz."],
        cta_label="Şifremi sıfırla",
        cta_url=reset_url,
        footnotes=[
            f"Bu bağlantı {settings.password_reset_expire_minutes} dakika geçerlidir.",
            "Talebi siz yapmadıysanız bu e-postayı dikkate almayın.",
        ],
    )
    _send_plain_email(to_email, subject, body, html_body=html_body)


def send_verification_email(to_email: str, username: str, token: str) -> None:
    verify_url = f"{settings.app_url}/verify-email?token={token}"
    subject = "BehTech Sales Hub - E-posta Doğrulama"
    body = f"""
Merhaba {username},

BehTech Sales Hub hesabınızı etkinleştirmek için aşağıdaki bağlantıya tıklayın:

{verify_url}

Bu bağlantı {settings.email_verification_expire_hours} saat geçerlidir.
Hesabı siz oluşturmadıysanız bu e-postayı dikkate almayın.

BehTech Sales Hub
""".strip()
    html_body = render_action_email(
        subject=subject,
        kicker="Hesap doğrulama",
        greeting=f"Merhaba {username},",
        paragraphs=["BehTech Sales Hub hesabınızı etkinleştirmek için aşağıdaki butona tıklayın."],
        cta_label="E-postamı doğrula",
        cta_url=verify_url,
        footnotes=[
            f"Bu bağlantı {settings.email_verification_expire_hours} saat geçerlidir.",
            "Hesabı siz oluşturmadıysanız bu e-postayı dikkate almayın.",
        ],
    )
    _send_plain_email(to_email, subject, body, html_body=html_body)


def send_automation_email(to_email: str, subject: str, body: str) -> None:
    if not settings.smtp_configured:
        return
    _send_plain_email(to_email, subject, body)
