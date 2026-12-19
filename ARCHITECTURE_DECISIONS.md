# Architecture Decisions

## Why PostgreSQL + pgvector
Documents, chunks, business records and request logs all live in one transactional store: one backup, one migration tool, foreign keys and `ON DELETE CASCADE` keep chunks consistent with documents, and metadata filters are ordinary SQL `WHERE` clauses. A dedicated vector database would add a second system to keep in sync. Trade-off: pgvector is not the right tool at hundreds of millions of vectors. Index: HNSW, `vector_cosine_ops`, m=16, ef_construction=64 (library defaults; not tuned, because the corpus is tiny).

## Why `all-MiniLM-L6-v2`
Small (~90 MB), CPU-friendly, 384 dimensions, free, and the same model is used for indexing and querying. It truncates input at 256 word-pieces, so chunks are capped at 150 words (≈200 word-pieces) to avoid silent truncation. Trade-off: weaker than larger embedding models on nuanced queries; not benchmarked here beyond the small evaluation set.

## Why retrieval and the agent are separate
Retrieval (`services/retrieval`) is a pure function of (query, filters) → scored chunks, testable without any LLM, and measured by Recall@K / MRR on its own. The agent decides *whether* to retrieve and which tools to call. Keeping them apart means a retrieval regression and a tool-selection regression show up as different failing metrics.

## Why a controlled single agent, and why not LangChain
One agent with six typed tools and one search tool covers every scenario in scope; multiple agents would add coordination cost without a task that needs it. The loop is ~40 lines: route → offer tools → run validated calls (max 4) → answer. I replaced LangChain with this custom loop because small local models are unreliable tool callers and I needed explicit control over the cap, the tools offered per route, argument validation and the citation repair turn. This is a deviation from the original brief. A LangChain 1.x (`create_agent`/LangGraph) implementation was added later with the same tools and evaluated on the same 22 cases: 11.0 s mean latency versus 15.9 s, but it initially skipped the database on the combined reorder case; with the same completeness check it uses the right tools yet the 3B model still fails that case's arithmetic. The custom loop stays the default. A PyTorch MLP router (`app/ml`) was also trained and is opt-in.

Multi-agent mode was added afterwards as an option (`mode=multi`): planner → Document analyst → Data analyst → Writer → verifier, each LLM agent with its own prompt and tool set. Measured on the same 22 cases it fixed the one combined case single mode missed, at about 2x latency, so single stays the default.

## Why arbitrary SQL is prohibited
A model-written query can leak or modify anything the DB user can reach and cannot be validated cheaply. Each tool has a fixed query shape, a Pydantic argument model and returns typed JSON. Money uses `NUMERIC(14,2)`/`Decimal`, never floats.

## How citations are validated
The prompt labels each retrieved chunk `[C<chunk_id>]`. After generation the server extracts every `[C<n>]` label and resolves it against the chunk IDs actually retrieved in this request. Resolved labels become citations (document name, page only if the PDF provides one, real excerpt, real cosine similarity). Unresolvable labels are reported as `invalid_citation_labels` and never shown as sources. If the model cites nothing, one repair turn asks it to cite from the real labels; if it still cites nothing, the UI shows the retrieved chunks as "context the model did not cite". Limitation: validation proves a cited chunk exists and was retrieved, **not** that it supports the sentence it is attached to.

## How metrics are calculated
- Recall@K: fraction of cases where a chunk containing the expected anchor text from the expected document is in the top K. (A hit-rate; not precision.)
- MRR: mean of 1/rank of the first such chunk, 0 if absent.
- Tool selection correct: expected tool names ⊆ tools called (or no tools called when none expected).
- Unnecessary tool-call rate: fraction of cases that called any tool outside the expected set.
- Tool success: successful tool runs / tool runs. Citation validity: no unresolved labels.
- Content checks are string heuristics, labelled as such in the report; they are **not** answer-quality scores.
Expected chunks are matched by anchor text, not chunk ID, because IDs change on every ingest.

## What would change for production scale
Async ingestion workers and object storage for raw files; per-user auth with RBAC wired to `access_tag`; hybrid (BM25 + vector) retrieval and a reranker; token-exact chunking; streaming responses; a larger or hosted model with structured outputs; tracing (OpenTelemetry) instead of the lightweight events table; larger evaluation sets with human-graded answers; load testing; deployment on managed Postgres and containers (AWS RDS + ECS would be the natural mapping — not built here).
