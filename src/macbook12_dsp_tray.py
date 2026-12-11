#!/usr/bin/env python3
"""
MacBook10,1 (12-inch Retina) PipeWire Speaker DSP & System Tray Controller — v0.3.0
Companion Controller for /etc/pipewire/pipewire.conf.d/macbook12-dsp.conf

ARCHITECTURE & VERSION HISTORY:
  - Right-click tray menu provides quick toggles that dynamically display the
    configured dB amounts and audio stream format (44.1 kHz / 32-bit Float).
  - Left-clicking the tray icon opens a persistent Wayland-compatible Control
    Window with click-to-tick dB sliders (zero background polling overhead).
  - v0.1.0: Initial PyQt6 tray controller, JSON config persistence, volume-adaptive
            EQ curve, headphone auto-bypass, and 100% hardware sink volume lock.
  - v0.1.1: Added comprehensive architectural comments and rationale notes.
  - v0.2.0: Added persistent Control Window with click-to-tick dB sliders (Bass,
            Voice, Stereo Width), dynamic tray labels, and Outer-Edge 350 Hz
            Mid-Side stereo stage widening controls.
  - v0.3.0: Added mono 28-115 Hz psychoacoustic sub-harmonic bass synthesis
            (SC4M compressor + Chebyshev harmonicGen + -3 dBFS sidechain limiter),
            expanded slider ranges for future presets, and smoothed output limiters.
"""

import json
import re
import subprocess
import sys
import threading
from pathlib import Path

from PyQt6.QtCore import QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QIcon
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSlider,
    QSystemTrayIcon,
    QVBoxLayout,
)

