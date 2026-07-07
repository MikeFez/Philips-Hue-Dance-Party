"""Light synchronization with beat detection via Spotify Audio Analysis."""
import threading
import time
import logging

logger = logging.getLogger(__name__)


class LightSync:
    """Syncs lights to music using Spotify beat timestamps."""

    HUE_LATENCY_MS = 80       # Estimated Hue REST API round-trip
    RECALIBRATE_BEATS = 8     # Re-sync position with Spotify every N beats
    WAVE_STAGGER_MS = 8       # Delay between lights for wave ripple effect
    BEAT_TRANSITION = 1       # deciseconds — fast snap on beat
    DECAY_BRIGHTNESS = 60     # Brightness to decay to between beats
    DECAY_MIN_BEAT_MS = 400   # Only pulse-decay if beat duration exceeds this
    BEAT_CONFIDENCE_MIN = 0.2 # Skip beats below this confidence threshold

    def __init__(self, hue_controller, spotify_client, light_storage):
        self.hue = hue_controller
        self.spotify = spotify_client
        self.light_storage = light_storage
        self.enabled = False
        self.sync_thread = None
        self.stop_event = threading.Event()
        self._pre_sync_states = {}
        self._beats = []
        self._sections = []
        self._current_track_id = None
        self._beat_index = 0
        self._section_index = 0
        self._decay_timers = []

    def enable(self):
        """Enable light synchronization."""
        if self.enabled:
            return True

        if not self.hue.is_connected():
            logger.error("Cannot enable sync: Hue not connected")
            return False

        if not self.spotify.is_connected():
            logger.error("Cannot enable sync: Spotify not connected")
            return False

        selected_lights = self.light_storage.get_selected_lights()
        if not selected_lights:
            logger.error("Cannot enable sync: No lights selected")
            return False

        self._pre_sync_states = self.hue.capture_light_states(selected_lights)
        self._current_track_id = None
        self._beat_index = 0
        self._section_index = 0

        self.enabled = True
        self.stop_event.clear()
        self.sync_thread = threading.Thread(target=self._sync_loop, daemon=True)
        self.sync_thread.start()
        logger.info(f"Light sync enabled for {len(selected_lights)} lights")
        return True

    def disable(self):
        """Disable light synchronization and restore original light states."""
        if not self.enabled:
            return

        self.enabled = False
        self.stop_event.set()
        self._cancel_decay_timers()

        if self.sync_thread:
            self.sync_thread.join(timeout=5)
            self.sync_thread = None

        if self._pre_sync_states:
            self.hue.restore_light_states(self._pre_sync_states)
            self._pre_sync_states = {}

        logger.info("Light sync disabled")

    def is_enabled(self):
        return self.enabled

    # -------------------------------------------------------------------------
    # Internal helpers
    # -------------------------------------------------------------------------

    def _cancel_decay_timers(self):
        for t in self._decay_timers:
            t.cancel()
        self._decay_timers.clear()

    def _load_track_analysis(self, track_id):
        """Fetch beat/section data for the given track."""
        self._beats = []
        self._sections = []
        self._beat_index = 0
        self._section_index = 0

        analysis = self.spotify.get_audio_analysis(track_id)
        if analysis:
            self._beats = [
                b for b in analysis['beats']
                if b.get('confidence', 0) >= self.BEAT_CONFIDENCE_MIN
            ]
            self._sections = analysis.get('sections', [])
            logger.info(
                f"Loaded analysis: {len(self._beats)} beats, "
                f"{len(self._sections)} sections"
            )
        else:
            logger.warning("No audio analysis available — using fallback timing")

    def _get_beats_from(self, progress_s):
        """Return the next RECALIBRATE_BEATS beats at or after progress_s."""
        upcoming = [b for b in self._beats if b['start'] >= progress_s - 0.05]
        return upcoming[:self.RECALIBRATE_BEATS]

    def _get_section_at(self, position_s):
        """Return the index of the section containing position_s."""
        for i, section in enumerate(self._sections):
            if section['start'] <= position_s < section['start'] + section['duration']:
                return i
        return 0

    def _beat_colors(self, num_lights):
        """
        Distribute lights evenly across the hue wheel and rotate the whole
        palette slowly with each beat — produces a continuous colour wave.
        """
        # 3 hue-wheel degrees per beat (full rotation every 120 beats ≈ 1 min at 120 BPM)
        base_hue = (self._beat_index * 3 * 65535 // 360) % 65535
        return [
            (base_hue + i * 65535 // num_lights) % 65535
            for i in range(num_lights)
        ]

    def _fire_beat(self, beat, lights_to_sync):
        """Snap all lights to new colours with a subtle wave stagger."""
        if not lights_to_sync:
            return

        colors = self._beat_colors(len(lights_to_sync))

        for i, light_id in enumerate(lights_to_sync):
            if self.stop_event.is_set():
                break
            if i > 0:
                time.sleep(self.WAVE_STAGGER_MS / 1000.0)
            self.hue.set_light_color(
                light_id,
                colors[i],
                254,   # full saturation
                254,   # full brightness on the beat
                transition_time=self.BEAT_TRANSITION,
            )

        # Pulse decay: dim lights partway through the beat so the next beat
        # feels like a fresh hit. Only worth doing on slower songs.
        beat_duration_ms = beat['duration'] * 1000
        if beat_duration_ms > self.DECAY_MIN_BEAT_MS:
            decay_delay = beat['duration'] * 0.35
            decay_transition = max(1, int(beat['duration'] * 0.6 * 10))  # deciseconds
            self._schedule_decay(lights_to_sync, self.DECAY_BRIGHTNESS, decay_transition, decay_delay)

    def _fire_section_change(self, lights_to_sync):
        """Flash all lights white to mark a new section (chorus, verse, bridge…)."""
        logger.info(f"Section change → {self._section_index}")
        for light_id in lights_to_sync:
            try:
                self.hue.bridge.set_light(
                    light_id,
                    {'on': True, 'bri': 254, 'sat': 0, 'transitiontime': 0}
                )
            except Exception as e:
                logger.warning(f"Section flash failed for light {light_id}: {e}")

    def _schedule_decay(self, lights_to_sync, brightness, transition_time, delay):
        """Fire a brightness-decay command after `delay` seconds."""
        def do_decay():
            if not self.enabled:
                return
            for light_id in lights_to_sync:
                try:
                    self.hue.bridge.set_light(
                        light_id,
                        {'bri': brightness, 'transitiontime': transition_time}
                    )
                except Exception:
                    pass

        timer = threading.Timer(delay, do_decay)
        timer.daemon = True
        timer.start()
        self._decay_timers.append(timer)

        # Prune dead timers so the list doesn't grow unbounded
        if len(self._decay_timers) > 20:
            self._decay_timers = [t for t in self._decay_timers if t.is_alive()]

    # -------------------------------------------------------------------------
    # Main sync loop
    # -------------------------------------------------------------------------

    def _sync_loop(self):
        logger.info("Beat-sync loop started")

        while not self.stop_event.is_set():
            try:
                # --- Calibrate: get current playback position from Spotify ---
                t_request = time.time()
                playback = self.spotify.get_current_playback()
                request_elapsed = time.time() - t_request

                if not playback or not playback.get('is_playing'):
                    self.stop_event.wait(2)
                    continue

                track_id = playback.get('track_id')
                # Compensate for API latency: playback advanced ~half the request time
                progress_ms = playback['progress_ms'] + (request_elapsed * 500)
                progress_s = progress_ms / 1000.0

                # Load analysis whenever the track changes
                if track_id and track_id != self._current_track_id:
                    self._load_track_analysis(track_id)
                    self._current_track_id = track_id

                # No beat data (e.g. podcast, local file) — do nothing
                if not self._beats:
                    self.stop_event.wait(5)
                    continue

                all_lights = self.hue.get_lights()
                selected_ids = self.light_storage.get_selected_lights()
                lights_to_sync = [lid for lid in selected_ids if lid in all_lights]

                if not lights_to_sync:
                    self.stop_event.wait(2)
                    continue

                upcoming_beats = self._get_beats_from(progress_s)
                if not upcoming_beats:
                    self.stop_event.wait(2)
                    continue

                # --- Play each beat using local wall-clock timing ---
                ref_wall = time.time()
                ref_track = progress_s

                for beat in upcoming_beats:
                    if self.stop_event.is_set():
                        break

                    fire_at = (
                        ref_wall
                        + (beat['start'] - ref_track)
                        - (self.HUE_LATENCY_MS / 1000.0)
                    )
                    wait = fire_at - time.time()
                    if wait > 0:
                        self.stop_event.wait(wait)

                    if self.stop_event.is_set():
                        break

                    # Section change detection
                    new_section = self._get_section_at(beat['start'])
                    if new_section != self._section_index:
                        self._section_index = new_section
                        self._fire_section_change(lights_to_sync)

                    self._beat_index += 1
                    self._fire_beat(beat, lights_to_sync)

                # Loop back to recalibrate with Spotify

            except Exception as e:
                logger.error(f"Error in beat-sync loop: {e}")
                self.stop_event.wait(2)

        logger.info("Beat-sync loop stopped")

