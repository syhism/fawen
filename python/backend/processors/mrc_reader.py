import gc
import logging
import os
from typing import Dict, List, Optional, Tuple

from ..config import MRC_MODEL, MRC_CONFIDENCE_THRESHOLD, MRC_MAX_LENGTH
from ..retriever import SearchResult

logger = logging.getLogger("fawen.mrc")


class MRCReader:
    def __init__(self, model_name: str = MRC_MODEL):
        self.model_name = model_name
        self.tokenizer = None
        self.model = None
        self._loaded = False

    def _ensure_loaded(self):
        if self._loaded:
            return
        from transformers import AutoTokenizer, AutoModelForQuestionAnswering

        logger.info("Loading MRC model: %s", self.model_name)
        self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
        self.model = AutoModelForQuestionAnswering.from_pretrained(self.model_name)
        self._loaded = True
        logger.info("MRC model loaded")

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

        self._ensure_loaded()

        top_result = search_results[0]
        context = top_result.chunk.text

        answer_text, confidence = self._predict_span(question, context)

        if confidence < MRC_CONFIDENCE_THRESHOLD:
            return {
                "answer": top_result.chunk.text,
                "source": {
                    "law_name": top_result.stem,
                    "article": top_result.chunk.article,
                    "chapter": top_result.chunk.chapter,
                    "level": top_result.chunk.level,
                    "topic": top_result.chunk.topic,
                    "year": top_result.chunk.year,
                    "exact_text": top_result.chunk.text,
                },
                "references": [],
                "confidence": confidence,
            }

        source_info = {
            "law_name": top_result.stem,
            "article": top_result.chunk.article,
            "chapter": top_result.chunk.chapter,
            "level": top_result.chunk.level,
            "topic": top_result.chunk.topic,
            "year": top_result.chunk.year,
            "exact_text": top_result.chunk.text,
        }

        references = []
        for r in search_results[1:4]:
            references.append({
                "law_name": r.stem,
                "article": r.chunk.article,
                "text_snippet": r.chunk.text[:200] + ("..." if len(r.chunk.text) > 200 else ""),
                "topic": r.chunk.topic,
                "level": r.chunk.level,
            })

        return {
            "answer": answer_text,
            "source": source_info,
            "references": references,
            "confidence": confidence,
        }

    def _predict_span(self, question: str, context: str) -> Tuple[str, float]:
        import torch

        inputs = self.tokenizer(
            question,
            context,
            max_length=MRC_MAX_LENGTH,
            truncation="only_second",
            return_overflowing_tokens=False,
            return_tensors="pt",
        )

        with torch.no_grad():
            outputs = self.model(**inputs)

        start_logits = outputs.start_logits[0]
        end_logits = outputs.end_logits[0]

        start_idx = torch.argmax(start_logits).item()
        end_idx = torch.argmax(end_logits).item()

        if start_idx > end_idx or start_idx >= len(inputs["input_ids"][0]):
            return context[:200], 0.1

        answer_ids = inputs["input_ids"][0][start_idx:end_idx + 1]
        answer_text = self.tokenizer.decode(answer_ids, skip_special_tokens=True)

        if not answer_text.strip():
            return context[:200], 0.1

        start_conf = float(torch.softmax(start_logits, dim=0)[start_idx])
        end_conf = float(torch.softmax(end_logits, dim=0)[end_idx])
        confidence = round(min(start_conf * end_conf * 2.0, 1.0), 2)

        return answer_text, confidence

    def release_memory(self):
        if self.model is not None:
            logger.info("Releasing MRC model")
            del self.model
            del self.tokenizer
            self.model = None
            self.tokenizer = None
            self._loaded = False
            gc.collect()
