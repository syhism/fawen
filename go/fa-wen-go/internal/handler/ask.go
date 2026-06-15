package handler

import (
	"context"
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"time"

	"fa-wen-go/internal/config"
	"fa-wen-go/internal/embedder"
	"fa-wen-go/internal/generator"
	"fa-wen-go/internal/knowledge"
	"fa-wen-go/internal/models"
	"fa-wen-go/internal/retriever"
	"fa-wen-go/internal/session"

	"github.com/gin-gonic/gin"
)

// Handler orchestrates the full RAG pipeline: retrieve -> generate -> respond.
type Handler struct {
	kb       *knowledge.KnowledgeBase
	bm25     *retriever.BM25Retriever
	vs       *embedder.VectorStore
	hybrid   *retriever.HybridRetriever
	gen      *generator.Generator
	embedder embedder.Embedder
	sessions *session.Manager
	cfg      *config.Config
}

// New creates a handler with all dependencies wired.
func New(
	cfg *config.Config,
	kb *knowledge.KnowledgeBase,
	bm25 *retriever.BM25Retriever,
	vs *embedder.VectorStore,
	emb embedder.Embedder,
	gen *generator.Generator,
	sessions *session.Manager,
) *Handler {
	return &Handler{
		cfg:      cfg,
		kb:       kb,
		bm25:     bm25,
		vs:       vs,
		hybrid:   retriever.NewHybrid(bm25, vs),
		embedder: emb,
		gen:      gen,
		sessions: sessions,
	}
}

// Health responds with system status.
func (h *Handler) Health(c *gin.Context) {
	c.JSON(http.StatusOK, gin.H{
		"status":          "ok",
		"version":         "2.1.0",
		"kb_loaded":       h.kb.IsLoaded(),
		"bm25_ready":      h.bm25.IsBuilt(),
		"vector_ready":    h.vs != nil && h.vs.IsBuilt(),
		"llm_available":   h.gen != nil,
		"total_chunks":    h.kb.Len(),
		"active_sessions": h.sessions.ActiveCount(),
	})
}

// Stats returns knowledge base statistics.
func (h *Handler) Stats(c *gin.Context) {
	stats := h.kb.GetStats()
	c.JSON(http.StatusOK, stats)
}

// Topics returns all topic categories.
func (h *Handler) Topics(c *gin.Context) {
	c.JSON(http.StatusOK, gin.H{
		"topics": h.kb.SortedTopics(),
	})
}

// Ask handles the standard single-turn Q&A endpoint.
func (h *Handler) Ask(c *gin.Context) {
	var req models.QuestionRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}

	if req.TopK <= 0 {
		req.TopK = h.cfg.TopK
	}

	start := time.Now()

	// 1. Retrieve with topic inference
	allResults, inferredTopic := h.doRetrieval(c.Request.Context(), req.Question, req.TopK, req.TopicFilter, req.LevelFilter)
	retrievalTime := time.Since(start).Seconds() * 1000

	// 2. Generate answer via LLM
	genStart := time.Now()
	answer, source := h.buildAnswer(c.Request.Context(), req.Question, allResults)
	genTime := time.Since(genStart).Seconds() * 1000

	c.JSON(http.StatusOK, models.AnswerResponse{
		Answer:           answer,
		Source:           source,
		References:       generator.BuildReferences(allResults),
		InferredTopic:    inferredTopic,
		RetrievalTimeMs:  retrievalTime,
		GenerationTimeMs: genTime,
	})
}

