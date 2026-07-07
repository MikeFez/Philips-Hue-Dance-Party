"""Philips Hue bridge controller"""
import os
import logging
import requests
from phue import Bridge, PhueRegistrationException
from app.config import Config

logger = logging.getLogger(__name__)


class HueController:
    """Controller for Philips Hue bridge and lights"""

    def __init__(self):
        self.bridge = None
        self.connected = False
        self.lights = []
        self.bridge_ip = None

    @staticmethod
    def discover_bridges():
        """
        Discover Hue bridges on the network using Philips discovery service

        Returns:
            list: List of discovered bridges with their IPs
        """
        try:
            response = requests.get('https://discovery.meethue.com/', timeout=5)
            if response.status_code == 200:
                bridges = response.json()
                logger.info(f"Discovered {len(bridges)} Hue bridge(s)")
                return bridges
            return []
        except Exception as e:
            logger.error(f"Error discovering bridges: {e}")
            return []

    def connect(self, bridge_ip=None):
        """
        Connect to the Hue bridge

        Args:
            bridge_ip: Optional IP address to connect to. If not provided, tries:
                      1. Stored IP from previous connection
                      2. Environment variable HUE_BRIDGE_IP
                      3. Auto-discovery on the local network
        """
        try:
            # Determine which IP to use
            if bridge_ip:
                self.bridge_ip = bridge_ip
            elif Config.get_stored_bridge_ip():
                self.bridge_ip = Config.get_stored_bridge_ip()
                logger.info(f"Using stored bridge IP: {self.bridge_ip}")
            elif Config.HUE_BRIDGE_IP:
                self.bridge_ip = Config.HUE_BRIDGE_IP
            else:
                logger.info("No bridge IP configured, attempting auto-discovery...")
                bridges = self.discover_bridges()
                if len(bridges) == 1:
                    self.bridge_ip = bridges[0]['internalipaddress']
                    logger.info(f"Auto-discovered Hue bridge at {self.bridge_ip}")
                elif len(bridges) > 1:
                    logger.warning(f"Found {len(bridges)} bridges — specify one via HUE_BRIDGE_IP or the UI")
                    return False
                else:
                    logger.error("No Hue bridge found on the network")
                    return False

            # Store bridge connection in data directory
            Config.ensure_data_dir()
            config_file = os.path.join(Config.DATA_DIR, '.python_hue')

            self.bridge = Bridge(self.bridge_ip, config_file_path=config_file)

            # This will trigger pairing if needed
            # The phue library will automatically save the bridge IP and credentials to .python_hue
            self.bridge.connect()

            # Get available lights
            self.lights = self.bridge.get_light_objects('id')
            self.connected = True
            logger.info(f"Connected to Hue bridge at {self.bridge_ip}. Found {len(self.lights)} lights")
            return True

        except PhueRegistrationException:
            logger.error("Failed to connect to Hue bridge. Press the bridge button and try again.")
            self.connected = False
            return False
        except Exception as e:
            logger.error(f"Error connecting to Hue bridge: {e}")
            self.connected = False
            return False

    def is_configured(self):
        """Check if bridge IP is configured (either stored or in env)"""
        return bool(Config.get_stored_bridge_ip() or Config.HUE_BRIDGE_IP)

    def is_connected(self):
        """Check if connected to bridge"""
        return self.connected

    def get_lights(self):
        """Get list of available lights"""
        if not self.connected:
            return []
        return self.lights

    def get_lights_info(self):
        """
        Get detailed information about all lights with room grouping

        Returns:
            dict: {'lights': [...], 'rooms': {...}}
        """
        if not self.connected:
            return {'lights': [], 'rooms': {}}

        # Get all lights
        lights_info = []
        for light_id, light in self.lights.items():
            # Check if light supports color based on its type, not current colormode.
            # colormode reflects current operating state, not capability — a color bulb
            # set to warm white shows colormode='ct' and would be misclassified.
            light_type = getattr(light, 'type', '').lower()
            supports_color = 'color' in light_type

            lights_info.append({
                'id': light_id,
                'name': light.name,
                'on': light.on,
                'reachable': light.reachable,
                'supports_color': supports_color
            })

        # Get room and zone/area groupings separately
        rooms = {}
        zones = {}
        try:
            groups = self.bridge.get_group()
            for group_id, group_data in groups.items():
                if group_id == '0':
                    continue

                group_type = group_data.get('type')
                group_name = group_data.get('name', f'Group {group_id}')

                if group_name.lower() in ['all', 'all lights', 'all rooms']:
                    continue

                light_ids = [int(lid) for lid in group_data.get('lights', [])]

                if group_type == 'Room':
                    rooms[group_name] = light_ids
                elif group_type == 'Zone':
                    zones[group_name] = light_ids

        except Exception as e:
            logger.error(f"Error getting group info: {e}")

        if not rooms:
            rooms['Ungrouped'] = [light['id'] for light in lights_info]

        return {
            'lights': lights_info,
            'rooms': rooms,
            'zones': zones,
        }

    def capture_light_states(self, light_ids):
        """
        Capture current state of the given lights so it can be restored later.
        Uses raw bridge data to avoid phue attribute cache issues.

        Returns:
            dict: {light_id: raw_state_dict}
        """
        states = {}
        for light_id in light_ids:
            if not self.connected or light_id not in self.lights:
                continue
            try:
                raw = self.bridge.get_light(light_id)
                states[light_id] = raw.get('state', {})
            except Exception as e:
                logger.warning(f"Could not capture state for light {light_id}: {e}")
        return states

    def restore_light_states(self, states, transition_time=10):
        """Restore lights to previously captured states using a single atomic API call per light."""
        for light_id, state in states.items():
            if not self.connected or light_id not in self.lights:
                continue
            try:
                command = {
                    'on': state.get('on', True),
                    'bri': state.get('bri', 254),
                    'transitiontime': transition_time,
                }
                colormode = state.get('colormode')
                if colormode == 'ct' and state.get('ct') is not None:
                    command['ct'] = state['ct']
                elif colormode in ('hs', 'xy') and state.get('hue') is not None:
                    command['hue'] = state['hue']
                    command['sat'] = state['sat']
                self.bridge.set_light(light_id, command)
            except Exception as e:
                logger.warning(f"Could not restore state for light {light_id}: {e}")

    def set_light_color(self, light_id, hue, saturation, brightness=254, transition_time=10):
        """
        Set light color using HSB values

        Args:
            light_id: ID of the light
            hue: Hue value (0-65535)
            saturation: Saturation value (0-254)
            brightness: Brightness value (0-254)
            transition_time: Transition time in deciseconds (10 = 1 second)
        """
        try:
            if not self.connected or light_id not in self.lights:
                return False

            light = self.lights[light_id]
            light.on = True
            light.hue = hue
            light.saturation = saturation
            light.brightness = brightness
            light.transitiontime = transition_time
            return True

        except Exception as e:
            logger.error(f"Error setting light color: {e}")
            return False

    def set_brightness(self, light_id, brightness, transition_time=10):
        """
        Set light brightness

        Args:
            light_id: ID of the light
            brightness: Brightness value (0-254)
            transition_time: Transition time in deciseconds
        """
        try:
            if not self.connected or light_id not in self.lights:
                return False

            light = self.lights[light_id]
            light.brightness = brightness
            light.transitiontime = transition_time
            return True

        except Exception as e:
            logger.error(f"Error setting brightness: {e}")
            return False

    def identify_light(self, light_id):
        """
        Blink a light once to identify it

        Args:
            light_id: ID of the light to identify
        """
        try:
            if not self.connected or light_id not in self.lights:
                return False

            light = self.lights[light_id]
            # Use the 'alert' feature to blink the light once
            light.alert = 'select'
            logger.info(f"Identifying light {light_id}")
            return True

        except Exception as e:
            logger.error(f"Error identifying light: {e}")
            return False

    def flash_lights(self, color_hue, color_sat, duration=10):
        """
        Flash all lights with a color

        Args:
            color_hue: Hue value (0-65535)
            color_sat: Saturation value (0-254)
            duration: Duration of the flash in deciseconds
        """
        try:
            if not self.connected:
                return False

            for light_id in self.lights:
                self.set_light_color(light_id, color_hue, color_sat, transition_time=duration)

            return True

        except Exception as e:
            logger.error(f"Error flashing lights: {e}")
            return False
