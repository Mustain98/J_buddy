"""Extract raw text from a CV file (PDF via PyMuPDF, DOCX via python-docx)."""

from pathlib import Path

import fitz  # PyMuPDF
import docx

from app.cv.services.parser import extract_resume_with_llm
from app.cv.schemas.cv import ResumeSchema


def extract_text_from_pdf(file_path: str) -> str:
    text = ""
    with fitz.open(file_path) as pdf:
        for page in pdf:
            text += page.get_text()
    return text


def extract_text_from_docx(file_path: str) -> str:
    document = docx.Document(file_path)
    return "\n".join(p.text for p in document.paragraphs)


def text_extractor(file_path: str) -> str:
    extension = Path(file_path).suffix.lower()
    if extension == ".pdf":
        return extract_text_from_pdf(file_path)
    if extension == ".docx":
        return extract_text_from_docx(file_path)
    raise ValueError("Unsupported CV format")


def text_cleaner(text: str) -> str:
    text = text.replace("\x00", " ")
    text = " ".join(text.split())
    return text


async def resume_parser(file_path: str) -> ResumeSchema:
    raw_text = text_cleaner(text_extractor(file_path))
    return await extract_resume_with_llm(raw_text)
