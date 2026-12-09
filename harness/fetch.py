"""Cached, polite HTTP fetching.

Every URL is downloaded once and stored in cache/. Re-runs read from disk,
so they are fast, work offline, and don't hammer turgor.ru.
"""

import hashlib
import os
import re
import threading
import time
from pathlib import Path

import requests

CACHE_DIR = Path("cache")
USER_AGENT = "tot-archive-agent/0.1"
DELAY_SECONDS = 1.0  # pause between real network requests

_last_request = 0.0
# Sets run in parallel threads; one lock keeps downloads one at a time (so the pause
# between requests still holds) and stops two threads writing the same cache file.
_LOCK = threading.Lock()


def _cache_path(url: str) -> Path:
    return CACHE_DIR / hashlib.sha256(url.encode()).hexdigest()[:32]


def fetch(url: str) -> bytes:
    """Return the bytes at `url`, from cache if we have them."""
    global _last_request
    path = _cache_path(url)
    if path.exists():
        return path.read_bytes()
    with _LOCK:
        if path.exists():  # another thread fetched it while this one waited
            return path.read_bytes()
        wait = DELAY_SECONDS - (time.time() - _last_request)
        if wait > 0:
            time.sleep(wait)
        response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=60)
        _last_request = time.time()
        response.raise_for_status()

        CACHE_DIR.mkdir(exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(response.content)
        os.replace(tmp, path)  # appears whole, never half written
        path.with_suffix(".url").write_text(url)  # so cache files can be traced back
        return response.content


def decode_html(raw: bytes) -> str:
    """Decode an HTML page, honouring its declared charset (old pages may be cp1251)."""
    head = raw[:2000].decode("ascii", errors="ignore")
    match = re.search(r"charset=['\"]?([\w-]+)", head, re.I)
    for encoding in ([match.group(1)] if match else []) + ["utf-8", "cp1251"]:
        try:
            return raw.decode(encoding)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", errors="replace")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
