"""Bounded text extraction and CJK-aware keyword tokenization."""
import re
import unicodedata
from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

MAX_BYTES = 512 * 1024
CHUNK_SIZE = 850
OVERLAP = 100
KEYWORD_EXPRESSION = """setweight(to_tsvector('simple', :title_terms), 'A') ||
                        setweight(to_tsvector('simple', :body_terms), 'B')"""
TEXT_SUFFIXES = {".md", ".markdown", ".txt"}
HEADING = re.compile(r" {0,3}(#{1,6})[ \t]+(.+?)\s*#*\s*$")
FENCE = re.compile(r" {0,3}(\x60{3,}|~{3,})(.*)")
HAN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U000323af]+")
WORD = re.compile(r"[^\W_]+", re.UNICODE)


class DocumentError(Exception):
    pass


@dataclass(frozen=True)
class Chunk:
    heading: str
    first_line: int
    last_line: int
    content: str


def keyword_tokens(value, *, query=False):
    value = unicodedata.normalize("NFKC", value).casefold()
    tokens = []

    def words(text):
        for word in WORD.findall(text):
            tokens.append("w" + word[:80].encode("utf-8").hex())

    cursor = 0
    for run in HAN.finditer(value):
        words(value[cursor:run.start()])
        text = run.group()
        if not query or len(text) == 1:
            tokens.extend(f"c{ord(char):x}" for char in text)
        tokens.extend(f"b{ord(left):x}x{ord(right):x}" for left, right in zip(text, text[1:]))
        cursor = run.end()
    words(value[cursor:])
    return tokens


def keyword_parameters(name, heading, content):
    return {
        "title_terms": " ".join(keyword_tokens(name + " " + heading)),
        "body_terms": " ".join(keyword_tokens(content)),
    }


def split_document(text, *, markdown):
    lines = text.splitlines()
    headings = []
    fence = None
    section_start = 0

    def section(end):
        body = "\n".join(lines[section_start:end])
        line_starts = [0, *(match.end() for match in re.finditer("\n", body))]
        start = 0
        heading = " / ".join(title for _, title in headings)[:500]
        while start < len(body):
            end_at = min(start + CHUNK_SIZE, len(body))
            if end_at < len(body):
                boundary = body.rfind("\n", start + CHUNK_SIZE // 2, end_at)
                if boundary >= 0:
                    end_at = boundary + 1
            raw = body[start:end_at]
            content = raw.strip()
            if content:
                first = start + len(raw) - len(raw.lstrip())
                last = start + len(raw.rstrip()) - 1
                yield Chunk(heading, section_start + bisect_right(line_starts, first),
                            section_start + bisect_right(line_starts, last), content)
            if end_at == len(body):
                break
            start = end_at - OVERLAP

    for index, line in enumerate(lines if markdown else ()):
        marker = FENCE.match(line)
        if marker:
            run, rest = marker.groups()
            if fence is None:
                fence = run
            elif run[0] == fence[0] and len(run) >= len(fence) and not rest.strip():
                fence = None
            continue
        match = HEADING.match(line) if fence is None else None
        if match:
            yield from section(index)
            level, title = len(match[1]), match[2].strip()
            while headings and headings[-1][0] >= level:
                headings.pop()
            headings.append((level, title))
            section_start = index
    yield from section(len(lines))


def read_chunks(root: Path, storage_id: str, name: str):
    suffix = Path(name).suffix.lower()
    if suffix not in TEXT_SUFFIXES:
        raise DocumentError("unsupported_format")
    with (root / str(UUID(storage_id))).open("rb") as source:
        data = source.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise DocumentError("document_too_large")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DocumentError("invalid_utf8") from exc
    if "\0" in text:
        raise DocumentError("invalid_utf8")
    chunks = list(split_document(text, markdown=suffix != ".txt"))
    if not chunks:
        raise DocumentError("empty_document")
    return chunks
