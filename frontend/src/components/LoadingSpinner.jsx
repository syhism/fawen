import React from 'react';

export default function LoadingSpinner() {
  return (
    <div className="loading-spinner">
      <div className="spinner"></div>
      <span className="loading-text">正在检索相关法律条文...</span>
    </div>
  );
}
