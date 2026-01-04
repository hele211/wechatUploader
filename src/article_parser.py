"""Article content parser and processor."""

import re
import yaml
import json
import time
from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional


class ArticleParserError(Exception):
    """Base exception for article parser errors."""
    pass


class ArticleParser:
    """Parse article files and extract content."""
    
    # Image reference patterns
    IMAGE_PATTERNS = [
        (r'!\[([^\]]*)\]\(([^)]+)\)', 'markdown'),  # ![alt](path)
        (r'\[image:([^\]]+)\]', 'simple'),  # [image:path]
        (r'\[cover:([^\]]+)\]', 'cover'),  # [cover:path]
    ]
    
    def __init__(self):
        """Initialize article parser."""
        pass
    
    def parse_article(self, article_path: Path) -> Tuple[Dict[str, Any], str, List[str]]:
        """
        Parse article file and extract metadata, content, and image references.
        
        Args:
            article_path: Path to article file
            
        Returns:
            Tuple of (metadata_dict, content_string, image_filenames_list)
            
        Raises:
            ArticleParserError: If parsing fails
        """
        if not article_path.exists():
            raise ArticleParserError(f"Article file not found: {article_path}")
        
        try:
            with open(article_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception as e:
            raise ArticleParserError(f"Error reading article file: {e}")
        
        # Extract frontmatter and content
        metadata, content_body = self._extract_frontmatter(content)
        
        # Extract image references
        image_refs = self._extract_image_references(content_body, metadata)
        
        return metadata, content_body, image_refs
    
    def _extract_frontmatter(self, content: str) -> Tuple[Dict[str, Any], str]:
        """
        Extract YAML frontmatter from content.
        
        Args:
            content: Full article content
            
        Returns:
            Tuple of (metadata_dict, content_body)
        """
        metadata = {}
        content_body = content
        
        # Check for YAML frontmatter (--- delimited)
        frontmatter_pattern = r'^---\s*\n(.*?)\n---\s*\n(.*)$'
        match = re.match(frontmatter_pattern, content, re.DOTALL)
        
        if match:
            frontmatter_str = match.group(1)
            content_body = match.group(2)
            
            try:
                metadata = yaml.safe_load(frontmatter_str) or {}
            except yaml.YAMLError as e:
                raise ArticleParserError(f"Invalid YAML frontmatter: {e}")
        
        return metadata, content_body
    
    def _extract_image_references(self, content: str, metadata: Dict[str, Any]) -> List[str]:
        """
        Extract image filenames from content and metadata.
        
        Args:
            content: Article content
            metadata: Article metadata (may contain cover_image)
            
        Returns:
            List of unique image filenames
        """
        image_refs = set()
        
        # Extract from metadata
        cover_image = metadata.get('cover_image')
        if cover_image:
            image_refs.add(cover_image)
        
        # Extract from content using patterns
        for pattern, pattern_type in self.IMAGE_PATTERNS:
            matches = re.finditer(pattern, content)
            for match in matches:
                if pattern_type == 'markdown':
                    # Group 2 is the path
                    path = match.group(2).strip()
                else:
                    # Group 1 is the path
                    path = match.group(1).strip()
                
                # Extract filename (remove any subdirectory path)
                filename = Path(path).name
                if filename:
                    image_refs.add(filename)
        
        return sorted(list(image_refs))
    
    def convert_to_html(self, content: str, image_map: Dict[str, Any]) -> str:
        """
        Convert markdown content to HTML, replacing image references and markdown syntax.
        
        Args:
            content: Markdown content
            image_map: Dictionary mapping image filenames to image info.
                      Can be:
                      - Dict with 'media_id' and 'url' keys (new format)
                      - String media_id (backward compatibility)
            
        Returns:
            HTML content string
        """
        html = content
        
        # Step 1: Replace image references with <img> tags (before other markdown processing)
        for pattern, pattern_type in self.IMAGE_PATTERNS:
            def replace_match(match):
                if pattern_type == 'markdown':
                    alt_text = match.group(1)
                    path = match.group(2).strip()
                else:
                    alt_text = ''
                    path = match.group(1).strip()
                
                filename = Path(path).name
                
                # #region agent log
                try:
                    import os
                    log_path = os.path.join(os.path.dirname(__file__), '..', '.cursor', 'debug.log')
                    log_path = os.path.abspath(log_path)
                    os.makedirs(os.path.dirname(log_path), exist_ok=True)
                    map_keys = list(image_map.keys())
                    with open(log_path, 'a', encoding='utf-8') as f:
                        f.write(json.dumps({'sessionId':'debug-session','runId':'run1','hypothesisId':'D','location':'article_parser.py:148','message':'Image lookup attempt','data':{'extracted_filename':filename,'image_map_keys':map_keys,'filename_in_map':filename in image_map},'timestamp':int(time.time()*1000)}, ensure_ascii=False)+'\n')
                except Exception as e:
                    # Logging failed, skip it
                    pass
                # #endregion
                
                image_info = image_map.get(filename)
                
                # Debug: if image_info not found, log what we're looking for
                if not image_info:
                    # Try to find with case-insensitive match
                    for key in image_map.keys():
                        if key.lower() == filename.lower():
                            image_info = image_map[key]
                            # #region agent log
                            try:
                                import os
                                log_path = os.path.join(os.path.dirname(__file__), '..', '.cursor', 'debug.log')
                                log_path = os.path.abspath(log_path)
                                with open(log_path, 'a', encoding='utf-8') as f:
                                    f.write(json.dumps({'sessionId':'debug-session','runId':'run1','hypothesisId':'D','location':'article_parser.py:157','message':'Case-insensitive match found','data':{'extracted_filename':filename,'matched_key':key},'timestamp':int(time.time()*1000)}, ensure_ascii=False)+'\n')
                            except Exception:
                                pass
                            # #endregion
                            break
                
                # #region agent log
                try:
                    import os
                    log_path = os.path.join(os.path.dirname(__file__), '..', '.cursor', 'debug.log')
                    log_path = os.path.abspath(log_path)
                    with open(log_path, 'a', encoding='utf-8') as f:
                        f.write(json.dumps({'sessionId':'debug-session','runId':'run1','hypothesisId':'D,E','location':'article_parser.py:159','message':'Image info lookup result','data':{'filename':filename,'found':image_info is not None,'has_url':(isinstance(image_info, dict) and image_info.get('url') is not None) if image_info else False,'url':image_info.get('url') if isinstance(image_info, dict) else None},'timestamp':int(time.time()*1000)}, ensure_ascii=False)+'\n')
                except Exception as e:
                    # Logging failed, skip it
                    pass
                # #endregion
                
                if image_info:
                    # Use both media_id and URL - cover images work with media_id, so include it for compatibility
                    if isinstance(image_info, dict):
                        img_media_id = image_info.get('media_id')
                        img_url = image_info.get('url')
                    else:
                        # Backward compatibility: string (could be URL or media_id)
                        img_media_id = image_info
                        img_url = None
                    
                    # Generate img tag
                    if img_media_id or img_url:
                        # Convert HTTP to HTTPS if needed
                        if img_url and img_url.startswith('http://'):
                            img_url = img_url.replace('http://', 'https://', 1)
                        
                        # Build img tag for WeChat
                        src = img_url or img_media_id
                        return f'<img src="{src}" alt="{alt_text}" style="max-width:100%;height:auto;display:block;margin:10px auto;" />'
                    return match.group(0)
                else:
                    # Keep original if image_info not found (shouldn't happen, but safe)
                    return match.group(0)
            
            html = re.sub(pattern, replace_match, html)
        
        # Step 2: Convert horizontal rules
        html = re.sub(r'^---+$', '<hr/>', html, flags=re.MULTILINE)
        
        # Step 3: Convert blockquotes (must be before paragraph processing)
        lines = html.split('\n')
        processed_lines = []
        in_blockquote = False
        
        for line in lines:
            stripped = line.strip()
            if stripped.startswith('> '):
                quote_text = stripped[2:].strip()
                if not in_blockquote:
                    processed_lines.append('<blockquote style="border-left: 4px solid #ddd;padding-left: 15px;margin: 15px 0;color: #666;">')
                    in_blockquote = True
                processed_lines.append(quote_text)
            else:
                if in_blockquote:
                    processed_lines.append('</blockquote>')
                    in_blockquote = False
                processed_lines.append(line)
        
        if in_blockquote:
            processed_lines.append('</blockquote>')
        
        html = '\n'.join(processed_lines)
        
        # Step 4: Convert headers (## -> h2, ### -> h3, etc.)
        html = re.sub(r'^#### (.*)$', r'<h4 style="font-size: 18px;font-weight: bold;margin: 20px 0 10px 0;">\1</h4>', html, flags=re.MULTILINE)
        html = re.sub(r'^### (.*)$', r'<h3 style="font-size: 20px;font-weight: bold;margin: 20px 0 10px 0;">\1</h3>', html, flags=re.MULTILINE)
        html = re.sub(r'^## (.*)$', r'<h2 style="font-size: 22px;font-weight: bold;margin: 25px 0 12px 0;">\1</h2>', html, flags=re.MULTILINE)
        html = re.sub(r'^# (.*)$', r'<h1 style="font-size: 24px;font-weight: bold;margin: 25px 0 12px 0;">\1</h1>', html, flags=re.MULTILINE)
        
        # Step 5: Protect ONLY <img> tags from markdown processing (simplified approach)
        # This prevents markdown italic processing from corrupting URLs with underscores
        # Use HTML comment format for placeholders to avoid markdown processing
        # IMPORTANT: Don't use underscores in placeholder as they get converted to <em>
        img_tags = {}
        img_counter = 0
        
        def replace_img(match):
            nonlocal img_counter
            # Use format without underscores to avoid italic conversion
            tag_id = f'<!--XXIMGPLACEHOLDER{img_counter}XX-->'
            img_counter += 1
            img_tags[tag_id] = match.group(0)
            return tag_id
        
        # Protect img tags from markdown processing
        html = re.sub(r'<img[^>]+/?>', replace_img, html, flags=re.IGNORECASE)
        
        # Step 6: Convert bold text (**text** and __text__)
        # Use non-greedy matching and avoid matching across newlines
        html = re.sub(r'\*\*([^*\n]+?)\*\*', r'<strong>\1</strong>', html)
        html = re.sub(r'__([^_\n]+?)__', r'<strong>\1</strong>', html)
        
        # Step 7: Convert italic text (*text* and _text_)
        # Now safe to process since HTML tags are protected
        html = re.sub(r'(?<!\*)\*([^*\n]+?)\*(?!\*)', r'<em>\1</em>', html)
        html = re.sub(r'(?<!_)_([^_\n]+?)_(?!_)', r'<em>\1</em>', html)
        
        # Step 8: Restore protected img tags
        for tag_id, img_html in reversed(list(img_tags.items())):
            html = html.replace(tag_id, img_html)
        
        # Step 9: Convert numbered lists
        html = self._process_list(html, r'^(\d+)\.\s+(.*)$', 'ol', is_ordered=True)
        
        # Step 10: Convert unordered lists
        html = self._process_list(html, r'^[\*\-\+]\s+(.*)$', 'ul', is_ordered=False)
        
        # Step 11: Convert remaining line breaks to paragraphs
        # Process line by line to avoid wrapping HTML tags
        lines = html.split('\n')
        html_paragraphs = []
        current_para = []
        
        for line in lines:
            stripped = line.strip()
            
            # Skip empty lines
            if not stripped:
                # If we have accumulated paragraph content, wrap it
                if current_para:
                    para_text = ' '.join(current_para)
                    # Convert line breaks to <br> if needed
                    para_text = para_text.replace('\n', '<br/>')
                    html_paragraphs.append(f'<p style="margin: 12px 0;line-height: 1.8;">{para_text}</p>')
                    current_para = []
                continue
            
            # Check if this line is already an HTML tag
            if (stripped.startswith('<') and stripped.endswith('>')) or \
               re.match(r'^<(h[1-6]|p|ul|ol|li|blockquote|div|hr|img)', stripped, re.IGNORECASE):
                # Save any accumulated paragraph first
                if current_para:
                    para_text = ' '.join(current_para)
                    para_text = para_text.replace('\n', '<br/>')
                    html_paragraphs.append(f'<p style="margin: 12px 0;line-height: 1.8;">{para_text}</p>')
                    current_para = []
                # Add the HTML tag as-is
                html_paragraphs.append(stripped)
            else:
                # Accumulate text for paragraph
                current_para.append(stripped)
        
        # Handle any remaining paragraph content
        if current_para:
            para_text = ' '.join(current_para)
            para_text = para_text.replace('\n', '<br/>')
            html_paragraphs.append(f'<p style="margin: 12px 0;line-height: 1.8;">{para_text}</p>')
        
        html = '\n'.join(html_paragraphs)
        
        return html
    
    def _process_list(self, html: str, pattern: str, list_tag: str, is_ordered: bool = False) -> str:
        """Process ordered or unordered lists."""
        lines = html.split('\n')
        processed_lines = []
        in_list = False
        current_item = None
        
        i = 0
        while i < len(lines):
            line = lines[i]
            stripped = line.strip()
            match = re.match(pattern, stripped)
            
            if match:
                # Save previous item if not empty
                if current_item and current_item.strip():
                    processed_lines.append(f'<li style="margin: 8px 0;line-height: 1.6;">{current_item}</li>')
                
                if not in_list:
                    processed_lines.append(f'<{list_tag} style="margin: 15px 0;padding-left: 30px;">')
                    in_list = True
                
                current_item = match.group(2) if is_ordered else match.group(1)
                
                # Look ahead for continuation lines
                i += 1
                while i < len(lines):
                    next_line = lines[i]
                    next_stripped = next_line.strip()
                    
                    if not next_stripped or \
                       re.match(pattern, next_stripped) or \
                       (next_stripped.startswith('<!--') and 'IMGPLACEHOLDER' in next_stripped):
                        break
                    
                    if next_line.startswith('   ') or next_line.startswith('\t'):
                        if current_item:
                            current_item += ' ' + next_stripped
                        i += 1
                        continue
                    break
                continue
            else:
                # Save current item if not empty
                if current_item and in_list and current_item.strip():
                    processed_lines.append(f'<li style="margin: 8px 0;line-height: 1.6;">{current_item}</li>')
                    current_item = None
                
                if in_list and stripped and not re.match(pattern, stripped):
                    processed_lines.append(f'</{list_tag}>')
                    in_list = False
                
                processed_lines.append(line)
                i += 1
        
        # Save final item
        if current_item and in_list and current_item.strip():
            processed_lines.append(f'<li style="margin: 8px 0;line-height: 1.6;">{current_item}</li>')
        if in_list:
            processed_lines.append(f'</{list_tag}>')
        
        return '\n'.join(processed_lines)
    
    def get_content_sections(self, content: str, template: Dict[str, Any]) -> Dict[str, str]:
        """
        Extract content sections based on template requirements.
        
        For now, this is a simple implementation. Can be extended to parse
        section markers from content.
        
        Args:
            content: Article content
            template: Template definition
            
        Returns:
            Dictionary of section_name -> section_content
        """
        # Simple implementation: all content goes to 'body'
        # Can be enhanced to parse section markers like ## Introduction, ## Body, etc.
        sections = {
            'body': content,
            'introduction': '',
            'conclusion': ''
        }
        
        # Try to detect sections from markdown-style headers
        section_pattern = r'^##\s+([^\n]+)\n(.*?)(?=^##|$)'
        matches = list(re.finditer(section_pattern, content, re.MULTILINE | re.DOTALL))
        
        if matches:
            sections = {'body': ''}
            for match in matches:
                section_name = match.group(1).strip().lower()
                section_content = match.group(2).strip()
                
                # Map common section names
                if 'intro' in section_name or '开头' in section_name:
                    sections['introduction'] = section_content
                elif 'conclusion' in section_name or '总结' in section_name or '结尾' in section_name:
                    sections['conclusion'] = section_content
                else:
                    sections[section_name] = section_content
            
            # If no explicit body, use all content
            if 'body' not in sections or not sections['body']:
                sections['body'] = content
        
        return sections

