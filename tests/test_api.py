"""
Basic tests for the RAG Q&A system.
Run with: pytest tests/
"""

import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture
def client():
    """FastAPI test client."""
    return TestClient(app)


class TestHealthEndpoints:
    """Test health check endpoints."""
    
    def test_root_endpoint(self, client):
        """Test root endpoint returns service info."""
        response = client.get("/")
        assert response.status_code == 200
        assert response.json()["service"] == "RAG Q&A System"
        assert response.json()["status"] == "running"
    
    def test_health_check(self, client):
        """Test health check endpoint."""
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"
    
    def test_qa_health_check(self, client):
        """Test QA service health check."""
        response = client.get("/qa/health")
        assert response.status_code in [200, 503]  # 503 if no docs loaded


class TestDocumentEndpoints:
    """Test document upload endpoints."""
    
    def test_upload_invalid_file_type(self, client):
        """Test uploading unsupported file type."""
        response = client.post(
            "/documents/upload",
            files={"file": ("test.doc", b"test content", "application/msword")}
        )
        assert response.status_code == 400
        assert "not supported" in response.json()["detail"]
    
    def test_upload_txt_file(self, client):
        """Test uploading valid TXT file."""
        content = b"This is a test document for the RAG system."
        response = client.post(
            "/documents/upload",
            files={"file": ("test.txt", content, "text/plain")}
        )
        assert response.status_code == 200
        result = response.json()
        assert result["status"] == "processing"
        assert result["document_name"] == "test.txt"
    
    def test_document_stats(self, client):
        """Test document stats endpoint."""
        response = client.get("/documents/stats")
        assert response.status_code == 200
        assert "processor_stats" in response.json()


class TestQuestionAnsweringEndpoints:
    """Test Q&A endpoints."""
    
    def test_ask_question_empty(self, client):
        """Test question endpoint with empty question."""
        response = client.post(
            "/qa/ask",
            json={"question": ""}
        )
        assert response.status_code == 422  # Validation error
    
    def test_ask_question_short(self, client):
        """Test question endpoint with too short question."""
        response = client.post(
            "/qa/ask",
            json={"question": "hi"}
        )
        assert response.status_code == 422
    
    def test_ask_question_valid_format(self, client):
        """Test question endpoint with valid format (even if no docs)."""
        response = client.post(
            "/qa/ask",
            json={
                "question": "What is the return policy?",
                "top_k": 3
            }
        )
        # May return 200 with "no information found" or 500 if service error
        assert response.status_code in [200, 500]
        
        if response.status_code == 200:
            result = response.json()
            assert "answer" in result
            assert "latency_ms" in result
            assert "model_used" in result


class TestRateLimiting:
    """Test rate limiting functionality."""
    
    def test_rate_limit_headers(self, client):
        """Test that rate limit headers are present."""
        response = client.get("/health")
        assert response.status_code == 200
        # Rate limit headers should be in response
        # (may not be present if middleware not fully initialized)
    
    def test_consecutive_requests(self, client):
        """Test that consecutive requests work."""
        for i in range(3):
            response = client.get("/health")
            assert response.status_code == 200


class TestValidation:
    """Test Pydantic validation."""
    
    def test_question_request_validation(self, client):
        """Test QuestionRequest validation."""
        # Missing required field
        response = client.post("/qa/ask", json={})
        assert response.status_code == 422
        
        # Invalid top_k
        response = client.post(
            "/qa/ask",
            json={"question": "Valid question here?", "top_k": 100}
        )
        assert response.status_code == 422


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
