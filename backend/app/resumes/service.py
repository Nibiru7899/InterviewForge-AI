import hashlib
import io
import re
from pathlib import Path
from typing import Any
from zipfile import ZipFile

from docx import Document
from fastapi import HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from pypdf import PdfReader
from starlette.concurrency import run_in_threadpool

MAX_RESUME_BYTES = 8 * 1024 * 1024


class SourceBlock(BaseModel):
    id: str
    text: str
    page: int | None = None
    kind: str = "paragraph"
    original_source_id: str | None = None
    start_offset: int
    end_offset: int


class ExtractedDocument(BaseModel):
    text: str
    source_hash: str
    parser: str
    blocks: list[SourceBlock] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


ALLOWED_TYPES = {
    "application/pdf": b"%PDF",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": b"PK",
}
EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
PHONE = re.compile(r"(?<!\w)(?:\+?\(?\d[\d .()-]{7,}\d)(?!\w)")
# Local seven-digit numbers such as 555-0123 carry no area code but still identify a person.
LOCAL_PHONE = re.compile(r"(?<![\w.-])\d{3}-\d{4}(?![\w-])")
# Personal profile URLs identify the candidate; project/repository links stay readable.
PROFILE_LINK = re.compile(
    r"(?<![\w.@-])(?:https?://)?(?:www\.)?"
    r"(?:linkedin\.com/(?:in|pub|public-profile)/[^\s,;|)\]]+"
    r"|(?:github|gitlab|bitbucket)\.(?:com|org)/(?![\w.-]+/[\w.-]+)[\w.-]+/?"
    r"|(?:twitter|x)\.com/@?\w+/?|leetcode\.com/(?:u/)?[\w.-]+/?"
    r"|(?:medium|kaggle|hackerrank|codechef|codeforces)\.com/@?[\w.-]+/?)"
    r"(?![\w/@-])",
    re.I,
)
_LIGATURES = {
    0xFB00: "ff",
    0xFB01: "fi",
    0xFB02: "fl",
    0xFB03: "ffi",
    0xFB04: "ffl",
    0xFB05: "st",
    0xFB06: "st",
    0xA0: " ",
    0x2007: " ",
    0x202F: " ",
    0x2212: "-",
}
_INVISIBLE = dict.fromkeys(
    [0xAD, 0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF, 0xFFFD, *range(0, 9), 0x0B, 0x0C, *range(14, 32)]
)
_TRANSLATION: dict[int, str | None] = {**_INVISIBLE, **_LIGATURES}
_KEEP_HYPHEN = {
    "full", "end", "front", "back", "real", "open", "low", "high", "multi", "cross", "long",
    "fine", "self", "non", "co", "ci", "state", "data", "cloud", "server", "machine", "pre",
    "post", "re", "anti", "inter", "intra", "micro", "built", "well", "up", "down", "on", "off",
}  # fmt: skip
MAX_LINE = 4000
_WRAP = 1500
Line = tuple[str, int | None, str]


def redact_pii(text: str) -> str:
    def phone(match: re.Match[str]) -> str:
        # Year ranges, versions (3.11.2024) and short numeric lists are not telephone numbers,
        # even when the permissive pattern glues them to a neighbouring number.
        pieces = re.split(
            r"((?:19|20)\d{2}\s*[-–]\s*(?:19|20)\d{2}|(?<![\d.])\d{1,2}\.\d{1,2}\.\d{2,4}(?![\d.]))",
            match.group(),
        )
        return "".join(
            piece if index % 2 or sum(char.isdigit() for char in piece) < 10 else "[PHONE REDACTED]"
            for index, piece in enumerate(pieces)
        )

    def local(match: re.Match[str]) -> str:
        return "[PHONE REDACTED]"

    value = PHONE.sub(phone, EMAIL.sub("[EMAIL REDACTED]", text))
    value = LOCAL_PHONE.sub(local, value)
    return PROFILE_LINK.sub("[LINK REDACTED]", value)


def clean_line(line: str) -> str:
    """Normalize PDF/Word artefacts (ligatures, soft hyphens, control characters)."""
    return line.translate(_TRANSLATION)


