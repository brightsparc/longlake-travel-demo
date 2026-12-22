"""Sends email through SMTP_URL: Mailpit in Docker Compose."""

import smtplib
from email.message import EmailMessage
from urllib.parse import urlsplit

from app.travelagent.settings import TravelSettings


def send(settings: TravelSettings, to: str, subject: str, body: str) -> None:
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = settings.mail_from, to, subject
    message.set_content(body)
    url = urlsplit(settings.smtp_url)
    with smtplib.SMTP(url.hostname or "localhost", url.port or 25, timeout=10) as smtp:
        smtp.send_message(message)
