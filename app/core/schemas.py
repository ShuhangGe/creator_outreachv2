"""
OpenAI Schema validation and data models
"""
import json
import jsonschema
from pathlib import Path
from typing import Dict, Any, Optional, List, Union, Literal
from dataclasses import dataclass, field
from datetime import datetime


class SchemaValidator:
    """OpenAI Schema validator for request/response validation"""
    
    def __init__(self):
        self.request_schema = self._load_schema('request_schema.json')
        self.response_schema = self._load_schema('response_schema.json')
    
    def _load_schema(self, filename: str) -> Dict[str, Any]:
        """Load JSON schema from schemas directory"""
        schema_path = Path(__file__).parent.parent.parent / 'schemas' / filename
        with open(schema_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def validate_request(self, data: Dict[str, Any]) -> None:
        """Validate request data against schema"""
        try:
            jsonschema.validate(data, self.request_schema)
        except jsonschema.ValidationError as e:
            raise ValueError(f"Request validation error: {e.message}")
    
    def validate_response(self, data: Dict[str, Any]) -> None:
        """Validate response data against schema"""
        try:
            jsonschema.validate(data, self.response_schema)
        except jsonschema.ValidationError as e:
            raise ValueError(f"Response validation error: {e.message}")


@dataclass
class DeliveryConfig:
    """Delivery configuration for messages"""
    channel: Literal["email", "feishu", "whatsapp"]
    provider: Optional[str] = None
    chat_id: Optional[str] = None
    template_key: Optional[str] = None
    substep: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {k: v for k, v in self.__dict__.items() if v is not None}


@dataclass
class PayloadData:
    """Payload data containing context information"""
    text: Optional[str] = None
    history: List[Dict[str, str]] = field(default_factory=list)
    brand: Dict[str, Any] = field(default_factory=dict)
    creator: Dict[str, Any] = field(default_factory=dict)
    pricing_rule: Dict[str, Any] = field(default_factory=dict)
    tap: Dict[str, Any] = field(default_factory=dict)
    logistics: Dict[str, Any] = field(default_factory=dict)
    posted_info: Dict[str, Any] = field(default_factory=dict)
    feedback: Optional[Dict[str, str]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        result = {}
        for k, v in self.__dict__.items():
            if v is not None:
                result[k] = v
        return result


@dataclass
class AgentRequest:
    """Agent request data structure"""
    campaignkey: str
    creator_id: str
    status: str
    delivery: DeliveryConfig
    payload: PayloadData
    ticket_id: Optional[str] = None
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AgentRequest':
        """Create AgentRequest from dictionary"""
        delivery_data = data['delivery']
        payload_data = data['payload']
        
        return cls(
            ticket_id=data.get('ticket_id'),
            campaignkey=data['campaignkey'],
            creator_id=data['creator_id'],
            status=data['status'],
            delivery=DeliveryConfig(**delivery_data),
            payload=PayloadData(**payload_data)
        )
    
    def to_dict(self) -> Dict[str, Any]:
        result = {
            'campaignkey': self.campaignkey,
            'creator_id': self.creator_id,
            'status': self.status,
            'delivery': self.delivery.to_dict(),
            'payload': self.payload.to_dict()
        }
        if self.ticket_id:
            result['ticket_id'] = self.ticket_id
        return result


@dataclass
class MessageContent:
    """Message content structure"""
    subject: str
    body_text: str
    body_html: str
    channel: str
    provider: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'subject': self.subject,
            'body_text': self.body_text,
            'body_html': self.body_html,
            'channel': self.channel,
            'provider': self.provider
        }


@dataclass
class DispatchInfo:
    """Dispatch information structure"""
    reason_code: str
    reason_detail: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'reason_code': self.reason_code,
            'reason_detail': self.reason_detail
        }


