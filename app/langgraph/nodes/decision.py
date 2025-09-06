"""
Decision node for business logic
"""
from typing import Dict, Any, Optional
from app.core.schemas import StatusCodes, ReasonCodes
from app.core.config import settings
from app.langgraph.state import AgentState, update_state_with_dispatch


def decision_node(state: AgentState) -> AgentState:
    """
    Make business logic decisions based on current status and context
    """
    try:
        current_status = state['current_status']
        context = state.get('context', {})
        
        # Route to specific decision handler based on status
        if current_status == StatusCodes.CONNECTING:
            return handle_connecting_decision(state, context)
        elif current_status == StatusCodes.NEGOTIATING:
            return handle_negotiating_decision(state, context)
        elif current_status == StatusCodes.SAMPLE_REQUESTING:
            return handle_sample_requesting_decision(state, context)
        elif current_status == StatusCodes.SHIPMENT_AWAITING:
            return handle_shipment_awaiting_decision(state, context)
        elif current_status == StatusCodes.SAMPLE_SHIPPED:
            return handle_sample_shipped_decision(state, context)
        elif current_status == StatusCodes.SAMPLE_DELIVERED:
            return handle_sample_delivered_decision(state, context)
        elif current_status == StatusCodes.DRAFT_SUBMITTED:
            return handle_draft_submitted_decision(state, context)
        elif current_status == StatusCodes.POST_PENDING:
            return handle_post_pending_decision(state, context)
        elif current_status == StatusCodes.POSTED:
            return handle_posted_decision(state, context)
        else:
            # Default: continue to template selection
            state['next_node'] = 'template_selector'
            return state
            
    except Exception as e:
        state['error'] = {
            'code': 'INTERNAL_ERROR',
            'message': f'Decision making failed: {str(e)}'
        }
        return state


def handle_connecting_decision(state: AgentState, context: Dict[str, Any]) -> AgentState:
    """Handle decisions for connecting status"""
    text_content = context.get('text_content', '')
    analysis = context.get('analysis', {})
    
    if not text_content:
        # First outreach email
        return update_state_with_dispatch(
            state, ReasonCodes.ASK_QUOTE, "Initial outreach email sent to ask for collaboration interest and rate."
        )
    
    # Analyze response
    intent = analysis.get('intent', {})
    primary_intent = intent.get('primary_intent', 'unclear')
    
    if primary_intent == 'accept':
        pricing_info = analysis.get('pricing')
        if pricing_info:
            # Store pricing information
            state['parsed_data']['quote_price'] = pricing_info['quote_price']
            state['parsed_data']['currency'] = pricing_info['currency']
            
            # Check if price is acceptable
            budget_max = context.get('budget_max')
            if budget_max and pricing_info['quote_price'] <= budget_max:
                return update_state_with_dispatch(
                    state, ReasonCodes.NEGOTIATION_ACCEPT, 
                    "Offer accepted. Move to sample requesting.", 
                    StatusCodes.SAMPLE_REQUESTING
                )
            else:
                return update_state_with_dispatch(
                    state, ReasonCodes.COUNTER_OFFER,
                    f"Creator quoted {pricing_info['quote_price']}; proposing counter offer.",
                    StatusCodes.NEGOTIATING
                )
        else:
            return update_state_with_dispatch(
                state, ReasonCodes.NEGOTIATION_ACCEPT,
                "Interest confirmed. Move to contract details.",
                StatusCodes.SAMPLE_REQUESTING
            )
    elif primary_intent == 'decline':
        return update_state_with_dispatch(
            state, ReasonCodes.DECLINE, "Creator declined collaboration.", StatusCodes.END
        )
    elif primary_intent == 'negotiate' or primary_intent == 'pricing':
        pricing_info = analysis.get('pricing')
        if pricing_info:
            state['parsed_data']['quote_price'] = pricing_info['quote_price']
            state['parsed_data']['currency'] = pricing_info['currency']
        
        return update_state_with_dispatch(
            state, ReasonCodes.PARSE, "Parse quotation price", StatusCodes.NEGOTIATING
        )
    else:
        # Unclear response, ask for clarification
        return update_state_with_dispatch(
            state, ReasonCodes.ASK_QUOTE, "Response unclear, asking for clarification."
        )
    
    state['next_node'] = 'template_selector'
    return state


