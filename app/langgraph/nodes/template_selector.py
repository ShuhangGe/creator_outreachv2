"""
Template selector node
"""
from typing import Dict, Any, Optional
from app.core.schemas import ErrorCodes
from app.core.config import TEMPLATE_MAPPINGS, PROVIDER_MAPPINGS
from app.langgraph.state import AgentState, update_state_with_error


def template_selector_node(state: AgentState) -> AgentState:
    """
    Select appropriate template based on reason code and channel
    """
    try:
        dispatch = state.get('dispatch', {})
        reason_code = dispatch.get('reason_code')
        
        if not reason_code:
            return update_state_with_error(
                state, ErrorCodes.INTERNAL_ERROR, "No reason code found for template selection"
            )
        
        delivery = state['delivery']
        channel = delivery['channel']
        provider = delivery.get('provider') or PROVIDER_MAPPINGS.get(channel, channel)
        
        # Get template mapping for reason code
        template_mapping = TEMPLATE_MAPPINGS.get(reason_code, {})
        template_name = template_mapping.get(channel)
        
        if not template_name:
            # Use default template based on channel
            template_name = f"default_{channel}.html"
        
        # Store template information
        state['context']['template_name'] = template_name
        state['context']['channel'] = channel
        state['context']['provider'] = provider
        
        # Set next node
        state['next_node'] = 'message_generator'
        
        return state
        
    except Exception as e:
        return update_state_with_error(
            state, ErrorCodes.INTERNAL_ERROR, f"Template selection failed: {str(e)}"
        )
