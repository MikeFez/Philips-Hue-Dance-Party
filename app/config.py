"""Configuration management for the application"""
import os
import json
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Application configuration"""

    # Flask
    SECRET_KEY = os.getenv('FLASK_SECRET_KEY', 'dev-secret-key-change-in-production')
    FLASK_ENV = os.getenv('FLASK_ENV', 'production')

    # Philips Hue
    HUE_BRIDGE_IP = os.getenv('HUE_BRIDGE_IP')

    # Spotify
    SPOTIFY_CLIENT_ID = os.getenv('SPOTIFY_CLIENT_ID')
    SPOTIFY_CLIENT_SECRET = os.getenv('SPOTIFY_CLIENT_SECRET')
    SPOTIFY_REDIRECT_URI = os.getenv('SPOTIFY_REDIRECT_URI', 'http://localhost:8742/api/spotify/callback')

    # Data directory for persistent storage
    DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data')

    @classmethod
    def validate(cls):
        """Validate required configuration"""
        errors = []

        # HUE_BRIDGE_IP is now optional - can be discovered via UI

        if not cls.SPOTIFY_CLIENT_ID:
            errors.append("SPOTIFY_CLIENT_ID is required")

        if not cls.SPOTIFY_CLIENT_SECRET:
            errors.append("SPOTIFY_CLIENT_SECRET is required")

        return errors

    @classmethod
    def get_stored_bridge_ip(cls):
        """
        Get stored Hue bridge IP from .python_hue config file

        The phue library stores bridge IPs as keys in its config file
        """
        try:
            phue_config_file = os.path.join(cls.DATA_DIR, '.python_hue')
            if os.path.exists(phue_config_file):
                with open(phue_config_file, 'r') as f:
                    config = json.load(f)
                    # The bridge IP is stored as a key in the JSON
                    if config:
                        bridge_ips = list(config.keys())
                        if bridge_ips:
                            return bridge_ips[0]  # Return the first stored bridge IP
        except Exception:
            pass
        return None

    @classmethod
    def ensure_data_dir(cls):
        """Ensure data directory exists"""
        os.makedirs(cls.DATA_DIR, exist_ok=True)
