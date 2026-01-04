"""Template management for article formats."""

import yaml
from pathlib import Path
from typing import Dict, Any, Optional, List
from jinja2 import Template, Environment, BaseLoader


class TemplateError(Exception):
    """Base exception for template errors."""
    pass


class TemplateManager:
    """Manage article templates."""
    
    def __init__(self, templates_dir: str = "templates"):
        """
        Initialize template manager.
        
        Args:
            templates_dir: Directory containing template YAML files
        """
        self.templates_dir = Path(templates_dir)
        self.templates: Dict[str, Dict[str, Any]] = {}
        self._load_templates()
    
    def _load_templates(self) -> None:
        """Load all template YAML files from templates directory."""
        if not self.templates_dir.exists():
            return
        
        for template_file in self.templates_dir.glob("*.yaml"):
            try:
                with open(template_file, 'r', encoding='utf-8') as f:
                    template_data = yaml.safe_load(f)
                    if template_data and 'name' in template_data:
                        self.templates[template_data['name']] = template_data
            except Exception as e:
                print(f"Warning: Failed to load template {template_file}: {e}")
    
    def get_template(self, template_name: str) -> Dict[str, Any]:
        """
        Get template definition by name.
        
        Args:
            template_name: Name of the template
            
        Returns:
            Template definition dictionary
            
        Raises:
            TemplateError: If template not found
        """
        if template_name not in self.templates:
            raise TemplateError(
                f"Template '{template_name}' not found. "
                f"Available templates: {', '.join(self.templates.keys())}"
            )
        return self.templates[template_name]
    
    def list_templates(self) -> List[Dict[str, str]]:
        """
        List all available templates.
        
        Returns:
            List of template info dictionaries with name, display_name, and description
        """
        result = []
        for name, template_data in self.templates.items():
            result.append({
                'name': name,
                'display_name': template_data.get('display_name', name),
                'description': template_data.get('description', '')
            })
        return result
    
    def validate_article(self, template_name: str, metadata: Dict[str, Any], 
                        content_sections: Dict[str, str], images: List[str]) -> List[str]:
        """
        Validate article against template requirements.
        
        Args:
            template_name: Name of the template
            metadata: Article metadata dictionary
            content_sections: Dictionary of content sections
            images: List of image filenames referenced in article
            
        Returns:
            List of validation error messages (empty if valid)
        """
        errors = []
        template = self.get_template(template_name)
        
        # Validate required metadata fields
        required_metadata = template.get('metadata', {}).get('required', [])
        for field in required_metadata:
            if field not in metadata or not metadata[field]:
                errors.append(f"Missing required metadata field: {field}")
        
        # Validate required sections
        required_sections = template.get('sections', {}).get('required', [])
        for section in required_sections:
            if section not in content_sections or not content_sections[section]:
                errors.append(f"Missing required section: {section}")
        
        # Validate image requirements
        image_config = template.get('images', {})
        cover_required = image_config.get('cover_required', False)
        max_count = image_config.get('max_count', 0)
        
        if cover_required:
            cover_image = metadata.get('cover_image')
            if not cover_image:
                errors.append("Cover image is required for this template")
        
        if max_count > 0 and len(images) > max_count:
            errors.append(f"Too many images: {len(images)} (max {max_count})")
        
        return errors
    
    def render_html(self, template_name: str, metadata: Dict[str, Any], 
                   content: str) -> str:
        """
        Render HTML using template.
        
        Args:
            template_name: Name of the template
            metadata: Article metadata dictionary
            content: Article content (HTML)
            
        Returns:
            Rendered HTML string
        """
        template = self.get_template(template_name)
        html_template_str = template.get('html_template', '{{content}}')
        
        # Create Jinja2 template with autoescape disabled to preserve Chinese characters
        env = Environment(autoescape=False)
        jinja_template = env.from_string(html_template_str)
        
        # Prepare context - ensure all strings are properly encoded
        context = {
            'content': content,
            **metadata
        }
        
        # Render - Jinja2 should preserve UTF-8 by default
        rendered = jinja_template.render(**context)
        
        # Ensure UTF-8 encoding is preserved (should already be fine, but double-check)
        if isinstance(rendered, bytes):
            rendered = rendered.decode('utf-8')
        
        return rendered
    
    def get_default_template_name(self) -> Optional[str]:
        """
        Get default template name from config or first available template.
        
        Returns:
            Default template name or None
        """
        if self.templates:
            # Try to find 'standard' template first
            if 'standard' in self.templates:
                return 'standard'
            # Otherwise return first template
            return list(self.templates.keys())[0]
        return None

