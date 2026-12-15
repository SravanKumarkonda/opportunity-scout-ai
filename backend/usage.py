"""Durable-response usage accounting; estimates are not Azure invoices."""
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from .db import now

MODEL_SOURCE = "https://azure.microsoft.com/en-us/blog/gpt-6-astra-sol-and-luna-for-production-agents-in-microsoft-foundry/"
SEARCH_SOURCE = "https://learn.microsoft.com/en-us/web-iq/resources/pricing"
BILLING_SOURCE = "https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/web-search#web-search-usage-and-billing"


class Pricing(BaseModel):
    currency: Literal["USD"] = "USD"
    deployment_type: Literal["Global Standard", "Data Zone US", "Data Zone EU", "Custom"] = "Global Standard"
    input_per_million: float = Field(default=0.10, ge=0, le=10000, allow_inf_nan=False)
    cached_input_per_million: float = Field(default=0.01, ge=0, le=10000, allow_inf_nan=False)
    cache_write_per_million: float = Field(default=0.125, ge=0, le=10000, allow_inf_nan=False)
    output_per_million: float = Field(default=0.50, ge=0, le=10000, allow_inf_nan=False)
    long_input_per_million: float = Field(default=0.20, ge=0, le=10000, allow_inf_nan=False)
    long_cached_input_per_million: float = Field(default=0.02, ge=0, le=10000, allow_inf_nan=False)
    long_cache_write_per_million: float = Field(default=0.25, ge=0, le=10000, allow_inf_nan=False)
    long_output_per_million: float = Field(default=0.75, ge=0, le=10000, allow_inf_nan=False)
    long_context_threshold: int = Field(default=272000, ge=1, le=2000000)
    search_per_thousand: float = Field(default=7.0, ge=0, le=100000, allow_inf_nan=False)


def pricing_info(pricing):
    return {
        **pricing.model_dump(), "model": "gpt-6-luna", "model_version": "2026-09-22",
        "sources_checked": "2026-12-14", "model_source": MODEL_SOURCE,
        "search_source": SEARCH_SOURCE, "billing_source": BILLING_SOURCE,
        "assumption": "Public pay-as-you-go rate estimate. Deployment tier is selected, not detected. Excludes taxes, contract discounts and other Azure services. Search uses reported underlying requests, never visible tool-call counts.",
    }


def preset(tier):
    factor = {"Global Standard": Decimal("1"), "Data Zone US": Decimal("1.1"), "Data Zone EU": Decimal("1.2")}[tier]
    values = Pricing().model_dump()
    for key in values:
        if key.endswith("_per_million"):
            values[key] = float(Decimal(str(values[key])) * factor)
    values["deployment_type"] = tier
    return Pricing(**values)


def as_dict(value):
    if isinstance(value, dict):
        return value
    if hasattr(value, "model_dump"):
        return value.model_dump()
    return vars(value) if hasattr(value, "__dict__") else {}


def count(value):
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def charge(tokens, rate, divisor=1_000_000):
    return Decimal(tokens) * Decimal(str(rate)) / Decimal(divisor)


def money(value):
    return float(round(value, 10))


def extract_usage(response, expects_search):
    body = as_dict(response)
    usage = as_dict(body.get("usage") or getattr(response, "usage", None))
    details = as_dict(usage.get("input_tokens_details"))
    output_details = as_dict(usage.get("output_tokens_details"))
    output = body.get("output", getattr(response, "output", [])) or []
    tools = [as_dict(item) for item in output if as_dict(item).get("type") == "web_search_call"]
    tools_usage = as_dict(body.get("tool_usage") or getattr(response, "tool_usage", None))
    searches = count(as_dict(tools_usage.get("web_search")).get("num_requests"))
    if searches is None and not expects_search and not tools:
        searches = 0
    writes = count(details.get("cache_write_tokens", 0))
    write_details = as_dict(details.get("cache_write_tokens_details"))
    extended = count(write_details.get("ttl_12h_tokens", 0))
    return {
        "input_tokens": count(usage.get("input_tokens")),
        "cached_input_tokens": count(details.get("cached_tokens")),
        "cache_write_tokens": writes,
        "extended_cache_write_tokens": extended,
        "output_tokens": count(usage.get("output_tokens")),
        "reasoning_tokens": count(output_details.get("reasoning_tokens")),
        "total_tokens": count(usage.get("total_tokens")),
        "web_search_requests": searches,
        "web_search_calls": sum(item.get("status") == "completed" for item in tools),
    }


