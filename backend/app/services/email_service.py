import smtplib
from email.message import EmailMessage

from flask import current_app
from html import escape



def build_customer_email_html(subject, body, business=None):
    business_name = (
        getattr(business, "business_name", None)
        or "BizPilot AI"
    )

    business_email = getattr(business, "email", None)
    business_phone = getattr(business, "phone", None)
    business_address = getattr(business, "address", None)

    logo_url = getattr(business, "logo_url", None)

    safe_name = escape(str(business_name))
    safe_subject = escape(str(subject or "Service Update"))

    if (
        isinstance(logo_url, str)
        and logo_url.startswith(("https://", "http://"))
    ):
        logo = (
            f'<img src="{escape(logo_url, quote=True)}" '
            f'alt="{safe_name}" width="48" height="48" '
            'style="object-fit:contain;border-radius:10px;">'
        )
    else:
        logo = (
            '<div style="width:48px;height:48px;'
            'background:#42664f;color:#ffffff;'
            'border-radius:10px;text-align:center;'
            'line-height:48px;font-size:18px;'
            'font-weight:bold;">BP</div>'
        )

    safe_body = "<br>".join(
        escape(line) for line in (body or "").splitlines()
    )

    contact_items = []

    if business_phone:
        contact_items.append(
            f'<div>Phone: {escape(str(business_phone))}</div>'
        )

    if business_email:
        contact_items.append(
            f'<div>Email: {escape(str(business_email))}</div>'
        )

    if business_address:
        contact_items.append(
            f'<div>{escape(str(business_address))}</div>'
        )

    contact_html = "".join(contact_items)

    return f"""\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{safe_subject}</title>
</head>
<body style="margin:0;padding:0;background:#f4f6f2;
font-family:Arial,Helvetica,sans-serif;color:#253329;">

<table role="presentation" width="100%" cellspacing="0"
cellpadding="0" style="background:#f4f6f2;padding:30px 12px;">
<tr>
<td align="center">

<table role="presentation" width="100%" cellspacing="0"
cellpadding="0" style="max-width:600px;background:#ffffff;
border-radius:14px;overflow:hidden;">

<tr>
<td style="background:#233d2e;padding:24px 30px;">
<table role="presentation" cellspacing="0" cellpadding="0">
<tr>
<td style="vertical-align:middle;padding-right:14px;">
{logo}
</td>
<td style="vertical-align:middle;">
<div style="color:#ffffff;font-size:20px;
font-weight:bold;">{safe_name}</div>
<div style="color:#dce8dd;font-size:12px;
margin-top:5px;">Service notification</div>
</td>
</tr>
</table>
</td>
</tr>

<tr>
<td style="padding:32px 30px;">
<h2 style="font-size:21px;line-height:1.4;
color:#263c2e;margin:0 0 20px;">
{safe_subject}
</h2>

<div style="font-size:15px;line-height:1.8;
color:#46534a;word-wrap:break-word;">
{safe_body}
</div>

<div style="margin-top:28px;padding:16px;
background:#f4f7f2;border-radius:9px;
font-size:12px;color:#607064;">
This is an automated service notification.
Please contact the business if you need assistance.
</div>
</td>
</tr>

<tr>
<td style="background:#f8faf7;padding:22px 30px;
border-top:1px solid #e7ece5;">
<div style="font-size:14px;font-weight:bold;
color:#344d3a;margin-bottom:10px;">
{safe_name}
</div>
<div style="font-size:12px;line-height:1.8;
color:#69776d;">
{contact_html}
</div>
<div style="font-size:11px;color:#89938b;
margin-top:18px;">
Powered by BizPilot AI
</div>
</td>
</tr>

</table>
</td>
</tr>
</table>

</body>
</html>
"""


def send_email(to_address, subject, body, html_body=None):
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
    if html_body:
        message.add_alternative(html_body, subtype="html")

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
