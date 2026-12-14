"""Read-only public web search adapter for the Agent Reach CLI."""
import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from market_research_agent.collectors.base import CollectionResult
from market_research_agent.config import settings
from market_research_agent.schemas import ResearchBriefCreate, SourceDocument


class AgentReachCollector:
    name = "agent_reach"
    timeout_seconds = 20
    process_timeout_seconds = 25
    max_subjects = 8
    max_results_per_subject = 3
    max_excerpt_length = 4000

    def available(self) -> bool:
        return settings.agent_reach_enabled

    def _executable(self) -> str:
        configured = settings.agent_reach_command
        resolved = shutil.which(configured)
        if resolved:
            return resolved
        if os.name == "nt" and configured == "agent-reach":
            uv_tool_command = Path.home() / ".local" / "bin" / "agent-reach.exe"
            if uv_tool_command.is_file():
                return str(uv_tool_command)
        return configured

    def collect(self, brief: ResearchBriefCreate) -> CollectionResult:
        if not self.available():
            return CollectionResult(documents=[], errors=["Agent Reach collection is disabled."])

        subjects = list(dict.fromkeys([brief.company, *brief.competitors]))
        errors: list[str] = []
        if len(subjects) > self.max_subjects:
            subjects = subjects[:self.max_subjects]
            errors.append(f"Agent Reach search is limited to {self.max_subjects} companies per run.")

        documents: list[SourceDocument] = []
        seen_urls: set[str] = set()
        for subject in subjects:
            query = self._query(subject, brief)
            try:
                payload = self._run_search(query)
            except (OSError, subprocess.TimeoutExpired, ValueError) as error:
                errors.append(
                    f"{subject}: Agent Reach search failed ({type(error).__name__}: "
                    f"{str(error)[:200]})."
                )
                continue
            if not payload.get("ok"):
                cli_error = payload.get("error") or {}
                code = cli_error.get("code", "UNKNOWN")
                message = cli_error.get("message", "The CLI reported an error.")
                errors.append(f"{subject}: Agent Reach {code}: {message}")
                continue

            for item in payload.get("items", [])[:self.max_results_per_subject]:
                document = self._document(subject, item)
                if document is None:
                    continue
                if document.url in seen_urls:
                    continue
                documents.append(document)
                seen_urls.add(document.url)
        return CollectionResult(documents=documents, errors=errors)

    @staticmethod
    def _query(subject: str, brief: ResearchBriefCreate) -> str:
        context = " ".join(
            [
                brief.geography,
                brief.time_period or "",
                "logistics shipping delivery ecommerce software",
            ]
            + brief.research_questions[:3]
        )
        return f'"{subject}" {context}'[:600]

    def _run_search(self, query: str) -> dict:
        completed = subprocess.run(
            [
                self._executable(), "web", "search", query,
                "--limit", str(self.max_results_per_subject),
                "--timeout", str(self.timeout_seconds),
            ],
            capture_output=True,
            check=False,
            text=True,
            timeout=self.process_timeout_seconds,
        )
        try:
            payload = json.loads(completed.stdout)
        except json.JSONDecodeError as error:
            raise ValueError("Agent Reach returned invalid JSON.") from error
        if not isinstance(payload, dict):
            raise ValueError("Agent Reach returned an invalid response.")
        if not isinstance(payload.get("items"), list):
            raise ValueError("Agent Reach response is missing its results list.")
        if completed.returncode != 0 and payload.get("ok"):
            raise ValueError(f"Agent Reach exited with status {completed.returncode}.")
        return payload

    def _document(self, subject: str, item: dict) -> SourceDocument | None:
        if not isinstance(item, dict):
            return None
        url = item.get("url")
        parsed_url = urlsplit(url) if isinstance(url, str) else None
        if parsed_url is None or parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
            return None

        excerpt = " ".join(str(item.get("text") or "").split())[:self.max_excerpt_length]
        if not excerpt:
            return None
        published_at = self._parse_published_at(item.get("published_at"))
        retrieved_at = datetime.now(timezone.utc)
        return SourceDocument(
            id="",
            run_id="",
            subject=subject,
            source_name=self.name,
            url=url,
            title=item.get("title"),
            publisher=item.get("author") or "Agent Reach web search",
            published_at=published_at,
            retrieved_at=retrieved_at,
            excerpt=excerpt,
            content_hash=hashlib.sha256(excerpt.encode("utf-8")).hexdigest(),
        )

    @staticmethod
    def _parse_published_at(value: object) -> datetime | None:
        if not isinstance(value, str) or not value:
            return None
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
