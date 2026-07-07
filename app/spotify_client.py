"""Spotify API client"""
import os
import json
import logging
from spotipy import Spotify
from spotipy.oauth2 import SpotifyOAuth
from app.config import Config

logger = logging.getLogger(__name__)


class SpotifyClient:
    """Client for Spotify API"""

    def __init__(self):
        self.sp = None
        self.auth_manager = None
        self.connected = False
        self._setup_auth()

    def _setup_auth(self):
        """Setup Spotify OAuth"""
        try:
            Config.ensure_data_dir()
            cache_path = os.path.join(Config.DATA_DIR, '.spotify_cache')

            self.auth_manager = SpotifyOAuth(
                client_id=Config.SPOTIFY_CLIENT_ID,
                client_secret=Config.SPOTIFY_CLIENT_SECRET,
                redirect_uri=Config.SPOTIFY_REDIRECT_URI,
                scope='user-read-playback-state user-read-currently-playing',
                cache_path=cache_path
            )

        except Exception as e:
            logger.error(f"Error setting up Spotify auth: {e}")

    def get_auth_url(self):
        """Get Spotify authorization URL"""
        if self.auth_manager:
            return self.auth_manager.get_authorize_url()
        return None

    def authenticate(self, code):
        """
        Complete authentication with authorization code

        Args:
            code: Authorization code from Spotify callback
        """
        try:
            if not self.auth_manager:
                return False

            token_info = self.auth_manager.get_access_token(code, as_dict=True)

            if token_info:
                self.sp = Spotify(auth_manager=self.auth_manager)
                self.connected = True
                logger.info("Successfully authenticated with Spotify")
                return True

            return False

        except Exception as e:
            logger.error(f"Error authenticating with Spotify: {e}")
            return False

    def is_connected(self):
        """Check if connected to Spotify"""
        if not self.connected:
            # Try to load cached token
            try:
                if self.auth_manager and self.auth_manager.get_cached_token():
                    self.sp = Spotify(auth_manager=self.auth_manager)
                    self.connected = True
            except Exception:
                pass

        return self.connected

    def get_current_playback(self):
        """
        Get current playback state

        Returns:
            dict: Playback info or None if not playing
        """
        try:
            if not self.is_connected():
                return None

            playback = self.sp.current_playback()

            if not playback or not playback.get('is_playing'):
                return None

            return {
                'is_playing': True,
                'track_id': playback['item']['id'],
                'track_name': playback['item']['name'],
                'artist': playback['item']['artists'][0]['name'],
                'progress_ms': playback['progress_ms'],
                'duration_ms': playback['item']['duration_ms']
            }

        except Exception as e:
            logger.error(f"Error getting current playback: {e}")
            self.connected = False
            return None

    def get_audio_analysis(self, track_id):
        """
        Get beat and section timing data for a track.

        Returns:
            dict: {'beats': [...], 'sections': [...]} or None on failure
        """
        try:
            if not self.is_connected():
                return None
            analysis = self.sp.audio_analysis(track_id)
            return {
                'beats': analysis.get('beats', []),
                'sections': analysis.get('sections', []),
            }
        except Exception as e:
            logger.error(f"Error getting audio analysis for {track_id}: {e}")
            return None

    def is_playing(self):
        """Check if music is currently playing"""
        playback = self.get_current_playback()
        return playback is not None and playback.get('is_playing', False)
