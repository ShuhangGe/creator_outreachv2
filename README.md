# Conversation Agent Reply API

AI-powered conversation agent for creator outreach automation.

## Overview

This is an implementation of the Conversation Agent Reply AI tool that manages multi-step creator outreach workflows. The system uses LangGraph for workflow orchestration and supports multiple communication channels (email, Feishu, WhatsApp).

## Features

- **Multi-status workflow**: Handles 10 different conversation states from initial contact to final posting
- **Intelligent content generation**: AI-powered message generation based on context and status
- **Content safety**: Built-in filtering for sensitive words and legal terms
- **Multiple channels**: Support for email, Feishu, and WhatsApp communications
- **Schema validation**: OpenAI schema-based request/response validation
- **Template system**: Flexible message templating with Jinja2
- **Error handling**: Comprehensive error handling with human review triggers

## Architecture

### Core Components

1. **LangGraph Workflow**: State machine with 10 processing nodes
2. **Agent Service**: Main business logic coordinator
3. **LLM Service**: Content generation and analysis
4. **Template Service**: Message template management
5. **Schema Validation**: OpenAI schema-based validation

### Workflow States

- `connecting` - Initial outreach and quote requests
- `negotiating` - Price negotiation and terms discussion
- `sample_requesting` - Sample request and TAP link generation
- `shipment_awaiting` - Waiting for sample shipment
- `sample_shipped` - Sample shipped with tracking
- `sample_delivered` - Sample delivery confirmation
- `draft_submitted` - Content draft review
- `post_pending` - Ready for posting
- `posted` - Content published
- `end` - Workflow completion

## Installation

1. **Clone the repository**:
```bash
git clone <repository-url>
cd conversation_agent
```

2. **Create virtual environment**:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. **Install dependencies**:
```bash
pip install -r requirements.txt
```

4. **Configure environment**:
```bash
cp env.example .env
# Edit .env with your configuration
```

## Configuration

Key environment variables:

```bash
# LLM Configuration
LLM_MODEL_PATH=qwen2-7b
LLM_TEMPERATURE=0.7
LLM_MAX_TOKENS=1000

# Business Rules
MAX_NEGOTIATION_ROUNDS=5
BUDGET_THRESHOLD_PERCENT=40.0
DRAFT_DEADLINE_DAYS=7

# Safety
ENABLE_CONTENT_SAFETY=true
SENSITIVE_WORDS_FILE=sensitive_words.txt
LEGAL_TERMS_FILE=legal_terms.txt

# API
API_HOST=0.0.0.0
API_PORT=8000
```

## Usage

### Starting the Server

```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### API Documentation

Once running, visit:
- API Docs: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### Basic API Call

```bash
curl -X POST "http://localhost:8000/ai/agent/reply" \
  -H "Content-Type: application/json" \
  -d '{
    "campaignkey": "c_123",
    "creator_id": "cr_001", 
    "status": "connecting",
    "delivery": {
      "channel": "email"
    },
    "payload": {}
  }'
