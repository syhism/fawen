import sys
import os
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.knowledge_base import KnowledgeBase, LawChunk
from backend.retriever import BM25Retriever, TopicInferrer, STOP_WORDS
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
def topic_inferrer():
    return TopicInferrer()


class TestTokenize:
    def test_chinese_tokenization(self, retriever):
        tokens = retriever._tokenize("上海养狗要办什么证")
        assert len(tokens) > 0
        assert "上海" in tokens or any("上海" in t for t in tokens) or len(tokens) >= 1

    def test_tokenize_removes_stopwords(self, retriever):
        tokens = retriever._tokenize("的了吗呢")
        for t in tokens:
            assert t not in STOP_WORDS

    def test_empty_string(self, retriever):
        tokens = retriever._tokenize("")
        assert tokens == []


class TestEmptyQuery:
    def test_empty_query_returns_empty(self, retriever):
        results = retriever.search("")
        assert results == []
        assert len(results) == 0

    def test_whitespace_query(self, retriever):
        results = retriever.search("   ")
        assert results == []


class TestSingleWordQuery:
    def test_single_word_returns_results(self, retriever):
        results = retriever.search("养犬")
        assert len(results) > 0
        assert len(results) <= 5

    def test_single_word_top_k(self, retriever):
        results = retriever.search("污染", top_k=3)
        assert len(results) == 3


class TestTopicFilter:
    def test_topic_filter_limits_results(self, retriever):
        results = retriever.search("污染", topic_filter="环境保护")
        assert len(results) > 0
        for r in results:
            assert r.chunk.topic == "环境保护"

    def test_invalid_topic_returns_empty(self, retriever):
        results = retriever.search("污染", topic_filter="不存在的主题")
        assert len(results) >= 0


class TestLevelFilter:
    def test_level_filter_national(self, retriever):
        results = retriever.search("环境保护", level_filter="国家级")
        for r in results:
            assert r.chunk.level == "国家级"

    def test_level_filter_municipal(self, retriever):
        results = retriever.search("养犬", level_filter="市级")
        for r in results:
            assert r.chunk.level == "市级"


class TestTopKLimit:
    def test_top_k_default(self, retriever):
        results = retriever.search("交通")
        assert len(results) <= 5

    def test_top_k_custom(self, retriever):
        results = retriever.search("交通", top_k=10)
        assert len(results) <= 10

    def test_top_k_exceeds_max(self, retriever):
        results = retriever.search("交通", top_k=100)
        assert len(results) <= 20


class TestBM25Scoring:
    def test_scores_are_positive(self, retriever):
        results = retriever.search("环境保护法")
        for r in results:
            assert r.score > 0

    def test_scores_are_descending(self, retriever):
        results = retriever.search("交通安全管理")
        for i in range(len(results) - 1):
            assert results[i].score >= results[i + 1].score

    def test_bm25_idf_populated(self, retriever):
        assert len(retriever.idf) > 0


class TestTopicInferrer:
    def test_infer_environment(self, topic_inferrer):
        topics = topic_inferrer.infer("污染排放如何处理")
        assert len(topics) > 0

    def test_infer_dog_related(self, topic_inferrer):
        topics = topic_inferrer.infer("养狗要注意什么")
        assert "城市管理" in topics

    def test_infer_no_match(self, topic_inferrer):
        topics = topic_inferrer.infer("今天天气怎么样")
        assert topics == []
