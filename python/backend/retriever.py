import math
import os
import time
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple, Union

import jieba

from .config import (
    BM25_K1, BM25_B, TOP_K_DEFAULT, TOP_K_MAX,
    ENABLE_DENSE_RETRIEVER, HYBRID_ALPHA, RRF_K,
    EMBEDDING_MODEL, EMBEDDING_DIM,
    FAISS_INDEX_PATH, EMBEDDINGS_CACHE_PATH,
    QUERY_SYNONYM_MAP,
)
from .knowledge_base import KnowledgeBase, LawChunk

logger = logging.getLogger("fawen.retriever")

STOP_WORDS: set = set()

def _load_stop_words():
    stop_words = {
        "的", "了", "在", "是", "我", "有", "和", "就", "不", "人", "都", "一",
        "一个", "上", "也", "很", "到", "说", "要", "去", "你", "会", "着",
        "没有", "看", "好", "自己", "这", "他", "她", "它", "们", "那", "些",
        "所", "为", "所以", "因为", "但是", "然而", "而且", "虽然", "如果",
        "可以", "这个", "那个", "什么", "怎么", "怎么样", "如何", "为什么",
        "吗", "呢", "啊", "吧", "哦", "嗯", "呀", "哇", "哈", "嘛", "呗",
        "之", "其", "与", "及", "或", "但", "而", "且", "从", "对", "被",
        "把", "向", "以", "将", "于", "由", "并", "则", "又", "还", "已",
        "更", "才", "能", "能够", "可能", "应该", "必须", "需要", "可",
        "应", "该", "需", "须", "据", "按照", "根据", "依照", "按照",
        "规定", "有关", "相关", "进行", "为了", "关于", "对于", "通过",
        "予以", "给予", "不得", "禁止", "允许", "应当", "必须", "应当",
        "本法", "条例", "办法", "规定", "本", "下列", "下列", "以上",
        "以下", "其他", "其中", "包括", "或者", "以及", "及其", "等",
        "各", "某", "该", "此", "前", "后", "中", "内", "外", "间",
        "来", "去", "做", "作", "使", "让", "受", "经", "经过",
        "统一", "各级", "有关", "部门", "单位", "政府", "机构",
        "法律", "法规", "规章", "制度", "标准", "规范", "办法",
        "自", "起", "日", "年", "月", "时", "分", "秒", "次",
        "条", "款", "项", "目", "章", "节", "编", "总则", "附则",
        "请问", "问", "什么", "哪", "哪些", "何处", "何时",
        "谢谢", "请", "麻烦", "帮", "帮忙", "想", "想知道",
        "请问一下", "一下", "一点", "一些", "多少", "几",
        "现在", "之前", "之后", "以前", "以后", "当前",
        "第", "号", "共", "特", "制定", "发布", "施行", "执行",
    }
    STOP_WORDS.update(stop_words)


_load_stop_words()


def expand_query(query: str) -> str:
    """将口语化查询扩展为包含法律书面语同义词的查询字符串。

    解决 BM25 字面匹配无法处理「养狗」→「养犬」等口语-书面语差异的问题。
    扩展后的词追加到原始 query 末尾，不影响原始语义。

    Args:
        query: 用户原始查询字符串

    Returns:
        原始查询 + 空格分隔的同义词扩展
    """
    expansions: List[str] = []
    for keyword, synonyms in QUERY_SYNONYM_MAP.items():
        if keyword in query:
            expansions.extend(synonyms)
    # 去重保持效率
    expansions = list(dict.fromkeys(expansions))
    if expansions:
        return query + " " + " ".join(expansions)
    return query


