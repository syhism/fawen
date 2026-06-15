import sys
import os
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.knowledge_base import KnowledgeBase, LawChunk
from backend.retriever import BM25Retriever, SearchResult
from backend.reader import RuleBasedReader
from backend.config import CORPUS_PATH


@pytest.fixture(scope="module")
def kb():
    k = KnowledgeBase(CORPUS_PATH)
    k.load()
    return k


@pytest.fixture(scope="module")
def retriever(kb):
    r = BM25Retriever(kb)
    r._build_index()
    return r


@pytest.fixture(scope="module")
def reader():
    return RuleBasedReader()


class TestKeywordExtraction:
    def test_extracts_keywords_from_question(self, reader):
        keywords = reader._extract_keywords("上海养狗要办什么证")
        assert len(keywords) > 0

    def test_removes_stopwords(self, reader):
        keywords = reader._extract_keywords("的了吗呢什么")
        assert "的" not in keywords
        assert "了" not in keywords

    def test_empty_question(self, reader):
        keywords = reader._extract_keywords("")
        assert keywords == []


class TestExtractFromSingleChunk:
    def test_extract_from_one_result(self, reader, retriever):
        results = retriever.search("养犬登记证", top_k=1)
        extracted = reader.extract("养犬登记证", results)
        assert "answer" in extracted
        assert len(extracted["answer"]) > 0
        assert "source" in extracted

    def test_single_chunk_has_answer(self, reader, retriever):
        results = retriever.search("环境保护", top_k=1)
        extracted = reader.extract("环境保护", results)
        assert extracted["answer"] != "未找到相关法律条文，请尝试更换关键词或调整问题。"


class TestExtractFromMultipleChunks:
    def test_extract_from_multiple(self, reader, retriever):
        results = retriever.search("交通管理处罚", top_k=5)
        extracted = reader.extract("交通管理处罚", results)
        assert "answer" in extracted
        assert "source" in extracted
        assert "references" in extracted

    def test_references_count(self, reader, retriever):
        results = retriever.search("城市管理", top_k=10)
        extracted = reader.extract("城市管理", results)
        assert len(extracted["references"]) <= 3


class TestEmptyResults:
    def test_empty_results_returns_fallback(self, reader):
        extracted = reader.extract("测试问题", [])
        assert extracted["answer"] == "未找到相关法律条文，请尝试更换关键词或调整问题。"
        assert extracted["source"] is None
        assert extracted["references"] == []
        assert extracted["confidence"] == 0.0


class TestAnswerContainsSource:
    def test_source_has_law_name(self, reader, retriever):
        results = retriever.search("养犬")
        extracted = reader.extract("养犬", results)
        if extracted["source"]:
            assert "law_name" in extracted["source"]
            assert len(extracted["source"]["law_name"]) > 0

    def test_source_has_topic(self, reader, retriever):
        results = retriever.search("环境保护")
        extracted = reader.extract("环境保护", results)
        if extracted["source"]:
            assert "topic" in extracted["source"]

    def test_source_has_level(self, reader, retriever):
        results = retriever.search("物业管理")
        extracted = reader.extract("物业管理", results)
        if extracted["source"]:
            assert "level" in extracted["source"]


class TestArticleLocation:
    def test_article_field_present(self, reader, retriever):
        results = retriever.search("处罚规定")
        extracted = reader.extract("处罚规定", results)
        if extracted["source"]:
            assert "article" in extracted["source"]

    def test_confidence_in_range(self, reader, retriever):
        results = retriever.search("食品")
        extracted = reader.extract("食品安全相关法规", results)
        assert 0.0 <= extracted["confidence"] <= 1.0