APP_VERSION = "0.3.1"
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
    "bass_db": 2.5,
    "voice_clarity": False,
    "voice_db": 2.0,
    "sub_harm_enabled": False,
    "sub_harm_pct": 45.0,
    "width_enabled": False,
    "width_db": 2.5,
}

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
    """Manages PipeWire routing, headphone detection, and live EQ/width modulation."""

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
                for k, default_val in DEFAULT_CONFIG.items():
                    if k in data:
                        if isinstance(default_val, bool):
                            merged[k] = bool(data[k])
                        elif isinstance(default_val, float):
                            merged[k] = float(data[k])
                merged["bass_db"] = max(0.0, min(8.0, merged["bass_db"]))
                merged["voice_db"] = max(0.0, min(6.0, merged["voice_db"]))
                merged["sub_harm_pct"] = max(0.0, min(100.0, merged["sub_harm_pct"]))
                merged["width_db"] = max(0.0, min(7.5, merged["width_db"]))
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
        out = run_cmd(["pw-cli", "ls", "Node"])
        current_id = None
        for line in out.splitlines():
            m = re.match(r"^\s*id\s+(\d+),", line)
            if m:
                current_id = m.group(1)
            elif current_id and "effect_input.macbook12_dsp" in line:
                return current_id
        return None

    def get_hw_sink_and_port(self):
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

    def apply_dsp_params(self, gain_db, bass_db, voice_db, sub_harm_pct, width_db):
        self.node_id = self.find_filter_node_id()
        if not self.node_id:
            return

        sub_lin = ((max(0.0, min(100.0, sub_harm_pct)) / 100.0) ** 1.35) * 0.48
        side_g = 0.85 * (max(0.0, min(7.5, width_db)) / 7.5)

        params = (
            f'"dyn_gain_L:Gain" {gain_db:.3f} "dyn_gain_R:Gain" {gain_db:.3f} '
            f'"dyn_bass_L:Gain" {bass_db:.3f} "dyn_bass_R:Gain" {bass_db:.3f} '
            f'"dyn_voice_L:Gain" {voice_db:.3f} "dyn_voice_R:Gain" {voice_db:.3f} '
            f'"sum_FL:Gain 2" {sub_lin:.4f} "sum_FR:Gain 2" {sub_lin:.4f} '
            f'"sum_RL:Gain 2" {sub_lin:.4f} "sum_RR:Gain 2" {sub_lin:.4f} '
            f'"sum_FL:Gain 3" {side_g:.4f} "sum_FR:Gain 3" {-side_g:.4f} '
            f'"sum_RL:Gain 3" {side_g * 0.25:.4f} "sum_RR:Gain 3" {-side_g * 0.25:.4f}'
        )
        try:
            run_cmd(["pw-cli", "set-param", str(self.node_id), "Props", f"{{ params = [ {params} ] }}"], check=True)
        except subprocess.CalledProcessError:
            self.node_id = self.find_filter_node_id()
            if self.node_id:
                try:
                    run_cmd(["pw-cli", "set-param", str(self.node_id), "Props", f"{{ params = [ {params} ] }}"], check=True)
                except subprocess.CalledProcessError:
                    pass

    def sync(self, force_routing=False):
        with self._lock:
            hw_sink, port = self.get_hw_sink_and_port()
            default_sink = run_cmd(["pactl", "get-default-sink"])

            if port == PORT_HEADPHONES and hw_sink:
                if default_sink != hw_sink:
                    run_cmd(["pactl", "set-default-sink", hw_sink])
                    self.move_all_streams_to(hw_sink)
                self.mode = "headphones"
                self.state_changed.emit("Headphones Active (DSP Bypassed)", False)
                return

            if not self.config["dsp_enabled"]:
                if hw_sink and default_sink != hw_sink:
                    run_cmd(["pactl", "set-default-sink", hw_sink])
                    self.move_all_streams_to(hw_sink)
                self.mode = "bypassed"
                self.state_changed.emit("Speaker DSP Bypassed", False)
                return

            if hw_sink:
                run_cmd(["pactl", "set-sink-mute", hw_sink, "0"])
                run_cmd(["pactl", "set-sink-volume", hw_sink, "100%", "100%", "100%", "100%"])

            if force_routing or self.mode in ("headphones", "bypassed", "unknown"):
                if default_sink in ("", hw_sink, DSP_SINK_NAME):
                    run_cmd(["pactl", "set-default-sink", DSP_SINK_NAME])
                    self.move_all_streams_to(DSP_SINK_NAME)
                    default_sink = DSP_SINK_NAME
                self.mode = "speakers"

            if default_sink != DSP_SINK_NAME:
                self.state_changed.emit("External Output Active (DSP Paused)", False)
                return

            m = re.search(r"(\d+)%", run_cmd(["pactl", "get-sink-volume", DSP_SINK_NAME]))
            vol = float(m.group(1)) if m else 80.0

            if self.config["adaptive_volume"]:
                targets = interpolate_volume(vol)
            else:
                targets = {"dyn_gain": 0.0, "dyn_bass": 0.0, "dyn_voice": 0.0}

            if self.config["bass_boost"]:
                targets["dyn_bass"] += self.config["bass_db"]
            if self.config["voice_clarity"]:
                targets["dyn_voice"] += self.config["voice_db"]

            active_sub = self.config["sub_harm_pct"] if self.config["sub_harm_enabled"] else 0.0
            active_width = self.config["width_db"] if self.config["width_enabled"] else 0.0
            self.apply_dsp_params(targets["dyn_gain"], targets["dyn_bass"], targets["dyn_voice"], active_sub, active_width)
            self.state_changed.emit("DSP Active • 44.1 kHz / 32-bit Float", True)

    def start_listener(self):
        def _watch():
            while not self._stop_event.is_set():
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
                if not self._stop_event.is_set():
                    self.node_id = None
                    self._stop_event.wait(1.0)
                    self.sync(force_routing=True)

        t = threading.Thread(target=_watch, daemon=True)
        t.start()

    def stop(self):
        self._stop_event.set()


class ClickSlider(QSlider):
    """QSlider that jumps smoothly to the clicked tick position instead of page-jumping."""

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            ratio = event.position().x() / max(1, self.width())
            val = self.minimum() + round(ratio * (self.maximum() - self.minimum()))
            self.setValue(max(self.minimum(), min(self.maximum(), val)))
        super().mousePressEvent(event)


