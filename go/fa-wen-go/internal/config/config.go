package config

import (
	"bufio"
	"fmt"
	"os"
	"path/filepath"
	"strings"
)

// Config holds all application configuration sourced from environment variables.
type Config struct {
	// Server
	ServerPort string

	// DeepSeek API (OpenAI-compatible endpoint)
	DeepSeekAPIKey  string
	DeepSeekBaseURL string
	DeepSeekModel   string // chat model (e.g., deepseek-chat)
	EmbedModel      string // embedding model (e.g., text-embedding-3-small)

	// Data
	CorpusPath string
	DataDir    string

	// Retrieval defaults
	TopK        int
	MinScoreBM25 float64
}

// Load reads configuration from .env file and OS environment variables.
// OS env vars take precedence over .env values.
func Load() *Config {
	// Try to load .env from current and parent directories
	tryLoadEnv()

	return &Config{
		ServerPort:     getEnv("PORT", "8080"),
		DeepSeekAPIKey: getEnv("DEEPSEEK_API_KEY", ""),
		DeepSeekBaseURL: getEnv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
		DeepSeekModel:  getEnv("DEEPSEEK_MODEL", "deepseek-chat"),
		EmbedModel:     getEnv("EMBED_MODEL", "text-embedding-3-small"),
		CorpusPath:     getEnv("CORPUS_PATH", "../data/corpus.json"),
		DataDir:        getEnv("DATA_DIR", "../data"),
		TopK:           5,
		MinScoreBM25:   0.5,
	}
}

// tryLoadEnv looks for a .env file and loads its content into the environment.
// Only sets variables that aren't already set in the OS environment.
func tryLoadEnv() {
	candidates := []string{".env", "../.env", "../../.env"}

	// Also check relative to the executable
	if exe, err := os.Executable(); err == nil {
		candidates = append(candidates, filepath.Join(filepath.Dir(exe), ".env"))
	}

	for _, path := range candidates {
		abs, _ := filepath.Abs(path)
		if _, err := os.Stat(abs); err == nil {
			loadEnvFile(abs)
			return
		}
	}
}

func loadEnvFile(path string) {
	f, err := os.Open(path)
	if err != nil {
		return
	}
	defer f.Close()

	scanner := bufio.NewScanner(f)
	for scanner.Scan() {
		line := strings.TrimSpace(scanner.Text())

		// Skip empty lines and comments
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}

		// Parse KEY=VALUE
		idx := strings.Index(line, "=")
		if idx <= 0 {
			continue
		}

		key := strings.TrimSpace(line[:idx])
		value := strings.TrimSpace(line[idx+1:])

		// Remove surrounding quotes if present
		if (strings.HasPrefix(value, `"`) && strings.HasSuffix(value, `"`)) ||
			(strings.HasPrefix(value, `'`) && strings.HasSuffix(value, `'`)) {
			value = value[1 : len(value)-1]
		}

		// Only set if not already in the OS environment
		if os.Getenv(key) == "" {
			os.Setenv(key, value)
		}
	}

	fmt.Printf("[config] loaded .env from %s\n", path)
}

func getEnv(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}
