# Product requirements

## Product goal

Help a researcher investigate ClickPost and its competitive market using public, dated evidence. A user defines the target company, competitors, geography, time window, and questions. The system should eventually collect source material, analyze it, and produce a traceable report.

## Intended users

- Market research or strategy analyst
- Product marketing or sales strategy team
- Founder or operator evaluating the logistics software market

## MVP inputs

- Target company (default: ClickPost)
- Competitor names (user supplied; optional in the first scaffold)
- Geography / market (for example, India)
- Time window (start and end dates, optional)
- Research goals and focus areas
- Source selection (current MVP: Agent Reach public web search and Wikipedia API; future: other permitted Agent Reach channels, Apify, uploaded documents)

## MVP report sections

1. Executive summary
2. Company and product profile
3. Competitor comparison
4. Industry trends
5. Customer needs and pain points
6. SWOT analysis
7. Strategic opportunities and recommended next steps
8. Evidence gaps and collection limitations
9. Sources, dates, and evidence excerpts

## Functional requirements

- FR-01: Create a research brief from user-provided scope.
- FR-02: Persist research runs and retrieve prior runs.
- FR-03: Collect documents from pluggable source adapters.
- FR-04: Preserve original source URL, title, publisher, published date, retrieval date, and excerpt.
- FR-05: Extract claims/themes and link each to one or more evidence records.
- FR-06: Compare competitors across configurable product, customer, geography, integrations, pricing, and positioning fields.
- FR-07: Generate a report with citations and explicit uncertainty.
- FR-08: Compare new runs with older runs and identify changes.
- FR-09: Show source failures and partial coverage in the UI.
- FR-10: Export a report (future: Markdown/PDF).

## Quality requirements

- Every material report claim should cite its supporting evidence.
- Keep facts, company claims, third-party reporting, and model inference distinguishable.
- Store dates and provenance so facts can be understood in context.
- Do not invent missing prices, customer outcomes, market sizes, or company history.
- Handle timeouts, source blocks, duplicates, and unavailable login-based channels visibly.
- Keep secrets out of source control and logs.
- Respect source terms, access controls, privacy obligations, and retention rules.

## Out of scope for the first release

- Private ClickPost systems, customer data, or operational shipment records
- Automatic outreach, account creation, posting, or other write actions
- Contact discovery/enrichment
- Fully autonomous strategic decisions
- Multi-tenant production security and billing

## Current MVP implementation

- Briefs are persisted in SQLite and can be retrieved with their source records and report.
- Agent Reach's public web search adapter and a Wikipedia public API adapter search up to eight requested companies and store linked excerpts, timestamps, and content hashes.
- The Agent Reach adapter calls only the public `web search` action; it does not log in, access optional channels, or fetch complete linked pages.
- The report cites every included excerpt by evidence ID, shows publication dates when supplied, and marks unsupported report sections as not assessed.
- Adapter failures and zero-result runs are retained in source status and shown to the user.

## Still required for a useful market-research release

- Full-page retrieval and corroborating sources beyond search-result snippets/Wikipedia.
- Evidence normalization and deduplication across sources, with explicit publication dates when providers expose them.
- Structured claim extraction and citation-coverage checks before any generated analysis.
- Validated product, customer, geography, integration, pricing, and positioning comparisons.
- Historical-run comparison and report export.
- Provider/source policy review; access must respect source terms, robots/access controls, privacy, and retention requirements.

## Acceptance criteria for a useful MVP

- A user can define a company and competitors and save the brief.
- At least one live public source adapter returns linked evidence with retrieval and source-update dates where available.
- A generated report links important findings to evidence records.
- The user can reopen an older run and see its creation date and scope.
- Failed or unavailable sources are disclosed rather than silently omitted.