TOPIC_KEYWORD_MAP: Dict[str, str] = {
    "污染": "环境保护", "排放": "环境保护", "废水": "环境保护", "废气": "环境保护",
    "噪声": "环境保护", "环保": "环境保护", "生态": "环境保护", "碳排放": "环境保护",
    "道路": "交通管理", "交通": "交通管理", "车辆": "交通管理", "驾驶": "交通管理",
    "停车": "交通管理", "公路": "交通管理", "运输": "交通管理", "公交": "交通管理",
    "出租": "交通管理", "网约车": "交通管理",
    "农药": "农业", "种子": "农业", "畜牧": "农业", "养殖": "农业",
    "渔业": "农业", "动物": "农业", "防疫": "农业", "农机": "农业", "农产品": "农业",
    "水": "水务管理", "排水": "水务管理", "供水": "水务管理", "防汛": "水务管理",
    "河道": "水务管理", "湖泊": "水务管理", "水库": "水务管理", "地下水": "水务管理",
    "水文": "水务管理",
    "房屋": "房屋管理", "住房": "房屋管理", "租房": "房屋管理", "买房": "房屋管理",
    "房产": "房屋管理", "征收": "房屋管理", "拆迁": "房屋管理", "公积金": "房屋管理",
    "产权": "房屋管理",
    "食品": "食品药品管理", "药品": "食品药品管理", "餐饮": "食品药品管理",
    "食堂": "食品药品管理", "保健品": "食品药品管理", "乳品": "食品药品管理",
    "食品安全": "食品药品管理",
    "垃圾": "市容环境卫生管理", "市容": "市容环境卫生管理", "环卫": "市容环境卫生管理",
    "厕所": "市容环境卫生管理", "清扫": "市容环境卫生管理", "广告牌": "市容环境卫生管理",
    "违建": "市容环境卫生管理",
    "土地": "土地管理", "耕地": "土地管理", "农田": "土地管理", "征地": "土地管理",
    "土地复垦": "土地管理", "宅基地": "土地管理", "不动产": "土地管理",
    "森林": "林业管理", "林业": "林业管理", "林木": "林业管理", "植树": "林业管理",
    "退耕还林": "林业管理", "绿化带": "林业管理",
    "处罚": "行政执法与监督", "执法": "行政执法与监督", "复议": "行政执法与监督",
    "诉讼": "行政执法与监督", "许可": "行政执法与监督", "强制": "行政执法与监督",
    "监督": "行政执法与监督", "听证": "行政执法与监督",
    "文化": "文化市场管理", "出版": "文化市场管理", "音像": "文化市场管理",
    "娱乐": "文化市场管理", "演出": "文化市场管理", "网吧": "文化市场管理",
    "文物": "文化市场管理",
    "规划": "城乡规划管理", "城乡": "城乡规划管理", "建筑": "城乡规划管理",
    "施工": "城乡规划管理", "工程建设": "城乡规划管理", "装修": "城乡规划管理",
    "市场": "市场监管", "工商": "市场监管", "经营": "市场监管", "注册": "市场监管",
    "执照": "市场监管", "企业": "市场监管", "无照": "市场监管",
    "城市管理": "城市管理", "养犬": "城市管理", "养狗": "城市管理", "犬": "城市管理",
    "占道": "城市管理", "城管": "城市管理", "非机动车": "城市管理",
    "燃气": "市政工程", "管道": "市政工程", "供热": "市政工程", "市政": "市政工程",
    "管线": "市政工程",
    "物业": "物业管理", "小区": "物业管理", "业主": "物业管理", "住宅维修": "物业管理",
    "绿化": "绿化管理", "公园": "绿化管理", "绿地": "绿化管理", "园林": "绿化管理",
    "古树": "绿化管理",
    "地下空间": "地下空间安全管理", "地下室": "地下空间安全管理",
    "地下车库": "地下空间安全管理", "人防": "地下空间安全管理",
    "空调": "空调设备安装使用管理", "空调设备": "空调设备安装使用管理",
    "室外机": "空调设备安装使用管理",
}


@dataclass
class SearchResult:
    chunk: LawChunk
    score: float
    stem: str


class TopicInferrer:

    def __init__(self):
        # 预先计算每个主题的 chunks 数量，用于在得分相同时偏好更具体的主题
        self._topic_sizes: Dict[str, int] = {}

    def set_kb(self, kb: KnowledgeBase):
        """绑定知识库以获取主题大小信息"""
        from collections import Counter
        self._topic_sizes = dict(Counter(c.topic for c in kb.chunks))

    def infer(self, question: str) -> List[str]:
        # 对扩展后的查询进行主题推断，使同义词也能参与主题匹配
        expanded = expand_query(question)
        topic_scores: Dict[str, float] = defaultdict(float)
        for keyword, topic in TOPIC_KEYWORD_MAP.items():
            if keyword in expanded:
                # 长关键词权重更高（2字=1.0, 3字=1.5, 4字+=2.0）
                weight = 1.0
                if len(keyword) >= 4:
                    weight = 2.0
                elif len(keyword) == 3:
                    weight = 1.5
                topic_scores[topic] += weight
        if not topic_scores:
            return []
        # 按得分降序排列，得分相同时偏好 chunks 更少的主题（更聚焦）
        sorted_topics = sorted(
            topic_scores.items(),
            key=lambda x: (x[1], -self._topic_sizes.get(x[0], 99999)),
            reverse=True,
        )
        return [t for t, _ in sorted_topics]