def _wrap_long(line: str) -> list[str]:
    """Split an over-long paragraph on whitespace instead of rejecting the whole resume."""
    if len(line) <= MAX_LINE:
        return [line]
    pieces: list[str] = []
    while len(line) > _WRAP:
        cut = line.rfind(". ", 0, _WRAP) + 1 or line.rfind(" ", 0, _WRAP)
        cut = cut if cut > 0 else _WRAP
        pieces.append(line[:cut].rstrip())
        line = line[cut:].lstrip()
    return [*pieces, line] if line else pieces


def _join_hyphenated(lines: list[Line]) -> list[Line]:
    """Rejoin a word split by a justified-text line break ("distrib-" / "uted")."""
    joined: list[Line] = []
    for line, page, kind in lines:
        if joined:
            previous, prev_page, prev_kind = joined[-1]
            stripped = previous.rstrip()
            fragment = re.search(r"([a-z]{2,})-$", stripped)
            if (
                fragment
                and len(stripped.strip()) >= 40
                and prev_page == page
                and prev_kind == kind
                and re.match(r"[a-z]", line.lstrip())
            ):
                head = stripped if fragment[1] in _KEEP_HYPHEN else stripped[:-1]
                joined[-1] = (head + line.lstrip(), page, kind)
                continue
        joined.append((line, page, kind))
    return joined


def _column_lines(page: Any) -> list[str] | None:
    """Use coordinates only for two unrotated, separately headed columns.

    Ambiguous tables/rotated or transformed text retain the incumbent layout path.
    This is bounded layout recovery, not a general PDF reading-order model.
    """
    from app.resumes.structured import section_name

    fragments: list[tuple[float, float, str]] = []

    def collect(text: str, cm: list[float], tm: list[float], _: Any, size: float) -> None:
        if cm[:4] != [1, 0, 0, 1] or tm[1] or tm[2]:
            return
        for index, line in enumerate(text.splitlines()):
            if line.strip():
                fragments.append(
                    (float(tm[4] + cm[4]), float(tm[5] + cm[5] - index * size), line.strip())
                )

    page.extract_text(visitor_text=collect)
    positions = sorted({x for x, _, _ in fragments})
    if len(positions) < 2:
        return None
    left, right = max(
        zip(positions, positions[1:], strict=False), key=lambda pair: pair[1] - pair[0]
    )
    width = float(page.mediabox.width)
    if right - left < width * 0.18 or not width * 0.30 <= right <= width * 0.75:
        return None
    boundary = (left + right) / 2
    groups = [[f for f in fragments if (f[0] < boundary) == side] for side in (True, False)]
    if any(
        len(group) < 2 or not any(section_name(line) for _, _, line in group) for group in groups
    ):
        return None
    return [line for group in groups for _, _, line in sorted(group, key=lambda f: (-f[1], f[0]))]


def _docx_lines(container: Any, in_table: bool = False) -> list[tuple[str, None, str]]:
    from app.resumes.structured import section_name

    lines: list[tuple[str, None, str]] = []
    for block in container.iter_inner_content():
        if hasattr(block, "rows"):
            rows = block.rows
            # Independently headed sidebars are columns, not row-wise prose.
            columns = bool(
                rows
                and len(rows[0].cells) == 2
                and all(section_name(cell.text.strip()) for cell in rows[0].cells)
            )
            cells = (
                [row.cells[col] for col in range(2) for row in rows]
                if columns
                else [cell for row in rows for cell in row.cells]
            )
            seen: set[Any] = set()
            for cell in cells:
                if cell._tc not in seen:
                    seen.add(cell._tc)
                    lines.extend(_docx_lines(cell, True))
        else:
            kind = (
                "table"
                if in_table
                else "heading"
                if block.style and block.style.name.startswith("Heading")
                else "paragraph"
            )
            lines.extend((line, None, kind) for line in block.text.splitlines() if line.strip())
    return lines


