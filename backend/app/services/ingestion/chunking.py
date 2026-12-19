from dataclasses import dataclass
import re


@dataclass(frozen=True)
class ChunkDraft:
    position: int
    text: str
    page: int | None


def normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\x00", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def chunk_pages(
    pages: list[tuple[int | None, str]], max_tokens: int, overlap_tokens: int
) -> list[ChunkDraft]:
    """Split text into word-window chunks. Chunks never cross page boundaries,
    so a page number is only recorded when it is genuinely known."""
    if overlap_tokens >= max_tokens:
        raise ValueError("overlap must be smaller than chunk size")
    drafts: list[ChunkDraft] = []
    step = max_tokens - overlap_tokens
    for page, raw in pages:
        words = normalize_text(raw).split()
        start = 0
        while start < len(words):
            window = words[start : start + max_tokens]
            drafts.append(ChunkDraft(len(drafts), " ".join(window), page))
            if start + max_tokens >= len(words):
                break
            start += step
    return drafts