class ControlWindow(QDialog):
    """Persistent Wayland-compatible DSP Control Window (zero background polling)."""

    def __init__(self, controller, on_ui_sync):
        super().__init__()
        self.controller = controller
        self.on_ui_sync = on_ui_sync
        self.setWindowTitle(f"MacBook 12 Audio DSP v{APP_VERSION}")
        self.setWindowFlags(Qt.WindowType.Window)
        self.setMinimumWidth(340)

        root = QVBoxLayout(self)
        root.setSpacing(10)

        ctrl_box = QGroupBox("Speaker DSP Controls")
        ctrl_layout = QVBoxLayout(ctrl_box)
        ctrl_layout.setSpacing(8)

        self.cb_dsp = QCheckBox("Enable Speaker DSP (Master)")
        self.cb_adaptive = QCheckBox("Volume-Adaptive Equal-Loudness EQ")
        self.cb_dsp.toggled.connect(lambda c: self._toggle("dsp_enabled", c, True))
        self.cb_adaptive.toggled.connect(lambda c: self._toggle("adaptive_volume", c, False))
        ctrl_layout.addWidget(self.cb_dsp)
        ctrl_layout.addWidget(self.cb_adaptive)

        self.cb_bass, self.sl_bass = self._add_slider_row(
            ctrl_layout, "Bass Warmth (150 Hz)", "bass_boost", "bass_db", 0.0, 8.0, 0.5
        )
        self.cb_sub, self.sl_sub = self._add_slider_row(
            ctrl_layout, "Sub-Harmonic Bass (28-115 Hz -> 145-310 Hz)", "sub_harm_enabled", "sub_harm_pct", 0.0, 100.0, 5.0
        )
        self.cb_voice, self.sl_voice = self._add_slider_row(
            ctrl_layout, "Voice Clarity (2.8 kHz)", "voice_clarity", "voice_db", 0.0, 6.0, 0.5
        )
        self.cb_width, self.sl_width = self._add_slider_row(
            ctrl_layout, "Stereo Stage Widening (>350 Hz Outer)", "width_enabled", "width_db", 0.0, 7.5, 0.5
        )
        root.addWidget(ctrl_box)

        self.info_lbl = QLabel("CS4208 4-Channel TDM • 44.1 kHz / 32-bit Float")
        self.info_lbl.setStyleSheet("color: palette(mid); font-size: 11px;")
        self.info_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self.info_lbl)

        btn_row = QHBoxLayout()
        reset_btn = QPushButton("Reset Defaults")
        reset_btn.clicked.connect(self.reset_defaults)
        btn_row.addWidget(reset_btn)
        btn_row.addStretch()
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.hide)
        btn_row.addWidget(close_btn)
        root.addLayout(btn_row)

    def _add_slider_row(self, parent_layout, label_prefix, toggle_key, val_key, min_val, max_val, step_size):
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        parent_layout.addWidget(line)

        cb = QCheckBox(label_prefix)
        slider = ClickSlider(Qt.Orientation.Horizontal)
        slider.setRange(int(round(min_val / step_size)), int(round(max_val / step_size)))
        slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        slider.setTickInterval(1)
        slider.setSingleStep(1)
        slider.setPageStep(1)

        cb.toggled.connect(lambda c: self._toggle(toggle_key, c, False))
        slider.valueChanged.connect(lambda step: self._slide(toggle_key, val_key, step * step_size))

        parent_layout.addWidget(cb)
        parent_layout.addWidget(slider)
        return cb, slider

    def _toggle(self, key, checked, force_routing):
        self.controller.config[key] = checked
        self.controller.save_config()
        self.controller.sync(force_routing=force_routing)
        self.on_ui_sync()

    def _slide(self, toggle_key, val_key, val_db):
        self.controller.config[val_key] = val_db
        if val_db > 0.0 and not self.controller.config[toggle_key]:
            self.controller.config[toggle_key] = True
        self.controller.save_config()
        self.controller.sync(force_routing=False)
        self.on_ui_sync()

    def reset_defaults(self):
        self.controller.config.update(DEFAULT_CONFIG)
        self.controller.save_config()
        self.controller.sync(force_routing=True)
        self.on_ui_sync()

    def sync_widgets(self):
        cfg = self.controller.config
        pairs = [
            (self.cb_dsp, cfg["dsp_enabled"]),
            (self.cb_adaptive, cfg["adaptive_volume"]),
            (self.cb_bass, cfg["bass_boost"]),
            (self.cb_sub, cfg["sub_harm_enabled"]),
            (self.cb_voice, cfg["voice_clarity"]),
            (self.cb_width, cfg["width_enabled"]),
        ]
        for w, val in pairs:
            w.blockSignals(True)
            w.setChecked(val)
            w.blockSignals(False)

        self.cb_bass.setText(f"Bass Warmth (+{cfg['bass_db']:.1f} dB @ 150 Hz)")
        self.cb_sub.setText(f"Sub-Harmonic Bass ({cfg['sub_harm_pct']:.0f}% • 28-115 Hz)")
        self.cb_voice.setText(f"Voice Clarity (+{cfg['voice_db']:.1f} dB @ 2.8 kHz)")
        self.cb_width.setText(f"Stereo Stage Widening (+{cfg['width_db']:.1f} dB > 350 Hz)")

        for sl, key, step in [
            (self.sl_bass, "bass_db", 0.5),
            (self.sl_sub, "sub_harm_pct", 5.0),
            (self.sl_voice, "voice_db", 0.5),
            (self.sl_width, "width_db", 0.5),
        ]:
            sl.blockSignals(True)
            sl.setValue(int(round(cfg[key] / step)))
            sl.blockSignals(False)

    def showEvent(self, event):
        super().showEvent(event)
        self.sync_widgets()


