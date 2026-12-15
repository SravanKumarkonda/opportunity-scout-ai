from typing import Literal

from pydantic import BaseModel, Field


class CompanyProfile(BaseModel):
    company: str = Field(min_length=1, max_length=200)
    offering: str = Field(min_length=5, max_length=4000)
    geography: str = Field(min_length=2, max_length=300)
    industries: str = Field(default="", max_length=500)


class SearchRequest(BaseModel):
    profile: CompanyProfile
    query: str = Field(min_length=10, max_length=3000)
    mode: Literal["live", "sample"] = "live"


class Plan(BaseModel):
    interpretation: str
    queries: list[str] = Field(min_length=1, max_length=3)


class Source(BaseModel):
    id: str
    url: str
    title: str


class Fact(BaseModel):
    value: str | None
    source_ids: list[str]


class Project(BaseModel):
    id: str
    name: Fact
    summary: Fact
    location: Fact
    industry: Fact
    owner: Fact
    contractor: Fact
    stage: Fact
    project_budget: Fact
    procurement_budget: Fact
    deadline: Fact
    procurement_contact: Fact
    requirements: Fact
    opportunity_kind: Literal["Confirmed procurement", "Potential lead"]
    tender_status: Fact
    uncertainties: list[str]


class VerifiedResearch(BaseModel):
    projects: list[Project] = Field(max_length=8)
    follow_up_query: str | None
    research_note: str


class Assessment(BaseModel):
    project_id: str
    relevance: int = Field(ge=0, le=100)
    relevance_reason: str
    matched_offerings: list[str]
    buyer_hypothesis: str
    next_action: str
    outreach_draft: str


class Assessments(BaseModel):
    assessments: list[Assessment] = Field(max_length=8)


class SavedUpdate(BaseModel):
    status: Literal["New", "Reviewing", "Contacted", "Dismissed"]
    notes: str = Field(max_length=8000)


class SaveRequest(BaseModel):
    run_id: str
    opportunity_id: str
