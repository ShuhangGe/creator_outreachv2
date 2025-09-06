"""
Context enrichment node
"""
from typing import Dict, Any
from app.core.schemas import ErrorCodes
from app.core.config import PROVIDER_MAPPINGS
from app.langgraph.state import AgentState, WorkflowContext, update_state_with_error


def context_enrichment_node(state: AgentState) -> AgentState:
    """
    Enrich context with additional information and set defaults
    """
    try:
        # Create workflow context from payload
        payload = state.get('payload', {})
        context = WorkflowContext.from_payload(payload)
        
        # Store context in state
        state['context'] = {
            'brand_id': context.brand_id,
            'budget_max': context.budget_max,
            'creator_profile': context.creator_profile,
            'creator_state': context.creator_state,
            'creator_tags': context.creator_tags,
            'history_count': context.history_count,
            'has_bargained': context.has_bargained,
            'quote_price': context.quote_price,
            'price_rule': context.price_rule,
            'tap_link': context.tap_link,
            'tap_status': context.tap_status,
            'tracking_no': context.tracking_no,
            'carrier': context.carrier,
            'logistics_status': context.logistics_status,
            'draft_link': context.draft_link,
            'video_link': context.video_link,
            'ads_code': context.ads_code
        }
        
        # Set default provider if not specified
        delivery = state['delivery']
        if not delivery.get('provider'):
            channel = delivery['channel']
            delivery['provider'] = PROVIDER_MAPPINGS.get(channel, channel)
        
        # Extract text content for analysis
        text_content = payload.get('text', '')
        state['context']['text_content'] = text_content
        
        # Extract history for analysis
        history = payload.get('history', [])
        state['context']['conversation_history'] = history
        
        # Extract feedback if present
        feedback = payload.get('feedback')
        if feedback:
            state['context']['feedback'] = feedback
        
        # Set substep information
        substep = delivery.get('substep')
        if substep:
            state['context']['substep'] = substep
        
        # Enrich brand information (in real implementation, this would query database)
        # For now, we use the provided information or set defaults
        if context.brand_id and not context.budget_max:
            # In real implementation: query database for budget_max
            # state['context']['budget_max'] = query_brand_budget(context.brand_id)
            pass
        
        # Set next node
        state['next_node'] = 'status_router'
        
        return state
        
    except Exception as e:
        return update_state_with_error(
            state, ErrorCodes.INTERNAL_ERROR, f"Context enrichment failed: {str(e)}"
        )
