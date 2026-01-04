"""Analyze existing HTML templates and generate YAML template definitions."""

import re
import yaml
from pathlib import Path
from typing import Dict, Any, Optional
from html.parser import HTMLParser
from html import unescape


class HTMLTemplateParser(HTMLParser):
    """Parse HTML to extract structure and patterns."""
    
    def __init__(self):
        super().__init__()
        self.structure = []
        self.classes = set()
        self.ids = set()
        self.metadata_fields = set()
        self.image_tags = []
    
    def handle_starttag(self, tag, attrs):
        """Process HTML start tags."""
        attrs_dict = dict(attrs)
        
        # Collect classes
        if 'class' in attrs_dict:
            classes = attrs_dict['class'].split()
            self.classes.update(classes)
        
        # Collect IDs
        if 'id' in attrs_dict:
            self.ids.add(attrs_dict['id'])
        
        # Track image tags
        if tag == 'img':
            self.image_tags.append(attrs_dict)
        
        # Track structure
        self.structure.append({
            'tag': tag,
            'attrs': attrs_dict
        })
    
    def handle_data(self, data):
        """Process text data to find metadata fields."""
        # Look for common metadata patterns (Jinja2 style)
        jinja_pattern = r'\{\{([^}]+)\}\}'
        matches = re.findall(jinja_pattern, data)
        for match in matches:
            field = match.strip()
            # Remove filters like |default, |upper, etc.
            field = re.sub(r'\s*\|\s*\w+.*$', '', field)
            if field:
                self.metadata_fields.add(field)


class TemplateAnalyzer:
    """Analyze HTML templates and generate YAML definitions."""
    
    def __init__(self):
        """Initialize template analyzer."""
        pass
    
    def analyze_html_template(self, html_path: Path) -> Dict[str, Any]:
        """
        Analyze HTML template file and extract structure.
        
        Args:
            html_path: Path to HTML template file
            
        Returns:
            Template definition dictionary
        """
        if not html_path.exists():
            raise ValueError(f"HTML file not found: {html_path}")
        
        try:
            with open(html_path, 'r', encoding='utf-8') as f:
                html_content = f.read()
        except Exception as e:
            raise ValueError(f"Error reading HTML file: {e}")
        
        # Parse HTML
        parser = HTMLTemplateParser()
        parser.feed(html_content)
        
        # Extract template information
        template_name = html_path.stem
        
        # Build template definition
        template_def = {
            'name': template_name,
            'display_name': template_name.replace('_', ' ').title(),
            'description': f"Template extracted from {html_path.name}",
            'metadata': {
                'required': [],
                'optional': list(parser.metadata_fields)
            },
            'sections': {
                'required': ['body'],
                'optional': []
            },
            'images': {
                'cover_required': False,
                'inline_allowed': True,
                'max_count': 20
            },
            'html_template': html_content
        }
        
        # Try to identify required fields from common patterns
        common_required = {'title', 'author', 'content'}
        template_def['metadata']['required'] = [
            field for field in common_required 
            if field in parser.metadata_fields
        ]
        
        # Remove required from optional
        template_def['metadata']['optional'] = [
            field for field in template_def['metadata']['optional']
            if field not in template_def['metadata']['required']
        ]
        
        return template_def
    
    def generate_yaml(self, template_def: Dict[str, Any], output_path: Path) -> None:
        """
        Generate YAML template file from template definition.
        
        Args:
            template_def: Template definition dictionary
            output_path: Path to output YAML file
        """
        # Ensure output directory exists
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Write YAML file
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                yaml.dump(template_def, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
        except Exception as e:
            raise ValueError(f"Error writing YAML file: {e}")


def main():
    """CLI entry point for template analyzer."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Analyze HTML template and generate YAML definition')
    parser.add_argument('html_file', type=str, help='Path to HTML template file')
    parser.add_argument('--output', '-o', type=str, required=True, help='Output YAML file path')
    parser.add_argument('--name', '-n', type=str, help='Template name (default: filename without extension)')
    
    args = parser.parse_args()
    
    html_path = Path(args.html_file)
    output_path = Path(args.output)
    
    try:
        analyzer = TemplateAnalyzer()
        template_def = analyzer.analyze_html_template(html_path)
        
        if args.name:
            template_def['name'] = args.name
        
        analyzer.generate_yaml(template_def, output_path)
        print(f"Template definition generated: {output_path}")
        print(f"Template name: {template_def['name']}")
        print(f"Metadata fields found: {len(template_def['metadata']['optional']) + len(template_def['metadata']['required'])}")
    
    except Exception as e:
        print(f"Error: {e}")
        exit(1)


if __name__ == '__main__':
    main()

