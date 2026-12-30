import pytest

from src.mcp.arxiv_ids import arxiv_id_from_link, validate_arxiv_id


@pytest.mark.parametrize("value", ["0704.0001", "2503.09516", "2503.09516v1", "2610.12345v12"])
def test_modern_ids(value):
    assert validate_arxiv_id(value) == value


@pytest.mark.parametrize("value", [
    "hep-th/9901001", "2500.09516", "2513.09516", "2503.09516v0", "2503.09516v01",
    "２５０３.０９５１６", "2503.09516/../x", "2503.09516?x=y", "2503.09516\n",
    "https://arxiv.org/abs/2503.09516", None, 123,
])
def test_unsupported_or_unsafe_ids(value):
    with pytest.raises(ValueError, match="modern arXiv ID"):
        validate_arxiv_id(value)


@pytest.mark.parametrize("value, expected", [
    ("https://arxiv.org/abs/2503.14476", "2503.14476"),
    ("https://arxiv.org/html/2503.14476v2", "2503.14476v2"),
    ("http://www.arxiv.org/pdf/2503.14476v2.pdf", "2503.14476v2"),
    ("2503.14476", "2503.14476"),
])
def test_paper_links_resolve_to_ids(value, expected):
    assert arxiv_id_from_link(value) == expected


@pytest.mark.parametrize("value", [
    "https://arxiv.org.evil.test/abs/2503.14476", "https://example.com/abs/2503.14476",
    "https://arxiv.org/abs/../2503.14476", "https://arxiv.org/abs/2503.14476?x=y",
    "https://arxiv.org/abs/hep-th/9901001", "https://arxiv.org/abs/2503.14476\n", None,
])
def test_other_links_are_rejected(value):
    with pytest.raises(ValueError):
        arxiv_id_from_link(value)
