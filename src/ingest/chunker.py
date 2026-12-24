"""Structure-aware policy document chunker for HTML and PDF documents.

Guarantees:
- Splits along semantic boundaries (headings, clauses, numbered paragraphs, table rows).
- Targets 200-500 approximate tokens per chunk with configurable overlap.
- Never splits a clause/section heading from its body text.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import pymupdf
from bs4 import BeautifulSoup, Tag


@dataclass
class PolicyChunk:
    chunk_id: str
    doc_id: str
    section: str
    page: int
    authority_level: str
    effective_date: str
    text: str
    token_estimate: int
    superseded_by: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def estimate_tokens(text: str) -> int:
    """Fast deterministic token estimate (~1.3 tokens per whitespace word)."""
    words = text.split()
    return max(1, int(round(len(words) * 1.3))) if words else 0


_CLAUSE_HEADING_RE = re.compile(
    r"^(?:section|clause|rule|regulation|article|para(?:graph)?|\d+(?:\.\d+)*[.)]?|\([a-z0-9]+\))\s+\S+",
    re.IGNORECASE,
)


def _clean_text(text: str) -> str:
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _split_long_block(
    heading: str,
    body: str,
    max_tokens: int = 480,
    overlap_words: int = 40,
) -> list[str]:
    """Split a long section body while keeping the heading attached to every chunk."""
    heading_clean = heading.strip()
    heading_prefix = f"{heading_clean}\n" if heading_clean else ""
    heading_tokens = estimate_tokens(heading_prefix)
    budget_tokens = max(120, max_tokens - heading_tokens)
    budget_words = max(80, int(budget_tokens / 1.3))

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
    if not paragraphs:
        return [heading_clean] if heading_clean else []

    pieces: list[str] = []
    cur_words: list[str] = []

    for para in paragraphs:
        p_words = para.split()
        if len(p_words) > budget_words:
            # Flush current buffer first
            if cur_words:
                pieces.append(f"{heading_prefix}{' '.join(cur_words)}".strip())
                cur_words = cur_words[-overlap_words:] if overlap_words > 0 else []
            # Window the oversized paragraph
            step = max(40, budget_words - overlap_words)
            for start in range(0, len(p_words), step):
                window = p_words[start : start + budget_words]
                if not window:
                    continue
                pieces.append(f"{heading_prefix}{' '.join(window)}".strip())
                if start + budget_words >= len(p_words):
                    break
            cur_words = []
            continue

        if cur_words and len(cur_words) + len(p_words) > budget_words:
            pieces.append(f"{heading_prefix}{' '.join(cur_words)}".strip())
            overlap = cur_words[-overlap_words:] if overlap_words > 0 else []
            cur_words = overlap + p_words
        else:
            cur_words.extend(p_words)

    if cur_words:
        pieces.append(f"{heading_prefix}{' '.join(cur_words)}".strip())
    return pieces


def _extract_html_sections(html: str) -> list[tuple[str, int, str]]:
    """Parse HTML into (section_title, page_num, body_text) tuples preserving tables."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "nav", "footer", "header"]):
        tag.decompose()

    # Prefer main content container when available
    container: Tag = (
        soup.find("article")
        or soup.find("main")
        or soup.find("table", class_="tablebg")
        or soup.find("div", id="content")
        or soup.body
        or soup
    )

    sections: list[tuple[str, int, str]] = []
    current_section = "Overview"
    current_blocks: list[str] = []

    def flush() -> None:
        text = _clean_text("\n\n".join(current_blocks))
        if text:
            sections.append((current_section, 1, text))

    for el in container.find_all(["h1", "h2", "h3", "h4", "p", "li", "tr", "pre"], recursive=True):
        # Skip nested paragraphs/items inside table rows already captured
        if el.name in ("p", "li") and el.find_parent("tr") is not None:
            continue
        if el.name in ("h1", "h2", "h3", "h4"):
            title = _clean_text(el.get_text(" ", strip=True))
            if title and len(title) <= 200:
                flush()
                current_section = title
                current_blocks = []
            continue
        if el.name == "tr":
            cells = [_clean_text(c.get_text(" ", strip=True)) for c in el.find_all(["th", "td"])]
            cells = [c for c in cells if c]
            if cells:
                current_blocks.append(" | ".join(cells))
            continue
        txt = _clean_text(el.get_text(" ", strip=True))
        if txt and len(txt) >= 12:
            current_blocks.append(txt)

    flush()
    # Deduplicate adjacent identical boilerplate lines
    deduped: list[tuple[str, int, str]] = []
    seen_hashes: set[str] = set()
    for sec, pg, body in sections:
        key = f"{sec}::{body[:120]}"
        if key in seen_hashes:
            continue
        seen_hashes.add(key)
        deduped.append((sec, pg, body))
    return deduped


def _extract_pdf_sections(pdf_path: Path) -> list[tuple[str, int, str]]:
    """Parse PDF page-by-page keeping clause/numbered headings attached to text."""
    sections: list[tuple[str, int, str]] = []
    doc = pymupdf.open(pdf_path)
    try:
        for page_idx in range(len(doc)):
            page_num = page_idx + 1
            raw_text = doc[page_idx].get_text("text") or ""
            raw_text = _clean_text(raw_text)
            if not raw_text:
                continue

            lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
            current_heading = f"Page {page_num}"
            buf: list[str] = []

            for ln in lines:
                is_heading = (
                    len(ln) <= 110
                    and (
                        _CLAUSE_HEADING_RE.match(ln)
                        or (ln.isupper() and len(ln.split()) >= 2)
                    )
                )
                if is_heading and buf:
                    sections.append((current_heading, page_num, "\n".join(buf)))
                    current_heading = ln[:100]
                    buf = []
                elif is_heading and not buf:
                    current_heading = ln[:100]
                else:
                    buf.append(ln)
            if buf:
                sections.append((current_heading, page_num, "\n".join(buf)))
    finally:
        doc.close()
    return sections


def chunk_document(
    file_path: Path,
    doc_id: str,
    authority_level: str,
    effective_date: str,
    superseded_by: str = "",
    min_tokens: int = 80,
    max_tokens: int = 480,
    overlap_words: int = 40,
) -> list[PolicyChunk]:
    """Chunk an HTML or PDF policy file into structure-aware PolicyChunk objects."""
    suffix = file_path.suffix.lower()
    if suffix == ".pdf":
        raw_sections = _extract_pdf_sections(file_path)
    else:
        html = file_path.read_text(encoding="utf-8", errors="ignore")
        raw_sections = _extract_html_sections(html)

    chunks: list[PolicyChunk] = []
    idx = 0
    for section_title, page_num, body in raw_sections:
        parts = _split_long_block(
            heading=section_title,
            body=body,
            max_tokens=max_tokens,
            overlap_words=overlap_words,
        )
        for part in parts:
            tok = estimate_tokens(part)
            if tok < min_tokens and len(raw_sections) > 3:
                # Merge tiny fragments into previous chunk if same page and fits
                if chunks and chunks[-1].page == page_num and chunks[-1].token_estimate + tok <= max_tokens:
                    chunks[-1].text = f"{chunks[-1].text}\n\n{part}".strip()
                    chunks[-1].token_estimate = estimate_tokens(chunks[-1].text)
                    continue
            idx += 1
            chunks.append(
                PolicyChunk(
                    chunk_id=f"{doc_id}::C{idx:04d}",
                    doc_id=doc_id,
                    section=section_title,
                    page=page_num,
                    authority_level=authority_level,
                    effective_date=effective_date,
                    text=part,
                    token_estimate=tok,
                    superseded_by=superseded_by,
                )
            )
    return chunks
