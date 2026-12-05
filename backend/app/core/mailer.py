"""Outbound notification dispatcher (SMTP Email, Telegram Bot, SMS Gateway)."""

import asyncio
import smtplib
from email.message import EmailMessage
from typing import Optional

import httpx

from app.core.config import get_settings


async def send_email_async(to_email: str, subject: str, body: str) -> tuple[str, Optional[str]]:
    settings = get_settings()
    if not settings.SMTP_HOST:
        return "QUEUED_NO_PROVIDER", "SMTP_HOST not configured; recorded for offline/dev inspection"

    msg = EmailMessage()
    msg["From"] = settings.SMTP_FROM
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    def _send():
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as smtp:
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                smtp.starttls()
                smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            smtp.send_message(msg)

    try:
        await asyncio.to_thread(_send)
        return "SENT", None
    except Exception as exc:
        return "FAILED", str(exc)[:300]


async def send_telegram_async(chat_id: str, text: str) -> tuple[str, Optional[str]]:
    settings = get_settings()
    if not settings.TELEGRAM_BOT_TOKEN:
        return "QUEUED_NO_PROVIDER", "TELEGRAM_BOT_TOKEN not configured"
    url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(url, json={"chat_id": chat_id, "text": text})
            resp.raise_for_status()
        return "SENT", None
    except Exception as exc:
        return "FAILED", str(exc)[:300]


async def send_sms_async(phone: str, text: str) -> tuple[str, Optional[str]]:
    settings = get_settings()
    if not settings.SMS_API_URL:
        return "QUEUED_NO_PROVIDER", "SMS_API_URL not configured"
    headers = {"Authorization": f"Bearer {settings.SMS_API_KEY}"} if settings.SMS_API_KEY else {}
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(settings.SMS_API_URL, json={"to": phone, "message": text}, headers=headers)
            resp.raise_for_status()
        return "SENT", None
    except Exception as exc:
        return "FAILED", str(exc)[:300]
