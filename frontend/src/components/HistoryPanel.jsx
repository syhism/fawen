import React from 'react';

const STORAGE_KEY = 'fawen_history';

export function loadHistory() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : [];
  } catch {
    return [];
  }
}

export function saveHistory(history) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(history));
  } catch {
    // localStorage full or unavailable
  }
}

export default function HistoryPanel({ history, onSelect, onClear }) {
  if (!history || history.length === 0) return null;

  return (
    <div className="history-panel">
      <div className="history-header">
        <h3>对话历史 ({history.length})</h3>
        <button className="clear-button" onClick={onClear}>
          清除历史
        </button>
      </div>
      <div className="history-list">
        {history.map((item, idx) => (
          <div
            key={idx}
            className="history-item"
            onClick={() => onSelect(item)}
          >
            <p className="history-question">{item.question}</p>
            <p className="history-preview">{item.answer?.substring(0, 50)}...</p>
            <span className="history-time">{item.timestamp}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
