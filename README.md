# OpportunityScout AI

A local B2B sales research application powered by your Azure `gpt-6-luna` deployment. Enter what your company sells, research public project announcements and tenders, inspect source-linked opportunities, and manage a shortlist.

## Run on Windows

### Using Command Prompt (CMD)

Install Python 3.11 or later with pip. Open **Command Prompt** in the project folder (the folder containing `requirements.txt`). For this workspace:

```cmd
cd /d C:\Users\sravankonda\Documents\Hackathon
```

**First-time setup:** create and activate a virtual environment, then install the Python packages:

```cmd
python -m venv venv
venv\Scripts\activate.bat
python -m pip install -r requirements.txt
```

Create the configuration file if it does not already exist, then edit it and add your Azure configuration as described below:

```cmd
if not exist .env copy .env.example .env
notepad .env
```

The frontend is already built in this workspace. On a fresh copy without `frontend\dist\index.html`, or after changing the UI, install Node.js with npm and build the frontend:

```cmd
npm --prefix frontend ci
npm --prefix frontend run build
```

**Start the application** with the virtual environment activated:

```cmd
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** in your browser. Keep CMD open while using the app. Press **Ctrl+C** to stop the server.

**For subsequent runs**, you only need:

```cmd
cd /d C:\Users\sravankonda\Documents\Hackathon
venv\Scripts\activate.bat
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

You do not need to recreate the environment or reinstall packages each time. If your environment is named `.venv`, use `.venv\Scripts\activate.bat` instead. If `python` is not recognised but the Windows Python launcher is installed, use `py -3 -m venv venv` to create the environment, then activate it and continue with the commands above.

### Using the PowerShell scripts

The initial installation and frontend build may already have been completed in this workspace. To start:

```powershell
.\start.ps1
```

Open **http://127.0.0.1:8000** and keep the terminal running. If PowerShell blocks local scripts, invoke `powershell -ExecutionPolicy Bypass -File .\start.ps1` for that process only. Stop with Ctrl+C. No hosting is needed.

On a fresh checkout, install Python 3.11 or later with pip, then run:

```powershell
.\setup.ps1
```

Setup installs Python packages in `.venv`, installs a checksum-verified portable Node LTS in `.tools` if Node is unavailable, installs frontend dependencies using the lockfile, builds the React interface, and creates `.env` if missing. Internet access is needed during setup. Node is only required to build or develop the interface; the built app runs with Python alone.

## Configure Azure

Open `.env` in an editor and supply your key:

```dotenv
AZURE_OPENAI_API_KEY=your-key-here
AZURE_OPENAI_BASE_URL=base-url
AZURE_OPENAI_DEPLOYMENT=gpt-6-luna
AZURE_OPENAI_MODEL_VERSION=model-version
AZURE_OPENAI_API_VERSION=
AZURE_OPENAI_WEB_SEARCH_TOOL=web_search
```

The base URL is a **candidate route**, not a verified Azure resource configuration. The user-provided example uses OpenAI's Responses API with `web_search`. A real key and a successful connection test are needed to confirm that this Foundry endpoint exposes that API/tool. The model version is informational; it is not passed as an API version. Leave the optional API version blank for v1, unless your resource's documented configuration requires it.

Open **Connection → Refresh status → Test live search**. This performs a real model request and requires both a completed `web_search_call` and response-level source citations. It may incur Azure charges. Configuration is read on each new request, so `.env` changes do not require restarting the server. Environment variables take precedence over `.env` values. Keys stay on the backend, are not returned through the API, and are not stored in SQLite.

A successful connection test checks Responses plus web search. The full pipeline additionally requires structured JSON output support; an actual research run checks that capability. If Azure rejects the route or search tool, update the configuration according to the resource's deployment documentation. The app does not silently switch providers or replace failed live research with sample results.

## Demonstrate the product

1. Save the company name, products/services, geography and optional industries in **Company profile**.
2. In **Discover**, enter a focused sales research question.
3. Choose **Live research**, or explicitly select **Sample walkthrough** to rehearse without a key. All sample projects are fictional, their scores are fixed examples, and every sample card/export is labelled.
4. Watch the agent activity and inspect the research plan.
5. Open an opportunity to review source-linked facts, missing information, inferred buyer, product fit and recommended action.
6. Save it to **Shortlist**, add notes and a status, and export CSV.
7. Edit or copy the outreach draft. Draft edits are temporary; the app never sends outreach.

Sample mode validates the UI workflow only. It does not demonstrate model reasoning, current projects, internet access, or genuine opportunities. Live results must be researched separately.

## Agent architecture

React → same-origin FastAPI → bounded Python orchestrator → Azure Responses API.

- **Orchestrator:** interprets the offering and chooses one to three research queries.
- **Research Agent:** uses Azure's hosted web search and gathers cited project reports.
- **Verification Agent:** makes an independent web search to check procurement state, extracts structured source-linked facts, and may request one targeted follow-up search before re-extraction.
- **Sales Analysis Agent:** scores offering fit, identifies likely buyers, and drafts next actions using only the structured project facts.

