package models

// Chunk represents a single paragraph/section from a legal document.
type Chunk struct {
	ChunkID    int    `json:"chunk_id"`
	Stem       string `json:"stem"`       // law name + year
	Chapter    string `json:"chapter"`    // chapter title
	Article    string `json:"article"`    // article number/name
	Text       string `json:"text"`       // full text content
	TextLength int    `json:"text_length"`
	Level      string `json:"level"`      // 国家级/省级/市级
	Topic      string `json:"topic"`      // topic category
	Year       int    `json:"year"`
	IsAppendix bool   `json:"is_appendix"`
}

// TagInfo maps a law name to its metadata.
type TagInfo struct {
	Level string `json:"level"`
	Topic string `json:"topic"`
	Year  int    `json:"year"`
}

// CorpusMeta holds the metadata about the corpus.
type CorpusMeta struct {
	GeneratedAt        string         `json:"generated_at"`
	TotalChunks        int            `json:"total_chunks"`
	TotalDocs          int            `json:"total_docs"`
	TopicDistribution  map[string]int `json:"topic_distribution"`
	LevelDistribution  map[string]int `json:"level_distribution"`
}

// Corpus is the top-level JSON structure.
type Corpus struct {
	Meta   CorpusMeta         `json:"meta"`
	Chunks []Chunk            `json:"chunks"`
	TagMap map[string]TagInfo `json:"tag_map"`
}

// SearchResult represents a single retrieved chunk with its relevance score.
type SearchResult struct {
	Chunk Chunk
	Score float64
	Mode  string // "bm25" or "dense"
}

// QuestionRequest is the incoming API request for /api/ask.
type QuestionRequest struct {
	Question    string `json:"question" binding:"required"`
	TopK        int    `json:"top_k"`
	TopicFilter string `json:"topic_filter,omitempty"`
	LevelFilter string `json:"level_filter,omitempty"`
}

// SourceInfo identifies the legal source of an answer.
type SourceInfo struct {
	LawName   string `json:"law_name"`
	Article   string `json:"article"`
	Chapter   string `json:"chapter"`
	Level     string `json:"level"`
	Topic     string `json:"topic"`
	Year      int    `json:"year"`
	ExactText string `json:"exact_text"`
}

// Reference is a related legal article for further reading.
type Reference struct {
	LawName     string `json:"law_name"`
	Article     string `json:"article"`
	TextSnippet string `json:"text_snippet"`
	Topic       string `json:"topic"`
	Level       string `json:"level"`
}

// AnswerResponse is the JSON response for /api/ask.
type AnswerResponse struct {
	Answer           string      `json:"answer"`
	Source           *SourceInfo `json:"source,omitempty"`
	References       []Reference `json:"references"`
	InferredTopic    string      `json:"inferred_topic"`
	RetrievalTimeMs  float64     `json:"retrieval_time_ms"`
	GenerationTimeMs float64     `json:"generation_time_ms"`
}

// StatsResponse summarizes the knowledge base.
type StatsResponse struct {
	TotalLaws   int            `json:"total_laws"`
	TotalChunks int            `json:"total_chunks"`
	Topics      map[string]int `json:"topics"`
	Levels      map[string]int `json:"levels"`
}

// SSEEvent is a single event pushed via Server-Sent Events during streaming.
type SSEEvent struct {
	Type       string      `json:"type"` // "token", "source", "done", "error", "session", "references"
	Content    string      `json:"content,omitempty"`
	Source     *SourceInfo `json:"source,omitempty"`
	References []Reference `json:"references,omitempty"`
	SessionID  string      `json:"session_id,omitempty"`
}

// ChatRequest is the incoming request for multi-turn conversation.
type ChatRequest struct {
	SessionID   string `json:"session_id,omitempty"`
	Question    string `json:"question" binding:"required"`
	TopK        int    `json:"top_k"`
	TopicFilter string `json:"topic_filter,omitempty"`
	LevelFilter string `json:"level_filter,omitempty"`
}

// ChatResponse is the JSON response for multi-turn chat.
type ChatResponse struct {
	SessionID        string      `json:"session_id"`
	Answer           string      `json:"answer"`
	Source           *SourceInfo `json:"source,omitempty"`
	References       []Reference `json:"references"`
	InferredTopic    string      `json:"inferred_topic"`
	ConversationLen  int         `json:"conversation_len"`
	RetrievalTimeMs  float64     `json:"retrieval_time_ms"`
	GenerationTimeMs float64     `json:"generation_time_ms"`
}

// ConversationMessage is a lightweight history entry for LLM context.
type ConversationMessage struct {
	Role    string `json:"role"` // "user" or "assistant"
	Content string `json:"content"`
}

// SessionInfo provides conversation metadata for the frontend.
type SessionInfo struct {
	SessionID       string                `json:"session_id"`
	Messages        []ConversationMessage `json:"messages"`
	ConversationLen int                   `json:"conversation_len"`
	CreatedAt       string                `json:"created_at"`
}
