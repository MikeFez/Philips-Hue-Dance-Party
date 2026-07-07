// UI Elements
const hueStatus = document.getElementById('hue-status');
const spotifyStatus = document.getElementById('spotify-status');
const lightsSelectContainer = document.getElementById('lights-select-container');
const lightsList = document.getElementById('lights-list');
const lightCount = document.getElementById('light-count');
const selectAllBtn = document.getElementById('select-all-btn');
const deselectAllBtn = document.getElementById('deselect-all-btn');
const saveLightsBtn = document.getElementById('save-lights-btn');
const spotifyConnectContainer = document.getElementById('spotify-connect-container');
const spotifyConnectBtn = document.getElementById('spotify-connect-btn');
const syncControls = document.getElementById('sync-controls');
const syncStatusText = document.getElementById('sync-status-text');
const toggleSyncBtn = document.getElementById('toggle-sync-btn');
const errorMessage = document.getElementById('error-message');
const nowPlayingSection = document.getElementById('now-playing');
const trackName = document.getElementById('track-name');
const trackArtist = document.getElementById('track-artist');

// Constants
const MAX_LIGHTS = 10;

// State
let currentStatus = {
    hue_connected: false,
    spotify_connected: false,
    sync_enabled: false
};
let allLights = [];
let selectedLights = [];
let rooms = {};
let zones = {};
let previousHueState = null;

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    checkUrlParams();
    updateStatus();
    setInterval(updateStatus, 2000); // Poll every 2 seconds

    // Event listeners
    spotifyConnectBtn.addEventListener('click', connectSpotify);
    toggleSyncBtn.addEventListener('click', toggleSync);
    selectAllBtn.addEventListener('click', selectAllLights);
    deselectAllBtn.addEventListener('click', deselectAllLights);
    saveLightsBtn.addEventListener('click', saveLightSelection);
});

// Check URL parameters for success/error messages
function checkUrlParams() {
    const params = new URLSearchParams(window.location.search);

    if (params.has('success')) {
        if (params.get('success') === 'spotify_connected') {
            showMessage('Successfully connected to Spotify!', 'success');
        }
        // Clean URL
        window.history.replaceState({}, document.title, window.location.pathname);
    }

    if (params.has('error')) {
        if (params.get('error') === 'spotify_auth_failed') {
            showError('Failed to connect to Spotify. Please try again.');
        }
        // Clean URL
        window.history.replaceState({}, document.title, window.location.pathname);
    }
}

// Fetch and update status
async function updateStatus() {
    try {
        const response = await fetch('/api/status');
        if (!response.ok) {
            throw new Error('Failed to fetch status');
        }

        const status = await response.json();
        currentStatus = status;

        // Update Hue status
        updateServiceStatus('hue', status.hue_state);

        // Update Spotify status
        updateServiceStatus('spotify', status.spotify_state);

        const hueConnected = status.hue_state === 'connected';
        const spotifyConnected = status.spotify_state === 'connected';

        previousHueState = status.hue_state;

        // Show/hide lights select button
        lightsSelectContainer.style.display = hueConnected ? 'block' : 'none';

        // Show Spotify connect container if not connected
        spotifyConnectContainer.style.display = spotifyConnected ? 'none' : 'block';

        // Always show sync controls
        syncControls.style.display = 'block';

        // Update sync button text and state
        if (status.sync_enabled) {
            syncStatusText.textContent = 'Sync is enabled - Lights are dancing!';
            toggleSyncBtn.textContent = 'Disable Sync';
            toggleSyncBtn.classList.remove('btn-primary');
            toggleSyncBtn.classList.add('btn-danger');
        } else {
            // Show appropriate status based on what's missing
            if (!hueConnected && !spotifyConnected) {
                syncStatusText.textContent = 'Connect Hue and Spotify to enable sync';
            } else if (!hueConnected) {
                syncStatusText.textContent = 'Connect Hue bridge to enable sync';
            } else if (!spotifyConnected) {
                syncStatusText.textContent = 'Connect Spotify to enable sync';
            } else {
                syncStatusText.textContent = 'Sync is disabled';
            }
            toggleSyncBtn.textContent = 'Enable Sync';
            toggleSyncBtn.classList.remove('btn-danger');
            toggleSyncBtn.classList.add('btn-primary');
        }

        // Disable sync button if not properly connected
        toggleSyncBtn.disabled = !hueConnected || !spotifyConnected;

        // Update now playing section
        if (status.current_track) {
            trackName.textContent = status.current_track.name;
            trackArtist.textContent = status.current_track.artist;
            nowPlayingSection.style.display = 'block';
        } else {
            nowPlayingSection.style.display = 'none';
        }

    } catch (error) {
        console.error('Error updating status:', error);
    }
}

