"""
Configuration management
"""
import os
from typing import Dict, Any, List
from pathlib import Path


class Settings:
    """Application settings"""
    
    def __init__(self):
        # LLM Configuration
        self.llm_model_path = os.getenv("LLM_MODEL_PATH", "qwen2-7b")
        self.llm_temperature = float(os.getenv("LLM_TEMPERATURE", "0.7"))
        self.llm_max_tokens = int(os.getenv("LLM_MAX_TOKENS", "1000"))
        self.llm_device = os.getenv("LLM_DEVICE", "cpu")
        
        # Business Configuration
        self.max_negotiation_rounds = int(os.getenv("MAX_NEGOTIATION_ROUNDS", "5"))
        self.budget_threshold_percent = float(os.getenv("BUDGET_THRESHOLD_PERCENT", "40.0"))
        self.draft_deadline_days = int(os.getenv("DRAFT_DEADLINE_DAYS", "7"))
        self.draft_reminder_d3_days = int(os.getenv("DRAFT_REMINDER_D3_DAYS", "3"))
        
        # Safety Configuration
        self.sensitive_words_file = os.getenv("SENSITIVE_WORDS_FILE", "sensitive_words.txt")
        self.legal_terms_file = os.getenv("LEGAL_TERMS_FILE", "legal_terms.txt")
        self.enable_content_safety = os.getenv("ENABLE_CONTENT_SAFETY", "true").lower() == "true"
        
        # Schema Configuration
        self.schema_dir = os.getenv("SCHEMA_DIR", "schemas")
        
        # Template Configuration
        self.template_dir = os.getenv("TEMPLATE_DIR", "templates")
        
        # API Configuration
        self.api_host = os.getenv("API_HOST", "0.0.0.0")
        self.api_port = int(os.getenv("API_PORT", "8000"))
        self.debug = os.getenv("DEBUG", "false").lower() == "true"
        
        # Load sensitive words and legal terms
        self._load_safety_files()
    
    def _load_safety_files(self):
        """Load sensitive words and legal terms from files"""
        self.sensitive_words: List[str] = []
        self.legal_terms: List[str] = []
        
        # Load sensitive words
        sensitive_words_path = Path(self.sensitive_words_file)
        if sensitive_words_path.exists():
            with open(sensitive_words_path, 'r', encoding='utf-8') as f:
                self.sensitive_words = [line.strip().lower() for line in f if line.strip()]
        
        # Load legal terms
        legal_terms_path = Path(self.legal_terms_file)
        if legal_terms_path.exists():
            with open(legal_terms_path, 'r', encoding='utf-8') as f:
                self.legal_terms = [line.strip().lower() for line in f if line.strip()]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert settings to dictionary"""
        return {k: v for k, v in self.__dict__.items() if not k.startswith('_')}
    
    def get_template_path(self, template_name: str) -> Path:
        """Get full path to template file"""
        return Path(self.template_dir) / template_name
    
    def get_schema_path(self, schema_name: str) -> Path:
        """Get full path to schema file"""
        return Path(self.schema_dir) / schema_name


# Global settings instance
settings = Settings()


# Provider mappings
PROVIDER_MAPPINGS = {
    "email": "zoho_campaigns",
    "feishu": "feishu_im", 
    "whatsapp": "whatsapp_cloud"
}


# Template mappings for different reason codes
TEMPLATE_MAPPINGS = {
    "ASK_QUOTE": {
        "email": "email_ask_quote.html",
        "feishu": "feishu_ask_quote.md",
        "whatsapp": "whatsapp_ask_quote.txt"
    },
    "NEGOTIATION_ACCEPT": {
        "email": "email_negotiation_accept.html",
        "feishu": "feishu_negotiation_accept.md",
        "whatsapp": "whatsapp_negotiation_accept.txt"
    },
    "COUNTER_OFFER": {
        "email": "email_counter_offer.html",
        "feishu": "feishu_counter_offer.md",
        "whatsapp": "whatsapp_counter_offer.txt"
    },
    "CONTACT_REQUEST": {
        "email": "email_contact_request.html",
        "feishu": "feishu_contact_request.md",
        "whatsapp": "whatsapp_contact_request.txt"
    },
    "SAMPLE_INVITE": {
        "email": "email_sample_invite.html",
        "feishu": "feishu_sample_invite.md",
        "whatsapp": "whatsapp_sample_invite.txt"
    },
    "BRAND_PING": {
        "email": "email_brand_ping.html",
        "feishu": "feishu_brand_ping.md",
        "whatsapp": "whatsapp_brand_ping.txt"
    },
    "SHIPMENT_NOTIFY_CREATOR": {
        "email": "email_shipment_notify.html",
        "feishu": "feishu_shipment_notify.md",
        "whatsapp": "whatsapp_shipment_notify.txt"
    },
    "DRAFT_REVISION": {
        "email": "email_draft_revision.html",
        "feishu": "feishu_draft_revision.md",
        "whatsapp": "whatsapp_draft_revision.txt"
    },
    "DRAFT_ACCEPT": {
        "email": "email_draft_accept.html",
        "feishu": "feishu_draft_accept.md",
        "whatsapp": "whatsapp_draft_accept.txt"
    },
    "POST_READY": {
        "email": "email_post_ready.html",
        "feishu": "feishu_post_ready.md",
        "whatsapp": "whatsapp_post_ready.txt"
    },
    "SAMPLE_RECEIVED": {
        "email": "email_sample_received.html",
        "feishu": "feishu_sample_received.md",
        "whatsapp": "whatsapp_sample_received.txt"
    },
    "DRAFT_REMINDER_D3": {
        "email": "email_draft_reminder_d3.html",
        "feishu": "feishu_draft_reminder_d3.md",
        "whatsapp": "whatsapp_draft_reminder_d3.txt"
    },
    "DRAFT_REMINDER_D7": {
        "email": "email_draft_reminder_d7.html",
        "feishu": "feishu_draft_reminder_d7.md",
        "whatsapp": "whatsapp_draft_reminder_d7.txt"
    },
    "MERCHANT_FEEDBACK": {
        "email": "email_merchant_feedback.html",
        "feishu": "feishu_merchant_feedback.md",
        "whatsapp": "whatsapp_merchant_feedback.txt"
    }
}
