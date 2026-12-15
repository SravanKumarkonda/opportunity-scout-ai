import asyncio
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from backend.agents import Orchestrator, normalize_research
from backend.config import Settings
from backend.models import Assessments, Plan, SearchRequest, VerifiedResearch
from backend.provider import AzureProvider, ResearchError, readable_error, response_evidence


def fact(value, ids=None):
    return {"value": value, "source_ids": ["S1"] if ids is None else ids}


def project(**overrides):
    row = {
        "id": "p1", "name": fact("Example real-style project"),
        "summary": fact("A sourced project summary"), "location": fact("Australia"),
        "industry": fact("Infrastructure"), "owner": fact("Example owner"),
        "contractor": fact(None, []), "stage": fact("Procurement"),
        "project_budget": fact("AUD 50m"), "procurement_budget": fact(None, []),
        "deadline": fact("2099-01-01"), "procurement_contact": fact(None, []),
        "requirements": fact("Inspection software"),
        "opportunity_kind": "Confirmed procurement", "tender_status": fact("Open tender"),
        "uncertainties": [],
    }
    row.update(overrides)
    return row


def research(rows=None, follow_up=None):
    return VerifiedResearch.model_validate({"projects": rows if rows is not None else [project()], "follow_up_query": follow_up, "research_note": "Test research"})


SOURCES = [{"id": "S1", "url": "https://example.com/tender", "title": "Tender"}]
REQUEST = SearchRequest.model_validate({"profile": {"company": "Test Co", "offering": "Inspection software", "geography": "Australia", "industries": "Infrastructure"}, "query": "Find current inspection software projects", "mode": "live"})


def test_only_cited_facts_survive_and_budget_types_stay_separate():
    result = normalize_research(research([project(owner=fact("Invented buyer", ["S999"]), procurement_budget=fact("AUD 5m", []))]), SOURCES, date(2026, 12, 12))
    row = result.projects[0]
    assert row.owner.value is None
    assert row.project_budget.value == "AUD 50m"
    assert row.procurement_budget.value is None
    assert row.opportunity_kind == "Confirmed procurement"


@pytest.mark.parametrize("changes", [
    {"deadline": fact("2020-01-01")},
    {"deadline": fact("next year")},
    {"deadline": fact(None, [])},
    {"tender_status": fact("Awarded")},
    {"requirements": fact("Inspection software", ["invalid"])},
])
def test_unconfirmed_or_expired_tender_is_never_confirmed(changes):
    result = normalize_research(research([project(**changes)]), SOURCES, date(2026, 12, 12))
    assert result.projects[0].opportunity_kind == "Potential lead"


def test_duplicates_and_uncited_project_names_removed():
    rows = [project(), project(name=fact("Example real style project!")), project(name=fact("Unknown project", []))]
    result = normalize_research(research(rows), SOURCES)
    assert len(result.projects) == 1


class Response:
    def __init__(self, body, text="Report"):
        self.body = body
        self.output_text = text
        self.status = "completed"
        self.usage = SimpleNamespace(total_tokens=25)
        self.output = [SimpleNamespace(**item) for item in body["output"]]

    def model_dump(self):
        return self.body


def response_body(search=True, sources=True):
    items = [{"type": "web_search_call", "status": "completed"}] if search else []
    items.append({"type": "message", "content": [{"annotations": [{"type": "url_citation", "url": "https://example.com/tender", "title": "Tender"}] if sources else []}]})
    return {"output": items}


def test_plain_model_urls_do_not_establish_search_provenance():
    response = Response(response_body(search=False, sources=False), "I searched https://example.com")
    executed, sources = response_evidence(response)
    assert not executed and not sources


def test_unsafe_citation_urls_are_rejected():
    response = Response({"output": [{"type": "message", "content": [{"annotations": [{"type": "url_citation", "url": "javascript:alert(1)"}]}]}]})
    assert response_evidence(response)[1] == {}


@pytest.mark.parametrize("search,sources", [(False, True), (True, False)])
def test_provider_requires_actual_search_and_citations(search, sources):
    async def scenario():
        provider = AzureProvider(Settings("test-only-not-real", "https://example.com/openai/v1/", "gpt-6-luna", "2026-09-22", "", "web_search"))
        provider.client.responses.create = AsyncMock(return_value=Response(response_body(search, sources)))
        try:
            with pytest.raises(ResearchError):
                await provider.search("test", "test")
        finally:
            await provider.close()
    asyncio.run(scenario())


def test_provider_uses_configured_deployment_and_does_not_send_model_version_as_api_version():
    async def scenario():
        provider = AzureProvider(Settings("test-only-not-real", "https://example.com/openai/v1/", "gpt-6-luna", "2026-09-22", "", "web_search"))
        mocked = AsyncMock(return_value=Response(response_body()))
        provider.client.responses.create = mocked
        try:
            _, sources = await provider.search("role", "prompt")
            args = mocked.call_args.kwargs
            assert args["model"] == "gpt-6-luna"
            assert args["tools"] == [{"type": "web_search"}]
            assert args["tool_choice"] == "required"
            assert args["store"] is False
            assert "api-version" not in args
            assert sources and provider.search_calls == 1
        finally:
            await provider.close()
    asyncio.run(scenario())


class FakeProvider:
    def __init__(self, follow_up=False):
        self.calls = self.search_calls = self.tokens = 0
        self.follow_up = follow_up
        self.extracts = 0

    async def search(self, role, prompt):
        self.calls += 1
        self.search_calls += 1
        return "Evidence report", {"https://example.com/tender": "Tender"}

    async def structured(self, role, prompt, schema):
        self.calls += 1
        if schema is Plan:
            return Plan(interpretation="Find software procurement", queries=["inspection tenders Australia"])
        if schema is VerifiedResearch:
            self.extracts += 1
            return research(follow_up="Check contractor" if self.follow_up and self.extracts == 1 else None)
        if schema is Assessments:
            return Assessments.model_validate({"assessments": [{"project_id": "project-1", "relevance": 85, "relevance_reason": "Matches inspection offering", "matched_offerings": ["Inspection software"], "buyer_hypothesis": "Owner procurement may buy", "next_action": "Review tender", "outreach_draft": "Ask about procurement channel"}]})
        raise AssertionError(schema)


def test_orchestrator_follows_up_once_and_preserves_source_facts():
    async def scenario():
        events = []
        async def emit(*args):
            events.append(args)
        provider = FakeProvider(follow_up=True)
        result = await Orchestrator(provider, emit).run(REQUEST)
        assert provider.extracts == 2
        assert provider.search_calls == 3
        assert result["opportunities"][0]["sample"] is False
        assert result["opportunities"][0]["project_budget"]["value"] == "AUD 50m"
        assert result["opportunities"][0]["analysis"]["relevance"] == 85
        assert any("Following up" in event[1] for event in events)
    asyncio.run(scenario())


def test_unexpected_provider_error_does_not_expose_sensitive_body():
    assert "secret-token" not in readable_error(RuntimeError("secret-token"))
