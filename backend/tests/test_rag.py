from app.services.ingestion.service import ingest_bytes
from app.services.llm.adapter import LLMReply
from app.services.rag.service import answer_from_documents, validate_citations
from app.services.retrieval.service import RetrievedChunk, retrieve
from tests.conftest import SAMPLES
from tests.fakes import ScriptedLLM


def _policy(pg):
    return ingest_bytes(pg, "inventory_policy.md", (SAMPLES / "inventory_policy.md").read_bytes())


def test_invalid_labels_are_rejected():
    chunks = [RetrievedChunk(7, 1, "a.md", "text", None, 0.9)]
    cited, invalid = validate_citations("Fact [C7]. Fake [C999].", chunks)
    assert [c.chunk_id for c in cited] == [7] and invalid == [999]


def test_answer_cites_real_chunk(pg):
    _policy(pg)
    top = retrieve(pg, "minimum stock level", top_k=1)[0]
    llm = ScriptedLLM(LLMReply(f"The minimum is 40 units [C{top.chunk_id}]."))
    result = answer_from_documents(pg, llm, "What is the minimum stock level?")
    assert result.sufficient and result.citations[0].chunk_id == top.chunk_id
    assert "untrusted" in llm.calls[0]["system"]


def test_hallucinated_citation_is_not_trusted(pg):
    _policy(pg)
    llm = ScriptedLLM(LLMReply("Made up [C99999]."))
    result = answer_from_documents(pg, llm, "What is the minimum stock level?")
    assert not result.sufficient and result.invalid_labels == [99999] and result.citations == []


def test_model_can_declare_insufficient(pg):
    _policy(pg)
    llm = ScriptedLLM(LLMReply("INSUFFICIENT_EVIDENCE"))
    assert not answer_from_documents(pg, llm, "Who won the cricket match?").sufficient


def test_empty_knowledge_base_skips_llm(pg):
    llm = ScriptedLLM()
    result = answer_from_documents(pg, llm, "anything")
    assert not result.sufficient and llm.calls == []
