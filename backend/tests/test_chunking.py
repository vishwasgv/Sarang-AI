import pytest

from app.services.ingestion.chunking import chunk_pages, normalize_text


def test_overlap_and_positions():
    text = " ".join(f"w{i}" for i in range(50))
    chunks = chunk_pages([(None, text)], max_tokens=20, overlap_tokens=5)
    assert [c.position for c in chunks] == list(range(len(chunks)))
    assert chunks[0].text.split()[-5:] == chunks[1].text.split()[:5]
    assert all(len(c.text.split()) <= 20 for c in chunks)


def test_pages_are_not_mixed():
    chunks = chunk_pages([(1, "alpha beta"), (2, "gamma delta")], 10, 2)
    assert [(c.page, c.text) for c in chunks] == [(1, "alpha beta"), (2, "gamma delta")]


def test_invalid_overlap():
    with pytest.raises(ValueError):
        chunk_pages([(None, "a b c")], 5, 5)


def test_normalize():
    assert normalize_text("a \r\n\n\n\nb\x00") == "a\n\nb"