// Chat handles multi-turn conversation Q&A.
// Each turn does fresh RAG retrieval + feeds conversation history to the LLM.
func (h *Handler) Chat(c *gin.Context) {
	var req models.ChatRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}

	if req.TopK <= 0 {
		req.TopK = h.cfg.TopK
	}

	// Get or create session
	conv := h.sessions.GetOrCreate(req.SessionID)

	start := time.Now()

	// 1. Fresh RAG retrieval based on current question
	allResults, inferredTopic := h.doRetrieval(c.Request.Context(), req.Question, req.TopK, req.TopicFilter, req.LevelFilter)
	retrievalTime := time.Since(start).Seconds() * 1000

	// 2. Build conversation history for LLM
	history := h.buildHistory(conv)

	// 3. Generate answer with history + fresh RAG contexts
	genStart := time.Now()
	answer, source := h.buildChatAnswer(c.Request.Context(), req.Question, allResults, history)
	genTime := time.Since(genStart).Seconds() * 1000

	// 4. Save both question and answer to session
	h.sessions.AddMessage(conv.ID, session.Message{
		Role:    "user",
		Content: req.Question,
		Time:    time.Now(),
	})
	h.sessions.AddMessage(conv.ID, session.Message{
		Role:    "assistant",
		Content: answer,
		Time:    time.Now(),
	})

	c.JSON(http.StatusOK, models.ChatResponse{
		SessionID:        conv.ID,
		Answer:           answer,
		Source:           source,
		References:       generator.BuildReferences(allResults),
		InferredTopic:    inferredTopic,
		ConversationLen:  h.sessions.Len(conv.ID),
		RetrievalTimeMs:  retrievalTime,
		GenerationTimeMs: genTime,
	})
}

// ChatStream handles the streaming multi-turn conversation endpoint via SSE.
func (h *Handler) ChatStream(c *gin.Context) {
	question := c.Query("q")
	if question == "" {
		c.JSON(http.StatusBadRequest, gin.H{"error": "missing 'q' parameter"})
		return
	}
	sessionID := c.Query("session_id")

	// SSE headers
	c.Header("Content-Type", "text/event-stream")
	c.Header("Cache-Control", "no-cache")
	c.Header("Connection", "keep-alive")
	c.Header("X-Accel-Buffering", "no")

	ctx := c.Request.Context()
	flusher, ok := c.Writer.(http.Flusher)
	if !ok {
		c.JSON(http.StatusInternalServerError, gin.H{"error": "streaming not supported"})
		return
	}

	// Get or create session
	conv := h.sessions.GetOrCreate(sessionID)

	// Send session ID first so frontend can track it
	sendSSE(c.Writer, flusher, models.SSEEvent{
		Type:      "session",
		SessionID: conv.ID,
	})

	// Fresh RAG retrieval
	inferredTopics := retriever.InferTopic(question)
	effectiveTopic := ""
	if len(inferredTopics) > 0 {
		effectiveTopic = inferredTopics[0]
	}

	bm25Results := h.bm25.Search(question, 5, effectiveTopic, "")

	// If no LLM, return retrieval-only via SSE
	if h.gen == nil {
		sendSSE(c.Writer, flusher, models.SSEEvent{
			Type:    "token",
			Content: fmt.Sprintf("(未配置 LLM) 检索到 %d 条相关法规:\n\n", len(bm25Results)),
		})
		for i, r := range bm25Results {
			sendSSE(c.Writer, flusher, models.SSEEvent{
				Type:    "token",
				Content: fmt.Sprintf("%d. %s %s\n   %s\n\n", i+1, r.Chunk.Stem, r.Chunk.Article, truncate(r.Chunk.Text, 150)),
			})
		}
		sendSSE(c.Writer, flusher, models.SSEEvent{Type: "done"})
		return
	}

	// Build conversation history
	history := h.buildHistory(conv)

	// Send references via SSE
	refs := generator.BuildReferences(bm25Results)
	sendSSE(c.Writer, flusher, models.SSEEvent{
		Type:       "references",
		References: refs,
	})

	// Stream LLM response with history
	events, err := h.gen.StreamChatAnswer(ctx, question, bm25Results, history)
	if err != nil {
		sendSSE(c.Writer, flusher, models.SSEEvent{
			Type:    "error",
			Content: err.Error(),
		})
		return
	}

	var fullAnswer string
	for event := range events {
		sendSSE(c.Writer, flusher, event)
		if event.Type == "done" {
			fullAnswer = event.Content
		}
		if event.Type == "done" || event.Type == "error" {
			break
		}
	}

	// Save to session after streaming completes
	if fullAnswer != "" {
		h.sessions.AddMessage(conv.ID, session.Message{
			Role:    "user",
			Content: question,
			Time:    time.Now(),
		})
		h.sessions.AddMessage(conv.ID, session.Message{
			Role:    "assistant",
			Content: fullAnswer,
			Time:    time.Now(),
		})
	}
}

