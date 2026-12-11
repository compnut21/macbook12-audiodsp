#!/usr/bin/env python3
"""
MacBook10,1 (12-inch Retina) PipeWire Speaker DSP & System Tray Controller — v0.1.1
Companion Controller for /etc/pipewire/pipewire.conf.d/macbook12-dsp.conf

ARCHITECTURE & DESIGN NOTES:
  - Runs as a lightweight userspace systemd service (`macbook12-dsp.service`)
    using PyQt6 QSystemTrayIcon for native KDE Plasma / GNOME AppIndicator integration.
  - Listens passively to `pactl subscribe` events (~0% idle CPU) instead of polling.
  - Modulates three transparent (0.0 dB default) biquad nodes (`dyn_gain_*`,
    `dyn_bass_*`, `dyn_voice_*`) inside the system-wide PipeWire filter-chain via
    `pw-cli set-param` without interrupting audio playback.
  - Enforces 100% volume on the underlying ALSA surround-40 hardware sink whenever
    speaker DSP is active (WirePlumber initializes new surround profiles at 60% /
    -13.31 dB by default).
  - Automatically bypasses DSP when headphones are inserted (`analog-output-headphones`)
    or when an external sink (Bluetooth, AirPlay, USB DAC) becomes the default output.

VERSION HISTORY:
  - v0.1.0: Initial PyQt6 tray controller, JSON config persistence, volume-adaptive
            EQ curve, headphone auto-bypass, and 100% hardware sink volume lock.
  - v0.1.1: Added comprehensive architectural comments and rationale notes.
"""

import json
import re
import subprocess
import sys
import threading
from pathlib import Path

from PyQt6.QtCore import QObject, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QIcon
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

APP_VERSION = "0.1.1"
DSP_SINK_NAME = "effect_input.macbook12_dsp"
FILTER_NODE_DESC = "MacBook 12 Speaker DSP"
HW_SINK_PREFIX = "alsa_output.pci-0000_00_1f.3."
PORT_SPEAKERS = "analog-output-speaker"
PORT_HEADPHONES = "analog-output-headphones"

CONFIG_DIR = Path.home() / ".config" / "macbook12-dsp"
CONFIG_FILE = CONFIG_DIR / "config.json"
ICON_DIR = Path.home() / ".local" / "share" / "macbook12-dsp" / "assets"

DEFAULT_CONFIG = {
    "dsp_enabled": True,
    "adaptive_volume": True,
    "bass_boost": False,
    "voice_clarity": False,
}

# Piecewise-linear volume compensation curve:
#   - 80% is the neutral 0.0 dB reference point.
#   - Below 80%, `dyn_gain` counteracts PipeWire's steep cubic volume drop-off,
#     while `dyn_bass` (150 Hz) and `dyn_voice` (2.8 kHz) apply subtle
#     Fletcher-Munson equal-loudness warmth and speech intelligibility.
VOLUME_ANCHORS = {
    100: {"dyn_gain": 1.5, "dyn_bass": 0.0, "dyn_voice": 0.5},
    80:  {"dyn_gain": 0.0, "dyn_bass": 0.0, "dyn_voice": 0.0},
    60:  {"dyn_gain": 3.0, "dyn_bass": 0.5, "dyn_voice": 0.5},
    40:  {"dyn_gain": 6.5, "dyn_bass": 1.5, "dyn_voice": 1.0},
    20:  {"dyn_gain": 11.0, "dyn_bass": 2.5, "dyn_voice": 1.0},
    0:   {"dyn_gain": 14.0, "dyn_bass": 3.0, "dyn_voice": 1.0},
}
SORTED_VOL_KEYS = sorted(VOLUME_ANCHORS.keys())


def run_cmd(cmd, check=False):
    try:
        return subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL).strip()
    except subprocess.CalledProcessError:
        if check:
            raise
        return ""


def interpolate_volume(vol_pct):
    """Linearly interpolate dynamic EQ targets between VOLUME_ANCHORS."""
    vol = max(0.0, min(100.0, vol_pct))
    if vol in VOLUME_ANCHORS:
        return dict(VOLUME_ANCHORS[vol])
    lo_k, hi_k = SORTED_VOL_KEYS[0], SORTED_VOL_KEYS[-1]
    for i in range(len(SORTED_VOL_KEYS) - 1):
        if SORTED_VOL_KEYS[i] <= vol <= SORTED_VOL_KEYS[i + 1]:
            lo_k, hi_k = SORTED_VOL_KEYS[i], SORTED_VOL_KEYS[i + 1]
            break
    span = hi_k - lo_k
    t = 0.0 if span == 0 else (vol - lo_k) / span
    return {
        k: VOLUME_ANCHORS[lo_k][k] + t * (VOLUME_ANCHORS[hi_k][k] - VOLUME_ANCHORS[lo_k][k])
        for k in VOLUME_ANCHORS[lo_k]
    }


