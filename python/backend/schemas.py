from enum import Enum
from typing import Optional, List
from pydantic import BaseModel


class RetrievalMode(str, Enum):
    bm25 = "bm25"
    dense = "dense"
    hybrid = "hybrid"


class ReaderMode(str, Enum):
    rule = "rule"
    mrc = "mrc"


class QuestionRequest(BaseModel):
    question: str
    top_k: int = 5
    topic_filter: Optional[str] = None
    level_filter: Optional[str] = None
    retrieval_mode: RetrievalMode = RetrievalMode.hybrid
    reader_mode: ReaderMode = ReaderMode.rule


class SourceInfo(BaseModel):
    law_name: str
    article: str
    chapter: str
    level: str
    topic: str
    year: int
    exact_text: str


class Reference(BaseModel):
    law_name: str
    article: str
    text_snippet: str
    topic: str
    level: str


class AnswerResponse(BaseModel):
    answer: str
    source: Optional[SourceInfo] = None
    references: List[Reference] = []
    confidence: float
    low_confidence: bool = False
    inferred_topic: str = ""
    retrieval_time_ms: float = 0.0


class StatsResponse(BaseModel):
    total_laws: int
    total_chunks: int
    topics: dict
    levels: dict


class HealthResponse(BaseModel):
    status: str
    version: str
    corpus_loaded: bool