// DeleteSession removes a conversation session.
func (h *Handler) DeleteSession(c *gin.Context) {
	sessionID := c.Query("session_id")
	if sessionID == "" {
		c.JSON(http.StatusBadRequest, gin.H{"error": "missing 'session_id' parameter"})
		return
	}
	h.sessions.Delete(sessionID)
	c.JSON(http.StatusOK, gin.H{"status": "deleted", "session_id": sessionID})
}

// GetSession returns conversation metadata.
func (h *Handler) GetSession(c *gin.Context) {
	sessionID := c.Query("session_id")
	if sessionID == "" {
		c.JSON(http.StatusBadRequest, gin.H{"error": "missing 'session_id' parameter"})
		return
	}
	conv := h.sessions.Get(sessionID)
	if conv == nil {
		c.JSON(http.StatusNotFound, gin.H{"error": "session not found or expired"})
		return
	}

	messages := make([]models.ConversationMessage, len(conv.Messages))
	for i, m := range conv.Messages {
		messages[i] = models.ConversationMessage{
			Role:    m.Role,
			Content: m.Content,
		}
	}

	c.JSON(http.StatusOK, models.SessionInfo{
		SessionID:       conv.ID,
		Messages:        messages,
		ConversationLen: len(conv.Messages),
		CreatedAt:       conv.CreatedAt.Format(time.RFC3339),
	})
}

// doRetrieval runs the full RAG retrieval pipeline.
func (h *Handler) doRetrieval(ctx context.Context, question string, topK int, topicFilter, levelFilter string) ([]models.SearchResult, string) {
	// 1. Infer topic
	inferredTopics := retriever.InferTopic(question)
	inferredTopic := ""
	if len(inferredTopics) > 0 {
		inferredTopic = inferredTopics[0]
	}

	effectiveTopic := topicFilter
	if effectiveTopic == "" {
		effectiveTopic = inferredTopic
	}

	// 2. BM25 retrieval
	bm25Results := h.bm25.Search(question, topK*2, effectiveTopic, levelFilter)

	// 3. Dense retrieval (if available)
	var allResults []models.SearchResult
	if h.vs != nil && h.vs.IsBuilt() && h.embedder != nil {
		queryVec, err := h.embedder.Embed(ctx, question)
		if err == nil {
			denseResults := h.vs.Search(queryVec, topK*2, effectiveTopic, levelFilter)
			allResults = retriever.FuseResults(bm25Results, denseResults, topK, 60)
		} else {
			log.Printf("[warn] dense search skipped: %v", err)
			allResults = bm25Results
		}
	} else {
		allResults = bm25Results
	}

	if len(allResults) > topK {
		allResults = allResults[:topK]
	}

	return allResults, inferredTopic
}

// buildAnswer generates an LLM answer from retrieved contexts (single-turn).
func (h *Handler) buildAnswer(ctx context.Context, question string, results []models.SearchResult) (string, *models.SourceInfo) {
	return h.buildResponse(ctx, question, results, nil)
}

// buildChatAnswer generates an LLM answer with conversation history.
func (h *Handler) buildChatAnswer(ctx context.Context, question string, results []models.SearchResult, history []models.ConversationMessage) (string, *models.SourceInfo) {
	return h.buildResponse(ctx, question, results, history)
}

// buildResponse is the unified answer builder.
func (h *Handler) buildResponse(ctx context.Context, question string, results []models.SearchResult, history []models.ConversationMessage) (string, *models.SourceInfo) {
	var answer string
	var source *models.SourceInfo

	if h.gen != nil && len(results) > 0 {
		var err error
		if len(history) > 0 {
			answer, err = h.gen.GenerateChatAnswer(ctx, question, results, history)
		} else {
			answer, err = h.gen.GenerateAnswer(ctx, question, results)
		}
		if err != nil {
			log.Printf("[warn] LLM generation failed: %v", err)
			answer = fmt.Sprintf("(LLM 暂时不可用) 检索到 %d 条相关法规片段，请查看下方引用。", len(results))
		}
	} else if len(results) > 0 {
		answer = fmt.Sprintf("(未配置 LLM) 检索到 %d 条相关法规片段，请查看下方引用。", len(results))
	} else {
		answer = "未找到相关法规，请尝试调整问题或查看其他主题。"
	}

	if len(results) > 0 {
		top := results[0].Chunk
		source = &models.SourceInfo{
			LawName:   top.Stem,
			Article:   top.Article,
			Chapter:   top.Chapter,
			Level:     top.Level,
			Topic:     top.Topic,
			Year:      top.Year,
			ExactText: top.Text,
		}
	}

	return answer, source
}

