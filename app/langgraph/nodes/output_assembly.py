"""
Output assembly node
"""
from datetime import datetime
from app.core.schemas import ErrorCodes
from app.langgraph.state import AgentState, update_state_with_error


def output_assembly_node(state: AgentState) -> AgentState:
    """
    Assemble final output and prepare response
    """
    try:
        # Set model metadata
        state['model_meta'] = {
            'ver': 'langgraph:v0.3+llm',
            'ts': datetime.utcnow().isoformat() + 'Z'
        }
        
        # Ensure all required fields are present
        if not state.get('dispatch'):
            return update_state_with_error(
                state, ErrorCodes.INTERNAL_ERROR, "Missing dispatch information"
            )
        
        # Set final status
        target_status = state.get('target_status')
        if target_status and target_status != state.get('current_status'):
            state['current_status'] = target_status
        
        # Mark workflow as complete
        state['should_continue'] = False
        state['next_node'] = None
        
        return state
        
    except Exception as e:
        return update_state_with_error(
            state, ErrorCodes.INTERNAL_ERROR, f"Output assembly failed: {str(e)}"
        )
