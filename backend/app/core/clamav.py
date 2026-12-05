"""ClamAV clamd INSTREAM malware scanner with graceful opt-in when CLAMAV_HOST is set."""

import asyncio
import struct
from typing import Tuple

from app.core.config import get_settings


async def scan_bytes_for_malware(data: bytes) -> Tuple[bool, str]:
    """Return (is_clean, detail). Connects to clamd INSTREAM if CLAMAV_HOST is configured."""
    settings = get_settings()
    host = settings.CLAMAV_HOST.strip()
    if not host:
        return True, "clamav_unconfigured_skipped"

    try:
        reader, writer = await asyncio.wait_for(asyncio.open_connection(host, settings.CLAMAV_PORT), timeout=5.0)
        try:
            writer.write(b"zINSTREAM\x00")
            chunk_size = 8192
            for offset in range(0, len(data), chunk_size):
                chunk = data[offset : offset + chunk_size]
                writer.write(struct.pack("!I", len(chunk)) + chunk)
            writer.write(struct.pack("!I", 0))
            await writer.drain()
            resp = (await asyncio.wait_for(reader.read(1024), timeout=10.0)).decode("utf-8", errors="ignore").strip("\x00\r\n ")
            if "FOUND" in resp:
                return False, resp
            return True, resp or "stream: OK"
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass
    except Exception as exc:
        return True, f"clamav_unreachable_skipped: {exc}"
