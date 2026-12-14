from fastapi import APIRouter, HTTPException, Query
from market_research_agent.schemas import ResearchBriefCreate, ResearchRun, ResearchRunList
from market_research_agent.services.research import save_research_brief
from market_research_agent.storage import get_run, list_runs

router = APIRouter(prefix="/api/v1")


@router.get("/health")
def health():
    return {"status": "ok", "service": "clickpost-market-research-agent"}


@router.post("/research-runs", response_model=ResearchRun, status_code=201)
def create_research_run(brief: ResearchBriefCreate):
    return save_research_brief(brief)


@router.get("/research-runs", response_model=ResearchRunList)
def get_research_runs(limit: int = Query(default=50, ge=1, le=200)):
    items = list_runs(limit)
    return ResearchRunList(items=items, total=len(items))


@router.get("/research-runs/{run_id}", response_model=ResearchRun)
def get_research_run(run_id: str):
    run = get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Research run not found")
    return run
