"""Storage for selected lights preferences"""
import json
import os
import logging
from app.config import Config

logger = logging.getLogger(__name__)


class LightStorage:
    """Manages persistent storage of selected lights"""

    def __init__(self):
        Config.ensure_data_dir()
        self.storage_file = os.path.join(Config.DATA_DIR, 'selected_lights.json')
        self.selected_lights = self._load()

    def _load(self):
        """Load selected lights from file"""
        try:
            if os.path.exists(self.storage_file):
                with open(self.storage_file, 'r') as f:
                    data = json.load(f)
                    logger.info(f"Loaded {len(data)} selected lights from storage")
                    return data
        except Exception as e:
            logger.error(f"Error loading selected lights: {e}")

        return []

    def _save(self):
        """Save selected lights to file"""
        try:
            with open(self.storage_file, 'w') as f:
                json.dump(self.selected_lights, f, indent=2)
            logger.info(f"Saved {len(self.selected_lights)} selected lights to storage")
            return True
        except Exception as e:
            logger.error(f"Error saving selected lights: {e}")
            return False

    def get_selected_lights(self):
        """Get list of selected light IDs"""
        return self.selected_lights

    def set_selected_lights(self, light_ids):
        """
        Set selected light IDs

        Args:
            light_ids: List of light IDs to enable for sync
        """
        self.selected_lights = light_ids
        return self._save()

    def is_light_selected(self, light_id):
        """Check if a specific light is selected"""
        return light_id in self.selected_lights
