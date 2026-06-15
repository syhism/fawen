package router

import (
	"net/http"

	"fa-wen-go/internal/handler"

	"github.com/gin-gonic/gin"
)

// Setup configures all routes on the Gin engine.
func Setup(h *handler.Handler, frontendDir string) *gin.Engine {
	r := gin.Default()

	// CORS for frontend dev
	r.Use(handler.CORSMiddleware())

	// API routes
	api := r.Group("/api")
	{
		api.GET("/health", h.Health)
		api.GET("/stats", h.Stats)
		api.GET("/topics", h.Topics)
		api.POST("/ask", h.Ask)
		api.GET("/ask/stream", h.AskStream)

		// Multi-turn conversation endpoints
		api.POST("/chat", h.Chat)
		api.GET("/chat/stream", h.ChatStream)
		api.GET("/session", h.GetSession)
		api.DELETE("/session", h.DeleteSession)
	}

	// Serve frontend
	if frontendDir != "" {
		r.StaticFile("/", frontendDir+"/index.html")
		r.Static("/assets", frontendDir)
		r.NoRoute(func(c *gin.Context) {
			c.File(frontendDir + "/index.html")
		})
	} else {
		// Fallback: inline welcome page
		r.GET("/", func(c *gin.Context) {
			c.Header("Content-Type", "text/html; charset=utf-8")
			c.String(http.StatusOK, welcomeHTML)
		})
	}

	return r
}

const welcomeHTML = `<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>法问 FaWen — API 服务运行中</title>
<style>
body{font-family:-apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;
display:flex;align-items:center;justify-content:center;min-height:100vh;
margin:0;background:#1a1816;color:#e8e4df}
.card{text-align:center;padding:48px 40px;background:rgba(30,28,26,0.85);
border:1px solid rgba(196,147,90,0.2);border-radius:20px;
backdrop-filter:blur(20px);max-width:480px}
h1{background:linear-gradient(135deg,#c4935a,#d4a76a);
-webkit-background-clip:text;-webkit-text-fill-color:transparent;font-size:2.5rem;margin:0 0 8px}
p{color:#a09b94;margin:8px 0;line-height:1.6}
.endpoints{margin-top:24px;text-align:left;background:rgba(0,0,0,0.2);
border-radius:12px;padding:16px 20px}
.endpoints code{display:block;color:#d4a76a;font-size:0.9rem;margin:6px 0}
a{color:#c4935a}
</style>
</head>
<body>
<div class="card">
<h1>法问 FaWen</h1>
<p>RAG v2.0 · Go + DeepSeek · API 服务已启动</p>
<div class="endpoints">
<code>GET  /api/health</code>
<code>GET  /api/stats</code>
<code>GET  /api/topics</code>
<code>POST /api/ask</code>
<code>POST /api/chat</code>
<code>GET  /api/ask/stream?q=...</code>
<code>GET  /api/chat/stream?q=...&session_id=...</code>
</div>
<p style="margin-top:20px;font-size:0.85rem">请将 frontend/index.html 放入 frontend/ 目录以启用 Web 界面</p>
</div>
</body>
</html>`
