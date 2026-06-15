import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CORPUS_PATH = os.path.join(BASE_DIR, "data", "corpus.json")

BM25_K1 = 1.5
BM25_B = 0.75
TOP_K_DEFAULT = 5
TOP_K_MAX = 20
TOPIC_KEYWORD_MAP_PATH = None

EMBEDDING_MODEL = "BAAI/bge-small-zh-v1.5"
EMBEDDING_DIM = 512
FAISS_INDEX_PATH = os.path.join(BASE_DIR, "data", "dense_index.faiss")
EMBEDDINGS_CACHE_PATH = os.path.join(BASE_DIR, "data", "chunk_embeddings.npy")
ENABLE_DENSE_RETRIEVER = True
HYBRID_ALPHA = 0.5
RRF_K = 60

MRC_MODEL = "mrm8488/bert-base-chinese-finetuned-squadv2"
ENABLE_MRC_READER = False
MRC_CONFIDENCE_THRESHOLD = 0.3
MRC_MAX_LENGTH = 512

DEFAULT_MODE = "hybrid"
ENCODER_BATCH_SIZE = 32

# --- 查询同义词扩展 ---
# 口语 → 法律书面语映射，解决 BM25 字面无法匹配的问题
# 例如：用户问「养狗」但法律条文写「养犬」
QUERY_SYNONYM_MAP = {
    "养狗": ["养犬"],
    "狗证": ["养犬登记证", "犬只免疫证明"],
    "养猫": ["养猫"],
    "开车": ["驾驶"],
    "买车": ["购车"],
    "卖房": ["出售房屋"],
    "租房": ["房屋租赁"],
    "办证": ["登记", "许可", "审批"],
    "上牌": ["登记", "注册"],
    "驾照": ["驾驶证", "机动车驾驶证"],
    "罚款": ["处罚", "行政处罚"],
    "投诉": ["举报", "申诉"],
    "打官司": ["诉讼", "起诉"],
    "工伤": ["工伤保险", "工伤认定"],
    "辞职": ["解除劳动合同"],
    "开除": ["解除劳动合同", "辞退"],
    "公积金": ["住房公积金"],
    "医保": ["医疗保险", "基本医疗保险"],
    "社保": ["社会保险"],
    "拆迁": ["征收", "房屋征收"],
    "物业费": ["物业服务费", "物业管理费"],
    "垃圾分类": ["生活垃圾分类"],
    "狗": ["犬", "犬只"],
    "猫": ["猫"],
}

# --- 法律名称匹配加权 ---
LAW_NAME_MATCH_BOOST = 2.0

# --- 意图信号词（行政许可/办事流程类问题）---
PROCEDURAL_INTENT_SIGNALS = [
    "办证", "申请", "登记", "手续", "材料", "流程",
    "怎么办", "如何办理", "需要什么", "去哪里", "提交",
    "审批", "许可", "核准", "备案", "注册", "年检",
    "需要哪些", "需要什么", "怎么申请", "怎么办理",
    "需要什么证件", "需要哪些证件", "需要什么材料",
]

# --- 最低置信度阈值 ---
MIN_CONFIDENCE_THRESHOLD = 0.5

CORS_ORIGINS = ["http://localhost:3000", "http://localhost:5173"]
