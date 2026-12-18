"""Small standard-library HTTP client used by source adapters.

Retry policy
------------
Transient failures are retried with capped exponential backoff and full jitter (AWS Architecture
Blog, "Exponential Backoff and Jitter"): the n-th wait is a random value in
``[0, min(max_delay, base_delay * 2**n)]``. Jitter spreads retries from parallel collectors so
they do not hit a recovering API in lockstep.

* Retried: connection errors and timeouts (``URLError``), HTTP 408, 429, 500, 502, 503, 504.
* Not retried: every other 4xx. A 401 or 404 will not fix itself and retrying wastes quota.
* ``Retry-After`` (RFC 9110 §10.2.3), as delta-seconds or an HTTP-date, overrides the computed
  wait when present, still capped by ``max_delay`` so one hostile header cannot stall a run.
"""

from __future__ import annotations

import http.client
import random
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from email.message import Message
from email.utils import parsedate_to_datetime
from typing import Protocol, Self
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from signalops import __version__

RETRYABLE_STATUS: frozenset[int] = frozenset({408, 429, 500, 502, 503, 504})


class DownloadError(RuntimeError):
    pass


class Response(Protocol):
    headers: Message

    def read(self, size: int, /) -> bytes: ...

    def __enter__(self) -> Self: ...

    def __exit__(self, *args: object) -> object: ...


Opener = Callable[..., Response]


@dataclass(frozen=True, slots=True)
class Download:
    url: str
    content: bytes
    content_type: str
    retrieved_at: datetime


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    max_attempts: int = 4
    base_delay: float = 0.5
    max_delay: float = 30.0

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        if self.base_delay < 0 or self.max_delay < 0:
            raise ValueError("delays must be non-negative")

    def backoff(self, attempt: int, rng: Callable[[], float] = random.random) -> float:
        """Full-jitter delay before retry number ``attempt`` (0-based)."""
        ceiling = min(self.max_delay, self.base_delay * (2**attempt))
        return ceiling * rng()


def retry_after_seconds(value: str | None, *, now: datetime | None = None) -> float | None:
    """Parse a ``Retry-After`` header into seconds, or ``None`` if absent or malformed."""
    if value is None:
        return None
    value = value.strip()
    if value.isdigit():
        return float(value)
    try:
        moment = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return max(0.0, (moment - (now or datetime.now(UTC))).total_seconds())


class HttpClient:
    def __init__(
        self,
        opener: Opener = urlopen,
        sleeper: Callable[[float], None] = time.sleep,
        max_bytes: int = 5_000_000,
        retry: RetryPolicy | None = None,
        rng: Callable[[], float] = random.random,
    ) -> None:
        self.opener = opener
        self.sleeper = sleeper
        self.max_bytes = max_bytes
        self.retry = retry or RetryPolicy()
        self.rng = rng

    def get(self, url: str, *, headers: Mapping[str, str], timeout: int) -> Download:
        request = Request(url, headers={**headers, "User-Agent": f"signalops/{__version__}"})
        last_attempt = self.retry.max_attempts - 1
        for attempt in range(self.retry.max_attempts):
            try:
                with self.opener(request, timeout=timeout) as response:
                    content = response.read(self.max_bytes + 1)
                    if len(content) > self.max_bytes:
                        raise DownloadError(f"Response exceeded {self.max_bytes} bytes")
                    content_type = response.headers.get_content_type()
                    return Download(url, content, content_type, datetime.now(UTC))
            except HTTPError as exc:
                if exc.code not in RETRYABLE_STATUS or attempt == last_attempt:
                    label = " (rate limit)" if exc.code == 429 else ""
                    raise DownloadError(
                        f"Source returned HTTP {exc.code}{label} after {attempt + 1} attempt(s)"
                    ) from exc
                hinted = retry_after_seconds(
                    exc.headers.get("Retry-After") if exc.headers else None
                )
                delay = self.retry.backoff(attempt, self.rng) if hinted is None else hinted
                self.sleeper(min(delay, self.retry.max_delay))
            except (URLError, TimeoutError, ConnectionError, http.client.HTTPException) as exc:
                # urlopen wraps only connect-phase errors in URLError; a read timeout, a dropped
                # connection or a truncated body surfaces as the raw exception.
                if attempt == last_attempt:
                    reason = exc.reason if isinstance(exc, URLError) else repr(exc)
                    raise DownloadError(
                        f"Could not download {url} after {attempt + 1} attempt(s): {reason}"
                    ) from exc
                self.sleeper(self.retry.backoff(attempt, self.rng))
        raise AssertionError("unreachable")
