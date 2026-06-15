import React from 'react';
import TopicBadge from './TopicBadge';

export default function AnswerCard({ result }) {
  if (!result) return null;

  const { answer, source, confidence, inferred_topic, retrieval_time_ms } = result;

  const confidenceColor = confidence >= 0.7 ? '#059669' : confidence >= 0.4 ? '#d97706' : '#dc2626';

  return (
    <div className="answer-card">
      <div className="answer-section">
        <h3 className="answer-label">答案</h3>
        <p className="answer-text">{answer}</p>
      </div>

      {source && (
        <div className="source-section">
          <h3 className="source-label">法律出处</h3>
          <div className="source-info">
            <h4 className="law-name">{source.law_name}</h4>
            <div className="source-meta">
              {source.article && <span className="article-tag">{source.article}</span>}
              {source.chapter && <span className="chapter-tag">{source.chapter}</span>}
            </div>
            <TopicBadge topic={source.topic} level={source.level} />
            {source.exact_text && (
              <details className="exact-text">
                <summary>查看原文</summary>
                <p className="exact-text-content">{source.exact_text}</p>
              </details>
            )}
          </div>
        </div>
      )}

      <div className="result-meta">
        <span className="confidence" style={{ color: confidenceColor }}>
          置信度: {(confidence * 100).toFixed(0)}%
        </span>
        {inferred_topic && (
          <span className="inferred-topic">推断主题: {inferred_topic}</span>
        )}
        <span className="retrieval-time">耗时: {retrieval_time_ms.toFixed(1)}ms</span>
      </div>
    </div>
  );
}
