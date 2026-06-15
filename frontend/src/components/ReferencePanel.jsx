import React, { useState } from 'react';
import TopicBadge from './TopicBadge';

export default function ReferencePanel({ references }) {
  if (!references || references.length === 0) return null;

  const [expanded, setExpanded] = useState({});

  const toggleExpand = (idx) => {
    setExpanded((prev) => ({ ...prev, [idx]: !prev[idx] }));
  };

  return (
    <div className="reference-panel">
      <h3 className="reference-label">相关法条 ({references.length})</h3>
      <div className="reference-list">
        {references.map((ref, idx) => (
          <div
            key={idx}
            className={`reference-item ${expanded[idx] ? 'expanded' : ''}`}
            onClick={() => toggleExpand(idx)}
          >
            <div className="reference-header">
              <span className="reference-index">#{idx + 1}</span>
              <div className="reference-title">
                <h4>{ref.law_name}</h4>
                {ref.article && <span className="ref-article">{ref.article}</span>}
              </div>
              <TopicBadge topic={ref.topic} level={ref.level} />
            </div>
            {expanded[idx] && (
              <p className="reference-snippet">{ref.text_snippet}</p>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
