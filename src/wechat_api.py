"""WeChat Official Account API client."""

import time
import json
import requests
from typing import Dict, Any, Optional
from pathlib import Path


class WeChatAPIError(Exception):
    """Base exception for WeChat API errors."""
    pass


class WeChatAPI:
    """Client for WeChat Official Account API."""
    
    BASE_URL = "https://api.weixin.qq.com"
    
    def __init__(self, app_id: str, app_secret: str):
        """
        Initialize WeChat API client.
        
        Args:
            app_id: WeChat Official Account AppID
            app_secret: WeChat Official Account AppSecret
        """
        self.app_id = app_id
        self.app_secret = app_secret
        self._access_token: Optional[str] = None
        self._token_expires_at: float = 0
    
    def _get_access_token(self, force_refresh: bool = False) -> str:
        """
        Get access token, using cache if valid.
        
        Args:
            force_refresh: Force refresh even if token is still valid
            
        Returns:
            Access token string
            
        Raises:
            WeChatAPIError: If token retrieval fails
        """
        # Return cached token if still valid
        if not force_refresh and self._access_token and time.time() < self._token_expires_at:
            return self._access_token
        
        url = f"{self.BASE_URL}/cgi-bin/token"
        params = {
            'grant_type': 'client_credential',
            'appid': self.app_id,
            'secret': self.app_secret
        }
        
        try:
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            if 'access_token' in data:
                self._access_token = data['access_token']
                # Cache token for slightly less than expiry time (default 7200 seconds)
                expires_in = data.get('expires_in', 7200)
                self._token_expires_at = time.time() + expires_in - 300  # Refresh 5 minutes early
                return self._access_token
            else:
                error_code = data.get('errcode', 'unknown')
                error_msg = data.get('errmsg', 'unknown error')
                raise WeChatAPIError(f"Failed to get access token: {error_code} - {error_msg}")
        
        except requests.exceptions.RequestException as e:
            raise WeChatAPIError(f"Network error while getting access token: {e}")
    
    def upload_image(self, image_path: Path, permanent: bool = True) -> Dict[str, str]:
        """
        Upload image to WeChat media library.
        
        Use this for cover images (`thumb_media_id`). For inline content images,
        prefer `upload_article_image()` which returns a URL specifically for
        embedding inside draft/article HTML content.
        
        Args:
            image_path: Path to image file (JPG or PNG, max 10MB)
            permanent: If True, upload as permanent material (for drafts). 
                      If False, upload as temporary media (valid 3 days).
            
        Returns:
            Dictionary with:
                - 'media_id': media_id string (for cover image)
                - 'url': image URL string (may be present for permanent materials)
            
        Raises:
            WeChatAPIError: If upload fails
            ValueError: If image file is invalid
        """
        # Validate file exists
        if not image_path.exists():
            raise ValueError(f"Image file not found: {image_path}")
        
        # Validate file size (10MB = 10 * 1024 * 1024 bytes)
        file_size = image_path.stat().st_size
        max_size = 10 * 1024 * 1024
        if file_size > max_size:
            raise ValueError(f"Image file too large: {file_size} bytes (max {max_size} bytes)")
        
        # Validate file extension
        ext = image_path.suffix.lower()
        if ext not in ['.jpg', '.jpeg', '.png']:
            raise ValueError(f"Unsupported image format: {ext} (only JPG/PNG supported)")
        
        # Get access token
        access_token = self._get_access_token()
        
        if permanent:
            # Upload as permanent material (required for drafts)
            url = f"{self.BASE_URL}/cgi-bin/material/add_material"
            params = {
                'access_token': access_token,
                'type': 'image'
            }
        else:
            # Upload as temporary media
            url = f"{self.BASE_URL}/cgi-bin/media/upload"
            params = {
                'access_token': access_token,
                'type': 'image'
            }
        
        try:
            with open(image_path, 'rb') as f:
                files = {'media': (image_path.name, f, f'image/{ext[1:]}')}
                response = requests.post(url, params=params, files=files, timeout=30)
                response.raise_for_status()
                data = response.json()
            
            if 'media_id' in data:
                # #region agent log
                try:
                    import os
                    log_path = os.path.join(os.path.dirname(__file__), '..', '.cursor', 'debug.log')
                    log_path = os.path.abspath(log_path)
                    os.makedirs(os.path.dirname(log_path), exist_ok=True)
                    with open(log_path, 'a', encoding='utf-8') as f:
                        f.write(json.dumps({'sessionId':'debug-session','runId':'run1','hypothesisId':'A,C','location':'wechat_api.py:133','message':'WeChat API response received','data':{'media_id':data.get('media_id'),'has_url':('url' in data),'url_value':data.get('url'),'response_keys':list(data.keys()),'image_file':str(image_path.name)},'timestamp':int(time.time()*1000)}, ensure_ascii=False)+'\n')
                except Exception as e:
                    # Logging failed, skip it
                    pass
                # #endregion
                
                result = {'media_id': data['media_id']}
                # For permanent materials, WeChat also returns a 'url' field
                # This URL is essential for displaying images in draft HTML content
                if permanent:
                    # Check for 'url' field in response
                    # WeChat's add_material API should always return 'url' for permanent image materials
                    # The URL might be at the top level or in a nested structure
                    url = None
                    if 'url' in data and data['url']:
                        url = data['url']
                    # Also check common nested locations (some APIs return it differently)
                    elif isinstance(data.get('data'), dict) and 'url' in data['data']:
                        url = data['data']['url']
                    
                    # #region agent log
                    try:
                        import os
                        log_path = os.path.join(os.path.dirname(__file__), '..', '.cursor', 'debug.log')
                        log_path = os.path.abspath(log_path)
                        with open(log_path, 'a', encoding='utf-8') as f:
                            f.write(json.dumps({'sessionId':'debug-session','runId':'run1','hypothesisId':'C','location':'wechat_api.py:148','message':'URL extraction result','data':{'extracted_url':url,'image_file':str(image_path.name)},'timestamp':int(time.time()*1000)}, ensure_ascii=False)+'\n')
                    except Exception:
                        pass
                    # #endregion
                    
                    if url:
                        result['url'] = url
                    else:
                        # URL not found - this is problematic for drafts
                        # Log the actual response structure for debugging
                        import json
                        response_debug = json.dumps(data, ensure_ascii=False, indent=2)
                        # URL field is missing - images won't display without it
                        result['url'] = None
                
                # #region agent log
                try:
                    import os
                    log_path = os.path.join(os.path.dirname(__file__), '..', '.cursor', 'debug.log')
                    log_path = os.path.abspath(log_path)
                    with open(log_path, 'a', encoding='utf-8') as f:
                        f.write(json.dumps({'sessionId':'debug-session','runId':'run1','hypothesisId':'A,B','location':'wechat_api.py:156','message':'Returning upload result','data':{'media_id':result.get('media_id'),'url':result.get('url'),'image_file':str(image_path.name)},'timestamp':int(time.time()*1000)}, ensure_ascii=False)+'\n')
                except Exception:
                    pass
                # #endregion
                
                return result
            else:
                error_code = data.get('errcode', 'unknown')
                error_msg = data.get('errmsg', 'unknown error')
                raise WeChatAPIError(f"Failed to upload image: {error_code} - {error_msg}")
        
        except requests.exceptions.RequestException as e:
            raise WeChatAPIError(f"Network error while uploading image: {e}")

    def upload_article_image(self, image_path: Path) -> Dict[str, str]:
        """
        Upload image for use inside article/draft content and get a URL.
        
        WeChat provides a dedicated endpoint `/cgi-bin/media/uploadimg` for
        images embedded within article HTML content. It returns a URL suitable
        for use in `<img>` tags and does not return a `media_id`.
        
        Args:
            image_path: Path to image file (JPG/PNG, max 10MB)
        
        Returns:
            Dict with:
                - 'url': Permanent URL for content embedding
        
        Raises:
            WeChatAPIError: If upload fails
            ValueError: If image file is invalid
        """
        # Validate file exists and type/size
        if not image_path.exists():
            raise ValueError(f"Image file not found: {image_path}")
        file_size = image_path.stat().st_size
        max_size = 10 * 1024 * 1024
        if file_size > max_size:
            raise ValueError(f"Image file too large: {file_size} bytes (max {max_size} bytes)")
        ext = image_path.suffix.lower()
        if ext not in ['.jpg', '.jpeg', '.png']:
            raise ValueError(f"Unsupported image format: {ext} (only JPG/PNG supported)")

        # Get access token
        access_token = self._get_access_token()

        url = f"{self.BASE_URL}/cgi-bin/media/uploadimg"
        params = {
            'access_token': access_token
        }

        try:
            with open(image_path, 'rb') as f:
                files = {'media': (image_path.name, f, f'image/{ext[1:]}')}
                response = requests.post(url, params=params, files=files, timeout=30)
                response.raise_for_status()
                data = response.json()

            if 'url' in data and data['url']:
                return {'url': data['url']}
            else:
                error_code = data.get('errcode', 'unknown')
                error_msg = data.get('errmsg', 'unknown error')
                raise WeChatAPIError(f"Failed to upload article image: {error_code} - {error_msg}")
        except requests.exceptions.RequestException as e:
            raise WeChatAPIError(f"Network error while uploading article image: {e}")
    
    def create_draft(self, articles: list[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Create draft article(s) in WeChat draft box.
        
        Args:
            articles: List of article dictionaries, each containing:
                - title: Article title
                - author: Author name
                - content: HTML content (with media_id for images)
                - digest: Article summary (optional)
                - thumb_media_id: Cover image media_id (optional)
                
        Returns:
            Response data from WeChat API
            
        Raises:
            WeChatAPIError: If draft creation fails
        """
        # Get access token
        access_token = self._get_access_token()
        
        # Prepare request
        url = f"{self.BASE_URL}/cgi-bin/draft/add"
        params = {
            'access_token': access_token
        }
        
        # Validate articles
        if not articles:
            raise ValueError("At least one article is required")
        
        # Prepare article data
        draft_data = {
            'articles': articles
        }
        
        try:
            # Ensure JSON encoding preserves UTF-8 (use ensure_ascii=False)
            import json
            json_str = json.dumps(draft_data, ensure_ascii=False)
            json_bytes = json_str.encode('utf-8')
            headers = {
                'Content-Type': 'application/json; charset=utf-8'
            }
            response = requests.post(url, params=params, data=json_bytes, headers=headers, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            if 'media_id' in data:
                return data
            else:
                error_code = data.get('errcode', 'unknown')
                error_msg = data.get('errmsg', 'unknown error')
                raise WeChatAPIError(f"Failed to create draft: {error_code} - {error_msg}")
        
        except requests.exceptions.RequestException as e:
            raise WeChatAPIError(f"Network error while creating draft: {e}")

