import ipaddress
import socket
from urllib.parse import urlparse

import httpx
from fastapi import HTTPException

from app.config import Settings

SAMPLE_URL = "sample://adr"


def _validate_public_http_url(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise HTTPException(400, "Enter a valid http:// or https:// Markdown URL.")
    host = parsed.hostname.lower()
    if host in {"localhost", "localhost.localdomain"}:
        raise HTTPException(400, "Local and private network URLs are not supported.")
    try:
        addresses = {ipaddress.ip_address(host)} if _is_ip(host) else {
            ipaddress.ip_address(item[4][0]) for item in socket.getaddrinfo(host, None)
        }
    except (OSError, ValueError):
        raise HTTPException(400, "The document host could not be resolved.") from None
    if not addresses or any(not address.is_global for address in addresses):
        raise HTTPException(400, "Local and private network URLs are not supported.")
    return value


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


async def fetch_markdown(url: str, settings: Settings) -> tuple[str, str]:
    if url == SAMPLE_URL:
        from pathlib import Path

        sample_path = Path(__file__).resolve().parents[1] / "samples" / "sample_adr.md"
        return sample_path.read_text(encoding="utf-8"), "sample_adr.md"

    safe_url = _validate_public_http_url(url)
    try:
        async with httpx.AsyncClient(
            timeout=settings.request_timeout_seconds,
            follow_redirects=False,
            headers={"User-Agent": "Vogon-Document-Evaluator/0.1"},
        ) as client:
            async with client.stream("GET", safe_url) as response:
                response.raise_for_status()
                content_type = response.headers.get("content-type", "").lower()
                if "text/" not in content_type and "markdown" not in content_type and content_type:
                    raise HTTPException(415, "The URL did not return a text document.")
                chunks: list[bytes] = []
                size = 0
                async for chunk in response.aiter_bytes():
                    size += len(chunk)
                    if size > settings.max_document_bytes:
                        raise HTTPException(413, "The Markdown document is too large.")
                    chunks.append(chunk)
                return b"".join(chunks).decode("utf-8-sig"), safe_url
    except HTTPException:
        raise
    except (httpx.HTTPError, UnicodeDecodeError) as exc:
        raise HTTPException(502, f"Could not fetch a UTF-8 Markdown document: {exc}") from exc
