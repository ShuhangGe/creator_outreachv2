"""
Core agent service
"""
from typing import Dict, Any
from datetime import datetime
from app.core.schemas import (
    SchemaValidator, AgentRequest, AgentResponse, 
    DispatchInfo, MessageContent, ErrorCodes
)
from app.langgraph.state import create_initial_state
from app.langgraph.workflows.conversation_workflow import compile_workflow


class AgentService:
    """Main service for handling conversation agent requests"""
    
    def __init__(self):
        self.validator = SchemaValidator()
        self.workflow = compile_workflow()
    
    async def process_request(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process raw JSON request data and return response
        """
        try:
            # Validate input schema
            self.validator.validate_request(raw_data)
            
            # Create initial state
            initial_state = create_initial_state(
                ticket_id=raw_data.get('ticket_id'),
                campaignkey=raw_data['campaignkey'],
                creator_id=raw_data['creator_id'],
                status=raw_data['status'],
                delivery=raw_data['delivery'],
                payload=raw_data['payload']
            )
            
            # Execute workflow
            result = await self.workflow.ainvoke(initial_state)
            
            # Build response
            response_data = self._build_response(result)
            
            # Validate response schema
            self.validator.validate_response(response_data)
            
            return response_data
            
        except ValueError as e:
            # Schema validation error
            return self._build_error_response(
                ErrorCodes.INVALID_INPUT, 
                str(e), 
                raw_data.get('ticket_id')
            )
        except Exception as e:
            # Unexpected error
            return self._build_error_response(
                ErrorCodes.INTERNAL_ERROR,
                f"Unexpected error: {str(e)}",
                raw_data.get('ticket_id')
            )
    
    def _build_response(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Build response from workflow state
        """
        if state.get('error'):
            # Error response
            error = state['error']
            return {
                'ok': False,
                'error': error
            }
        else:
            # Success response
            response_data = {
                'ok': True,
                'data': {
                    'ticket_id': state.get('ticket_id'),
                    'campaignkey': state['campaignkey'],
                    'creator_id': state['creator_id'],
                    'status': state.get('target_status', state['current_status']),
                    'dispatch': state['dispatch'],
                    'model_meta': state.get('model_meta', {
                        'ver': 'langgraph:v0.3+llm',
                        'ts': datetime.utcnow().isoformat() + 'Z'
                    })
                }
            }
            
            # Add optional fields if present
            if state.get('parsed_data'):
                response_data['data']['parsed'] = state['parsed_data']
            
            if state.get('message'):
                response_data['data']['message'] = state['message']
            
            return response_data
    
    def _build_error_response(
        self, 
        error_code: str, 
        error_message: str, 
        ticket_id: str = None
    ) -> Dict[str, Any]:
        """
        Build error response
        """
        error_data = {
            'code': error_code,
            'message': error_message
        }
        
        if ticket_id:
            error_data['ticket_id'] = ticket_id
        
        return {
            'ok': False,
            'error': error_data
        }
    
    def health_check(self) -> Dict[str, Any]:
        """
        Health check endpoint
        """
        return {
            'status': 'healthy',
            'service': 'conversation-agent',
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'version': 'v1.0.0'
        }
