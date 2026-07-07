"""Main Flask application"""
import logging
import time
from flask import Flask, render_template, jsonify, request, redirect
from app.config import Config
from app.hue_controller import HueController
from app.spotify_client import SpotifyClient
from app.light_sync import LightSync
from app.light_storage import LightStorage

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__, template_folder='../templates', static_folder='../static')
app.config['SECRET_KEY'] = Config.SECRET_KEY

# Initialize controllers
hue = HueController()
spotify = SpotifyClient()
light_storage = LightStorage()
light_sync = LightSync(hue, spotify, light_storage)


@app.route('/')
def index():
    """Serve the main web UI"""
    return render_template('index.html')


@app.route('/api/status')
def status():
    """
    Get current status

    Returns detailed connection states:
    - not_configured: Service has never been set up
    - disconnected: Was configured but currently not connected
    - connected: Currently connected and working
    """
    # Determine Hue state
    if not hue.is_configured():
        hue_state = 'not_configured'
    elif hue.is_connected():
        hue_state = 'connected'
    else:
        hue_state = 'disconnected'

    # Determine Spotify state
    spotify_configured = bool(Config.SPOTIFY_CLIENT_ID and Config.SPOTIFY_CLIENT_SECRET and
                               Config.SPOTIFY_CLIENT_ID != 'your_spotify_client_id')
    if not spotify_configured:
        spotify_state = 'not_configured'
    elif spotify.is_connected():
        spotify_state = 'connected'
    else:
        spotify_state = 'disconnected'

    # Get current track info if Spotify is connected
    current_track = None
    if spotify.is_connected():
        playback = spotify.get_current_playback()
        if playback and playback.get('item'):
            track = playback['item']
            current_track = {
                'name': track.get('name'),
                'artist': ', '.join([artist['name'] for artist in track.get('artists', [])]),
                'album': track.get('album', {}).get('name'),
                'is_playing': playback.get('is_playing', False)
            }

    return jsonify({
        'hue_state': hue_state,
        'spotify_state': spotify_state,
        'sync_enabled': light_sync.is_enabled(),
        'spotify_auth_url': spotify.get_auth_url() if spotify_configured else None,
        'current_track': current_track
    })


@app.route('/api/sync/enable', methods=['POST'])
def enable_sync():
    """Enable light synchronization"""
    # Check prerequisites
    if not hue.is_connected():
        return jsonify({
            'success': False,
            'message': 'Hue bridge not connected'
        }), 400

    if not spotify.is_connected():
        return jsonify({
            'success': False,
            'message': 'Spotify not connected'
        }), 400

    selected_lights = light_storage.get_selected_lights()
    if not selected_lights:
        return jsonify({
            'success': False,
            'message': 'No lights selected. Please select lights to sync.'
        }), 400

    success = light_sync.enable()

    if success:
        return jsonify({
            'success': True,
            'message': f'Sync enabled for {len(selected_lights)} light{"s" if len(selected_lights) != 1 else ""}'
        })
    else:
        return jsonify({
            'success': False,
            'message': 'Failed to enable sync. Check logs for details.'
        }), 400


@app.route('/api/sync/disable', methods=['POST'])
def disable_sync():
    """Disable light synchronization"""
    light_sync.disable()
    return jsonify({'success': True, 'message': 'Sync disabled'})


@app.route('/api/spotify/auth')
def spotify_auth():
    """Redirect to Spotify authorization"""
    auth_url = spotify.get_auth_url()
    if auth_url:
        return redirect(auth_url)
    else:
        return jsonify({'error': 'Failed to get auth URL'}), 500


@app.route('/api/spotify/callback')
def spotify_callback():
    """Handle Spotify OAuth callback"""
    code = request.args.get('code')
    error = request.args.get('error')

    if error:
        logger.error(f"Spotify auth error: {error}")
        return redirect('/?error=spotify_auth_failed')

    if code:
        if spotify.authenticate(code):
            return redirect('/?success=spotify_connected')
        else:
            return redirect('/?error=spotify_auth_failed')

    return redirect('/')


