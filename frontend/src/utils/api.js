import axios from 'axios';

const client = axios.create({
  baseURL: '/',
  timeout: 30000,
  headers: { 'Content-Type': 'application/json' },
});

export async function askQuestion(question, topK = 5, topicFilter = null, levelFilter = null) {
  const response = await client.post('/api/ask', {
    question,
    top_k: topK,
    topic_filter: topicFilter || null,
    level_filter: levelFilter || null,
  });
  return response.data;
}

export async function getStats() {
  const response = await client.get('/api/stats');
  return response.data;
}

export async function getTopics() {
  const response = await client.get('/api/topics');
  return response.data;
}

export async function checkHealth() {
  const response = await client.get('/api/health');
  return response.data;
}
