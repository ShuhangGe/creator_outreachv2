"""
Content safety node
"""
from typing import Dict, Any
from app.core.schemas import ErrorCodes
from app.core.config import settings
from app.langgraph.state import AgentState, update_state_with_error


def content_safety_node(state: AgentState) -> AgentState:
    """
    Perform final content safety checks on generated message
    """
    try:
        if not settings.enable_content_safety:
            state['next_node'] = 'output_assembly'
            return state
        
        message = state.get('message', {})
        if not message:
            state['next_node'] = 'output_assembly'
            return state
        
        # Check subject and body for safety issues
        subject = message.get('subject', '')
        body_text = message.get('body_text', '')
        body_html = message.get('body_html', '')
        
        # Combine all text content for checking
        full_content = f"{subject} {body_text} {body_html}".lower()
        
        # Check sensitive words
        for word in settings.sensitive_words:
            if word in full_content:
                return update_state_with_error(
                    state, ErrorCodes.HUMAN_REVIEW_REQUIRED, 
                    f"Generated content contains sensitive word: {word}"
                )
        
        # Check legal terms
        for term in settings.legal_terms:
            if term in full_content:
                return update_state_with_error(
                    state, ErrorCodes.HUMAN_REVIEW_REQUIRED,
                    f"Generated content contains legal sensitive term: {term}"
                )
        
        # Additional safety checks
        safety_issues = []
        
        # Check for inappropriate language patterns
        inappropriate_patterns = [
            'guaranteed results', 'get rich quick', 'miracle cure',
            'limited time only', 'act now', 'urgent'
        ]
        
        for pattern in inappropriate_patterns:
            if pattern in full_content:
                safety_issues.append(f"Contains potentially inappropriate phrase: {pattern}")
        
        # Check message length (too long messages might be spam-like)
        if len(body_text) > 2000:
            safety_issues.append("Message too long (potential spam)")
        
        # Check for excessive capitalization
        if len([c for c in body_text if c.isupper()]) > len(body_text) * 0.3:
            safety_issues.append("Excessive capitalization detected")
        
        # If any safety issues found, require human review
        if safety_issues:
            return update_state_with_error(
                state, ErrorCodes.HUMAN_REVIEW_REQUIRED,
                f"Content safety issues: {'; '.join(safety_issues)}"
            )
        
        # Content passed safety checks
        state['next_node'] = 'output_assembly'
        return state
        
    except Exception as e:
        return update_state_with_error(
            state, ErrorCodes.INTERNAL_ERROR, f"Content safety check failed: {str(e)}"
        )
