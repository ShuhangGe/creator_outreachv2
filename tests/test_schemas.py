"""
Test schema validation
"""
import pytest
import jsonschema
from app.core.schemas import SchemaValidator, AgentRequest, AgentResponse


class TestSchemaValidation:
    """Test schema validation functionality"""
    
    def setup_method(self):
        """Setup test fixtures"""
        self.validator = SchemaValidator()
    
    def test_valid_request_schema(self):
        """Test valid request schema validation"""
        valid_request = {
            "campaignkey": "c_123",
            "creator_id": "cr_001",
            "status": "connecting",
            "delivery": {
                "channel": "email"
            },
            "payload": {}
        }
        
        # Should not raise exception
        self.validator.validate_request(valid_request)
    
    def test_invalid_request_missing_required(self):
        """Test invalid request with missing required fields"""
        invalid_request = {
            "campaignkey": "c_123",
            # Missing required fields
        }
        
        with pytest.raises(ValueError):
            self.validator.validate_request(invalid_request)
    
    def test_invalid_request_wrong_status(self):
        """Test invalid request with wrong status"""
        invalid_request = {
            "campaignkey": "c_123",
            "creator_id": "cr_001",
            "status": "invalid_status",
            "delivery": {
                "channel": "email"
            },
            "payload": {}
        }
        
        with pytest.raises(ValueError):
            self.validator.validate_request(invalid_request)
    
    def test_invalid_request_wrong_channel(self):
        """Test invalid request with wrong channel"""
        invalid_request = {
            "campaignkey": "c_123",
            "creator_id": "cr_001",
            "status": "connecting",
            "delivery": {
                "channel": "invalid_channel"
            },
            "payload": {}
        }
        
        with pytest.raises(ValueError):
            self.validator.validate_request(invalid_request)
    
    def test_valid_response_schema(self):
        """Test valid response schema validation"""
        valid_response = {
            "ok": True,
            "data": {
                "ticket_id": "t_123",
                "campaignkey": "c_123",
                "creator_id": "cr_001",
                "status": "connecting",
                "dispatch": {
                    "reason_code": "ASK_QUOTE",
                    "reason_detail": "Initial outreach email sent"
                },
                "model_meta": {
                    "ver": "langgraph:v0.3+llm",
                    "ts": "2025-01-01T00:00:00Z"
                }
            }
        }
        
        # Should not raise exception
        self.validator.validate_response(valid_response)
    
    def test_valid_error_response_schema(self):
        """Test valid error response schema validation"""
        error_response = {
            "ok": False,
            "error": {
                "code": "INVALID_INPUT",
                "message": "Missing required field"
            }
        }
        
        # Should not raise exception
        self.validator.validate_response(error_response)
    
    def test_invalid_response_schema(self):
        """Test invalid response schema"""
        invalid_response = {
            "ok": True,
            "data": {
                # Missing required fields
                "campaignkey": "c_123"
            }
        }
        
        with pytest.raises(ValueError):
            self.validator.validate_response(invalid_response)


class TestDataModels:
    """Test data model functionality"""
    
    def test_agent_request_from_dict(self):
        """Test AgentRequest creation from dictionary"""
        data = {
            "ticket_id": "t_123",
            "campaignkey": "c_123",
            "creator_id": "cr_001",
            "status": "connecting",
            "delivery": {
                "channel": "email",
                "provider": "zoho_campaigns"
            },
            "payload": {
                "text": "Hello",
                "brand": {"brand_id": "b_001"}
            }
        }
        
        request = AgentRequest.from_dict(data)
        
        assert request.ticket_id == "t_123"
        assert request.campaignkey == "c_123"
        assert request.creator_id == "cr_001"
        assert request.status == "connecting"
        assert request.delivery.channel == "email"
        assert request.delivery.provider == "zoho_campaigns"
        assert request.payload.text == "Hello"
        assert request.payload.brand["brand_id"] == "b_001"
    
    def test_agent_response_success(self):
        """Test successful AgentResponse creation"""
        from app.core.schemas import DispatchInfo, MessageContent
        
        dispatch = DispatchInfo("ASK_QUOTE", "Initial outreach")
        message = MessageContent(
            "Subject", "Body text", "Body HTML", "email", "zoho_campaigns"
        )
        
        response = AgentResponse.success(
            ticket_id="t_123",
            campaignkey="c_123", 
            creator_id="cr_001",
            status="connecting",
            dispatch=dispatch,
            message=message
        )
        
        assert response.ok is True
        assert response.data is not None
        assert response.error is None
        assert response.data["ticket_id"] == "t_123"
        assert response.data["dispatch"]["reason_code"] == "ASK_QUOTE"
        assert response.data["message"]["subject"] == "Subject"
    
    def test_agent_response_error(self):
        """Test error AgentResponse creation"""
        response = AgentResponse.error(
            "INVALID_INPUT",
            "Missing required field",
            "t_123"
        )
        
        assert response.ok is False
        assert response.data is None
        assert response.error is not None
        assert response.error["code"] == "INVALID_INPUT"
        assert response.error["message"] == "Missing required field"
        assert response.error["ticket_id"] == "t_123"
