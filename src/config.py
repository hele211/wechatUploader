"""Configuration management for WeChat API credentials and settings."""

import os
import yaml
from pathlib import Path
from typing import Dict, Any, Optional
from dotenv import load_dotenv


class Config:
    """Manage application configuration."""
    
    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize configuration.
        
        Args:
            config_path: Path to config.yaml file. If None, looks for config.yaml in current directory.
        """
        # Load environment variables from .env file if it exists
        load_dotenv()
        
        # Determine config file path
        if config_path is None:
            config_path = Path.cwd() / "config.yaml"
        else:
            config_path = Path(config_path)
        
        self.config_path = config_path
        self.config: Dict[str, Any] = {}
        
        if config_path.exists():
            self._load_config()
        else:
            # Use environment variables if config file doesn't exist
            self.config = self._load_from_env()
    
    def _load_config(self) -> None:
        """Load configuration from YAML file."""
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                self.config = yaml.safe_load(f) or {}
        except yaml.YAMLError as e:
            raise ValueError(f"Error parsing config file: {e}")
        except Exception as e:
            raise ValueError(f"Error reading config file: {e}")
    
    def _load_from_env(self) -> Dict[str, Any]:
        """Load configuration from environment variables."""
        return {
            'wechat': {
                'app_id': os.getenv('WECHAT_APP_ID', ''),
                'app_secret': os.getenv('WECHAT_APP_SECRET', ''),
                'default_author': os.getenv('WECHAT_DEFAULT_AUTHOR', '')
            },
            'templates': {
                'directory': os.getenv('TEMPLATES_DIRECTORY', 'templates'),
                'default': os.getenv('TEMPLATES_DEFAULT', 'standard')
            }
        }
    
    def get_wechat_config(self) -> Dict[str, str]:
        """
        Get WeChat API configuration.
        
        Returns:
            Dictionary with app_id, app_secret, and default_author
            
        Raises:
            ValueError: If required credentials are missing
        """
        wechat = self.config.get('wechat', {})
        
        # Prefer config file, fallback to environment variables
        app_id = wechat.get('app_id') or os.getenv('WECHAT_APP_ID', '')
        app_secret = wechat.get('app_secret') or os.getenv('WECHAT_APP_SECRET', '')
        default_author = wechat.get('default_author') or os.getenv('WECHAT_DEFAULT_AUTHOR', '')
        
        if not app_id or not app_secret:
            raise ValueError(
                "WeChat API credentials not found. "
                "Please set WECHAT_APP_ID and WECHAT_APP_SECRET in config.yaml or environment variables."
            )
        
        return {
            'app_id': app_id,
            'app_secret': app_secret,
            'default_author': default_author
        }
    
    def get_templates_config(self) -> Dict[str, str]:
        """
        Get templates configuration.
        
        Returns:
            Dictionary with directory and default template name
        """
        templates = self.config.get('templates', {})
        return {
            'directory': templates.get('directory', 'templates'),
            'default': templates.get('default', 'standard')
        }

