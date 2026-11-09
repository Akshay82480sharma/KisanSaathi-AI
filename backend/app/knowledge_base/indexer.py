"""Agricultural Knowledge Base Corpus Loader, Chunker, and Ingestion Indexer.

Processes curated ICAR, CIBRC, and Emergency publication JSONs, performs sentence-aware
chunking preserving agronomic chemical dosages and Hindi punctuation, and idempotently
indexes documents into persistent ChromaDB collections.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import json
import logging
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple

import chromadb

from app.core.config import Settings, get_settings

logger = logging.getLogger("kisansaathi.knowledge_base.indexer")

# Default paths
DATA_DIR = Path(__file__).resolve().parent / "data"


@dataclass
class IndexedChunk:
    """Represents an atomic, sentence-bounded knowledge base chunk."""

    chunk_id: str
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)


class SentenceAwareChunker:
    """Splits agricultural publication sections into semantically coherent chunks."""

    def __init__(
        self,
        min_chunk_size: int = 500,
        max_chunk_size: int = 800,
        overlap_size: int = 120,
    ) -> None:
        self.min_chunk_size = min_chunk_size
        self.max_chunk_size = max_chunk_size
        self.overlap_size = overlap_size
        # Delimiters: Hindi Purna Viram (।), English period (.), newlines, semicolons
        self.sentence_regex = re.compile(r"([^।.\n;!?]+[।.\n;!?]*)", re.UNICODE)

    def split_into_sentences(self, text: str) -> List[str]:
        """Split text into sentences while retaining punctuation."""
        raw_parts = self.sentence_regex.findall(text)
        sentences = [part.strip() for part in raw_parts if part.strip()]
        if not sentences and text.strip():
            sentences = [text.strip()]
        return sentences

    def chunk_section(
        self,
        publication: Dict[str, Any],
        section: Dict[str, Any],
    ) -> List[IndexedChunk]:
        """Chunk a single section into overlapping sentence-bounded segments."""
        content = section.get("content", "").strip()
        if not content:
            return []

        pub_id = publication.get("publication_id", "pub")
        sec_id = section.get("section_id", "sec")
        title = publication.get("title", "")
        short_title = publication.get("short_title", title)
        authority = publication.get("authority", "ICAR")
        division = publication.get("division", "")
        year = int(publication.get("year", 2024))
        crop = publication.get("crop", "General")
        crop_hi = publication.get("crop_hi", "")
        category = section.get("category", "advisory")
        language = section.get("language", "hi-en")
        source_url = publication.get("source_url", "")
        keywords = ", ".join(section.get("keywords", []))

        sentences = self.split_into_sentences(content)
        chunks: List[IndexedChunk] = []

        # If entire section content is under max_chunk_size, return single chunk
        if len(content) <= self.max_chunk_size:
            chunk_id = f"{pub_id}_{sec_id}_chk001"
            meta = {
                "chunk_id": chunk_id,
                "publication_id": pub_id,
                "section_id": sec_id,
                "title": title,
                "short_title": short_title,
                "authority": authority,
                "division": division,
                "year": year,
                "crop": crop,
                "crop_hi": crop_hi,
                "category": category,
                "language": language,
                "source_url": source_url,
                "keywords": keywords,
                "chunk_index": 0,
                "total_chunks": 1,
            }
            return [IndexedChunk(chunk_id=chunk_id, content=content, metadata=meta)]

        # Sliding window over sentences
        current_sentences: List[str] = []
        current_len = 0
        chunk_idx = 0

        for sentence in sentences:
            current_sentences.append(sentence)
            current_len += len(sentence) + 1

            if current_len >= self.min_chunk_size:
                chunk_text = " ".join(current_sentences)
                chunk_id = f"{pub_id}_{sec_id}_chk{chunk_idx + 1:03d}"
                meta = {
                    "chunk_id": chunk_id,
                    "publication_id": pub_id,
                    "section_id": sec_id,
                    "title": title,
                    "short_title": short_title,
                    "authority": authority,
                    "division": division,
                    "year": year,
                    "crop": crop,
                    "crop_hi": crop_hi,
                    "category": category,
                    "language": language,
                    "source_url": source_url,
                    "keywords": keywords,
                    "chunk_index": chunk_idx,
                    "total_chunks": 0,  # updated later
                }
                chunks.append(IndexedChunk(chunk_id=chunk_id, content=chunk_text, metadata=meta))
                chunk_idx += 1

                # Calculate overlap: retain trailing sentences up to overlap_size
                overlap_sentences: List[str] = []
                overlap_len = 0
                for s in reversed(current_sentences):
                    if overlap_len + len(s) + 1 <= self.overlap_size:
                        overlap_sentences.insert(0, s)
                        overlap_len += len(s) + 1
                    else:
                        break

                current_sentences = overlap_sentences
                current_len = sum(len(s) + 1 for s in current_sentences)

        # Trailing sentence remainder
        if current_sentences:
            chunk_text = " ".join(current_sentences)
            # Avoid duplicate if identical to last chunk
            if not chunks or chunks[-1].content != chunk_text:
                chunk_id = f"{pub_id}_{sec_id}_chk{chunk_idx + 1:03d}"
                meta = {
                    "chunk_id": chunk_id,
                    "publication_id": pub_id,
                    "section_id": sec_id,
                    "title": title,
                    "short_title": short_title,
                    "authority": authority,
                    "division": division,
                    "year": year,
                    "crop": crop,
                    "crop_hi": crop_hi,
                    "category": category,
                    "language": language,
                    "source_url": source_url,
                    "keywords": keywords,
                    "chunk_index": chunk_idx,
                    "total_chunks": 0,
                }
                chunks.append(IndexedChunk(chunk_id=chunk_id, content=chunk_text, metadata=meta))

        # Set total_chunks in metadata
        total = len(chunks)
        for c in chunks:
            c.metadata["total_chunks"] = total

        return chunks


class CorpusLoader:
    """Loads and parses all publication JSON documents from knowledge_base/data/."""

    def __init__(self, data_directory: Optional[Path] = None) -> None:
        self.data_dir = data_directory or DATA_DIR

    def load_publications(self) -> List[Dict[str, Any]]:
        """Find and load all valid publication JSON files."""
        if not self.data_dir.exists():
            logger.warning("Knowledge base data directory not found: %s", self.data_dir)
            return []

        publications: List[Dict[str, Any]] = []
        for json_file in sorted(self.data_dir.glob("*.json")):
            try:
                with open(json_file, "r", encoding="utf-8") as f:
                    pub_data = json.load(f)
                    publications.append(pub_data)
                    logger.debug("Loaded publication: %s (%s)", pub_data.get("title"), json_file.name)
            except Exception as exc:
                logger.error("Failed to load publication JSON %s: %s", json_file.name, exc)

        logger.info("Loaded %d publication files from %s", len(publications), self.data_dir)
        return publications

    def load_and_chunk_all(
        self,
        chunker: Optional[SentenceAwareChunker] = None,
    ) -> List[IndexedChunk]:
        """Load all publications and generate enriched chunk instances."""
        chunker = chunker or SentenceAwareChunker()
        publications = self.load_publications()
        all_chunks: List[IndexedChunk] = []

        for pub in publications:
            sections = pub.get("sections", [])
            for sec in sections:
                chunks = chunker.chunk_section(pub, sec)
                all_chunks.extend(chunks)

        logger.info(
            "Generated %d total chunks across %d publications",
            len(all_chunks),
            len(publications),
        )
        return all_chunks


def index_knowledge_base(
    settings: Optional[Settings] = None,
    data_dir: Optional[Path] = None,
    collection: Optional[Any] = None,
) -> int:
    """Ingest curated agricultural corpus into ChromaDB."""
    settings = settings or get_settings()
    loader = CorpusLoader(data_directory=data_dir)
    chunks = loader.load_and_chunk_all()

    if not chunks:
        logger.warning("No chunks found to index.")
        return 0

    # If collection is provided directly (e.g. from RAGService), use it
    if collection is None:
        from app.services.rag_service import MultilingualEmbeddingFunction

        persist_dir = Path(settings.CHROMA_PERSIST_DIRECTORY).resolve()
        persist_dir.mkdir(parents=True, exist_ok=True)

        embed_fn = MultilingualEmbeddingFunction(
            model_name=settings.EMBEDDING_MODEL_NAME,
            fallback_mode=(settings.INTEGRITY_MODE in ("test", "development")),
        )
        client = chromadb.PersistentClient(path=str(persist_dir))
        collection = client.get_or_create_collection(
            name=settings.CHROMA_COLLECTION_NAME,
            embedding_function=embed_fn,
            metadata={"hnsw:space": "cosine"},
        )

    # Batch upsert into ChromaDB
    batch_size = 100
    total_upserted = 0

    for i in range(0, len(chunks), batch_size):
        batch = chunks[i : i + batch_size]
        ids = [c.chunk_id for c in batch]
        documents = [c.content for c in batch]
        metadatas = [c.metadata for c in batch]

        collection.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
        )
        total_upserted += len(batch)

    logger.info(
        "Successfully indexed %d chunks into ChromaDB collection '%s'",
        total_upserted,
        collection.name,
    )
    return total_upserted


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description="Index KisanSaathi-AI Agricultural Knowledge Base")
    parser.add_argument("--data-dir", type=str, default=None, help="Path to publications JSON folder")
    args = parser.parse_args()

    custom_data_dir = Path(args.data_dir) if args.data_dir else None
    count = index_knowledge_base(data_dir=custom_data_dir)
    print(f"Index complete: {count} chunks indexed.")
