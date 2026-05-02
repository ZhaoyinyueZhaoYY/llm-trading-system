"""Document loader for PDF and Markdown files."""

from __future__ import annotations

import logging
from pathlib import Path

import fitz  # PyMuPDF

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".pdf", ".md", ".markdown"}


def load_pdf(file_path: str) -> str:
    """Extract text from a PDF file using PyMuPDF.

    Args:
        file_path: Path to the PDF file.

    Returns:
        Extracted text content as a single string.

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If the file is not a PDF.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"PDF file not found: {file_path}")
    if path.suffix.lower() != ".pdf":
        raise ValueError(f"Expected a PDF file, got: {path.suffix}")

    doc = fitz.open(str(path))
    try:
        pages = [page.get_text() for page in doc]
        return "\n\n".join(pages)
    finally:
        doc.close()


def load_markdown(file_path: str) -> str:
    """Read a Markdown file as plain text.

    Args:
        file_path: Path to the Markdown file.

    Returns:
        File content as a string.

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If the file is not a Markdown file.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Markdown file not found: {file_path}")
    if path.suffix.lower() not in {".md", ".markdown"}:
        raise ValueError(f"Expected a Markdown file, got: {path.suffix}")

    return path.read_text(encoding="utf-8")


def load_directory(dir_path: str) -> list[dict[str, str]]:
    """Load all PDF and Markdown files from a directory.

    Scans the directory (non-recursively) for files with supported
    extensions and returns their content along with metadata.

    Args:
        dir_path: Path to the directory to scan.

    Returns:
        List of dictionaries, each containing:
            - content: The extracted text content.
            - source: The file path as a string.
            - type: The file type ("pdf" or "markdown").

    Raises:
        FileNotFoundError: If the directory does not exist.
        NotADirectoryError: If the path is not a directory.
    """
    directory = Path(dir_path)
    if not directory.exists():
        raise FileNotFoundError(f"Directory not found: {dir_path}")
    if not directory.is_dir():
        raise NotADirectoryError(f"Not a directory: {dir_path}")

    documents: list[dict[str, str]] = []

    for file_path in sorted(directory.iterdir()):
        if file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue

        file_type = "pdf" if file_path.suffix.lower() == ".pdf" else "markdown"

        try:
            if file_type == "pdf":
                content = load_pdf(str(file_path))
            else:
                content = load_markdown(str(file_path))

            documents.append({
                "content": content,
                "source": str(file_path),
                "type": file_type,
            })
        except Exception:
            logger.exception("Failed to load file: %s", file_path)

    return documents
