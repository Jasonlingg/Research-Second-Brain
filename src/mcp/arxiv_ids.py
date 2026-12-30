"""Validate the supported modern arXiv identifier syntax before URL/path use."""

import re

MODERN_ARXIV_ID = re.compile(r"[0-9]{2}(?:0[1-9]|1[0-2])\.[0-9]{4,5}(?:v[1-9][0-9]*)?")

ARXIV_LINK = re.compile(r"https?://(?:www\.)?arxiv\.org/(?:abs|html|pdf)/([^/?#\s]+?)(?:\.pdf)?/?")


def arxiv_id_from_link(value: str) -> str:
    """Extract the ID from a plain arXiv paper link; pass other input on for validation."""
    match = ARXIV_LINK.fullmatch(value) if isinstance(value, str) else None
    return validate_arxiv_id(match[1] if match else value)


def validate_arxiv_id(value: str) -> str:
    """Return a modern ID unchanged; legacy category IDs and URLs are unsupported."""
    if not isinstance(value, str) or not MODERN_ARXIV_ID.fullmatch(value):
        raise ValueError("Supply a modern arXiv ID such as 2503.09516 or 2503.09516v1")
    return value