def estimate(usage, pricing):
    model = search = None
    issues = []
    if usage is None:
        return {"model_usd": None, "search_usd": None, "total_usd": None, "known_subtotal_usd": 0.0, "issues": ["No usage response was received. Charges, if any, are unknown."]}
    inp, cached, out = (usage[key] for key in ("input_tokens", "cached_input_tokens", "output_tokens"))
    writes = usage["cache_write_tokens"]
    long_context = inp is not None and inp > pricing["long_context_threshold"]
    prefix = "long_" if long_context else ""
    if None in (inp, cached, out, writes):
        issues.append("Token usage or cache breakdown was not returned; model cost is unknown.")
    elif cached + writes > inp:
        issues.append("Input/cache counts are inconsistent; model cost is unknown.")
    elif usage["extended_cache_write_tokens"]:
        issues.append("Extended cache writes were reported; this rate card does not price 12-hour cache retention.")
    else:
        model = (
            charge(inp - cached - writes, pricing[prefix + "input_per_million"])
            + charge(cached, pricing[prefix + "cached_input_per_million"])
            + charge(writes, pricing[prefix + "cache_write_per_million"])
            + charge(out, pricing[prefix + "output_per_million"])
        )
    if usage["web_search_requests"] is None:
        issues.append("Azure did not return tool_usage.web_search.num_requests; search charges are unknown.")
    else:
        search = charge(usage["web_search_requests"], pricing["search_per_thousand"], 1000)
    return {
        "model_usd": money(model) if model is not None else None,
        "search_usd": money(search) if search is not None else None,
        "total_usd": money(model + search) if model is not None and search is not None else None,
        "known_subtotal_usd": money((model or Decimal(0)) + (search or Decimal(0))),
        "context": "long" if long_context else "short", "issues": issues,
    }


COUNTERS = ("input_tokens", "cached_input_tokens", "cache_write_tokens", "output_tokens", "reasoning_tokens", "total_tokens", "web_search_requests", "web_search_calls")


def summarise(rows):
    totals = {key: 0 for key in COUNTERS}
    missing = {key: 0 for key in COUNTERS}
    for row in rows:
        for key in COUNTERS:
            value = (row.get("usage") or {}).get(key)
            if value is None:
                missing[key] += 1
            else:
                totals[key] += value
    model = sum(Decimal(str(row["cost"]["model_usd"] or 0)) for row in rows)
    search = sum(Decimal(str(row["cost"]["search_usd"] or 0)) for row in rows)
    unpriced = sum(row["cost"]["total_usd"] is None for row in rows)
    return {
        **totals, "missing_counts": missing, "request_attempts": len(rows),
        "unaccounted_attempts": unpriced,
        "pending_attempts": sum(row["status"] == "in_flight" for row in rows),
        "model_usd": money(model), "search_usd": money(search),
        "known_subtotal_usd": money(model + search),
        "total_usd": None if unpriced else money(model + search),
    }


class UsageLedger:
    def __init__(self, pricing=None):
        self.pricing = pricing_info(pricing or Pricing())
        self.rows = []

    def start(self, logical_request, attempt, agent):
        row = {
            "id": len(self.rows) + 1, "logical_request": logical_request,
            "attempt": attempt, "agent": agent, "started_at": now(),
            "status": "in_flight", "usage": None,
            "cost": estimate(None, self.pricing),
        }
        self.rows.append(row)
        return row

    def finish(self, row, response, expects_search):
        row.update(status=getattr(response, "status", "received"), completed_at=now())
        row["usage"] = extract_usage(response, expects_search)
        row["cost"] = estimate(row["usage"], self.pricing)

    def fail(self, row, status):
        row.update(status=status, completed_at=now())

    def snapshot(self):
        return {"version": 1, "pricing": self.pricing, "requests": self.rows, "summary": summarise(self.rows)}


def workspace_usage(runs, checks):
    rows = []
    history = []
    untracked = 0
    for kind, records in (("research", runs), ("connection", checks)):
        for record in records:
            if kind == "research" and record.get("request", {}).get("mode") == "sample":
                continue
            ledger = record.get("usage")
            if ledger is None:
                untracked += 1
                continue
            rows.extend(ledger["requests"])
            history.append({"id": record["id"], "kind": kind, "created_at": record["created_at"], "status": record["status"], "summary": ledger["summary"]})
    return {"summary": summarise(rows), "untracked_records": untracked, "records": sorted(history, key=lambda r: r["created_at"], reverse=True), "currency": "USD"}
