package generator

import (
	"context"
	"fmt"
	"io"
	"strings"

	"fa-wen-go/internal/models"

	openai "github.com/sashabaranov/go-openai"
)

const systemPrompt = `你是"法问"系统的专业法律顾问。你的任务是基于提供的法律法规片段回答用户问题。

## 核心规则
1. **仅依据提供的法律片段回答**，不要编造或使用你自身的法律知识
2. 如果提供的片段无法回答该问题，明确告知"当前知识库未覆盖该问题，建议查阅相关法律法规或咨询专业律师"
3. 回答时必须注明引用的法律法规名称和具体条款号
4. 回答要简洁专业，直接给出结论，避免冗长
5. 如果涉及多条法规，按相关性排序

## 回答格式
- 先给出直接答案
- 然后列出引用的法条出处
- 如有必要，补充简要说明`

const multiTurnSystemPrompt = `你是"法问"系统的专业法律顾问。你正在进行多轮对话，用户的每个问题可能是对之前问题的追问或延伸。

## 核心规则
1. **仅依据提供的法律片段回答**，不要编造或使用你自身的法律知识
2. 请关注对话历史中的上下文，理解用户追问的意图
3. 如果当前提供的法律片段无法回答该问题，明确告知"当前知识库未覆盖该问题，建议查阅相关法律法规或咨询专业律师"
4. 回答时必须注明引用的法律法规名称和具体条款号
5. 回答要简洁专业，直接给出结论，避免冗长
6. 如果涉及多条法规，按相关性排序
7. 当用户使用代词（如"它""这个""那条"）指代之前讨论的内容时，请结合对话历史理解

## 回答格式
- 先给出直接答案
- 然后列出引用的法条出处
- 如有必要，补充简要说明`

// Generator handles LLM-based answer generation.
type Generator struct {
	client *openai.Client
	model  string
}

// New creates a new Generator using OpenAI-compatible API.
func New(apiKey, baseURL, model string) *Generator {
	cfg := openai.DefaultConfig(apiKey)
	cfg.BaseURL = baseURL
	return &Generator{
		client: openai.NewClientWithConfig(cfg),
		model:  model,
	}
}

// GenerateAnswer calls the LLM with retrieved contexts and returns the answer.
func (g *Generator) GenerateAnswer(ctx context.Context, question string, contexts []models.SearchResult) (string, error) {
	messages := g.buildMessages(question, contexts, nil)
	return g.doChatCompletion(ctx, messages)
}

// GenerateChatAnswer generates an answer with full conversation history.
// Each turn still does fresh RAG — the history provides conversational context for the LLM.
func (g *Generator) GenerateChatAnswer(ctx context.Context, question string, contexts []models.SearchResult, history []models.ConversationMessage) (string, error) {
	messages := g.buildMessages(question, contexts, history)
	return g.doChatCompletion(ctx, messages)
}

// StreamAnswer streams the LLM response token by token (single-turn).
func (g *Generator) StreamAnswer(ctx context.Context, question string, contexts []models.SearchResult) (<-chan models.SSEEvent, error) {
	messages := g.buildMessages(question, contexts, nil)
	return g.streamCompletion(ctx, messages, contexts)
}

// StreamChatAnswer streams the LLM response with conversation history.
func (g *Generator) StreamChatAnswer(ctx context.Context, question string, contexts []models.SearchResult, history []models.ConversationMessage) (<-chan models.SSEEvent, error) {
	messages := g.buildMessages(question, contexts, history)
	return g.streamCompletion(ctx, messages, contexts)
}

func (g *Generator) doChatCompletion(ctx context.Context, messages []openai.ChatCompletionMessage) (string, error) {
	resp, err := g.client.CreateChatCompletion(ctx, openai.ChatCompletionRequest{
		Model:       g.model,
		Messages:    messages,
		Temperature: 0.3,
		MaxTokens:   1024,
	})
	if err != nil {
		return "", fmt.Errorf("generate: %w", err)
	}

	if len(resp.Choices) == 0 {
		return "", fmt.Errorf("generate: empty response")
	}

	return resp.Choices[0].Message.Content, nil
}