class BM25Retriever:

    def __init__(self, kb: KnowledgeBase):
        self.kb = kb
        self.k1 = BM25_K1
        self.b = BM25_B
        self.doc_lengths: List[int] = []
        self.doc_texts: List[str] = []
        self.doc_chunks: List[LawChunk] = []
        self.avgdl: float = 0.0
        self.idf: Dict[str, float] = {}
        self.inverted_index: Dict[str, List[int]] = defaultdict(list)
        self._topic_chunk_map: Dict[str, List[int]] = defaultdict(list)
        self._level_chunk_map: Dict[str, List[int]] = defaultdict(list)
        self._built = False

    def _tokenize(self, text: str) -> List[str]:
        words = jieba.lcut(text)
        return [w.strip() for w in words if w.strip() and w.strip() not in STOP_WORDS]

    def _build_index(self):
        N = len(self.kb.chunks)
        df: Dict[str, int] = defaultdict(int)

        for chunk in self.kb.chunks:
            tokens = self._tokenize(chunk.text)
            unique_tokens = set(tokens)
            for token in unique_tokens:
                df[token] += 1

        for token, freq in df.items():
            self.idf[token] = math.log((N - freq + 0.5) / (freq + 0.5) + 1)

        for chunk in self.kb.chunks:
            tokens = self._tokenize(chunk.text)
            self.doc_lengths.append(len(tokens))
            self.doc_texts.append(chunk.text)
            self.doc_chunks.append(chunk)
            for token in set(tokens):
                self.inverted_index[token].append(len(self.doc_chunks) - 1)

        if self.doc_lengths:
            self.avgdl = sum(self.doc_lengths) / len(self.doc_lengths)

        for idx, chunk in enumerate(self.doc_chunks):
            self._topic_chunk_map[chunk.topic].append(idx)
            self._level_chunk_map[chunk.level].append(idx)

        self._built = True

    def _bm25_score(self, query_tokens: List[str], doc_idx: int) -> float:
        score = 0.0
        doc_len = self.doc_lengths[doc_idx]
        doc_text = self.doc_texts[doc_idx]
        doc_tokens = self._tokenize(doc_text)
        term_freq: Dict[str, int] = defaultdict(int)
        for t in doc_tokens:
            term_freq[t] += 1

        for qt in query_tokens:
            if qt not in self.idf:
                continue
            f = term_freq.get(qt, 0)
            if f == 0:
                continue
            idf_val = self.idf[qt]
            numerator = f * (self.k1 + 1)
            denominator = f + self.k1 * (1 - self.b + self.b * doc_len / max(self.avgdl, 1))
            score += idf_val * numerator / denominator

        return score

    def search(
        self,
        query: str,
        top_k: int = TOP_K_DEFAULT,
        topic_filter: Optional[str] = None,
        level_filter: Optional[str] = None,
    ) -> List[SearchResult]:
        if not self._built:
            self._build_index()

        if not query.strip():
            return []

        top_k = min(max(top_k, 1), TOP_K_MAX)
        # 使用扩展后的查询进行分词，使同义词参与 BM25 匹配
        expanded_query = expand_query(query)
        query_tokens = self._tokenize(expanded_query)
        if not query_tokens:
            return []

        if topic_filter and topic_filter in self._topic_chunk_map:
            candidate_ids = set(self._topic_chunk_map[topic_filter])
        else:
            candidate_ids = set(range(len(self.doc_chunks)))

        if level_filter and level_filter in self._level_chunk_map:
            level_ids = set(self._level_chunk_map[level_filter])
            candidate_ids &= level_ids

        scores: List[Tuple[int, float]] = []
        for doc_idx in candidate_ids:
            s = self._bm25_score(query_tokens, doc_idx)
            if s > 0:
                scores.append((doc_idx, s))

        scores.sort(key=lambda x: x[1], reverse=True)
        top_scores = scores[:top_k]

        return [
            SearchResult(
                chunk=self.doc_chunks[idx],
                score=round(score, 4),
                stem=self.doc_chunks[idx].stem,
            )
            for idx, score in top_scores
        ]


