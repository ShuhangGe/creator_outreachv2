"""
Message generator node
"""
from typing import Dict, Any
from app.core.schemas import ErrorCodes
from app.langgraph.state import AgentState, update_state_with_error, update_state_with_message


def message_generator_node(state: AgentState) -> AgentState:
    """
    Generate message content using LLM
    """
    try:
        context = state.get('context', {})
        dispatch = state.get('dispatch', {})
        
        reason_code = dispatch.get('reason_code')
        reason_detail = dispatch.get('reason_detail')
        template_name = context.get('template_name')
        channel = context.get('channel')
        provider = context.get('provider')
        
        # Generate message content based on reason code
        message_content = generate_message_by_reason_code(
            reason_code, reason_detail, context, state
        )
        
        if not message_content:
            return update_state_with_error(
                state, ErrorCodes.GENERATION_FAILED, f"Failed to generate message for {reason_code}"
            )
        
        # Update state with generated message
        update_state_with_message(
            state,
            subject=message_content['subject'],
            body_text=message_content['body_text'],
            body_html=message_content['body_html'],
            channel=channel,
            provider=provider
        )
        
        # Set next node
        state['next_node'] = 'content_safety'
        
        return state
        
    except Exception as e:
        return update_state_with_error(
            state, ErrorCodes.GENERATION_FAILED, f"Message generation failed: {str(e)}"
        )


def generate_message_by_reason_code(
    reason_code: str, 
    reason_detail: str, 
    context: Dict[str, Any], 
    state: AgentState
) -> Dict[str, str]:
    """
    Generate message content based on reason code
    """
    # Extract context variables
    creator_id = state.get('creator_id', '')
    campaignkey = state.get('campaignkey', '')
    brand_info = context.get('brand_id', '')
    quote_price = state.get('parsed_data', {}).get('quote_price')
    tracking_no = state.get('parsed_data', {}).get('tracking_no')
    channel = context.get('channel', 'email')
    
    # Generate content based on reason code
    if reason_code == 'ASK_QUOTE':
        return generate_ask_quote_message(context, channel)
    elif reason_code == 'NEGOTIATION_ACCEPT':
        return generate_negotiation_accept_message(context, quote_price, channel)
    elif reason_code == 'COUNTER_OFFER':
        return generate_counter_offer_message(context, quote_price, channel)
    elif reason_code == 'PARSE':
        return generate_parse_confirmation_message(context, quote_price, channel)
    elif reason_code == 'DECLINE':
        return generate_decline_message(context, channel)
    elif reason_code == 'CONTACT_REQUEST':
        return generate_contact_request_message(context, channel)
    elif reason_code == 'SAMPLE_INVITE':
        return generate_sample_invite_message(context, channel)
    elif reason_code == 'BRAND_PING':
        return generate_brand_ping_message(context, creator_id, channel)
    elif reason_code == 'SHIPMENT_NOTIFY_CREATOR':
        return generate_shipment_notify_message(context, tracking_no, channel)
    elif reason_code == 'SAMPLE_RECEIVED':
        return generate_sample_received_message(context, channel)
    elif reason_code == 'DRAFT_REMINDER_D3':
        return generate_draft_reminder_d3_message(context, channel)
    elif reason_code == 'DRAFT_REMINDER_D7':
        return generate_draft_reminder_d7_message(context, channel)
    elif reason_code == 'DRAFT_REVISION':
        return generate_draft_revision_message(context, channel)
    elif reason_code == 'DRAFT_ACCEPT':
        return generate_draft_accept_message(context, channel)
    elif reason_code == 'POST_READY':
        return generate_post_ready_message(context, channel)
    elif reason_code == 'MERCHANT_FEEDBACK':
        return generate_merchant_feedback_message(context, creator_id, channel)
    else:
        return generate_default_message(reason_code, reason_detail, channel)


def generate_ask_quote_message(context: Dict[str, Any], channel: str) -> Dict[str, str]:
    """Generate initial outreach message"""
    if channel == 'email':
        return {
            'subject': 'Collaboration opportunity with our brand',
            'body_text': 'Hi, we are launching a new product line and would love to explore a collaboration with you. Could you please share your rate card or typical pricing for content promotions?',
            'body_html': '<p>Hi, we are launching a new product line and would love to explore a collaboration with you.</p><p>Could you please share your rate card or typical pricing for content promotions?</p>'
        }
    elif channel == 'feishu':
        return {
            'subject': '',
            'body_text': 'Hi, we have a collaboration opportunity. Please share your rates.',
            'body_html': ''
        }
    else:
        return {
            'subject': '',
            'body_text': 'Hi! Collaboration opportunity. Please share your rates.',
            'body_html': ''
        }


def generate_negotiation_accept_message(context: Dict[str, Any], quote_price: float, channel: str) -> Dict[str, str]:
    """Generate negotiation acceptance message"""
    price_text = f"${quote_price}" if quote_price else "your quoted price"
    
    if channel == 'email':
        return {
            'subject': 'Confirm the collaboration',
            'body_text': f'Hi, thanks for the quote. We can proceed at {price_text}. If that works, we can move forward immediately.',
            'body_html': f'<p>Hi, thanks for the quote. We can proceed at <b>{price_text}</b>. If that works, we can move forward immediately.</p>'
        }
    else:
        return {
            'subject': '',
            'body_text': f'Thanks for the quote. We can proceed at {price_text}.',
            'body_html': ''
        }


