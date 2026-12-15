import asyncio
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from openai import APIStatusError

from backend.config import Settings
from backend.provider import AzureProvider, ResearchError, retry_delay


def error(status=429, headers=None, code="rate_limit_exceeded"):
    response = httpx.Response(status, headers=headers or {}, request=httpx.Request("POST", "https://example.com/responses"))
    return APIStatusError("Test error", response=response, body={"error": {"code": code}})


@pytest.mark.parametrize("headers,expected", [
    ({"retry-after": "45"}, 45),
    ({"retry-after-ms": "1250"}, 1.25),
    ({"x-ms-retry-after-ms": "90000"}, 90),
    ({"retry-after": "0"}, 1),
])
def test_retry_headers(headers, expected):
    assert retry_delay(error(headers=headers), 0) == expected


def test_http_date_header_and_invalid_header_fallback():
    future = format_datetime(datetime.now(timezone.utc) + timedelta(seconds=60))
    assert 58 < retry_delay(error(headers={"retry-after": future}), 0) <= 60
    assert 40 <= retry_delay(error(headers={"retry-after": "NaN"}), 1) <= 43


def provider():
    return AzureProvider(Settings("test-only", "https://example.com/openai/v1/", "gpt-6-luna", "2026-09-22", "", "web_search"))


def test_rate_limit_recovers_with_visible_wait_and_identical_request(monkeypatch):
    async def scenario():
        p = provider()
        sleep = AsyncMock()
        monkeypatch.setattr("backend.provider.asyncio.sleep", sleep)
        p.on_retry = AsyncMock()
        result = SimpleNamespace(status="completed", usage=None)
        p.client.responses.create = AsyncMock(side_effect=[error(headers={"retry-after": "30"}), result])
        try:
            assert await p.request(input="Same query", max_output_tokens=4500) is result
            assert p.client.responses.create.await_count == 2
            assert p.client.responses.create.call_args_list[0] == p.client.responses.create.call_args_list[1]
            p.on_retry.assert_awaited_once()
            assert "30 seconds" in p.on_retry.call_args.args[0]
            assert sleep.call_args_list[0].args == (30,)
            assert p.calls == 1
        finally:
            await p.close()
    asyncio.run(scenario())


@pytest.mark.parametrize("failure,expected_count,message", [
    (error(code="insufficient_quota"), 1, "quota or billing"),
    (error(headers={"retry-after": "300"}), 1, "retry budget"),
    (error(headers={"retry-after": "1"}), 4, "retry budget"),
])
def test_retries_are_bounded_and_hard_quota_is_not_retried(monkeypatch, failure, expected_count, message):
    async def scenario():
        monkeypatch.setattr("backend.provider.asyncio.sleep", AsyncMock())
        p = provider()
        p.client.responses.create = AsyncMock(side_effect=failure)
        try:
            with pytest.raises(ResearchError, match=message):
                await p.request(input="test")
            assert p.client.responses.create.await_count == expected_count
        finally:
            await p.close()
    asyncio.run(scenario())


def test_non_rate_error_not_retried():
    async def scenario():
        p = provider()
        p.client.responses.create = AsyncMock(side_effect=error(status=401))
        try:
            with pytest.raises(APIStatusError):
                await p.request(input="test")
            assert p.client.responses.create.await_count == 1
        finally:
            await p.close()
    asyncio.run(scenario())


def test_wait_remains_cancellable(monkeypatch):
    async def scenario():
        p = provider()
        p.client.responses.create = AsyncMock(side_effect=error())
        monkeypatch.setattr("backend.provider.asyncio.sleep", AsyncMock(side_effect=asyncio.CancelledError))
        try:
            with pytest.raises(asyncio.CancelledError):
                await p.request(input="test")
            assert p.client.responses.create.await_count == 1
        finally:
            await p.close()
    asyncio.run(scenario())
