# AWS deployment design (not deployed)

This is a design document. **Nothing here was deployed or tested on AWS**; it maps the existing, tested components to managed services.

| Component (as built) | AWS target | Notes |
|---|---|---|
| PostgreSQL + pgvector | Amazon RDS / Aurora PostgreSQL | pgvector is supported as an extension; run the Alembic migrations on deploy. |
| FastAPI backend container | ECS on Fargate behind an ALB | Image from `backend/Dockerfile`; health check `GET /health`. |
| Next.js frontend | ECS on Fargate (or Amplify) | Image from `frontend/Dockerfile`; set `NEXT_PUBLIC_API_URL` at build time. |
| Uploaded originals | Amazon S3 | Today raw bytes live in `documents.raw`; S3 + a key column scales better. |
| LLM (`LLM_PROVIDER`) | Amazon Bedrock (Claude) via the adapter | A Bedrock backend would be a third adapter class; the agent code does not change. |
| Secrets (`API_KEY`, DB URL) | AWS Secrets Manager | Injected as ECS task secrets; never baked into images. |
| Auth | Amazon Cognito (JWT) replacing the shared API key | Map Cognito groups to `documents.access_tag` filtering (already supported in retrieval). |
| Logs / request events | CloudWatch Logs (JSON logs already emitted) | `request_events` stays in Postgres for the in-app view. |
| Evaluation runs | Scheduled ECS task or CodeBuild | Same runner module; store reports in S3. |
| Embedding model | Container CPU (PyTorch via sentence-transformers) or a SageMaker endpoint | All-MiniLM is small enough for Fargate CPU. |

Network: private subnets for RDS/ECS, public ALB with WAF, security groups allowing only ALB→backend→RDS.
Governance gaps to close first: per-user auth, audit retention policy, PII review of uploaded documents, rate limiting.
