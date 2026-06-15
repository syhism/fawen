import logging
import re
from abc import ABC, abstractmethod
from typing import List, Dict, Optional, Tuple

import jieba

from .retriever import SearchResult, STOP_WORDS, expand_query
from .config import LAW_NAME_MATCH_BOOST, PROCEDURAL_INTENT_SIGNALS

logger = logging.getLogger("fawen.reader")


class BaseReader(ABC):
    @abstractmethod
    def extract(
        self,
        question: str,
        search_results: List[SearchResult],
    ) -> Dict:
        ...


class RuleBasedReader(BaseReader):

    def extract(
        self,
        question: str,
        search_results: List[SearchResult],
    ) -> Dict:
        if not search_results:
            return {
                "answer": "未找到相关法律条文，请尝试更换关键词或调整问题。",
                "source": None,
                "references": [],
                "confidence": 0.0,
            }

        keywords = self._extract_keywords(question)

        scored_chunks = self._score_chunks(keywords, search_results)

        best_result = scored_chunks[0] if scored_chunks else search_results[0]

        is_procedural = self._detect_is_procedural(question)
        answer_text = self._locate_answer(best_result.chunk.text, keywords,
                                          is_procedural=is_procedural)

        source_info = {
            "law_name": best_result.stem,
            "article": best_result.chunk.article,
            "chapter": best_result.chunk.chapter,
            "level": best_result.chunk.level,
            "topic": best_result.chunk.topic,
            "year": best_result.chunk.year,
            "exact_text": best_result.chunk.text,
        }

        references = []
        for r in scored_chunks[1:4]:
            references.append({
                "law_name": r.stem,
                "article": r.chunk.article,
                "text_snippet": r.chunk.text[:200] + ("..." if len(r.chunk.text) > 200 else ""),
                "topic": r.chunk.topic,
                "level": r.chunk.level,
            })

        confidence = self._calc_confidence(keywords, answer_text, best_result.score)

        return {
            "answer": answer_text,
            "source": source_info,
            "references": references,
            "confidence": confidence,
        }

    def _extract_keywords(self, question: str) -> List[str]:
        # 使用扩展后的查询分词，使同义词（如「养犬」）也能作为关键词参与匹配
        expanded = expand_query(question)
        words = jieba.lcut(expanded)
        keywords = [w.strip() for w in words if w.strip() and w.strip() not in STOP_WORDS]
        keywords = [w for w in keywords if len(w) >= 1]
        return keywords

    def _score_chunks(
        self,
        keywords: List[str],
        search_results: List[SearchResult],
    ) -> List[SearchResult]:
        scored: List[Tuple[SearchResult, float]] = []
        for sr in search_results:
            text = sr.chunk.text
            kw_score = 0.0
            for kw in keywords:
                if kw in text:
                    kw_score += 1.0
                else:
                    for ch in kw:
                        if ch in text:
                            kw_score += 0.1
            # 法律名称匹配加权：查询关键词命中法律名称时给予显著加分
            # 例如：「养犬」命中 stem「上海市养犬管理条例（2016）」→ +2.0
            law_name_score = 0.0
            stem = sr.stem
            for kw in keywords:
                if kw in stem:
                    law_name_score += LAW_NAME_MATCH_BOOST
            article_bonus = 0.0
            if sr.chunk.article and sr.chunk.article.strip():
                article_bonus = 0.3
            # 调整权重：降低 BM25 分数比重，增加法律名称匹配和关键词匹配比重
            combined = sr.score * 0.5 + kw_score * 0.2 + law_name_score * 0.2 + article_bonus * 0.1
            scored.append((sr, combined))

        scored.sort(key=lambda x: x[1], reverse=True)
        return [s[0] for s in scored]

    PROCEUDURAL_SENTENCE_SIGNALS = [
        "应当", "可以", "不得", "禁止", "必须", "需要",
        "申请", "登记", "提交", "办理", "取得", "发放",
        "证明", "证书", "许可", "批准", "审核", "备案",
        "条件", "材料", "手续", "期限", "日内", "工作日",
    ]

    def _detect_is_procedural(self, question: str) -> bool:
        """检测查询是否为行政许可/办事流程类问题。

        支持两种检测方式：
        1. 直接关键词匹配（如「办证」「登记」「申请」等）
        2. 组合模式匹配（如「需要...什么证件」中间有其他词的情况）
        """
        # 直接关键词匹配
        for signal in PROCEDURAL_INTENT_SIGNALS:
            if signal in question:
                return True
        # 组合模式匹配：需要/怎么/如何 + 办/办理 + 证/证件/手续 等
        procedural_combos = [
            ("需要", "证"), ("需要", "证件"), ("需要", "手续"),
            ("怎么", "办"), ("怎么", "证"), ("怎么", "申请"),
            ("如何", "办"), ("如何", "证"), ("如何", "申请"),
            ("什么", "证"), ("什么", "手续"), ("什么", "材料"),
            ("哪些", "证"), ("哪些", "材料"),
            ("办", "证"), ("办", "手续"),
        ]
        for w1, w2 in procedural_combos:
            if w1 in question and w2 in question:
                return True
        return False

    def _locate_answer(self, text: str, keywords: List[str],
                       is_procedural: bool = False) -> str:
        sentences = re.split(r'[。；;]', text)
        sentences = [s.strip() for s in sentences if s.strip()]

        if len(sentences) <= 3:
            return "。".join(sentences) + "。"

        scored_sentences: List[Tuple[str, float]] = []
        for sent in sentences:
            score = 0.0
            for kw in keywords:
                if kw in sent:
                    score += 1.0
            # 程序性意图：偏好含「应当」「申请」「登记」等办事流程关键词的句子
            if is_procedural:
                for sig in self.PROCEUDURAL_SENTENCE_SIGNALS:
                    if sig in sent:
                        score += 0.5
            scored_sentences.append((sent, score))

        scored_sentences.sort(key=lambda x: x[1], reverse=True)
        top_sentences = [s for s, sc in scored_sentences if sc > 0][:3]

        if not top_sentences:
            return sentences[0] + "。"

        return "。".join(top_sentences) + "。"

    def _calc_confidence(self, keywords: List[str], answer: str, bm25_score: float) -> float:
        if not keywords:
            return 0.0
        hits = sum(1 for kw in keywords if kw in answer)
        kw_ratio = hits / len(keywords)
        bm25_norm = min(bm25_score / 20.0, 1.0)
        confidence = kw_ratio * 0.7 + bm25_norm * 0.3
        return round(min(confidence, 1.0), 2)


