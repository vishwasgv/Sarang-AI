# Sarang AI — Enterprise Knowledge & Operations Agent

**Static showcase (screenshots + measured results): https://vishwasgv.github.io/Sarang-AI/**

A RAG + tool-calling agent that answers business questions from **documents** (policies, terms) and **structured records** (inventory, purchases, sales), and shows exactly which evidence each answer used.

> All business data and documents in this repo are **synthetic demonstration data**.
> Sarang AI is a standalone portfolio project. It is not part of the Sarang product.

## What it does
- Upload PDF / Markdown / TXT → extract → chunk → embed (384-dim) → store in PostgreSQL + pgvector.
- Ask a question. A rule-based router decides whether it needs **documents**, **database tools**, **both**, or **neither**.
- A bounded agent (max 4 tool calls) calls typed tools, then writes an answer.
- Citations are `[C<chunk id>]` labels that the **server validates** against the chunks actually retrieved. Unknown labels are rejected and reported.
- Every request is logged (timings, tool names, success). Evaluation is reproducible from a JSON dataset.

## Architecture
```
Browser (Next.js) ──► FastAPI ──► Router (rules)
                                   ├─ docs ──► Retrieval (pgvector cosine) ─┐
                                   ├─ data ──► Typed tools (SQLAlchemy)     ├─► Agent loop ─► LLM adapter ─► answer
                                   └─ none ─────────────────────────────────┘        │
                                                                   Citation validation ◄┘ ──► response + request_events
```
Modular monolith: `backend/app/{api,core,database,models,services/{ingestion,embeddings,retrieval,rag,agents,tools,llm,evaluation}}`.

| Piece | Role |
|---|---|
| Router | Chooses which evidence is needed. Plain rules, no LLM. |
| Retrieval | Embeds the query, cosine search over indexed chunks, optional document/access-tag filters. |
| Tools | `get_product_inventory`, `get_purchase_history`, `get_sales_history`, `calculate_inventory_value`, `calculate_sales_total`, `identify_inventory_discrepancy`. Typed args, parameterized queries, `Decimal` money. **No SQL is exposed to the model.** |
| Agent | Bounded loop: offer tools → run validated calls → answer. |
| LLM adapter | OpenAI-compatible (default: local Ollama) or Anthropic. Business logic never imports a provider. |

## Stack
Python 3.13, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 16 + pgvector 0.8, sentence-transformers `all-MiniLM-L6-v2` (384 dims, max 256 word-pieces), Next.js 14 + TypeScript + Tailwind, pytest. Default LLM: Ollama `qwen2.5:3b` (free, local).

**Frameworks:** the default agent is a small custom loop (easier to bound and test with small local models). A second implementation uses **LangChain 1.x `create_agent` (LangGraph)** with the same tools, selectable as `mode=langchain`, so the two can be compared on the same evaluation (below). See `ARCHITECTURE_DECISIONS.md`.

## Database schema
`documents`(hash unique, status, error, access_tag, raw bytes) → `chunks`(document_id FK ON DELETE CASCADE, position, page, content, `embedding vector(384)`, HNSW cosine index m=16, ef_construction=64) · `suppliers`, `customers`, `products`(unit_cost NUMERIC(14,2)), `inventory`(opening/current qty), `purchases`, `sales` · `request_events`.

Business rules: inventory value = current qty × unit cost · expected qty = opening + purchased − sold · discrepancy = recorded − expected.

