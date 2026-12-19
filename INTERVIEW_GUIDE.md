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

**What do your retrieval numbers mean?** Recall@K and MRR on a 12-case set over a 5-document corpus. They show the pipeline works end to end; they do not show performance at scale. Read the real numbers from `evaluation/reports/`.

**Why did you drop LangChain?** Control and testability with small local models. I can name the trade-off: I give up LangChain's ecosystem (memory, callbacks, integrations) and own the loop.

**Does the agent have memory?** Short-term only: the UI sends the last 3 question/answer pairs and the agent prepends them (truncated). There is no long-term or cross-session memory, and facts from earlier turns are not re-verified against tools.

**What fails?** A 3B local model sometimes picks a different (but still valid) tool, omits citations (hence the repair turn) and is slow (tens of seconds). Each is visible in the evaluation report.

**How would you scale it?** Async ingestion, hybrid retrieval + rerank, per-user RBAC, a stronger hosted model, tracing, and a bigger human-graded eval set.

**What did you not verify?** Docker compose and the GitHub Actions workflow were written but not executed on my machine; the Anthropic adapter is unit-tested for message translation but was not run against Claude (no API credit).

## Demo script
1. Knowledge Base: show 5 indexed documents. 2. Ask "Based on the inventory policy document, is WID-100 below the minimum stock level and how many units must be reordered?" and expand the document and tool evidence (30 units, minimum 40, 120 − 30 = 90). 3. Ask for PAD-400's discrepancy (−30 units, −33.00). 4. Ask something with no evidence and show the refusal. 5. Observability page: the logged requests. 6. Evaluation page: per-case results.
