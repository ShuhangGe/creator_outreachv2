"""
Content analysis node
"""
import re
from typing import Dict, Any, Optional, List
from app.core.schemas import ErrorCodes
from app.core.config import settings
from app.langgraph.state import AgentState, update_state_with_error


def content_analysis_node(state: AgentState) -> AgentState:
    """
    Analyze text content for intent, pricing, and safety
    """
    try:
        context = state.get('context', {})
        text_content = context.get('text_content', '')
        
        # Initialize analysis results
        analysis_results = {}
        
        # Analyze intent if text content exists
        if text_content:
            intent_analysis = analyze_intent(text_content)
            analysis_results['intent'] = intent_analysis
            
            # Extract pricing information
            pricing_info = extract_pricing(text_content)
            if pricing_info:
                analysis_results['pricing'] = pricing_info
            
            # Extract other structured information
            structured_info = extract_structured_info(text_content)
            analysis_results.update(structured_info)
        
        # Perform safety checks
        safety_check = perform_safety_check(text_content, context)
        if not safety_check['is_safe']:
            return update_state_with_error(
                state, ErrorCodes.HUMAN_REVIEW_REQUIRED, safety_check['reason']
            )
        
        # Store analysis results
        state['context']['analysis'] = analysis_results
        state['next_node'] = 'decision'
        
        return state
        
    except Exception as e:
        return update_state_with_error(
            state, ErrorCodes.INTERNAL_ERROR, f"Content analysis failed: {str(e)}"
        )


def analyze_intent(text: str) -> Dict[str, Any]:
    """
    Analyze the intent of the text content
    """
    text_lower = text.lower()
    
    # Define intent patterns
    intent_patterns = {
        'accept': [
            r'\b(yes|ok|okay|agree|accept|sounds good|let\'s do it)\b',
            r'\b(i\'m interested|that works|perfect)\b'
        ],
        'decline': [
            r'\b(no|not interested|decline|reject|pass)\b',
            r'\b(can\'t do|won\'t work|not possible)\b'
        ],
        'negotiate': [
            r'\b(but|however|what about|counter|instead)\b',
            r'\b(can we|would you consider|how about)\b'
        ],
        'question': [
            r'\?',
            r'\b(what|when|where|how|why|which)\b'
        ],
        'pricing': [
            r'\$\d+|\d+\s*(usd|dollars|euro|pounds)',
            r'\b(rate|price|cost|fee|budget)\b'
        ]
    }
    
    intent_scores = {}
    for intent, patterns in intent_patterns.items():
        score = 0
        for pattern in patterns:
            matches = len(re.findall(pattern, text_lower))
            score += matches
        intent_scores[intent] = score
    
    # Determine primary intent
    primary_intent = max(intent_scores.keys(), key=lambda k: intent_scores[k]) if any(intent_scores.values()) else 'unclear'
    
    return {
        'primary_intent': primary_intent,
        'scores': intent_scores,
        'confidence': max(intent_scores.values()) if intent_scores.values() else 0
    }


def extract_pricing(text: str) -> Optional[Dict[str, Any]]:
    """
    Extract pricing information from text
    """
    # Price patterns
    price_patterns = [
        r'\$(\d+(?:,\d{3})*(?:\.\d{2})?)',  # $100, $1,000, $1,000.00
        r'(\d+(?:,\d{3})*(?:\.\d{2})?)\s*(?:usd|dollars|USD)',  # 100 USD, 1000 dollars
        r'(\d+(?:,\d{3})*(?:\.\d{2})?)\s*(?:euro|EUR|eur)',  # 100 euro
        r'(\d+(?:,\d{3})*(?:\.\d{2})?)\s*(?:pounds|GBP|gbp)'  # 100 pounds
    ]
    
    for pattern in price_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        if matches:
            # Take the first match
            price_str = matches[0]
            try:
                # Remove commas and convert to float
                price = float(price_str.replace(',', ''))
                
                # Determine currency
                currency = 'USD'  # Default
                if 'euro' in text.lower() or 'eur' in text.lower():
                    currency = 'EUR'
                elif 'pounds' in text.lower() or 'gbp' in text.lower():
                    currency = 'GBP'
                
                return {
                    'quote_price': price,
                    'currency': currency,
                    'raw_text': price_str
                }
            except ValueError:
                continue
    
    return None


def extract_structured_info(text: str) -> Dict[str, Any]:
    """
    Extract other structured information from text
    """
    info = {}
    
    # Extract tracking numbers
    tracking_patterns = [
        r'\b[A-Z0-9]{10,}\b',  # Generic tracking number
        r'\b1Z[A-Z0-9]{16}\b',  # UPS tracking
        r'\b\d{12}\b',  # FedEx tracking
        r'\b\d{20,22}\b'  # USPS tracking
    ]
    
    for pattern in tracking_patterns:
        matches = re.findall(pattern, text)
        if matches:
            info['tracking_numbers'] = matches
            break
    
    # Extract URLs
    url_pattern = r'https?://[^\s<>"{}|\\^`\[\]]+'
    urls = re.findall(url_pattern, text)
    if urls:
        info['urls'] = urls
    
    # Extract email addresses
    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    emails = re.findall(email_pattern, text)
    if emails:
        info['emails'] = emails
    
    return info


def perform_safety_check(text: str, context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Perform content safety checks
    """
    if not settings.enable_content_safety:
        return {'is_safe': True, 'reason': None}
    
    text_lower = text.lower()
    
    # Check sensitive words
    for word in settings.sensitive_words:
        if word in text_lower:
            return {
                'is_safe': False,
                'reason': f'Contains sensitive word: {word}'
            }
    
    # Check legal terms
    for term in settings.legal_terms:
        if term in text_lower:
            return {
                'is_safe': False,
                'reason': f'Contains legal sensitive term: {term}'
            }
    
    # Check pricing thresholds
    pricing_info = context.get('analysis', {}).get('pricing')
    budget_max = context.get('budget_max')
    
    if pricing_info and budget_max:
        quote_price = pricing_info.get('quote_price', 0)
        threshold = budget_max * (1 + settings.budget_threshold_percent / 100)
        
        if quote_price > threshold:
            return {
                'is_safe': False,
                'reason': f'Price {quote_price} exceeds budget threshold {threshold}'
            }
    
    # Check conversation length
    history_count = context.get('history_count', 0)
    if history_count > settings.max_negotiation_rounds:
        return {
            'is_safe': False,
            'reason': f'Conversation too long: {history_count} rounds'
        }
    
    return {'is_safe': True, 'reason': None}
