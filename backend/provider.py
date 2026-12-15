import asyncio
import json
import math
import random
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

from openai import AsyncOpenAI, APIConnectionError, APIStatusError, APITimeoutError

from .config import Settings
from .usage import UsageLedger


class ResearchError(Exception):
    pass


def permanent_quota_error(exc):
    body = exc.body if isinstance(exc.body, dict) else {}
    error = body.get("error", body)
    if not isinstance(error, dict):
        return False
    codes = {str(error.get(key, "")).lower() for key in ("code", "type")}
    return bool(codes & {"insufficient_quota", "billing_hard_limit_reached", "quota_exceeded", "billing_not_active"})


def retry_delay(exc, attempt):
    """Respect server delay headers, including HTTP-date Retry-After."""
    headers = exc.response.headers
    for name, divisor in (("retry-after-ms", 1000), ("x-ms-retry-after-ms", 1000), ("retry-after", 1)):
        value = headers.get(name)
        if value is None:
            continue
        try:
            seconds = float(value) / divisor
        except (ValueError, TypeError):
            if name != "retry-after":
                continue
            try:
                seconds = (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds()
            except (ValueError, TypeError, OverflowError):
                continue
        if math.isfinite(seconds) and seconds >= 0:
            return max(1, seconds)
    return 20 * (2 ** attempt) + random.uniform(0, 3)


def safe_url(url):
    try:
        parsed = urlsplit(url)
        return parsed.scheme in {"http", "https"} and bool(parsed.hostname) and not parsed.username and not parsed.password
    except ValueError:
        return False


def response_evidence(response):
    """Only response tool metadata and URL citations establish research provenance."""
    body = response.model_dump()
    executed = False
    sources = {}
    for item in body.get("output", []):
        if item.get("type") == "web_search_call" and item.get("status") == "completed":
            executed = True
            for source in (item.get("action") or {}).get("sources", []) or []:
                if safe_url(source.get("url", "")):
                    sources[source["url"]] = source.get("title") or source["url"]
        if item.get("type") == "message":
            for content in item.get("content", []):
                for annotation in content.get("annotations", []):
                    if annotation.get("type") == "url_citation" and safe_url(annotation.get("url", "")):
                        sources[annotation["url"]] = annotation.get("title") or annotation["url"]
    return executed, sources


def readable_error(exc):
    # Do not expose provider bodies, headers, API keys, or traceback details to the UI.
    if isinstance(exc, (ResearchError, ValueError)):
        return str(exc)
    if isinstance(exc, APITimeoutError):
        return "Azure timed out. Try a narrower search or check the resource's availability."
    if isinstance(exc, APIConnectionError):
        return "Could not reach Azure. Check the base URL, network access, and resource availability."
    if isinstance(exc, APIStatusError):
        code = exc.status_code
        hints = {
            400: "Azure rejected the request. Check Responses API, structured output, and web_search support for this deployment.",
            401: "Azure authentication failed. Check the API key and that it belongs to this resource.",
            403: "Azure denied access. Check resource permissions, network restrictions, and tool availability.",
            404: "Azure route or deployment was not found. Check AZURE_OPENAI_BASE_URL and AZURE_OPENAI_DEPLOYMENT.",
            429: "Azure rate or quota limit reached. Wait before retrying or check your deployment quota.",
        }
        return hints.get(code, f"Azure returned HTTP {code}. Check the resource and retry.")
    return "The research could not finish. Check the connection and try again. No sample results were substituted."


class AzureProvider:
    def __init__(self, settings: Settings):
        settings.validate()
        self.settings = settings
        self.client = AsyncOpenAI(
            api_key=settings.api_key,
            base_url=settings.base_url,
            default_query={"api-version": settings.api_version} if settings.api_version else None,
            timeout=150.0,
            # Explicit retries provide visible wait events and avoid nested SDK retries.
            max_retries=0,
        )
        self.calls = 0
        self.search_calls = 0
        self.tokens = 0
        self.on_retry = None
        self.on_usage = None
        self.agent = "orchestrator"
        self.usage = UsageLedger()
        self._last_request_started = None

    async def publish_usage(self):
        if self.on_usage:
            await self.on_usage(self.usage.snapshot())

    async def close(self):
        await self.client.close()

    async def request(self, **kwargs):
        if self.calls >= 10:
            raise ResearchError("Research reached its 10-request limit. Try a narrower search.")
        self.calls += 1
        waited = 0.0
        output_budget = kwargs.pop("max_output_tokens", 6500)
        for attempt in range(4):
            if self._last_request_started is not None:
                pause = 10 - (time.monotonic() - self._last_request_started)
                if pause > 0:
                    await asyncio.sleep(pause)
            self._last_request_started = time.monotonic()
            row = self.usage.start(self.calls, attempt + 1, self.agent)
            await self.publish_usage()
            try:
                response = await self.client.responses.create(
                    model=self.settings.deployment,
                    store=False,
                    max_output_tokens=output_budget,
                    **kwargs,
                )
                self.usage.finish(row, response, bool(kwargs.get("tools")))
                await self.publish_usage()
                break
            except APIStatusError as exc:
                self.usage.fail(row, f"http_{exc.status_code}")
                await self.publish_usage()
                if exc.status_code != 429:
                    raise
                if permanent_quota_error(exc):
                    raise ResearchError("Azure reports an exhausted quota or billing limit. Waiting will not resolve this; check the resource's quota and billing before retrying.") from exc
                delay = retry_delay(exc, attempt)
                if attempt == 3 or waited + delay > 240:
                    raise ResearchError("Azure is still rate-limiting requests. The retry budget was reached. Check this deployment's request/token capacity or other applications using it, then try a narrower search.") from exc
                if self.on_retry:
                    await self.on_retry(f"Azure returned HTTP 429. Waiting {math.ceil(delay)} seconds before retry {attempt + 1} of 3; completed research steps are retained during this run.")
                await asyncio.sleep(delay)
                waited += delay
            except asyncio.CancelledError:
                self.usage.fail(row, "cancelled_usage_unknown")
                await self.publish_usage()
                raise
            except Exception:
                self.usage.fail(row, "failed_usage_unknown")
                await self.publish_usage()
                raise
        if response.usage:
            self.tokens += response.usage.total_tokens
        if response.status != "completed":
            raise ResearchError("Azure returned an incomplete response. Narrow the search and retry.")
        return response

    async def structured(self, role, prompt, schema):
        response = await self.request(
            instructions=role,
            input=prompt,
            max_output_tokens=2500 if schema.__name__ == "Plan" else 6500,
            text={"format": {"type": "json_schema", "name": schema.__name__, "strict": True, "schema": strict_schema(schema.model_json_schema())}},
        )
        try:
            return schema.model_validate_json(response.output_text)
        except (ValueError, json.JSONDecodeError) as exc:
            raise ResearchError("The model returned an invalid structured result. No unvalidated results were saved.") from exc

    async def search(self, role, prompt):
        response = await self.request(
            instructions=role,
            input=prompt,
            max_output_tokens=4500,
            tools=[{"type": self.settings.search_tool}],
            tool_choice="required",
        )
        executed, sources = response_evidence(response)
        if not executed:
            raise ResearchError("Azure did not return a completed web_search_call. Live research cannot continue until web search is enabled.")
        self.search_calls += sum(1 for x in response.output if x.type == "web_search_call" and x.status == "completed")
        if not sources:
            raise ResearchError("Web search ran but returned no source citations. Narrow your request; uncited results will not be presented as researched leads.")
        return response.output_text, sources


def strict_schema(value):
    if isinstance(value, list):
        return [strict_schema(item) for item in value]
    if not isinstance(value, dict):
        return value
    value = {key: strict_schema(item) for key, item in value.items()}
    if value.get("type") == "object":
        value["additionalProperties"] = False
        value["required"] = list(value.get("properties", {}))
    return value
