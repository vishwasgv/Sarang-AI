# Interview Guide

## 60-second pitch
Sarang AI answers business questions by combining unstructured knowledge (policy documents via RAG on pgvector) with structured records (typed, parameterized database tools), using a bounded agent. It shows its evidence: validated citations for documents and raw tool outputs for numbers. It is evaluated with a reproducible dataset and logs every request.

## Component responsibilities
Router (rules) → which evidence · Retrieval → scored chunks · Tools → exact numbers · Agent → bounded orchestration · LLM adapter → provider isolation · RAG/citation module → grounding checks · Evaluation runner → metrics · request_events → observability.

## Key decisions and trade-offs
See `ARCHITECTURE_DECISIONS.md`. The two I would lead with: (1) numbers come from tools, never from the model or from documents; (2) citations are validated server-side against retrieved chunks.

## Likely questions
**Why not let the LLM write SQL?** Unbounded access, injection through prompt, unvalidatable output. Fixed tools give predictable queries and testable results.

**How do you stop hallucinated citations?** The model can only cite `[C<id>]` labels; the server resolves them against this request's retrieved chunks and rejects the rest. It does not prove the chunk supports the claim.

**How do you handle prompt injection in documents?** The system prompt marks excerpts as untrusted and says to ignore instructions inside them; the model has no write tools and no SQL, so the blast radius is limited to a wrong answer. This is mitigation, not a guarantee, and I did not build an adversarial injection test suite.

**What do your retrieval numbers mean?** Recall@K and MRR on a 12-case set over a 4-document corpus. They show the pipeline works end to end; they do not show performance at scale. Read the real numbers from `evaluation/reports/`.

**LangChain / LlamaIndex?** I built the default loop myself for control and testability with small local models, then implemented the same agent on LangChain 1.x (`create_agent`, runs on LangGraph) and measured both on the same 22 cases. LangChain was faster (11.0 s vs 15.9 s mean) but initially missed the combined reorder case because it never queried the database; I added the same bounded completeness check, after which it queries the database but the 3B model still doesn't finish the arithmetic. The honest trade-off: the framework gives less control over bounds and failure handling, my loop gives up the ecosystem.

**Does the agent have memory?** Short-term only: the UI sends the last 3 question/answer pairs and the agent prepends them (truncated). There is no long-term or cross-session memory, and facts from earlier turns are not re-verified against tools.

**What fails?** A 3B local model sometimes picks a different (but still valid) tool, omits citations (hence the repair turn) and is slow (tens of seconds). Each is visible in the evaluation report.

**How would you scale it?** Async ingestion, hybrid retrieval + rerank, per-user RBAC, a stronger hosted model, tracing, and a bigger human-graded eval set.

**What did you not verify?** The Anthropic adapter is unit-tested for message translation but was never run against Claude (no API credit; Claude Pro has no API access). The AWS template lints clean but was never created in an account (the account was closed). Docker compose and the CI workflow do run, in GitHub Actions on every push.

**Is it multi-agent?** Yes, as an option: a rule-based planner, a Document analyst (search tool only), a Data analyst (database tools only), a tool-less Writer, and a deterministic verifier. It fixed the one combined case the single agent missed, at about twice the latency (29.9 s vs 15.9 s mean). It is a fixed pipeline, not agents negotiating, and one run per mode means a one-case difference is noise.

**Did you train a model?** One small one: a PyTorch MLP over MiniLM embeddings that routes a question to documents, data, both or neither. Trained on 288 synthetic template questions; on 34 unseen paraphrases I wrote it scores 94% (mean over 5 seeds, range 91-97%; the shipped seed is the best one) against 82% for my rule router, but on the 22 eval questions it scores 88% against 100% (the rules were tuned on those). It is opt-in. I would not call it a production model: synthetic data, tiny scale. I did not fine-tune the embedding model because retrieval is already at 1.0 on a 4-document corpus, so there is nothing real to improve.

