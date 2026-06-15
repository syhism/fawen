import json
import os
from dataclasses import dataclass, field
from typing import List, Dict, Optional
from collections import defaultdict


@dataclass
class LawChunk:
    stem: str
    chunk_id: int
    chapter: str
    article: str
    text: str
    text_length: int
    is_appendix: bool
    level: str
    topic: str
    year: int


@dataclass
class KnowledgeBase:
    corpus_path: str
    chunks: List[LawChunk] = field(default_factory=list)
    meta: Dict = field(default_factory=dict)
    topic_index: Dict[str, List[int]] = field(default_factory=dict)
    stem_index: Dict[str, List[int]] = field(default_factory=dict)
    _loaded: bool = False

    def load(self):
        if not os.path.exists(self.corpus_path):
            raise FileNotFoundError(f"corpus.json not found at {self.corpus_path}")

        with open(self.corpus_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.meta = data.get("meta", {})
        raw_chunks = data.get("chunks", [])

        self.chunks = [
            LawChunk(
                stem=c.get("stem", ""),
                chunk_id=c.get("chunk_id", 0),
                chapter=c.get("chapter", ""),
                article=c.get("article", ""),
                text=c.get("text", ""),
                text_length=c.get("text_length", 0),
                is_appendix=c.get("is_appendix", False),
                level=c.get("level", ""),
                topic=c.get("topic", ""),
                year=c.get("year", 0),
            )
            for c in raw_chunks
        ]

        self._loaded = True

    def get_chunks_by_topic(self, topic: str) -> List[LawChunk]:
        return [c for c in self.chunks if c.topic == topic]

    def get_chunks_by_level(self, level: str) -> List[LawChunk]:
        return [c for c in self.chunks if c.level == level]

    def get_topics(self) -> Dict[str, int]:
        counts: Dict[str, int] = defaultdict(int)
        for c in self.chunks:
            counts[c.topic] += 1
        return dict(sorted(counts.items(), key=lambda x: x[1], reverse=True))

    def get_stats(self) -> Dict:
        level_counts: Dict[str, int] = defaultdict(int)
        for c in self.chunks:
            level_counts[c.level] += 1
        return {
            "total_laws": self.meta.get("total_docs", 0),
            "total_chunks": len(self.chunks),
            "topics": self.get_topics(),
            "levels": dict(level_counts),
        }

    def build_topic_index(self):
        self.topic_index = defaultdict(list)
        for c in self.chunks:
            self.topic_index[c.topic].append(c.chunk_id)

    def build_stem_index(self):
        self.stem_index = defaultdict(list)
        for c in self.chunks:
            self.stem_index[c.stem].append(c.chunk_id)

    def get_chunks_by_ids(self, chunk_ids: List[int]) -> List[LawChunk]:
        id_to_chunk = {c.chunk_id: c for c in self.chunks}
        return [id_to_chunk[cid] for cid in chunk_ids if cid in id_to_chunk]