func (g *Generator) streamCompletion(ctx context.Context, messages []openai.ChatCompletionMessage, contexts []models.SearchResult) (<-chan models.SSEEvent, error) {
	stream, err := g.client.CreateChatCompletionStream(ctx, openai.ChatCompletionRequest{
		Model:       g.model,
		Messages:    messages,
		Temperature: 0.3,
		MaxTokens:   1024,
		Stream:      true,
	})
	if err != nil {
		return nil, fmt.Errorf("stream: %w", err)
	}

	events := make(chan models.SSEEvent, 100)

	go func() {
		defer close(events)
		defer stream.Close()

		// Send source info first
		if len(contexts) > 0 {
			top := contexts[0].Chunk
			events <- models.SSEEvent{
				Type: "source",
				Source: &models.SourceInfo{
					LawName: top.Stem,
					Article: top.Article,
					Chapter: top.Chapter,
					Level:   top.Level,
					Topic:   top.Topic,
					Year:    top.Year,
				},
			}
		}

		// Stream tokens
		fullText := strings.Builder{}
		for {
			response, err := stream.Recv()
			if err == io.EOF {
				break
			}
			if err != nil {
				events <- models.SSEEvent{
					Type:    "error",
					Content: err.Error(),
				}
				return
			}

			if len(response.Choices) > 0 {
				delta := response.Choices[0].Delta.Content
				if delta != "" {
					fullText.WriteString(delta)
					events <- models.SSEEvent{
						Type:    "token",
						Content: delta,
					}
				}
			}
		}

		// Send done with full text
		events <- models.SSEEvent{
			Type:    "done",
			Content: fullText.String(),
		}
	}()

	return events, nil
}

// buildMessages constructs the chat messages array for RAG.
// If history is non-empty, uses multi-turn system prompt and includes history.
func (g *Generator) buildMessages(question string, contexts []models.SearchResult, history []models.ConversationMessage) []openai.ChatCompletionMessage {
	var messages []openai.ChatCompletionMessage

	// Build RAG context string
	ragContext := buildRAGContext(contexts)

	// Choose system prompt based on whether we have history
	if len(history) > 0 {
		// Multi-turn: system prompt + RAG context
		sysMsg := multiTurnSystemPrompt + "\n\n" + ragContext
		messages = append(messages, openai.ChatCompletionMessage{
			Role:    openai.ChatMessageRoleSystem,
			Content: sysMsg,
		})

		// Append conversation history
		for _, h := range history {
			role := openai.ChatMessageRoleUser
			if h.Role == "assistant" {
				role = openai.ChatMessageRoleAssistant
			}
			messages = append(messages, openai.ChatCompletionMessage{
				Role:    role,
				Content: h.Content,
			})
		}

		// Append current question
		messages = append(messages, openai.ChatCompletionMessage{
			Role:    openai.ChatMessageRoleUser,
			Content: question,
		})
	} else {
		// Single-turn: system prompt + RAG context as part of system message
		sysMsg := systemPrompt + "\n\n" + ragContext
		messages = append(messages, openai.ChatCompletionMessage{
			Role:    openai.ChatMessageRoleSystem,
			Content: sysMsg,
		})
		messages = append(messages, openai.ChatCompletionMessage{
			Role:    openai.ChatMessageRoleUser,
			Content: question,
		})
	}

	return messages
}

// buildRAGContext formats retrieved chunks into a context string.
func buildRAGContext(contexts []models.SearchResult) string {
	var sb strings.Builder
	sb.WriteString("## 相关法律法规片段\n\n")
	for i, ctx := range contexts {
		c := ctx.Chunk
		sb.WriteString(fmt.Sprintf("【%d】来源：%s", i+1, c.Stem))
		if c.Article != "" {
			sb.WriteString(fmt.Sprintf(" %s", c.Article))
		}
		if c.Chapter != "" {
			sb.WriteString(fmt.Sprintf(" %s", c.Chapter))
		}
		sb.WriteString(fmt.Sprintf("\n层级：%s | 主题：%s", c.Level, c.Topic))
		sb.WriteString(fmt.Sprintf("\n内容：%s\n\n", c.Text))
	}
	return sb.String()
}

// BuildReferences converts search results to Reference list for API response.
func BuildReferences(results []models.SearchResult) []models.Reference {
	var refs []models.Reference
	for _, r := range results {
		snippet := r.Chunk.Text
		if len(snippet) > 200 {
			snippet = snippet[:200] + "..."
		}
		refs = append(refs, models.Reference{
			LawName:     r.Chunk.Stem,
			Article:     r.Chunk.Article,
			TextSnippet: snippet,
			Topic:       r.Chunk.Topic,
			Level:       r.Chunk.Level,
		})
	}
	return refs
}
