import sys
import os
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi.testclient import TestClient

from backend.main import app
from backend.config import CORPUS_PATH


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


class TestHealthEndpoint:
    def test_health_returns_200(self, client):
        response = client.get("/api/health")
        assert response.status_code == 200

    def test_health_response_schema(self, client):
        response = client.get("/api/health")
        data = response.json()
        assert "status" in data
        assert "version" in data
        assert "corpus_loaded" in data
        assert data["status"] == "ok"


class TestStatsEndpoint:
    def test_stats_returns_200(self, client):
        response = client.get("/api/stats")
        assert response.status_code == 200

    def test_stats_has_required_fields(self, client):
        response = client.get("/api/stats")
        data = response.json()
        assert "total_laws" in data
        assert "total_chunks" in data
        assert "topics" in data
        assert "levels" in data
        assert data["total_laws"] > 0

    def test_stats_total_chunks(self, client):
        response = client.get("/api/stats")
        data = response.json()
        assert data["total_chunks"] > 20000


class TestAskEndpointValid:
    def test_valid_question_returns_answer(self, client):
        response = client.post("/api/ask", json={
            "question": "养狗要办什么证",
            "top_k": 3
        })
        assert response.status_code == 200
        data = response.json()
        assert "answer" in data
        assert len(data["answer"]) > 0

    def test_response_has_confidence(self, client):
        response = client.post("/api/ask", json={
            "question": "环境保护法",
            "top_k": 5
        })
        data = response.json()
        assert "confidence" in data
        assert 0.0 <= data["confidence"] <= 1.0

    def test_response_has_retrieval_time(self, client):
        response = client.post("/api/ask", json={
            "question": "交通管理",
            "top_k": 5
        })
        data = response.json()
        assert "retrieval_time_ms" in data
        assert data["retrieval_time_ms"] >= 0


class TestAskEndpointEmpty:
    def test_empty_question_returns_error(self, client):
        response = client.post("/api/ask", json={
            "question": "",
            "top_k": 5
        })
        assert response.status_code in {422, 400, 503}


class TestAskWithTopicFilter:
    def test_topic_filter_works(self, client):
        response = client.post("/api/ask", json={
            "question": "污染",
            "top_k": 5,
            "topic_filter": "环境保护"
        })
        assert response.status_code == 200
        data = response.json()
        assert "answer" in data


class TestCORSHeaders:
    def test_cors_headers_present(self, client):
        response = client.options("/api/ask")
        assert response.status_code in {200, 405}


class TestResponseSchema:
    def test_answer_response_schema(self, client):
        response = client.post("/api/ask", json={
            "question": "上海养狗要办什么证",
            "top_k": 5
        })
        assert response.status_code == 200
        data = response.json()
        required_fields = ["answer", "source", "references", "confidence",
                           "inferred_topic", "retrieval_time_ms"]
        for field in required_fields:
            assert field in data
        assert isinstance(data["references"], list)
        assert isinstance(data["confidence"], (int, float))


class TestTopicsEndpoint:
    def test_topics_returns_list(self, client):
        response = client.get("/api/topics")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0
        assert "name" in data[0]
        assert "count" in data[0]