// Update service status with connect button
function updateServiceStatus(service, state) {
    const statusEl = document.getElementById(`${service}-status`);
    const connectBtn = document.getElementById(`${service}-connect-btn${service === 'spotify' ? '-status' : ''}`);

    // Update status text and styling
    statusEl.classList.remove('status-connected', 'status-disconnected');

    if (state === 'connected') {
        statusEl.textContent = 'Connected';
        statusEl.classList.add('status-connected');
        if (connectBtn) connectBtn.style.display = 'none';
    } else if (state === 'not_configured') {
        statusEl.textContent = 'Not Configured';
        statusEl.classList.add('status-disconnected');
        if (connectBtn) connectBtn.style.display = 'inline-block';
    } else {
        statusEl.textContent = 'Disconnected';
        statusEl.classList.add('status-disconnected');
        if (connectBtn) connectBtn.style.display = 'inline-block';
    }
}

// Connect to Spotify
function connectSpotify() {
    window.location.href = '/api/spotify/auth';
}

// Toggle sync on/off
async function toggleSync() {
    const endpoint = currentStatus.sync_enabled ? '/api/sync/disable' : '/api/sync/enable';

    try {
        toggleSyncBtn.disabled = true;

        const response = await fetch(endpoint, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            }
        });

        const result = await response.json();

        if (result.success) {
            hideError();
            // Status will be updated by the polling
        } else {
            showError(result.message || 'Failed to toggle sync');
        }

    } catch (error) {
        console.error('Error toggling sync:', error);
        showError('Failed to toggle sync. Please try again.');
    } finally {
        toggleSyncBtn.disabled = false;
    }
}

// Show error message
function showError(message) {
    errorMessage.textContent = message;
    errorMessage.style.display = 'block';
}

// Hide error message
function hideError() {
    errorMessage.style.display = 'none';
}

