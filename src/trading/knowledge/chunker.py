"""Text chunking utilities with configurable overlap."""

from __future__ import annotations


def chunk_text(
    text: str,
    chunk_size: int = 500,
    overlap: int = 50,
) -> list[str]:
    """Split text into overlapping chunks by character count.

    Splits the input text into chunks of ``chunk_size`` characters with
    ``overlap`` characters shared between consecutive chunks.  This
    preserves context across chunk boundaries.

    Args:
        text: The full text to split.
        chunk_size: Maximum number of characters per chunk.
        overlap: Number of characters to overlap between consecutive chunks.

    Returns:
        List of text chunks.

    Raises:
        ValueError: If chunk_size is not positive or overlap is negative
            or >= chunk_size.
    """
    if chunk_size <= 0:
        raise ValueError(f"chunk_size must be positive, got {chunk_size}")
    if overlap < 0:
        raise ValueError(f"overlap must be non-negative, got {overlap}")
    if overlap >= chunk_size:
        raise ValueError(
            f"overlap ({overlap}) must be less than chunk_size ({chunk_size})"
        )

    if not text:
        return []

    chunks: list[str] = []
    step = chunk_size - overlap
    start = 0

    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]

        # Only add non-whitespace-only chunks.
        if chunk.strip():
            chunks.append(chunk)

        # If we have consumed the entire text, stop.
        if end >= len(text):
            break

        start += step

    return chunks


def chunk_documents(
    documents: list[dict[str, str]],
    chunk_size: int = 500,
    overlap: int = 50,
) -> list[dict[str, str]]:
    """Chunk multiple documents while preserving metadata.

    Each document dict must contain at least a ``content`` key.  All
    other keys are carried forward as metadata on every chunk produced
    from that document.  A ``chunk_index`` key is added to each result
    entry.

    Args:
        documents: List of document dicts with at least ``content``.
        chunk_size: Maximum number of characters per chunk.
        overlap: Number of characters to overlap between consecutive chunks.

    Returns:
        List of chunk dicts, each containing the original metadata plus
        ``content`` (the chunk text) and ``chunk_index``.
    """
    chunked: list[dict[str, str]] = []

    for doc in documents:
        content = doc.get("content", "")
        if not content:
            continue

        metadata = {k: v for k, v in doc.items() if k != "content"}
        text_chunks = chunk_text(content, chunk_size=chunk_size, overlap=overlap)

        for index, chunk_content in enumerate(text_chunks):
            chunked.append({
                "content": chunk_content,
                "chunk_index": index,
                **metadata,
            })

    return chunked
