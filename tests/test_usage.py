import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient
import pytest

from backend.config import Settings
from backend.db import Database
from backend.main import create_app
from backend.provider import AzureProvider, ResearchError
from backend.usage import Pricing, UsageLedger, extract_usage, preset, workspace_usage


class Response:
    def __init__(self, *, status="completed", usage=True, searches=3, write=0, extended=0, inp=10000):
        self.status = status
        self.output_text = "Evidence"
        self.body = {
            "usage": {"input_tokens": inp, "output_tokens": 2000, "total_tokens": inp + 2000,
                      "input_tokens_details": {"cached_tokens": 2000, "cache_write_tokens": write, "cache_write_tokens_details": {"ttl_12h_tokens": extended}},
                      "output_tokens_details": {"reasoning_tokens": 1000}} if usage else None,
            "tool_usage": {"web_search": {"num_requests": searches}} if searches is not None else {},
            "output": [{"type": "web_search_call", "status": "completed", "action": {"type": "search"}}, {"type": "web_search_call", "status": "completed", "action": {"type": "open_page"}}],
        }
        self.usage = SimpleNamespace(total_tokens=inp + 2000) if usage else None
        self.output = [SimpleNamespace(**item) for item in self.body["output"]]

    def model_dump(self):
        return self.body


def test_exact_token_cost_search_meter_and_reasoning_not_double_counted():
    ledger = UsageLedger()
    row = ledger.start(1, 1, "research")
    ledger.finish(row, Response(), True)
    s = ledger.snapshot()["summary"]
    assert s["input_tokens"] == 10000
    assert s["cached_input_tokens"] == 2000
    assert s["output_tokens"] == 2000
    assert s["reasoning_tokens"] == 1000
    assert s["total_tokens"] == 12000  # reasoning and cached tokens are subsets
    assert s["web_search_calls"] == 2
    assert s["web_search_requests"] == 3  # tool_usage, NOT output item count
    assert s["model_usd"] == pytest.approx(0.00182)
    assert s["search_usd"] == pytest.approx(0.021)
    assert s["total_usd"] == pytest.approx(0.02282)


def test_missing_search_meter_never_uses_visible_tool_count():
    ledger = UsageLedger()
    row = ledger.start(1, 1, "research")
    ledger.finish(row, Response(searches=None), True)
    assert row["usage"]["web_search_requests"] is None
    assert row["usage"]["web_search_calls"] == 2
    assert row["cost"]["total_usd"] is None
    assert ledger.snapshot()["summary"]["known_subtotal_usd"] == pytest.approx(0.00182)


def test_missing_usage_is_not_free_even_when_search_cost_is_known():
    ledger = UsageLedger()
    row = ledger.start(1, 1, "research")
    ledger.finish(row, Response(usage=False), True)
    s = ledger.snapshot()["summary"]
    assert s["total_usd"] is None
    assert s["unaccounted_attempts"] == 1
    assert s["known_subtotal_usd"] == 0.021


def test_cache_writes_subtracted_from_regular_input_and_long_context_priced_per_request():
    ledger = UsageLedger()
    row = ledger.start(1, 1, "research")
    ledger.finish(row, Response(write=1000), True)
    assert row["cost"]["model_usd"] == pytest.approx(0.001845)
    row = ledger.start(2, 1, "verification")
    ledger.finish(row, Response(inp=300000), True)
    assert row["cost"]["context"] == "long"
    assert row["cost"]["model_usd"] == pytest.approx(298000 * 0.20 / 1e6 + 2000 * 0.02 / 1e6 + 2000 * 0.75 / 1e6)


def test_extended_cache_writes_are_not_silently_underpriced():
    ledger = UsageLedger()
    row = ledger.start(1, 1, "research")
    ledger.finish(row, Response(write=1000, extended=1000), True)
    assert row["cost"]["model_usd"] is None
    assert row["cost"]["total_usd"] is None


def test_malformed_cache_counts_are_not_priced():
    ledger = UsageLedger()
    row = ledger.start(1, 1, "research")
    response = Response(inp=1000)
    ledger.finish(row, response, True)
    assert row["cost"]["total_usd"] is None


