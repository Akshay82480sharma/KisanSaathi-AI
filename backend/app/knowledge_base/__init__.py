"""Curated Agricultural Knowledge Base Package for KisanSaathi-AI."""

from app.knowledge_base.indexer import (
    CorpusLoader,
    SentenceAwareChunker,
    index_knowledge_base,
)

__all__ = [
    "CorpusLoader",
    "SentenceAwareChunker",
    "index_knowledge_base",
]
