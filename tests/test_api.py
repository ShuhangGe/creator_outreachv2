"""
Test API endpoints
"""
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


class TestAgentAPI:
    """Test agent API endpoints"""
    
    def test_root_endpoint(self):
        """Test root endpoint"""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert "version" in data
    
    def test_health_check(self):
        """Test health check endpoint"""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert data["status"] == "healthy"
    
    def test_get_request_schema(self):
        """Test get request schema endpoint"""
        response = client.get("/schema/request")
        assert response.status_code == 200
        data = response.json()
        assert "type" in data
        assert "properties" in data
    
    def test_get_response_schema(self):
        """Test get response schema endpoint"""
        response = client.get("/schema/response")
        assert response.status_code == 200
        data = response.json()
        assert "type" in data
        assert "properties" in data
    
    def test_valid_agent_request(self):
        """Test valid agent request"""
        request_data = {
            "campaignkey": "c_123",
            "creator_id": "cr_001",
            "status": "connecting",
            "delivery": {
                "channel": "email"
            },
            "payload": {}
        }
        
        response = client.post("/ai/agent/reply", json=request_data)
        assert response.status_code == 200
        data = response.json()
        assert "ok" in data
        assert data["ok"] is True
        assert "data" in data
    
    def test_invalid_agent_request_missing_fields(self):
        """Test invalid agent request with missing fields"""
        request_data = {
            "campaignkey": "c_123"
            # Missing required fields
        }
        
        response = client.post("/ai/agent/reply", json=request_data)
        assert response.status_code == 400
        data = response.json()
        assert "ok" in data
        assert data["ok"] is False
        assert "error" in data
        assert data["error"]["code"] == "INVALID_INPUT"
    
    def test_invalid_agent_request_wrong_status(self):
        """Test invalid agent request with wrong status"""
        request_data = {
            "campaignkey": "c_123",
            "creator_id": "cr_001",
            "status": "invalid_status",
            "delivery": {
                "channel": "email"
            },
            "payload": {}
        }
        
        response = client.post("/ai/agent/reply", json=request_data)
        assert response.status_code == 400
        data = response.json()
        assert "ok" in data
        assert data["ok"] is False
        assert "error" in data
    
    def test_validate_request_endpoint_valid(self):
        """Test validate request endpoint with valid data"""
        request_data = {
            "campaignkey": "c_123",
            "creator_id": "cr_001",
            "status": "connecting",
            "delivery": {
                "channel": "email"
            },
            "payload": {}
        }
        
        response = client.post("/validate/request", json=request_data)
        assert response.status_code == 200
        data = response.json()
        assert data["valid"] is True
    
    def test_validate_request_endpoint_invalid(self):
        """Test validate request endpoint with invalid data"""
        request_data = {
            "campaignkey": "c_123"
            # Missing required fields
        }
        
        response = client.post("/validate/request", json=request_data)
        assert response.status_code == 200
        data = response.json()
        assert data["valid"] is False
        assert "error" in data
    
    def test_agent_request_with_text_content(self):
        """Test agent request with text content for analysis"""
        request_data = {
            "campaignkey": "c_123",
            "creator_id": "cr_001",
            "status": "negotiating",
            "delivery": {
                "channel": "email"
            },
            "payload": {
                "text": "My rate is $350 for one TikTok video.",
                "history": [
                    {"content": "Initial outreach email"}
                ]
            }
        }
        
        response = client.post("/ai/agent/reply", json=request_data)
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        
        # Should have parsed pricing information
        if "parsed" in data["data"]:
            assert "quote_price" in data["data"]["parsed"]
    
    def test_agent_request_feishu_channel(self):
        """Test agent request with feishu channel"""
        request_data = {
            "campaignkey": "c_123",
            "creator_id": "cr_001",
            "status": "connecting",
            "delivery": {
                "channel": "feishu",
                "chat_id": "chat_123"
            },
            "payload": {}
        }
        
        response = client.post("/ai/agent/reply", json=request_data)
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        
        # Should have message for feishu channel
        if "message" in data["data"]:
            assert data["data"]["message"]["channel"] == "feishu"
    
    def test_agent_request_with_sample_requesting_status(self):
        """Test agent request with sample_requesting status"""
        request_data = {
            "campaignkey": "c_123",
            "creator_id": "cr_001",
            "status": "sample_requesting",
            "delivery": {
                "channel": "email"
            },
            "payload": {
                "creator": {
                    "state": "US"
                },
                "tap": {
                    "link": "https://tap-link.example.com/abc123"
                }
            }
        }
        
        response = client.post("/ai/agent/reply", json=request_data)
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        assert data["data"]["dispatch"]["reason_code"] == "SAMPLE_INVITE"
