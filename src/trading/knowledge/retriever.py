"""High-level retriever combining vector search with LLM context formatting."""

from __future__ import annotations

import logging

from trading.knowledge.vectorstore import KnowledgeVectorStore
from trading.llm.base import BaseLLMProvider

logger = logging.getLogger(__name__)

# Approximate characters per token for context budget estimation.
CHARS_PER_TOKEN = 4


class KnowledgeRetriever:
    """Retrieves relevant knowledge from a vector store.

    Combines ChromaDB similarity search with token-aware context
    assembly for feeding into an LLM prompt.
    """

    def __init__(
        self,
        vector_store: KnowledgeVectorStore,
        llm_provider: BaseLLMProvider,
        top_k: int = 5,
    ) -> None:
        """Initialize the retriever.

        Args:
            vector_store: The vector store to search against.
            llm_provider: LLM provider (reserved for future reranking).
            top_k: Default number of results to retrieve.
        """
        self._vector_store = vector_store
        self._llm_provider = llm_provider
        self._top_k = top_k

    def retrieve(self, query: str) -> list[str]:
        """Search the vector store and return top-k document contents.

        Args:
            query: The search query.

        Returns:
            List of document content strings, ordered by relevance.
        """
        results = self._vector_store.search(query, top_k=self._top_k)
        return [result["content"] for result in results]

    def retrieve_with_context(
        self,
        query: str,
        max_tokens: int = 3000,
    ) -> str:
        """Retrieve documents and concatenate them as LLM context.

        Fetches documents from the vector store and concatenates them
        until the estimated token budget is exhausted.  Each document
        is wrapped with its source attribution.

        Args:
            query: The search query.
            max_tokens: Maximum approximate tokens for the context.

        Returns:
            Formatted context string ready to be inserted into an LLM
            prompt.  Returns an empty string if no results are found.
        """
        results = self._vector_store.search(query, top_k=self._top_k)
        if not results:
            return ""

        max_chars = max_tokens * CHARS_PER_TOKEN
        sections: list[str] = []
        total_chars = 0

        for result in results:
            source = result.get("source", "unknown")
            content = result["content"]

            section = f"[Source: {source}]\n{content}"

            # Stop if adding this section would exceed the budget.
            if total_chars + len(section) > max_chars and sections:
                break

            sections.append(section)
            total_chars += len(section)

        context = "\n\n---\n\n".join(sections)
        logger.debug(
            "Assembled context: %d sections, ~%d chars (query=%s)",
            len(sections),
            len(context),
            query[:50],
        )
        return context
