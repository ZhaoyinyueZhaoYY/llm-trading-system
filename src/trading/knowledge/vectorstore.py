"""ChromaDB-based vector store for document embeddings."""

from __future__ import annotations

import logging
from typing import Any

import chromadb
from chromadb.api.types import EmbeddingFunction, Documents, Embeddings
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

DEFAULT_EMBEDDING_MODEL = "shibing624/text2vec-base-chinese"


class SentenceTransformerEmbeddingFunction(EmbeddingFunction[Documents]):
    """ChromaDB-compatible embedding function wrapping sentence-transformers."""

    def __init__(self, model_name: str) -> None:
        self._model = SentenceTransformer(model_name)

    def __call__(self, input: Documents) -> Embeddings:
        """Embed a list of documents."""
        embeddings = self._model.encode(input, show_progress_bar=False)
        return embeddings.tolist()  # type: ignore[return-value]


class KnowledgeVectorStore:
    """Vector store backed by ChromaDB with sentence-transformer embeddings.

    Provides methods to add document chunks, perform similarity search,
    and manage the underlying ChromaDB collection.
    """

    def __init__(
        self,
        persist_dir: str,
        collection_name: str,
        embedding_model: str = DEFAULT_EMBEDDING_MODEL,
    ) -> None:
        """Initialize the vector store.

        Args:
            persist_dir: Directory for ChromaDB persistent storage.
            collection_name: Name of the ChromaDB collection.
            embedding_model: Name of the sentence-transformers model to use.
        """
        self._embedding_fn = SentenceTransformerEmbeddingFunction(embedding_model)
        self._client = chromadb.PersistentClient(path=persist_dir)
        self._collection = self._client.get_or_create_collection(
            name=collection_name,
            embedding_function=self._embedding_fn,  # type: ignore[arg-type]
        )
        logger.info(
            "Initialized KnowledgeVectorStore: collection=%s, persist_dir=%s",
            collection_name,
            persist_dir,
        )

    def add_documents(self, chunks: list[dict[str, Any]]) -> None:
        """Add document chunks to the collection.

        Each chunk dict must contain at least ``content`` (the text) and
        may include ``source`` and other metadata.  An ``id`` key is
        auto-generated if not present.

        Args:
            chunks: List of chunk dicts to add.
        """
        if not chunks:
            return

        ids: list[str] = []
        documents: list[str] = []
        metadatas: list[dict[str, Any]] = []

        for i, chunk in enumerate(chunks):
            chunk_id = chunk.get("id", f"chunk_{self._collection.count() + i}")
            ids.append(str(chunk_id))
            documents.append(chunk["content"])

            metadata = {k: v for k, v in chunk.items() if k not in ("content", "id")}
            # ChromaDB metadata values must be str, int, float, or bool.
            sanitized: dict[str, Any] = {}
            for key, value in metadata.items():
                if isinstance(value, (str, int, float, bool)):
                    sanitized[key] = value
                else:
                    sanitized[key] = str(value)
            metadatas.append(sanitized)

        self._collection.add(ids=ids, documents=documents, metadatas=metadatas)
        logger.info("Added %d chunks to collection", len(chunks))

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        """Search for documents similar to the query.

        Args:
            query: The search query text.
            top_k: Maximum number of results to return.

        Returns:
            List of result dicts, each containing:
                - content: The document text.
                - source: The source path (if available).
                - distance: The similarity distance (lower is more similar).
        """
        if self._collection.count() == 0:
            return []

        results = self._collection.query(
            query_texts=[query],
            n_results=min(top_k, self._collection.count()),
        )

        documents = results.get("documents", [[]])[0]
        distances = results.get("distances", [[]])[0]
        metadatas = results.get("metadatas", [[]])[0]

        search_results: list[dict[str, Any]] = []
        for doc, dist, meta in zip(documents, distances, metadatas):
            search_results.append({
                "content": doc,
                "source": meta.get("source", "unknown"),
                "distance": dist,
            })

        return search_results

    def get_collection_stats(self) -> dict[str, Any]:
        """Return statistics about the collection.

        Returns:
            Dict with ``count`` (number of documents in the collection).
        """
        return {"count": self._collection.count()}

    def clear(self) -> None:
        """Remove all documents from the collection.

        Deletes the collection and recreates it with the same
        embedding function and name.
        """
        name = self._collection.name
        self._client.delete_collection(name)
        self._collection = self._client.get_or_create_collection(
            name=name,
            embedding_function=self._embedding_fn,  # type: ignore[arg-type]
        )
        logger.info("Cleared collection: %s", name)
