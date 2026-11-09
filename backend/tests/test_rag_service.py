"""Unit and integration tests for Agricultural RAG Service, chunker, and vector store."""

import math
import pytest
from app.knowledge_base.indexer import SentenceAwareChunker, CorpusLoader
from app.services.rag_service import (
    RAGService,
    MultilingualEmbeddingFunction,
    get_rag_service,
)


def test_sentence_aware_chunker_basic() -> None:
    chunker = SentenceAwareChunker(min_chunk_size=100, max_chunk_size=300, overlap_size=50)
    text = (
        "गेहूं की फसल में पीला रतुआ एक गंभीर रोग है। "
        "यह पक्सीनिया स्ट्राइफोर्मिस कवक द्वारा फैलता है। "
        "इसके लक्षण पत्तियों पर पीले रंग की धारियों के रूप में दिखते हैं। "
        "हाथ लगाने पर पीला पाउडर उंगलियों पर चिपक जाता है। "
        "रोकथाम के लिए प्रोपिकोनाजोल 25% EC का 1 मिली प्रति लीटर की दर से छिड़काव करें।"
    )
    sentences = chunker.split_into_sentences(text)
    assert len(sentences) >= 4
    for s in sentences:
        assert len(s.strip()) > 0

    pub = {"publication_id": "test_pub", "title": "Test Title", "year": 2024}
    sec = {"section_id": "test_sec", "heading": "Heading", "content": text}
    chunks = chunker.chunk_section(pub, sec)
    assert len(chunks) >= 1
    for chunk in chunks:
        assert len(chunk.content) <= 350
        assert chunk.metadata["publication_id"] == "test_pub"


def test_corpus_loader_loads_all_publications() -> None:
    loader = CorpusLoader()
    pubs = loader.load_publications()
    assert len(pubs) == 8
    pub_ids = [p["publication_id"] for p in pubs]
    assert "icar_wheat_2024" in pub_ids
    assert "icar_rice_2024" in pub_ids
    assert "cibrc_pesticides_2023" in pub_ids
    assert "emergency_advisories_2024" in pub_ids


def test_deterministic_fallback_embedder_unit_norm() -> None:
    embedder = MultilingualEmbeddingFunction()
    texts = [
        "गेहूं में पीला रतुआ के लक्षण और उपचार",
        "सरसों में माहू कीट नियंत्रण",
        "Weather forecast for Varanasi",
    ]
    vectors = embedder(texts)
    assert len(vectors) == 3
    for vec in vectors:
        assert len(vec) == 384
        norm = math.sqrt(sum(x * x for x in vec))
        assert abs(norm - 1.0) < 1e-3, f"Vector norm {norm} is not unit normalized"


def test_rag_service_initialization_and_count() -> None:
    rag = get_rag_service()
    assert rag is not None
    assert rag.collection is not None
    assert rag.is_healthy()
    count = rag.collection.count()
    assert count >= 8, f"Expected at least 8 chunks, got {count}"


def test_rag_service_retrieval_wheat_yellow_rust() -> None:
    rag = get_rag_service()
    results = rag.query(text="गेहूं की फसल में पीला रतुआ के लिए क्या उपाय करें?", top_k=3)
    assert len(results) >= 1
    top_doc = results[0]
    assert "प्रोपिकोनाजोल" in top_doc.content or "yellow rust" in top_doc.content.lower() or "रतुआ" in top_doc.content
    assert top_doc.crop == "Wheat"


def test_rag_service_retrieval_banned_chemicals() -> None:
    rag = get_rag_service()
    results = rag.query(text="प्रतिबंधित कीटनाशक मोनोक्रोटोफॉस और एंडोसल्फान", top_k=2)
    assert len(results) >= 1
    found_cibrc = any("CIBRC" in r.authority or "प्रतिबंधित" in r.content for r in results)
    assert found_cibrc


def test_rag_service_citation_formatting() -> None:
    rag = get_rag_service()
    results = rag.query(text="गेहूं में खरपतवार नियंत्रण", top_k=2)
    citations = rag.format_citations(results)
    assert isinstance(citations, list)
    if citations:
        c = citations[0]
        assert "title" in c and len(c["title"]) > 0
        assert "authority" in c and len(c["authority"]) > 0
        assert "year" in c and isinstance(c["year"], int)


def test_rag_service_unknown_topic_context_flag() -> None:
    rag = get_rag_service()
    # Query completely outside Indian agriculture corpus
    result = rag.retrieve_grounded_context("जापानी अंतरिक्ष उपग्रह रॉकेट प्रक्षेपण प्रणाली")
    assert not result.found_match or len(result.chunks) == 0
