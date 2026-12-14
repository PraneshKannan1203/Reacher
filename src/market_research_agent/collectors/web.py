"""Public Wikipedia search adapter for the local MVP."""
import hashlib
import json
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from market_research_agent.collectors.base import CollectionResult
from market_research_agent.schemas import ResearchBriefCreate, SourceDocument


class WebCollector:
    name = "wikipedia"
    endpoint = "https://en.wikipedia.org/w/api.php"
    timeout_seconds = 8
    max_subjects = 8
    max_excerpt_length = 4000

    def collect(self, brief: ResearchBriefCreate) -> CollectionResult:
        subjects = list(dict.fromkeys([brief.company, *brief.competitors]))
        errors: list[str] = []
        if len(subjects) > self.max_subjects:
            subjects = subjects[:self.max_subjects]
            errors.append(f"Collection is limited to {self.max_subjects} companies per run.")

        documents: list[SourceDocument] = []
        seen_urls: set[str] = set()
        for subject in subjects:
            try:
                document = self._fetch_subject(subject)
            except (HTTPError, URLError, TimeoutError, OSError, ValueError) as error:
                errors.append(f"{subject}: Wikipedia request failed ({type(error).__name__}).")
                continue
            if document is not None and document.url not in seen_urls:
                documents.append(document)
                seen_urls.add(document.url)
        return CollectionResult(documents=documents, errors=errors)

    def _fetch_subject(self, subject: str) -> SourceDocument | None:
        params = urlencode({
            "action": "query",
            "generator": "search",
            "gsrsearch": subject,
            "gsrnamespace": "0",
            "gsrlimit": "1",
            "prop": "extracts|info|revisions",
            "exintro": "1",
            "explaintext": "1",
            "inprop": "url",
            "rvprop": "timestamp",
            "rvlimit": "1",
            "format": "json",
            "formatversion": "2",
            "utf8": "1",
        })
        request = Request(
            f"{self.endpoint}?{params}",
            headers={"User-Agent": "AgentReachMarketResearch/0.1 (public-source research tool)"},
        )
        with urlopen(request, timeout=self.timeout_seconds) as response:
            payload = json.loads(response.read().decode("utf-8"))

        pages = payload.get("query", {}).get("pages", [])
        if not pages:
            return None
        page = pages[0]
        excerpt = " ".join(page.get("extract", "").split())[:self.max_excerpt_length]
        if not excerpt:
            return None

        revision = (page.get("revisions") or [{}])[0].get("timestamp")
        updated_at = datetime.fromisoformat(revision.replace("Z", "+00:00")) if revision else None
        url = page.get("canonicalurl") or page.get("fullurl")
        retrieved_at = datetime.now(timezone.utc)
        content_hash = hashlib.sha256(excerpt.encode("utf-8")).hexdigest()
        return SourceDocument(
            id="",
            run_id="",
            subject=subject,
            source_name=self.name,
            url=url,
            title=page.get("title"),
            publisher="Wikipedia",
            source_updated_at=updated_at,
            retrieved_at=retrieved_at,
            excerpt=excerpt,
            content_hash=content_hash,
        )
