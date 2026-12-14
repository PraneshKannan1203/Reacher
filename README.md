# Reacher — ClickPost Market Research

Reacher is a local research app for collecting public information about ClickPost and competitors, saving evidence-backed research runs, and reopening cited reports. The app combines the official [Agent Reach CLI](https://github.com/Panniantong/Agent-Reach) public web-search channel with Wikipedia as a fallback. Agent Reach finds sources; Reacher organizes the brief, evidence, status, history, and report.

## Requirements

- **Python 3.10+** to run the FastAPI app.
- **Internet access** for public-source collection.
- **Agent Reach CLI** for broader web search. Install it from its official GitHub release, not from PyPI. The app reports an error and continues with Wikipedia if the CLI is unavailable.
- **No LLM key is required.** This MVP presents source excerpts and citations; it does not generate factual market conclusions.

Agent Reach and Reacher are separate programs. The current integration calls only Agent Reach's public `web search` action; it does not access optional/login channels or read complete linked pages. If Windows Application Control blocks the Agent Reach executable, ask your administrator to allow it. Do not bypass the policy.

## Run on Windows PowerShell

```powershell
git clone https://github.com/PraneshKannan1203/Reacher.git
Set-Location Reacher
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
uv tool install https://github.com/Panniantong/Agent-Reach/releases/latest/download/agent-reach.zip
agent-reach setup
agent-reach channels
python -m uvicorn market_research_agent.main:app --reload
```

If GitHub CLI is installed, `gh repo clone PraneshKannan1203/Reacher` can replace the first two commands. If `agent-reach` is not on `PATH`, add `~\.local\bin` to `PATH` or set `AGENT_REACH_COMMAND` in `.env` to its full executable path. Copy `.env.example` to `.env` before changing local settings.

Open <http://127.0.0.1:8000>. Interactive API documentation is at <http://127.0.0.1:8000/docs>. Stop the server with `Ctrl+C`.

## What it does

1. Accepts a target company, competitors, geography, time-period text, and research questions.
2. Searches public web results for up to eight requested companies using Agent Reach, when available.
3. Uses Wikipedia's public API as an independent fallback collector.
4. Stores source URLs, excerpts, dates, content hashes, and per-source failures in local SQLite at `data/research.db`.
5. Builds a report with evidence references and explicit coverage limitations.
6. Keeps previous runs in a history list so they can be reopened.

## API

- `GET /api/v1/health` — application health.
- `POST /api/v1/research-runs` — collect available evidence and create a report.
- `GET /api/v1/research-runs` — list saved runs.
- `GET /api/v1/research-runs/{run_id}` — retrieve the brief, evidence, source status, and report.

## Current limitations and next work

Search snippets are not full articles, and Wikipedia/public web search alone is not enough to validate pricing, customer outcomes, strategy, or market size. The report therefore cites retrieved evidence but does not invent SWOT findings or recommendations. Geography and date ranges are captured in the brief, not used as source filters yet.

Further work could add full-page reading, validated additional channels, corroboration, evidence-linked claim extraction and optional LLM analysis, run comparison, report export, background jobs, and production authentication/deployment. See [requirements](docs/requirements.md), [architecture](docs/architecture.md), and [roadmap](docs/roadmap.md).

## Tests

```powershell
python -m pytest -q
```