**Why a 3B local model?** No paid API available, and it forced honest engineering: small models fail visibly (extra tool calls, missing citations), which is why the verifier, citation repair, dedupe and completeness check exist. The adapter is provider-agnostic; a stronger model is a config change.

**What would you do next with a month?** A larger human-graded evaluation set and a stronger hosted model, hybrid retrieval with a reranker, per-user RBAC and audit trail, async ingestion workers, tracing, and a real AWS deployment (ECS + RDS + Bedrock) from the existing template.

**What was your hardest bug?** Auth silently disabled: the API found no `.env` from its working directory, an empty key meant "no auth", and every request returned 200. Found by calling it without a key. Fixed with an absolute path and fail-closed auth (503 if unset), plus a test.

**What would a reviewer criticise?** The corpus is 4 short documents, so retrieval metrics are easy; the content check is a string heuristic, not human grading; the citation support check is lexical; single shared API key; one run per mode. All of this is in the README.

## Demo script
0. Before the interview: start Postgres (`start_dev_db.ps1`), API and UI, and ask one question first to warm the model (cold start is ~13 s; combined questions take 40-125 s on CPU, so narrate while it runs). Have the showcase site as a fallback: https://vishwasgv.github.io/Sarang-AI/
1. Knowledge Base: show the 4 indexed documents. 2. Ask "Based on the inventory policy document, is WID-100 below the minimum stock level and how many units must be reordered?" and expand the document and tool evidence (30 units, minimum 40, 120 − 30 = 90). 3. Ask for PAD-400's discrepancy (−30 units, −33.00). 4. Ask something with no evidence and show the refusal. 5. Observability page: the logged requests. 6. Evaluation page: per-case results. 7. Switch the mode selector to Multi-agent and re-ask the reorder question: show the three agents and their separate tool lists.

## Bugs found by testing (good stories to tell)
- **Auth silently disabled:** the API read `.env` relative to its working directory, found nothing, and an empty key meant "no auth". Found by curl-ing without a key (got 200). Fixed: absolute `.env` path and **fail-closed** auth (503 if no key configured).
- **Adapter crashed on real tool calls:** my dataclass `ToolCall` was put straight into the request JSON. Mocked tests could not see it; the first live run did.
- **Router misrouted policy questions to database tools** ("stock", "minimum" keywords). Found by per-case evaluation results; fixed and re-measured (tool selection 86% → 100%).
- **Agent answered without checking the database** ("CAB-300 needs reordering") — fixed with a bounded evidence-completeness nudge.
- **Misattributed citation:** an answer cited a sales-guidelines chunk for "the calculation". Existence-only validation was not enough; added a lexical support flag (heuristic, disclosed).
- **NUL byte in a SKU caused a database error (HTTP 500):** fixed with a strict SKU pattern.
- **Duplicate-upload race** handled via unique-constraint catch; verified with 8 simultaneous uploads (1 accepted, 7 rejected).
- **N+1 query** in the document list; **UI showed "No documents yet" during an outage** — now a distinct error state with Retry.
- A placeholder `.env.local` was committed by mistake (no real secret) and removed.

## Honest scope notes
Multi-agent mode is a fixed pipeline chosen by a rule-based planner (three LLM agents with separate prompts and tool sets plus a deterministic verifier), not agents negotiating. AWS: a CloudFormation template that passes cfn-lint but has never been created in an account. PyTorch: embedding inference, plus one small model I trained (a 384→64→4 MLP router, opt-in via ROUTER=learned; 94% mean over 5 seeds vs 82% for the rules on 34 unseen paraphrases, but a tiny synthetic training set). LangChain: a second agent implementation (`mode=langchain`, LangChain 1.x create_agent on LangGraph) was measured against my custom loop: faster, and with the same completeness check it uses the right tools, but the 3B model still fails the combined reorder arithmetic. Docker compose and the template lint run in GitHub Actions (all four CI jobs green); Docker was not run on the development laptop.
