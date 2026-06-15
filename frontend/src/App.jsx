import React, { useState, useCallback } from 'react';
import SearchBar from './components/SearchBar';
import AnswerCard from './components/AnswerCard';
import ReferencePanel from './components/ReferencePanel';
import HistoryPanel, { loadHistory, saveHistory } from './components/HistoryPanel';
import { useQA } from './hooks/useQA';
import './App.css';

export default function App() {
  const { ask, result, loading, error, setResult } = useQA();
  const [history, setHistory] = useState(() => loadHistory());

  const handleSearch = useCallback(async (question) => {
    const data = await ask(question);
    if (data) {
      const entry = {
        question,
        answer: data.answer,
        result: data,
        timestamp: new Date().toLocaleString('zh-CN'),
      };
      const updated = [entry, ...history].slice(0, 50);
      setHistory(updated);
      saveHistory(updated);
    }
  }, [ask, history]);

  const handleSelectHistory = useCallback((item) => {
    setResult(item.result);
  }, [setResult]);

  const handleClearHistory = useCallback(() => {
    setHistory([]);
    saveHistory([]);
  }, []);

  return (
    <div className="app">
      <header className="app-header">
        <h1 className="app-title">法问 <span className="subtitle">FaWen</span></h1>
        <p className="app-desc">基于 436 部中国法律法规的开放领域问答系统</p>
      </header>

      <main className="app-main">
        <SearchBar onSearch={handleSearch} loading={loading} />

        {error && (
          <div className="error-banner">
            <span>{error}</span>
          </div>
        )}

        {loading && !result && (
          <div className="loading-placeholder">
            <div className="spinner large"></div>
            <p>正在检索相关法律条文...</p>
          </div>
        )}

        {result && (
          <div className="results-container">
            <AnswerCard result={result} />
            {result.references && result.references.length > 0 && (
              <ReferencePanel references={result.references} />
            )}
          </div>
        )}

        <div className="sidebar-right">
          <HistoryPanel
            history={history}
            onSelect={handleSelectHistory}
            onClear={handleClearHistory}
          />
        </div>
      </main>

      <footer className="app-footer">
        <p>法问 FaWen v1.0 — 检索-抽取式法律问答系统</p>
      </footer>
    </div>
  );
}
