.PHONY: all build run cli clean test setup help

# --- Default ---
all: build

# --- Build ---
build: build-server build-cli

build-server:
	@echo "Building server..."
	cd cmd/server && go build -o ../../bin/fawen-server .

build-cli:
	@echo "Building CLI..."
	cd cmd/cli && go build -o ../../bin/fawen-cli .

# --- Run ---
run: build-server
	@echo "Starting server..."
	./bin/fawen-server

cli: build-cli
	@echo "Starting CLI..."
	./bin/fawen-cli

# --- Dev (hot reload, no build required) ---
dev-server:
	go run ./cmd/server

dev-cli:
	go run ./cmd/cli

# --- Setup ---
setup:
	@echo "Downloading dependencies..."
	go mod download
	go mod tidy
	@echo "Done. Set DEEPSEEK_API_KEY to enable LLM features."

# --- Test ---
test:
	go test ./internal/... -v -count=1

test-cover:
	go test ./internal/... -cover -coverprofile=coverage.out
	go tool cover -html=coverage.out -o coverage.html

# --- Data ---
# Link to the existing corpus.json from the Python project
link-data:
	@echo "Linking data directory..."
	@cd data && cp ../../data/corpus.json . 2>/dev/null || echo "Copy corpus.json to data/ manually"

# --- Clean ---
clean:
	rm -rf bin/
	go clean -cache

# --- Docker (optional) ---
docker-build:
	docker build -t fawen-go .

docker-run:
	docker run -p 8080:8080 --env-file .env fawen-go

# --- Help ---
help:
	@echo "法问 FaWen RAG v2.0 — Go Edition"
	@echo ""
	@echo "Quick Start:"
	@echo "  1. make setup              # Install dependencies"
	@echo "  2. make link-data          # Link corpus.json"
	@echo "  3. export DEEPSEEK_API_KEY=sk-xxx  # Set API key"
	@echo "  4. make dev-server         # Start dev server"
	@echo ""
	@echo "Commands:"
	@echo "  make build       - Build server and CLI binaries"
	@echo "  make run         - Build and run server"
	@echo "  make dev-server  - Run server without building"
	@echo "  make dev-cli     - Run CLI without building"
	@echo "  make cli         - Build and run CLI"
	@echo "  make test        - Run all tests"
	@echo "  make clean       - Remove build artifacts"
