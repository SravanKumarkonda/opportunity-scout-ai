import asyncio
import csv
import io
from contextlib import asynccontextmanager
from uuid import uuid4
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .agents import Orchestrator
from .config import ROOT, Settings
from .db import Database, now
from .models import CompanyProfile, SaveRequest, SavedUpdate, SearchRequest
from .provider import AzureProvider, readable_error
from .sample import sample_run
from .usage import Pricing, UsageLedger, pricing_info, preset, workspace_usage


def csv_cell(value):
    value = str(value or "")
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r")) else value


def create_app(database=None, provider_factory=AzureProvider):
    db = database or Database()
    tasks = {}
    connection_lock = asyncio.Lock()

    @asynccontextmanager
    async def lifespan(app):
        db.recover_runs()
        yield
        for task in list(tasks.values()):
            task.cancel()
        await asyncio.gather(*list(tasks.values()), return_exceptions=True)

    app = FastAPI(title="OpportunityScout AI", lifespan=lifespan)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])

    @app.middleware("http")
    async def local_request_only(request: Request, call_next):
        origin = request.headers.get("origin")
        if origin and origin != str(request.base_url).rstrip("/"):
            return JSONResponse({"detail": "Cross-origin requests are not allowed."}, status_code=403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'self'"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    def get_run(run_id):
        run = db.get("runs", run_id)
        if not run:
            raise HTTPException(404, "Research run not found.")
        return run

    @app.get("/api/config")
    async def config():
        return Settings.load().public()

    def current_pricing():
        return Pricing.model_validate(db.get("preferences", "pricing") or {})

    @app.get("/api/pricing")
    async def pricing():
        return {"current": pricing_info(current_pricing()), "presets": {tier: pricing_info(preset(tier)) for tier in ("Global Standard", "Data Zone US", "Data Zone EU")}}

    @app.put("/api/pricing")
    async def save_pricing(body: Pricing):
        # Public presets cannot be relabelled while silently changing their rates.
        effective = body if body.deployment_type == "Custom" else preset(body.deployment_type)
        db.put("preferences", "pricing", effective.model_dump())
        return pricing_info(effective)

    @app.get("/api/usage")
    async def usage():
        return workspace_usage(db.all("runs"), db.all("usage_checks"))

    @app.post("/api/connection/test")
    async def test_connection():
        if connection_lock.locked() or any(not task.done() for task in tasks.values()):
            raise HTTPException(409, "Wait for the current connection test or research run to finish.")
        async with connection_lock:
            provider = None
            check = {"id": uuid4().hex, "created_at": now(), "status": "running", "usage": UsageLedger(current_pricing()).snapshot()}
            db.put("usage_checks", check["id"], check)
            try:
                provider = provider_factory(Settings.load())
                provider.usage = UsageLedger(current_pricing())
                provider.agent = "connection"
                async def record_check(snapshot):
                    check["usage"] = snapshot
                    db.put("usage_checks", check["id"], check)
                provider.on_usage = record_check
                _, sources = await provider.search(
                    "Test web search. Search for the official Microsoft Azure website and cite its URL. Return one short sentence.",
                    "Find the official Microsoft Azure website using web search.",
                )
                check["status"] = "completed"
                return {"ok": True, "web_search_executed": True, "source_count": len(sources), "message": "Azure Responses API and cited web search both succeeded.", "usage": provider.usage.snapshot()}
            except Exception as exc:
                check["status"] = "failed"
                return JSONResponse({"ok": False, "web_search_executed": False, "message": readable_error(exc)}, status_code=400)
            finally:
                if check["status"] == "running":
                    check["status"] = "interrupted"
                db.put("usage_checks", check["id"], check)
                if provider:
                    await provider.close()

    @app.get("/api/profile")
    async def profile():
        return db.get("preferences", "profile")

    @app.put("/api/profile")
    async def save_profile(profile: CompanyProfile):
        db.put("preferences", "profile", profile.model_dump())
        return profile

    async def execute(run_id, search_request):
        provider = None
        run = get_run(run_id)

        async def emit(agent, title, detail, extra=None):
            if provider:
                provider.agent = agent
            run["events"].append({"agent": agent, "title": title, "detail": detail, "at": now(), **(extra or {})})
            db.put("runs", run_id, run)

        try:
            run["status"] = "running"
            db.put("runs", run_id, run)
            async with asyncio.timeout(900):
                if search_request.mode == "sample":
                    result = await sample_run(search_request, emit)
                else:
                    provider = provider_factory(Settings.load())
                    provider.usage = UsageLedger(Pricing.model_validate(run["usage"]["pricing"]))
                    async def record_usage(snapshot):
                        run["usage"] = snapshot
                        db.put("runs", run_id, run)
                    provider.on_usage = record_usage
                    async def report_retry(detail):
                        agent = run["events"][-1]["agent"] if run["events"] else "orchestrator"
                        await emit(agent, "Waiting for Azure capacity", detail)
                    provider.on_retry = report_retry
                    result = await Orchestrator(provider, emit).run(search_request)
            run.update(result=result, status="completed", completed_at=now())
            await emit("orchestrator", "Research complete", f"{len(result['opportunities'])} opportunities ready to review.")
        except asyncio.CancelledError:
            run.update(status="cancelled", error="Research cancelled. Existing saved opportunities are unchanged.")
        except TimeoutError:
            run.update(status="failed", error="Research exceeded the 15-minute limit. Try a narrower request.")
        except Exception as exc:
            run.update(status="failed", error=readable_error(exc))
        finally:
            if provider:
                run["usage"] = provider.usage.snapshot()
            run["completed_at"] = now()
            db.put("runs", run_id, run)
            if provider:
                await provider.close()
            tasks.pop(run_id, None)

    @app.post("/api/runs", status_code=202)
    async def start_run(body: SearchRequest):
        if connection_lock.locked() or any(not task.done() for task in tasks.values()):
            raise HTTPException(409, "A research run or connection test is already in progress.")
        if body.mode == "live":
            try:
                Settings.load().validate()
            except ValueError as exc:
                raise HTTPException(400, str(exc)) from exc
        run_id = uuid4().hex
        run = {"id": run_id, "status": "queued", "created_at": now(), "request": body.model_dump(), "events": [], "result": None, "error": None, "usage": UsageLedger(current_pricing()).snapshot()}
        db.put("runs", run_id, run)
        db.put("preferences", "profile", body.profile.model_dump())
        tasks[run_id] = asyncio.create_task(execute(run_id, body))
        return run

    @app.get("/api/runs")
    async def list_runs():
        return [{k: row[k] for k in ("id", "status", "created_at", "request")} for row in db.all("runs")][:50]

    @app.get("/api/runs/{run_id}")
    async def run_detail(run_id: str):
        return get_run(run_id)

    @app.post("/api/runs/{run_id}/cancel")
    async def cancel_run(run_id: str):
        get_run(run_id)
        task = tasks.get(run_id)
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            run = get_run(run_id)
            if run["status"] in {"queued", "running"}:
                run.update(status="cancelled", error="Research cancelled.", completed_at=now())
                db.put("runs", run_id, run)
            tasks.pop(run_id, None)
        return get_run(run_id)

    @app.get("/api/saved")
    async def saved():
        return db.all("saved")

    @app.post("/api/saved")
    async def save_opportunity(body: SaveRequest):
        run = get_run(body.run_id)
        if run["status"] != "completed":
            raise HTTPException(409, "Only completed opportunities can be saved.")
        opportunity = next((item for item in run["result"]["opportunities"] if item["id"] == body.opportunity_id), None)
        if not opportunity:
            raise HTTPException(404, "Opportunity not found in this run.")
        saved_id = body.run_id + ":" + body.opportunity_id
        existing = db.get("saved", saved_id)
        if existing:
            return existing
        row = {"id": saved_id, "run_id": body.run_id, "opportunity": opportunity, "sources": run["result"]["sources"], "saved_at": now(), "status": "New", "notes": ""}
        db.put("saved", saved_id, row)
        return row

    @app.patch("/api/saved/{saved_id}")
    async def update_saved(saved_id: str, body: SavedUpdate):
        row = db.get("saved", saved_id)
        if not row:
            raise HTTPException(404, "Saved opportunity not found.")
        row.update(body.model_dump())
        db.put("saved", saved_id, row)
        return row

    @app.delete("/api/saved/{saved_id}")
    async def delete_saved(saved_id: str):
        db.delete("saved", saved_id)
        return {"ok": True}

    @app.get("/api/export")
    async def export():
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(["Project", "Owner", "Location", "Type", "Relevance (not win probability)", "Project budget", "Procurement budget", "Deadline", "Next action (AI inference)", "Status", "Notes", "Sample", "Sources"])
        for row in db.all("saved"):
            opp = row["opportunity"]
            used_ids = {source_id for field in opp.values() if isinstance(field, dict) for source_id in field.get("source_ids", [])}
            writer.writerow([csv_cell(value) for value in [opp["name"]["value"], opp["owner"]["value"], opp["location"]["value"], opp["opportunity_kind"], opp["analysis"]["relevance"], opp["project_budget"]["value"], opp["procurement_budget"]["value"], opp["deadline"]["value"], opp["analysis"]["next_action"], row["status"], row["notes"], opp["sample"], " | ".join(s["url"] for s in row["sources"] if s["id"] in used_ids)]])
        return Response("\ufeff" + output.getvalue(), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="opportunity-scout-shortlist.csv"'})

    dist = ROOT / "frontend" / "dist"
    if (dist / "assets").exists():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/")
    async def index():
        if not (dist / "index.html").exists():
            return JSONResponse({"detail": "Frontend not built. Run the setup script first."}, status_code=503)
        return FileResponse(dist / "index.html")

    return app


app = create_app()
