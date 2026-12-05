"""Bakong KHQR (NBC Cambodia) EMV QR builder, OpenAPI client, and HMAC webhook verifier."""

import hashlib
import hmac
from decimal import Decimal
from typing import Any, Optional

import httpx

from app.core.config import get_settings


def crc16_ccitt(payload: str) -> str:
    """Compute EMVCo QR CRC-16/CCITT-FALSE checksum over payload ending in '6304'."""
    crc = 0xFFFF
    for byte in payload.encode("utf-8"):
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return f"{crc:04X}"


def _tlv(tag: str, val: str) -> str:
    return f"{tag}{len(val):02d}{val}"


def build_khqr_emv_payload(
    *,
    merchant_id: str,
    merchant_name: str,
    bill_number: str,
    amount: Decimal,
    currency_code: str = "USD",
) -> tuple[str, str]:
    """Generate a valid EMVCo / KHQR payload string with CRC16 checksum and MD5 hash."""
    ccy_num = "840" if currency_code.upper() == "USD" else "116"
    amt_str = f"{amount:.2f}" if currency_code.upper() == "USD" else f"{int(amount)}"
    merchant_acct = _tlv("29", _tlv("00", merchant_id or "ictbmc@bkrt"))
    addl_data = _tlv("62", _tlv("01", bill_number[:25]))
    body = (
        _tlv("00", "01")
        + _tlv("01", "12")
        + merchant_acct
        + _tlv("52", "5999")
        + _tlv("53", ccy_num)
        + _tlv("54", amt_str)
        + _tlv("58", "KH")
        + _tlv("59", (merchant_name or "ICT BMC CO")[:25])
        + _tlv("60", "Phnom Penh")
        + addl_data
        + "6304"
    )
    full_qr = body + crc16_ccitt(body)
    md5_hex = hashlib.md5(full_qr.encode("utf-8")).hexdigest()
    return full_qr, md5_hex


async def check_bakong_status_by_md5(md5_hash: str) -> Optional[dict[str, Any]]:
    """Query NBC Bakong OpenAPI transaction status if BAKONG_API_TOKEN is configured."""
    settings = get_settings()
    if not settings.BAKONG_API_TOKEN:
        return None
    url = f"{settings.BAKONG_API_URL.rstrip('/')}/v1/check_transaction_by_md5"
    headers = {"Authorization": f"Bearer {settings.BAKONG_API_TOKEN}"}
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            resp = await client.post(url, json={"md5": md5_hash}, headers=headers)
            if resp.status_code == 200:
                return resp.json()
    except Exception:
        return None
    return None


def verify_bakong_webhook_signature(raw_body: bytes, signature_header: str) -> bool:
    """Verify X-Bakong-Signature HMAC-SHA256 hex digest using configured secret."""
    secret = get_settings().BAKONG_WEBHOOK_HMAC_SECRET
    if not secret:
        return False
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    provided = (signature_header or "").strip().lower().removeprefix("sha256=")
    return hmac.compare_digest(expected.lower(), provided)
