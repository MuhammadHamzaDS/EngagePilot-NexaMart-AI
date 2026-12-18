from __future__ import annotations

import re
from dataclasses import dataclass
from io import BytesIO
from pathlib import PurePosixPath
from zipfile import BadZipFile, ZipFile

from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.core.config import settings
from app.rag.exceptions import (
    RAGFileExtractionError,
    RAGFileTooLargeError,
    RAGUnsupportedFileTypeError,
)


SUPPORTED_FILE_TYPES: dict[str, str] = {
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".pdf": "application/pdf",
    ".docx": (
        "application/vnd.openxmlformats-officedocument."
        "wordprocessingml.document"
    ),
}

TEXT_FILE_EXTENSIONS = {
    ".txt",
    ".md",
}


@dataclass(frozen=True)
class ExtractedKnowledgeFile:
    """Represent validated text extracted from an uploaded file."""

    filename: str
    extension: str
    content_type: str
    text: str
    extraction_metadata: dict[str, object]


def extract_uploaded_knowledge_file(
    *,
    file_bytes: bytes,
    filename: str,
    declared_content_type: str | None,
) -> ExtractedKnowledgeFile:
    """Validate an uploaded file and extract searchable plain text."""

    normalized_filename = _normalize_filename(
        filename
    )

    extension = _get_extension(
        normalized_filename
    )

    _validate_file_size(
        file_bytes
    )

    expected_content_type = SUPPORTED_FILE_TYPES[
        extension
    ]

    if extension in TEXT_FILE_EXTENSIONS:
        extracted_text, metadata = _extract_text_file(
            file_bytes
        )

    elif extension == ".pdf":
        extracted_text, metadata = _extract_pdf(
            file_bytes
        )

    elif extension == ".docx":
        extracted_text, metadata = _extract_docx(
            file_bytes
        )

    else:
        raise RAGUnsupportedFileTypeError(
            "Unsupported knowledge file type."
        )

    normalized_text = _normalize_extracted_text(
        extracted_text
    )

    if not normalized_text:
        raise RAGFileExtractionError(
            "The uploaded file did not contain extractable text."
        )

    return ExtractedKnowledgeFile(
        filename=normalized_filename,
        extension=extension,
        content_type=expected_content_type,
        text=normalized_text,
        extraction_metadata={
            **metadata,
            "declared_content_type": (
                declared_content_type
                or "application/octet-stream"
            ),
            "normalized_content_type": (
                expected_content_type
            ),
            "file_size_bytes": len(file_bytes),
        },
    )


def _normalize_filename(
    filename: str,
) -> str:
    """Return a safe basename without accepting directory paths."""

    normalized_filename = (
        filename
        .replace("\\", "/")
        .strip()
    )

    safe_name = PurePosixPath(
        normalized_filename
    ).name.strip()

    if not safe_name:
        raise RAGUnsupportedFileTypeError(
            "Uploaded file must have a valid filename."
        )

    if len(safe_name) > 500:
        raise RAGUnsupportedFileTypeError(
            "Uploaded filename is too long."
        )

    return safe_name


def _get_extension(
    filename: str,
) -> str:
    """Return and validate a supported lowercase extension."""

    lowered_filename = filename.lower()

    for extension in SUPPORTED_FILE_TYPES:
        if lowered_filename.endswith(extension):
            return extension

    supported_extensions = ", ".join(
        sorted(SUPPORTED_FILE_TYPES)
    )

    raise RAGUnsupportedFileTypeError(
        "Unsupported knowledge file type. "
        f"Allowed extensions: {supported_extensions}."
    )


def _validate_file_size(
    file_bytes: bytes,
) -> None:
    """Validate upload size before parsing."""

    if not file_bytes:
        raise RAGFileExtractionError(
            "Uploaded file is empty."
        )

    if len(file_bytes) > settings.rag_max_upload_bytes:
        maximum_megabytes = (
            settings.rag_max_upload_bytes
            / 1024
            / 1024
        )

        raise RAGFileTooLargeError(
            "Uploaded file exceeds the configured limit "
            f"of {maximum_megabytes:.1f} MB."
        )


def _extract_text_file(
    file_bytes: bytes,
) -> tuple[str, dict[str, object]]:
    """Decode a TXT or Markdown file."""

    if b"\x00" in file_bytes:
        raise RAGFileExtractionError(
            "The uploaded text file appears to contain "
            "binary data."
        )

    encoding_candidates = (
        "utf-8-sig",
        "utf-8",
        "utf-16",
        "cp1252",
    )

    for encoding in encoding_candidates:
        try:
            text = file_bytes.decode(
                encoding
            )

            return text, {
                "extractor": "text_decoder",
                "encoding": encoding,
            }

        except UnicodeDecodeError:
            continue

    raise RAGFileExtractionError(
        "The uploaded text file encoding is unsupported."
    )