@dataclass
class AgentResponse:
    """Agent response data structure"""
    ok: bool
    data: Optional[Dict[str, Any]] = None
    error: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        # Ensure error is properly initialized
        if not hasattr(self, 'error') or callable(self.error):
            self.error = None
    
    def to_dict(self) -> Dict[str, Any]:
        result = {'ok': self.ok}
        if self.data:
            result['data'] = self.data
        if self.error:
            result['error'] = self.error
        return result
    
    @classmethod
    def success(
        cls,
        ticket_id: Optional[str],
        campaignkey: str,
        creator_id: str,
        status: str,
        dispatch: DispatchInfo,
        message: Optional[MessageContent] = None,
        parsed: Optional[Dict[str, Any]] = None
    ) -> 'AgentResponse':
        """Create successful response"""
        data = {
            'ticket_id': ticket_id,
            'campaignkey': campaignkey,
            'creator_id': creator_id,
            'status': status,
            'dispatch': dispatch.to_dict(),
            'model_meta': {
                'ver': 'langgraph:v0.3+llm',
                'ts': datetime.utcnow().isoformat() + 'Z'
            }
        }
        
        if message:
            data['message'] = message.to_dict()
        if parsed:
            data['parsed'] = parsed
            
        return cls(ok=True, data=data)
    
    @classmethod
    def error(
        cls,
        code: str,
        message: str,
        ticket_id: Optional[str] = None
    ) -> 'AgentResponse':
        """Create error response"""
        error_data = {
            'code': code,
            'message': message
        }
        if ticket_id:
            error_data['ticket_id'] = ticket_id
            
        return cls(ok=False, error=error_data)


# Status and reason code constants
class StatusCodes:
    """Status code constants"""
    CONNECTING = "connecting"
    NEGOTIATING = "negotiating"
    SAMPLE_REQUESTING = "sample_requesting"
    SHIPMENT_AWAITING = "shipment_awaiting"
    SAMPLE_SHIPPED = "sample_shipped"
    SAMPLE_DELIVERED = "sample_delivered"
    DRAFT_SUBMITTED = "draft_submitted"
    POST_PENDING = "post_pending"
    POSTED = "posted"
    END = "end"


class ReasonCodes:
    """Reason code constants"""
    ASK_QUOTE = "ASK_QUOTE"
    NEGOTIATION_ACCEPT = "NEGOTIATION_ACCEPT"
    PARSE = "PARSE"
    DECLINE = "DECLINE"
    CONTACT_REQUEST = "CONTACT_REQUEST"
    SAMPLE_INVITE = "SAMPLE_INVITE"
    BRAND_PING = "BRAND_PING"
    SHIPMENT_NOTIFY_CREATOR = "SHIPMENT_NOTIFY_CREATOR"
    DRAFT_REVISION = "DRAFT_REVISION"
    DRAFT_ACCEPT = "DRAFT_ACCEPT"
    POST_READY = "POST_READY"
    COUNTER_OFFER = "COUNTER_OFFER"
    SAMPLE_RECEIVED = "SAMPLE_RECEIVED"
    DRAFT_REMINDER_D3 = "DRAFT_REMINDER_D3"
    DRAFT_REMINDER_D7 = "DRAFT_REMINDER_D7"
    MERCHANT_FEEDBACK = "MERCHANT_FEEDBACK"
    CLARIFY = "CLARIFY"


class ErrorCodes:
    """Error code constants"""
    INVALID_INPUT = "INVALID_INPUT"
    UNSUPPORTED_STATUS = "UNSUPPORTED_STATUS"
    GENERATION_FAILED = "GENERATION_FAILED"
    TAP_FAILED = "TAP_FAILED"
    SHIPPING_STATUS_FAILED = "SHIPPING_STATUS_FAILED"
    HUMAN_REVIEW_REQUIRED = "HUMAN_REVIEW_REQUIRED"
    ADSCODE_FAILED = "ADSCODE_FAILED"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    HUMAN_REVIEW = "HUMAN_REVIEW"


# Status transition rules
STATUS_TRANSITIONS = {
    StatusCodes.CONNECTING: [StatusCodes.NEGOTIATING, StatusCodes.SAMPLE_REQUESTING, StatusCodes.END],
    StatusCodes.NEGOTIATING: [StatusCodes.SAMPLE_REQUESTING, StatusCodes.END, StatusCodes.NEGOTIATING],
    StatusCodes.SAMPLE_REQUESTING: [StatusCodes.SHIPMENT_AWAITING, StatusCodes.END],
    StatusCodes.SHIPMENT_AWAITING: [StatusCodes.SAMPLE_SHIPPED, StatusCodes.END],
    StatusCodes.SAMPLE_SHIPPED: [StatusCodes.SAMPLE_DELIVERED, StatusCodes.END],
    StatusCodes.SAMPLE_DELIVERED: [StatusCodes.DRAFT_SUBMITTED, StatusCodes.END],
    StatusCodes.DRAFT_SUBMITTED: [StatusCodes.POST_PENDING, StatusCodes.DRAFT_SUBMITTED, StatusCodes.END],
    StatusCodes.POST_PENDING: [StatusCodes.POSTED, StatusCodes.END],
    StatusCodes.POSTED: [StatusCodes.END],
    StatusCodes.END: [StatusCodes.END]
}
