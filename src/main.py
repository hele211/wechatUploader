"""Main CLI interface for WeChat article publisher."""

import sys
import json
import time
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import click
from typing import Optional

from src.config import Config
from src.wechat_api import WeChatAPI, WeChatAPIError
from src.template_manager import TemplateManager, TemplateError
from src.article_parser import ArticleParser, ArticleParserError


def determine_images_folder(article_path: Path, images_path: Optional[str]) -> Path:
    """
    Determine images folder path.
    
    Args:
        article_path: Path to article file
        images_path: Explicit images path from CLI (if provided)
        
    Returns:
        Path to images folder
    """
    if images_path:
        return Path(images_path)
    
    # Auto-detect: look for folder named after article in same directory
    article_name = article_path.stem  # filename without extension
    article_dir = article_path.parent
    auto_folder = article_dir / article_name
    
    if auto_folder.exists() and auto_folder.is_dir():
        return auto_folder
    
    # Fallback: use article directory itself
    return article_dir / "images"


def find_image_file(images_folder: Path, filename: str) -> Optional[Path]:
    """
    Find image file in images folder.
    
    Args:
        images_folder: Images folder path
        filename: Image filename to find
        
    Returns:
        Path to image file if found, None otherwise
    """
    # Try direct path
    image_path = images_folder / filename
    if image_path.exists():
        return image_path
    
    # Try case-insensitive search
    filename_lower = filename.lower()
    for file in images_folder.iterdir():
        if file.is_file() and file.name.lower() == filename_lower:
            return file
    
    return None


