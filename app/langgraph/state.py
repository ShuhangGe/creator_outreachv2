"""
LangGraph state management
"""
from typing import Dict, Any, Optional, List, TypedDict
from dataclasses import dataclass


class AgentState(TypedDict):
    """State for the conversation agent workflow"""
    # Core identifiers
    ticket_id: Optional[str]
    campaignkey: str
    creator_id: str
    
    # Status management
    current_status: str
    target_status: str
    
    # Input data
    delivery: Dict[str, Any]
    payload: Dict[str, Any]
    
    # Processing results
    parsed_data: Dict[str, Any]
    message: Optional[Dict[str, Any]]
    dispatch: Dict[str, Any]
    
    # Context and metadata
    context: Dict[str, Any]
    model_meta: Dict[str, Any]
    
    # Error handling
    error: Optional[Dict[str, Any]]
    
    # Flow control
    should_continue: bool
    next_node: Optional[str]


@dataclass
class WorkflowContext:
    """Context information for workflow execution"""
    # Brand information
    brand_id: Optional[str] = None
    budget_max: Optional[float] = None
    
    # Creator information
    creator_profile: Optional[str] = None
    creator_state: Optional[str] = None
    creator_tags: List[str] = None
    
    # Conversation history
    history_count: int = 0
    last_interaction: Optional[str] = None
    
    # Business logic flags
    has_bargained: bool = False
    quote_price: Optional[float] = None
    price_rule: Optional[str] = None
    
    # TAP information
    tap_link: Optional[str] = None
    tap_status: Optional[str] = None
    
    # Logistics information
    tracking_no: Optional[str] = None
    carrier: Optional[str] = None
    logistics_status: Optional[str] = None
    
    # Content information
    draft_link: Optional[str] = None
    video_link: Optional[str] = None
    ads_code: Optional[str] = None
    
    def __post_init__(self):
        if self.creator_tags is None:
            self.creator_tags = []
    
    @classmethod
    def from_payload(cls, payload: Dict[str, Any]) -> 'WorkflowContext':
        """Create context from payload data"""
        brand = payload.get('brand', {})
        creator = payload.get('creator', {})
        pricing_rule = payload.get('pricing_rule', {})
        tap = payload.get('tap', {})
        logistics = payload.get('logistics', {})
        posted_info = payload.get('posted_info', {})
        history = payload.get('history', [])
        
        return cls(
            brand_id=brand.get('brand_id'),
            budget_max=brand.get('budget_max'),
            creator_profile=creator.get('profile'),
            creator_state=creator.get('state'),
            creator_tags=creator.get('tags', []),
            history_count=len(history),
            has_bargained=pricing_rule.get('has_bargained', False),
            quote_price=pricing_rule.get('quote_price'),
            price_rule=pricing_rule.get('price_rule'),
            tap_link=tap.get('link'),
            tap_status=tap.get('tap_status'),
            tracking_no=logistics.get('tracking_no'),
            carrier=logistics.get('carrier'),
            logistics_status=logistics.get('logistics_status'),
            draft_link=posted_info.get('draft_link'),
            video_link=posted_info.get('video_link'),
            ads_code=posted_info.get('ads_code')
        )


def create_initial_state(
    ticket_id: Optional[str],
    campaignkey: str,
    creator_id: str,
    status: str,
    delivery: Dict[str, Any],
    payload: Dict[str, Any]
) -> AgentState:
    """Create initial state for workflow"""
    return AgentState(
        ticket_id=ticket_id,
        campaignkey=campaignkey,
        creator_id=creator_id,
        current_status=status,
        target_status=status,
        delivery=delivery,
        payload=payload,
        parsed_data={},
        message=None,
        dispatch={},
        context={},
        model_meta={},
        error=None,
        should_continue=True,
        next_node=None
    )


def update_state_with_error(
    state: AgentState,
    error_code: str,
    error_message: str
) -> AgentState:
    """Update state with error information"""
    state['error'] = {
        'code': error_code,
        'message': error_message,
        'ticket_id': state.get('ticket_id')
    }
    state['should_continue'] = False
    return state


def update_state_with_dispatch(
    state: AgentState,
    reason_code: str,
    reason_detail: str,
    target_status: Optional[str] = None
) -> AgentState:
    """Update state with dispatch information"""
    state['dispatch'] = {
        'reason_code': reason_code,
        'reason_detail': reason_detail
    }
    if target_status:
        state['target_status'] = target_status
    return state


def update_state_with_message(
    state: AgentState,
    subject: str,
    body_text: str,
    body_html: str,
    channel: str,
    provider: str
) -> AgentState:
    """Update state with message information"""
    state['message'] = {
        'subject': subject,
        'body_text': body_text,
        'body_html': body_html,
        'channel': channel,
        'provider': provider
    }
    return state


def update_state_with_parsed_data(
    state: AgentState,
    parsed_data: Dict[str, Any]
) -> AgentState:
    """Update state with parsed data"""
    state['parsed_data'].update(parsed_data)
    return state
