"""Turn an FIA regulations PDF into article-sized chunks.

Layout of the 2026 FIA F1 Regulations PDFs (as extracted by PyMuPDF):
  - every page starts with a header block ending in a line "Issue 03"
  - the first pages are a table of contents (lots of lines that are just page numbers)
  - "ARTICLE B1: GENERAL ..."          top-level article
  - "B1.6" on its own line, next line  sub-article number + heading  -> one chunk
  - "B1.6.4" on its own line           paragraph inside the sub-article
Each chunk is one sub-article (e.g. B1.6). Long ones are split at paragraph
numbers (B1.6.4) so every chunk stays a readable size for embedding.
"""

import re
from dataclasses import dataclass

import pymupdf

MAX_CHARS = 2200  # ~550 tokens; split sub-articles longer than this

ID_RE = re.compile(r"^([A-F]\d{1,2}(?:\.\d{1,2}){0,3})$")  # "B1", "B1.6", "B1.6.4"
TOP_RE = re.compile(r"^ARTICLE ([A-F]\d{1,2}):\s*(.+)$")  # "ARTICLE B1: GENERAL ..."
ISSUE_RE = re.compile(r"^Issue \d+$")
# Governance notes ("[Red Text]" in the PDFs) are not rules, so they're dropped
NOISE_RE = re.compile(r"^(Advisory Committee:|Governance:)")


@dataclass
class Chunk:
    article: str  # "B1.6" (or "B1.6.4" for later pieces of a split sub-article)
    heading: str  # "B1 Sporting ... › Pit lane"
    page: int  # 1-based page the chunk starts on
    content: str


ACRONYMS = {"FIA", "F1", "PU", "ERS", "DRS", "ISC", "WMSC", "ES", "MGU-K", "CFD", "RRS"}


def _nice_title(text: str) -> str:
    """'FIA FORMULA ONE WORLD CHAMPIONSHIP' -> 'FIA Formula One World Championship'."""
    return " ".join(w if w in ACRONYMS else w.capitalize() for w in text.split())


def _page_lines(page) -> list[str]:
    lines = [ln.strip() for ln in page.get_text().splitlines()]
    lines = [ln for ln in lines if ln]
    # Drop the repeated page header (everything up to the "Issue NN" line)
    for i, ln in enumerate(lines[:15]):
        if ISSUE_RE.match(ln):
            lines = lines[i + 1 :]
            break
    # Some sections put "0" and the section letter right after the header
    while lines and (lines[0] == "0" or re.fullmatch(r"[A-F]", lines[0])):
        lines.pop(0)
    return [ln for ln in lines if not NOISE_RE.match(ln)]


def _is_toc(lines: list[str]) -> bool:
    """Contents pages are full of lines that are only a page number."""
    numbers = sum(1 for ln in lines if ln.isdigit())
    return len(lines) > 0 and numbers / len(lines) > 0.25


def _split_long(article: str, heading: str, pieces: list[tuple[str, int, list[str]]]) -> list[Chunk]:
    """Group paragraphs (B1.6.1, B1.6.2 ...) into chunks of at most MAX_CHARS."""
    chunks: list[Chunk] = []
    cur_id, cur_page, cur_text = None, None, ""

    def flush():
        if cur_text.strip():
            chunks.append(Chunk(cur_id or article, heading, cur_page, cur_text.strip()))

    for para_id, page, lines in pieces:
        text = "\n".join(lines)
        # A single paragraph that is itself too long (tables, appendices): hard split
        while len(text) > MAX_CHARS:
            cut = text.rfind("\n", 0, MAX_CHARS)
            cut = cut if cut > MAX_CHARS // 2 else MAX_CHARS
            if cur_text:
                flush()
                cur_text = ""
            chunks.append(Chunk(para_id or article, heading, page, text[:cut].strip()))
            text = text[cut:]
        if cur_text and len(cur_text) + len(text) > MAX_CHARS:
            flush()
            cur_id, cur_page, cur_text = None, None, ""
        if not cur_text:
            cur_id, cur_page = para_id, page
        cur_text += text + "\n"
    flush()
    return chunks


def chunk_pdf(path: str, code: str) -> list[Chunk]:
    doc = pymupdf.open(path)
    chunks: list[Chunk] = []

    top_heading = ""  # "B1 General ..." from the ARTICLE line
    article = None  # current sub-article id, e.g. "B1.6"
    sub_heading = ""
    # paragraphs of the current sub-article: (paragraph id or None, page, lines)
    pieces: list[tuple[str | None, int, list[str]]] = []

    def finish_article():
        # Skip sub-articles that are only a heading line with no rule text
        if article and pieces and sum(len(p[2]) for p in pieces) > 1:
            heading = f"{top_heading} › {sub_heading}".strip(" ›")
            chunks.extend(_split_long(article, heading, pieces))

    started = False
    for page_no, page in enumerate(doc, start=1):
        lines = _page_lines(page)
        if not started:
            # Skip the cover and contents until the first real article heading
            if _is_toc(lines) or not any(TOP_RE.match(ln) for ln in lines):
                continue
            started = True

        i = 0
        while i < len(lines):
            ln = lines[i]
            top = TOP_RE.match(ln)
            num = ID_RE.match(ln)

            if top and top.group(1).startswith(code):
                finish_article()
                article, pieces = None, []
                top_heading = f"{top.group(1)} {_nice_title(top.group(2))}"
            elif num and num.group(1).startswith(code) and num.group(1).count(".") == 1:
                # New sub-article: "B1.6" then its heading on the next line
                finish_article()
                article = num.group(1)
                sub_heading = lines[i + 1] if i + 1 < len(lines) else ""
                pieces = [(None, page_no, [f"{article} {sub_heading}"])]
                i += 1  # heading line consumed
            elif num and article and num.group(1).startswith(article + "."):
                # Paragraph inside the sub-article: "B1.6.4"
                pieces.append((num.group(1), page_no, [num.group(1)]))
            elif article:
                pieces[-1][2].append(ln)
            i += 1

    finish_article()
    return chunks
