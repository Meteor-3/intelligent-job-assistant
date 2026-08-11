from email.message import EmailMessage
import smtplib

from app.core.config import get_settings


settings = get_settings()


def is_password_reset_email_configured() -> bool:
    return bool(
        settings.SMTP_HOST
        and settings.SMTP_USERNAME
        and settings.SMTP_PASSWORD
        and (settings.SMTP_FROM_EMAIL or settings.SMTP_USERNAME)
    )


def send_password_reset_email(
    *,
    to_email: str,
    reset_url: str,
    expires_minutes: int,
) -> None:
    if not is_password_reset_email_configured():
        raise RuntimeError("SMTP settings are not configured")

    from_email = settings.SMTP_FROM_EMAIL or settings.SMTP_USERNAME
    message = EmailMessage()
    message["Subject"] = "密码重置链接"
    message["From"] = f"{settings.SMTP_FROM_NAME} <{from_email}>"
    message["To"] = to_email
    message.set_content(
        "您好：\n\n"
        "我们收到了您的密码重置请求。请点击下面的链接设置新密码：\n"
        f"{reset_url}\n\n"
        f"该链接将在 {expires_minutes} 分钟后失效，且只能使用一次。\n"
        "如果不是您本人操作，请忽略此邮件。\n"
    )

    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
        if settings.SMTP_USE_TLS:
            server.starttls()
        server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
        server.send_message(message)