```

### Request Schema

```json
{
  "ticket_id": "string (optional)",
  "campaignkey": "string (required)",
  "creator_id": "string (required)", 
  "status": "connecting|negotiating|...",
  "delivery": {
    "channel": "email|feishu|whatsapp",
    "provider": "string (optional)",
    "chat_id": "string (optional)",
    "template_key": "string (optional)",
    "substep": "string (optional)"
  },
  "payload": {
    "text": "string (optional)",
    "history": [{"content": "string"}],
    "brand": {"brand_id": "string", "budget_max": "number"},
    "creator": {"profile": "string", "state": "string", "tags": ["string"]},
    "pricing_rule": {...},
    "tap": {...},
    "logistics": {...},
    "posted_info": {...},
    "feedback": {...}
  }
}
```

### Response Schema

```json
{
  "ok": true,
  "data": {
    "ticket_id": "string",
    "campaignkey": "string",
    "creator_id": "string", 
    "status": "string",
    "dispatch": {
      "reason_code": "ASK_QUOTE|NEGOTIATION_ACCEPT|...",
      "reason_detail": "string"
    },
    "message": {
      "subject": "string",
      "body_text": "string", 
      "body_html": "string",
      "channel": "string",
      "provider": "string"
    },
    "parsed": {...},
    "model_meta": {
      "ver": "langgraph:v0.3+llm",
      "ts": "2025-01-01T00:00:00Z"
    }
  }
}
```

## Examples

### 1. Initial Outreach

```json
{
  "campaignkey": "c_123",
  "creator_id": "cr_001",
  "status": "connecting", 
  "delivery": {"channel": "email"},
  "payload": {}
}
```

Response:
```json
{
  "ok": true,
  "data": {
    "status": "connecting",
    "dispatch": {
      "reason_code": "ASK_QUOTE",
      "reason_detail": "Initial outreach email sent"
    },
    "message": {
      "subject": "Collaboration opportunity with our brand",
      "body_text": "Hi, we would love to explore a collaboration...",
      "channel": "email"
    }
  }
}
```

### 2. Price Negotiation

```json
{
  "campaignkey": "c_123",
  "creator_id": "cr_001",
  "status": "negotiating",
  "delivery": {"channel": "email"},
  "payload": {
    "text": "My rate is $350 for one TikTok video.",
    "history": [{"content": "Initial outreach sent"}]
  }
}
```

Response:
```json
{
  "ok": true,
  "data": {
    "status": "negotiating", 
    "dispatch": {
      "reason_code": "PARSE",
      "reason_detail": "Extracted quote price from creator reply"
    },
    "parsed": {
      "quote_price": 350,
      "currency": "USD"
    }
  }
}
```

### 3. Sample Request (US Creator)

```json
{
  "campaignkey": "c_123",
  "creator_id": "cr_001",
  "status": "sample_requesting",
  "delivery": {"channel": "email"},
  "payload": {
    "creator": {"state": "US"},
    "tap": {"link": "https://tap-link.example.com/abc123"}
  }
}
```

## Testing

Run tests:
```bash
pytest tests/ -v
```

Run with coverage:
```bash
pytest tests/ --cov=app --cov-report=html
```

## Error Handling

The system includes comprehensive error handling:

### Error Codes

- `INVALID_INPUT` - Schema validation failed
- `UNSUPPORTED_STATUS` - Invalid workflow status
- `GENERATION_FAILED` - LLM generation failed
- `HUMAN_REVIEW_REQUIRED` - Manual review needed
- `TAP_FAILED` - TAP system integration failed
- `SHIPPING_STATUS_FAILED` - Shipping tracking failed
- `ADSCODE_FAILED` - Missing ads code/video link
- `INTERNAL_ERROR` - Unexpected system error

### Human Review Triggers

- Sensitive word detection
- Legal term detection
- Budget threshold exceeded (>40%)
- Too many negotiation rounds (>5)
- Missing required content (ads code, video link)
- Content generation timeout

## Templates

The system supports customizable message templates:

### Template Structure
```html
<!DOCTYPE html>
<html>
<head>
    <title>{{ subject }}</title>
</head>
<body>
    <p>Hi {{ creator_id }},</p>
    <p>{{ message_body }}</p>
    <p>Best regards,<br/>{{ brand_name }}</p>
</body>
</html>
```

### Template Variables
- `creator_id` - Creator identifier
- `campaign_id` - Campaign identifier  
- `brand_name` - Brand name
- `quote_price` - Quoted price
- `reason_detail` - Reason for message
- `tracking_no` - Tracking number
- Custom variables from payload

## Content Safety

Built-in safety features:

1. **Sensitive Word Filtering**: Configurable word list
2. **Legal Term Detection**: Legal compliance checking
3. **Budget Threshold Monitoring**: Automatic escalation
4. **Content Length Limits**: Spam prevention
5. **Capitalization Checks**: Professional tone enforcement

## Development

### Project Structure
```
conversation_agent/
├── app/
│   ├── api/           # FastAPI routes
│   ├── core/          # Core schemas and config
│   ├── langgraph/     # Workflow nodes and state
│   ├── services/      # Business logic services
│   └── utils/         # Utility functions
├── schemas/           # OpenAI schemas
├── templates/         # Message templates
├── tests/             # Test suite
└── requirements.txt   # Dependencies
```

### Adding New Status Handlers

1. Add status to `StatusCodes` in `app/core/schemas.py`
2. Add handler in `app/langgraph/nodes/decision.py`
3. Add templates for the new status
4. Update status transition rules
5. Add tests

### Extending LLM Integration

The current implementation uses a mock LLM service. To integrate a real LLM:

1. Update `app/services/llm_service.py`
2. Install LLM dependencies (transformers, etc.)
3. Configure model paths in settings
4. Update prompt templates

## Deployment

### Production Checklist

- [ ] Configure proper CORS origins
- [ ] Set up authentication/authorization
- [ ] Configure logging and monitoring
- [ ] Set up database for state persistence
- [ ] Configure real LLM model
- [ ] Set up content safety service
- [ ] Configure template management
- [ ] Set up health checks and alerts

### Environment Variables

Ensure all production environment variables are set:
- LLM configuration
- API keys for external services
- Database connections
- Safety configuration
- Monitoring configuration

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make changes with tests
4. Run test suite
5. Submit pull request

## License

[Add your license information here]

## Support

For issues and questions:
- Create GitHub issue
- Check API documentation
- Review test examples
- Check configuration guide
