"""Heading-based markdown chunker with a 500–800 token target window."""

from __future__ import annotations

import re

from pydantic import BaseModel

from app.services.crawler import CrawledPage

HEADING_RE = re.compile(r"^(#{1,4})\s+(.+)$", flags=re.MULTILINE)


class TextChunk(BaseModel):
    """A single chunk of markdown content ready for embedding and storage."""

    chunk_index: int
    page_url: str
    page_title: str
    section_title: str
    content: str
    token_count: int


def estimate_tokens(text: str) -> int:
    """Estimate token count for English/markdown text (~1.3 tokens per whitespace word)."""
    words = text.split()
    if not words:
        return 0
    return max(1, round(len(words) * 1.3))


def _split_by_headings(markdown: str, default_title: str) -> list[tuple[str, str]]:
    """Split markdown into (section_title, section_text) pairs based on headings."""
    matches = list(HEADING_RE.finditer(markdown))
    if not matches:
        stripped = markdown.strip()
        return [(default_title, stripped)] if stripped else []

    sections: list[tuple[str, str]] = []

    # Include any preamble before the first heading
    preamble = markdown[: matches[0].start()].strip()
    if preamble:
        sections.append((default_title, preamble))

    for idx, match in enumerate(matches):
        heading_text = match.group(2).strip()
        start = match.start()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(markdown)
        body = markdown[start:end].strip()
        if body:
            sections.append((heading_text, body))

    return sections


def _split_oversized_section(
    section_title: str,
    text: str,
    max_tokens: int,
    overlap_tokens: int,
) -> list[tuple[str, str]]:
    """Split a section exceeding max_tokens along paragraph boundaries with light overlap."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    parts: list[tuple[str, str]] = []
    current_paras: list[str] = []
    current_tokens = 0

    for para in paragraphs:
        para_tokens = estimate_tokens(para)

        # If a single paragraph itself exceeds max_tokens, split by words
        if para_tokens > max_tokens:
            if current_paras:
                parts.append((section_title, "\n\n".join(current_paras)))
                current_paras = []
                current_tokens = 0

            words = para.split()
            words_per_chunk = max(1, int(max_tokens / 1.3))
            step = max(1, words_per_chunk - int(overlap_tokens / 1.3))
            for i in range(0, len(words), step):
                slice_text = " ".join(words[i : i + words_per_chunk])
                parts.append((section_title, slice_text))
                if i + words_per_chunk >= len(words):
                    break
            continue

        if current_tokens + para_tokens > max_tokens and current_paras:
            parts.append((section_title, "\n\n".join(current_paras)))
            # Keep last paragraph for light context overlap if it fits
            if overlap_tokens > 0 and estimate_tokens(current_paras[-1]) <= overlap_tokens:
                current_paras = [current_paras[-1], para]
                current_tokens = estimate_tokens(current_paras[0]) + para_tokens
            else:
                current_paras = [para]
                current_tokens = para_tokens
        else:
            current_paras.append(para)
            current_tokens += para_tokens

    if current_paras:
        parts.append((section_title, "\n\n".join(current_paras)))

    return parts


def chunk_markdown(
    page: CrawledPage,
    min_tokens: int = 500,
    max_tokens: int = 800,
    overlap_tokens: int = 60,
) -> list[TextChunk]:
    """Chunk a CrawledPage by markdown headings within a 500–800 token budget."""
    sections = _split_by_headings(page.markdown, page.title)
    if not sections:
        return []

    # First pass: split any section larger than max_tokens
    normalized: list[tuple[str, str]] = []
    for title, body in sections:
        if estimate_tokens(body) > max_tokens:
            normalized.extend(_split_oversized_section(title, body, max_tokens, overlap_tokens))
        else:
            normalized.append((title, body))

    # Second pass: merge consecutive small sections so chunks target 500–800 tokens
    merged: list[tuple[str, str]] = []
    buf_title, buf_body = normalized[0]

    for title, body in normalized[1:]:
        buf_tokens = estimate_tokens(buf_body)
        next_tokens = estimate_tokens(body)

        if buf_tokens < min_tokens and (buf_tokens + next_tokens) <= max_tokens:
            buf_body = f"{buf_body}\n\n{body}"
        else:
            merged.append((buf_title, buf_body))
            buf_title, buf_body = title, body

    merged.append((buf_title, buf_body))

    return [
        TextChunk(
            chunk_index=idx,
            page_url=page.url,
            page_title=page.title,
            section_title=sec_title,
            content=content,
            token_count=estimate_tokens(content),
        )
        for idx, (sec_title, content) in enumerate(merged)
    ]


def chunk_pages(
    pages: list[CrawledPage],
    min_tokens: int = 500,
    max_tokens: int = 800,
    overlap_tokens: int = 60,
) -> list[TextChunk]:
    """Chunk a list of CrawledPage objects with sequential chunk_index values."""
    all_chunks: list[TextChunk] = []
    for page in pages:
        for chunk in chunk_markdown(page, min_tokens=min_tokens, max_tokens=max_tokens, overlap_tokens=overlap_tokens):
            chunk.chunk_index = len(all_chunks)
            all_chunks.append(chunk)
    return all_chunks
