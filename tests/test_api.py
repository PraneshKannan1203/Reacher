from datetime import datetime, timezone

from fastapi.testclient import TestClient
from market_research_agent.main import app
from market_research_agent import storage
from market_research_agent.collectors.base import CollectionResult
from market_research_agent.schemas import ResearchBriefCreate, SourceDocument, SourceStatus
from market_research_agent.services import research
from market_research_agent.services.reporting import build_report


def _sample_result(brief, errors=None):
    return CollectionResult(
        documents=[SourceDocument(
            id="",
            run_id="",
            subject=brief.company,
            source_name="wikipedia",
            url="https://en.wikipedia.org/wiki/ClickPost",
            title="ClickPost",
            publisher="Wikipedia",
            source_updated_at=datetime(2026, 12, 11, tzinfo=timezone.utc),
            retrieved_at=datetime(2026, 12, 12, tzinfo=timezone.utc),
            excerpt="A logistics software company.",
            content_hash="test-hash",
        )],
        errors=errors or [],
    )


def _sample_agent_result(brief):
    return CollectionResult(
        documents=[SourceDocument(
            id="",
            run_id="",
            subject=brief.company,
            source_name="agent_reach",
            url="https://example.com/clickpost",
            title="ClickPost public overview",
            publisher="Example publisher",
            retrieved_at=datetime(2026, 12, 12, tzinfo=timezone.utc),
            excerpt="A public search result about ClickPost.",
            content_hash="agent-reach-test-hash",
        )],
        errors=[],
    )


def test_health():
    with TestClient(app) as client:
        response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_create_and_get_research_run(monkeypatch, tmp_path):
    monkeypatch.setattr(storage, "_db_path", lambda: tmp_path / "test.sqlite3")
    monkeypatch.setattr(
        research.AgentReachCollector, "collect", lambda self, brief: _sample_agent_result(brief)
    )
    monkeypatch.setattr(research.WebCollector, "collect", lambda self, brief: _sample_result(brief))
    with TestClient(app) as client:
        created = client.post("/api/v1/research-runs", json={
            "company": "ClickPost", "competitors": ["ExampleCo"], "geography": "India",
            "research_questions": ["What are the core products?"]
        })
        assert created.status_code == 201
        run_id = created.json()["id"]
        assert created.json()["status"] == "completed"
        assert {source["source_name"] for source in created.json()["sources"]} == {
            "agent_reach", "wikipedia"
        }
        source = next(
            source for source in created.json()["sources"]
            if source["url"] == "https://en.wikipedia.org/wiki/ClickPost"
        )
        assert source["citation_id"] in {"E1", "E2"}
        assert "[E1]" in created.json()["report"]
        found = client.get(f"/api/v1/research-runs/{run_id}")
        assert found.status_code == 200
        assert found.json()["brief"]["competitors"] == ["ExampleCo"]
        assert any(
            source["excerpt"] == "A logistics software company."
            for source in found.json()["sources"]
        )
        history = client.get("/api/v1/research-runs")
        assert history.status_code == 200
        assert history.json()["total"] == 1


def test_partial_collection_is_disclosed(monkeypatch, tmp_path):
    monkeypatch.setattr(storage, "_db_path", lambda: tmp_path / "partial.sqlite3")
    monkeypatch.setattr(
        research.AgentReachCollector, "collect", lambda self, brief: _sample_agent_result(brief)
    )
    monkeypatch.setattr(
        research.WebCollector, "collect",
        lambda self, brief: _sample_result(brief, ["One company could not be searched."]),
    )
    with TestClient(app) as client:
        response = client.post("/api/v1/research-runs", json={"company": "ClickPost"})
    assert response.status_code == 201
    result = response.json()
    assert result["status"] == "partial"
    wikipedia = next(s for s in result["source_statuses"] if s["source_name"] == "wikipedia")
    assert wikipedia["status"] == "partial"
    assert "could not be searched" in wikipedia["error_message"]


