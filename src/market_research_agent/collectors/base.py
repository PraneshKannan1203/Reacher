from typing import Protocol
from dataclasses import dataclass
from market_research_agent.schemas import ResearchBriefCreate, SourceDocument


@dataclass
class CollectionResult:
    documents: list[SourceDocument]
    errors: list[str]


class Collector(Protocol):
    name: str

    def collect(self, brief: ResearchBriefCreate) -> CollectionResult:
        """Return normalized documents and any collection errors."""
        ...
