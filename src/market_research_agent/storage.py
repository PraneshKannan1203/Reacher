from contextlib import contextmanager
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from market_research_agent.config import settings
from market_research_agent.schemas import (
    ResearchBriefCreate, ResearchRun, RunStatus, SourceDocument, SourceStatus,
)


def _db_path() -> Path:
    prefix = "sqlite:///"
    if not settings.database_url.startswith(prefix):
        raise ValueError("This starter currently supports SQLite URLs only.")
    path = Path(settings.database_url[len(prefix):])
    if not path.is_absolute():
        path = Path.cwd() / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def _connect():
    conn = sqlite3.connect(_db_path())
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialize() -> None:
    with _connect() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS research_runs (
            id TEXT PRIMARY KEY, status TEXT NOT NULL, brief_json TEXT NOT NULL,
            created_at TEXT NOT NULL, note TEXT NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS source_documents (
            id TEXT PRIMARY KEY, run_id TEXT NOT NULL, subject TEXT NOT NULL,
            source_name TEXT NOT NULL, url TEXT, title TEXT, publisher TEXT,
            published_at TEXT, source_updated_at TEXT, retrieved_at TEXT NOT NULL,
            excerpt TEXT NOT NULL, content_hash TEXT,
            UNIQUE(run_id, source_name, url))""")
        conn.execute("""CREATE TABLE IF NOT EXISTS source_statuses (
            run_id TEXT NOT NULL, source_name TEXT NOT NULL, status TEXT NOT NULL,
            result_count INTEGER NOT NULL, error_message TEXT, updated_at TEXT NOT NULL,
            PRIMARY KEY(run_id, source_name))""")
        conn.execute("""CREATE TABLE IF NOT EXISTS research_reports (
            run_id TEXT PRIMARY KEY, report_markdown TEXT NOT NULL,
            created_at TEXT NOT NULL)""")


def create_run(brief: ResearchBriefCreate) -> ResearchRun:
    run = ResearchRun(id=str(uuid4()), status=RunStatus.collecting, brief=brief,
                      created_at=datetime.now(timezone.utc),
                      note="Research collection started.")
    with _connect() as conn:
        conn.execute("INSERT INTO research_runs VALUES (?, ?, ?, ?, ?)",
                     (run.id, run.status.value, brief.model_dump_json(), run.created_at.isoformat(), run.note))
    return run


def list_runs(limit: int = 50) -> list[ResearchRun]:
    with _connect() as conn:
        rows = conn.execute("SELECT * FROM research_runs ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    return [_row_to_run(row) for row in rows]


def get_run(run_id: str) -> ResearchRun | None:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM research_runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            return None
        documents = conn.execute(
            """SELECT * FROM source_documents WHERE run_id = ?
            ORDER BY subject, title, url""", (run_id,)
        ).fetchall()
        statuses = conn.execute(
            "SELECT * FROM source_statuses WHERE run_id = ?", (run_id,)
        ).fetchall()
        report_row = conn.execute(
            "SELECT report_markdown FROM research_reports WHERE run_id = ?", (run_id,)
        ).fetchone()
    run = _row_to_run(row)
    run.sources = [_row_to_document(document) for document in documents]
    for index, document in enumerate(run.sources, start=1):
        document.citation_id = f"E{index}"
    run.source_statuses = [_row_to_source_status(status) for status in statuses]
    run.report = report_row["report_markdown"] if report_row else None
    return run


def save_research_results(
    run_id: str,
    status: RunStatus,
    note: str,
    documents: list[SourceDocument],
    source_statuses: list[SourceStatus],
    report: str,
) -> None:
    with _connect() as conn:
        for document in documents:
            document.run_id = run_id
            if not document.id:
                document.id = str(uuid4())
            conn.execute(
                """INSERT OR IGNORE INTO source_documents
                (id, run_id, subject, source_name, url, title, publisher, published_at,
                 source_updated_at, retrieved_at, excerpt, content_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    document.id, run_id, document.subject, document.source_name, document.url,
                    document.title, document.publisher,
                    document.published_at.isoformat() if document.published_at else None,
                    document.source_updated_at.isoformat() if document.source_updated_at else None,
                    document.retrieved_at.isoformat(), document.excerpt, document.content_hash,
                ),
            )
        for source_status in source_statuses:
            conn.execute(
                """INSERT OR REPLACE INTO source_statuses
                (run_id, source_name, status, result_count, error_message, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    run_id, source_status.source_name, source_status.status,
                    source_status.result_count, source_status.error_message,
                    source_status.updated_at.isoformat(),
                ),
            )
        conn.execute(
            "INSERT OR REPLACE INTO research_reports VALUES (?, ?, ?)",
            (run_id, report, datetime.now(timezone.utc).isoformat()),
        )
        conn.execute(
            "UPDATE research_runs SET status = ?, note = ? WHERE id = ?",
            (status.value, note, run_id),
        )


def _row_to_run(row) -> ResearchRun:
    return ResearchRun(id=row["id"], status=row["status"], brief=json.loads(row["brief_json"]),
                       created_at=datetime.fromisoformat(row["created_at"]), note=row["note"])


def _row_to_document(row) -> SourceDocument:
    return SourceDocument(
        id=row["id"], run_id=row["run_id"], subject=row["subject"],
        source_name=row["source_name"], url=row["url"], title=row["title"],
        publisher=row["publisher"],
        published_at=datetime.fromisoformat(row["published_at"]) if row["published_at"] else None,
        source_updated_at=datetime.fromisoformat(row["source_updated_at"])
        if row["source_updated_at"] else None,
        retrieved_at=datetime.fromisoformat(row["retrieved_at"]),
        excerpt=row["excerpt"], content_hash=row["content_hash"],
    )


def _row_to_source_status(row) -> SourceStatus:
    return SourceStatus(
        source_name=row["source_name"], status=row["status"], result_count=row["result_count"],
        error_message=row["error_message"], updated_at=datetime.fromisoformat(row["updated_at"]),
    )
