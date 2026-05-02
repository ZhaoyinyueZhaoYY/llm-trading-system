"""Ingest knowledge documents (PDF/MD) into ChromaDB vector store."""
import asyncio
import argparse
from pathlib import Path

from trading.config.loader import load_config
from trading.knowledge.loader import load_directory
from trading.knowledge.chunker import chunk_documents
from trading.knowledge.vectorstore import KnowledgeVectorStore


async def main():
    parser = argparse.ArgumentParser(description="Ingest knowledge documents")
    parser.add_argument("--dir", type=str, default="./knowledge_docs", help="Documents directory")
    parser.add_argument("--config", type=str, default=None, help="Config file path")
    parser.add_argument("--clear", action="store_true", help="Clear existing data first")
    args = parser.parse_args()

    config = load_config(args.config)
    store = KnowledgeVectorStore(
        persist_dir=config.knowledge.vector_db_path,
        collection_name=config.knowledge.collection_name,
        embedding_model=config.knowledge.embedding_model,
    )

    if args.clear:
        store.clear()
        print("Cleared existing knowledge base")

    # Load documents
    docs = load_directory(args.dir)
    print(f"Loaded {len(docs)} documents")

    # Chunk documents
    chunks = chunk_documents(docs, config.knowledge.chunk_size, config.knowledge.chunk_overlap)
    print(f"Created {len(chunks)} chunks")

    # Add to vector store
    store.add_documents(chunks)
    stats = store.get_collection_stats()
    print(f"Knowledge base now has {stats['count']} documents")


if __name__ == "__main__":
    asyncio.run(main())
