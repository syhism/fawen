import { useState, useCallback } from 'react';
import { askQuestion } from '../utils/api';

export function useQA() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);

  const ask = useCallback(async (question, topK, topicFilter, levelFilter) => {
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const data = await askQuestion(question, topK, topicFilter, levelFilter);
      setResult(data);
      return data;
    } catch (err) {
      const message = err.response?.data?.detail || err.message || '请求失败，请检查后端服务是否启动';
      setError(message);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  return { ask, result, loading, error, setResult };
}
