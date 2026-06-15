package main

import (
	"bufio"
	"context"
	"fmt"
	"log"
	"os"
	"path/filepath"
	"strings"
	"time"

	"fa-wen-go/internal/config"
	"fa-wen-go/internal/generator"
	"fa-wen-go/internal/knowledge"
	"fa-wen-go/internal/retriever"
)

const (
	colorReset  = "\033[0m"
	colorRed    = "\033[31m"
	colorGreen  = "\033[32m"
	colorYellow = "\033[33m"
	colorBlue   = "\033[34m"
	colorCyan   = "\033[36m"
	colorBold   = "\033[1m"
)

func main() {
	cfg := config.Load()

	// --- Load Knowledge Base ---
	corpusPath := cfg.CorpusPath
	if _, err := os.Stat(corpusPath); os.IsNotExist(err) {
		altPaths := []string{"data/corpus.json", "../data/corpus.json", "../../data/corpus.json"}
		for _, p := range altPaths {
			abs, _ := filepath.Abs(p)
			if _, err := os.Stat(abs); err == nil {
				corpusPath = abs
				break
			}
		}
	}

	printBanner()

	fmt.Printf("%s加载知识库...%s\n", colorCyan, colorReset)
	kb := knowledge.New()
	if err := kb.Load(corpusPath); err != nil {
		log.Fatalf("%s加载失败: %v%s", colorRed, err, colorReset)
	}
	fmt.Printf("已加载 %d 条法规段落 (%d 部法律)\n", kb.Len(), kb.GetStats().TotalLaws)

	fmt.Printf("构建 BM25 索引...\n")
	bm25 := retriever.NewBM25(kb)
	bm25.BuildIndex()
	fmt.Printf("索引构建完成 (%d 个关键词)\n", bm25.IDFCount())

	// --- Setup Generator ---
	var gen *generator.Generator
	if cfg.DeepSeekAPIKey != "" && cfg.DeepSeekAPIKey != "your-api-key-here" {
		gen = generator.New(cfg.DeepSeekAPIKey, cfg.DeepSeekBaseURL+"/v1", cfg.DeepSeekModel)
		fmt.Printf("%sLLM 已启用 (DeepSeek: %s)%s\n", colorGreen, cfg.DeepSeekModel, colorReset)
	} else {
		fmt.Printf("%s未配置 LLM — 仅展示检索结果%s\n", colorYellow, colorReset)
	}

	fmt.Printf("\n输入问题开始查询，输入 %s:help%s 查看命令列表\n", colorYellow, colorReset)
	fmt.Printf("输入 %s:exit%s 退出\n\n", colorYellow, colorReset)

	scanner := bufio.NewScanner(os.Stdin)
	for {
		fmt.Printf("%s法问> %s", colorBold, colorReset)
		if !scanner.Scan() {
			break
		}
		raw := strings.TrimSpace(scanner.Text())
		if raw == "" {
			continue
		}

		if strings.HasPrefix(raw, ":") {
			handleCommand(raw[1:], kb, bm25)
			continue
		}

		// Process query
		t0 := time.Now()

		// Infer topic
		inferredTopics := retriever.InferTopic(raw)
		inferredTopic := ""
		if len(inferredTopics) > 0 {
			inferredTopic = inferredTopics[0]
		}

		// Retrieve
		results := bm25.Search(raw, 5, inferredTopic, "")

		if len(results) == 0 {
			fmt.Printf("\n%s未找到相关法规%s\n\n", colorRed, colorReset)
			continue
		}

		retrievalMs := time.Since(t0).Seconds() * 1000

		// Generate answer
		if gen != nil {
			fmt.Printf("\n%s💡 正在生成回答...%s\n", colorCyan, colorReset)
			genStart := time.Now()

			ctx, cancel := context.WithTimeout(context.Background(), 60*time.Second)
			answer, err := gen.GenerateAnswer(ctx, raw, results)
			cancel()

			if err != nil {
				fmt.Printf("%s生成失败: %v%s\n", colorRed, err, colorReset)
			} else {
				fmt.Printf("\n%s%s📋 回答:%s%s\n", colorBold, colorGreen, colorReset, colorReset)
				fmt.Printf("  %s\n", answer)
			}

			genMs := time.Since(genStart).Seconds() * 1000
			fmt.Printf("\n%s⏱ 检索: %.0fms | 生成: %.0fms | 主题: %s%s\n",
				colorCyan, retrievalMs, genMs, inferredTopic, colorReset)
		} else {
			fmt.Printf("\n%s📚 检索到 %d 条相关法规 (检索耗时: %.0fms):%s\n",
				colorCyan, len(results), retrievalMs, colorReset)
		}

		// Show references
		fmt.Printf("\n%s📖 相关法条:%s\n", colorBold, colorReset)
		for i, r := range results {
			c := r.Chunk
			fmt.Printf("  %d. %s%s %s%s", i+1, colorYellow, c.Stem, c.Article, colorReset)
			if c.Chapter != "" {
				fmt.Printf(" [%s]", c.Chapter)
			}
			fmt.Printf(" | %s | %s (置信度: %.0f%%)\n", c.Level, c.Topic, r.Score*100)
			snippet := c.Text
			if len([]rune(snippet)) > 120 {
				snippet = string([]rune(snippet)[:120]) + "..."
			}
			fmt.Printf("     %s\n", snippet)
		}
		fmt.Println()
	}

	fmt.Printf("\n%s再见！%s\n", colorCyan, colorReset)
}

func handleCommand(cmd string, kb *knowledge.KnowledgeBase, bm25 *retriever.BM25Retriever) {
	cmd = strings.ToLower(strings.TrimSpace(cmd))
	switch {
	case cmd == "exit" || cmd == "quit":
		fmt.Printf("%s再见！%s\n", colorCyan, colorReset)
		os.Exit(0)
	case cmd == "help":
		fmt.Printf("%s可用命令:%s\n", colorBold, colorReset)
		fmt.Printf("  %s:help%s    - 显示帮助\n", colorYellow, colorReset)
		fmt.Printf("  %s:topics%s  - 列出所有主题\n", colorYellow, colorReset)
		fmt.Printf("  %s:stats%s   - 显示知识库统计\n", colorYellow, colorReset)
		fmt.Printf("  %s:exit%s    - 退出\n", colorYellow, colorReset)
	case cmd == "topics":
		for _, t := range kb.SortedTopics() {
			count := len(kb.FilterByTopic(t))
			fmt.Printf("  %s (%d 条)\n", t, count)
		}
	case cmd == "stats":
		s := kb.GetStats()
		fmt.Printf("总法规数: %d\n", s.TotalLaws)
		fmt.Printf("总段落数: %d\n", s.TotalChunks)
		fmt.Printf("主题分布:\n")
		for t, c := range s.Topics {
			fmt.Printf("  %s: %d\n", t, c)
		}
	default:
		fmt.Printf("%s未知命令: %s%s\n", colorRed, cmd, colorReset)
	}
}

func printBanner() {
	fmt.Printf("%s%s\n", colorBlue, colorBold)
	fmt.Println("╔══════════════════════════════════════════════════╗")
	fmt.Println("║       法问 (FaWen) RAG — 法律问答系统            ║")
	fmt.Println("║    基于 436 部中国法律法规的 RAG 问答助手         ║")
	fmt.Println("╚══════════════════════════════════════════════════╝")
	fmt.Printf("%s\n", colorReset)
}