class ReaderManager:
    def __init__(self, rule_reader: Optional[RuleBasedReader] = None):
        self.rule_reader = rule_reader or RuleBasedReader()
        self._mrc_reader = None

    @property
    def mrc_reader(self):
        if self._mrc_reader is None:
            from .processors.mrc_reader import MRCReader
            self._mrc_reader = MRCReader()
        return self._mrc_reader

    def extract(
        self,
        question: str,
        search_results: List[SearchResult],
        reader_mode: str = "rule",
    ) -> Dict:
        if reader_mode == "mrc":
            try:
                result = self.mrc_reader.extract(question, search_results)
                from .config import MRC_CONFIDENCE_THRESHOLD
                if result.get("confidence", 0) < MRC_CONFIDENCE_THRESHOLD:
                    logger.info("MRC confidence %.2f below threshold, falling back to rule-based",
                                result.get("confidence", 0))
                    return self.rule_reader.extract(question, search_results)
                return result
            except Exception as e:
                logger.warning("MRC reader failed: %s, falling back to rule-based", e)
                return self.rule_reader.extract(question, search_results)
        return self.rule_reader.extract(question, search_results)

    def release_mrc(self):
        if self._mrc_reader is not None:
            self._mrc_reader.release_memory()
            self._mrc_reader = None
