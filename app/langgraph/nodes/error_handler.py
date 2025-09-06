"""
Error handler node
"""
from app.core.schemas import ErrorCodes
from app.langgraph.state import AgentState


def error_handler_node(state: AgentState) -> AgentState:
    """
    Handle errors and prepare error response
    """
    try:
        # Ensure error information is properly formatted
        error = state.get('error', {})
        
        if not error:
            # No error found, this shouldn't happen
            error = {
                'code': ErrorCodes.INTERNAL_ERROR,
                'message': 'Unknown error occurred'
            }
        
        # Add ticket_id to error if available
        if state.get('ticket_id') and 'ticket_id' not in error:
            error['ticket_id'] = state['ticket_id']
        
        # Ensure error has required fields
        if 'code' not in error:
            error['code'] = ErrorCodes.INTERNAL_ERROR
        
        if 'message' not in error:
            error['message'] = 'An error occurred during processing'
        
        # Update state with formatted error
        state['error'] = error
        
        # Clear other response fields when there's an error
        state['message'] = None
        state['parsed_data'] = {}
        
        # Mark workflow as complete
        state['should_continue'] = False
        state['next_node'] = None
        
        return state
        
    except Exception as e:
        # Last resort error handling
        state['error'] = {
            'code': ErrorCodes.INTERNAL_ERROR,
            'message': f'Error handler failed: {str(e)}',
            'ticket_id': state.get('ticket_id')
        }
        state['should_continue'] = False
        state['next_node'] = None
        return state