def test_web_collector_normalizes_public_api_response(monkeypatch):
    from market_research_agent.collectors import web

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return (
                b'{"query":{"pages":[{"title":"ClickPost",'
                b'"canonicalurl":"https://en.wikipedia.org/wiki/ClickPost",'
                b'"extract":"A logistics software company.",'
                b'"revisions":[{"timestamp":"2026-12-11T22:37:53Z"}]}]}}'
            )

    monkeypatch.setattr(web, "urlopen", lambda *_args, **_kwargs: FakeResponse())
    result = web.WebCollector().collect(research.ResearchBriefCreate(company="ClickPost"))
    assert len(result.documents) == 1
    document = result.documents[0]
    assert document.publisher == "Wikipedia"
    assert document.source_updated_at.isoformat() == "2026-12-11T22:37:53+00:00"
    assert document.url == "https://en.wikipedia.org/wiki/ClickPost"
    assert result.errors == []


def test_report_citation_order_matches_source_order():
    brief = ResearchBriefCreate(company="Zulu", competitors=["Alpha"])
    zulu = _sample_result(brief).documents[0]
    alpha = zulu.model_copy(update={
        "id": "alpha-id",
        "subject": "Alpha",
        "title": "Alpha",
        "url": "https://en.wikipedia.org/wiki/Alpha",
    })
    status = SourceStatus(
        source_name="wikipedia", status="completed", result_count=2,
        updated_at=datetime(2026, 12, 12, tzinfo=timezone.utc),
    )
    report = build_report(brief, [zulu, alpha], [status])
    assert "### [E1] Alpha" in report
    assert "### [E2] ClickPost" in report


def test_no_results_are_marked_failed_and_explained(monkeypatch, tmp_path):
    monkeypatch.setattr(storage, "_db_path", lambda: tmp_path / "empty.sqlite3")
    monkeypatch.setattr(
        research.AgentReachCollector, "collect",
        lambda self, brief: CollectionResult(documents=[], errors=[]),
    )
    monkeypatch.setattr(
        research.WebCollector, "collect",
        lambda self, brief: CollectionResult(documents=[], errors=[]),
    )
    with TestClient(app) as client:
        response = client.post("/api/v1/research-runs", json={"company": "Unknown"})
    assert response.status_code == 201
    result = response.json()
    assert result["status"] == "failed"
    assert any(
        "no matching pages" in source["error_message"]
        for source in result["source_statuses"]
    )
    assert "No evidence pages" in result["report"]


def test_agent_reach_search_envelope_becomes_cited_source(monkeypatch):
    from market_research_agent.collectors import agent_reach

    brief = ResearchBriefCreate(
        company="ClickPost",
        geography="India",
        research_questions=["What are its delivery products?"],
    )
    collector = agent_reach.AgentReachCollector()
    monkeypatch.setattr(
        collector,
        "_run_search",
        lambda query: {
            "ok": True,
            "items": [{
                "title": "ClickPost products",
                "url": "https://example.com/products",
                "author": "Example",
                "published_at": "2026-12-11T00:00:00Z",
                "text": "ClickPost provides delivery software.",
            }],
        },
    )
    result = collector.collect(brief)
    assert len(result.documents) == 1
    assert result.documents[0].source_name == "agent_reach"
    assert result.documents[0].published_at.isoformat() == "2026-12-11T00:00:00+00:00"
    assert "India" in collector._query("ClickPost", brief)
    assert result.errors == []


def test_agent_reach_invokes_json_search_command(monkeypatch):
    import json
    from types import SimpleNamespace

    from market_research_agent.collectors import agent_reach

    seen = {}

    def fake_run(args, **kwargs):
        seen["args"] = args
        seen["kwargs"] = kwargs
        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps({"ok": True, "items": []}),
        )

    monkeypatch.setattr(agent_reach.subprocess, "run", fake_run)
    payload = agent_reach.AgentReachCollector()._run_search('"ClickPost" India logistics')
    assert payload["ok"] is True
    assert seen["args"][1:3] == ["web", "search"]
    assert seen["args"][3] == '"ClickPost" India logistics'
    assert "--limit" in seen["args"] and "--timeout" in seen["args"]
    assert seen["kwargs"]["capture_output"] is True
    assert seen["kwargs"]["timeout"] == 25


def test_missing_run_returns_404(monkeypatch, tmp_path):
    monkeypatch.setattr(storage, "_db_path", lambda: tmp_path / "test.sqlite3")
    with TestClient(app) as client:
        response = client.get("/api/v1/research-runs/missing")
    assert response.status_code == 404