def handle_negotiating_decision(state: AgentState, context: Dict[str, Any]) -> AgentState:
    """Handle decisions for negotiating status"""
    analysis = context.get('analysis', {})
    intent = analysis.get('intent', {})
    primary_intent = intent.get('primary_intent', 'unclear')
    
    # Check negotiation round limit
    history_count = context.get('history_count', 0)
    if history_count >= settings.max_negotiation_rounds:
        state['error'] = {
            'code': 'HUMAN_REVIEW_REQUIRED',
            'message': '议价次数太多，需人工判定'
        }
        return state
    
    if primary_intent == 'accept':
        return update_state_with_dispatch(
            state, ReasonCodes.NEGOTIATION_ACCEPT,
            "Offer accepted. Move to sample requesting.",
            StatusCodes.SAMPLE_REQUESTING
        )
    elif primary_intent == 'decline':
        return update_state_with_dispatch(
            state, ReasonCodes.DECLINE, "Creator declined collaboration.", StatusCodes.END
        )
    elif primary_intent == 'negotiate' or primary_intent == 'pricing':
        pricing_info = analysis.get('pricing')
        if pricing_info:
            state['parsed_data']['quote_price'] = pricing_info['quote_price']
            state['parsed_data']['currency'] = pricing_info['currency']
            
            return update_state_with_dispatch(
                state, ReasonCodes.PARSE, "Extracted quote price from creator reply."
            )
    
    state['next_node'] = 'template_selector'
    return state


def handle_sample_requesting_decision(state: AgentState, context: Dict[str, Any]) -> AgentState:
    """Handle decisions for sample requesting status"""
    creator_state = context.get('creator_state', '')
    tap_status = context.get('tap_status', '')
    substep = context.get('substep', '')
    
    # Check if creator is in US
    if creator_state == 'U.S.' or creator_state == 'US':
        if tap_status == 'approved':
            return update_state_with_dispatch(
                state, ReasonCodes.SAMPLE_INVITE, "Sent TAP link to creator for sample request."
            )
        elif not context.get('tap_link'):
            state['error'] = {
                'code': 'TAP_FAILED',
                'message': 'Missing TAP link. Cannot send sample invitation.'
            }
            return state
        else:
            return update_state_with_dispatch(
                state, ReasonCodes.SAMPLE_INVITE, "Sent TAP link to creator for sample request."
            )
    else:
        # Non-US creator, ask for shipping address
        return update_state_with_dispatch(
            state, ReasonCodes.CONTACT_REQUEST, "requested non-us creator shipping address."
        )
    
    state['next_node'] = 'template_selector'
    return state


def handle_shipment_awaiting_decision(state: AgentState, context: Dict[str, Any]) -> AgentState:
    """Handle decisions for shipment awaiting status"""
    tap_status = context.get('tap_status', '')
    
    if tap_status == 'approved':
        return update_state_with_dispatch(
            state, ReasonCodes.BRAND_PING, 
            "TAP application approved, notified brand Feishu group to prepare shipment."
        )
    elif tap_status == 'failed':
        return update_state_with_dispatch(
            state, ReasonCodes.CONTACT_REQUEST, "requested non-us creator shipping address."
        )
    else:
        state['error'] = {
            'code': 'TAP_FAILED',
            'message': 'Unable to parse TAP application status.'
        }
        return state
    
    state['next_node'] = 'template_selector'
    return state


def handle_sample_shipped_decision(state: AgentState, context: Dict[str, Any]) -> AgentState:
    """Handle decisions for sample shipped status"""
    substep = context.get('substep', '')
    text_content = context.get('text_content', '')
    
    if substep == 'tracking.parse':
        # Parse tracking number from merchant reply
        tracking_info = extract_tracking_info(text_content)
        if tracking_info:
            state['parsed_data'].update(tracking_info)
            return update_state_with_dispatch(
                state, ReasonCodes.PARSE, "Extracted tracking number from merchant reply."
            )
        else:
            state['error'] = {
                'code': 'SHIPPING_STATUS_FAILED',
                'message': 'Failed to parse tracking number from merchant reply.'
            }
            return state
    elif substep == 'brief.remind':
        return update_state_with_dispatch(
            state, ReasonCodes.BRAND_PING, "Reminded brand in Feishu group to validate Brief."
        )
    elif substep == 'brief.check':
        return update_state_with_dispatch(
            state, ReasonCodes.CLARIFY, "Verified Brief and confirmed it is the latest version."
        )
    elif substep == 'notify_creator':
        return update_state_with_dispatch(
            state, ReasonCodes.SHIPMENT_NOTIFY_CREATOR, "Notified creator about shipment and ETA."
        )
    
    state['next_node'] = 'template_selector'
    return state


def handle_sample_delivered_decision(state: AgentState, context: Dict[str, Any]) -> AgentState:
    """Handle decisions for sample delivered status"""
    text_content = context.get('text_content', '')
    analysis = context.get('analysis', {})
    
    if not text_content:
        # First delivery confirmation email
        return update_state_with_dispatch(
            state, ReasonCodes.SAMPLE_RECEIVED, "Ask if received the sample."
        )
    
    # Check if creator confirmed delivery
    intent = analysis.get('intent', {})
    if intent.get('primary_intent') == 'accept':
        # Check for draft submission
        draft_info = extract_draft_info(text_content)
        if draft_info:
            state['parsed_data'].update(draft_info)
            return update_state_with_dispatch(
                state, ReasonCodes.PARSE, "Extracted draft link from creator reply.",
                StatusCodes.DRAFT_SUBMITTED
            )
        else:
            return update_state_with_dispatch(
                state, ReasonCodes.SAMPLE_RECEIVED, "Sample delivered. Remind return the draft.",
                StatusCodes.SAMPLE_DELIVERED
            )
    else:
        return update_state_with_dispatch(
            state, ReasonCodes.SAMPLE_RECEIVED, 
            "Remind the influencer that the system shows the goods have arrived."
        )
    
    state['next_node'] = 'template_selector'
    return state


