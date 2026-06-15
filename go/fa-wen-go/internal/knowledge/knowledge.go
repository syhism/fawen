package knowledge

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"sort"

	"fa-wen-go/internal/models"
)

// KnowledgeBase loads and indexes the pre-processed legal corpus.
type KnowledgeBase struct {
	corpus  *models.Corpus
	byTopic map[string][]int // topic -> chunk indices
	byLevel map[string][]int // level -> chunk indices
}

// New creates an empty KnowledgeBase.
func New() *KnowledgeBase {
	return &KnowledgeBase{
		byTopic: make(map[string][]int),
		byLevel: make(map[string][]int),
	}
}

// Load reads and indexes the corpus JSON file.
func (kb *KnowledgeBase) Load(corpusPath string) error {
	// Resolve relative paths
	if !filepath.IsAbs(corpusPath) {
		abs, err := filepath.Abs(corpusPath)
		if err != nil {
			return fmt.Errorf("resolve corpus path: %w", err)
		}
		corpusPath = abs
	}

	data, err := os.ReadFile(corpusPath)
	if err != nil {
		return fmt.Errorf("read corpus file: %w", err)
	}

	var corpus models.Corpus
	if err := json.Unmarshal(data, &corpus); err != nil {
		return fmt.Errorf("parse corpus JSON: %w", err)
	}

	kb.corpus = &corpus

	// Build topic and level indexes
	for i, chunk := range corpus.Chunks {
		kb.byTopic[chunk.Topic] = append(kb.byTopic[chunk.Topic], i)
		kb.byLevel[chunk.Level] = append(kb.byLevel[chunk.Level], i)
	}

	return nil
}

// Chunk returns the chunk at the given index.
func (kb *KnowledgeBase) Chunk(idx int) *models.Chunk {
	if idx < 0 || idx >= len(kb.corpus.Chunks) {
		return nil
	}
	return &kb.corpus.Chunks[idx]
}

// Len returns the total number of chunks.
func (kb *KnowledgeBase) Len() int {
	if kb.corpus == nil {
		return 0
	}
	return len(kb.corpus.Chunks)
}

// AllChunks returns all chunks (read-only slice for iteration).
func (kb *KnowledgeBase) AllChunks() []models.Chunk {
	if kb.corpus == nil {
		return nil
	}
	return kb.corpus.Chunks
}

// FilterByTopic returns chunk indices matching a topic.
func (kb *KnowledgeBase) FilterByTopic(topic string) []int {
	return kb.byTopic[topic]
}

// FilterByLevel returns chunk indices matching a level.
func (kb *KnowledgeBase) FilterByLevel(level string) []int {
	return kb.byLevel[level]
}

// GetTopics returns a sorted list of topic -> chunk count.
func (kb *KnowledgeBase) GetTopics() map[string]int {
	topics := make(map[string]int)
	for t, indices := range kb.byTopic {
		topics[t] = len(indices)
	}
	return topics
}

// GetStats returns knowledge base statistics.
func (kb *KnowledgeBase) GetStats() models.StatsResponse {
	if kb.corpus == nil {
		return models.StatsResponse{}
	}
	return models.StatsResponse{
		TotalLaws:   kb.corpus.Meta.TotalDocs,
		TotalChunks: kb.corpus.Meta.TotalChunks,
		Topics:      kb.corpus.Meta.TopicDistribution,
		Levels:      kb.corpus.Meta.LevelDistribution,
	}
}

// SortedTopics returns topics sorted by name.
func (kb *KnowledgeBase) SortedTopics() []string {
	topics := kb.GetTopics()
	names := make([]string, 0, len(topics))
	for t := range topics {
		names = append(names, t)
	}
	sort.Strings(names)
	return names
}

// IsLoaded returns whether the knowledge base is initialized.
func (kb *KnowledgeBase) IsLoaded() bool {
	return kb.corpus != nil
}
