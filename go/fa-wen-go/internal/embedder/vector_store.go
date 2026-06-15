package embedder

import (
	"context"
	"fmt"
	"math"
	"sort"
	"sync"

	"fa-wen-go/internal/knowledge"
	"fa-wen-go/internal/models"
)

// VectorStore is an in-memory vector store with cosine similarity search.
// Zero external dependencies — perfect for portfolio demos.
type VectorStore struct {
	kb           *knowledge.KnowledgeBase
	emb          Embedder
	vectors      []vectorEntry // parallel to kb chunks
	dim          int
	built        bool
	mu           sync.RWMutex
}

type vectorEntry struct {
	vector []float64
	norm   float64 // pre-computed L2 norm for fast cosine
}

// NewVectorStore creates an in-memory vector store.
func NewVectorStore(kb *knowledge.KnowledgeBase, emb Embedder) *VectorStore {
	return &VectorStore{
		kb:  kb,
		emb: emb,
		dim: emb.Dim(),
	}
}

// BuildIndex computes embeddings for all chunks in the knowledge base.
// This should be called once at startup.
func (vs *VectorStore) BuildIndex(ctx context.Context, batchSize int) error {
	chunks := vs.kb.AllChunks()
	n := len(chunks)
	if n == 0 {
		return fmt.Errorf("empty knowledge base")
	}

	vs.vectors = make([]vectorEntry, n)

	if batchSize <= 0 {
		batchSize = 64
	}

	for i := 0; i < n; i += batchSize {
		end := i + batchSize
		if end > n {
			end = n
		}

		batch := make([]string, 0, end-i)
		for j := i; j < end; j++ {
			batch = append(batch, chunks[j].Text)
		}

		embeddings, err := vs.emb.EmbedBatch(ctx, batch)
		if err != nil {
			return fmt.Errorf("embed batch [%d:%d]: %w", i, end, err)
		}

		for k, emb := range embeddings {
			norm := 0.0
			for _, v := range emb {
				norm += v * v
			}
			norm = math.Sqrt(norm)
			vs.vectors[i+k] = vectorEntry{vector: emb, norm: norm}
		}

		// Yield to context cancellation
		select {
		case <-ctx.Done():
			return ctx.Err()
		default:
		}
	}

	vs.mu.Lock()
	vs.built = true
	vs.mu.Unlock()

	return nil
}

// Search performs approximate nearest neighbor search via cosine similarity.
func (vs *VectorStore) Search(queryVector []float64, topK int, topicFilter, levelFilter string) []models.SearchResult {
	vs.mu.RLock()
	defer vs.mu.RUnlock()

	if !vs.built {
		return nil
	}

	queryNorm := 0.0
	for _, v := range queryVector {
		queryNorm += v * v
	}
	queryNorm = math.Sqrt(queryNorm)

	if queryNorm == 0 {
		return nil
	}

	// Determine candidate indices
	candidateIndices := vs.filterCandidates(topicFilter, levelFilter)

	type scored struct {
		idx   int
		score float64
	}

	var results []scored
	for _, idx := range candidateIndices {
		entry := vs.vectors[idx]
		if entry.norm == 0 {
			continue
		}

		// Cosine similarity = dot(A,B) / (|A| * |B|)
		dot := 0.0
		for i, v := range queryVector {
			dot += v * entry.vector[i]
		}
		cosSim := dot / (queryNorm * entry.norm)
		if cosSim > 0.3 { // Minimum relevance threshold
			results = append(results, scored{idx, cosSim})
		}
	}

	sort.Slice(results, func(i, j int) bool {
		return results[i].score > results[j].score
	})

	if topK <= 0 {
		topK = 5
	}
	if len(results) > topK {
		results = results[:topK]
	}

	chunks := vs.kb.AllChunks()
	var final []models.SearchResult
	for _, r := range results {
		final = append(final, models.SearchResult{
			Chunk: chunks[r.idx],
			Score: r.score,
			Mode:  "dense",
		})
	}
	return final
}

func (vs *VectorStore) filterCandidates(topic, level string) []int {
	chunks := vs.kb.AllChunks()
	if topic == "" && level == "" {
		indices := make([]int, len(chunks))
		for i := range indices {
			indices[i] = i
		}
		return indices
	}

	if topic != "" && level != "" {
		t := vs.kb.FilterByTopic(topic)
		l := vs.kb.FilterByLevel(level)
		return intersect(t, l)
	}
	if topic != "" {
		return vs.kb.FilterByTopic(topic)
	}
	return vs.kb.FilterByLevel(level)
}

// IsBuilt returns whether the vector index is ready.
func (vs *VectorStore) IsBuilt() bool {
	vs.mu.RLock()
	defer vs.mu.RUnlock()
	return vs.built
}

// Store vectors for testing / pre-computed usage.
func (vs *VectorStore) StoreVectors(vectors []vectorEntry) {
	vs.mu.Lock()
	defer vs.mu.Unlock()
	vs.vectors = vectors
	vs.built = true
}

func intersect(a, b []int) []int {
	set := make(map[int]bool, len(b))
	for _, v := range b {
		set[v] = true
	}
	var result []int
	for _, v := range a {
		if set[v] {
			result = append(result, v)
		}
	}
	return result
}
