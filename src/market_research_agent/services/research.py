from datetime import datetime, timezone

from market_research_agent.schemas import ResearchBriefCreate, ResearchRun
from market_research_agent.collectors.agent_reach import AgentReachCollector
from market_research_agent.collectors.base import CollectionResult
from market_research_agent.collectors.web import WebCollector
from market_research_agent.schemas import RunStatus, SourceStatus
from market_research_agent.services.reporting import build_report
from market_research_agent.storage import create_run, get_run, save_research_results


def save_research_brief(brief: ResearchBriefCreate) -> ResearchRun:
    """Save a brief, collect public evidence, and persist a cited evidence report."""
    run = create_run(brief)
    results: list[tuple[str, CollectionResult]] = [
        (collector.name, collector.collect(brief))
        for collector in (AgentReachCollector(), WebCollector())
    ]
    documents = [document for _, result in results for document in result.documents]
    source_statuses: list[SourceStatus] = []
    for source_name, result in results:
        errors = list(result.errors)
        if not result.documents and not errors:
            errors.append("The source returned no matching pages.")
        source_statuses.append(SourceStatus(
            source_name=source_name,
            status="failed" if errors and not result.documents else "partial" if errors else "completed",
            result_count=len(result.documents),
            error_message=" ".join(errors) or None,
            updated_at=datetime.now(timezone.utc),
        ))

    failures = [source for source in source_statuses if source.status != "completed"]
    status = RunStatus.failed if not documents else RunStatus.partial if failures else RunStatus.completed
    note = (
        f"Collected {len(documents)} evidence page(s)."
        if status == RunStatus.completed else
        f"Collected {len(documents)} evidence page(s) with limitations."
    )
    report = build_report(brief, documents, source_statuses)
    save_research_results(run.id, status, note, documents, source_statuses, report)
    saved_run = get_run(run.id)
    if saved_run is None:
        raise RuntimeError(f"Research run {run.id} disappeared after saving.")
    return saved_run
