"""
Test services
"""
import pytest
from app.services.agent_service import AgentService
from app.services.llm_service import LLMService
from app.services.template_service import TemplateService


class TestAgentService:
    """Test agent service functionality"""
    
    def setup_method(self):
        """Setup test fixtures"""
        self.agent_service = AgentService()
    
    @pytest.mark.asyncio
    async def test_process_valid_request(self):
        """Test processing valid request"""
        request_data = {
            "campaignkey": "c_123",
            "creator_id": "cr_001",
            "status": "connecting",
            "delivery": {
                "channel": "email"
            },
            "payload": {}
        }
        
        response = await self.agent_service.process_request(request_data)
        
        assert response["ok"] is True
        assert "data" in response
        assert response["data"]["campaignkey"] == "c_123"
        assert response["data"]["creator_id"] == "cr_001"
    
    @pytest.mark.asyncio
    async def test_process_invalid_request(self):
        """Test processing invalid request"""
        request_data = {
            "campaignkey": "c_123"
            # Missing required fields
        }
        
        response = await self.agent_service.process_request(request_data)
        
        assert response["ok"] is False
        assert "error" in response
        assert response["error"]["code"] == "INVALID_INPUT"
    
    def test_health_check(self):
        """Test health check"""
        health = self.agent_service.health_check()
        
        assert "status" in health
        assert health["status"] == "healthy"
        assert "service" in health
        assert "timestamp" in health


class TestLLMService:
    """Test LLM service functionality"""
    
    def setup_method(self):
        """Setup test fixtures"""
        self.llm_service = LLMService()
    
    @pytest.mark.asyncio
    async def test_analyze_intent_accept(self):
        """Test intent analysis for accept"""
        text = "Yes, I'm interested in collaborating with you."
        context = {}
        
        result = await self.llm_service.analyze_intent(text, context)
        
        assert "primary_intent" in result
        assert result["primary_intent"] == "accept"
        assert "confidence" in result
        assert result["confidence"] > 0.5
    
    @pytest.mark.asyncio
    async def test_analyze_intent_decline(self):
        """Test intent analysis for decline"""
        text = "No, I'm not interested in this collaboration."
        context = {}
        
        result = await self.llm_service.analyze_intent(text, context)
        
        assert "primary_intent" in result
        assert result["primary_intent"] == "decline"
    
    @pytest.mark.asyncio
    async def test_analyze_intent_pricing(self):
        """Test intent analysis for pricing"""
        text = "My rate is $350 for one video."
        context = {}
        
        result = await self.llm_service.analyze_intent(text, context)
        
        assert "primary_intent" in result
        assert result["primary_intent"] == "pricing"
    
    @pytest.mark.asyncio
    async def test_generate_message(self):
        """Test message generation"""
        reason_code = "ASK_QUOTE"
        context = {
            "creator_id": "cr_001",
            "brand_id": "b_001"
        }
        
        result = await self.llm_service.generate_message(reason_code, context)
        
        assert "subject" in result
        assert "body_text" in result
        assert "body_html" in result
        assert len(result["subject"]) > 0
        assert len(result["body_text"]) > 0
    
    @pytest.mark.asyncio
    async def test_parse_structured_data_pricing(self):
        """Test parsing pricing data"""
        text = "My rate is $350 for one TikTok video."
        
        result = await self.llm_service.parse_structured_data(text, "pricing")
        
        assert result is not None
        assert "quote_price" in result
        assert result["quote_price"] == 350
        assert result["currency"] == "USD"
    
    @pytest.mark.asyncio
    async def test_parse_structured_data_tracking(self):
        """Test parsing tracking data"""
        text = "Your package has been shipped. Tracking number: 1Z999AA10123456784"
        
        result = await self.llm_service.parse_structured_data(text, "tracking")
        
        assert result is not None
        assert "tracking_no" in result
        assert result["tracking_no"] == "1Z999AA10123456784"


class TestTemplateService:
    """Test template service functionality"""
    
    def setup_method(self):
        """Setup test fixtures"""
        self.template_service = TemplateService()
    
    def test_get_template(self):
        """Test getting template name"""
        template_name = self.template_service.get_template("ASK_QUOTE", "email")
        
        assert template_name is not None
        assert isinstance(template_name, str)
        assert "email" in template_name
    
    def test_render_template_inline(self):
        """Test rendering inline template"""
        context = {
            "creator_id": "cr_001",
            "reason_code": "ASK_QUOTE",
            "brand_name": "TestBrand"
        }
        
        result = self.template_service.render_template("nonexistent_template.html", context)
        
        assert "subject" in result
        assert "body_text" in result
        assert "body_html" in result
        assert len(result["subject"]) > 0
    
    def test_list_templates(self):
        """Test listing templates"""
        templates = self.template_service.list_templates()
        
        assert isinstance(templates, dict)
        assert "email" in templates
        assert "feishu" in templates
        assert "whatsapp" in templates
        assert isinstance(templates["email"], list)
    
    def test_validate_template_nonexistent(self):
        """Test validating non-existent template"""
        result = self.template_service.validate_template("nonexistent.html")
        
        assert "valid" in result
        assert result["valid"] is False
        assert "error" in result
