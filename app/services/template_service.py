"""
Template service for message templates
"""
from typing import Dict, Any, Optional
from pathlib import Path
from jinja2 import Environment, FileSystemLoader, Template
from app.core.config import settings, TEMPLATE_MAPPINGS
from app.core.exceptions import TemplateError


class TemplateService:
    """Service for managing message templates"""
    
    def __init__(self):
        self.template_dir = Path(settings.template_dir)
        self.jinja_env = Environment(
            loader=FileSystemLoader(str(self.template_dir)),
            autoescape=True
        )
        self._ensure_template_dir()
        self._create_default_templates()
    
    def _ensure_template_dir(self):
        """Ensure template directory exists"""
        self.template_dir.mkdir(parents=True, exist_ok=True)
    
    def _create_default_templates(self):
        """Create default templates if they don't exist"""
        # This would create default template files
        # For now, we'll just ensure the directory exists
        pass
    
    def get_template(self, reason_code: str, channel: str) -> Optional[str]:
        """
        Get template name for reason code and channel
        """
        try:
            template_mapping = TEMPLATE_MAPPINGS.get(reason_code, {})
            template_name = template_mapping.get(channel)
            
            if not template_name:
                # Use default template
                template_name = f"default_{channel}.html"
            
            return template_name
            
        except Exception as e:
            raise TemplateError(f"Failed to get template: {str(e)}")
    
    def render_template(
        self, 
        template_name: str, 
        context: Dict[str, Any]
    ) -> Dict[str, str]:
        """
        Render template with context
        """
        try:
            # Try to load template file
            template_path = self.template_dir / template_name
            
            if template_path.exists():
                template = self.jinja_env.get_template(template_name)
                rendered = template.render(**context)
                
                # For HTML templates, extract subject and body
                if template_name.endswith('.html'):
                    return self._parse_html_template(rendered)
                else:
                    return {
                        'subject': context.get('subject', 'Update'),
                        'body_text': rendered,
                        'body_html': rendered
                    }
            else:
                # Use inline template generation
                return self._generate_inline_template(template_name, context)
                
        except Exception as e:
            raise TemplateError(f"Failed to render template {template_name}: {str(e)}")
    
    def _parse_html_template(self, html_content: str) -> Dict[str, str]:
        """
        Parse HTML template to extract subject and body
        """
        # Simple parsing - in reality, you might use BeautifulSoup
        import re
        
        # Extract subject from title tag
        subject_match = re.search(r'<title>(.*?)</title>', html_content, re.IGNORECASE | re.DOTALL)
        subject = subject_match.group(1).strip() if subject_match else 'Update'
        
        # Extract body content
        body_match = re.search(r'<body[^>]*>(.*?)</body>', html_content, re.IGNORECASE | re.DOTALL)
        body_html = body_match.group(1).strip() if body_match else html_content
        
        # Convert HTML to text (simple version)
        body_text = re.sub(r'<[^>]+>', '', body_html)
        body_text = re.sub(r'\s+', ' ', body_text).strip()
        
        return {
            'subject': subject,
            'body_text': body_text,
            'body_html': body_html
        }
    
    def _generate_inline_template(
        self, 
        template_name: str, 
        context: Dict[str, Any]
    ) -> Dict[str, str]:
        """
        Generate template content inline when template file doesn't exist
        """
        # Extract channel from template name
        channel = 'email'
        if 'feishu' in template_name:
            channel = 'feishu'
        elif 'whatsapp' in template_name:
            channel = 'whatsapp'
        
        # Generate based on context and channel
        reason_code = context.get('reason_code', 'UPDATE')
        creator_id = context.get('creator_id', 'Creator')
        campaign_id = context.get('campaign_id', 'Campaign')
        
        if channel == 'email':
            return {
                'subject': f'Update on {reason_code}',
                'body_text': f'Hi, this is an update regarding {reason_code} for {creator_id}.',
                'body_html': f'<p>Hi, this is an update regarding <b>{reason_code}</b> for {creator_id}.</p>'
            }
        elif channel == 'feishu':
            return {
                'subject': '',
                'body_text': f'Update: {reason_code} for {creator_id}',
                'body_html': ''
            }
        else:  # whatsapp
            return {
                'subject': '',
                'body_text': f'Update: {reason_code}',
                'body_html': ''
            }
    
    def create_template(
        self, 
        template_name: str, 
        content: str
    ) -> bool:
        """
        Create a new template file
        """
        try:
            template_path = self.template_dir / template_name
            template_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(template_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            return True
            
        except Exception as e:
            raise TemplateError(f"Failed to create template {template_name}: {str(e)}")
    
    def list_templates(self) -> Dict[str, list]:
        """
        List available templates by channel
        """
        try:
            templates = {
                'email': [],
                'feishu': [],
                'whatsapp': []
            }
            
            if self.template_dir.exists():
                for template_file in self.template_dir.glob('*'):
                    if template_file.is_file():
                        name = template_file.name
                        if 'email' in name or name.endswith('.html'):
                            templates['email'].append(name)
                        elif 'feishu' in name:
                            templates['feishu'].append(name)
                        elif 'whatsapp' in name:
                            templates['whatsapp'].append(name)
            
            return templates
            
        except Exception as e:
            raise TemplateError(f"Failed to list templates: {str(e)}")
    
    def validate_template(self, template_name: str) -> Dict[str, Any]:
        """
        Validate template syntax
        """
        try:
            template_path = self.template_dir / template_name
            
            if not template_path.exists():
                return {
                    'valid': False,
                    'error': f'Template file {template_name} does not exist'
                }
            
            # Try to load and parse template
            template = self.jinja_env.get_template(template_name)
            
            # Try rendering with dummy context
            dummy_context = {
                'creator_id': 'test_creator',
                'campaign_id': 'test_campaign',
                'reason_code': 'TEST',
                'subject': 'Test Subject'
            }
            
            rendered = template.render(**dummy_context)
            
            return {
                'valid': True,
                'preview': rendered[:200] + '...' if len(rendered) > 200 else rendered
            }
            
        except Exception as e:
            return {
                'valid': False,
                'error': str(e)
            }
