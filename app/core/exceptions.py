"""
Custom exceptions for the conversation agent
"""


class ConversationAgentException(Exception):
    """Base exception for conversation agent"""
    pass


class ValidationError(ConversationAgentException):
    """Raised when input validation fails"""
    pass


class UnsupportedStatusError(ConversationAgentException):
    """Raised when an unsupported status is encountered"""
    pass


class GenerationError(ConversationAgentException):
    """Raised when content generation fails"""
    pass


class ContentSafetyError(ConversationAgentException):
    """Raised when content safety checks fail"""
    pass


class TemplateError(ConversationAgentException):
    """Raised when template processing fails"""
    pass


class LLMError(ConversationAgentException):
    """Raised when LLM operations fail"""
    pass


class HumanReviewRequiredError(ConversationAgentException):
    """Raised when human review is required"""
    pass


class TAPError(ConversationAgentException):
    """Raised when TAP operations fail"""
    pass


class ShippingError(ConversationAgentException):
    """Raised when shipping status operations fail"""
    pass


class AdsCodeError(ConversationAgentException):
    """Raised when ads code operations fail"""
    pass