def handle_draft_submitted_decision(state: AgentState, context: Dict[str, Any]) -> AgentState:
    """Handle decisions for draft submitted status"""
    substep = context.get('substep', '')
    text_content = context.get('text_content', '')
    
    if substep == 'merchant_message':
        # Analyze merchant feedback
        analysis = context.get('analysis', {})
        intent = analysis.get('intent', {})
        
        if intent.get('primary_intent') == 'accept':
            return update_state_with_dispatch(
                state, ReasonCodes.DRAFT_ACCEPT, "Draft approved, move to posting.",
                StatusCodes.POST_PENDING
            )
        else:
            return update_state_with_dispatch(
                state, ReasonCodes.DRAFT_REVISION, "Please revise the draft following requirements."
            )
    else:
        # Initial draft submission
        draft_info = extract_draft_info(text_content)
        if draft_info:
            state['parsed_data'].update(draft_info)
            return update_state_with_dispatch(
                state, ReasonCodes.MERCHANT_FEEDBACK, "Merchant check the draft"
            )
    
    state['next_node'] = 'template_selector'
    return state


def handle_post_pending_decision(state: AgentState, context: Dict[str, Any]) -> AgentState:
    """Handle decisions for post pending status"""
    substep = context.get('substep', '')
    text_content = context.get('text_content', '')
    
    if substep == 'post.get_adscode':
        # Extract ads code and video link
        post_info = extract_post_info(text_content)
        if post_info:
            state['parsed_data'].update(post_info)
            return update_state_with_dispatch(
                state, ReasonCodes.POST_READY, 
                "Notified creator with posting deadline and required caption/hashtags.",
                StatusCodes.POSTED
            )
        else:
            state['error'] = {
                'code': 'ADSCODE_FAILED',
                'message': 'Failed to get ads code & video link'
            }
            return state
    
    state['next_node'] = 'template_selector'
    return state


def handle_posted_decision(state: AgentState, context: Dict[str, Any]) -> AgentState:
    """Handle decisions for posted status"""
    substep = context.get('substep', '')
    
    if substep == 'post.remind_brand':
        return update_state_with_dispatch(
            state, ReasonCodes.BRAND_PING, 
            "Reminded brand to fill in caption/hashtag before creator can post."
        )
    else:
        return update_state_with_dispatch(
            state, ReasonCodes.POST_READY, "Content posted successfully.", StatusCodes.END
        )
    
    state['next_node'] = 'template_selector'
    return state


def extract_tracking_info(text: str) -> Optional[Dict[str, Any]]:
    """Extract tracking information from text"""
    import re
    
    # Common tracking number patterns
    patterns = {
        'ups': r'\b1Z[A-Z0-9]{16}\b',
        'fedex': r'\b\d{12}\b',
        'usps': r'\b\d{20,22}\b',
        'dhl': r'\b\d{10,11}\b'
    }
    
    for carrier, pattern in patterns.items():
        matches = re.findall(pattern, text)
        if matches:
            return {
                'tracking_no': matches[0],
                'carrier': carrier.upper()
            }
    
    return None


def extract_draft_info(text: str) -> Optional[Dict[str, Any]]:
    """Extract draft information from text"""
    import re
    
    # Look for common file sharing links
    url_patterns = [
        r'https://drive\.google\.com/[^\s]+',
        r'https://dropbox\.com/[^\s]+',
        r'https://[^\s]*\.com/[^\s]*\.(mp4|mov|avi|mkv)',
    ]
    
    for pattern in url_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        if matches:
            return {
                'draft_link': matches[0],
                'caption': text[:100] + '...' if len(text) > 100 else text
            }
    
    return None


def extract_post_info(text: str) -> Optional[Dict[str, Any]]:
    """Extract posting information from text"""
    import re
    
    info = {}
    
    # Extract video links
    video_patterns = [
        r'https://[^\s]*\.(mp4|mov|avi|mkv)',
        r'https://drive\.google\.com/[^\s]+',
        r'https://youtu\.be/[^\s]+',
        r'https://youtube\.com/watch\?v=[^\s]+',
        r'https://tiktok\.com/@[^\s]+/video/[^\s]+'
    ]
    
    for pattern in video_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        if matches:
            info['video_link'] = matches[0]
            break
    
    # Extract ads code (usually alphanumeric codes)
    ads_code_patterns = [
        r'\b[A-Z0-9]{6,20}\b',  # Generic alphanumeric code
        r'#[A-Za-z0-9]+',  # Hashtag-like code
    ]
    
    for pattern in ads_code_patterns:
        matches = re.findall(pattern, text)
        if matches:
            info['ads_code'] = matches[0]
            break
    
    return info if info else None
