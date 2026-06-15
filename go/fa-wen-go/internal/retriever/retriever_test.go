package retriever

import (
	"testing"

	"fa-wen-go/internal/knowledge"
)

func TestBM25BuildIndex(t *testing.T) {
	kb := knowledge.New()
	b := NewBM25(kb)

	// Build with no data
	b.BuildIndex()
	if b.IsBuilt() {
		t.Error("should not be built with empty KB")
	}
}

func TestBM25Search(t *testing.T) {
	// Manual test chunks
	kb := knowledge.New()
	// We can't easily inject chunks without corpus.json,
	// so this tests the nil/empty path
	b := NewBM25(kb)
	results := b.Search("测试", 5, "", "")
	if len(results) != 0 {
		t.Errorf("expected 0 results from empty KB, got %d", len(results))
	}
}

func TestTopicInferrer(t *testing.T) {
	tests := []struct {
		query    string
		hasTopic bool
		first    string
	}{
		{"养狗要办什么证", true, "城市管理"},
		{"酒后驾驶怎么处罚", true, "交通管理"},
		{"工厂排放废水标准", true, "环境保护"},
		{"租房合同纠纷", true, "房屋管理"},
		{"食品安全问题", true, "食品药品管理"},
		{"xxxxx", false, ""},
	}

	for _, tt := range tests {
		topics := InferTopic(tt.query)
		if tt.hasTopic && len(topics) == 0 {
			t.Errorf("query %q: expected topics, got none", tt.query)
		}
		if tt.hasTopic && len(topics) > 0 && topics[0] != tt.first {
			t.Errorf("query %q: expected first topic %q, got %q", tt.query, tt.first, topics[0])
		}
		if !tt.hasTopic && len(topics) > 0 {
			t.Errorf("query %q: expected no topics, got %v", tt.query, topics)
		}
	}
}

func TestExpandQuery(t *testing.T) {
	cases := []struct {
		in       string
		expanded bool
	}{
		{"养狗要办什么证", true},
		{"酒后驾驶怎么处罚", false}, // "酒驾" triggers, not "酒后驾驶"
		{"普通问题", false},
	}

	for _, c := range cases {
		result := expandQuery(c.in)
		if c.expanded && result == c.in {
			t.Errorf("query %q should be expanded, got same", c.in)
		}
	}
}

func TestIntersect(t *testing.T) {
	a := []int{1, 2, 3, 4, 5}
	b := []int{3, 4, 5, 6, 7}
	result := intersect(a, b)
	expected := []int{3, 4, 5}
	if len(result) != len(expected) {
		t.Fatalf("expected %d items, got %d", len(expected), len(result))
	}
	for i, v := range expected {
		if result[i] != v {
			t.Errorf("position %d: expected %d, got %d", i, v, result[i])
		}
	}
}

func TestFuseResults(t *testing.T) {
	// Test RRF fusion with empty inputs
	result := FuseResults(nil, nil, 5, 60)
	if len(result) != 0 {
		t.Errorf("expected 0 results from empty inputs, got %d", len(result))
	}
}

func TestStopWords(t *testing.T) {
	sw := makeStopWords()
	mustStop := []string{"的", "了", "在", "是", "法律", "法规", "规定"}
	for _, w := range mustStop {
		if _, ok := sw[w]; !ok {
			t.Errorf("expected %q in stop words", w)
		}
	}
}