class DspController(QObject):
    """Manages PipeWire routing, headphone detection, and live EQ modulation."""

    state_changed = pyqtSignal(str, bool)

    def __init__(self):
        super().__init__()
        self.config = self.load_config()
        self.node_id = None
        self.mode = "unknown"
        self._lock = threading.Lock()
        self._stop_event = threading.Event()

    def load_config(self):
        try:
            if CONFIG_FILE.exists():
                data = json.loads(CONFIG_FILE.read_text())
                merged = dict(DEFAULT_CONFIG)
                merged.update({k: bool(v) for k, v in data.items() if k in DEFAULT_CONFIG})
                return merged
        except Exception:
            pass
        return dict(DEFAULT_CONFIG)

    def save_config(self):
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            CONFIG_FILE.write_text(json.dumps(self.config, indent=2) + "\n")
        except Exception:
            pass

    def find_filter_node_id(self):
        """Locate the live PipeWire node ID of the filter-chain graph."""
        out = run_cmd(["pw-cli", "ls", "Node"])
        current_id = None
        for line in out.splitlines():
            m = re.match(r"^\s*id\s+(\d+),", line)
            if m:
                current_id = m.group(1)
            elif current_id and (FILTER_NODE_DESC in line or "effect_output.macbook12_dsp" in line):
                return current_id
        return None

    def get_hw_sink_and_port(self):
        """Return (hardware_sink_name, active_port) for the CS4208 audio card."""
        out = run_cmd(["pactl", "list", "sinks"])
        cur_sink, port = None, PORT_SPEAKERS
        for line in out.splitlines():
            if line.startswith("\tName: "):
                name = line.split(":", 1)[1].strip()
                cur_sink = name if name.startswith(HW_SINK_PREFIX) else None
            elif cur_sink and "Active Port:" in line:
                port = line.split(":", 1)[1].strip()
                return cur_sink, port
        return cur_sink, port

    def move_all_streams_to(self, sink_name):
        for line in run_cmd(["pactl", "list", "short", "sink-inputs"]).splitlines():
            parts = line.split()
            if parts:
                run_cmd(["pactl", "move-sink-input", parts[0], sink_name])

    def apply_eq_params(self, gain_db, bass_db, voice_db):
        """Push updated gain values to the dynamic biquad nodes via pw-cli."""
        if not self.node_id:
            self.node_id = self.find_filter_node_id()
        if not self.node_id:
            return

        params = (
            f'"dyn_gain_L:Gain" {gain_db:.3f} "dyn_gain_R:Gain" {gain_db:.3f} '
            f'"dyn_bass_L:Gain" {bass_db:.3f} "dyn_bass_R:Gain" {bass_db:.3f} '
            f'"dyn_voice_L:Gain" {voice_db:.3f} "dyn_voice_R:Gain" {voice_db:.3f}'
        )
        try:
            run_cmd(["pw-cli", "set-param", str(self.node_id), "Props", f"{{ params = [ {params} ] }}"], check=True)
        except subprocess.CalledProcessError:
            # Node ID may have changed after a PipeWire restart; refresh and retry once.
            self.node_id = self.find_filter_node_id()
            if self.node_id:
                try:
                    run_cmd(["pw-cli", "set-param", str(self.node_id), "Props", f"{{ params = [ {params} ] }}"], check=True)
                except subprocess.CalledProcessError:
                    pass

    def sync(self, force_routing=False):
        """Reconcile active output routing and dynamic EQ parameters."""
        with self._lock:
            hw_sink, port = self.get_hw_sink_and_port()
            default_sink = run_cmd(["pactl", "get-default-sink"])

            # 1. Headphone jack inserted -> always bypass speaker DSP
            if port == PORT_HEADPHONES and hw_sink:
                if default_sink != hw_sink:
                    run_cmd(["pactl", "set-default-sink", hw_sink])
                    self.move_all_streams_to(hw_sink)
                self.mode = "headphones"
                self.state_changed.emit("Headphones Active (DSP Bypassed)", False)
                return

            # 2. User manually bypassed DSP via tray menu (A/B comparison mode)
            if not self.config["dsp_enabled"]:
                if hw_sink and default_sink != hw_sink:
                    run_cmd(["pactl", "set-default-sink", hw_sink])
                    self.move_all_streams_to(hw_sink)
                self.mode = "bypassed"
                self.state_changed.emit("Speaker DSP Bypassed", False)
                return

            # 3. Keep underlying ALSA surround-40 sink unmuted at 100% (0.00 dB)
            #    because PipeWire/WirePlumber initializes new surround sinks at 60%.
            if hw_sink:
                run_cmd(["pactl", "set-sink-mute", hw_sink, "0"])
                run_cmd(["pactl", "set-sink-volume", hw_sink, "100%", "100%", "100%", "100%"])

            if force_routing or self.mode in ("headphones", "bypassed", "unknown"):
                if default_sink in ("", hw_sink, DSP_SINK_NAME):
                    run_cmd(["pactl", "set-default-sink", DSP_SINK_NAME])
                    self.move_all_streams_to(DSP_SINK_NAME)
                    default_sink = DSP_SINK_NAME
                self.mode = "speakers"

            # 4. External output active (Bluetooth / AirPlay / USB DAC) -> pause DSP
            if default_sink != DSP_SINK_NAME:
                self.state_changed.emit("External Output Active (DSP Paused)", False)
                return

            # 5. Compute and apply live dynamic EQ offsets
            m = re.search(r"(\d+)%", run_cmd(["pactl", "get-sink-volume", DSP_SINK_NAME]))
            vol = float(m.group(1)) if m else 80.0

            if self.config["adaptive_volume"]:
                targets = interpolate_volume(vol)
            else:
                targets = {"dyn_gain": 0.0, "dyn_bass": 0.0, "dyn_voice": 0.0}

            if self.config["bass_boost"]:
                targets["dyn_bass"] += 2.5
            if self.config["voice_clarity"]:
                targets["dyn_voice"] += 2.0

            self.apply_eq_params(targets["dyn_gain"], targets["dyn_bass"], targets["dyn_voice"])
            self.state_changed.emit(f"Speaker DSP Active ({int(vol)}%)", True)

    def start_listener(self):
        """Subscribe to PipeWire/PulseAudio sink and card events in a background thread."""
        def _watch():
            proc = subprocess.Popen(
                ["pactl", "subscribe"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                bufsize=1,
            )
            try:
                for line in proc.stdout:
                    if self._stop_event.is_set():
                        break
                    if "on sink" in line:
                        routing = ("new" in line or "remove" in line)
                        self.sync(force_routing=routing)
                    elif "on card" in line or "on server" in line:
                        self.node_id = None
                        self.sync(force_routing=True)
            finally:
                proc.terminate()

        t = threading.Thread(target=_watch, daemon=True)
        t.start()

    def stop(self):
        self._stop_event.set()


class MacBookDspTray(QSystemTrayIcon):
    """System tray icon and context menu for live DSP control."""

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.controller = DspController()

        # Load custom equalizer SVG assets (falls back to system theme icons if missing)
        self.icon_active = self._load_icon("macbook12-dsp.svg", "audio-card")
        self.icon_off = self._load_icon("macbook12-dsp-off.svg", "audio-volume-muted")

        self.setIcon(self.icon_active)
        self.setToolTip(f"MacBook 12 Audio DSP v{APP_VERSION}")

        self.menu = QMenu()

        self.status_action = QAction(f"MacBook 12 DSP v{APP_VERSION} — Initializing...")
        self.status_action.setEnabled(False)
        self.menu.addAction(self.status_action)
        self.menu.addSeparator()

        self.act_dsp = self._make_toggle("Enable Speaker DSP", "dsp_enabled", force_routing=True)
        self.act_adaptive = self._make_toggle("Volume-Adaptive EQ", "adaptive_volume")
        self.act_bass = self._make_toggle("Bass Warmth (+2.5 dB)", "bass_boost")
        self.act_voice = self._make_toggle("Voice Clarity (+2.0 dB)", "voice_clarity")

        self.menu.addSeparator()
        quit_action = QAction("Quit Tray Controller")
        quit_action.triggered.connect(self.quit_app)
        self.menu.addAction(quit_action)

        self.setContextMenu(self.menu)
        self.activated.connect(self.on_tray_click)
        self.controller.state_changed.connect(self.on_state_changed)

        self.show()
        # Delay initial sync slightly so WirePlumber finishes registering nodes on login
        QTimer.singleShot(300, lambda: self.controller.sync(force_routing=True))
        self.controller.start_listener()

    def _load_icon(self, filename, fallback_theme):
        icon_path = ICON_DIR / filename
        if icon_path.exists():
            return QIcon(str(icon_path))
        return QIcon.fromTheme(fallback_theme)

    def _make_toggle(self, label, key, force_routing=False):
        action = QAction(label)
        action.setCheckable(True)
        action.setChecked(self.controller.config[key])
        action.triggered.connect(lambda checked: self.on_toggle(key, checked, force_routing))
        self.menu.addAction(action)
        return action

    def on_toggle(self, key, checked, force_routing):
        self.controller.config[key] = checked
        self.controller.save_config()
        self.controller.sync(force_routing=force_routing)

    def on_tray_click(self, reason):
        # Open context menu on left-click as well as right-click
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.menu.popup(self.geometry().center())

    def on_state_changed(self, status_text, is_active):
        self.status_action.setText(status_text)
        self.setToolTip(f"MacBook 12 DSP v{APP_VERSION}: {status_text}")
        self.setIcon(self.icon_active if is_active else self.icon_off)

    def quit_app(self):
        self.controller.stop()
        self.app.quit()


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    tray = MacBookDspTray(app)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
