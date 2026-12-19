# Can Sarang AI run on free hosting?

Short answer: **not as a full live app on free tiers**, but a split deployment can work for a demo. Free-tier terms change often; the figures below come from web searches on 2026-12-19 and several sources conflicted, so confirm them on each provider's pricing page before relying on them.

## What the app needs
| Component | Requirement |
|---|---|
| Embedding model (MiniLM + PyTorch) | roughly 1 GB RAM once loaded |
| PostgreSQL with pgvector | any host that supports the `vector` extension |
| LLM | the local default (`qwen2.5:3b`, ~2.5 GB model, slow on CPU); or any OpenAI-compatible API |
| Frontend | Next.js, light |

## Findings
- **Render free web service:** 512 MB RAM according to its latest compute-plans page (older pages say 256 MB), sleeps after 15 minutes idle, ephemeral disk. The embedding model plus the API is unlikely to fit in 512 MB.
- **Render free Postgres:** 1 GB, but expires after a short period (sources say 30 or 90 days).
- **Groq free API (OpenAI-compatible):** could replace the local model, since the adapter already speaks the OpenAI protocol (`LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`). Sources disagree on whether the Llama 3.1 8B free tier still exists in late 2026, and it requires an account with a key.
- **Not verified:** Hugging Face Spaces free CPU (documented as 16 GB RAM, Docker supported), and Neon/Supabase free Postgres with pgvector. These are the likeliest pieces of a free demo but I did not confirm current limits.

## A plausible free demo layout (untested)
1. Backend Docker image on a free host with enough RAM for the embedding model (Hugging Face Spaces is the candidate).
2. Free Postgres with pgvector (Neon or Supabase).
3. `LLM_PROVIDER=openai_compatible` pointed at a free OpenAI-compatible API.
4. Frontend on any static/Node free host with `NEXT_PUBLIC_API_URL` set to the backend.

Each step needs an account that only the owner can create, and the API key must be set as a platform secret, never committed. Expect cold starts and rate limits.

## What is deployed today
A static showcase (screenshots and measured results) on GitHub Pages: https://vishwasgv.github.io/Sarang-AI/
