"""Shared HTTP cache and bundled offline snapshot loader."""
from __future__ import annotations

import json
import pathlib
import time
import urllib.request
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from astraterm import __version__

SAMPLE_DIR = pathlib.Path(__file__).resolve().parent.parent / "sample_data"
WEB_HEADERS = {"User-Agent": f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AstraTerminal/{__version__}"}
SEC_HEADERS = {"User-Agent": f"AstraBloombergTerminal/{__version__} (research@astraterminal.org)"}

_CACHE: dict[str, tuple[float, Any]] = {}
DEFAULT_TTL = 300.0
_JSON_CACHE = ContextVar[dict[str, tuple[float, Any]]]("json_cache")


@contextmanager
def fresh_json_cache():
    """Share fresh market data within one poll without flushing other callers' caches."""
    token = _JSON_CACHE.set({})
    try:
        yield
    finally:
        _JSON_CACHE.reset(token)


def load_snapshot(filename: str) -> Any:
    path = SAMPLE_DIR / filename
    return json.loads(path.read_text(encoding="utf-8"))


def cached_get_json(
    url: str,
    headers: dict[str, str] | None = None,
    timeout: float = 8.0,
    ttl: float = DEFAULT_TTL,
) -> Any:
    now = time.monotonic()
    cache = _JSON_CACHE.get(_CACHE)
    hit = cache.get(url)
    if hit and (now - hit[0]) < ttl:
        return hit[1]
    req = urllib.request.Request(url, headers=headers or WEB_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    cache[url] = (now, data)
    return data


def cached_get_text(
    url: str,
    headers: dict[str, str] | None = None,
    timeout: float = 8.0,
    ttl: float = DEFAULT_TTL,
) -> str:
    now = time.monotonic()
    hit = _CACHE.get(url)
    if hit and (now - hit[0]) < ttl:
        return hit[1]
    req = urllib.request.Request(url, headers=headers or WEB_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        text = resp.read().decode("utf-8", errors="replace")
    _CACHE[url] = (now, text)
    return text


def clear_cache() -> None:
    _CACHE.clear()
