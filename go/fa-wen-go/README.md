# 法问 FaWen — RAG v2.0

> 基于 **436 部中国法律法规** 的 RAG (Retrieval-Augmented Generation) 智能问答系统  
> Go + DeepSeek · 零外部依赖 · 单命令启动

---

## 🎯 面试演示 30 秒速览

```bash
# 1. 设置 API Key
export DEEPSEEK_API_KEY=sk-your-key

# 2. 启动（自动加载知识库 + 构建索引）
go run ./cmd/server

# 3. 打开浏览器 → http://localhost:8080 → 开始提问！
```

**零摩擦**：无需 Docker、无需 Python、无需数据库。一个 Go 二进制文件搞定一切。

---

## 🏗️ 架构设计

```
┌──────────────────────────────────────────────┐
│           Browser (Premium HTML/JS)           │
│   暗色模式 · Glass Morphism · SSE 流式输出    │
└─────────────────┬────────────────────────────┘
                  │ HTTP POST /api/ask
┌─────────────────▼────────────────────────────┐
│              Go Backend (Gin)                 │
│                                               │
│  ┌───────────┐ ┌──────────┐ ┌─────────────┐ │
│  │ Retriever  │ │Generator │ │  Knowledge  │ │
│  │ BM25+向量  │ │ DeepSeek │ │    Base     │ │
│  │ RRF 融合   │ │ SSE 流式 │ │ 24K chunks  │ │
│  └───────────┘ └──────────┘ └─────────────┘ │
│                                               │
│  ┌──────────────────────────────────────────┐│
│  │   In-Memory Vector Store (cosine sim)    ││
│  │   零外部依赖 · 启动即用                    ││
│  └──────────────────────────────────────────┘│
└─────────────────┬────────────────────────────┘
                  │
┌─────────────────▼────────────────────────────┐
│          DeepSeek API (OpenAI兼容)            │
│   Embedding: text-embedding-3-small          │
│   Chat:     deepseek-chat                    │
└──────────────────────────────────────────────┘
```

### 检索 Pipeline

```
用户提问: "上海养狗要办什么证？"
  │
  ├─ 1. 查询扩展: "养狗" → ["养犬", "犬只"] (口语→书面语)
  ├─ 2. 主题推断: 关键词"养狗"+"犬" → 主题=城市管理
  │
  ├─ 3. BM25 检索 (倒排索引，预计算TF)
  │      └─ 过滤: topic=城市管理
  │      └─ TOP-10 候选段落
  │
  ├─ 4. 向量检索 (如果启用)
  │      └─ DeepSeek Embedding → cosine similarity
  │      └─ RRF融合 (k=60)
  │
  └─ 5. RAG 生成
         └─ DeepSeek Chat + System Prompt
         └─ 答案 + 法条出处 + 引用列表
```

---

## 📂 项目结构

```
fa-wen-go/
├── cmd/
│   ├── server/main.go         # HTTP 服务入口
│   └── cli/main.go            # 命令行交互入口
├── internal/
│   ├── config/config.go       # 环境变量配置
│   ├── models/types.go        # 核心数据结构
│   ├── knowledge/knowledge.go # 知识库加载与索引
│   ├── retriever/
│   │   ├── bm25.go            # BM25 检索器 (预计算TF优化)
│   │   └── hybrid.go          # 混合检索 + RRF 融合
│   ├── embedder/
│   │   ├── embedder.go        # DeepSeek Embedding API
│   │   └── vector_store.go    # 内存向量存储 + 余弦检索
│   ├── generator/
│   │   └── generator.go       # RAG 生成器 + SSE 流式
│   ├── handler/ask.go         # API 处理器
│   └── router/router.go       # Gin 路由 + 前端服务
├── frontend/
│   └── index.html             # Premium 单页应用
├── data/
│   └── corpus.json            # 24K 结构化法律段落
├── Makefile                   # 构建命令
├── go.mod / go.sum
└── .env.example
```

---

## 🚀 技术栈与亮点

| 层级 | 技术 | 亮点 |
|------|------|------|
| **语言** | Go 1.22+ | 高性能、单二进制、goroutine 并发 |
| **Web框架** | Gin | 高性能 HTTP，优雅关机 |
| **中文分词** | go-ego/gse | 纯 Go 实现，替代 jieba |
| **检索** | BM25 + VSM | 混合检索 + RRF 融合 |
| **向量** | 内存 cosine sim | 零依赖，24K chunks < 2.5s 检索 |
| **LLM** | DeepSeek API | OpenAI 兼容，中文法律最佳 |
| **前端** | Vanilla JS + CSS | 零 npm，零构建，暗色模式 |
| **测试** | Go testing | 表驱动测试 |