@app.route('/api/hue/discover', methods=['GET'])
def discover_hue_bridges():
    """Discover Hue bridges on the network"""
    try:
        bridges = HueController.discover_bridges()
        return jsonify({
            'success': True,
            'bridges': bridges
        })
    except Exception as e:
        logger.error(f"Error discovering bridges: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/hue/connect', methods=['POST'])
def connect_hue_bridge():
    """
    Connect to a Hue bridge with the provided IP

    Expects JSON: {"bridge_ip": "192.168.1.100"}
    """
    data = request.get_json()

    if not data or 'bridge_ip' not in data:
        return jsonify({'error': 'Missing bridge_ip'}), 400

    bridge_ip = data['bridge_ip']

    try:
        success = hue.connect(bridge_ip=bridge_ip)

        if success:
            return jsonify({
                'success': True,
                'message': f'Connected to Hue bridge at {bridge_ip}',
                'lights_found': len(hue.get_lights())
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Failed to connect. Make sure you pressed the bridge button.',
                'needs_button_press': True
            }), 400

    except Exception as e:
        logger.error(f"Error connecting to bridge: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/lights')
def get_lights():
    """Get all available lights with their details and room grouping"""
    if not hue.is_connected():
        return jsonify({'error': 'Hue not connected'}), 400

    lights_data = hue.get_lights_info()
    selected = light_storage.get_selected_lights()

    return jsonify({
        'lights': lights_data['lights'],
        'rooms': lights_data['rooms'],
        'zones': lights_data['zones'],
        'selected': selected
    })


@app.route('/api/lights/<int:light_id>/identify', methods=['POST'])
def identify_light(light_id):
    """Blink a light to identify it"""
    if not hue.is_connected():
        return jsonify({'error': 'Hue not connected'}), 400

    success = hue.identify_light(light_id)

    if success:
        return jsonify({'success': True, 'message': f'Light {light_id} identified'})
    else:
        return jsonify({'success': False, 'error': 'Failed to identify light'}), 400


@app.route('/api/lights/select', methods=['POST'])
def select_lights():
    """
    Save selected lights

    Maximum 10 lights due to Philips Hue Entertainment API limitation.
    Entertainment areas support up to 10 lights for optimal streaming performance.
    """
    data = request.get_json()

    if not data or 'light_ids' not in data:
        return jsonify({'error': 'Missing light_ids'}), 400

    light_ids = data['light_ids']

    if not isinstance(light_ids, list):
        return jsonify({'error': 'light_ids must be a list'}), 400

    # Enforce Entertainment API limit of 10 lights
    if len(light_ids) > 10:
        return jsonify({
            'error': 'Maximum 10 lights can be selected (Entertainment API limit)'
        }), 400

    if light_storage.set_selected_lights(light_ids):
        return jsonify({
            'success': True,
            'message': f'Selected {len(light_ids)} light{"s" if len(light_ids) != 1 else ""}'
        })
    else:
        return jsonify({'error': 'Failed to save selection'}), 500


def initialize():
    """Initialize connections on startup"""
    logger.info("Starting Philips Hue Dance Party")

    # Validate configuration
    errors = Config.validate()
    if errors:
        logger.error("Configuration errors:")
        for error in errors:
            logger.error(f"  - {error}")
        logger.error("Please check your .env file")
        return False

    # Ensure data directory exists
    Config.ensure_data_dir()

    # Connect to Hue bridge with retry logic
    logger.info("Connecting to Hue bridge...")
    max_retries = 3
    retry_delay = 2  # seconds

    for attempt in range(max_retries):
        if hue.connect():
            logger.info("Successfully connected to Hue bridge")
            break
        else:
            if attempt < max_retries - 1:
                logger.warning(f"Failed to connect to Hue bridge (attempt {attempt + 1}/{max_retries}). Retrying in {retry_delay} seconds...")
                time.sleep(retry_delay)
            else:
                logger.warning("Failed to connect to Hue bridge after all retries. You can connect manually through the web UI.")

    # Check Spotify connection (may have cached token)
    if spotify.is_connected():
        logger.info("Spotify already authenticated")
    else:
        logger.info("Spotify not authenticated. Use the web UI to connect.")

    return True


if __name__ == '__main__':
    if initialize():
        logger.info("Starting web server on http://0.0.0.0:8742")
        app.run(host='0.0.0.0', port=8742, debug=(Config.FLASK_ENV == 'development'))
    else:
        logger.error("Failed to initialize application")