def _extract_pdf(
    file_bytes: bytes,
) -> tuple[str, dict[str, object]]:
    """Extract text from a text-based PDF."""

    if not file_bytes.startswith(b"%PDF-"):
        raise RAGFileExtractionError(
            "The uploaded file is not a valid PDF."
        )

    try:
        reader = PdfReader(
            BytesIO(file_bytes),
            strict=False,
        )

    except (
        PdfReadError,
        ValueError,
    ) as exc:
        raise RAGFileExtractionError(
            "The PDF file could not be opened."
        ) from exc

    if reader.is_encrypted:
        try:
            decrypt_result = reader.decrypt("")
        except Exception as exc:
            raise RAGFileExtractionError(
                "Password-protected PDFs are not supported."
            ) from exc

        if decrypt_result == 0:
            raise RAGFileExtractionError(
                "Password-protected PDFs are not supported."
            )

    page_count = len(reader.pages)

    if page_count > settings.rag_max_pdf_pages:
        raise RAGFileExtractionError(
            "PDF exceeds the configured page limit "
            f"of {settings.rag_max_pdf_pages} pages."
        )

    page_sections: list[str] = []
    pages_with_text = 0

    for page_number, page in enumerate(
        reader.pages,
        start=1,
    ):
        try:
            page_text = (
                page.extract_text()
                or ""
            ).strip()

        except Exception as exc:
            raise RAGFileExtractionError(
                f"Text extraction failed on PDF page "
                f"{page_number}."
            ) from exc

        if not page_text:
            continue

        pages_with_text += 1

        page_sections.append(
            f"Page {page_number}\n{page_text}"
        )

    if not page_sections:
        raise RAGFileExtractionError(
            "No text could be extracted from the PDF. "
            "Scanned-image PDFs require OCR, which is "
            "not enabled in this ingestion step."
        )

    return "\n\n".join(page_sections), {
        "extractor": "pypdf",
        "page_count": page_count,
        "pages_with_text": pages_with_text,
    }


def _extract_docx(
    file_bytes: bytes,
) -> tuple[str, dict[str, object]]:
    """Extract paragraphs and tables from a DOCX file."""

    _validate_docx_archive(
        file_bytes
    )

    try:
        document = Document(
            BytesIO(file_bytes)
        )

    except (
        PackageNotFoundError,
        ValueError,
        BadZipFile,
    ) as exc:
        raise RAGFileExtractionError(
            "The DOCX file could not be opened."
        ) from exc

    content_blocks: list[str] = []
    paragraph_count = 0
    table_count = 0

    for block in document.iter_inner_content():
        if isinstance(block, Paragraph):
            paragraph_text = block.text.strip()

            if paragraph_text:
                paragraph_count += 1
                content_blocks.append(
                    paragraph_text
                )

            continue

        if isinstance(block, Table):
            table_text = _extract_table_text(
                block
            )

            if table_text:
                table_count += 1
                content_blocks.append(
                    table_text
                )

    if not content_blocks:
        raise RAGFileExtractionError(
            "No text could be extracted from the DOCX file."
        )

    core_title = (
        document.core_properties.title
        or ""
    ).strip()

    return "\n\n".join(content_blocks), {
        "extractor": "python-docx",
        "paragraph_count": paragraph_count,
        "table_count": table_count,
        "document_title": core_title or None,
    }


def _validate_docx_archive(
    file_bytes: bytes,
) -> None:
    """Reject malformed or excessively expanded DOCX archives."""

    try:
        with ZipFile(
            BytesIO(file_bytes)
        ) as archive:
            members = archive.infolist()

            uncompressed_size = sum(
                member.file_size
                for member in members
            )

            if (
                uncompressed_size
                > settings.rag_max_docx_uncompressed_bytes
            ):
                raise RAGFileExtractionError(
                    "DOCX expanded content exceeds the "
                    "configured safety limit."
                )

            member_names = {
                member.filename
                for member in members
            }

            if "[Content_Types].xml" not in member_names:
                raise RAGFileExtractionError(
                    "The uploaded file is not a valid DOCX."
                )

            if "word/document.xml" not in member_names:
                raise RAGFileExtractionError(
                    "The DOCX does not contain a main document."
                )

    except BadZipFile as exc:
        raise RAGFileExtractionError(
            "The uploaded file is not a valid DOCX archive."
        ) from exc


def _extract_table_text(
    table: Table,
) -> str:
    """Convert a Word table into readable row text."""

    row_texts: list[str] = []

    for row in table.rows:
        cells: list[str] = []

        for cell in row.cells:
            cell_text = " ".join(
                cell.text.split()
            )

            if (
                cell_text
                and (
                    not cells
                    or cells[-1] != cell_text
                )
            ):
                cells.append(
                    cell_text
                )

        if cells:
            row_texts.append(
                " | ".join(cells)
            )

    return "\n".join(
        row_texts
    )


def _normalize_extracted_text(
    text: str,
) -> str:
    """Normalize line endings and excessive blank lines."""

    normalized_text = (
        text
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\x00", "")
    )

    normalized_lines = [
        line.rstrip()
        for line in normalized_text.split("\n")
    ]

    normalized_text = "\n".join(
        normalized_lines
    ).strip()

    normalized_text = re.sub(
        r"\n{4,}",
        "\n\n\n",
        normalized_text,
    )

    return normalized_text
