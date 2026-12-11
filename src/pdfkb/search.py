"""Simple offline keyword search (BM25) over every book's chunks.

No internet, no paid API: it reads the chunks.jsonl files and ranks them.
Accents and capitals are ignored, so "fellenius" finds "Fellenius" and
"capacidad portante" finds "capacidad portánte".
"""

from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Iterable, Optional

TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
STOP_WORDS = {
    # Spanish
    "de", "la", "el", "los", "las", "y", "en", "a", "un", "una", "por", "para", "con", "del", "al",
    "que", "se", "es", "su", "sus", "lo", "como", "o",
    # English
    "the", "of", "and", "to", "in", "a", "an", "is", "for", "on", "by", "with", "as", "at", "be",
    "are", "or", "from", "that", "this",
}


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(char for char in text if not unicodedata.combining(char))


def tokenize(text: str) -> list[str]:
    return [token for token in TOKEN_PATTERN.findall(normalize(text)) if token not in STOP_WORDS]


def load_chunks(kb_dir: Path, book_ids: Optional[Iterable[str]] = None) -> list[dict]:
    wanted = set(book_ids) if book_ids else None
    chunks: list[dict] = []
    for chunks_file in sorted((kb_dir / "books").glob("*/chunks.jsonl")):
        if wanted and chunks_file.parent.name not in wanted:
            continue
        with chunks_file.open(encoding="utf-8") as handle:
            chunks += [json.loads(line) for line in handle if line.strip()]
    return chunks


def chunk_search_text(chunk: dict) -> str:
    # Titles count twice so a match in the section name ranks higher.
    titles = " ".join(chunk.get("section_path") or [])
    return f"{titles} {titles} {chunk.get('text', '')}"


def search_chunks(chunks: list[dict], query: str, limit: int = 5, k1: float = 1.5, b: float = 0.75) -> list[tuple[float, dict]]:
    query_tokens = tokenize(query)
    if not query_tokens or not chunks:
        return []
    documents = [tokenize(chunk_search_text(chunk)) for chunk in chunks]
    average_length = sum(len(doc) for doc in documents) / len(documents) or 1
    document_frequency = Counter(token for doc in documents for token in set(doc))
    total = len(documents)
    scored: list[tuple[float, dict]] = []
    for chunk, doc in zip(chunks, documents):
        counts = Counter(doc)
        score = 0.0
        for token in query_tokens:
            frequency = counts.get(token, 0)
            if not frequency:
                continue
            idf = math.log(1 + (total - document_frequency[token] + 0.5) / (document_frequency[token] + 0.5))
            score += idf * frequency * (k1 + 1) / (frequency + k1 * (1 - b + b * len(doc) / average_length))
        if score > 0:
            scored.append((score, chunk))
    scored.sort(key=lambda item: item[0], reverse=True)
    return scored[:limit]


def format_citation(chunk: dict) -> str:
    parts = [chunk.get("book_title") or chunk.get("book_id")]
    if chunk.get("chapter"):
        parts.append(chunk["chapter"])
    if chunk.get("section") and chunk.get("section") != chunk.get("chapter"):
        parts.append(chunk["section"])
    start, end = chunk.get("printed_page_start") or chunk["page_start"], chunk.get("printed_page_end") or chunk["page_end"]
    parts.append(f"p. {start}" if start == end else f"pp. {start}-{end}")
    return " · ".join(str(part) for part in parts if part)