async def extract_document(upload: UploadFile) -> ExtractedDocument:
    mime_type = upload.content_type or ""
    content = await upload.read(MAX_RESUME_BYTES + 1)
    if len(content) > MAX_RESUME_BYTES:
        raise HTTPException(status_code=413, detail="Resume exceeds the 8 MB limit.")
    if not content:
        raise HTTPException(status_code=422, detail="EMPTY_DOCUMENT: Choose a non-empty resume.")
    signature = ALLOWED_TYPES.get(mime_type)
    extension = Path(upload.filename or "").suffix.lower()
    if (
        signature is None
        or not content.startswith(signature)
        or extension != (".pdf" if mime_type == "application/pdf" else ".docx")
    ):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only valid PDF and DOCX resumes are accepted.",
        )
    return await run_in_threadpool(_parse_document, content, mime_type)


def _parse_document(content: bytes, mime_type: str) -> ExtractedDocument:
    try:
        lines: list[tuple[str, int | None, str]] = []
        if mime_type == "application/pdf":
            reader = PdfReader(io.BytesIO(content))
            if reader.is_encrypted:
                raise HTTPException(
                    status_code=422, detail="PASSWORD_PROTECTED: Export an unlocked PDF."
                )
            if len(reader.pages) > 30:
                raise HTTPException(status_code=422, detail="Resume exceeds the 30 page limit.")
            for number, page in enumerate(reader.pages, 1):
                if "/Contents" not in page:
                    continue
                # pypdf's layout mode retains horizontal spacing and reading order.
                column_lines = _column_lines(page)
                page_lines = (
                    column_lines
                    if column_lines is not None
                    else (page.extract_text(extraction_mode="layout") or "").splitlines()
                )
                # Recover a common two-column layout only when both top-level
                # headings identify the boundary. Ambiguous layouts stay intact.
                headings = r"(?:Skills|Technical Skills|Education|Projects|Experience)"
                split = next(
                    (
                        match.start(2)
                        for value in page_lines
                        if (
                            match := re.match(
                                rf"^\s*({headings})\s{{3,}}({headings})\s*$", value, re.I
                            )
                        )
                    ),
                    None,
                )
                if split is not None and column_lines is None:
                    page_lines = [value[:split].strip() for value in page_lines] + [
                        value[split:].strip() for value in page_lines
                    ]
                for line in page_lines:
                    if line.strip():
                        lines.append((line.rstrip(), number, "pdf_line"))
            parser = "pypdf.layout.v2"
        else:
            with ZipFile(io.BytesIO(content)) as archive:
                if sum(item.file_size for item in archive.infolist()) > 32 * 1024 * 1024:
                    raise HTTPException(
                        status_code=422, detail="Document expands beyond the safe limit."
                    )
                if "word/document.xml" not in archive.namelist():
                    raise HTTPException(
                        status_code=422, detail="MALFORMED_DOCUMENT: Invalid DOCX package."
                    )
            document = Document(io.BytesIO(content))
            lines.extend(_docx_lines(document))
            parser = "python-docx.ordered.v2"
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=422, detail="The resume could not be read.") from error
    lines = _join_hyphenated(
        [
            (piece, page, kind)
            for line, page, kind in lines
            for piece in _wrap_long(clean_line(line))
            if piece.strip()
        ]
    )
    if not lines:
        raise HTTPException(
            status_code=422,
            detail=(
                "OCR_REQUIRED / TEXT_NOT_EXTRACTABLE: Upload a text PDF or DOCX; "
                "local OCR is not installed."
            ),
        )
    if (
        len(lines) > 1000
        or sum(len(line) + 1 for line, _, _ in lines) > 100_000
        or any(len(line) > 4000 for line, _, _ in lines)
    ):
        raise HTTPException(
            status_code=422, detail="DOCUMENT_TOO_COMPLEX: Shorten the extracted resume text."
        )
    blocks: list[SourceBlock] = []
    offset = 0
    for index, (line, page_number, kind) in enumerate(lines):
        value = redact_pii(line)
        blocks.append(
            SourceBlock(
                id=f"source:{index}",
                text=value,
                page=page_number,
                kind=kind,
                start_offset=offset,
                end_offset=offset + len(value),
            )
        )
        offset += len(value) + 1
    text = "\n".join(block.text for block in blocks)
    return ExtractedDocument(
        text=text, source_hash=hashlib.sha256(content).hexdigest(), parser=parser, blocks=blocks
    )


async def extract_and_redact(upload: UploadFile) -> tuple[str, str]:
    document = await extract_document(upload)
    return document.text, document.source_hash
