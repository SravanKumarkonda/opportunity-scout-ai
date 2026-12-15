import time

from fastapi.testclient import TestClient
import pytest

from backend.config import Settings
from backend.db import Database
from backend.main import create_app, csv_cell
from backend.provider import ResearchError


PROFILE = {"company": "Demo Co", "offering": "AI inspection services", "geography": "Australia", "industries": "Telecom"}
BODY = {"profile": PROFILE, "query": "Find inspection automation projects in Australia", "mode": "sample"}


@pytest.fixture
def database(tmp_path):
    return Database(tmp_path / "test.db")


@pytest.fixture
def client(database):
    with TestClient(create_app(database)) as client:
        yield client


def wait_for_run(client, run_id):
    for _ in range(100):
        run = client.get("/api/runs/" + run_id).json()
        if run["status"] not in {"queued", "running"}:
            return run
        time.sleep(0.05)
    raise AssertionError("Run did not finish")


def test_sample_save_edit_reload_export_remove(client, database):
    assert client.put("/api/profile", json=PROFILE).status_code == 200
    assert client.get("/api/profile").json() == PROFILE
    response = client.post("/api/runs", json=BODY)
    assert response.status_code == 202
    run_id = response.json()["id"]
    run = wait_for_run(client, run_id)
    assert run["status"] == "completed"
    assert len(run["result"]["opportunities"]) == 3
    assert run["result"]["metrics"]["model_requests"] == 0
    assert all(opp["sample"] for opp in run["result"]["opportunities"])
    data = {"run_id": run_id, "opportunity_id": "sample-1"}
    saved = client.post("/api/saved", json=data).json()
    assert client.post("/api/saved", json=data).json()["id"] == saved["id"]
    assert len(client.get("/api/saved").json()) == 1
    response = client.patch("/api/saved/" + saved["id"], json={"status": "Reviewing", "notes": '=HYPERLINK("bad")'})
    assert response.status_code == 200
    with TestClient(create_app(database)) as reloaded:
        assert reloaded.get("/api/saved").json()[0]["status"] == "Reviewing"
        exported = reloaded.get("/api/export")
        assert "text/csv" in exported.headers["content-type"]
        assert "'=HYPERLINK" in exported.text
        assert "True" in exported.text
    assert client.delete("/api/saved/" + saved["id"]).status_code == 200
    assert client.get("/api/saved").json() == []


def test_cancel_and_concurrency_guard(client):
    run = client.post("/api/runs", json=BODY).json()
    assert client.post("/api/runs", json=BODY).status_code == 409
    assert client.post(f"/api/runs/{run['id']}/cancel").json()["status"] == "cancelled"
    assert client.post("/api/saved", json={"run_id": run["id"], "opportunity_id": "sample-1"}).status_code == 409


def test_missing_key_has_no_live_results_or_key_leak(client, monkeypatch):
    monkeypatch.setattr(Settings, "load", classmethod(lambda cls: Settings("", "https://example.com/openai/v1/", "gpt-6-luna", "2026-09-22", "", "web_search")))
    assert client.get("/api/config").json()["configured"] is False
    assert "api_key" not in client.get("/api/config").json()
    response = client.post("/api/runs", json={**BODY, "mode": "live"})
    assert response.status_code == 400
    assert client.get("/api/runs").json() == []
    assert client.post("/api/connection/test").status_code == 400


def test_failed_live_search_never_falls_back_to_sample(database, monkeypatch):
    monkeypatch.setattr(Settings, "load", classmethod(lambda cls: Settings("fake-key", "https://example.com/openai/v1/", "gpt-6-luna", "2026-09-22", "", "web_search")))
    class BrokenProvider:
        def __init__(self, settings): pass
        async def structured(self, *args): raise ResearchError("No completed web_search_call")
        async def close(self): pass
    with TestClient(create_app(database, BrokenProvider)) as client:
        run_id = client.post("/api/runs", json={**BODY, "mode": "live"}).json()["id"]
        run = wait_for_run(client, run_id)
        assert run["status"] == "failed"
        assert run["result"] is None
        assert client.get("/api/saved").json() == []


def test_bad_input_and_cross_origin_blocked(client):
    assert client.post("/api/runs", json={**BODY, "query": "x"}).status_code == 422
    assert client.post("/api/runs", json=BODY, headers={"Origin": "https://untrusted.example"}).status_code == 403
    assert client.get("/api/config", headers={"Host": "untrusted.example"}).status_code == 400


def test_restart_marks_interrupted_run_failed(database):
    database.put("runs", "interrupted", {"id": "interrupted", "status": "running"})
    with TestClient(create_app(database)) as client:
        assert client.get("/api/runs/interrupted").json()["status"] == "failed"


@pytest.mark.parametrize("value", ["=1+1", "  @SUM(A1)", "-4+5", "+CMD", "\tformula", "\rformula"])
def test_csv_formula_escaping(value):
    assert csv_cell(value).startswith("'")
