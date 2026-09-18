import hashlib
import io
import re

from docx import Document
from fastapi import HTTPException, UploadFile, status
from pypdf import PdfReader

ALLOWED_TYPES = {
    "application/pdf": b"%PDF",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": b"PK",
}
EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
PHONE = re.compile(r"(?<!\w)(?:\+?\d[\d .()-]{7,}\d)(?!\w)")


def redact_pii(text: str) -> str:
    return PHONE.sub("[PHONE REDACTED]", EMAIL.sub("[EMAIL REDACTED]", text))


async def extract_and_redact(upload: UploadFile) -> tuple[str, str]:
    mime_type = upload.content_type or ""
    content = await upload.read()
    signature = ALLOWED_TYPES.get(mime_type)
    if signature is None or not content.startswith(signature):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only valid PDF and DOCX resumes are accepted.",
        )
    try:
        if mime_type == "application/pdf":
            text = "\n".join(
                page.extract_text() or "" for page in PdfReader(io.BytesIO(content)).pages
            )
        else:
            text = "\n".join(
                paragraph.text for paragraph in Document(io.BytesIO(content)).paragraphs
            )
    except Exception as error:
        raise HTTPException(status_code=422, detail="The resume could not be read.") from error
    if not text.strip():
        raise HTTPException(status_code=422, detail="The resume contains no extractable text.")
    return redact_pii(text.strip()), hashlib.sha256(content).hexdigest()