@click.command()
@click.argument('article_file', type=click.Path(exists=True, path_type=Path))
@click.option('--template', '-t', type=str, help='Template name to use')
@click.option('--images', '-i', type=click.Path(path_type=Path), help='Images folder path (auto-detected if not specified)')
@click.option('--list-templates', is_flag=True, help='List available templates and exit')
@click.option('--dry-run', is_flag=True, help='Validate and preview without uploading')
def main(article_file: Path, template: Optional[str], images: Optional[Path], 
         list_templates: bool, dry_run: bool):
    """Publish articles to WeChat Official Account draft box."""
    
    try:
        # Load configuration
        config = Config()
        
        # Initialize template manager
        templates_config = config.get_templates_config()
        template_manager = TemplateManager(templates_config['directory'])
        
        # List templates if requested
        if list_templates:
            templates = template_manager.list_templates()
            if templates:
                click.echo("Available templates:")
                for tmpl in templates:
                    click.echo(f"  {tmpl['name']}: {tmpl['display_name']} - {tmpl['description']}")
            else:
                click.echo("No templates found.")
            return
        
        # Determine template
        if not template:
            template = templates_config['default']
        
        # Parse article
        parser = ArticleParser()
        try:
            metadata, content, image_refs = parser.parse_article(article_file)
        except ArticleParserError as e:
            click.echo(f"Error parsing article: {e}", err=True)
            sys.exit(1)
        
        # Get template definition
        try:
            template_def = template_manager.get_template(template)
        except TemplateError as e:
            click.echo(f"Error: {e}", err=True)
            sys.exit(1)
        
        # Determine images folder
        images_folder = determine_images_folder(article_file, str(images) if images else None)
        
        if not images_folder.exists():
            click.echo(f"Error: Images folder not found: {images_folder}", err=True)
            click.echo(f"Please create the folder or specify --images path", err=True)
            sys.exit(1)
        
        # Get content sections (simple implementation)
        content_sections = parser.get_content_sections(content, template_def)
        
        # Validate article against template
        validation_errors = template_manager.validate_article(
            template, metadata, content_sections, image_refs
        )
        
        if validation_errors:
            click.echo("Validation errors:", err=True)
            for error in validation_errors:
                click.echo(f"  - {error}", err=True)
            sys.exit(1)
        
        # Find and validate image files
        image_map = {}  # filename -> dict with 'media_id' and 'url' (or None if not uploaded)
        missing_images = []
        
        for image_ref in image_refs:
            image_path = find_image_file(images_folder, image_ref)
            if not image_path:
                missing_images.append(image_ref)
                continue
            
            if dry_run:
                click.echo(f"  [DRY RUN] Would upload: {image_path.name}")
                # Placeholder for dry run
                image_map[image_ref] = {
                    'media_id': f"MEDIA_ID_{image_ref}",
                    'url': f"https://example.com/{image_ref}"
                }
            else:
                image_map[image_ref] = None  # Will be filled after upload with dict
        
        if missing_images:
            click.echo(f"Error: Missing image files in {images_folder}:", err=True)
            for img in missing_images:
                click.echo(f"  - {img}", err=True)
            sys.exit(1)
        
        if dry_run:
            click.echo("\n[DRY RUN] Validation successful. Article would be published.")
            click.echo(f"Template: {template}")
            click.echo(f"Title: {metadata.get('title', 'N/A')}")
            click.echo(f"Images: {len(image_map)}")
            return
        
        # Initialize WeChat API
        try:
            wechat_config = config.get_wechat_config()
            api = WeChatAPI(wechat_config['app_id'], wechat_config['app_secret'])
        except ValueError as e:
            click.echo(f"Configuration error: {e}", err=True)
            sys.exit(1)
        
        # Upload images
        click.echo("Uploading images...")
        cover_image = metadata.get('cover_image')
        for image_ref, image_info in list(image_map.items()):
            if image_info is None:
                image_path = find_image_file(images_folder, image_ref)
                try:
                    click.echo(f"  Uploading {image_ref}...")
                    
                    # Cover image needs both media_id (for thumb) and URL (for content)
                    if cover_image and image_ref == cover_image:
                        cover_perm = api.upload_image(image_path, permanent=True)
                        try:
                            cover_inline = api.upload_article_image(image_path)
                            url = cover_inline.get('url')
                        except WeChatAPIError:
                            url = cover_perm.get('url')
                        image_info = {'media_id': cover_perm.get('media_id'), 'url': url}
                    else:
                        # Content images only need URL
                        inline = api.upload_article_image(image_path)
                        image_info = {'media_id': None, 'url': inline.get('url')}

                    image_map[image_ref] = image_info
                    click.echo(f"    ✓ Uploaded {image_path.name}")
                except (WeChatAPIError, ValueError) as e:
                    click.echo(f"Error uploading {image_ref}: {e}", err=True)
                    sys.exit(1)
        
        # Convert content to HTML
        html_content = parser.convert_to_html(content, image_map)
        img_count = html_content.count('<img')
        click.echo(f"\nGenerated HTML with {img_count} images")
        
        # Render with template
        try:
            final_html = template_manager.render_html(template, metadata, html_content)
        except Exception as e:
            click.echo(f"Error rendering template: {e}", err=True)
            sys.exit(1)
        
        # Get cover image media_id if specified
        thumb_media_id = None
        cover_image = metadata.get('cover_image')
        if cover_image and cover_image in image_map:
            image_info = image_map[cover_image]
            # image_info is a dict with 'media_id' and 'url'
            if isinstance(image_info, dict):
                thumb_media_id = image_info.get('media_id')
            else:
                # Backward compatibility: if it's still a string, use it directly
                thumb_media_id = image_info
        
        # Get author (use default if not specified)
        author = metadata.get('author') or wechat_config.get('default_author', '')
        
        # Prepare article data
        # WeChat draft API title limit: 32 bytes (UTF-8 encoded)
        title = metadata.get('title', 'Untitled')
        title_bytes = title.encode('utf-8')
        if len(title_bytes) > 32:
            # Truncate to fit within 32 bytes
            title_bytes = title_bytes[:29]  # Leave room for "..."
            # Try to decode, but if it fails (mid-character), remove last byte until valid
            while True:
                try:
                    title = title_bytes.decode('utf-8') + '...'
                    break
                except UnicodeDecodeError:
                    title_bytes = title_bytes[:-1]
            click.echo(f"Warning: Title truncated to 32 bytes: {title}")
        
        article_data = {
            'title': title,
            'author': author,
            'content': final_html,
            'digest': metadata.get('digest', '')[:120] if metadata.get('digest') else '',  # Digest limit: 120 chars
        }
        
        if thumb_media_id:
            article_data['thumb_media_id'] = thumb_media_id
        
        # #region agent log
        try:
            import os
            import re
            log_path = os.path.join(os.path.dirname(__file__), '..', '.cursor', 'debug.log')
            log_path = os.path.abspath(log_path)
            # Extract sample img tags from final_html to see what we're sending
            img_tags_found = re.findall(r'<img[^>]+>', final_html)[:3]
            img_srcs = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', final_html)
            # Check for remaining placeholders (should be 0)
            remaining_placeholders = final_html.count('<!--IMG_PLACEHOLDER_')
            # Check if placeholders with underscores exist (old format)
            old_placeholders = final_html.count('__IMG_TAG_')
            with open(log_path, 'a', encoding='utf-8') as f:
                f.write(json.dumps({'sessionId':'debug-session','runId':'run1','hypothesisId':'G','location':'main.py:346','message':'Final HTML before sending to WeChat','data':{'img_tags_count':len(img_tags_found),'img_tags_sample':img_tags_found[:2],'img_srcs_count':len(img_srcs),'first_img_src':img_srcs[0] if img_srcs else None,'remaining_placeholders':remaining_placeholders,'old_placeholders':old_placeholders,'content_length':len(final_html)},'timestamp':int(time.time()*1000)}, ensure_ascii=False)+'\n')
        except Exception:
            pass
        # #endregion
        
        # Create draft
        click.echo("\nCreating draft...")
        try:
            result = api.create_draft([article_data])
            click.echo("✓ Draft created successfully!")
            if 'media_id' in result:
                click.echo(f"Draft media_id: {result['media_id']}")
        except WeChatAPIError as e:
            click.echo(f"Error creating draft: {e}", err=True)
            sys.exit(1)
        
    except KeyboardInterrupt:
        click.echo("\nCancelled by user.", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"Unexpected error: {e}", err=True)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()

