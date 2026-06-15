import sys
import os
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.knowledge_base import KnowledgeBase
from backend.retriever import BM25Retriever, SearchResult
from backend.reader import ReaderManager, RuleBasedReader
from backend.config import CORPUS_PATH

_transformer_available = None


def _check_transformers():
    global _transformer_available
    if _transformer_available is None:
        try:
            import transformers
            import torch
            _transformer_available = True
        except ImportError:
            _transformer_available = False
    return _transformer_available


@pytest.fixture(scope="module")
def kb():
    k = KnowledgeBase(CORPUS_PATH)
    k.load()
    return k


@pytest.fixture(scope="module")
def bm25(kb):
    r = BM25Retriever(kb)
    r._build_index()
    return r


@pytest.fixture(scope="module")
def reader_manager():
    return ReaderManager()


class TestReaderManager:
    def test_extract_rule_mode(self, reader_manager, bm25):
        results = bm25.search("\u517b\u72ac", top_k=3)
        extracted = reader_manager.extract("\u517b\u72ac", results, reader_mode="rule")
        assert "answer" in extracted
        assert len(extracted["answer"]) > 0
        assert "confidence" in extracted

    def test_rule_mode_is_default(self, reader_manager, bm25):
        results = bm25.search("\u4ea4\u901a\u7ba1\u7406", top_k=5)
        extracted = reader_manager.extract("\u4ea4\u901a\u7ba1\u7406", results)
        assert "answer" in extracted

    def test_empty_results_rule(self, reader_manager):
        extracted = reader_manager.extract("\u6d4b\u8bd5", [], reader_mode="rule")
        assert extracted["answer"] == "\u672a\u627e\u5230\u76f8\u5173\u6cd5\u5f8b\u6761\u6587\uff0c\u8bf7\u5c1d\u8bd5\u66f4\u6362\u5173\u952e\u8bcd\u6216\u8c03\u6574\u95ee\u9898\u3002"

    @pytest.mark.skipif(not _check_transformers(), reason="transformers/torch not available")
    def test_mrc_mode_falls_back_on_low_confidence(self, reader_manager, bm25):
        results = bm25.search("\u517b\u72ac", top_k=3)
        extracted = reader_manager.extract("\u517b\u72ac", results, reader_mode="mrc")
        assert "answer" in extracted
        assert isinstance(extracted["confidence"], (int, float))

    @pytest.mark.skipif(not _check_transformers(), reason="transformers/torch not available")
    def test_mrc_mode_with_empty_results(self, reader_manager):
        extracted = reader_manager.extract("\u6d4b\u8bd5", [], reader_mode="mrc")
        assert extracted["confidence"] == 0.0

    def test_release_mrc_no_error(self, reader_manager):
        reader_manager.release_mrc()
        assert reader_manager._mrc_reader is None


class TestMRCReaderImport:
    @pytest.mark.skipif(not _check_transformers(), reason="transformers/torch not available")
    def test_mrc_reader_import(self):
        from backend.processors.mrc_reader import MRCReader
        reader = MRCReader()
        assert reader is not None
        assert reader.model_name is not None


class TestRuleBasedReaderBackwardsCompat:
    def test_rule_based_reader_still_works(self, bm25):
        reader = RuleBasedReader()
        results = bm25.search("\u517b\u72ac", top_k=5)
        extracted = reader.extract("\u517b\u72ac", results)
        assert "answer" in extracted
        assert "source" in extracted
        assert "references" in extracted
        assert "confidence" in extracted