These are distinct application roles sharing one deployment, coordinated in code. The model chooses the research queries and whether to investigate an evidence gap. The application bounds that autonomy: at most ten logical model requests (normally five to nine), one follow-up cycle, one active research run, and a fifteen-minute run timeout. Request starts are spaced at least ten seconds apart. Temporary HTTP 429 failures get up to three retries, respecting server retry headers, with a maximum of 240 seconds of retry waiting per logical request. Without a header, exponential backoff with jitter is used. Quota/billing errors with recognised permanent codes stop immediately. Retry waits appear in the research activity log. SDK retries are disabled to avoid nested retries. A Responses request may internally execute multiple web searches. Request counts do not include retry attempts. Cancellation stops the local run but a request already accepted by Azure may continue and incur charges.

## Evidence rules and limits

- Only actual response citation/tool metadata establishes available source IDs; URLs written in plain model text are not enough.
- Facts without recognised source references become `Not disclosed`. Recognised citations establish provenance, not proof that every claim is correct. The verification pass is AI-based and users should inspect the linked sources.
- Project totals and procurement budgets remain separate.
- Confirmed procurement requires cited explicit open-tender status, cited requirements, and a published deadline on or after today's date in Asia/Calcutta. Opportunities without a known deadline are conservatively marked potential leads, even when the tender may be open. Same-day deadline times are not validated.
- Expired deadlines cannot produce a confirmed procurement badge.
- Exact-normalised project names are deduplicated in code; the verifier is also asked to merge aliases. Complex project/package relationships can still need human review.
- Relevance is an AI judgement of offering fit, market alignment, and buying timing, not a win probability.
- Buyer hypotheses, matching explanations and outreach are explicitly labelled inference. They may still require correction.
- The pipeline deliberately supports limited, focused public-source research. It does not provide exhaustive market coverage, login-only tender scraping, scheduled monitoring, CRM sync, authentication, or email sending.

## Usage and cost (USD)

Usage and cost are not displayed in the UI. The backend still records per-run usage, including failed or cancelled runs, and cumulative live usage including connection tests through `/api/usage`. It separates input, cached input, cache writes, output, reasoning (already included in output), total tokens, observed web-tool calls, and Azure's underlying search-request count. Usage updates when a response arrives, not token-by-token.

Defaults use Microsoft's published GPT-6 Luna **Global Standard** USD rates: $0.10 input, $0.01 cached input, $0.125 cache writes and $0.50 output per million tokens. Long-context rates are $0.20, $0.02, $0.25 and $0.75 respectively; the configured per-request threshold is 272,000 input tokens. Search is $7 per 1,000 requests. These public rate assumptions were checked on December 14, 2026; the app cannot discover deployment tier or private discounts from the endpoint. Pricing presets and custom rates remain available through the backend `/api/pricing` API; there is no pricing editor in the UI. The threshold and rates are configurable. Changes affect new runs only; saved snapshots preserve historical estimates.

Sources: [Microsoft GPT-6 model pricing](https://azure.microsoft.com/en-us/blog/gpt-6-astra-sol-and-luna-for-production-agents-in-microsoft-foundry/), [Web IQ pricing](https://learn.microsoft.com/en-us/web-iq/resources/pricing), and [Azure Responses search metering](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/web-search#web-search-usage-and-billing). The dynamic Azure pricing calculator did not expose numeric model rates during this lookup; the model defaults come from Microsoft's published model rate table, not a subscription-specific quote.

The search estimate uses `tool_usage.web_search.num_requests`. Visible `web_search_call` items are **not billing units**. If the billing field or token/cache details are absent, the backend records the known subtotal and marks the full total unknown. Failed attempts (including 429s), lost responses, cancellations and interrupted requests can have unreported usage; the app never treats that as confirmed free. Extended 12-hour cache writes are flagged unpriced by this rate card. Model costs use disjoint input categories: `(input - cached - cache writes) × input rate + cached × cached rate + writes × write rate + output × output rate`. Reported reasoning is not charged again. No guessed search-content token surcharge is added on top of the provider's reported input.

This is an estimate, not Azure Cost Management or an invoice. Taxes, contract discounts, unrelated services and unreported charges are excluded. Only this app's recorded usage is included. Sample walkthroughs cost zero API calls. Older runs did not record the full usage breakdown and cannot be reliably backfilled. New connection tests are included; older connection tests were not saved and are absent from totals. API attempts and their usage are persisted before proceeding to subsequent work, so a later failure does not discard earlier response usage.

## Local data and access

SQLite data lives in `data/scout.db`: profiles, runs, public source records, saved opportunities and notes. It remains on this computer. During live research, the profile and request are sent to Azure; project evidence is also sent for analysis. Responses request storage is disabled with `store=False`; this is not a claim about all Azure service logging or retention.

The server binds to `127.0.0.1`, restricts host headers and cross-origin requests, and serves the production frontend itself. It is intended for a single-user local demo, not an internet-facing deployment. The database, environment, generated frontend, and installed tools are ignored by Git.

## Development and validation

```powershell
# Backend tests (no paid network calls)
.\.venv\Scripts\python.exe -m pytest tests -q

# Rebuild after UI edits; Node must be on PATH
npm.cmd --prefix frontend run build

# Start backend with reload during development
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

If using portable Node, prepend the directory in `.tools/node-path.txt` to the current process's PATH. A production frontend rebuild followed by a backend restart is the simplest demo workflow. Optional Vite development mode proxies API calls to port 8000; keep the app served from the backend for the final demo.

Backend tests exercise source provenance, missing/expired tender evidence, adaptive follow-up, cancellation, API persistence, CSV export, connection errors and the absence of fabricated live results. They do not establish live Azure compatibility. Complete at least one real research run before presenting live research to judges.