### 与 v1 (Python) 对比优化

| 项目 | v1 Python | v2 Go |
|------|-----------|-------|
| 启动时间 | ~30s (加载模型) | ~8s (仅BM25) |
| 内存占用 | ~2GB (PyTorch) | ~200MB |
| 查询延迟 | 50-200ms | 5-15ms (BM25) |
| 部署 | Docker + pip | 单二进制 |
| 答案质量 | 规则抽取 | LLM 生成 (RAG) |
| BM25 TF | 每次查询计算 | 预计算 ✅ |

---

## 🔧 快速开始

### 前置要求
- Go 1.22+
- DeepSeek API Key ([获取](https://platform.deepseek.com))

### 1. 克隆 & 准备数据

```bash
cd fa-wen-go
cp ../data/corpus.json data/   # 从 Python 项目复制知识库
```

### 2. 配置 API Key

```bash
export DEEPSEEK_API_KEY=sk-your-actual-key
```

### 3. 安装依赖 & 启动

```bash
# 方式 A: 直接运行
go run ./cmd/server

# 方式 B: 编译后运行
go build -o bin/fawen ./cmd/server
./bin/fawen

# 方式 C: CLI 交互模式
go run ./cmd/cli
```

### 4. 打开浏览器

- **Web 界面**: http://localhost:8080
- **API 文档**: http://localhost:8080/api/health
- **统计信息**: http://localhost:8080/api/stats

### 5. 试试这些问题

```
- 上海养狗要办什么证？
- 酒后驾驶怎么处罚？
- 租房合同纠纷怎么处理？
- 企业需要交哪些环保税？
- 食品安全违法罚款标准？
```

---

## 📡 API 文档

### POST /api/ask
```json
// Request
{
  "question": "上海养狗要办什么证？",
  "top_k": 5,
  "topic_filter": "",
  "level_filter": ""
}

// Response
{
  "answer": "根据《上海市养犬管理条例》第十一条规定...",
  "source": {
    "law_name": "上海市养犬管理条例（2016）",
    "article": "第十一条",
    "level": "市级",
    "topic": "城市管理",
    "year": 2016
  },
  "references": [...],
  "inferred_topic": "城市管理",
  "retrieval_time_ms": 12.5,
  "generation_time_ms": 850.3
}
```

### GET /api/ask/stream?q=问题
SSE 流式响应，逐 token 返回 LLM 生成结果。

### GET /api/health
系统健康状态，包含 KB/BM25/向量/LLM 各模块状态。

---

## 🧪 运行测试

```bash
go test ./... -v
```

---

## 🎨 前端特性

- **暗色/亮色主题切换** — CSS 变量 + localStorage 持久化
- **Glass Morphism 设计** — backdrop-filter 毛玻璃效果
- **微交互动画** — hover 磁吸、slideUp 入场、pulse 加载
- **SSE 流式输出** — token 逐字显示 + 闪烁光标
- **响应式布局** — 移动端自适应
- **零 npm 依赖** — 纯 HTML+CSS+JS，Go 直接 serve

---

## 📊 性能基准

*测试环境: Windows 11, Go 1.26, 24566 chunks*

| 操作 | 耗时 |
|------|------|
| 知识库加载 | ~800ms |
| BM25 索引构建 | ~2s |
| 向量索引构建 (DeepSeek API) | ~3min |
| 单次 BM25 检索 | 5-15ms |
| 单次向量检索 | 1-3ms |
| RAG 生成 (DeepSeek) | 500-2000ms |
| 端到端响应 | 600-2500ms |

---

## 🛣️ 未来规划

- [ ] 用户反馈收集与答案评价
- [ ] Ollama 本地模型支持（完全离线）
- [ ] 多轮对话上下文记忆
- [ ] 法条关系图谱可视化
- [ ] 类案推荐（相似案例检索）
- [ ] Docker 一键部署
- [ ] 增量索引更新

---

## 📝 License

本项目仅用于学习研究与个人作品集展示。法律建议请咨询专业律师。

---

**Built with ❤️ by Silvio · 2026**
