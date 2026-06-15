package retriever

import (
	"sort"

	"fa-wen-go/internal/models"
)

// HybridRetriever combines BM25 and dense vector search using RRF.
type HybridRetriever struct {
	bm25   *BM25Retriever
	vector VectorStore
}

// VectorStore is the interface for dense vector search.
type VectorStore interface {
	Search(queryVector []float64, topK int, topicFilter, levelFilter string) []models.SearchResult
	IsBuilt() bool
}

// NewHybrid creates a hybrid retriever.
func NewHybrid(bm25 *BM25Retriever, vector VectorStore) *HybridRetriever {
	return &HybridRetriever{
		bm25:   bm25,
		vector: vector,
	}
}

// Search performs hybrid search with RRF fusion.
func (h *HybridRetriever) Search(query string, topK int, topicFilter, levelFilter string) []models.SearchResult {
	if topK <= 0 {
		topK = 5
	}

	bm25Results := h.bm25.Search(query, topK*2, topicFilter, levelFilter)

	if h.vector == nil || !h.vector.IsBuilt() {
		if len(bm25Results) > topK {
			bm25Results = bm25Results[:topK]
		}
		return bm25Results
	}

	// Note: dense search requires query embedding from caller
	// Use SearchWithDense for full hybrid
	return bm25Results
}

// FuseResults merges BM25 and dense results using Reciprocal Rank Fusion.
func FuseResults(bm25Results, denseResults []models.SearchResult, topK, k int) []models.SearchResult {
	if k <= 0 {
		k = 60
	}

	type idScore struct {
		chunk *models.Chunk
		score float64
		mode  string
	}
	merged := make(map[int]*idScore)

	getID := func(r models.SearchResult) int {
		return r.Chunk.ChunkID
	}

	for rank, r := range bm25Results {
		rrfScore := 1.0 / float64(k+rank+1)
		id := getID(r)
		if existing, ok := merged[id]; ok {
			existing.score += rrfScore
		} else {
			merged[id] = &idScore{chunk: &r.Chunk, score: rrfScore, mode: "bm25"}
		}
	}

	for rank, r := range denseResults {
		rrfScore := 1.0 / float64(k+rank+1)
		id := getID(r)
		if existing, ok := merged[id]; ok {
			existing.score += rrfScore
			existing.mode = "hybrid"
		} else {
			merged[id] = &idScore{chunk: &r.Chunk, score: rrfScore, mode: "dense"}
		}
	}

	// Collect and sort
	items := make([]*idScore, 0, len(merged))
	for _, f := range merged {
		items = append(items, f)
	}
	sort.Slice(items, func(i, j int) bool {
		return items[i].score > items[j].score
	})

	var results []models.SearchResult
	for i, item := range items {
		if i >= topK {
			break
		}
		results = append(results, models.SearchResult{
			Chunk: *item.chunk,
			Score: item.score,
			Mode:  item.mode,
		})
	}
	return results
}

// SearchWithDense performs hybrid search with given dense results.
func (h *HybridRetriever) SearchWithDense(query string, denseResults []models.SearchResult, topK int, topicFilter, levelFilter string) []models.SearchResult {
	if topK <= 0 {
		topK = 5
	}
	bm25Results := h.bm25.Search(query, topK*2, topicFilter, levelFilter)
	return FuseResults(bm25Results, denseResults, topK, 60)
}
