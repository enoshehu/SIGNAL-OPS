import http.client
import unittest
from email.message import Message
from typing import Self
from urllib.error import URLError

from signalops import __version__
from signalops.http import HttpClient


class FakeResponse:
    def __init__(self, content: bytes) -> None:
        self.content = content
        self.headers = Message()
        self.headers["Content-Type"] = "application/zip"

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self, size: int) -> bytes:
        return self.content[:size]


class HttpClientTests(unittest.TestCase):
    def test_user_agent_tracks_package_version(self) -> None:
        observed = ""

        def opener(request: object, timeout: int) -> FakeResponse:
            nonlocal observed
            observed = request.get_header("User-agent")
            return FakeResponse(b"downloaded")

        HttpClient(opener=opener).get("https://example.invalid/data", headers={}, timeout=10)

        self.assertEqual(observed, f"signalops/{__version__}")

    def test_retries_one_temporary_network_failure(self) -> None:
        calls = 0

        def opener(request: object, timeout: int) -> FakeResponse:
            nonlocal calls
            calls += 1
            if calls == 1:
                raise URLError("temporary")
            return FakeResponse(b"downloaded")

        result = HttpClient(opener=opener, sleeper=lambda _: None).get(
            "https://example.invalid/data", headers={}, timeout=10
        )

        self.assertEqual(result.content, b"downloaded")
        self.assertEqual(result.content_type, "application/zip")
        self.assertEqual(calls, 2)


def _http_error(code: int, retry_after: str | None = None):
    from urllib.error import HTTPError

    headers = Message()
    if retry_after is not None:
        headers["Retry-After"] = retry_after
    return HTTPError("https://example.invalid/data", code, "error", headers, None)


class RetryPolicyTests(unittest.TestCase):
    def test_retries_server_errors_then_succeeds(self) -> None:
        from signalops.http import RetryPolicy

        outcomes = [_http_error(503), _http_error(502), FakeResponse(b"ok")]
        waits: list[float] = []

        def opener(request: object, timeout: int) -> FakeResponse:
            outcome = outcomes.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

        client = HttpClient(
            opener=opener,
            sleeper=waits.append,
            retry=RetryPolicy(max_attempts=4, base_delay=1.0, max_delay=30.0),
            rng=lambda: 1.0,
        )
        self.assertEqual(client.get("https://x.invalid", headers={}, timeout=5).content, b"ok")
        self.assertEqual(waits, [1.0, 2.0])  # exponential ceiling with rng pinned to 1

    def test_read_phase_failures_are_retried(self) -> None:
        from signalops.http import RetryPolicy

        outcomes: list[Exception | FakeResponse] = [
            TimeoutError("read timed out"),
            http.client.RemoteDisconnected("closed"),
            http.client.IncompleteRead(b"par"),
            FakeResponse(b"ok"),
        ]

        def opener(request: object, timeout: int) -> FakeResponse:
            outcome = outcomes.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

        client = HttpClient(
            opener=opener, sleeper=lambda _: None, retry=RetryPolicy(max_attempts=4)
        )
        self.assertEqual(client.get("https://x.invalid", headers={}, timeout=5).content, b"ok")

    def test_persistent_read_failure_becomes_download_error(self) -> None:
        from signalops.http import DownloadError, RetryPolicy

        def opener(request: object, timeout: int) -> FakeResponse:
            raise http.client.IncompleteRead(b"x")

        client = HttpClient(
            opener=opener, sleeper=lambda _: None, retry=RetryPolicy(max_attempts=2)
        )
        with self.assertRaisesRegex(DownloadError, "after 2 attempt"):
            client.get("https://x.invalid", headers={}, timeout=5)

    def test_retry_after_seconds_overrides_backoff_but_is_capped(self) -> None:
        from signalops.http import RetryPolicy

        outcomes = [_http_error(429, "7"), _http_error(429, "3600"), FakeResponse(b"ok")]
        waits: list[float] = []

        def opener(request: object, timeout: int) -> FakeResponse:
            outcome = outcomes.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

        HttpClient(
            opener=opener,
            sleeper=waits.append,
            retry=RetryPolicy(max_attempts=3, max_delay=30.0),
        ).get("https://x.invalid", headers={}, timeout=5)
        self.assertEqual(waits, [7.0, 30.0])

    def test_client_errors_are_not_retried(self) -> None:
        from signalops.http import DownloadError

        calls = 0

        def opener(request: object, timeout: int) -> FakeResponse:
            nonlocal calls
            calls += 1
            raise _http_error(401)

        with self.assertRaisesRegex(DownloadError, "HTTP 401 after 1 attempt"):
            HttpClient(opener=opener, sleeper=lambda _: None).get(
                "https://x.invalid", headers={}, timeout=5
            )
        self.assertEqual(calls, 1)

    def test_gives_up_after_max_attempts(self) -> None:
        from signalops.http import DownloadError, RetryPolicy

        calls = 0

        def opener(request: object, timeout: int) -> FakeResponse:
            nonlocal calls
            calls += 1
            raise URLError("down")

        with self.assertRaisesRegex(DownloadError, "after 3 attempt"):
            HttpClient(
                opener=opener, sleeper=lambda _: None, retry=RetryPolicy(max_attempts=3)
            ).get("https://x.invalid", headers={}, timeout=5)
        self.assertEqual(calls, 3)

    def test_parses_http_date_retry_after(self) -> None:
        from datetime import UTC, datetime

        from signalops.http import retry_after_seconds

        now = datetime(2026, 12, 18, 12, 0, 0, tzinfo=UTC)
        self.assertEqual(retry_after_seconds("Fri, 18 Dec 2026 12:00:10 GMT", now=now), 10.0)
        self.assertEqual(retry_after_seconds("120"), 120.0)
        self.assertIsNone(retry_after_seconds("soon"))
        self.assertIsNone(retry_after_seconds(None))

    def test_backoff_never_exceeds_cap(self) -> None:
        from signalops.http import RetryPolicy

        policy = RetryPolicy(base_delay=1.0, max_delay=8.0)
        self.assertEqual(policy.backoff(10, lambda: 1.0), 8.0)
        self.assertEqual(policy.backoff(0, lambda: 0.0), 0.0)