// buildHistory converts session messages to the format expected by the generator.
func (h *Handler) buildHistory(conv *session.Conversation) []models.ConversationMessage {
	if conv == nil || len(conv.Messages) == 0 {
		return nil
	}

	history := make([]models.ConversationMessage, len(conv.Messages))
	for i, m := range conv.Messages {
		history[i] = models.ConversationMessage{
			Role:    m.Role,
			Content: m.Content,
		}
	}
	return history
}

// AskStream handles the streaming Q&A endpoint via SSE.
func (h *Handler) AskStream(c *gin.Context) {
	question := c.Query("q")
	if question == "" {
		c.JSON(http.StatusBadRequest, gin.H{"error": "missing 'q' parameter"})
		return
	}

	// SSE headers
	c.Header("Content-Type", "text/event-stream")
	c.Header("Cache-Control", "no-cache")
	c.Header("Connection", "keep-alive")
	c.Header("X-Accel-Buffering", "no")

	ctx := c.Request.Context()
	flusher, ok := c.Writer.(http.Flusher)
	if !ok {
		c.JSON(http.StatusInternalServerError, gin.H{"error": "streaming not supported"})
		return
	}

	// Infer topic
	inferredTopics := retriever.InferTopic(question)
	effectiveTopic := ""
	if len(inferredTopics) > 0 {
		effectiveTopic = inferredTopics[0]
	}

	// Retrieve
	bm25Results := h.bm25.Search(question, 5, effectiveTopic, "")

	// If no LLM, return retrieval-only via SSE
	if h.gen == nil {
		sendSSE(c.Writer, flusher, models.SSEEvent{
			Type:    "token",
			Content: fmt.Sprintf("(未配置 LLM) 检索到 %d 条相关法规:\n\n", len(bm25Results)),
		})
		for i, r := range bm25Results {
			sendSSE(c.Writer, flusher, models.SSEEvent{
				Type:    "token",
				Content: fmt.Sprintf("%d. %s %s\n   %s\n\n", i+1, r.Chunk.Stem, r.Chunk.Article, truncate(r.Chunk.Text, 150)),
			})
		}
		sendSSE(c.Writer, flusher, models.SSEEvent{Type: "done"})
		return
	}

	// Stream LLM response
	events, err := h.gen.StreamAnswer(ctx, question, bm25Results)
	if err != nil {
		sendSSE(c.Writer, flusher, models.SSEEvent{
			Type:    "error",
			Content: err.Error(),
		})
		return
	}

	for event := range events {
		sendSSE(c.Writer, flusher, event)
		if event.Type == "done" || event.Type == "error" {
			break
		}
	}
}

func sendSSE(w http.ResponseWriter, flusher http.Flusher, event models.SSEEvent) {
	data, _ := json.Marshal(event)
	fmt.Fprintf(w, "data: %s\n\n", data)
	flusher.Flush()
}

func truncate(s string, maxLen int) string {
	runes := []rune(s)
	if len(runes) <= maxLen {
		return s
	}
	return string(runes[:maxLen]) + "..."
}

// CORSMiddleware returns a CORS middleware for development.
func CORSMiddleware() gin.HandlerFunc {
	return func(c *gin.Context) {
		c.Header("Access-Control-Allow-Origin", "*")
		c.Header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
		c.Header("Access-Control-Allow-Headers", "Content-Type, Authorization")
		if c.Request.Method == "OPTIONS" {
			c.AbortWithStatus(204)
			return
		}
		c.Next()
	}
}

// Background helpers
var _ = context.Background // used by handler