// Show success/info message (simple version)
function showMessage(message, type) {
    const messageEl = document.createElement('div');
    messageEl.textContent = message;
    messageEl.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        background: ${type === 'success' ? '#48bb78' : '#667eea'};
        color: white;
        padding: 15px 20px;
        border-radius: 8px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.2);
        z-index: 1000;
    `;
    document.body.appendChild(messageEl);

    setTimeout(() => {
        messageEl.remove();
    }, 5000);
}

// Load lights from API
async function loadLights() {
    try {
        const response = await fetch('/api/lights');
        if (!response.ok) {
            throw new Error('Failed to fetch lights');
        }

        const data = await response.json();
        const firstLoad = allLights.length === 0;

        allLights = data.lights;
        rooms = data.rooms;
        zones = data.zones || {};

        // Only pull selection from server on first load.
        // After that, keep in-memory state so reopening the modal
        // mid-session doesn't wipe unsaved selections.
        if (firstLoad) {
            selectedLights = data.selected;
        }

        renderLights();
    } catch (error) {
        console.error('Error loading lights:', error);
    }
}

// Identify a light (blink it)
async function identifyLight(lightId) {
    try {
        await fetch(`/api/lights/${lightId}/identify`, {
            method: 'POST'
        });
    } catch (error) {
        console.error('Error identifying light:', error);
    }
}

// Update light counter display
function updateLightCount() {
    lightCount.textContent = selectedLights.length;
    const counterEl = document.querySelector('.light-counter');

    if (selectedLights.length >= MAX_LIGHTS) {
        counterEl.classList.add('at-limit');
    } else {
        counterEl.classList.remove('at-limit');
    }
}

// Render lights grouped by room
function renderLights() {
    lightsList.innerHTML = '';

    if (allLights.length === 0) {
        lightsList.innerHTML = '<p style="color: #718096;">No lights found</p>';
        return;
    }

    // Create a map of light ID to light object for easy lookup
    const lightsMap = {};
    allLights.forEach(light => {
        lightsMap[light.id] = light;
    });

    // Render a group of lights (used for both rooms and zones)
    function renderGroup(groupName, lightIds, headerClass, container) {
        const groupLights = lightIds.map(id => lightsMap[id]).filter(Boolean);
        if (groupLights.length === 0) return;

        const header = document.createElement('div');
        header.className = headerClass;
        header.textContent = groupName;
        container.appendChild(header);

        const grid = document.createElement('div');
        grid.className = 'room-grid';

        groupLights.forEach(light => {
            const isSelected = selectedLights.includes(light.id);
            const isWhiteOnly = !light.supports_color;
            const lightItem = document.createElement('div');
            lightItem.className = `light-item ${isSelected ? 'selected' : ''} ${isWhiteOnly ? 'white-only' : ''}`;
            lightItem.dataset.lightId = light.id;

            const checkbox = document.createElement('input');
            checkbox.type = 'checkbox';
            checkbox.checked = isSelected;
            checkbox.id = `light-${light.id}-${headerClass}`;

            const lightInfo = document.createElement('div');
            lightInfo.className = 'light-info';

            const lightName = document.createElement('span');
            lightName.className = 'light-name';
            lightName.textContent = light.name;

            const lightStatus = document.createElement('span');
            lightStatus.className = 'light-status';
            lightStatus.textContent = light.reachable ? (light.on ? 'On' : 'Off') : 'Unreachable';

            lightInfo.appendChild(lightName);
            lightInfo.appendChild(lightStatus);
            lightItem.appendChild(checkbox);
            lightItem.appendChild(lightInfo);

            checkbox.addEventListener('change', (e) => {
                if (e.target.checked) {
                    if (selectedLights.length >= MAX_LIGHTS) {
                        e.preventDefault();
                        checkbox.checked = false;
                        showError(`Maximum ${MAX_LIGHTS} lights can be selected (Entertainment API limit)`);
                        return;
                    }
                    lightItem.classList.add('selected');
                    if (!selectedLights.includes(light.id)) {
                        selectedLights.push(light.id);
                    }
                    identifyLight(light.id);
                } else {
                    lightItem.classList.remove('selected');
                    selectedLights = selectedLights.filter(id => id !== light.id);
                }
                updateLightCount();
            });

            lightItem.addEventListener('click', (e) => {
                if (e.target !== checkbox) {
                    checkbox.checked = !checkbox.checked;
                    checkbox.dispatchEvent(new Event('change'));
                }
            });

            grid.appendChild(lightItem);
        });

        container.appendChild(grid);
    }

    // Render rooms (always visible)
    Object.entries(rooms).forEach(([roomName, lightIds]) => {
        renderGroup(roomName, lightIds, 'room-header', lightsList);
    });

    // Render zones/areas (hidden by default, wrapped in area-section)
    if (Object.keys(zones).length > 0) {
        const areaSection = document.createElement('div');
        areaSection.className = 'area-section';
        Object.entries(zones).forEach(([zoneName, lightIds]) => {
            renderGroup(zoneName, lightIds, 'area-header', areaSection);
        });
        lightsList.appendChild(areaSection);
    }

    // Update counter and apply toggle states after rendering
    updateLightCount();
    toggleWhiteLights();
    toggleAreas();
}

// Select all lights (up to maximum)
function selectAllLights() {
    selectedLights = allLights.slice(0, MAX_LIGHTS).map(light => light.id);

    document.querySelectorAll('.light-item input[type="checkbox"]').forEach((cb, index) => {
        if (index < MAX_LIGHTS) {
            cb.checked = true;
            cb.closest('.light-item').classList.add('selected');
        } else {
            cb.checked = false;
            cb.closest('.light-item').classList.remove('selected');
        }
    });

    updateLightCount();

    if (allLights.length > MAX_LIGHTS) {
        showMessage(`Selected first ${MAX_LIGHTS} lights (maximum for Entertainment API)`, 'info');
    }
}

// Deselect all lights
function deselectAllLights() {
    selectedLights = [];
    document.querySelectorAll('.light-item input[type="checkbox"]').forEach(cb => {
        cb.checked = false;
        cb.closest('.light-item').classList.remove('selected');
    });
    updateLightCount();
}

// Save light selection
async function saveLightSelection() {
    try {
        saveLightsBtn.disabled = true;

        const response = await fetch('/api/lights/select', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                light_ids: selectedLights
            })
        });

        const result = await response.json();

        if (result.success) {
            showMessage(result.message || 'Light selection saved!', 'success');
            allLights = []; // force fresh load next open so server state is re-synced
            closeLightsModal();
        } else {
            showError(result.error || 'Failed to save selection');
        }

    } catch (error) {
        console.error('Error saving light selection:', error);
        showError('Failed to save light selection');
    } finally {
        saveLightsBtn.disabled = false;
    }
}

// ===== Lights Selection Modal Functions =====

// Open lights selection modal
function openLightsModal() {
    const modal = document.getElementById('lights-modal');
    modal.style.display = 'flex';
    loadLights();
}

// Close lights selection modal
function closeLightsModal() {
    const modal = document.getElementById('lights-modal');
    modal.style.display = 'none';
}

// Refresh lights list
async function refreshLights() {
    await loadLights();
    showMessage('Lights refreshed!', 'info');
}

// ===== Hue Connection Modal Functions =====

let selectedBridgeIP = null;

// Open Hue connection modal
function openHueModal() {
    const modal = document.getElementById('hue-modal');
    modal.style.display = 'flex';
    showModalStep('discover');
    discoverBridges();
}

// Close Hue connection modal
function closeHueModal() {
    const modal = document.getElementById('hue-modal');
    modal.style.display = 'none';
    selectedBridgeIP = null;
    // Reset to discover step
    setTimeout(() => showModalStep('discover'), 300);
}

// Show specific step in modal
function showModalStep(step) {
    document.querySelectorAll('.modal-step').forEach(el => el.style.display = 'none');
    document.getElementById(`hue-step-${step}`).style.display = 'block';
}

// Discover Hue bridges
async function discoverBridges() {
    try {
        const response = await fetch('/api/hue/discover');
        const result = await response.json();

        if (result.success && result.bridges.length > 0) {
            displayBridges(result.bridges);
            showModalStep('select');
        } else {
            showModalStep('error');
            document.getElementById('error-text').textContent =
                'No Hue bridges found on your network. Make sure your bridge is powered on and connected.';
        }
    } catch (error) {
        console.error('Error discovering bridges:', error);
        showModalStep('error');
        document.getElementById('error-text').textContent =
            'Failed to discover bridges. Check your network connection.';
    }
}

// Display discovered bridges
function displayBridges(bridges) {
    const bridgeList = document.getElementById('bridge-list');
    bridgeList.innerHTML = '';

    bridges.forEach(bridge => {
        const bridgeItem = document.createElement('div');
        bridgeItem.className = 'bridge-item';
        bridgeItem.onclick = () => selectBridge(bridge.internalipaddress);

        bridgeItem.innerHTML = `
            <strong>Philips Hue Bridge</strong>
            <small>IP: ${bridge.internalipaddress}</small>
        `;

        bridgeList.appendChild(bridgeItem);
    });
}

// Select a bridge and move to pairing step
function selectBridge(ip) {
    selectedBridgeIP = ip;
    showModalStep('pair');
}

// Attempt to connect to the selected bridge
async function attemptHueConnection() {
    if (!selectedBridgeIP) {
        showError('No bridge selected');
        return;
    }

    const connectBtn = document.getElementById('connect-btn');
    connectBtn.disabled = true;
    connectBtn.textContent = 'Connecting...';

    try {
        const response = await fetch('/api/hue/connect', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                bridge_ip: selectedBridgeIP
            })
        });

        const result = await response.json();

        if (result.success) {
            document.getElementById('success-message').textContent =
                `Connected successfully! Found ${result.lights_found} lights.`;
            showModalStep('success');
            // Refresh status after a moment
            setTimeout(() => {
                updateStatus();
                closeHueModal();
            }, 2000);
        } else {
            showModalStep('error');
            document.getElementById('error-text').textContent =
                result.error || 'Failed to connect. Make sure you pressed the bridge button.';
        }
    } catch (error) {
        console.error('Error connecting to bridge:', error);
        showModalStep('error');
        document.getElementById('error-text').textContent =
            'Connection failed. Please try again.';
    } finally {
        connectBtn.disabled = false;
        connectBtn.textContent = 'I Pressed the Button';
    }
}

// Retry connection
function retryHueConnection() {
    showModalStep('pair');
}

// Toggle white-only lights visibility
function toggleWhiteLights() {
    const showWhiteLights = document.getElementById('show-white-lights').checked;
    document.querySelectorAll('.light-item.white-only').forEach(el => {
        el.classList.toggle('show', showWhiteLights);
    });
}

// Toggle zone/area sections
function toggleAreas() {
    const showAreas = document.getElementById('show-areas').checked;
    document.querySelectorAll('.area-section').forEach(el => {
        el.classList.toggle('show', showAreas);
    });
}
