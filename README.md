# Philips Hue Dance Party

Sync your Philips Hue lights to music from Spotify with a simple web interface.

## Features

- Web-based control interface
- Spotify integration for music playback detection
- **Select which lights to sync** - Choose up to 10 lights (Entertainment API limit)
- Visual light counter showing selection status
- Real-time light synchronization
- Docker containerized for easy deployment
- Automatic color changes while music plays
- Persistent light selection across restarts

## Prerequisites

Before you begin, ensure you have:

1. **Docker** and **Docker Compose** installed
2. **Philips Hue Bridge** on your local network
3. **Spotify Premium Account** (required for playback API access)
4. **Spotify Developer Account** (free)

## Setup Instructions

### 1. Create a Spotify App

This is a **one-time setup** that takes about 5 minutes:

1. **Visit** https://developer.spotify.com/dashboard
2. **Log in** with your Spotify account (create a developer account if prompted - it's free)
3. **Click "Create app"** (green button in the top right)
4. **Fill in the form:**
   - **App name:** "Hue Dance Party" (or any name you like)
   - **App description:** "Light sync application" (or any description)
   - **Website:** Leave blank or use `http://localhost`
   - **Redirect URI:** `http://localhost:8742/api/spotify/callback`
     - ⚠️ **IMPORTANT:** This must be EXACTLY `http://localhost:8742/api/spotify/callback`
     - Click "Add" to add it to the list
   - **APIs used:** Check "Web API"
5. **Agree to terms** - Check the boxes for Terms of Service and Branding Guidelines
6. **Click "Save"**
7. **Get your credentials:**
   - Click on your newly created app
   - You'll see your **Client ID** displayed
   - Click "View client secret" to reveal your **Client Secret**
   - Copy both of these - you'll need them in the next step

**Note:** If Spotify is updating their developer portal and you can't create an app right now, you'll need to wait for them to complete their updates. Check their status page or try again later.

### 2. Configure Environment Variables

1. Copy the example environment file:
   ```bash
   cp .env.example .env
   ```

2. Edit the `.env` file with your details:
   ```bash
   SPOTIFY_CLIENT_ID=your_client_id      # From Spotify Developer Dashboard
   SPOTIFY_CLIENT_SECRET=your_secret     # From Spotify Developer Dashboard
   SPOTIFY_REDIRECT_URI=http://localhost:8742/api/spotify/callback
   FLASK_SECRET_KEY=some_random_string   # Any random string
   ```

   The Hue bridge is auto-discovered on startup. If you have multiple bridges, you can
   optionally set `HUE_BRIDGE_IP=<ip>` to specify which one to use.

### 3. First Time Hue Bridge Connection

The first time you connect to your Hue bridge:

1. Start the application (see below)
2. When you see "Failed to connect to Hue bridge" in the logs
3. **Press the physical button on your Hue bridge**
4. Restart the application

The connection will be saved for future use.

## Running the Application

### Using Makefile (Recommended)

The project includes a Makefile with common commands for easy management:

```bash
make up          # Start the application in detached mode
make down        # Stop the application
make restart     # Restart the application
make logs        # View container logs (follow mode)
make logs-tail   # View last 100 lines of logs
make build       # Rebuild the Docker image
make rebuild     # Rebuild and start the application
make clean       # Stop and remove containers, networks, volumes
make shell       # Open bash shell in running container
make status      # Show container status
make run         # Run application in foreground (useful for debugging)
make help        # Show all available commands
```

**Quick start:**
```bash
make rebuild     # First time: build and start
make logs        # Watch the logs
```

The application will be available at: http://localhost:8742

### Using Docker Compose Directly

1. Build and start the container:
   ```bash
   docker-compose up --build
   ```

2. The application will be available at: http://localhost:8742

3. To run in the background:
   ```bash
   docker-compose up -d
   ```

4. To stop:
   ```bash
   docker-compose down
   ```

### Without Docker (Development)

1. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Run the application:
   ```bash
   python -m app.main
   ```

## How to Use

1. **Open the web interface**: Navigate to http://localhost:8742

2. **Check Hue Connection**: The Hue status should show "Connected"
   - If not, press the button on your Hue bridge and restart the app

3. **Select Lights** (required):
   - The "Select Lights" section will appear once Hue is connected
   - Check the lights you want to include in the sync (maximum 10)
   - The counter shows how many lights are selected
   - Use "Select All" / "Deselect All" for quick selection
   - Click "Save Selection" to save your choices
   - **Note:** You must select at least one light before you can enable sync

4. **Connect Spotify**:
   - Click "Connect to Spotify"
   - Log in and authorize the application
   - You'll be redirected back to the interface

5. **Start Playing Music**: Play music on Spotify (any device)

6. **Enable Sync**: Click the "Enable Sync" button

7. **Enjoy**: Your selected lights will change colors every 2-3 seconds while music is playing

8. **Disable Sync**: Click "Disable Sync" when you're done

## How It Works

The application:
- Connects to your Philips Hue bridge and discovers all available lights
- Allows you to select up to 10 lights to sync (Entertainment API limit)
- Selections are saved persistently across restarts
- Polls the Spotify API every 1-2 seconds to detect if music is playing
- When music is detected and sync is enabled, changes selected light colors randomly
- Uses smooth transitions between colors (1 second transition time)
- Runs the sync logic in a background thread

**Current Implementation:** Uses Philips Hue REST API for color updates. For improved performance with lower latency, the application is designed to eventually use the Entertainment API which supports UDP streaming with sub-20ms response times.

## Troubleshooting

### Hue Bridge Not Connecting

- Verify the IP address is correct
- Make sure you pressed the physical button on the bridge
- Ensure the bridge is on the same network as your Docker host
- Try restarting the application after pressing the button

### Spotify Not Connecting

- Verify your Client ID and Secret are correct
- Make sure the Redirect URI matches exactly: `http://localhost:8742/api/spotify/callback`
- Check that you added the Redirect URI in the Spotify Developer Dashboard
- Try clearing your browser cookies and reconnecting

### Lights Not Syncing

- Make sure music is actually playing on Spotify
- Verify both Hue and Spotify show "Connected" status
- Check the Docker logs: `docker-compose logs -f`
- Try disabling and re-enabling sync

### Permission Issues (Linux)

If you encounter permission issues with the data directory:
```bash
mkdir -p data
chmod 777 data
```

## Project Structure

```
philips-hue-dance-party/
├── app/
│   ├── __init__.py
│   ├── main.py              # Flask application
│   ├── config.py            # Configuration
│   ├── hue_controller.py    # Hue bridge integration
│   ├── spotify_client.py    # Spotify API client
│   └── light_sync.py        # Synchronization logic
├── static/
│   ├── css/
│   │   └── style.css        # Styles
│   └── js/
│       └── app.js           # Frontend logic
├── templates/
│   └── index.html           # Web UI
├── data/                    # Persistent storage (created automatically)
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env                     # Your configuration (not in git)
```

## Entertainment API & Performance

### Current Implementation
The application currently uses the **Philips Hue REST API** for controlling lights. This works well but has limitations:
- Update rate: ~10 updates per second
- Latency: 50-100ms
- Suitable for slow color transitions

### Future: Entertainment API Integration
The **Philips Hue Entertainment API** is designed for real-time light streaming:
- **Ultra-low latency**: Sub-20ms response times
- **High update rate**: 60+ updates per second
- **UDP streaming**: Direct DTLS communication with the bridge
- **Entertainment areas**: Pre-configured groups of up to 10 lights

**Why 10 lights maximum?** The Entertainment API enforces a 10-light limit per entertainment area for optimal streaming performance. This ensures smooth, synchronized updates even at high frequencies.

**Implementation Requirements:**
- Create an Entertainment Configuration on the Hue bridge
- Implement DTLS (Datagram Transport Layer Security) handshake
- Use UDP streaming instead of REST API calls
- May require additional Python libraries (e.g., `aiohue`, custom DTLS implementation)

## Future Enhancements

The following features are planned for future releases:

- **Entertainment API**: Upgrade to Entertainment API for faster, more responsive light control
- **Beat Detection**: Analyze audio to sync lights to the beat (requires Entertainment API for best results)
- **Color Patterns**: Multiple sync modes (calm, energetic, party)
- **Intensity Control**: Adjust sync intensity and speed
- **Music Analysis**: Use audio features (tempo, energy, valence) for smarter light control
- **Schedule Support**: Automatic enable/disable based on time

## Contributing

Feel free to open issues or submit pull requests!

## License

This project is provided as-is for personal use.

## Credits

Built with:
- [Flask](https://flask.palletsprojects.com/) - Web framework
- [phue](https://github.com/studioimaginaire/phue) - Philips Hue Python library
- [Spotipy](https://github.com/plamere/spotipy) - Spotify API Python library
