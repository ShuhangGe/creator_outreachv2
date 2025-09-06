"""
Input validation node
"""
from typing import Dict, Any
from app.core.schemas import SchemaValidator, StatusCodes, ErrorCodes, STATUS_TRANSITIONS
from app.core.exceptions import ValidationError, UnsupportedStatusError
from app.langgraph.state import AgentState, update_state_with_error


def input_validation_node(state: AgentState) -> AgentState:
    """
    Validate input data and check status transitions
    """
    try:
        # Validate required fields
        if not state.get('campaignkey'):
            return update_state_with_error(
                state, ErrorCodes.INVALID_INPUT, "Missing required field: campaignkey"
            )
        
        if not state.get('creator_id'):
            return update_state_with_error(
                state, ErrorCodes.INVALID_INPUT, "Missing required field: creator_id"
            )
        
        if not state.get('current_status'):
            return update_state_with_error(
                state, ErrorCodes.INVALID_INPUT, "Missing required field: status"
            )
        
        if not state.get('delivery'):
            return update_state_with_error(
                state, ErrorCodes.INVALID_INPUT, "Missing required field: delivery"
            )
        
        # Validate delivery channel
        delivery = state['delivery']
        if not delivery.get('channel'):
            return update_state_with_error(
                state, ErrorCodes.INVALID_INPUT, "Missing required field: delivery.channel"
            )
        
        if delivery['channel'] not in ['email', 'feishu', 'whatsapp']:
            return update_state_with_error(
                state, ErrorCodes.INVALID_INPUT, f"Invalid channel: {delivery['channel']}"
            )
        
        # Validate status
        current_status = state['current_status']
        valid_statuses = [
            StatusCodes.CONNECTING, StatusCodes.NEGOTIATING, StatusCodes.SAMPLE_REQUESTING,
            StatusCodes.SHIPMENT_AWAITING, StatusCodes.SAMPLE_SHIPPED, StatusCodes.SAMPLE_DELIVERED,
            StatusCodes.DRAFT_SUBMITTED, StatusCodes.POST_PENDING, StatusCodes.POSTED, StatusCodes.END
        ]
        
        if current_status not in valid_statuses:
            return update_state_with_error(
                state, ErrorCodes.UNSUPPORTED_STATUS, f"Unsupported status: {current_status}"
            )
        
        # Validate feishu-specific requirements
        if delivery['channel'] == 'feishu' and not delivery.get('chat_id'):
            return update_state_with_error(
                state, ErrorCodes.INVALID_INPUT, "Missing chat_id for feishu channel"
            )
        
        # Set next node based on status
        state['next_node'] = 'context_enrichment'
        
        return state
        
    except Exception as e:
        return update_state_with_error(
            state, ErrorCodes.INTERNAL_ERROR, f"Input validation failed: {str(e)}"
        )
