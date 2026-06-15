import time
import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import (
    CORPUS_PATH, CORS_ORIGINS,
    ENABLE_DENSE_RETRIEVER, DEFAULT_MODE,
    FAISS_INDEX_PATH, MIN_CONFIDENCE_THRESHOLD,
)
from .knowledge_base import KnowledgeBase
from .retriever import BM25Retriever, TopicInferrer, HybridRetriever, DenseRetriever
from .reader import RuleBasedReader, ReaderManager
from .schemas import (
    QuestionRequest,
    AnswerResponse,
    StatsResponse,
    HealthResponse,
    SourceInfo,
    Reference,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("fawen")

kb: Optional[KnowledgeBase] = None
retriever: Optional[HybridRetriever] = None
reader_manager: Optional[ReaderManager] = None
topic_inferrer: Optional[TopicInferrer] = None
dense_available: bool = False


def _init_dense_components(kb_obj: KnowledgeBase):
    global dense_available
    if not ENABLE_DENSE_RETRIEVER:
        logger.info("Dense retriever disabled in config")
        return None, None

    try:
        from .encoders import SentenceEncoder
        from .faiss_index import FAISSIndex
        from .retriever import build_dense_index

        encoder = SentenceEncoder()
        faiss_index = FAISSIndex()
        faiss_index = build_dense_index(kb_obj, encoder, faiss_index, force_rebuild=False)
        dense_retriever = DenseRetriever(kb_obj, encoder, faiss_index)
        dense_available = True
        logger.info("Dense retriever initialized")
        return encoder, dense_retriever
    except Exception as e:
        logger.warning("Failed to initialize dense retriever: %s. Using BM25 only.", e)
        return None, None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global kb, retriever, reader_manager, topic_inferrer, dense_available

    logger.info("Loading knowledge base from %s", CORPUS_PATH)
    kb = KnowledgeBase(CORPUS_PATH)
    kb.load()
    logger.info("Knowledge base loaded: %d chunks", len(kb.chunks))

    logger.info("Building BM25 index...")
    bm25 = BM25Retriever(kb)
    bm25._build_index()
    logger.info("BM25 index built: %d terms", len(bm25.idf))

    encoder, dense_retriever = _init_dense_components(kb)

    retriever = HybridRetriever(kb, bm25, dense_retriever)
    reader_manager = ReaderManager()
    topic_inferrer = TopicInferrer()
    topic_inferrer.set_kb(kb)

    mode_str = "hybrid" if dense_available else "bm25"
    logger.info("FaWen backend ready (retrieval mode: %s, dense: %s)", mode_str, dense_available)
    yield
    logger.info("Shutting down FaWen backend")


app = FastAPI(
    title="法问 FaWen API",
    version="1.0.0",
    description="基于436部中国法律法规的检索-抽取式问答系统",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    elapsed = time.time() - start
    logger.info("%s %s -> %d (%.3fs)", request.method, request.url.path, response.status_code, elapsed)
    return response


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled error: %s", str(exc))
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "error": str(exc)},
    )


@app.get("/api/health", response_model=HealthResponse)
async def health():
    return HealthResponse(
        status="ok",
        version="1.0.0",
        corpus_loaded=kb is not None and kb._loaded,
    )


@app.get("/api/stats", response_model=StatsResponse)
async def stats():
    if kb is None:
        raise HTTPException(status_code=503, detail="Knowledge base not loaded")
    s = kb.get_stats()
    return StatsResponse(
        total_laws=s["total_laws"],
        total_chunks=s["total_chunks"],
        topics=s["topics"],
        levels=s["levels"],
    )


@app.get("/api/topics")
async def topics():
    if kb is None:
        raise HTTPException(status_code=503, detail="Knowledge base not loaded")
    return [{"name": name, "count": count} for name, count in kb.get_topics().items()]


@app.post("/api/ask", response_model=AnswerResponse)
async def ask(req: QuestionRequest):
    if kb is None or retriever is None or reader_manager is None:
        raise HTTPException(status_code=503, detail="Backend not ready")

    if not req.question.strip():
        raise HTTPException(status_code=422, detail="Question cannot be empty")

    t0 = time.perf_counter()

    inferred_topics = topic_inferrer.infer(req.question)
    inferred_topic = inferred_topics[0] if inferred_topics else ""
    effective_topic_filter = req.topic_filter or inferred_topic or None

    results = retriever.search(
        req.question,
        top_k=req.top_k,
        topic_filter=effective_topic_filter,
        level_filter=req.level_filter,
        mode=req.retrieval_mode.value,
    )

    extracted = reader_manager.extract(
        req.question,
        results,
        reader_mode=req.reader_mode.value,
    )

    elapsed = (time.perf_counter() - t0) * 1000

    source = None
    if extracted.get("source"):
        s = extracted["source"]
        source = SourceInfo(
            law_name=s["law_name"],
            article=s["article"],
            chapter=s["chapter"],
            level=s["level"],
            topic=s["topic"],
            year=s["year"],
            exact_text=s["exact_text"],
        )

    references = [
        Reference(
            law_name=r["law_name"],
            article=r["article"],
            text_snippet=r["text_snippet"],
            topic=r["topic"],
            level=r["level"],
        )
        for r in extracted.get("references", [])
    ]

    return AnswerResponse(
        answer=extracted["answer"],
        source=source,
        references=references,
        confidence=extracted["confidence"],
        low_confidence=extracted["confidence"] < MIN_CONFIDENCE_THRESHOLD,
        inferred_topic=inferred_topic,
        retrieval_time_ms=round(elapsed, 2),
    )
