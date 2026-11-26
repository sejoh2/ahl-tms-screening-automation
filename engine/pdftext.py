"""PDF intake: hash and per-page text. Used to verify the model's quotes, not to extract values."""
from __future__ import annotations

import hashlib
import re
from io import BytesIO

import pdfplumber

MIN_CHARS_PER_PAGE = 200  # below this the page is probably scanned and needs OCR


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def page_texts(data: bytes) -> list[str]:
    with pdfplumber.open(BytesIO(data)) as pdf:
        return [(p.extract_text() or "") for p in pdf.pages]


def is_text_pdf(pages: list[str]) -> bool:
    return bool(pages) and all(len(p) >= MIN_CHARS_PER_PAGE for p in pages[:-1] or pages)


def normalise(text: str) -> str:
    """Lower-case, unify dashes/quotes/whitespace and join words hyphenated across lines."""
    t = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    t = re.sub(r"[‐-―−]", "-", t)
    t = re.sub(r"-\s*\n\s*", "-", t)
    t = re.sub(r"\s+", " ", t)
    return t.strip().lower()
