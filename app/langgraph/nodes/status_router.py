"""
Status router node
"""
from app.core.schemas import StatusCodes, ErrorCodes
from app.langgraph.state import AgentState, update_state_with_error


def status_router_node(state: AgentState) -> AgentState:
    """
    Route to appropriate handler based on current status
    """
    try:
        current_status = state['current_status']
        
        # Map status to next node
        status_node_mapping = {
            StatusCodes.CONNECTING: 'connecting_handler',
            StatusCodes.NEGOTIATING: 'negotiating_handler',
            StatusCodes.SAMPLE_REQUESTING: 'sample_requesting_handler',
            StatusCodes.SHIPMENT_AWAITING: 'shipment_awaiting_handler',
            StatusCodes.SAMPLE_SHIPPED: 'sample_shipped_handler',
            StatusCodes.SAMPLE_DELIVERED: 'sample_delivered_handler',
            StatusCodes.DRAFT_SUBMITTED: 'draft_submitted_handler',
            StatusCodes.POST_PENDING: 'post_pending_handler',
            StatusCodes.POSTED: 'posted_handler',
            StatusCodes.END: 'end_handler'
        }
        
        next_node = status_node_mapping.get(current_status)
        if not next_node:
            return update_state_with_error(
                state, ErrorCodes.UNSUPPORTED_STATUS, f"No handler for status: {current_status}"
            )
        
        state['next_node'] = next_node
        return state
        
    except Exception as e:
        return update_state_with_error(
            state, ErrorCodes.INTERNAL_ERROR, f"Status routing failed: {str(e)}"
        )