def generate_counter_offer_message(context: Dict[str, Any], quote_price: float, channel: str) -> Dict[str, str]:
    """Generate counter offer message"""
    budget_max = context.get('budget_max')
    counter_price = budget_max if budget_max else (quote_price * 0.8 if quote_price else 300)
    
    if channel == 'email':
        return {
            'subject': 'Re: Collaboration proposal',
            'body_text': f'Hi, thanks for the quote. Based on our budget, we can proceed at ${counter_price}. If that works, we can move forward immediately.',
            'body_html': f'<p>Hi, thanks for the quote. Based on our budget, we can proceed at <b>${counter_price}</b>. If that works, we can move forward immediately.</p>'
        }
    else:
        return {
            'subject': '',
            'body_text': f'Thanks for the quote. We can offer ${counter_price}.',
            'body_html': ''
        }


def generate_parse_confirmation_message(context: Dict[str, Any], quote_price: float, channel: str) -> Dict[str, str]:
    """Generate price parsing confirmation"""
    if channel == 'email':
        return {
            'subject': 'Re: Your quote',
            'body_text': f'Thank you for providing your rate of ${quote_price}. We have recorded this and will get back to you shortly.',
            'body_html': f'<p>Thank you for providing your rate of <b>${quote_price}</b>. We have recorded this and will get back to you shortly.</p>'
        }
    else:
        return {
            'subject': '',
            'body_text': f'Thank you for your rate of ${quote_price}. Recorded.',
            'body_html': ''
        }


def generate_decline_message(context: Dict[str, Any], channel: str) -> Dict[str, str]:
    """Generate decline message"""
    if channel == 'email':
        return {
            'subject': 'Thank you for your time',
            'body_text': 'Thank you for considering our collaboration opportunity. We understand this may not be the right fit at this time. We appreciate your time and wish you all the best.',
            'body_html': '<p>Thank you for considering our collaboration opportunity. We understand this may not be the right fit at this time.</p><p>We appreciate your time and wish you all the best.</p>'
        }
    else:
        return {
            'subject': '',
            'body_text': 'Thank you for your time. We understand this may not be the right fit.',
            'body_html': ''
        }


def generate_contact_request_message(context: Dict[str, Any], channel: str) -> Dict[str, str]:
    """Generate contact request message"""
    if channel == 'email':
        return {
            'subject': 'Shipping address needed',
            'body_text': 'Hi, we confirmed the budget and are ready to send you a sample. Could you please share your shipping address so we can arrange delivery?',
            'body_html': '<p>Hi, we confirmed the budget and are ready to send you a sample.</p><p>Could you please share your shipping address so we can arrange delivery?</p>'
        }
    else:
        return {
            'subject': '',
            'body_text': 'Please share your shipping address for sample delivery.',
            'body_html': ''
        }


def generate_sample_invite_message(context: Dict[str, Any], channel: str) -> Dict[str, str]:
    """Generate sample invitation message"""
    tap_link = context.get('tap_link', 'https://tap-link.example.com/abc123')
    
    if channel == 'email':
        return {
            'subject': 'Sample request invitation',
            'body_text': f'Hi, please click the link below to request your product sample: {tap_link}',
            'body_html': f'<p>Hi, please click the link below to request your product sample:</p><a href="{tap_link}">Request Sample</a>'
        }
    else:
        return {
            'subject': '',
            'body_text': f'Please use this link to request your sample: {tap_link}',
            'body_html': ''
        }


def generate_brand_ping_message(context: Dict[str, Any], creator_id: str, channel: str) -> Dict[str, str]:
    """Generate brand notification message"""
    if channel == 'feishu':
        return {
            'subject': '',
            'body_text': f'Creator {creator_id} has successfully applied for the sample. Please prepare shipment.',
            'body_html': ''
        }
    else:
        return {
            'subject': 'Action Required: Sample shipment',
            'body_text': f'Creator {creator_id} has successfully applied for the sample. Please prepare shipment.',
            'body_html': f'<p>Creator {creator_id} has successfully applied for the sample. Please prepare shipment.</p>'
        }


def generate_shipment_notify_message(context: Dict[str, Any], tracking_no: str, channel: str) -> Dict[str, str]:
    """Generate shipment notification message"""
    carrier = context.get('carrier', 'UPS')
    
    if channel == 'email':
        return {
            'subject': 'Your sample has been shipped',
            'body_text': f'Hi, your product sample has been shipped via {carrier}. Tracking No: {tracking_no}. Estimated delivery: 3-7 business days.',
            'body_html': f'<p>Hi, your product sample has been shipped via {carrier}.</p><p>Tracking No: {tracking_no}<br/>Estimated delivery: 3-7 business days</p>'
        }
    else:
        return {
            'subject': '',
            'body_text': f'Sample shipped via {carrier}. Tracking: {tracking_no}',
            'body_html': ''
        }


