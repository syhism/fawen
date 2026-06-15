package embedder

import (
	"context"
	"fmt"

	openai "github.com/sashabaranov/go-openai"
)

// Embedder defines the interface for text embedding.
type Embedder interface {
	Embed(ctx context.Context, text string) ([]float64, error)
	EmbedBatch(ctx context.Context, texts []string) ([][]float64, error)
	Dim() int
}

// DeepSeekEmbedder uses DeepSeek's OpenAI-compatible embedding API.
type DeepSeekEmbedder struct {
	client *openai.Client
	model  string
}

// NewDeepSeek creates a new DeepSeek embedder.
func NewDeepSeek(apiKey, baseURL, model string) *DeepSeekEmbedder {
	cfg := openai.DefaultConfig(apiKey)
	cfg.BaseURL = baseURL
	return &DeepSeekEmbedder{
		client: openai.NewClientWithConfig(cfg),
		model:  model,
	}
}

// Embed returns the embedding vector for a single text.
func (d *DeepSeekEmbedder) Embed(ctx context.Context, text string) ([]float64, error) {
	resp, err := d.client.CreateEmbeddings(ctx, openai.EmbeddingRequest{
		Model: openai.EmbeddingModel(d.model),
		Input: []string{text},
	})
	if err != nil {
		return nil, fmt.Errorf("embed: %w", err)
	}
	if len(resp.Data) == 0 {
		return nil, fmt.Errorf("embed: empty response")
	}
	return f32ToF64(resp.Data[0].Embedding), nil
}

// EmbedBatch returns embeddings for multiple texts.
func (d *DeepSeekEmbedder) EmbedBatch(ctx context.Context, texts []string) ([][]float64, error) {
	resp, err := d.client.CreateEmbeddings(ctx, openai.EmbeddingRequest{
		Model: openai.EmbeddingModel(d.model),
		Input: texts,
	})
	if err != nil {
		return nil, fmt.Errorf("embed batch: %w", err)
	}

	embeddings := make([][]float64, len(resp.Data))
	for _, item := range resp.Data {
		embeddings[item.Index] = f32ToF64(item.Embedding)
	}
	return embeddings, nil
}

// Dim returns the embedding dimension (depends on model).
func (d *DeepSeekEmbedder) Dim() int {
	return 1536 // text-embedding-3-small default
}

func f32ToF64(in []float32) []float64 {
	out := make([]float64, len(in))
	for i, v := range in {
		out[i] = float64(v)
	}
	return out
}
