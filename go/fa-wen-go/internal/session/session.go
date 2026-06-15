package session

import (
	"crypto/rand"
	"encoding/hex"
	"log"
	"sync"
	"time"
)

// Message represents a single Q&A turn in a conversation.
type Message struct {
	Role    string    `json:"role"`    // "user" or "assistant"
	Content string    `json:"content"`
	Time    time.Time `json:"time"`
}

// Conversation holds the full history of a multi-turn chat session.
type Conversation struct {
	ID        string    `json:"id"`
	Messages  []Message `json:"messages"`
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}

// Manager handles lifecycle of all conversation sessions.
type Manager struct {
	mu    sync.RWMutex
	store map[string]*Conversation
	ttl   time.Duration
}

// NewManager creates a session manager with automatic TTL-based cleanup.
// Default TTL is 30 minutes of inactivity.
func NewManager(ttl time.Duration) *Manager {
	if ttl <= 0 {
		ttl = 30 * time.Minute
	}
	m := &Manager{
		store: make(map[string]*Conversation),
		ttl:   ttl,
	}
	go m.cleanupLoop()
	return m
}

// Create starts a new conversation and returns it with a fresh UUID-based session ID.
func (m *Manager) Create() *Conversation {
	m.mu.Lock()
	defer m.mu.Unlock()

	id := newID()
	conv := &Conversation{
		ID:        id,
		Messages:  make([]Message, 0),
		CreatedAt: time.Now(),
		UpdatedAt: time.Now(),
	}
	m.store[id] = conv
	log.Printf("[session] created session %s", id[:8])
	return conv
}

// Get retrieves a conversation by ID. Returns nil if not found or expired.
func (m *Manager) Get(id string) *Conversation {
	m.mu.RLock()
	defer m.mu.RUnlock()

	conv, ok := m.store[id]
	if !ok {
		return nil
	}
	if time.Since(conv.UpdatedAt) > m.ttl {
		return nil
	}
	return conv
}

// GetOrCreate returns an existing conversation or creates a new one.
func (m *Manager) GetOrCreate(id string) *Conversation {
	if id != "" {
		if conv := m.Get(id); conv != nil {
			return conv
		}
	}
	return m.Create()
}

// Delete removes a conversation from the store.
func (m *Manager) Delete(id string) {
	m.mu.Lock()
	defer m.mu.Unlock()
	delete(m.store, id)
	log.Printf("[session] deleted session %s", id[:8])
}

// AddMessage appends a message to an existing conversation (thread-safe).
func (m *Manager) AddMessage(id string, msg Message) {
	m.mu.Lock()
	defer m.mu.Unlock()

	if conv, ok := m.store[id]; ok {
		conv.Messages = append(conv.Messages, msg)
		conv.UpdatedAt = time.Now()
	}
}

// Len returns the number of messages in a conversation.
func (m *Manager) Len(id string) int {
	m.mu.RLock()
	defer m.mu.RUnlock()
	if conv, ok := m.store[id]; ok {
		return len(conv.Messages)
	}
	return 0
}

// ActiveCount returns the number of non-expired conversations.
func (m *Manager) ActiveCount() int {
	m.mu.RLock()
	defer m.mu.RUnlock()
	return len(m.store)
}

// cleanupLoop periodically removes expired conversations.
func (m *Manager) cleanupLoop() {
	ticker := time.NewTicker(5 * time.Minute)
	defer ticker.Stop()
	for range ticker.C {
		m.mu.Lock()
		now := time.Now()
		for id, conv := range m.store {
			if now.Sub(conv.UpdatedAt) > m.ttl {
				log.Printf("[session] expired session %s", id[:8])
				delete(m.store, id)
			}
		}
		m.mu.Unlock()
	}
}

// newID generates a cryptographically random 32-char hex session ID.
func newID() string {
	b := make([]byte, 16)
	if _, err := rand.Read(b); err != nil {
		// Fallback: use time-based, extremely unlikely in practice
		b = []byte(time.Now().String())
	}
	return hex.EncodeToString(b)
}