def test_no_search_request_is_zero_without_web_tool():
    response = Response(searches=None)
    response.body["output"] = []
    assert extract_usage(response, False)["web_search_requests"] == 0


@pytest.mark.parametrize("status", ["incomplete", "failed"])
def test_provider_records_usage_before_rejecting_incomplete_responses(status):
    async def scenario():
        p = AzureProvider(Settings("test", "https://example.com/v1/", "gpt-6-luna", "2026-09-22", "", "web_search"))
        p.client.responses.create = AsyncMock(return_value=Response(status=status))
        updates = []
        async def callback(snapshot):
            updates.append(snapshot["summary"].copy())
        p.on_usage = callback
        try:
            with pytest.raises(ResearchError, match="incomplete"):
                await p.request(input="Test", tools=[{"type": "web_search"}])
            assert updates[0]["pending_attempts"] == 1
            assert updates[-1]["total_tokens"] == 12000
            assert p.usage.rows[0]["status"] == status
        finally:
            await p.close()
    asyncio.run(scenario())


def test_cancelled_request_leaves_unknown_usage_record():
    async def scenario():
        p = AzureProvider(Settings("test", "https://example.com/v1/", "gpt-6-luna", "2026-09-22", "", "web_search"))
        p.client.responses.create = AsyncMock(side_effect=asyncio.CancelledError)
        try:
            with pytest.raises(asyncio.CancelledError):
                await p.request(input="Test")
            s = p.usage.snapshot()["summary"]
            assert s["total_usd"] is None and s["unaccounted_attempts"] == 1
            assert p.usage.rows[0]["status"] == "cancelled_usage_unknown"
        finally:
            await p.close()
    asyncio.run(scenario())


def test_aggregate_excludes_samples_and_tracks_unrecorded_history():
    ledger = UsageLedger()
    row = ledger.start(1, 1, "research")
    ledger.finish(row, Response(), True)
    base = {"id": "r1", "created_at": "2026-12-14", "status": "failed", "request": {"mode": "live"}, "usage": ledger.snapshot()}
    result = workspace_usage([base, {**base, "id": "sample", "request": {"mode": "sample"}}, {**base, "id": "legacy", "usage": None}], [])
    assert result["summary"]["total_usd"] == pytest.approx(0.02282)
    assert result["untracked_records"] == 1
    assert len(result["records"]) == 1


def test_pricing_api_keeps_historical_rate_snapshot_and_rejects_negative_rates(tmp_path):
    db = Database(tmp_path / "usage.db")
    ledger = UsageLedger()
    row = ledger.start(1, 1, "sales")
    ledger.finish(row, Response(), True)
    db.put("runs", "old", {"id": "old", "created_at": "2026-12-14", "status": "completed", "request": {"mode": "live"}, "usage": ledger.snapshot()})
    with TestClient(create_app(db)) as client:
        assert client.get("/api/pricing").json()["current"]["input_per_million"] == .1
        assert client.put("/api/pricing", json={"deployment_type": "Data Zone US"}).json()["input_per_million"] == .11
        assert client.put("/api/pricing", json={"deployment_type": "Custom", "input_per_million": -1}).status_code == 422
        assert client.get("/api/runs/old").json()["usage"]["pricing"]["input_per_million"] == .1
        assert client.get("/api/usage").json()["summary"]["total_usd"] == pytest.approx(0.02282)


def test_persisted_pending_usage_recovers_as_unknown(tmp_path):
    db = Database(tmp_path / "restart.db")
    ledger = UsageLedger()
    ledger.start(1, 1, "connection")
    db.put("usage_checks", "check", {"id": "check", "created_at": "2026-12-14", "status": "running", "usage": ledger.snapshot()})
    with TestClient(create_app(db)) as client:
        summary = client.get("/api/usage").json()["summary"]
        assert summary["pending_attempts"] == 0
        assert summary["total_usd"] is None
    assert db.get("usage_checks", "check")["status"] == "failed"


def test_deployment_presets():
    assert preset("Data Zone EU").output_per_million == .6
    assert preset("Data Zone US").cache_write_per_million == .1375
    assert preset("Data Zone EU").search_per_thousand == 7