def generate_sample_received_message(context: Dict[str, Any], channel: str) -> Dict[str, str]:
    """Generate sample received confirmation message"""
    if channel == 'email':
        return {
            'subject': 'Sample delivery confirmation',
            'body_text': 'Hi, our system shows your sample has been delivered. Have you received it? Please confirm receipt and let us know if you need anything.',
            'body_html': '<p>Hi, our system shows your sample has been delivered. Have you received it?</p><p>Please confirm receipt and let us know if you need anything.</p>'
        }
    else:
        return {
            'subject': '',
            'body_text': 'System shows sample delivered. Please confirm receipt.',
            'body_html': ''
        }


def generate_draft_reminder_d3_message(context: Dict[str, Any], channel: str) -> Dict[str, str]:
    """Generate 3-day draft reminder message"""
    if channel == 'email':
        return {
            'subject': 'Reminder: Please submit your draft',
            'body_text': "Hi, it's been 3 days since you received the sample. Please remember to submit your draft as soon as possible.",
            'body_html': "<p>Hi, it's been 3 days since you received the sample. Please remember to submit your draft as soon as possible.</p>"
        }
    else:
        return {
            'subject': '',
            'body_text': '3 days since sample delivery. Please submit your draft.',
            'body_html': ''
        }


def generate_draft_reminder_d7_message(context: Dict[str, Any], channel: str) -> Dict[str, str]:
    """Generate 7-day draft reminder message"""
    if channel == 'email':
        return {
            'subject': 'Urgent: Draft submission required',
            'body_text': 'Hi, it has been 7 days since you received the sample. Please submit your draft immediately. Failure to do so may affect future collaborations.',
            'body_html': '<p>Hi, it has been 7 days since you received the sample. Please submit your draft immediately.</p><p>Failure to do so may affect future collaborations.</p>'
        }
    else:
        return {
            'subject': '',
            'body_text': 'URGENT: 7 days since delivery. Submit draft immediately.',
            'body_html': ''
        }


def generate_draft_revision_message(context: Dict[str, Any], channel: str) -> Dict[str, str]:
    """Generate draft revision request message"""
    if channel == 'email':
        return {
            'subject': 'Draft revision required',
            'body_text': 'Hi, thank you for submitting your draft. We need some revisions to better align with our brand guidelines. Please see the feedback and resubmit.',
            'body_html': '<p>Hi, thank you for submitting your draft. We need some revisions to better align with our brand guidelines.</p><p>Please see the feedback and resubmit.</p>'
        }
    else:
        return {
            'subject': '',
            'body_text': 'Draft needs revisions. Please check feedback and resubmit.',
            'body_html': ''
        }


def generate_draft_accept_message(context: Dict[str, Any], channel: str) -> Dict[str, str]:
    """Generate draft acceptance message"""
    if channel == 'email':
        return {
            'subject': 'Draft approved - Ready to post',
            'body_text': 'Hi, your draft has been approved! You can now proceed with posting. Please follow the posting guidelines and send us the final links.',
            'body_html': '<p>Hi, your draft has been approved! You can now proceed with posting.</p><p>Please follow the posting guidelines and send us the final links.</p>'
        }
    else:
        return {
            'subject': '',
            'body_text': 'Draft approved! Ready to post. Follow guidelines and send final links.',
            'body_html': ''
        }


def generate_post_ready_message(context: Dict[str, Any], channel: str) -> Dict[str, str]:
    """Generate post ready message"""
    if channel == 'email':
        return {
            'subject': 'Ready to publish',
            'body_text': 'Hi, everything is ready for publishing. Please post according to the agreed schedule and send us the final video link and ads code.',
            'body_html': '<p>Hi, everything is ready for publishing.</p><p>Please post according to the agreed schedule and send us the final video link and ads code.</p>'
        }
    else:
        return {
            'subject': '',
            'body_text': 'Ready to publish. Post according to schedule and send final links.',
            'body_html': ''
        }


def generate_merchant_feedback_message(context: Dict[str, Any], creator_id: str, channel: str) -> Dict[str, str]:
    """Generate merchant feedback message"""
    if channel == 'feishu':
        return {
            'subject': '',
            'body_text': f'Hi, please check the draft from Creator {creator_id}',
            'body_html': ''
        }
    else:
        return {
            'subject': 'Draft review required',
            'body_text': f'Please review the draft from Creator {creator_id}',
            'body_html': f'<p>Please review the draft from Creator {creator_id}</p>'
        }


def generate_default_message(reason_code: str, reason_detail: str, channel: str) -> Dict[str, str]:
    """Generate default message"""
    if channel == 'email':
        return {
            'subject': 'Update on your collaboration',
            'body_text': f'Hi, we wanted to update you on your collaboration status. {reason_detail}',
            'body_html': f'<p>Hi, we wanted to update you on your collaboration status.</p><p>{reason_detail}</p>'
        }
    else:
        return {
            'subject': '',
            'body_text': f'Update: {reason_detail}',
            'body_html': ''
        }
