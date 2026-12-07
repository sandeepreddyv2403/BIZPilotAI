import smtplib
from email.message import EmailMessage

from flask import current_app


def send_email(to_address, subject, body):
    cfg = current_app.config
    server = cfg.get("MAIL_SERVER")
    sender = cfg.get("MAIL_DEFAULT_SENDER")
    if not server or not sender:
        raise RuntimeError(
            "Email delivery is not configured. Set MAIL_SERVER and "
            "MAIL_DEFAULT_SENDER in backend/.env."
        )

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = to_address
    message.set_content(body)

    username = cfg.get("MAIL_USERNAME")
    password = cfg.get("MAIL_PASSWORD") or ""
    port = int(cfg.get("MAIL_PORT", 587))

    if cfg.get("MAIL_USE_SSL"):
        with smtplib.SMTP_SSL(server, port, timeout=20) as smtp:
            if username:
                smtp.login(username, password)
            smtp.send_message(message)
    else:
        with smtplib.SMTP(server, port, timeout=20) as smtp:
            smtp.ehlo()
            if cfg.get("MAIL_USE_TLS", True):
                smtp.starttls()
                smtp.ehlo()
            if username:
                smtp.login(username, password)
            smtp.send_message(message)