class MacBookDspTray(QSystemTrayIcon):
    """System tray icon with dynamic toggle labels and persistent Control Window."""

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.controller = DspController()
        self.window = ControlWindow(self.controller, self.sync_all_ui)

        self.icon_active = self._load_icon("macbook12-dsp.svg", "audio-card")
        self.icon_off = self._load_icon("macbook12-dsp-off.svg", "audio-volume-muted")

        self.app.setWindowIcon(self.icon_active)
        self.window.setWindowIcon(self.icon_active)
        self.setIcon(self.icon_active)
        self.setToolTip(f"MacBook 12 Audio DSP v{APP_VERSION}")

        self.menu = QMenu()

        self.status_action = QAction(f"MacBook 12 DSP v{APP_VERSION} — Initializing...")
        self.status_action.setEnabled(False)
        self.menu.addAction(self.status_action)

        open_action = QAction("Open DSP Controls...")
        open_action.triggered.connect(self.open_window)
        self.menu.addAction(open_action)
        self.menu.addSeparator()

        self.act_dsp = self._make_toggle("Enable Speaker DSP", "dsp_enabled", force_routing=True)
        self.act_adaptive = self._make_toggle("Volume-Adaptive EQ", "adaptive_volume")
        self.act_bass = self._make_toggle("Bass Warmth", "bass_boost")
        self.act_sub = self._make_toggle("Sub-Harmonic Bass", "sub_harm_enabled")
        self.act_voice = self._make_toggle("Voice Clarity", "voice_clarity")
        self.act_width = self._make_toggle("Stereo Stage Widening", "width_enabled")

        self.menu.addSeparator()
        quit_action = QAction("Quit Tray Controller")
        quit_action.triggered.connect(self.quit_app)
        self.menu.addAction(quit_action)

        self.setContextMenu(self.menu)
        self.activated.connect(self.on_tray_click)
        self.controller.state_changed.connect(self.on_state_changed)

        self.sync_all_ui()
        self.show()
        QTimer.singleShot(1200, lambda: self.controller.sync(force_routing=True))
        self.controller.start_listener()

    def open_window(self):
        self.window.sync_widgets()
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def sync_all_ui(self):
        cfg = self.controller.config
        self.act_dsp.setChecked(cfg["dsp_enabled"])
        self.act_adaptive.setChecked(cfg["adaptive_volume"])
        self.act_bass.setChecked(cfg["bass_boost"])
        self.act_sub.setChecked(cfg["sub_harm_enabled"])
        self.act_voice.setChecked(cfg["voice_clarity"])
        self.act_width.setChecked(cfg["width_enabled"])

        self.act_bass.setText(f"Bass Warmth (+{cfg['bass_db']:.1f} dB)")
        self.act_sub.setText(f"Sub-Harmonic Bass ({cfg['sub_harm_pct']:.0f}%)")
        self.act_voice.setText(f"Voice Clarity (+{cfg['voice_db']:.1f} dB)")
        self.act_width.setText(f"Stereo Stage Widening (+{cfg['width_db']:.1f} dB)")
        self.window.sync_widgets()

    def _load_icon(self, filename, fallback_theme):
        icon_path = ICON_DIR / filename
        if icon_path.exists():
            return QIcon(str(icon_path))
        return QIcon.fromTheme(fallback_theme)

    def _make_toggle(self, label, key, force_routing=False):
        action = QAction(label)
        action.setCheckable(True)
        action.triggered.connect(lambda checked: self.on_toggle(key, checked, force_routing))
        self.menu.addAction(action)
        return action

    def on_toggle(self, key, checked, force_routing):
        self.controller.config[key] = checked
        self.controller.save_config()
        self.controller.sync(force_routing=force_routing)
        self.sync_all_ui()

    def on_tray_click(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            if self.window.isVisible():
                self.window.hide()
            else:
                self.open_window()

    def on_state_changed(self, status_text, is_active):
        self.status_action.setText(status_text)
        self.setToolTip(f"MacBook 12 DSP v{APP_VERSION}: {status_text}")
        self.setIcon(self.icon_active if is_active else self.icon_off)
        mode = self.controller.mode
        if mode == "headphones":
            self.window.info_lbl.setText("CS4208 Analog Headphones • DSP Bypassed")
        elif mode == "bypassed":
            self.window.info_lbl.setText("CS4208 4-Channel TDM • DSP Bypassed")
        elif is_active:
            self.window.info_lbl.setText("CS4208 4-Channel TDM • 44.1 kHz / 32-bit Float")
        else:
            self.window.info_lbl.setText("External Output • DSP Paused")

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
