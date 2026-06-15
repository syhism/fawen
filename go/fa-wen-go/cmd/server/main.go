package main

import (
	"context"
	"fmt"
	"log"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"syscall"
	"time"

	"fa-wen-go/internal/config"
	"fa-wen-go/internal/embedder"
	"fa-wen-go/internal/generator"
	"fa-wen-go/internal/handler"
	"fa-wen-go/internal/knowledge"
	"fa-wen-go/internal/retriever"
	"fa-wen-go/internal/router"
	"fa-wen-go/internal/session"

	"github.com/gin-gonic/gin"
)

func main() {
	cfg := config.Load()

	// Diagnostics
	if cfg.DeepSeekAPIKey != "" && cfg.DeepSeekAPIKey != "your-api-key-here" {
		log.Printf("[init] DeepSeek API configured: model=%s, base=%s", cfg.DeepSeekModel, cfg.DeepSeekBaseURL)
	} else {
		log.Printf("[init] ⚠  DeepSeek API key not set — LLM generation disabled")
		log.Printf("[init]    Create a .env file with DEEPSEEK_API_KEY=sk-xxx")
	}

	// --- Load Knowledge Base ---
	kb := knowledge.New()
	corpusPath := cfg.CorpusPath
	if _, err := os.Stat(corpusPath); os.IsNotExist(err) {
		// Try alternative paths
		altPaths := []string{"data/corpus.json", "../data/corpus.json", "../../data/corpus.json"}
		for _, p := range altPaths {
			abs, _ := filepath.Abs(p)
			if _, err := os.Stat(abs); err == nil {
				corpusPath = abs
				break
			}
		}
	}

	log.Printf("[init] loading corpus from %s", corpusPath)
	if err := kb.Load(corpusPath); err != nil {
		log.Fatalf("[fatal] load knowledge base: %v", err)
	}
	log.Printf("[init] loaded %d chunks from %d laws", kb.Len(), kb.GetStats().TotalLaws)

	// --- Build BM25 Index ---
	bm25 := retriever.NewBM25(kb)
	log.Printf("[init] building BM25 index...")
	bm25.BuildIndex()
	log.Printf("[init] BM25 index ready (%d documents)", kb.Len())

	// --- Setup Embedder ---
	var emb embedder.Embedder
	var vs *embedder.VectorStore

	if cfg.DeepSeekAPIKey != "" && cfg.DeepSeekAPIKey != "your-api-key-here" {
		emb = embedder.NewDeepSeek(cfg.DeepSeekAPIKey, cfg.DeepSeekBaseURL+"/v1", cfg.EmbedModel)
		vs = embedder.NewVectorStore(kb, emb)

		log.Printf("[init] building vector index (this may take a few minutes)...")
		ctx, cancel := context.WithTimeout(context.Background(), 30*time.Minute)
		if err := vs.BuildIndex(ctx, 64); err != nil {
			log.Printf("[warn] vector index build failed: %v (dense search disabled)", err)
			vs = nil
		} else {
			log.Printf("[init] vector index ready")
		}
		cancel()
	} else {
		log.Printf("[init] no DEEPSEEK_API_KEY set — vector search disabled")
	}

	// --- Setup Generator ---
	var gen *generator.Generator
	if cfg.DeepSeekAPIKey != "" && cfg.DeepSeekAPIKey != "your-api-key-here" {
		gen = generator.New(cfg.DeepSeekAPIKey, cfg.DeepSeekBaseURL+"/v1", cfg.DeepSeekModel)
		log.Printf("[init] LLM generator ready (model: %s)", cfg.DeepSeekModel)
	} else {
		log.Printf("[init] no DEEPSEEK_API_KEY set — LLM generation disabled (retrieval-only mode)")
	}

	// --- Wire everything up ---
	sessions := session.NewManager(30 * time.Minute)
	h := handler.New(cfg, kb, bm25, vs, emb, gen, sessions)

	// --- Resolve frontend directory ---
	frontendDir := resolveFrontendDir()

	// --- Setup server ---
	gin.SetMode(gin.ReleaseMode)
	r := router.Setup(h, frontendDir)

	srv := &http.Server{
		Addr:    ":" + cfg.ServerPort,
		Handler: r,
	}

	// Graceful shutdown
	go func() {
		quit := make(chan os.Signal, 1)
		signal.Notify(quit, syscall.SIGINT, syscall.SIGTERM)
		<-quit
		log.Println("[server] shutting down...")
		ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		srv.Shutdown(ctx)
	}()

	fmt.Printf("\n")
	fmt.Printf("  ╔══════════════════════════════════════════════════╗\n")
	fmt.Printf("  ║      法问 (FaWen) RAG v2.1 — Go Edition          ║\n")
	fmt.Printf("  ║  基于 436 部中国法律法规的智能问答系统             ║\n")
	fmt.Printf("  ╠══════════════════════════════════════════════════╣\n")
	fmt.Printf("  ║  Server : http://localhost:%-21s ║\n", cfg.ServerPort)
	fmt.Printf("  ║  API    : http://localhost:%s/api/ask            ║\n", cfg.ServerPort)
	fmt.Printf("  ║  Chat   : http://localhost:%s/api/chat (多轮)    ║\n", cfg.ServerPort)
	fmt.Printf("  ║  Stream : http://localhost:%s/api/ask/stream     ║\n", cfg.ServerPort)
	fmt.Printf("  ║  Health : http://localhost:%s/api/health         ║\n", cfg.ServerPort)
	fmt.Printf("  ╚══════════════════════════════════════════════════╝\n")
	fmt.Printf("\n")

	log.Printf("[server] listening on :%s", cfg.ServerPort)
	if err := srv.ListenAndServe(); err != nil && err != http.ErrServerClosed {
		log.Fatalf("[fatal] server: %v", err)
	}

	log.Println("[server] shutdown complete")
}

// resolveFrontendDir finds the frontend directory relative to the binary.
func resolveFrontendDir() string {
	candidates := []string{
		"frontend",
		"../frontend",
		"../../frontend",
	}
	for _, dir := range candidates {
		idxPath := filepath.Join(dir, "index.html")
		if _, err := os.Stat(idxPath); err == nil {
			abs, _ := filepath.Abs(dir)
			log.Printf("[init] serving frontend from %s", abs)
			return dir
		}
	}
	log.Printf("[init] no frontend found — using API-only welcome page")
	return ""
}
