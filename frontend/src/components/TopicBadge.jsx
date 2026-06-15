import React from 'react';

const TOPIC_COLORS = {
  '环境保护': '#059669',
  '交通管理': '#2563eb',
  '农业': '#65a30d',
  '水务管理': '#0891b2',
  '房屋管理': '#7c3aed',
  '食品药品管理': '#db2777',
  '市容环境卫生管理': '#ea580c',
  '土地管理': '#b45309',
  '林业管理': '#047857',
  '行政执法与监督': '#b91c1c',
  '文化市场管理': '#9333ea',
  '城乡规划管理': '#4f46e5',
  '市场监管': '#dc2626',
  '城市管理': '#0d9488',
  '市政工程': '#6366f1',
  '物业管理': '#e11d48',
  '绿化管理': '#16a34a',
  '地下空间安全管理': '#475569',
  '空调设备安装使用管理': '#94a3b8',
  '能源管道保护管理': '#d97706',
  '建设管理': '#1d4ed8',
  '其他': '#6b7280',
};

const LEVEL_COLORS = {
  '国家级': '#1e40af',
  '市级': '#0369a1',
  '区级': '#0e7490',
};

export default function TopicBadge({ topic, level }) {
  const bgColor = TOPIC_COLORS[topic] || '#6b7280';
  const levelColor = LEVEL_COLORS[level] || '#6b7280';

  return (
    <span className="badge-group">
      {topic && (
        <span className="badge badge-topic" style={{ backgroundColor: bgColor }}>
          {topic}
        </span>
      )}
      {level && (
        <span className="badge badge-level" style={{ backgroundColor: levelColor }}>
          {level}
        </span>
      )}
    </span>
  );
}