## Job-description coverage (Software Engineer – AI)
| JD requirement | Where it is in this project | Status |
|---|---|---|
| Python | Entire backend | Built |
| RAG, embeddings, vector DB, semantic search over structured + unstructured data | `services/{ingestion,embeddings,retrieval,rag}`, pgvector HNSW; combined documents + database questions | Built, tested |
| AI agents: planning, memory, tool use, execution loops | `services/agents`: route/plan, 3-turn memory, 7 typed tools, bounded loop (max 4), citation repair turn | Built, tested (single agent, plus a LangChain 1.x / LangGraph agent) |
| Multi-agent / agentic workflow coordinating retrieval, reasoning, action | Two modes. **Single** (default): one tool-using agent. **Multi** (UI checkbox / `mode=multi`): a rule-based planner, a Document-analyst LLM agent (search tool only), a Data-analyst LLM agent (database tools only), a tool-less Writer LLM agent, and a deterministic verifier. Each agent has its own prompt and tool set (`backend/app/services/agents/multi.py`, tested). | Yes, measured against single mode below |
| Full-stack (APIs, data services, UI) | FastAPI + Postgres + Next.js (4 pages) | Built |
| Governance, reliability, observability | API key, validated tools, honest failures (502/503), `request_events`, JSON logs, numeric verifier, citation validation, evaluation suite | Built; shared API key only (no per-user RBAC) |
| Cloud (AWS preferred) | `deploy/aws/DEPLOYMENT.md` + `template.yaml` (CloudFormation, cfn-lint clean), Dockerfiles, compose, CI | **Designed and linted; never deployed** (free-hosting analysis: `deploy/FREE_HOSTING.md`) |
| PyTorch / TensorFlow (training and serving) | Embedding inference on PyTorch, **plus a model I trained**: a PyTorch MLP router over MiniLM embeddings (`backend/app/ml`, `python -m app.ml.train_router`), served via `ROUTER=learned`. Trained on 288 synthetic template questions; evaluated on 34 hand-written unseen paraphrases + the 22 eval questions. Small scale, not a production model. | Built, measured |
| React / Streamlit / FastAPI | Next.js (React) + FastAPI | Built |
| Retail / finance / operations domain | Inventory, purchases, sales, valuation, reconciliation (synthetic data) | Built |

## Setup (this is how it was actually run)
Prerequisites: Python 3.13, Node 22, PostgreSQL with pgvector, Ollama.
```powershell
python -m venv .venv ; .\.venv\Scripts\pip install -r backend\requirements.txt
copy .env.example .env                       # set API_KEY, DATABASE_URL, LLM_*
cd backend ; ..\.venv\Scripts\python -m alembic upgrade head
..\.venv\Scripts\python -m app.database.seed                      # demo data
# dev database on this machine: .\start_dev_db.ps1 (user-space Postgres on :5433)
ollama pull qwen2.5:3b
..\.venv\Scripts\python -m uvicorn app.api.main:app --port 8000
cd ..\frontend ; copy .env.local.example .env.local ; npm install ; npm run dev
```
Docker: `docker compose up --build` (built, started and smoke-tested on every push by the `docker` job in GitHub Actions; not run on the dev laptop).
Use Claude instead of Ollama: `LLM_PROVIDER=anthropic`, `LLM_MODEL=<claude model id>`, `ANTHROPIC_API_KEY=...` (adapter unit-tested only; **not run live**).

## API
`GET /health` · `GET/POST /documents` · `POST /documents/{id}/reindex` · `DELETE /documents/{id}` · `POST /ask` · `GET /observability/events` · `GET /evaluation/latest`. All except `/health` need the `x-api-key` header.

## Security
Env-based secrets · API key on endpoints · upload type + size limits · hash-based dedupe · parameterized access only · Pydantic-validated tool args · retrieved text treated as untrusted in the prompt · tool-call cap · honest errors (502 when the LLM is down, never a fabricated answer). **Limits:** the API key is shared, not per-user auth; `access_tag` filtering exists in retrieval but is not wired to users.

## Testing and evaluation
```powershell
cd backend ; ..\.venv\Scripts\python -m pytest -q                       # needs Postgres+pgvector on TEST_DATABASE_URL
..\.venv\Scripts\python -m app.services.evaluation.runner --mode all   # needs Ollama for agent metrics
```
Unit tests use a scripted fake in place of the model, so they verify plumbing, **not model quality**. Live-model behaviour is covered only by the evaluation run.

## Measured results (real runs, local `qwen2.5:3b` on a CPU laptop)
Report files are in `evaluation/reports/`; the Evaluation page renders the latest. Dataset: 22 cases (10 document, 7 data, 2 combined, 2 insufficient-evidence, 1 no-tool) over 4 synthetic documents.

| Metric | First run | Final run | What changed between them |
|---|---|---|---|
| Retrieval Recall@3 / MRR (12 cases) | 1.00 / 1.00 | 1.00 / 1.00 | Nothing; corpus is tiny, so this is an easy test |
| Tool selection correct | 86% | **100%** | Router no longer treats "stock/minimum" alone as a data question; clearer tool descriptions |
| Unnecessary tool-call rate | 18% | **4.5%** (1 case) | Same, plus duplicate-call guard |
| Tool execution success | 86% (counted a deliberate missing-SKU test as failure) | **100%** | Metric fixed to exclude the intentional-error case |
| Citation validity (no unresolvable labels) | 100% | **100%** | — |
| Cited when documents were used | not measured | **92%** | Citation repair turn |
| Answers with a number not in the evidence | not measured | **0%** | Numeric verifier (reports, never hides) |
| Content check (string heuristic, not quality) | not measured | 94% (17/18) | — |
| Mean answer latency | 18.8 s | 15.9 s (combined questions 40–100 s) | — |