class DenseRetriever:
    def __init__(self, kb: KnowledgeBase, encoder, faiss_index):
        self.kb = kb
        self.encoder = encoder
        self.index = faiss_index

        self._id_to_chunk: Dict[int, tuple] = {}
        for idx, chunk in enumerate(kb.chunks):
            self._id_to_chunk[chunk.chunk_id] = (idx, chunk)

        self._topic_chunk_ids: Dict[str, List[int]] = defaultdict(list)
        self._level_chunk_ids: Dict[str, List[int]] = defaultdict(list)
        for chunk in kb.chunks:
            self._topic_chunk_ids[chunk.topic].append(chunk.chunk_id)
            self._level_chunk_ids[chunk.level].append(chunk.chunk_id)

    def search(
        self,
        query: str,
        top_k: int = TOP_K_DEFAULT,
        topic_filter: Optional[str] = None,
        level_filter: Optional[str] = None,
    ) -> List[SearchResult]:
        if not query.strip():
            return []
        top_k = min(max(top_k, 1), TOP_K_MAX)
        query_emb = self.encoder.encode(query)
        fetch_k = top_k * 3 if (topic_filter or level_filter) else top_k
        raw_results = self.index.search(query_emb, fetch_k)

        results: List[SearchResult] = []
        for chunk_id, score in raw_results:
            entry = self._id_to_chunk.get(chunk_id)
            if entry is None:
                continue
            _, chunk = entry
            if topic_filter and topic_filter != chunk.topic:
                continue
            if level_filter and level_filter != chunk.level:
                continue
            results.append(SearchResult(chunk=chunk, score=round(score, 4), stem=chunk.stem))
            if len(results) >= top_k:
                break
        return results

    def encode_chunks_for_build(self) -> Tuple["np.ndarray", List[int]]:
        import numpy as np
        chunk_ids = [c.chunk_id for c in self.kb.chunks]
        embeddings = self.encoder.encode_chunks(self.kb.chunks)
        return embeddings, chunk_ids


class HybridRetriever:
    def __init__(self, kb: KnowledgeBase, bm25_retriever: BM25Retriever,
                 dense_retriever: Optional[DenseRetriever] = None):
        self.kb = kb
        self.bm25 = bm25_retriever
        self.dense = dense_retriever
        self.alpha = HYBRID_ALPHA

    def search(
        self,
        query: str,
        top_k: int = TOP_K_DEFAULT,
        topic_filter: Optional[str] = None,
        level_filter: Optional[str] = None,
        mode: str = "hybrid",
    ) -> List[SearchResult]:
        if not query.strip():
            return []
        top_k = min(max(top_k, 1), TOP_K_MAX)

        if mode == "bm25":
            return self.bm25.search(query, top_k, topic_filter, level_filter)

        if mode == "dense":
            if self.dense is None:
                return self.bm25.search(query, top_k, topic_filter, level_filter)
            return self.dense.search(query, top_k, topic_filter, level_filter)

        if mode == "hybrid":
            if self.dense is None:
                return self.bm25.search(query, top_k, topic_filter, level_filter)
            bm25_results = self.bm25.search(query, top_k * 2, topic_filter, level_filter)
            dense_results = self.dense.search(query, top_k * 2, topic_filter, level_filter)
            return _rrf_merge(bm25_results, dense_results, top_k, RRF_K)

        return self.bm25.search(query, top_k, topic_filter, level_filter)


def _rrf_merge(
    bm25_results: List[SearchResult],
    dense_results: List[SearchResult],
    top_k: int,
    k: int = 60,
) -> List[SearchResult]:
    scores: Dict[int, Tuple[float, SearchResult]] = {}
    for rank, sr in enumerate(bm25_results):
        chunk_id = sr.chunk.chunk_id
        scores[chunk_id] = (1.0 / (k + rank + 1), sr)
    for rank, sr in enumerate(dense_results):
        chunk_id = sr.chunk.chunk_id
        rrf_score = 1.0 / (k + rank + 1)
        if chunk_id in scores:
            existing_score, existing_sr = scores[chunk_id]
            scores[chunk_id] = (existing_score + rrf_score, existing_sr)
        else:
            scores[chunk_id] = (rrf_score, sr)
    sorted_items = sorted(scores.values(), key=lambda x: x[0], reverse=True)
    return [sr for _, sr in sorted_items[:top_k]]


def build_dense_index(kb: KnowledgeBase, encoder, faiss_index,
                      force_rebuild: bool = False) -> "FAISSIndex":
    import numpy as np
    from .faiss_index import FAISSIndex

    if not force_rebuild and os.path.exists(FAISS_INDEX_PATH):
        logger.info("FAISS index already exists at %s, loading...", FAISS_INDEX_PATH)
        chunk_ids = [c.chunk_id for c in kb.chunks]
        try:
            return FAISSIndex.load(FAISS_INDEX_PATH, chunk_ids)
        except Exception as e:
            logger.warning("Failed to load existing FAISS index: %s, rebuilding...", e)

    logger.info("Building dense index: encoding %d chunks...", len(kb.chunks))
    embeddings, chunk_ids = DenseRetriever(kb, encoder, faiss_index).encode_chunks_for_build()
    faiss_index.build(embeddings, chunk_ids)
    faiss_index.save(FAISS_INDEX_PATH)

    if os.path.exists(EMBEDDINGS_CACHE_PATH):
        pass
    else:
        np.save(EMBEDDINGS_CACHE_PATH, embeddings)

    del embeddings
    import gc
    gc.collect()
    logger.info("Dense index build complete: %d vectors", faiss_index.ntotal)
    return faiss_index