**Still failing:** case C02 (CAB-300 reorder) wandered into a valuation instead of concluding "reorder 95". Combined questions are the model's weak spot and the slowest. Citation checks prove a cited chunk exists and was retrieved; a lexical "weak match" flag catches some irrelevant citations but is a heuristic, not a proof of support.

### Single vs multi-agent vs LangChain (same 22 cases, same model, one run each, so differences of one case are noise)
| Metric | Single (custom loop) | Multi-agent | LangChain agent |
|---|---|---|---|
| Tool selection correct | 100% | 100% | 100% |
| Unnecessary tool-call rate | 4.5% | 4.5% | 0% |
| Citation validity | 100% | 100% | 100% |
| Cited when documents used | 92% | 92% | 92% |
| Content check (heuristic) | 94% | **100%** | 94% |
| Answers with a number not in the evidence | 0% | 0% | 0% |
| Mean latency | 15.9 s | 29.9 s | **11.0 s** |

The LangChain agent is the fastest. A first run (without my evidence-completeness check) searched the documents on C02, never queried the database and answered "cannot determine" (tool selection 95%). After adding the same bounded check it queries the database, but the 3B model still stops before finishing the reorder arithmetic, so C02 still fails the content check. Only the multi-agent mode answers C02.

Multi-agent answers the combined reorder case that single mode missed, for roughly twice the latency and model calls. While developing it the evaluation exposed two prompt defects (the Writer copied my placeholder label and then my example label, producing invalid citations that the server-side validation correctly rejected); both were fixed and re-measured.

### Learned router (PyTorch) vs rule router
Trained once (seed 0) on 288 synthetic template questions, validated on 51 more (validation accuracy 100%, which only shows the templates are easy). The honest test is questions it never saw:

| Held-out set | Learned MLP (5 seeds, mean ± std, range) | Rule router |
|---|---|---|
| 34 hand-written paraphrases | **94.1% ± 1.9** (91.2–97.1%) | 82.4% |
| 22 evaluation questions | 88.2% ± 4.6 (81.8–95.5%) | **100%** (rules were tuned on these, so this favours them) |

Each seed retrains from scratch (`python -m app.ml.train_router --seeds`). The shipped weights are seed 0, which happens to be the best paraphrase score (97.1%); quote the mean, not that number. The learned router is opt-in (`ROUTER=learned`); the rules stay the default because they are deterministic and perfect on the evaluation questions. Caveats: tiny training set, synthetic templates, one seed, and the paraphrase set was written by me.

### Test suite
85 pytest tests (including 3 live-model tests; multi-agent, LangChain and learned-router tests included): chunking, parsing (including a hand-built 2-page PDF to verify real page numbers), embedding dimension, pgvector retrieval, citation integrity, typed tools and `Decimal` money, router/agent behaviour, numeric verifier, API validation and auth, SQL-injection and malformed-input cases, 8-way concurrent upload race, 64 parallel tool reads, and 2 **live-model** tests (combined reorder scenario; prompt injection inside a document). Everything else uses a scripted fake in place of the model, which checks plumbing, not model quality.

### Manual end-to-end and UX testing (browser)
Driven through the real UI against the real API, database and model: upload list, failed-document display, combined and data questions, loading state, observability and evaluation pages, keyboard focus, phone-width layout (3 pages), and API-down behaviour. Bugs this found and fixed are listed in `INTERVIEW_GUIDE.md`.



## Known limitations
- Tiny corpus (4 short documents): retrieval scores are easy to saturate and do not predict large-corpus behaviour.
- A 3B CPU model is slow (tens of seconds per answer) and is a weak tool caller; the server compensates with routing, a citation repair turn and validation, not by trusting the model.
- Chunking is word-window based, not token-exact. Scanned PDFs (no text layer) are rejected; no OCR.
- Single shared API key, no per-user auth/RBAC. Multi-agent coordination is a fixed pipeline chosen by rules, not agents negotiating. Nothing is deployed to AWS; `deploy/aws/template.yaml` passes cfn-lint but was never created in an account.
- Answer *quality* is only spot-checked by heuristics; it needs human review.
