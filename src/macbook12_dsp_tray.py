#!/usr/bin/env python3
"""
MacBook10,1 (12-inch Retina) PipeWire Speaker DSP & Tray Controller
Active 2-way PipeWire DSP (RL/RR inner LF woofers, FL/FR outer HF tweeters at 2250 Hz LR2),
post-dynamics In-DSP Master Volume, 4-anchor VarEQ adaptive loudness, & 4-Tab PyQt6 Mastering Console UI.
"""

from array import array
import json
import math
import re
import subprocess
import sys
import threading
from pathlib import Path

from PyQt6.QtCore import QObject, QPointF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFrame,
    QHBoxLayout, QLabel, QListWidget, QMenu, QPushButton,
    QSlider, QStackedWidget, QSystemTrayIcon, QTabWidget, QVBoxLayout, QWidget
)

# ==============================================================================
# 1. Constants, Hardware Identifiers & Sound Profiles
# ==============================================================================
APP_VERSION = "0.6.0"
DSP_SINK_NAME = "effect_input.macbook12_dsp"
DSP_MIC_NODE = "effect_input.macbook12_mic"
DSP_SOURCE_NAME = "effect_output.macbook12_mic"
HW_SOURCE_NAME = "alsa_input.pci-0000_00_1f.3.analog-stereo"
HW_SINK_PREFIX = "alsa_output.pci-0000_00_1f.3."
PORT_SPEAKERS = "analog-output-speaker"
PORT_HEADPHONES = "analog-output-headphones"

CONFIG_DIR = Path.home() / ".config" / "macbook12-dsp"
CONFIG_FILE = CONFIG_DIR / "config.json"
ICON_DIR = Path.home() / ".local" / "share" / "macbook12-dsp" / "assets"

# 8 Parametric EQ Bands in Ascending Order (Band 1 = Low Shelf, Bands 2-7 = Apple Tone2, Band 8 = High Shelf)
TONE2_APPLE = [
    [80.00,    0.707,  0.00],  # Band 1: User Low Shelf
    [148.99,   2.039, -2.03],  # Band 2: Apple Tone2
    [298.96,   2.275, -3.24],  # Band 3: Apple Tone2
    [411.17,   2.000,  2.50],  # Band 4: Apple Tone2
    [3119.27,  1.190,  2.12],  # Band 5: Apple Tone2
    [8320.31,  2.647, -1.50],  # Band 6: Apple Tone2
    [13351.23, 3.244, -2.00],  # Band 7: Apple Tone2
    [15000.00, 0.707,  0.00],  # Band 8: User High Shelf
]
ISO_8BAND_FLAT = [
    [63.0,   0.707, 0.0], [125.0,  1.414, 0.0], [250.0,  1.414, 0.0], [500.0,  1.414, 0.0],
    [1000.0, 1.414, 0.0], [2000.0, 1.414, 0.0], [4000.0, 1.414, 0.0], [8000.0, 0.707, 0.0],
]
TONE2_DISPLAY_ORDER = (0, 1, 2, 3, 4, 5, 6, 7)
EQ_COLORS = ("#14b8a6", "#f97316", "#eab308", "#22c55e", "#38bdf8", "#a855f7", "#ec4899", "#f43f5e")
GRID_F = (20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000)
_LOG_SPAN = math.log10(20000.0 / 20.0)
GRID_DB = (-6, 0, 6, 12)

TONE3_DRIVER_GAINS = (
    ("fl_e1", 5.50), ("fl_e2", -13.20), ("fl_e3", -8.94), ("fl_e4", 8.24), ("fl_e5", -4.50), ("fl_e6", -8.12),
    ("fr_e1", -2.83), ("fr_e2", 3.30), ("fr_e3", -11.95), ("fr_e4", -6.50),
    ("rl_e1", 2.64), ("rl_e2", 7.33), ("rl_e3", -4.04), ("rl_e4", 7.25), ("rl_e5", -3.02), ("rl_e6", -16.61), ("rl_e7", -10.26),
    ("rr_e1", -1.45), ("rr_e2", 6.17), ("rr_e3", -20.53), ("rr_e4", 3.50), ("rr_e5", 9.06), ("rr_e6", -11.30),
)

def _t2_with_gains(gains):
    return [[TONE2_APPLE[i][0], TONE2_APPLE[i][1], gains[i]] for i in range(8)]

STATIC_PROFILES = ["Apple-Like", "Music", "Movie", "Broadcast", "Workstation"]
ALL_PROFILES = STATIC_PROFILES + ["User 1", "User 2"]

_MB_APPLE = {"mb_xovers": [180.18, 1147.32, 6794.81], "mb_thr": [-22.46, -15.88, -15.04, -15.13], "mb_rat": [3.4, 2.8, 1.6, 1.8], "mb_mk": [3.0, 0.0, 1.1, 1.0]}
_MB_MUSIC = {"mb_xovers": [160.0, 1100.0, 6800.0], "mb_thr": [-19.0, -13.5, -13.5, -14.0], "mb_rat": [2.8, 2.2, 1.5, 1.6], "mb_mk": [2.5, 0.0, 0.8, 1.0]}
_MB_MOVIE = {"mb_xovers": [170.0, 1150.0, 6500.0], "mb_thr": [-27.0, -23.0, -22.5, -23.0], "mb_rat": [4.0, 3.5, 3.2, 3.0], "mb_mk": [3.5, 2.5, 3.5, 2.5]}
_MB_BCAST = {"mb_xovers": [200.0, 1250.0, 6500.0], "mb_thr": [-24.0, -20.0, -18.5, -20.0], "mb_rat": [3.8, 3.2, 2.5, 2.5], "mb_mk": [1.5, 2.5, 3.0, 1.5]}
_MB_FLAT  = {"mb_xovers": [180.18, 1147.32, 6794.81], "mb_thr": [-18.0, -18.0, -18.0, -18.0], "mb_rat": [2.0, 2.0, 2.0, 2.0], "mb_mk": [0.0, 0.0, 0.0, 0.0]}

PRESETS = {
    "Apple-Like": {"hpf_enabled": True, "hpf_freq": 55.0, "xo_enabled": True, "xo_freq": 2250.0, "tone3_enabled": True, "vareq_enabled": True, "width_enabled": False, "width_db": 3.0, "comp_enabled": True, "norm_enabled": True, "norm_thr": -12.0, "vareq_depth": 100.0, "virtbass_enabled": True, "virtbass_pct": 75.0, **_MB_APPLE, "tone2_bands": [list(b) for b in TONE2_APPLE]},
    "Music": {"hpf_enabled": True, "hpf_freq": 48.0, "xo_enabled": True, "xo_freq": 2250.0, "tone3_enabled": True, "vareq_enabled": True, "width_enabled": True, "width_db": 5.0, "comp_enabled": True, "norm_enabled": False, "norm_thr": -12.0, "vareq_depth": 85.0, "virtbass_enabled": True, "virtbass_pct": 90.0, **_MB_MUSIC, "tone2_bands": [[75.0, 0.707, 1.50], [148.99, 2.039, -1.00], [298.96, 2.275, -2.50], [411.17, 2.000, 2.25], [3119.27, 1.190, 2.25], [8320.31, 2.647, -0.50], [13351.23, 3.244, -1.25], [14000.0, 0.707, 1.50]]},
    "Movie": {"hpf_enabled": True, "hpf_freq": 50.0, "xo_enabled": True, "xo_freq": 2250.0, "tone3_enabled": True, "vareq_enabled": True, "width_enabled": True, "width_db": 7.5, "comp_enabled": True, "norm_enabled": True, "norm_thr": -15.0, "vareq_depth": 110.0, "virtbass_enabled": True, "virtbass_pct": 80.0, **_MB_MOVIE, "tone2_bands": [[70.0, 0.707, 2.50], [148.99, 2.039, -1.50], [280.0, 2.200, -3.50], [411.17, 2.000, 2.00], [3119.27, 1.190, 3.50], [8320.31, 2.647, -1.00], [13351.23, 3.244, -1.25], [14500.0, 0.707, 1.25]]},
    "Broadcast": {"hpf_enabled": True, "hpf_freq": 75.0, "xo_enabled": True, "xo_freq": 2250.0, "tone3_enabled": True, "vareq_enabled": False, "width_enabled": False, "width_db": 0.0, "comp_enabled": True, "norm_enabled": True, "norm_thr": -16.0, "vareq_depth": 100.0, "virtbass_enabled": True, "virtbass_pct": 20.0, **_MB_BCAST, "tone2_bands": [[85.0, 0.707, -2.00], [160.0, 2.000, -4.00], [300.0, 2.200, -2.50], [450.0, 2.000, 1.50], [3200.0, 1.300, 3.50], [8000.0, 2.400, -1.50], [13000.0, 3.000, -2.00], [12000.0, 0.707, 1.00]]},
    "Workstation": {"hpf_enabled": False, "hpf_freq": 20.0, "xo_enabled": True, "xo_freq": 2250.0, "tone3_enabled": False, "vareq_enabled": False, "width_enabled": False, "width_db": 0.0, "comp_enabled": False, "norm_enabled": False, "norm_thr": -12.0, "vareq_depth": 100.0, "virtbass_enabled": False, "virtbass_pct": 0.0, **_MB_FLAT, "tone2_bands": [list(b) for b in ISO_8BAND_FLAT]},
}

DEFAULT_CONFIG = {
    "dsp_enabled": True,
    "hpf_enabled": True,
    "hpf_freq": 55.0,
    "xo_enabled": True,
    "xo_freq": 2250.0,
    "mb_thr_off": 0.0,
    "mb_rat_mult": 1.0,
    "tone3_enabled": True,
    "mb_solo": [False, False, False, False],
    "mb_mute": [False, False, False, False],
    "mic_enabled": True,
    "mic_beam_mode": "Cardioid",
    "mic_hpf_enabled": True,
    "mic_hpf_freq": 80.0,
    "mic_tm_lo_en": True, "mic_tm_lo_db": 3.0,
    "mic_tm_hi_en": True, "mic_tm_hi_freq": 18500.0,
    "mic_eq_lo": 0.0, "mic_eq_lo_f": 160.0, "mic_eq_lo_q": 0.707,
    "mic_eq_mid": 0.0, "mic_eq_mid_f": 3150.0, "mic_eq_mid_q": 1.400,
    "mic_eq_hi": 0.0, "mic_eq_hi_f": 8000.0, "mic_eq_hi_q": 0.707,
    "mic_gate_enabled": False,
    "mic_gate_thr": -42.0,
    "mic_gate_range": -30.0,
    "mic_lvl_enabled": False,
    "mic_lim_enabled": False,
    "mic_plosive_sc": True,
    "mic_sib_sc": True,
    "mic_lvl_thr": -20.0,
    "mic_pk_thr": -12.0,
    "mic_pre_db": 0.0,
    "mic_out_enabled": True,
    "mic_gain_db": 0.0,
    "mic_brickwall_enabled": True,
    "active_profile": "Apple-Like",
    **PRESETS["Apple-Like"],
    "user_profiles": {
        "User 1": json.loads(json.dumps(PRESETS["Apple-Like"])),
        "User 2": json.loads(json.dumps(PRESETS["Workstation"])),
    },
}

# ==============================================================================
# 2. Subprocess Helpers & 4-Anchor VarEQ Equal-Loudness Math
# ==============================================================================
def run_cmd(cmd, check=False):
    try:
        return subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL).strip()
    except subprocess.CalledProcessError:
        if check:
            raise
        return ""

def compute_vareq(vol_pct, vareq_on, depth_pct=100.0):
    v = max(0.0, min(100.0, vol_pct)) / 100.0
    if not vareq_on:
        return 75.0, 115.0, 0.0, 200.0, 0.0, 0.0
    # Piecewise-linear interpolation across AID22 VarEQ 4 anchors (6.2%, 31.2%, 56.2%, 81.2% -> 100%)
    if v <= 0.062:
        hpf, lo_f, lo_db, mid_f, mid_db, hi_db = 55.0, 165.0, 16.0, 200.0, 0.0, 8.0
    elif v <= 0.312:
        t = (v - 0.062) / 0.250
        hpf    = 55.0
        lo_f   = 165.0 - 45.0 * t
        lo_db  = 16.0 - 9.5 * t
        mid_f  = 200.0
        mid_db = -2.0 * t
        hi_db  = 8.0 - 5.0 * t
    elif v <= 0.562:
        t = (v - 0.312) / 0.250
        hpf    = 55.0
        lo_f   = 120.0 - 15.0 * t
        lo_db  = 6.5 - 2.0 * t
        mid_f  = 200.0
        mid_db = -2.0
        hi_db  = 3.0 - 1.5 * t
    elif v <= 0.812:
        t = (v - 0.562) / 0.250
        hpf    = 55.0 + 15.0 * t
        lo_f   = 105.0
        lo_db  = 4.5 - 10.5 * t
        mid_f  = 200.0 + 30.0 * t
        mid_db = -2.0 + 0.5 * t
        hi_db  = 1.5 - 4.5 * t
    else:
        t = (v - 0.812) / 0.188
        hpf    = 70.0
        lo_f   = 105.0
        lo_db  = -6.0
        mid_f  = 230.0
        mid_db = -1.5
        hi_db  = -3.0 - 1.0 * t
    sc = max(0.0, min(1.5, depth_pct / 100.0))
    return hpf, lo_f, lo_db * sc, mid_f, mid_db * sc, hi_db * sc

# ==============================================================================
# 3. PipeWire Filter-Chain Controller & Event Listener
# ==============================================================================
class DspController(QObject):
    state_changed = pyqtSignal(str, bool)

    def __init__(self):
        super().__init__()
        self.config = self.load_config()
        self.node_id = None
        self.mic_node_id = None
        self._last_mic_param_str = ""
        self.mode = "unknown"
        self.last_vol = 65.0
        self.last_hpf = 60.3
        self.last_lo_db = 2.92
        self.last_hi_db = -0.08
        self.last_side_g = 0.0
        self._last_param_str = ""
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._ev_timer = None
        self._post_timer = None

    def load_config(self):
        cfg = json.loads(json.dumps(DEFAULT_CONFIG))
        try:
            if CONFIG_FILE.exists():
                raw = json.loads(CONFIG_FILE.read_text())
                for k, v in raw.items():
                    if k in cfg and k != "user_profiles":
                        if k == "tone2_bands" and isinstance(v, list) and (len(v) != 8 or abs(v[0][0] - 3119.27) < 5.0):
                            v = [list(b) for b in TONE2_APPLE]
                        cfg[k] = v
                if isinstance(raw.get("user_profiles"), dict):
                    for slot in ("User 1", "User 2"):
                        if isinstance(raw["user_profiles"].get(slot), dict):
                            cfg["user_profiles"][slot].update(raw["user_profiles"][slot])
                            tb = cfg["user_profiles"][slot].get("tone2_bands")
                            if not isinstance(tb, list) or len(tb) != 8 or abs(tb[0][0] - 3119.27) < 5.0:
                                base = "Workstation" if slot == "User 2" else "Apple-Like"
                                cfg["user_profiles"][slot] = json.loads(json.dumps(PRESETS[base]))
        except Exception:
            pass
        return cfg

    def save_config(self):
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            clean = {k: v for k, v in self.config.items() if not k.startswith("_")}
            CONFIG_FILE.write_text(json.dumps(clean, indent=2) + "\n")
        except Exception:
            pass

    def apply_profile(self, name):
        self.config["active_profile"] = name
        src = PRESETS.get(name) or self.config["user_profiles"].get(name)
        if src:
            for k, v in src.items():
                self.config[k] = [list(x) if isinstance(x, list) else x for x in v] if isinstance(v, list) else v
        self.save_config()
        self.sync(force_routing=False)

    def save_user_profile(self):
        slot = self.config["active_profile"]
        if slot in ("User 1", "User 2"):
            self.config["user_profiles"][slot] = {
                k: ([list(x) if isinstance(x, list) else x for x in self.config[k]] if isinstance(self.config[k], list) else self.config[k])
                for k in PRESETS["Apple-Like"]
            }
            self.save_config()

    def find_node_id_by_name(self, target_name):
        out = run_cmd(["pw-cli", "ls", "Node"])
        cid = None
        for line in out.splitlines():
            m = re.match(r"^\s*id\s+(\d+),", line)
            if m:
                cid = m.group(1)
            elif cid and target_name in line:
                return cid
        return None

    def find_filter_node_id(self):
        return self.find_node_id_by_name(DSP_SINK_NAME)

    def move_all_source_outputs_to(self, src_name):
        for line in run_cmd(["pactl", "list", "short", "source-outputs"]).splitlines():
            parts = line.split()
            if parts and "macbook12" not in line:
                run_cmd(["pactl", "move-source-output", parts[0], src_name])

    def get_hw_sink_and_port(self):
        out = run_cmd(["pactl", "list", "sinks"])
        cur, port = None, PORT_SPEAKERS
        for line in out.splitlines():
            if line.startswith("\tName: "):
                n = line.split(":", 1)[1].strip()
                cur = n if n.startswith(HW_SINK_PREFIX) else None
            elif cur and "Active Port:" in line:
                return cur, line.split(":", 1)[1].strip()
        return cur, port

    def move_all_streams_to(self, sink_name):
        for line in run_cmd(["pactl", "list", "short", "sink-inputs"]).splitlines():
            parts = line.split()
            if parts:
                run_cmd(["pactl", "move-sink-input", parts[0], sink_name])

    def apply_params(self, vol_pct):
        if not self.node_id:
            self.node_id = self.find_filter_node_id()
        if not self.node_id:
            return
        v_hpf, lo_f, lo_db, mid_f, mid_db, hi_db = compute_vareq(vol_pct, self.config["vareq_enabled"], float(self.config.get("vareq_depth", 100.0)))
        hpf = max(v_hpf, float(self.config.get("hpf_freq", 55.0))) if self.config.get("hpf_enabled", True) else 10.0
        xo_on = bool(self.config.get("xo_enabled", True))
        xo_f = float(self.config.get("xo_freq", 2250.0))
        hf_xo, lf_xo = (xo_f, xo_f) if xo_on else (120.0, 20000.0)
        self.last_vol, self.last_hpf, self.last_lo_db, self.last_hi_db = vol_pct, hpf, lo_db, hi_db

        lin_vol = 0.0 if vol_pct <= 0.5 else 3.5 * (10.0 ** ((-26.0 * (1.0 - (vol_pct / 100.0))) / 20.0))
        side_g = (0.85 * (max(0.0, min(12.0, self.config["width_db"])) / 12.0)) if self.config["width_enabled"] else 0.0
        self.last_side_g = side_g

        norm_wet = 1.00 if self.config["norm_enabled"] else 0.0
        vb_lin = ((max(0.0, min(100.0, self.config["virtbass_pct"])) / 100.0) * 0.45) if self.config.get("virtbass_enabled", True) else 0.0

        # Keep mvol post-dynamics for 32-bit float headroom, but offset Apple AID22 Comp thresholds
        # by -vol_db so Comp engages at the exact same acoustic level per volume tick as macOS.
        vol_db = -26.0 * (1.0 - (max(0.0, min(100.0, vol_pct)) / 100.0))
        comp_on = bool(self.config.get("comp_enabled", True))
        x1, x2, x3 = [float(v) for v in self.config.get("mb_xovers", [180.18, 1147.32, 6794.81])]
        thrs = [float(v) for v in self.config.get("mb_thr", [-22.46, -15.88, -15.04, -15.13])]
        rats = [float(v) for v in self.config.get("mb_rat", [3.4, 2.8, 1.6, 1.8])]
        mks = [float(v) for v in self.config.get("mb_mk", [3.0, 0.0, 1.1, 1.0])]
        solos = self.config.get("mb_solo", [False, False, False, False])
        mutes = self.config.get("mb_mute", [False, False, False, False])
        any_solo = any(solos)
        band_g = [0.71 if ((solos[i] if any_solo else not mutes[i])) else 0.0 for i in range(4)]
        mb_xo_str = (
            f'"mb1_lp1_L:Freq" {x1:.2f} "mb1_lp2_L:Freq" {x1:.2f} "mb1_lp1_R:Freq" {x1:.2f} "mb1_lp2_R:Freq" {x1:.2f} '
            f'"mb2_hp1_L:Freq" {x1:.2f} "mb2_hp2_L:Freq" {x1:.2f} "mb2_hp1_R:Freq" {x1:.2f} "mb2_hp2_R:Freq" {x1:.2f} '
            f'"mb2_lp1_L:Freq" {x2:.2f} "mb2_lp2_L:Freq" {x2:.2f} "mb2_lp1_R:Freq" {x2:.2f} "mb2_lp2_R:Freq" {x2:.2f} '
            f'"mb3_hp1_L:Freq" {x2:.2f} "mb3_hp2_L:Freq" {x2:.2f} "mb3_hp1_R:Freq" {x2:.2f} "mb3_hp2_R:Freq" {x2:.2f} '
            f'"mb3_lp1_L:Freq" {x3:.2f} "mb3_lp2_L:Freq" {x3:.2f} "mb3_lp1_R:Freq" {x3:.2f} "mb3_lp2_R:Freq" {x3:.2f} '
            f'"mb4_hp1_L:Freq" {x3:.2f} "mb4_hp2_L:Freq" {x3:.2f} "mb4_hp1_R:Freq" {x3:.2f} "mb4_hp2_R:Freq" {x3:.2f}'
        )
        mb_sum_str = " ".join(f'"mb_sum_L:Gain {i+1}" {band_g[i]:.2f} "mb_sum_R:Gain {i+1}" {band_g[i]:.2f}' for i in range(4))
        mb_params = mb_xo_str + " " + mb_sum_str + " " + " ".join(
            f'"mb{i+1}_sc4:Threshold level (dB)" {max(-40.0, min(0.0, thrs[i] - vol_db)):.2f} "mb{i+1}_sc4:Ratio (1:n)" {rats[i]:.2f} "mb{i+1}_sc4:Makeup gain (dB)" {mks[i]:.2f}'
            for i in range(4)
        )
        dry_g, wet_g = (0.0, 1.0) if comp_on else (1.0, 0.0)

        parts = [
            f'"norm_sc4:Threshold level (dB)" {float(self.config.get("norm_thr", -12.0)):.1f} "norm_mix_L:Gain 1" {1.0 - norm_wet:.3f} "norm_mix_L:Gain 2" {norm_wet:.3f}',
            f'"norm_mix_R:Gain 1" {1.0 - norm_wet:.3f} "norm_mix_R:Gain 2" {norm_wet:.3f}',
            f'"hp1_L:Freq" {hpf:.2f} "hp1_R:Freq" {hpf:.2f} "fl_xo1:Freq" {hf_xo:.1f} "fr_xo1:Freq" {hf_xo:.1f} "rl_xo1:Freq" {lf_xo:.1f} "rr_xo1:Freq" {lf_xo:.1f}',
            f'"vb_add_L:Gain 2" {vb_lin:.4f} "vb_add_R:Gain 2" {vb_lin:.4f}',
            f'"vareq_lo_L:Freq" {lo_f:.2f} "vareq_lo_R:Freq" {lo_f:.2f} "vareq_lo_L:Gain" {lo_db:.3f} "vareq_lo_R:Gain" {lo_db:.3f}',
            f'"vareq_mid_L:Freq" {mid_f:.2f} "vareq_mid_R:Freq" {mid_f:.2f} "vareq_mid_L:Gain" {mid_db:.3f} "vareq_mid_R:Gain" {mid_db:.3f}',
            f'"vareq_hi_L:Gain" {hi_db:.3f} "vareq_hi_R:Gain" {hi_db:.3f}',
            f'"comp_mix_L:Gain 1" {dry_g:.1f} "comp_mix_L:Gain 2" {wet_g:.1f}',
            f'"comp_mix_R:Gain 1" {dry_g:.1f} "comp_mix_R:Gain 2" {wet_g:.1f}',
            mb_params,
            f'"sum_FL:Gain 2" {side_g:.4f} "sum_FR:Gain 2" {-side_g:.4f}',
            f'"cf_hf_sc4:Threshold level (dB)" {max(-40.0, min(0.0, -12.50 - vol_db)):.2f}',
            f'"buzz_lf_sc4:Threshold level (dB)" {max(-40.0, min(0.0, -6.18 - vol_db)):.2f}',
            f'"vol_FL:Gain 1" {lin_vol:.5f} "vol_FR:Gain 1" {lin_vol:.5f}',
            f'"vol_RL:Gain 1" {lin_vol:.5f} "vol_RR:Gain 1" {lin_vol:.5f}',
        ]
        t3_en = bool(self.config.get("tone3_enabled", True))
        parts.append(" ".join(f'"{n}:Gain" {g if t3_en else 0.0:.2f}' for n, g in TONE3_DRIVER_GAINS))
        for idx, (freq, q_val, gain) in enumerate(self.config["tone2_bands"], start=1):
            parts.append(
                f'"t2_{idx}_L:Freq" {freq:.2f} "t2_{idx}_L:Q" {q_val:.3f} "t2_{idx}_L:Gain" {gain:.2f} '
                f'"t2_{idx}_R:Freq" {freq:.2f} "t2_{idx}_R:Q" {q_val:.3f} "t2_{idx}_R:Gain" {gain:.2f}'
            )

        param_str = " ".join(parts)
        if param_str == self._last_param_str:
            return
        try:
            run_cmd(["pw-cli", "set-param", str(self.node_id), "Props", f"{{ params = [ {param_str} ] }}"], check=True)
            self._last_param_str = param_str
        except subprocess.CalledProcessError:
            self.node_id = None
            self._last_param_str = ""

    def apply_mic_params(self):
        if not self.mic_node_id:
            self.mic_node_id = self.find_node_id_by_name(DSP_MIC_NODE)
        if not self.mic_node_id:
            return
        bm = self.config.get("mic_beam_mode", "Cardioid")
        g1, g2, prox = (1.0, -1.0, 12.0) if bm == "Cardioid" else ((1.0, -0.63, 9.5) if bm == "Supercardioid" else (0.5, 0.5, 0.0))
        hpf = float(self.config.get("mic_hpf_freq", 80.0)) if self.config.get("mic_hpf_enabled", True) else 20.0
        tm_lo = bool(self.config.get("mic_tm_lo_en", True))
        tm_lo_g = float(self.config.get("mic_tm_lo_db", 3.0)) if tm_lo else 0.0
        tm_hi = bool(self.config.get("mic_tm_hi_en", True))
        tm_hi_f = float(self.config.get("mic_tm_hi_freq", 18500.0))
        elo, flo, qlo = float(self.config.get("mic_eq_lo", 0.0)), float(self.config.get("mic_eq_lo_f", 160.0)), float(self.config.get("mic_eq_lo_q", 1.200))
        emid, fmid, qmid = float(self.config.get("mic_eq_mid", 0.0)), float(self.config.get("mic_eq_mid_f", 3150.0)), float(self.config.get("mic_eq_mid_q", 1.400))
        ehi, fhi, qhi = float(self.config.get("mic_eq_hi", 0.0)), float(self.config.get("mic_eq_hi_f", 8000.0)), 0.707
        gate_on = bool(self.config.get("mic_gate_enabled", False))
        gate_thr = float(self.config.get("mic_gate_thr", -42.0))
        gate_rng = float(self.config.get("mic_gate_range", -30.0))
        lvl_on = bool(self.config.get("mic_lvl_enabled", False))
        lim_on = bool(self.config.get("mic_lim_enabled", False))
        lvl_thr = float(self.config.get("mic_lvl_thr", -20.0))
        pk_thr = float(self.config.get("mic_pk_thr", -12.0))
        pl_sc = 130.0 if self.config.get("mic_plosive_sc", True) else 20.0
        sib_sc = 6.0 if self.config.get("mic_sib_sc", True) else 0.0
        pre_lin = 10.0 ** (max(0.0, float(self.config.get("mic_pre_db", 0.0))) / 20.0)
        out_lin = (10.0 ** (max(0.0, float(self.config.get("mic_gain_db", 0.0))) / 20.0)) if self.config.get("mic_out_enabled", True) else 1.0
        p_str = (
            f'"mic_hp_FL:Freq" {hpf:.1f} "mic_hp_FR:Freq" {hpf:.1f} "mic_pre_FL:Gain 1" {pre_lin:.4f} "mic_pre_FR:Gain 1" {pre_lin:.4f} '
            f'"mic_beam:Gain 1" {g1:.3f} "mic_beam:Gain 2" {g2:.3f} "mic_prox:Gain" {prox:.2f} '
            f'"mic_tm_lo:Gain" {tm_lo_g:.2f} "mic_tm_hi:Freq" {tm_hi_f:.1f} "mic_tm_hi:Gain" {-22.0 if tm_hi else 0.0:.2f} '
            f'"mic_eq_lo:Freq" {flo:.1f} "mic_eq_lo:Gain" {elo:.2f} "mic_eq_lo:Q" {qlo:.3f} "mic_eq_mid:Freq" {fmid:.1f} "mic_eq_mid:Gain" {emid:.2f} "mic_eq_mid:Q" {qmid:.3f} "mic_eq_hi:Freq" {fhi:.1f} "mic_eq_hi:Gain" {ehi:.2f} "mic_eq_hi:Q" {qhi:.3f} '
            f'"mic_gate:Threshold (dB)" {gate_thr:.1f} "mic_gate:Range (dB)" {gate_rng:.1f} "mic_gate:Output select (-1 = key listen, 0 = gate, 1 = bypass)" {0 if gate_on else 1} "mic_lvl_sc1:Freq" {pl_sc:.1f} "mic_lvl_sc2:Freq" {pl_sc:.1f} "mic_pk_sc:Gain" {sib_sc:.1f} "mbv_c1:Threshold level (dB)" {lvl_thr:.1f} "mbv_c2:Threshold level (dB)" {lvl_thr:.1f} "mbv_c3:Threshold level (dB)" {lvl_thr - 2.0:.1f} "mic_pk:Threshold level (dB)" {pk_thr:.1f} '
            f'"mic_lmix:Gain 1" {0.0 if lvl_on else 1.0:.1f} "mic_lmix:Gain 2" {1.0 if lvl_on else 0.0:.1f} '
            f'"mic_pmix:Gain 1" {0.0 if lim_on else 1.0:.1f} "mic_pmix:Gain 2" {1.0 if lim_on else 0.0:.1f} '
            f'"mic_gain:Gain 1" {out_lin:.4f} "mic_lim:Limit (dB)" {-1.5 if self.config.get("mic_brickwall_enabled", True) else 0.0:.1f}'
        )
        if p_str == self._last_mic_param_str:
            return
        try:
            run_cmd(["pw-cli", "set-param", str(self.mic_node_id), "Props", f"{{ params = [ {p_str} ] }}"], check=True)
            self._last_mic_param_str = p_str
        except subprocess.CalledProcessError:
            self.mic_node_id = None
            self._last_mic_param_str = ""

    def sync_mic(self, force_routing=False):
        if force_routing:
            run_cmd(["amixer", "-c", "0", "sset", "Internal Mic Boost", "2"])
            run_cmd(["amixer", "-c", "0", "sset", "Capture", "63", "cap"])
        def_src = run_cmd(["pactl", "get-default-source"])
        if not self.config.get("mic_enabled", True):
            if def_src != HW_SOURCE_NAME:
                run_cmd(["pactl", "set-default-source", HW_SOURCE_NAME])
                self.move_all_source_outputs_to(HW_SOURCE_NAME)
            return
        for ch in ("FL", "FR"):
            run_cmd(["pw-link", f"{HW_SOURCE_NAME}:capture_{ch}", f"{DSP_MIC_NODE}:input_{ch}"])
        if force_routing or def_src in ("", HW_SOURCE_NAME, DSP_SOURCE_NAME):
            if def_src != DSP_SOURCE_NAME:
                run_cmd(["pactl", "set-default-source", DSP_SOURCE_NAME])
                self.move_all_source_outputs_to(DSP_SOURCE_NAME)
        self.apply_mic_params()

    def get_telemetry(self):
        clients = []
        cur_app, cur_fmt = "", ""
        for line in run_cmd(["pactl", "list", "sink-inputs"]).splitlines():
            s = line.strip()
            if s.startswith("Sample Specification:"):
                cur_fmt = s.split(":", 1)[1].strip()
            elif s.startswith("application.name = "):
                cur_app = s.split("=", 1)[1].strip().strip('"')
                if cur_app and "pipewire" not in cur_app.lower():
                    clients.append(f"  • {cur_app} ({cur_fmt})")
        client_str = "\n".join(clients) if clients else "  • Idle (No active client streams)"
        if not self.mic_node_id:
            self.mic_node_id = self.find_node_id_by_name(DSP_MIC_NODE)
        hw_sink, port = self.get_hw_sink_and_port()
        jack = "Speakers (CS4208 4-Ch TDM)" if port == PORT_SPEAKERS else "Analog Headphones (Bypassed)"
        lin_v = 0.0 if self.last_vol <= 0.5 else 3.5 * (10.0 ** ((-26.0 * (1.0 - (self.last_vol / 100.0))) / 20.0))
        return {
            "path": (
                f"Active Client Streams:\n{client_str}\n\n"
                f"DSP Input Node:  {DSP_SINK_NAME} (ID {self.node_id or 'N/A'} • 2ch F32LE 44100 Hz)\n"
                f"DSP Output Node: effect_output.macbook12_dsp (4ch F32LE 44100 Hz)\n"
                f"Mic Output Node: {DSP_SOURCE_NAME if self.config.get('mic_enabled', True) else HW_SOURCE_NAME} ({'1ch MONO F32LE' if self.config.get('mic_enabled', True) else '2ch Raw FL/FR Bypass'})\n"
                f"Hardware Target: {hw_sink or 'CS4208'} ({jack})"
            ),
            "dsp": (
                f"Active Profile:       {self.config['active_profile']}\n"
                f"System Volume:        {self.last_vol:.0f}%  (Post-Dynamics Gain: {lin_v:.2f}x / +10.9 dB Max)\n"
                f"VarEQ Cutoff & Curve: {self.last_hpf:.1f} Hz HPF | Low {self.last_lo_db:+.2f} dB | High {self.last_hi_db:+.2f} dB\n"
                f"Active 2-Way Split:   {'2250 Hz' if self.config.get('xo_enabled', True) and self.config.get('xo_freq', 2250.0) == 2250.0 else (f"{self.config.get('xo_freq', 2250.0):.0f} Hz" if self.config.get('xo_enabled', True) else "Full-Range Parallel")} LR2\n"
                f"HF Outer Stage Mix:   ±{self.last_side_g:.3f}\n"
                f"Mic Capture DSP:      {'Active' if self.config.get('mic_enabled', True) else 'Bypassed'} • {self.config.get('mic_beam_mode', 'Cardioid')} (Internal Array) • AGC {'On' if self.config.get('mic_lvl_enabled', False) else 'Off'} • Limiter {'On' if self.config.get('mic_lim_enabled', False) else 'Off'}"
            ),
            "hw": (
                f"Codec & Topology:     Cirrus Logic CS4208 • FL (HF) | RL (LF) — RR (LF) | FR (HF)\n"
                f"Active Output Port:   {jack}\n"
                f"Hardware Sink Lock:   100% (0 dBFS Unity Gain)\n"
                f"Driver Protection:    -1.5 dBFS Brickwall Limiters • 0.24s Release"
            ),
        }

    def sync(self, force_routing=False):
        with self._lock:
            if force_routing or self.mode == "unknown":
                self.sync_mic(force_routing=force_routing)
            hw_sink, port = self.get_hw_sink_and_port()
            default_sink = run_cmd(["pactl", "get-default-sink"])

            if port == PORT_HEADPHONES and hw_sink:
                if default_sink != hw_sink:
                    run_cmd(["pactl", "set-default-sink", hw_sink])
                    self.move_all_streams_to(hw_sink)
                self.mode = "headphones"
                self.state_changed.emit("Headphones Bypass", False)
                return

            if not self.config["dsp_enabled"]:
                if hw_sink and default_sink != hw_sink:
                    run_cmd(["pactl", "set-default-sink", hw_sink])
                    self.move_all_streams_to(hw_sink)
                self.mode = "bypassed"
                self.state_changed.emit("Off", False)
                return

            if hw_sink:
                dsp_muted = "yes" in run_cmd(["pactl", "get-sink-mute", DSP_SINK_NAME]).lower()
                run_cmd(["pactl", "set-sink-mute", hw_sink, "1" if dsp_muted else "0"])
                run_cmd(["pactl", "set-sink-volume", hw_sink, "100%", "100%", "100%", "100%"])

            if force_routing or self.mode in ("headphones", "bypassed", "unknown"):
                if default_sink in ("", hw_sink, DSP_SINK_NAME):
                    run_cmd(["pactl", "set-default-sink", DSP_SINK_NAME])
                    self.move_all_streams_to(DSP_SINK_NAME)
                    default_sink = DSP_SINK_NAME
                self.mode = "speakers"

            if default_sink != DSP_SINK_NAME:
                self.state_changed.emit("External Output", False)
                return

            m = re.search(r"(\d+)%", run_cmd(["pactl", "get-sink-volume", DSP_SINK_NAME]))
            vol = float(m.group(1)) if m else 75.0
            self.apply_params(vol)
            self.state_changed.emit(self.config["active_profile"], True)

    def start_listener(self):
        def _watch():
            while not self._stop_event.is_set():
                proc = subprocess.Popen(["pactl", "subscribe"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
                try:
                    for line in proc.stdout:
                        if self._stop_event.is_set():
                            break
                        if "on sink" in line or "on card" in line or "on server" in line:
                            is_card = ("on card" in line or "on server" in line)
                            is_route = is_card or ("new" in line) or ("remove" in line)
                            if is_card:
                                self.node_id = None; self.mic_node_id = None
                                self._last_param_str = ""; self._last_mic_param_str = ""
                            if self._ev_timer:
                                self._ev_timer.cancel()
                            self._ev_timer = threading.Timer(0.08, lambda r=is_route: self.sync(force_routing=r))
                            self._ev_timer.daemon = True; self._ev_timer.start()
                            if is_card:
                                if self._post_timer:
                                    self._post_timer.cancel()
                                self._post_timer = threading.Timer(0.38, lambda: self.sync(force_routing=True))
                                self._post_timer.daemon = True; self._post_timer.start()
                finally:
                    proc.terminate()
                if not self._stop_event.is_set():
                    self.node_id = None
                    self.mic_node_id = None
                    self._last_param_str = ""
                    self._last_mic_param_str = ""
                    self._stop_event.wait(1.0)
                    self.sync(force_routing=True)

        threading.Thread(target=_watch, daemon=True).start()

    def stop(self):
        self._stop_event.set()

# ==============================================================================
# 4. PyQt6 Control Window & System Tray UI
# ==============================================================================
class ClickSlider(QSlider):
    def __init__(self, orientation=Qt.Orientation.Horizontal):
        super().__init__(orientation)
        if orientation == Qt.Orientation.Horizontal:
            self.setFixedHeight(16)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self.orientation() == Qt.Orientation.Horizontal:
                ratio = (event.position().x() - 4.0) / max(1.0, self.width() - 8.0)
            else:
                ratio = 1.0 - (event.position().y() / max(1, self.height()))
            val = self.minimum() + round(ratio * (self.maximum() - self.minimum()))
            self.setValue(max(self.minimum(), min(self.maximum(), val)))
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton and self.orientation() == Qt.Orientation.Horizontal:
            ratio = (event.position().x() - 4.0) / max(1.0, self.width() - 8.0)
            val = self.minimum() + round(ratio * (self.maximum() - self.minimum()))
            self.setValue(max(self.minimum(), min(self.maximum(), val)))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def paintEvent(self, event):
        if self.orientation() != Qt.Orientation.Horizontal:
            return super().paintEvent(event)
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        x0, w, y0, bh = 3, max(1, self.width() - 6), (self.height() - 7) // 2, 7
        span = max(1, self.maximum() - self.minimum())
        frac = max(0.0, min(1.0, (self.value() - self.minimum()) / span))
        en = self.isEnabled()
        p.setPen(QPen(QColor("#262b36" if en else "#1e222b"), 1))
        p.setBrush(QColor("#14171f"))
        p.drawRoundedRect(x0, y0, w, bh, 3, 3)
        fw = int(round(w * frac))
        if fw > 0:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#38bdf8" if en else "#334155"))
            p.drawRoundedRect(x0 + 1, y0 + 1, max(1, fw - 1), bh - 2, 2, 2)
        cx = x0 + fw
        p.setPen(QPen(QColor("#f8fafc" if en else "#64748b"), 2))
        p.drawLine(cx, y0 - 2, cx, y0 + bh + 2)

def _set_quiet(w, setter, val):
    w.blockSignals(True)
    setter(val)
    w.blockSignals(False)

def _hline():
    f = QFrame(); f.setFrameShape(QFrame.Shape.HLine); f.setFrameShadow(QFrame.Shadow.Sunken); return f

def _vline():
    f = QFrame(); f.setFrameShape(QFrame.Shape.VLine); f.setFrameShadow(QFrame.Shadow.Sunken); return f

def _hdr(text):
    l = QLabel(text.upper())
    l.setStyleSheet("color: palette(mid); font-size: 10px; font-weight: 700; letter-spacing: 0.9px;")
    return l

_PLOT_GRID = tuple(
    (i / 140.0, math.cos(2.0 * math.pi * f / 44100.0), math.sin(2.0 * math.pi * f / 44100.0),
     math.cos(4.0 * math.pi * f / 44100.0), math.sin(4.0 * math.pi * f / 44100.0))
    for i, f in enumerate(20.0 * ((20000.0 / 20.0) ** (k / 140.0)) for k in range(141))
)

def _bq_db_trig(kind, c1, s1, c2, s2, f0, q, g, fs=44100.0):
    w0 = 2.0 * math.pi * f0 / fs; cw, sw = math.cos(w0), math.sin(w0); al = sw / (2.0 * max(0.05, q)); A = 10.0 ** (g / 40.0)
    if kind == "pk": b0, b1, b2, a0, a1, a2 = 1 + al * A, -2 * cw, 1 - al * A, 1 + al / A, -2 * cw, 1 - al / A
    elif kind == "hp": b0, b1, b2, a0, a1, a2 = (1 + cw) / 2, -(1 + cw), (1 + cw) / 2, 1 + al, -2 * cw, 1 - al
    else:
        sq = 2.0 * math.sqrt(A) * al; s = -1.0 if kind == "ls" else 1.0
        b0 = A * ((A + 1) + s * (A - 1) * cw + sq); b1 = -2.0 * s * A * ((A - 1) + s * (A + 1) * cw); b2 = A * ((A + 1) + s * (A - 1) * cw - sq)
        a0 = (A + 1) - s * (A - 1) * cw + sq; a1 = 2.0 * s * ((A - 1) - s * (A + 1) * cw); a2 = (A + 1) - s * (A - 1) * cw - sq
    nr, ni = b0 + b1 * c1 + b2 * c2, -(b1 * s1 + b2 * s2)
    dr, di = a0 + a1 * c1 + a2 * c2, -(a1 * s1 + a2 * s2)
    return 10.0 * math.log10(max(1e-24, (nr * nr + ni * ni) / max(1e-24, dr * dr + di * di)))

def _vareq_resp_trig(c1, s1, c2, s2, vol_pct, vareq_on, depth_pct=100.0):
    hpf, lo_f, lo_db, mid_f, mid_db, hi_db = compute_vareq(vol_pct, vareq_on, depth_pct)
    return _bq_db_trig("hp", c1, s1, c2, s2, hpf, 0.707, 0.0) + _bq_db_trig("ls", c1, s1, c2, s2, lo_f, 1.25, lo_db) + _bq_db_trig("pk", c1, s1, c2, s2, mid_f, 1.60, mid_db) + _bq_db_trig("hs", c1, s1, c2, s2, 8000.0, 0.707, hi_db)

class ScaleBar(QWidget):
    def __init__(self, slider, lo, hi, marks):
        super().__init__()
        self.sl, self.lo, self.hi, self.marks = slider, lo, hi, marks
        self.setFixedHeight(13)

    def paintEvent(self, _):
        p = QPainter(self); p.setFont(QFont("Sans", 7))
        x0, x1 = 4.0, max(5.0, self.width() - 4.0)
        n = len(self.marks)
        for idx, (val, txt) in enumerate(self.marks):
            x = round(x0 + (x1 - x0) * ((val - self.lo) / max(1e-6, self.hi - self.lo)))
            p.setPen(QColor("#475569")); p.drawLine(x, 0, x, 3)
            p.setPen(QColor("#94a3b8"))
            if idx == 0:
                p.drawText(max(0, x - 2), 3, 44, 10, Qt.AlignmentFlag.AlignLeft, txt)
            elif idx == n - 1:
                p.drawText(min(self.width() - 44, x - 42), 3, 44, 10, Qt.AlignmentFlag.AlignRight, txt)
            else:
                p.drawText(x - 22, 3, 44, 10, Qt.AlignmentFlag.AlignCenter, txt)

class EqCanvas(QWidget):
    def __init__(self, ctrl, on_change):
        super().__init__(); self.ctrl, self.on_change, self.sel_disp, self.dragging, self.active_param = ctrl, on_change, 0, None, "gain"
        self.setMinimumHeight(145)
    def _r(self): return 36, 6, self.width() - 46, self.height() - 22
    def _fx(self, f): l, _, w, _ = self._r(); return l + w * (math.log10(max(20.0, min(20000.0, f)) / 20.0) / _LOG_SPAN)
    def _xf(self, x): l, _, w, _ = self._r(); return 20.0 * ((20000.0 / 20.0) ** max(0.0, min(1.0, (x - l) / max(1, w))))
    def _dy(self, d): _, t, _, h = self._r(); return t + h * ((12.0 - max(-6.0, min(12.0, d))) / 18.0)
    def _yd(self, y): _, t, _, h = self._r(); return 12.0 - max(0.0, min(1.0, (y - t) / max(1, h))) * 18.0
    def selected_slot(self): return TONE2_DISPLAY_ORDER[self.sel_disp]
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            bands = self.ctrl.config["tone2_bands"]
            best = min(range(8), key=lambda di: math.hypot(e.position().x() - self._fx(bands[TONE2_DISPLAY_ORDER[di]][0]), e.position().y() - self._dy(bands[TONE2_DISPLAY_ORDER[di]][2])))
            slot = TONE2_DISPLAY_ORDER[best]
            if math.hypot(e.position().x() - self._fx(bands[slot][0]), e.position().y() - self._dy(bands[slot][2])) < 18:
                self.sel_disp = self.dragging = best; self.on_change(commit=False); self.update()
    def mouseMoveEvent(self, e):
        if self.dragging is not None:
            b = self.ctrl.config["tone2_bands"][TONE2_DISPLAY_ORDER[self.dragging]]
            b[0] = round(self._xf(e.position().x()), 1); b[2] = max(-12.0, min(12.0, round(self._yd(e.position().y()) * 4.0) / 4.0))
            self.on_change(commit=True); self.update()
    def mouseReleaseEvent(self, _): self.dragging = None
    def wheelEvent(self, e):
        b = self.ctrl.config["tone2_bands"][self.selected_slot()]
        step = 1 if e.angleDelta().y() > 0 else -1
        slot = self.selected_slot()
        param = "gain" if (self.active_param == "q" and slot in (0, 7)) else self.active_param
        if param == "freq":
            b[0] = round(max(20.0, min(20000.0, b[0] * (1.03 if step > 0 else 1.0 / 1.03))), 1)
        elif param == "gain":
            b[2] = max(-12.0, min(12.0, round((b[2] + 0.25 * step) * 4.0) / 4.0))
        else:
            b[1] = max(0.10, min(10.0, round(b[1] + 0.15 * step, 2)))
        self.on_change(commit=True); self.update()
    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); l, t, w, h = self._r()
        p.fillRect(self.rect(), QColor("#111318")); p.fillRect(l, t, w, h, QColor("#171a21")); p.setFont(QFont("Sans", 8))
        for f in GRID_F:
            x = int(self._fx(f)); p.setPen(QPen(QColor("#262b36"), 1)); p.drawLine(x, t, x, t + h)
            p.setPen(QColor("#8b95a5")); p.drawText(x - 15, t + h + 3, 30, 14, Qt.AlignmentFlag.AlignCenter, f"{f // 1000}k" if f >= 1000 else str(f))
        for db in GRID_DB:
            y = int(self._dy(db)); p.setPen(QPen(QColor("#3b4252" if db == 0 else "#262b36"), 1.5 if db == 0 else 1)); p.drawLine(l, y, l + w, y)
            p.setPen(QColor("#8b95a5")); p.drawText(2, y - 7, 30, 14, Qt.AlignmentFlag.AlignRight, f"{db:+d}")
        bands = self.ctrl.config["tone2_bands"]
        for di, slot in enumerate(TONE2_DISPLAY_ORDER):
            f0, q, g = bands[slot]
            if abs(g) < 0.05 and di != self.sel_disp: continue
            path = QPainterPath()
            for j, (u, c1, s1, c2, s2) in enumerate(_PLOT_GRID):
                q_eff = 0.707 if slot in (0, 7) else q
                pt = QPointF(l + w * u, self._dy(_bq_db_trig("ls" if slot == 0 else ("hs" if slot == 7 else "pk"), c1, s1, c2, s2, f0, q_eff, g))); path.moveTo(pt) if j == 0 else path.lineTo(pt)
            c = QColor(EQ_COLORS[di]); c.setAlpha(165 if di == self.sel_disp else 65); p.setPen(QPen(c, 1.5)); p.drawPath(path)
        vp, tp, fp = QPainterPath(), QPainterPath(), QPainterPath(); fp.moveTo(l, self._dy(0.0))
        for j, (u, c1, s1, c2, s2) in enumerate(_PLOT_GRID):
            t2 = sum(_bq_db_trig("ls" if ib == 0 else ("hs" if ib == 7 else "pk"), c1, s1, c2, s2, f0, 0.707 if ib in (0, 7) else q, g) for ib, (f0, q, g) in enumerate(bands)); vd = _vareq_resp_trig(c1, s1, c2, s2, self.ctrl.last_vol, self.ctrl.config["vareq_enabled"], float(self.ctrl.config.get("vareq_depth", 100.0))); x = l + w * u
            yv, yt = self._dy(vd), self._dy(t2 + vd)
            vp.moveTo(QPointF(x, yv)) if j == 0 else vp.lineTo(QPointF(x, yv)); tp.moveTo(QPointF(x, yt)) if j == 0 else tp.lineTo(QPointF(x, yt)); fp.lineTo(QPointF(x, yt))
        fp.lineTo(l + w, self._dy(0.0)); gr = QLinearGradient(0, t, 0, t + h); gr.setColorAt(0.0, QColor(56, 189, 248, 58)); gr.setColorAt(1.0, QColor(244, 63, 94, 42))
        p.fillPath(fp, gr)
        dp = QPainterPath()
        hpf_now = self.ctrl.last_hpf
        hpf_on = bool(self.ctrl.config.get("hpf_enabled", True))
        for j, (u, c1, s1, c2, s2) in enumerate(_PLOT_GRID):
            lf_prot = (_bq_db_trig("hp", c1, s1, c2, s2, hpf_now, 0.707, 0.0) + 2.0 * _bq_db_trig("hp", c1, s1, c2, s2, 70.0, 0.707, 0.0)) if hpf_on else 0.0
            hf_prot = _bq_db_trig("pk", c1, s1, c2, s2, 9250.0, 2.376, -4.0) + _bq_db_trig("hs", c1, s1, c2, s2, 16500.0, 0.707, -9.0)
            yd = self._dy(lf_prot + hf_prot)
            dp.moveTo(QPointF(l + w * u, yd)) if j == 0 else dp.lineTo(QPointF(l + w * u, yd))
        p.setPen(QPen(QColor("#64748b"), 1.2, Qt.PenStyle.DotLine)); p.drawPath(dp)
        p.setPen(QPen(QColor("#38bdf8"), 2.3)); p.drawPath(tp)
        p.setPen(QPen(QColor("#facc15"), 1.8, Qt.PenStyle.DashLine)); p.drawPath(vp)
        p.setPen(QColor("#64748b")); p.setFont(QFont("Sans", 7, QFont.Weight.Bold))
        p.drawText(l + 6, t + 2, 130, 12, Qt.AlignmentFlag.AlignLeft, "8-BAND CONTOUR EQ")
        p.setPen(QColor("#475569")); p.setFont(QFont("Sans", 7))
        ap = "gain" if (self.active_param == "q" and self.selected_slot() in (0, 7)) else self.active_param
        p.drawText(l + 6, t + 13, 160, 11, Qt.AlignmentFlag.AlignLeft, f"Band {self.sel_disp + 1} • Scroll: {ap.capitalize()}")
        p.setFont(QFont("Sans", 8))
        p.setPen(QColor("#38bdf8")); p.drawText(l + w - 310, t + 4, 95, 14, Qt.AlignmentFlag.AlignRight, "— Total Response")
        p.setPen(QColor("#facc15")); p.drawText(l + w - 210, t + 4, 95, 14, Qt.AlignmentFlag.AlignRight, "-- VarEQ Dynamic")
        p.setPen(QColor("#94a3b8")); p.drawText(l + w - 110, t + 4, 106, 14, Qt.AlignmentFlag.AlignRight, "... Driver Bandpass")
        for di, slot in enumerate(TONE2_DISPLAY_ORDER):
            f0, _, g = bands[slot]; x, y, r = self._fx(f0), self._dy(g), (9 if di == self.sel_disp else 7)
            p.setBrush(QColor(EQ_COLORS[di])); p.setPen(QPen(QColor("#ffffff" if di == self.sel_disp else "#111318"), 2)); p.drawEllipse(QPointF(x, y), r, r)
            p.setPen(QColor("#111318")); p.setFont(QFont("Sans", 7, QFont.Weight.Bold)); p.drawText(int(x - r), int(y - r), r * 2, r * 2, Qt.AlignmentFlag.AlignCenter, str(di + 1))

class MicMeter(QWidget):
    def __init__(self):
        super().__init__()
        self.rms_db, self.pk_db, self.hold_db, self._hold_ticks = -60.0, -60.0, -60.0, 0
        self._rms_sq = 1e-6
        self._grad = None
        self.setFixedHeight(50)

    def resizeEvent(self, e):
        w = max(1, self.width() - 106)
        g = QLinearGradient(0, 0, w, 0)
        g.setColorAt(0.0, QColor("#22c55e")); g.setColorAt(0.76, QColor("#eab308")); g.setColorAt(0.93, QColor("#ef4444"))
        self._grad = g
        super().resizeEvent(e)

    def set_levels(self, inst_rms_db, inst_pk_db):
        inst_sq = 10.0 ** (max(-60.0, min(0.0, inst_rms_db)) / 10.0)
        self._rms_sq += 0.0408 * (inst_sq - self._rms_sq)
        self.rms_db = max(-60.0, min(0.0, 10.0 * math.log10(max(1e-6, self._rms_sq)) - 0.691))

        clamped_pk = max(-60.0, min(0.0, inst_pk_db))
        self.pk_db = clamped_pk if clamped_pk >= self.pk_db else max(clamped_pk, self.pk_db - 0.46)

        if clamped_pk >= self.hold_db or self._hold_ticks <= 0:
            self.hold_db = clamped_pk
            self._hold_ticks = 21
        else:
            self._hold_ticks -= 1
            self.hold_db = max(clamped_pk, self.hold_db - 1.2)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#111318"))
        p.setPen(QPen(QColor("#262b36"), 1))
        p.drawRect(0, 0, self.width() - 1, self.height() - 1)
        p.translate(14, 3)
        w, bh = self.width() - 106, 26
        p.fillRect(0, 2, w, bh, QColor("#171a21"))

        pw = int(w * ((self.pk_db + 60.0) / 60.0))
        if pw > 0:
            p.fillRect(0, 2, pw, bh, QColor(56, 189, 248, 85))
        rw = int(w * ((self.rms_db + 60.0) / 60.0))
        if rw > 0 and self._grad:
            p.fillRect(0, 2, rw, bh, self._grad)

        # Broadcast -18 to -14 LUFS target bracket (always visible over active bars)
        tx1, tx2 = int(w * (42.0 / 60.0)), int(w * (46.0 / 60.0))
        p.fillRect(tx1, 2, max(2, tx2 - tx1), bh, QColor(16, 185, 129, 36))
        p.setPen(QPen(QColor("#10b981"), 1.5))
        p.drawLine(tx1, 0, tx2, 0); p.drawLine(tx1, bh + 3, tx2, bh + 3)

        if self.hold_db > -59.5:
            hx = min(w - 2, max(0, int(w * ((self.hold_db + 60.0) / 60.0))))
            p.fillRect(hx, 2, 2, bh, QColor("#f8fafc"))

        p.setFont(QFont("Sans", 6))
        for db in (-60, -48, -36, -24, -18, -14, -6, 0):
            x = int(w * ((db + 60.0) / 60.0))
            is_tgt = db in (-18, -14)
            p.setPen(QColor("#10b981" if is_tgt else "#475569"))
            p.drawLine(x, bh + 3, x, bh + 6)
            p.setPen(QColor("#34d399" if is_tgt else "#64748b"))
            if db == -60:
                p.drawText(x - 1, bh + 5, 24, 10, Qt.AlignmentFlag.AlignLeft, str(db))
            elif db == 0:
                p.drawText(x - 19, bh + 5, 20, 10, Qt.AlignmentFlag.AlignRight, str(db))
            else:
                p.drawText(x - 10, bh + 5, 20, 10, Qt.AlignmentFlag.AlignCenter, str(db))

        p.setPen(QColor("#f8fafc")); p.setFont(QFont("Sans", 10, QFont.Weight.Bold))
        p.drawText(w + 4, 5, 78, 16, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{self.hold_db:.1f} dB")
        p.setPen(QColor("#94a3b8")); p.setFont(QFont("Sans", 9, QFont.Weight.Bold))
        p.drawText(w + 4, 22, 78, 16, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{self.rms_db:.1f} LUFS")

class MicCanvas(QWidget):
    BANDS = (("mic_eq_lo_f", "mic_eq_lo", "mic_eq_lo_q", "#14b8a6", 160.0, 0.707),
             ("mic_eq_mid_f", "mic_eq_mid", "mic_eq_mid_q", "#38bdf8", 3150.0, 1.400),
             ("mic_eq_hi_f", "mic_eq_hi", "mic_eq_hi_q", "#f97316", 8000.0, 0.707))
    def __init__(self, ctrl, on_change):
        super().__init__(); self.ctrl, self.on_change, self.sel, self.drag, self.active_param = ctrl, on_change, 0, None, "gain"
        self.setMinimumHeight(120)
        self.setToolTip("Drag node: Frequency & Gain • Scroll wheel: Q bandwidth")
    def _r(self): return 36, 6, self.width() - 46, self.height() - 22
    def _fx(self, f): l, _, w, _ = self._r(); return l + w * (math.log10(max(20.0, min(20000.0, f)) / 20.0) / _LOG_SPAN)
    def _xf(self, x): l, _, w, _ = self._r(); return 20.0 * ((20000.0 / 20.0) ** max(0.0, min(1.0, (x - l) / max(1, w))))
    def _dy(self, d): _, t, _, h = self._r(); return t + h * ((12.0 - max(-6.0, min(12.0, d))) / 18.0)
    def _yd(self, y): _, t, _, h = self._r(); return 12.0 - max(0.0, min(1.0, (y - t) / max(1, h))) * 18.0
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            c = self.ctrl.config
            best = min(range(3), key=lambda i: math.hypot(e.position().x() - self._fx(c.get(self.BANDS[i][0], self.BANDS[i][4])), e.position().y() - self._dy(c.get(self.BANDS[i][1], 0.0))))
            if math.hypot(e.position().x() - self._fx(c.get(self.BANDS[best][0], self.BANDS[best][4])), e.position().y() - self._dy(c.get(self.BANDS[best][1], 0.0))) < 18:
                self.sel = self.drag = best; self.on_change(commit=False); self.update()
    def mouseMoveEvent(self, e):
        if self.drag is not None:
            fk, gk, _, _, _, _ = self.BANDS[self.drag]
            self.ctrl.config[fk] = round(self._xf(e.position().x()), 1)
            self.ctrl.config[gk] = max(-12.0, min(12.0, round(self._yd(e.position().y()) * 4.0) / 4.0))
            self.on_change(commit=True); self.update()
    def mouseReleaseEvent(self, _): self.drag = None
    def wheelEvent(self, e):
        step = 1 if e.angleDelta().y() > 0 else -1
        fk, gk, qk, _, fd, qd = self.BANDS[self.sel]
        param = "gain" if (self.active_param == "q" and self.sel == 2) else self.active_param
        if param == "freq":
            self.ctrl.config[fk] = round(max(20.0, min(20000.0, float(self.ctrl.config.get(fk, fd)) * (1.03 if step > 0 else 1.0 / 1.03))), 1)
        elif param == "gain":
            self.ctrl.config[gk] = max(-12.0, min(12.0, round((float(self.ctrl.config.get(gk, 0.0)) + 0.25 * step) * 4.0) / 4.0))
        else:
            self.ctrl.config[qk] = max(0.10, min(10.0, round(float(self.ctrl.config.get(qk, qd)) + 0.15 * step, 2)))
        self.on_change(commit=True); self.update()
    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); l, t, w, h = self._r()
        p.fillRect(self.rect(), QColor("#111318")); p.fillRect(l, t, w, h, QColor("#171a21")); p.setFont(QFont("Sans", 8))
        for f in GRID_F:
            x = int(self._fx(f)); p.setPen(QPen(QColor("#262b36"), 1)); p.drawLine(x, t, x, t + h)
            p.setPen(QColor("#8b95a5")); p.drawText(x - 15, t + h + 3, 30, 14, Qt.AlignmentFlag.AlignCenter, f"{f//1000}k" if f >= 1000 else str(f))
        for db in GRID_DB:
            y = int(self._dy(db)); p.setPen(QPen(QColor("#3b4252" if db == 0 else "#262b36"), 1.5 if db == 0 else 1)); p.drawLine(l, y, l + w, y)
            p.setPen(QColor("#8b95a5")); p.drawText(2, y - 7, 30, 14, Qt.AlignmentFlag.AlignRight, f"{db:+d}")
        c = self.ctrl.config
        hpf = float(c.get("mic_hpf_freq", 80.0)) if c.get("mic_hpf_enabled", True) else 20.0
        tm_lo = float(c.get("mic_tm_lo_db", 3.0)) if c.get("mic_tm_lo_en", True) else 0.0
        tm_hi_en = bool(c.get("mic_tm_hi_en", True))
        tm_hi_f = float(c.get("mic_tm_hi_freq", 18500.0))
        flo, elo, qlo = float(c.get("mic_eq_lo_f", 160.0)), float(c.get("mic_eq_lo", 0.0)), float(c.get("mic_eq_lo_q", 0.707))
        fmid, emid, qmid = float(c.get("mic_eq_mid_f", 3150.0)), float(c.get("mic_eq_mid", 0.0)), float(c.get("mic_eq_mid_q", 1.400))
        fhi, ehi, qhi = float(c.get("mic_eq_hi_f", 8000.0)), float(c.get("mic_eq_hi", 0.0)), 0.707
        path, fill_p = QPainterPath(), QPainterPath(); fill_p.moveTo(l, self._dy(0.0))
        for j, (u, c1, s1, c2, s2) in enumerate(_PLOT_GRID):
            db = (_bq_db_trig("hp", c1, s1, c2, s2, hpf, 0.707, 0.0)
                  + (_bq_db_trig("ls", c1, s1, c2, s2, 110.0, 0.707, tm_lo) if tm_lo > 0.0 else 0.0)
                  + (_bq_db_trig("pk", c1, s1, c2, s2, tm_hi_f, 1.410, -22.0) if tm_hi_en else 0.0)
                  + _bq_db_trig("pk", c1, s1, c2, s2, flo, qlo, elo) + _bq_db_trig("pk", c1, s1, c2, s2, fmid, qmid, emid) + _bq_db_trig("hs", c1, s1, c2, s2, fhi, qhi, ehi))
            pt_xy = QPointF(l + w * u, self._dy(db))
            path.moveTo(pt_xy) if j == 0 else path.lineTo(pt_xy); fill_p.lineTo(pt_xy)
        fill_p.lineTo(l + w, self._dy(0.0))
        gr = QLinearGradient(0, t, 0, t + h); gr.setColorAt(0.0, QColor(56, 189, 248, 52)); gr.setColorAt(1.0, QColor(244, 63, 94, 38))
        p.fillPath(fill_p, gr)
        p.setPen(QPen(QColor("#38bdf8"), 2.2)); p.drawPath(path)
        vals = ((flo, elo, qlo), (fmid, emid, qmid), (fhi, ehi, qhi))
        for i, (_, _, _, col, _, _) in enumerate(self.BANDS):
            fi, gi, _ = vals[i]; x, y, r = self._fx(fi), self._dy(gi), (9 if i == self.sel else 7)
            p.setBrush(QColor(col)); p.setPen(QPen(QColor("#ffffff" if i == self.sel else "#111318"), 2)); p.drawEllipse(QPointF(x, y), r, r)
            p.setPen(QColor("#111318")); p.setFont(QFont("Sans", 7, QFont.Weight.Bold)); p.drawText(int(x - r), int(y - r), r * 2, r * 2, Qt.AlignmentFlag.AlignCenter, str(i + 1))
        p.setPen(QColor("#64748b")); p.setFont(QFont("Sans", 7, QFont.Weight.Bold))
        p.drawText(l + 6, t + 2, 120, 12, Qt.AlignmentFlag.AlignLeft, "VOICE EQUALIZER")
        p.setPen(QColor("#475569")); p.setFont(QFont("Sans", 7))
        map_p = "gain" if (self.active_param == "q" and self.sel == 2) else self.active_param
        p.drawText(l + 6, t + 13, 160, 11, Qt.AlignmentFlag.AlignLeft, f"Band {self.sel + 1} • Scroll: {map_p.capitalize()}")

class ControlWindow(QDialog):
    def __init__(self, ctrl, on_sync):
        super().__init__()
        self.ctrl = ctrl
        self.on_sync = on_sync
        self.setWindowTitle(f"MacBook 12 Audio DSP v{APP_VERSION}")
        self.setWindowFlags(Qt.WindowType.Window)
        self.setMinimumSize(1024, 660)
        self.resize(1024, 660)

        root = QVBoxLayout(self); root.setContentsMargins(12, 10, 12, 6); root.setSpacing(6)

        self.tabs = QTabWidget()
        corner = QWidget(); ch_top = QHBoxLayout(corner); ch_top.setContentsMargins(0, 0, 2, 3); ch_top.setSpacing(6)
        ch_top.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        ch_top.addWidget(QLabel("Speaker Profile:"))
        self.btn_save = QPushButton("Save"); self.btn_save.setToolTip("Save current Speaker settings (or copy modified preset to User 1 / User 2)")
        self.btn_save.clicked.connect(self._on_save)
        ch_top.addWidget(self.btn_save)
        self.btn_load = QPushButton("Load"); self.btn_load.setToolTip("Load / reset active Speaker profile baseline")
        self.btn_load.clicked.connect(lambda: self._on_profile(self.ctrl.config["active_profile"]))
        ch_top.addWidget(self.btn_load)
        self.cb_profile = QComboBox(); self.cb_profile.addItems(ALL_PROFILES); self.cb_profile.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.cb_profile.currentTextChanged.connect(lambda s: self._on_profile(s.removesuffix(" *")))
        ch_top.addWidget(self.cb_profile)
        self.tabs.setCornerWidget(corner, Qt.Corner.TopRightCorner)

        t_spk = QWidget(); cs = QHBoxLayout(t_spk); cs.setContentsMargins(10, 10, 10, 10); cs.setSpacing(12)
        sw = QWidget(t_spk); sw.setFixedWidth(248)
        sl_col = QVBoxLayout(sw); sl_col.setContentsMargins(0, 0, 0, 0); sl_col.setSpacing(4)
        sl_col.addWidget(_hdr("Pre-EQ & Dynamics"))
        self.cb_hpf, self.sl_hpf = self._slider(sl_col, "Subsonic HPF (55 Hz)", 20, 100, 1.0, "hpf_freq", "hpf_enabled", marks=((20, "20"), (40, "40"), (60, "60"), (80, "80"), (100, "100Hz")), step=20)
        self.cb_norm, self.sl_norm = self._slider(sl_col, "RMS Normalizer (-12.0 dB)", -240, -60, 0.1, "norm_thr", "norm_enabled", marks=((-240, "-24"), (-180, "-18"), (-120, "-12"), (-60, "-6dB")), step=60)
        self.cb_vb, self.sl_vb = self._slider(sl_col, "Bass Exciter (75%)", 0, 100, 1.0, "virtbass_pct", "virtbass_enabled", marks=((0, "0"), (25, "25"), (50, "50"), (75, "75"), (100, "100%")), step=25)
        self.cb_vareq, self.sl_vareq = self._slider(sl_col, "VarEQ Loudness (100%)", 0, 150, 1.0, "vareq_depth", "vareq_enabled", marks=((0, "0%"), (50, "50%"), (100, "100%"), (150, "150%")), step=50)
        sl_col.addSpacing(4)
        self.cb_comp = QCheckBox("4-Band Compressor"); self.cb_comp.toggled.connect(lambda c: self._set("comp_enabled", c))
        sl_col.addWidget(self.cb_comp)
        self.lbl_mb_toff, self.sl_mb_toff = self._slider(sl_col, "Threshold Offset (+0.0 dB)", -120, 120, 0.1, "mb_thr_off", marks=((-120, "-12"), (-60, "-6"), (0, "0"), (60, "+6"), (120, "+12dB")), step=60)
        self.lbl_mb_rmult, self.sl_mb_rmult = self._slider(sl_col, "Ratio Multiplier (1.00×)", 50, 200, 0.01, "mb_rat_mult", marks=((50, "0.5×"), (100, "1.0×"), (150, "1.5×"), (200, "2.0×")), step=50)
        sl_col.addSpacing(8); sl_col.addWidget(_hline()); sl_col.addSpacing(6)
        sl_col.addWidget(_hdr("2-Way Linkwitz–Riley (12 dB/oct)\nPhase-Coherent 2×4 Crossover"))
        self.cb_xo, self.sl_xo = self._slider(sl_col, "X-Over Freq (2250 Hz)", 1000, 4000, 1.0, "xo_freq", "xo_enabled", marks=((1000, "1k"), (2000, "2k"), (3000, "3k"), (4000, "4kHz")), step=1000)
        self.cb_width, self.sl_width = self._slider(sl_col, "Stereo Width (+3.0 dB)", 0, 120, 0.1, "width_db", "width_enabled", marks=((0, "0"), (30, "+3"), (60, "+6"), (90, "+9"), (120, "+12dB")), step=30)
        self.cb_t3 = QCheckBox("Per-Driver Correction")
        self.cb_t3.toggled.connect(lambda c: self._set("tone3_enabled", c))
        sl_col.addWidget(self.cb_t3)
        sl_col.addStretch()

        sr_col = QVBoxLayout(); sr_col.setSpacing(5)
        utils = QHBoxLayout(); utils.setSpacing(6)
        for btxt, fn in [
            ("+1 dB Low Shelf", lambda: self._set_t2(0, 2, min(12.0, self.ctrl.config["tone2_bands"][0][2] + 1.0))),
            ("ISO Flat", self._flat_t2),
            ("Apple Default", self._apple_t2),
            ("Smooth Curve", self._smooth_t2),
            ("+1 dB High Shelf", lambda: self._set_t2(7, 2, min(12.0, self.ctrl.config["tone2_bands"][7][2] + 1.0))),
        ]:
            b = QPushButton(btxt); b.setStyleSheet("font-size: 11px; padding: 4px 6px;"); b.clicked.connect(fn); utils.addWidget(b, 1)
        sr_col.addLayout(utils)

        self.eq_canvas = EqCanvas(self.ctrl, self._on_canvas_change)
        sr_col.addWidget(self.eq_canvas, 1)

        pills = QHBoxLayout(); pills.setSpacing(4)
        self.eq_pills = []
        for di in range(8):
            b = QPushButton(); b.setCheckable(True); b.setStyleSheet("font-size: 11px; padding: 4px 5px;")
            b.clicked.connect(lambda _, idx=di: (setattr(self.eq_canvas, "sel_disp", idx), self.sync_widgets(), self.eq_canvas.update()))
            pills.addWidget(b, 1); self.eq_pills.append(b)
        sr_col.addLayout(pills)

        insp = QHBoxLayout(); insp.setSpacing(6)
        self.btn_eq_f = QPushButton("80.0 Hz"); self.btn_eq_g = QPushButton("+0.00 dB"); self.btn_eq_q = QPushButton("Shelf")
        for b, key in ((self.btn_eq_f, "freq"), (self.btn_eq_g, "gain"), (self.btn_eq_q, "q")):
            b.setCheckable(True); b.setMinimumWidth(78)
            b.setStyleSheet("font-size: 11px; padding: 3px 7px; font-weight: 600;")
            b.clicked.connect(lambda _, k=key: self._set_eq_param(k))
            b.installEventFilter(self); b.setProperty("eq_param", key)
        self.lbl_eq_mode = QLabel("Gain:"); self.lbl_eq_mode.setFixedWidth(36); self.lbl_eq_mode.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter); self.lbl_eq_mode.setStyleSheet("font-size: 10px; color: palette(mid);")
        self.sl_eq_fine = ClickSlider(Qt.Orientation.Horizontal); self.sl_eq_fine.setRange(0, 1000)
        self.sl_eq_fine.valueChanged.connect(self._on_fine_slider)
        b_brst = QPushButton("Reset"); b_brst.setStyleSheet("font-size: 10px; padding: 3px 6px;")
        b_brst.setToolTip("Reset selected EQ band to ISO Flat (0.00 dB)")
        b_brst.clicked.connect(self._flat_eq_band)
        b_bapp = QPushButton("Apple"); b_bapp.setStyleSheet("font-size: 10px; padding: 3px 6px;")
        b_bapp.setToolTip("Restore selected EQ band to Apple-Like baseline")
        b_bapp.clicked.connect(self._apple_eq_band)

        insp.addWidget(self.btn_eq_f); insp.addWidget(self.btn_eq_g); insp.addWidget(self.btn_eq_q)
        insp.addWidget(self.lbl_eq_mode); insp.addWidget(self.sl_eq_fine, 1); insp.addWidget(b_brst); insp.addWidget(b_bapp)
        sr_col.addLayout(insp)
        sr_col.addWidget(_hline())

        mb_row = QHBoxLayout(); mb_row.setSpacing(8)
        self.mb_ui = []
        xo_specs = ((60, 500, 10), (500, 3000, 25), (3000, 14000, 100), None)
        for bi, bname in enumerate(("Low", "Lo-Mid", "Hi-Mid", "High")):
            if bi > 0:
                mb_row.addWidget(_vline())
            bc = QVBoxLayout(); bc.setSpacing(1)
            top_b = QHBoxLayout(); top_b.setSpacing(4)
            bh = QLabel(bname); bh.setStyleSheet("color: palette(mid); font-size: 10px; font-weight: 700;")
            br = QPushButton("R"); br.setFixedSize(20, 18); br.setToolTip("Reset band to Apple-Like reference baseline")
            br.setStyleSheet("font-size:10px;font-weight:700;padding:0;")
            br.clicked.connect(lambda _, idx=bi: self._reset_mb_band(idx))
            bs = QPushButton("S"); bs.setCheckable(True); bs.setFixedSize(20, 18)
            bs.setStyleSheet("QPushButton{font-size:10px;font-weight:700;padding:0;} QPushButton:checked{background:#eab308;color:#111318;}")
            bs.toggled.connect(lambda c, idx=bi: self._set_mb_flag("mb_solo", idx, c))
            bm = QPushButton("M"); bm.setCheckable(True); bm.setFixedSize(20, 18)
            bm.setStyleSheet("QPushButton{font-size:10px;font-weight:700;padding:0;} QPushButton:checked{background:#ef4444;color:#ffffff;}")
            bm.toggled.connect(lambda c, idx=bi: self._set_mb_flag("mb_mute", idx, c))
            top_b.addWidget(bh); top_b.addStretch(); top_b.addWidget(br); top_b.addWidget(bs); top_b.addWidget(bm)
            bc.addLayout(top_b)

            if xo_specs[bi]:
                lo_x, hi_x, st_x = xo_specs[bi]
                lx = QLabel("Split: 180 Hz"); lx.setStyleSheet("font-size: 9px; color: #94a3b8;")
                sx = ClickSlider(Qt.Orientation.Horizontal); sx.setRange(lo_x // st_x, hi_x // st_x)
                sx.valueChanged.connect(lambda v, idx=bi, sc=st_x: self._set_mb_xo(idx, float(v * sc)))
            else:
                lx = QLabel("Top: 20 kHz"); lx.setStyleSheet("font-size: 9px; color: #64748b;")
                sx = ClickSlider(Qt.Orientation.Horizontal); sx.setRange(0, 100); sx.setValue(100); sx.setEnabled(False)

            lt = QLabel("Thr: -22.5 dB"); lt.setStyleSheet("font-size: 9px;")
            st_sl = ClickSlider(Qt.Orientation.Horizontal); st_sl.setRange(-360, 0)
            st_sl.valueChanged.connect(lambda v, idx=bi: self._set_mb_arr("mb_thr", idx, v / 10.0))

            lr = QLabel("Rat: 3.4:1"); lr.setStyleSheet("font-size: 9px;")
            sr_sl = ClickSlider(Qt.Orientation.Horizontal); sr_sl.setRange(10, 80)
            sr_sl.valueChanged.connect(lambda v, idx=bi: self._set_mb_arr("mb_rat", idx, v / 10.0))

            lm_lbl = QLabel("Gain: +3.0 dB"); lm_lbl.setStyleSheet("font-size: 9px;")
            sm_sl = ClickSlider(Qt.Orientation.Horizontal); sm_sl.setRange(-60, 120)
            sm_sl.valueChanged.connect(lambda v, idx=bi: self._set_mb_arr("mb_mk", idx, v / 10.0))

            bc.addWidget(lx); bc.addWidget(sx); bc.addWidget(lt); bc.addWidget(st_sl); bc.addWidget(lr); bc.addWidget(sr_sl); bc.addWidget(lm_lbl); bc.addWidget(sm_sl)
            mb_row.addLayout(bc, 1)
            self.mb_ui.append((bh, br, bs, bm, lx, sx, lt, st_sl, lr, sr_sl, lm_lbl, sm_sl))
        sr_col.addLayout(mb_row)

        cs.addWidget(sw, 1); cs.addWidget(_vline()); cs.addLayout(sr_col, 3)
        self.tabs.addTab(t_spk, "Speakers")

        t_hp = QWidget(); chp = QHBoxLayout(t_hp); chp.setContentsMargins(10, 10, 10, 10); chp.setSpacing(12)
        hpw = QWidget(t_hp); hpw.setMinimumWidth(240)
        hpl = QVBoxLayout(hpw); hpl.setContentsMargins(0, 0, 0, 0); hpl.setSpacing(10)
        hpl.addWidget(_hdr("Headphone Stage (v0.7.0 Preview)"))
        for txt in ("Auto-Switch on 3.5 mm Jack", "Binaural Crossfeed", "Sub-Bass Shelf Boost"):
            cb = QCheckBox(txt); cb.setEnabled(False); hpl.addWidget(cb)
        hp_sl = ClickSlider(Qt.Orientation.Horizontal); hp_sl.setRange(0, 100); hp_sl.setValue(35); hp_sl.setEnabled(False)
        hpl.addWidget(hp_sl); hpl.addStretch()
        hpr = QVBoxLayout(); hpr.setSpacing(10); hpr.addStretch()
        lbl_hp_banner = QLabel("Headphones DSP — Coming in v0.7.0\n\nDedicated parametric headphone EQ, binaural crossfeed, and transparent peak limiting\nthat automatically engages when 3.5 mm headphones are plugged in (bypassing speaker acoustics).")
        lbl_hp_banner.setAlignment(Qt.AlignmentFlag.AlignCenter); lbl_hp_banner.setWordWrap(True)
        lbl_hp_banner.setStyleSheet("color: #94a3b8; background: #171a21; border: 1px solid #262b36; border-radius: 6px; padding: 24px; font-size: 12px;")
        hpr.addWidget(lbl_hp_banner); hpr.addStretch()
        chp.addWidget(hpw, 1); chp.addWidget(_vline()); chp.addLayout(hpr, 3)
        self.tabs.addTab(t_hp, "Headphones")

        t_mic = QWidget(); cm = QHBoxLayout(t_mic); cm.setContentsMargins(10, 10, 10, 10); cm.setSpacing(12)
        lw = QWidget(t_mic); lw.setFixedWidth(248)
        lm = QVBoxLayout(lw); lm.setContentsMargins(0, 0, 0, 0); lm.setSpacing(4)
        lm.addWidget(_hdr("Pre-EQ & Noise Gate"))
        r_mic_top = QHBoxLayout(); r_mic_top.setSpacing(4)
        self.cb_mic_en = QCheckBox("Microphone DSP")
        self.cb_mic_en.toggled.connect(lambda c: self._set("mic_enabled", c, True))
        b_mrst = QPushButton("Reset"); b_mrst.setFixedHeight(20); b_mrst.setStyleSheet("font-size: 10px; padding: 1px 6px;")
        b_mrst.clicked.connect(self._reset_mic)
        r_mic_top.addWidget(self.cb_mic_en); r_mic_top.addStretch(); r_mic_top.addWidget(b_mrst)
        lm.addLayout(r_mic_top)
        self.lbl_mpre, self.sl_mpre = self._slider(lm, "Pre-Gain (+0.0 dB)", 0, 300, 0.1, "mic_pre_db", marks=((0, "0"), (60, "+6"), (120, "+12"), (180, "+18"), (240, "+24"), (300, "+30dB")), step=60)
        row_bm = QHBoxLayout(); row_bm.setSpacing(6); row_bm.addWidget(QLabel("Pattern:"))
        self.cb_beam = QComboBox(); self.cb_beam.addItems(["Cardioid", "Supercardioid", "Omni"])
        self.cb_beam.currentTextChanged.connect(lambda s: self._set("mic_beam_mode", s))
        row_bm.addWidget(self.cb_beam); row_bm.addStretch()
        lm.addLayout(row_bm)
        self.cb_mhpf, self.sl_mhpf_f = self._slider(lm, "High-Pass (80 Hz)", 20, 200, 1.0, "mic_hpf_freq", "mic_hpf_enabled", marks=((20, "20"), (65, "65"), (110, "110"), (155, "155"), (200, "200Hz")), step=45)
        self.cb_mgate = QCheckBox("Noise Gate"); self.cb_mgate.toggled.connect(lambda c: self._set("mic_gate_enabled", c))
        lm.addWidget(self.cb_mgate)
        self.lbl_mgate_thr, self.sl_mgate_thr = self._slider(lm, "Threshold (-42.0 dB)", -600, -120, 0.1, "mic_gate_thr", marks=((-600, "-60"), (-480, "-48"), (-360, "-36"), (-240, "-24"), (-120, "-12dB")), step=120)
        self.lbl_mgate_rng, self.sl_mgate_rng = self._slider(lm, "Range (-30.0 dB)", -600, 0, 0.1, "mic_gate_range", marks=((-600, "-60"), (-450, "-45"), (-300, "-30"), (-150, "-15"), (0, "0dB")), step=150)

        lm.addSpacing(8); lm.addWidget(_hline()); lm.addSpacing(6)
        lm.addWidget(_hdr("Tone Conditioning"))
        self.cb_tm_lo, self.sl_tm_lo_db = self._slider(lm, "Warmth (+3.0 dB)", 0, 120, 0.1, "mic_tm_lo_db", "mic_tm_lo_en", marks=((0, "0"), (30, "+3"), (60, "+6"), (90, "+9"), (120, "+12dB")), step=30)
        self.cb_tm_hi, self.sl_tm_hi_f = self._slider(lm, "Notch (18.5 kHz)", 120, 200, 100.0, "mic_tm_hi_freq", "mic_tm_hi_en", marks=((120, "12k"), (140, "14k"), (160, "16k"), (180, "18k"), (200, "20kHz")), step=20)
        lm.addStretch()

        rm = QVBoxLayout(); rm.setSpacing(5)
        m_utils = QHBoxLayout(); m_utils.setSpacing(6)
        for btxt, fn in [
            ("Voice EQ Flat", self._flat_mic_eq),
            ("Broadcast Presence", lambda: self._preset_mic_eq((160.0, 0.707, 0.0), (3200.0, 1.4, 2.0), (8000.0, 0.707, 1.5))),
            ("Warm Podcast", lambda: self._preset_mic_eq((150.0, 0.85, 2.5), (3400.0, 1.4, 1.5), (8500.0, 0.707, 1.0))),
        ]:
            b = QPushButton(btxt); b.setStyleSheet("font-size: 11px; padding: 4px 6px;"); b.clicked.connect(fn); m_utils.addWidget(b, 1)
        rm.addLayout(m_utils)

        self.mic_canvas = MicCanvas(self.ctrl, self._on_canvas_change); rm.addWidget(self.mic_canvas, 1)

        mpills = QHBoxLayout(); mpills.setSpacing(4)
        self.mic_pills = []
        for bi in range(3):
            b = QPushButton(); b.setCheckable(True); b.setStyleSheet("font-size: 11px; padding: 4px 5px;")
            b.clicked.connect(lambda _, idx=bi: (setattr(self.mic_canvas, "sel", idx), self.sync_widgets(), self.mic_canvas.update()))
            mpills.addWidget(b, 1); self.mic_pills.append(b)
        rm.addLayout(mpills)

        minsp = QHBoxLayout(); minsp.setSpacing(6)
        self.btn_meq_f = QPushButton("160.0 Hz"); self.btn_meq_g = QPushButton("+0.00 dB"); self.btn_meq_q = QPushButton("Q 0.71")
        for b, key in ((self.btn_meq_f, "freq"), (self.btn_meq_g, "gain"), (self.btn_meq_q, "q")):
            b.setCheckable(True); b.setMinimumWidth(78)
            b.setStyleSheet("font-size: 11px; padding: 3px 7px; font-weight: 600;")
            b.clicked.connect(lambda _, k=key: self._set_mic_eq_param(k))
            b.installEventFilter(self); b.setProperty("mic_eq_param", key)
        self.lbl_meq_mode = QLabel("Gain:"); self.lbl_meq_mode.setFixedWidth(36); self.lbl_meq_mode.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter); self.lbl_meq_mode.setStyleSheet("font-size: 10px; color: palette(mid);")
        self.sl_meq_fine = ClickSlider(Qt.Orientation.Horizontal); self.sl_meq_fine.setRange(0, 1000)
        self.sl_meq_fine.valueChanged.connect(self._on_mic_fine_slider)
        b_mbrst_band = QPushButton("Reset"); b_mbrst_band.setStyleSheet("font-size: 10px; padding: 3px 6px;")
        b_mbrst_band.setToolTip("Reset selected Voice EQ band to 0.00 dB flat")
        b_mbrst_band.clicked.connect(self._reset_mic_eq_band)

        minsp.addWidget(self.btn_meq_f); minsp.addWidget(self.btn_meq_g); minsp.addWidget(self.btn_meq_q)
        minsp.addWidget(self.lbl_meq_mode); minsp.addWidget(self.sl_meq_fine, 1); minsp.addWidget(b_mbrst_band)
        rm.addLayout(minsp)
        rm.addWidget(_hline())
        rm.addWidget(_hdr("Dynamics & Output"))

        r_stages = QHBoxLayout(); r_stages.setSpacing(10)
        st1 = QVBoxLayout(); st1.setSpacing(3)
        r_s1 = QHBoxLayout(); r_s1.setSpacing(6)
        self.cb_mlvl = QCheckBox("Multiband AGC"); self.cb_mlvl.toggled.connect(lambda c: self._set("mic_lvl_enabled", c))
        self.cb_mplos = QCheckBox("Subsonic SC"); self.cb_mplos.toggled.connect(lambda c: self._set("mic_plosive_sc", c))
        self.cb_msib = QCheckBox("HF De-Esser"); self.cb_msib.toggled.connect(lambda c: self._set("mic_sib_sc", c))
        r_s1.addWidget(self.cb_mlvl); r_s1.addWidget(self.cb_mplos); r_s1.addWidget(self.cb_msib); r_s1.addStretch()
        st1.addLayout(r_s1)
        self.lbl_mlvl_thr, self.sl_mlvl_thr = self._slider(st1, "Threshold (-20.0 dB)", -300, -60, 0.1, "mic_lvl_thr", marks=((-300, "-30"), (-240, "-24"), (-180, "-18"), (-120, "-12"), (-60, "-6dB")), step=60)

        st2 = QVBoxLayout(); st2.setSpacing(3)
        self.cb_mlim = QCheckBox("Peak Limiter (6:1)"); self.cb_mlim.toggled.connect(lambda c: self._set("mic_lim_enabled", c))
        st2.addWidget(self.cb_mlim)
        self.lbl_mpk_thr, self.sl_mpk_thr = self._slider(st2, "Threshold (-12.0 dB)", -240, 0, 0.1, "mic_pk_thr", marks=((-240, "-24"), (-180, "-18"), (-120, "-12"), (-60, "-6"), (0, "0dB")), step=60)

        st3 = QVBoxLayout(); st3.setSpacing(3)
        self.cb_mwall = QCheckBox("Brickwall (-1.5 dBFS)"); self.cb_mwall.setToolTip("Limit final capture ceiling to -1.5 dBFS (unchecked: full 0.0 dBFS)")
        self.cb_mwall.toggled.connect(lambda c: self._set("mic_brickwall_enabled", c))
        st3.addWidget(self.cb_mwall)
        self.cb_mgain, self.sl_mgain = self._slider(st3, "Output Gain (+0.0 dB)", 0, 180, 0.1, "mic_gain_db", "mic_out_enabled", marks=((0, "0"), (60, "+6"), (120, "+12"), (180, "+18dB")), step=60)

        r_stages.addLayout(st1, 3); r_stages.addWidget(_vline()); r_stages.addLayout(st2, 2); r_stages.addWidget(_vline()); r_stages.addLayout(st3, 2)
        rm.addLayout(r_stages)
        rm.addSpacing(6)

        self.mic_meter = MicMeter(); rm.addWidget(self.mic_meter)
        cm.addWidget(lw, 1); cm.addWidget(_vline()); cm.addLayout(rm, 3)
        self.tabs.addTab(t_mic, "Microphone")

        t5 = QWidget(); h5 = QHBoxLayout(t5); h5.setContentsMargins(10, 10, 10, 10); h5.setSpacing(12)
        nav = QListWidget(); nav.setFixedWidth(155)
        nav.addItems(["Signal Path & Rates", "Live DSP State", "Hardware & Driver", "About"])
        st = QStackedWidget()
        self.lbl_path = QLabel(""); self.lbl_dsp = QLabel(""); self.lbl_hw = QLabel("")
        for lbl in (self.lbl_path, self.lbl_dsp, self.lbl_hw):
            lbl.setStyleSheet("font-family: monospace; font-size: 11px;")
        lbl_about = QLabel(
            f"MacBook 12 Audio DSP v{APP_VERSION}\n\n"
            "System-wide PipeWire 4-channel speaker DSP engineered for the 12-inch Retina\n"
            "MacBook (MacBook8,1 / MacBook9,1 / MacBook10,1 — Cirrus Logic CS4208).\n"
            "Implements Apple CoreAudio 2-way active driver roles & dynamic loudness."
        )
        for title, w in [
            ("Active Client Chain & Sample Formats", self.lbl_path),
            ("Real-Time DSP Engine Parameters", self.lbl_dsp),
            ("Hardware Codec & Driver Protection", self.lbl_hw),
            ("Project Information", lbl_about),
        ]:
            pg = QWidget(); pl = QVBoxLayout(pg); pl.addWidget(_hdr(title)); pl.addWidget(w); pl.addStretch(); st.addWidget(pg)
        nav.currentRowChanged.connect(st.setCurrentIndex); nav.setCurrentRow(0)
        adv_r = QVBoxLayout(); adv_r.setSpacing(8)
        self.cb_master = QCheckBox("Master Enable")
        self.cb_master.toggled.connect(lambda c: self._set("dsp_enabled", c, True))
        adv_r.addWidget(self.cb_master); adv_r.addWidget(st, 1)
        h5.addWidget(nav); h5.addLayout(adv_r, 1)
        self.tabs.addTab(t5, "Advanced")

        root.addWidget(self.tabs)
        self.footer_lbl = QLabel("CS4208 4-Channel TDM • 44.1 kHz / 32-bit Float")
        self.footer_lbl.setStyleSheet("color: palette(mid); font-size: 10px; padding: 0px 2px;")
        root.addWidget(self.footer_lbl)

        self._prof_timer = QTimer(self); self._prof_timer.setSingleShot(True); self._prof_timer.setInterval(150)
        self._prof_timer.timeout.connect(self._apply_pending_profile)
        self._pending_profile = None
        self._sync_timer = QTimer(self); self._sync_timer.setSingleShot(True); self._sync_timer.setInterval(35)
        self._sync_timer.timeout.connect(self._flush_sync)
        self._meter_proc = None; self._meter_stop = threading.Event()
        self._meter_rms = -60.0; self._meter_pk = -60.0
        self._meter_timer = QTimer(self); self._meter_timer.setInterval(16)
        self._meter_timer.timeout.connect(self._tick_meter)
        self.tel_timer = QTimer(self); self.tel_timer.setInterval(1000)
        self.tel_timer.timeout.connect(self._refresh_telemetry)
        self.tabs.currentChanged.connect(self._on_tab_change)

    def _slider(self, layout, label, lo, hi, scale, key, toggle_key=None, marks=None, step=None):
        box = QVBoxLayout(); box.setSpacing(1)
        w = QCheckBox(label) if toggle_key else QLabel(label)
        sl = ClickSlider(Qt.Orientation.Horizontal); sl.setRange(lo, hi)
        if not marks:
            sl.setTickPosition(QSlider.TickPosition.TicksBelow)
            sl.setTickInterval(step if step else max(1, (hi - lo) // 6))
        if toggle_key:
            w.toggled.connect(lambda c: self._set(toggle_key, c))
        sl.valueChanged.connect(lambda v: self._set(key, v * scale))
        box.addWidget(w); box.addWidget(sl)
        if marks:
            box.addWidget(ScaleBar(sl, lo, hi, marks))
        layout.addLayout(box)
        return w, sl

    def _tick_meter(self):
        if self._meter_proc is None and not self._meter_stop.is_set():
            self._start_meter()
        self.mic_meter.set_levels(self._meter_rms, self._meter_pk)

    def _start_meter(self):
        if self._meter_proc is not None:
            return
        self._meter_stop.clear()
        self._meter_rms = self._meter_pk = -60.0
        self._meter_timer.start()
        def _run():
            src = DSP_SOURCE_NAME if self.ctrl.config.get("mic_enabled", True) else HW_SOURCE_NAME
            p = subprocess.Popen(
                ["pw-cat", "--record", "--raw", "--latency", "16ms", "--target", src, "--format", "s16", "--rate", "44100", "--channels", "1", "-"],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0
            )
            self._meter_proc = p
            try:
                while not self._meter_stop.is_set():
                    buf = p.stdout.read(1470)
                    if not buf:
                        break
                    arr = array("h"); arr.frombytes(buf[:len(buf) & ~1])
                    if not arr:
                        continue
                    pk = max(abs(min(arr)), max(arr)) / 32768.0
                    rms = math.sqrt(sum(x * x for x in arr) / len(arr)) / 32768.0
                    self._meter_rms = 20.0 * math.log10(max(1e-3, rms))
                    self._meter_pk = 20.0 * math.log10(max(1e-3, pk))
            finally:
                p.terminate(); self._meter_proc = None
        threading.Thread(target=_run, daemon=True).start()

    def _stop_meter(self):
        self._meter_timer.stop()
        self._meter_stop.set()
        self._meter_rms = self._meter_pk = -60.0
        if self._meter_proc:
            self._meter_proc.terminate(); self._meter_proc = None
        self.mic_meter.set_levels(-60.0, -60.0)

    def _on_tab_change(self, idx):
        if self.isVisible() and idx == 2:
            self._start_meter()
        else:
            self._stop_meter()
        if self.isVisible() and idx == 3:
            self._refresh_telemetry(); self.tel_timer.start()
        else:
            self.tel_timer.stop()

    def _refresh_telemetry(self):
        t = self.ctrl.get_telemetry()
        self.lbl_path.setText(t["path"]); self.lbl_dsp.setText(t["dsp"]); self.lbl_hw.setText(t["hw"])

    def _set(self, key, val, routing=False):
        c = self.ctrl.config
        c[key] = val
        if key == "mb_thr_off":
            base = c.setdefault("_mb_base_thr", list(c["mb_thr"]))
            c["mb_thr"] = [max(-36.0, min(0.0, round(b + val, 2))) for b in base]
        elif key == "mb_rat_mult":
            base = c.setdefault("_mb_base_rat", list(c["mb_rat"]))
            c["mb_rat"] = [max(1.0, min(8.0, round(b * val, 2))) for b in base]
        if routing:
            self.ctrl.save_config(); self.ctrl.sync(force_routing=True); self.on_sync()
            if key == "mic_enabled" and self.isVisible() and self.tabs.currentIndex() == 2:
                self._stop_meter(); self._start_meter()
        else:
            self.sync_widgets(); self._sync_timer.start()

    def eventFilter(self, obj, event):
        mp = obj.property("mic_eq_param")
        if mp and event.type() == event.Type.Wheel:
            self._set_mic_eq_param(mp)
            idx = self.mic_canvas.sel
            fk, gk, qk, _, fd, qd = MicCanvas.BANDS[idx]
            step = 1 if event.angleDelta().y() > 0 else -1
            param = "gain" if (mp == "q" and idx == 2) else mp
            if param == "freq":
                self.ctrl.config[fk] = round(max(20.0, min(20000.0, float(self.ctrl.config.get(fk, fd)) * (1.02 if step > 0 else 1.0 / 1.02))), 1)
            elif param == "gain":
                self.ctrl.config[gk] = max(-12.0, min(12.0, round((float(self.ctrl.config.get(gk, 0.0)) + 0.25 * step) * 4.0) / 4.0))
            else:
                self.ctrl.config[qk] = max(0.10, min(10.0, round(float(self.ctrl.config.get(qk, qd)) + 0.10 * step, 2)))
            self.sync_widgets(); self._sync_timer.start()
            return True
        p = obj.property("eq_param")
        if p and event.type() == event.Type.Wheel:
            self._set_eq_param(p)
            slot = self.eq_canvas.selected_slot()
            b = self.ctrl.config["tone2_bands"][slot]
            step = 1 if event.angleDelta().y() > 0 else -1
            param = "gain" if (p == "q" and slot in (0, 7)) else p
            if param == "freq":
                self._set_t2(slot, 0, max(20.0, min(20000.0, b[0] * (1.02 if step > 0 else 1.0 / 1.02))))
            elif param == "gain":
                self._set_t2(slot, 2, max(-12.0, min(12.0, round((b[2] + 0.25 * step) * 4.0) / 4.0)))
            else:
                self._set_t2(slot, 1, max(0.10, min(10.0, round(b[1] + 0.10 * step, 2))))
            return True
        return super().eventFilter(obj, event)

    def _set_eq_param(self, param):
        if self.eq_canvas.active_param != param:
            self.eq_canvas.active_param = param
        self.sync_widgets()

    def _apple_eq_band(self):
        slot = self.eq_canvas.selected_slot()
        self.ctrl.config["tone2_bands"][slot] = list(TONE2_APPLE[slot])
        self.sync_widgets(); self._sync_timer.start()

    def _flat_eq_band(self):
        slot = self.eq_canvas.selected_slot()
        self.ctrl.config["tone2_bands"][slot] = list(ISO_8BAND_FLAT[slot])
        self.sync_widgets(); self._sync_timer.start()

    def _on_fine_slider(self, pos):
        slot = self.eq_canvas.selected_slot()
        p = self.eq_canvas.active_param
        t = pos / 1000.0
        if p == "q" and slot in (0, 7):
            p = "gain"
        if p == "freq":
            self._set_t2(slot, 0, round(20.0 * ((20000.0 / 20.0) ** t), 1))
        elif p == "gain":
            self._set_t2(slot, 2, round((-12.0 + 24.0 * t) * 4.0) / 4.0)
        else:
            self._set_t2(slot, 1, round(0.10 + 9.90 * t, 2))

    def _flush_sync(self):
        self.ctrl.save_config()
        self.ctrl.apply_params(self.ctrl.last_vol)
        self.ctrl.apply_mic_params()

    def _set_mb_arr(self, key, idx, val):
        c = self.ctrl.config
        arr = list(c.get(key, [0.0]*4))
        arr[idx] = val; c[key] = arr
        if key == "mb_thr":
            base = c.setdefault("_mb_base_thr", list(arr))
            base[idx] = val - float(c.get("mb_thr_off", 0.0))
        elif key == "mb_rat":
            base = c.setdefault("_mb_base_rat", list(arr))
            base[idx] = val / max(0.1, float(c.get("mb_rat_mult", 1.0)))
        self.sync_widgets(); self._sync_timer.start()

    def _set_mb_xo(self, idx, val):
        arr = list(self.ctrl.config.get("mb_xovers", [180.18, 1147.32, 6794.81]))
        arr[idx] = val; self.ctrl.config["mb_xovers"] = arr
        self.sync_widgets(); self._sync_timer.start()

    def _set_mb_flag(self, key, idx, val):
        arr = list(self.ctrl.config.get(key, [False]*4))
        arr[idx] = val; self.ctrl.config[key] = arr
        self.sync_widgets(); self._sync_timer.start()

    def _reset_mb_band(self, idx):
        c = self.ctrl.config
        src = PRESETS["Apple-Like"]
        if idx < 3:
            c["mb_xovers"][idx] = src["mb_xovers"][idx]
        c.setdefault("_mb_base_thr", list(c["mb_thr"]))[idx] = src["mb_thr"][idx]
        c.setdefault("_mb_base_rat", list(c["mb_rat"]))[idx] = src["mb_rat"][idx]
        c["mb_thr"][idx] = max(-36.0, min(0.0, round(src["mb_thr"][idx] + float(c.get("mb_thr_off", 0.0)), 2)))
        c["mb_rat"][idx] = max(1.0, min(8.0, round(src["mb_rat"][idx] * float(c.get("mb_rat_mult", 1.0)), 2)))
        c["mb_mk"][idx] = src["mb_mk"][idx]
        self.ctrl.config["mb_solo"][idx] = False; self.ctrl.config["mb_mute"][idx] = False
        self.ctrl.save_config(); self.ctrl.apply_params(self.ctrl.last_vol); self.sync_widgets()

    def _set_mic_eq_param(self, param):
        self.mic_canvas.active_param = param
        self.sync_widgets()

    def _on_mic_fine_slider(self, pos):
        idx = self.mic_canvas.sel
        fk, gk, qk, _, _, _ = MicCanvas.BANDS[idx]
        p = "gain" if (self.mic_canvas.active_param == "q" and idx == 2) else self.mic_canvas.active_param
        t = pos / 1000.0
        if p == "freq":
            self.ctrl.config[fk] = round(20.0 * ((20000.0 / 20.0) ** t), 1)
        elif p == "gain":
            self.ctrl.config[gk] = round((-12.0 + 24.0 * t) * 4.0) / 4.0
        else:
            self.ctrl.config[qk] = round(0.10 + 9.90 * t, 2)
        self.sync_widgets(); self._sync_timer.start()

    def _reset_mic_eq_band(self):
        idx = self.mic_canvas.sel
        fk, gk, qk, _, fd, qd = MicCanvas.BANDS[idx]
        self.ctrl.config[fk], self.ctrl.config[gk], self.ctrl.config[qk] = fd, 0.0, qd
        self.sync_widgets(); self._sync_timer.start()

    def _flat_mic_eq(self):
        self._preset_mic_eq((160.0, 0.707, 0.0), (3150.0, 1.400, 0.0), (8000.0, 0.707, 0.0))

    def _preset_mic_eq(self, b0, b1, b2):
        for (fk, gk, qk, _, _, _), (fv, qv, gv) in zip(MicCanvas.BANDS, (b0, b1, b2)):
            self.ctrl.config[fk], self.ctrl.config[qk], self.ctrl.config[gk] = fv, qv, gv
        self.ctrl.save_config(); self.ctrl.apply_mic_params(); self.sync_widgets()

    def _reset_mic(self):
        for k, v in (("mic_beam_mode", "Cardioid"), ("mic_hpf_enabled", True), ("mic_hpf_freq", 80.0), ("mic_tm_lo_en", True), ("mic_tm_lo_db", 3.0), ("mic_tm_hi_en", True), ("mic_tm_hi_freq", 18500.0), ("mic_eq_lo", 0.0), ("mic_eq_lo_f", 160.0), ("mic_eq_lo_q", 0.707), ("mic_eq_mid", 0.0), ("mic_eq_mid_f", 3150.0), ("mic_eq_mid_q", 1.400), ("mic_eq_hi", 0.0), ("mic_eq_hi_f", 8000.0), ("mic_eq_hi_q", 0.707), ("mic_gate_enabled", False), ("mic_gate_thr", -42.0), ("mic_gate_range", -30.0), ("mic_lvl_enabled", False), ("mic_lim_enabled", False), ("mic_plosive_sc", True), ("mic_sib_sc", True), ("mic_lvl_thr", -20.0), ("mic_pk_thr", -12.0), ("mic_pre_db", 0.0), ("mic_out_enabled", True), ("mic_gain_db", 0.0), ("mic_brickwall_enabled", True)):
            self.ctrl.config[k] = v
        self.ctrl.save_config(); self.ctrl.sync(force_routing=False); self.on_sync()

    def _on_canvas_change(self, commit=True):
        self.sync_widgets()
        if commit:
            self._sync_timer.start()

    def _set_t2(self, slot, field_idx, val):
        self.ctrl.config["tone2_bands"][slot][field_idx] = round(float(val), 3)
        self.sync_widgets()
        self._sync_timer.start()

    def _apple_t2(self):
        self.ctrl.config["tone2_bands"] = [list(b) for b in TONE2_APPLE]
        self.ctrl.save_config(); self.ctrl.sync(force_routing=False); self.on_sync()

    def _smooth_t2(self):
        bands = self.ctrl.config["tone2_bands"]
        cur_g = [b[2] for b in bands]
        cur_q = [b[1] for b in bands]
        for i in range(8):
            sm_g = 0.25 * cur_g[max(0, i - 1)] + 0.5 * cur_g[i] + 0.25 * cur_g[min(7, i + 1)]
            sm_q = 0.25 * cur_q[max(0, i - 1)] + 0.5 * cur_q[i] + 0.25 * cur_q[min(7, i + 1)]
            bands[i][2] = round(sm_g * 4.0) / 4.0
            bands[i][1] = 0.707 if i in (0, 7) else round(sm_q, 2)
        self.ctrl.save_config(); self.ctrl.sync(force_routing=False); self.on_sync()

    def _flat_t2(self):
        self.ctrl.config["tone2_bands"] = [list(b) for b in ISO_8BAND_FLAT]
        self.ctrl.save_config(); self.ctrl.sync(force_routing=False); self.on_sync()

    def _on_profile(self, name):
        self.ctrl.config["hpf_enabled"] = True; self.ctrl.config["hpf_freq"] = 55.0
        self.ctrl.config["norm_thr"] = -12.0; self.ctrl.config["vareq_depth"] = 100.0
        self.ctrl.config["mb_thr_off"] = 0.0; self.ctrl.config["mb_rat_mult"] = 1.0
        self.ctrl.config.pop("_mb_base_thr", None); self.ctrl.config.pop("_mb_base_rat", None)
        self.ctrl.config["mb_solo"] = [False]*4; self.ctrl.config["mb_mute"] = [False]*4
        self.ctrl.config["xo_enabled"] = True; self.ctrl.config["xo_freq"] = 2250.0; self.ctrl.config["tone3_enabled"] = True
        self.ctrl.apply_profile(name)
        self.on_sync()

    def _apply_pending_profile(self):
        if self._pending_profile:
            self.ctrl.apply_profile(self._pending_profile)
            self.on_sync()

    def _speaker_snapshot(self):
        c = self.ctrl.config
        return {k: ([list(x) if isinstance(x, list) else x for x in c[k]] if isinstance(c[k], list) else c[k]) for k in PRESETS["Apple-Like"]}

    def _is_profile_dirty(self):
        prof = self.ctrl.config.get("active_profile", "Apple-Like")
        base = PRESETS.get(prof) or self.ctrl.config["user_profiles"].get(prof)
        if not base:
            return False
        cur = self._speaker_snapshot()
        for k, bv in base.items():
            cv = cur.get(k)
            if isinstance(bv, bool):
                if bool(cv) != bv:
                    return True
            elif isinstance(bv, (int, float)):
                if abs(float(cv) - float(bv)) > 0.02:
                    return True
            elif isinstance(bv, list):
                for bi, ci in zip(bv, cv or []):
                    if isinstance(bi, list):
                        if any(abs(float(x) - float(y)) > 0.02 for x, y in zip(bi, ci)):
                            return True
                    elif abs(float(bi) - float(ci)) > 0.02:
                        return True
        return False

    def _save_to_slot(self, slot):
        self.ctrl.config["active_profile"] = slot
        self.ctrl.save_user_profile()
        self.ctrl.sync(force_routing=False)
        self.on_sync()

    def _on_save(self):
        prof = self.ctrl.config.get("active_profile", "Apple-Like")
        if prof in ("User 1", "User 2"):
            self._save_to_slot(prof)
        else:
            m = QMenu(self)
            m.addAction("Save to User 1", lambda: self._save_to_slot("User 1"))
            m.addAction("Save to User 2", lambda: self._save_to_slot("User 2"))
            m.exec(self.btn_save.mapToGlobal(self.btn_save.rect().bottomLeft()))

    def sync_widgets(self):
        c = self.ctrl.config
        _set_quiet(self.cb_master, self.cb_master.setChecked, c["dsp_enabled"])

        gate_en = bool(c.get("mic_gate_enabled", False))
        agc_en = bool(c.get("mic_lvl_enabled", False))
        lim_en = bool(c.get("mic_lim_enabled", False))
        hpf_en = bool(c.get("mic_hpf_enabled", True))
        tm_lo_en = bool(c.get("mic_tm_lo_en", True))
        tm_hi_en = bool(c.get("mic_tm_hi_en", True))
        self.sl_mhpf_f.setEnabled(hpf_en)
        self.sl_tm_lo_db.setEnabled(tm_lo_en)
        self.sl_tm_hi_f.setEnabled(tm_hi_en)
        for w in (self.lbl_mgate_thr, self.sl_mgate_thr, self.lbl_mgate_rng, self.sl_mgate_rng):
            w.setEnabled(gate_en)
        for w in (self.cb_mplos, self.cb_msib, self.lbl_mlvl_thr, self.sl_mlvl_thr):
            w.setEnabled(agc_en)
        out_en = bool(c.get("mic_out_enabled", True))
        for w in (self.lbl_mpk_thr, self.sl_mpk_thr):
            w.setEnabled(lim_en)
        self.sl_mgain.setEnabled(out_en)

        for w, val in (
            (self.cb_mic_en, c.get("mic_enabled", True)),
            (self.cb_mhpf, hpf_en),
            (self.cb_tm_lo, tm_lo_en),
            (self.cb_tm_hi, tm_hi_en),
            (self.cb_mgate, gate_en),
            (self.cb_mlvl, agc_en),
            (self.cb_mplos, c.get("mic_plosive_sc", True)),
            (self.cb_mlim, lim_en),
            (self.cb_mgain, out_en),
            (self.cb_mwall, bool(c.get("mic_brickwall_enabled", True))),
            (self.cb_msib, c.get("mic_sib_sc", True)),
        ):
            _set_quiet(w, w.setChecked, val)

        self.cb_beam.setEnabled(True)
        self.cb_beam.setToolTip("Select dual-mic array polar pickup pattern (3.5 mm headset mic support planned for v0.7.0)")
        _set_quiet(self.cb_beam, self.cb_beam.setCurrentText, c.get("mic_beam_mode", "Cardioid"))

        self.cb_mhpf.setText(f"High-Pass ({c.get('mic_hpf_freq', 80.0):.0f} Hz)")
        self.cb_tm_lo.setText(f"Warmth (+{c.get('mic_tm_lo_db', 3.0) if tm_lo_en else 0.0:.1f} dB)")
        self.cb_tm_hi.setText(f"Notch ({c.get('mic_tm_hi_freq', 18500.0)/1000.0:.1f} kHz)")
        self.lbl_mgate_thr.setText(f"Threshold ({c.get('mic_gate_thr', -42.0):.1f} dB)")
        self.lbl_mgate_rng.setText(f"Range ({c.get('mic_gate_range', -30.0):.1f} dB)")
        self.lbl_mlvl_thr.setText(f"Threshold ({c.get('mic_lvl_thr', -20.0):.1f} dB)")
        self.lbl_mpk_thr.setText(f"Threshold ({c.get('mic_pk_thr', -12.0):.1f} dB)")
        self.lbl_mpre.setText(f"Pre-Gain (+{c.get('mic_pre_db', 0.0):.1f} dB)")
        self.cb_mwall.setText("Brickwall (-1.5 dBFS)" if c.get("mic_brickwall_enabled", True) else "Brickwall (0.0 dBFS)")
        self.cb_mgain.setText(f"Output Gain (+{c.get('mic_gain_db', 0.0) if out_en else 0.0:.1f} dB)")

        for sl, val in (
            (self.sl_mhpf_f, int(round(c.get("mic_hpf_freq", 80.0)))),
            (self.sl_tm_lo_db, int(round(c.get("mic_tm_lo_db", 3.0) * 10))),
            (self.sl_tm_hi_f, int(round(c.get("mic_tm_hi_freq", 18500.0) / 100.0))),
            (self.sl_mgate_thr, int(round(c.get("mic_gate_thr", -42.0) * 10))),
            (self.sl_mgate_rng, int(round(c.get("mic_gate_range", -30.0) * 10))),
            (self.sl_mpre, int(round(c.get("mic_pre_db", 0.0) * 10))),
            (self.sl_mlvl_thr, int(round(c.get("mic_lvl_thr", -20.0) * 10))),
            (self.sl_mpk_thr, int(round(c.get("mic_pk_thr", -12.0) * 10))),
            (self.sl_mgain, int(round(c.get("mic_gain_db", 0.0) * 10))),
        ):
            _set_quiet(sl, sl.setValue, val)

        for bi, (fk, _, _, _, fd, _) in enumerate(MicCanvas.BANDS):
            mf = float(c.get(fk, fd))
            _set_quiet(self.mic_pills[bi], self.mic_pills[bi].setChecked, bi == self.mic_canvas.sel)
            self.mic_pills[bi].setText(f"Band {bi + 1}" if bi == self.mic_canvas.sel else (f"Band {bi + 1}: {mf/1000:.2f} kHz" if mf >= 1000 else f"Band {bi + 1}: {int(mf)} Hz"))

        msel = self.mic_canvas.sel
        mfk, mgk, mqk, _, mfd, mqd = MicCanvas.BANDS[msel]
        mshelf = (msel == 2)
        if mshelf and self.mic_canvas.active_param == "q":
            self.mic_canvas.active_param = "gain"
        self.btn_meq_q.setEnabled(not mshelf)
        mf0, mg0, mq0 = float(c.get(mfk, mfd)), float(c.get(mgk, 0.0)), float(c.get(mqk, mqd))
        self.btn_meq_f.setText(f"{mf0/1000:.2f} kHz" if mf0 >= 1000 else f"{mf0:.1f} Hz")
        self.btn_meq_g.setText(f"{mg0:+.2f} dB")
        self.btn_meq_q.setText("Q (Shelf)" if mshelf else f"Q {mq0:.2f}")
        for b, k in ((self.btn_meq_f, "freq"), (self.btn_meq_g, "gain"), (self.btn_meq_q, "q")):
            _set_quiet(b, b.setChecked, self.mic_canvas.active_param == k)
        map_p = self.mic_canvas.active_param
        self.lbl_meq_mode.setText(f"{map_p.capitalize()}:")
        mspos = (
            int(round((math.log10(max(20.0, mf0) / 20.0) / _LOG_SPAN) * 1000))
            if map_p == "freq"
            else (int(round(((mg0 + 12.0) / 24.0) * 1000)) if map_p == "gain" else int(round(((mq0 - 0.10) / 9.90) * 1000)))
        )
        _set_quiet(self.sl_meq_fine, self.sl_meq_fine.setValue, max(0, min(1000, mspos)))

        if self.isVisible() and self.tabs.currentIndex() == 2:
            self.mic_canvas.update()

        dirty = self._is_profile_dirty()
        self.cb_profile.blockSignals(True)
        for idx, pname in enumerate(ALL_PROFILES):
            self.cb_profile.setItemText(idx, f"{pname} *" if (dirty and pname == c["active_profile"]) else pname)
        self.cb_profile.setCurrentIndex(ALL_PROFILES.index(c["active_profile"]) if c["active_profile"] in ALL_PROFILES else 0)
        self.cb_profile.blockSignals(False)
        self.cb_profile.update()
        self.btn_save.setEnabled(dirty or c["active_profile"] in ("User 1", "User 2"))

        comp_on = bool(c.get("comp_enabled", True))
        xo_on = bool(c.get("xo_enabled", True))
        vb_on = bool(c.get("virtbass_enabled", True))
        hpf_on = bool(c.get("hpf_enabled", True))
        for w, val in (
            (self.cb_hpf, hpf_on),
            (self.cb_vareq, c["vareq_enabled"]),
            (self.cb_vb, vb_on),
            (self.cb_width, c["width_enabled"]),
            (self.cb_xo, xo_on),
            (self.cb_t3, c.get("tone3_enabled", True)),
            (self.cb_comp, comp_on),
            (self.cb_norm, c["norm_enabled"]),
        ):
            _set_quiet(w, w.setChecked, val)

        self.sl_hpf.setEnabled(hpf_on)
        self.sl_norm.setEnabled(bool(c["norm_enabled"]))
        self.sl_vb.setEnabled(vb_on)
        self.sl_vareq.setEnabled(bool(c["vareq_enabled"]))
        self.sl_width.setEnabled(bool(c["width_enabled"]))
        self.sl_xo.setEnabled(xo_on)
        self.lbl_mb_toff.setEnabled(comp_on); self.sl_mb_toff.setEnabled(comp_on)
        self.lbl_mb_rmult.setEnabled(comp_on); self.sl_mb_rmult.setEnabled(comp_on)

        xovers = c.get("mb_xovers", [180.18, 1147.32, 6794.81])
        thrs = c.get("mb_thr", [-22.46, -15.88, -15.04, -15.13])
        rats = c.get("mb_rat", [3.4, 2.8, 1.6, 1.8])
        mks = c.get("mb_mk", [3.0, 0.0, 1.1, 1.0])
        solos = c.get("mb_solo", [False] * 4)
        mutes = c.get("mb_mute", [False] * 4)
        xo_scales = (10, 25, 100)
        for bi, (bh, br, bs, bm, lx, sx, lt, st_sl, lr, sr_sl, lm_lbl, sm_sl) in enumerate(self.mb_ui):
            for w in (bh, br, bs, bm, lt, st_sl, lr, sr_sl, lm_lbl, sm_sl):
                w.setEnabled(comp_on)
            if bi < 3:
                lx.setEnabled(comp_on)
                sx.setEnabled(comp_on)
                lx.setText(f"Split: {xovers[bi]:.0f} Hz")
                _set_quiet(sx, sx.setValue, int(round(xovers[bi] / xo_scales[bi])))
            _set_quiet(bs, bs.setChecked, solos[bi])
            _set_quiet(bm, bm.setChecked, mutes[bi])
            lt.setText(f"Thr: {thrs[bi]:.1f} dB")
            lr.setText(f"Rat: {rats[bi]:.1f}:1")
            lm_lbl.setText(f"Gain: {mks[bi]:+.1f} dB")
            _set_quiet(st_sl, st_sl.setValue, int(round(thrs[bi] * 10)))
            _set_quiet(sr_sl, sr_sl.setValue, int(round(rats[bi] * 10)))
            _set_quiet(sm_sl, sm_sl.setValue, int(round(mks[bi] * 10)))

        self.cb_hpf.setText(f"Subsonic HPF ({c.get('hpf_freq', 55.0):.0f} Hz)" if hpf_on else "Subsonic HPF (Off)")
        self.cb_norm.setText(f"RMS Normalizer ({c.get('norm_thr', -12.0):.1f} dB)")
        self.cb_vareq.setText(f"VarEQ Loudness ({c.get('vareq_depth', 100.0) if c['vareq_enabled'] else 0.0:.0f}%)")
        self.cb_width.setText(f"Stereo Width (+{c['width_db'] if c['width_enabled'] else 0.0:.1f} dB)")
        self.cb_vb.setText(f"Bass Exciter ({c['virtbass_pct'] if vb_on else 0.0:.0f}%)")
        self.lbl_mb_toff.setText(f"Threshold Offset ({c.get('mb_thr_off', 0.0) if comp_on else 0.0:+.1f} dB)")
        self.lbl_mb_rmult.setText(f"Ratio Multiplier ({c.get('mb_rat_mult', 1.0) if comp_on else 1.0:.2f}×)")
        self.cb_xo.setText(f"X-Over Freq ({c.get('xo_freq', 2250.0):.0f} Hz)" if xo_on else "X-Over Freq (Full-Range)")

        for sl, val in (
            (self.sl_hpf, int(round(c.get("hpf_freq", 55.0)))),
            (self.sl_norm, int(round(c.get("norm_thr", -12.0) * 10))),
            (self.sl_vareq, int(round(c.get("vareq_depth", 100.0)))),
            (self.sl_width, int(round(c["width_db"] * 10))),
            (self.sl_vb, int(round(c["virtbass_pct"]))),
            (self.sl_mb_toff, int(round(c.get("mb_thr_off", 0.0) * 10))),
            (self.sl_mb_rmult, int(round(c.get("mb_rat_mult", 1.0) * 100))),
            (self.sl_xo, int(round(c.get("xo_freq", 2250.0)))),
        ):
            _set_quiet(sl, sl.setValue, val)

        bands = c["tone2_bands"]
        for di, slot in enumerate(TONE2_DISPLAY_ORDER):
            f0 = bands[slot][0]
            self.eq_pills[di].setChecked(di == self.eq_canvas.sel_disp)
            self.eq_pills[di].setText(f"Band {di + 1}" if di == self.eq_canvas.sel_disp else (f"{di + 1}: {f0/1000:.1f}kHz" if f0 >= 1000 else f"{di + 1}: {int(f0)}Hz"))

        sel_di = self.eq_canvas.sel_disp
        sel_slot = self.eq_canvas.selected_slot()
        is_shelf = sel_slot in (0, 7)
        if is_shelf and self.eq_canvas.active_param == "q":
            self.eq_canvas.active_param = "gain"
        self.btn_eq_q.setEnabled(not is_shelf)

        f0, q_val, gain = bands[sel_slot]
        self.btn_eq_f.setText(f"{f0/1000:.2f} kHz" if f0 >= 1000 else f"{f0:.1f} Hz")
        self.btn_eq_g.setText(f"{gain:+.2f} dB")
        self.btn_eq_q.setText("Q (Shelf)" if is_shelf else f"Q {q_val:.2f}")
        for b, k in ((self.btn_eq_f, "freq"), (self.btn_eq_g, "gain"), (self.btn_eq_q, "q")):
            _set_quiet(b, b.setChecked, self.eq_canvas.active_param == k)

        ap = self.eq_canvas.active_param
        if hasattr(self, "lbl_eq_mode"):
            self.lbl_eq_mode.setText(f"{ap.capitalize()}:")
        spos = (
            int(round((math.log10(max(20.0, f0) / 20.0) / _LOG_SPAN) * 1000))
            if ap == "freq"
            else (int(round(((gain + 12.0) / 24.0) * 1000)) if ap == "gain" else int(round(((q_val - 0.10) / 9.90) * 1000)))
        )
        _set_quiet(self.sl_eq_fine, self.sl_eq_fine.setValue, max(0, min(1000, spos)))

        if self.isVisible() and self.tabs.currentIndex() == 0:
            self.eq_canvas.update()

    def showEvent(self, event):
        super().showEvent(event)
        self.sync_widgets()
        self._on_tab_change(self.tabs.currentIndex())

    def hideEvent(self, event):
        self._stop_meter()
        self.tel_timer.stop()
        super().hideEvent(event)

class MacBookDspTray(QSystemTrayIcon):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.ctrl = DspController()
        self.win = ControlWindow(self.ctrl, self.sync_ui)

        p_on = ICON_DIR / "macbook12-dsp.svg"
        p_off = ICON_DIR / "macbook12-dsp-off.svg"
        self.icon_on = QIcon(str(p_on)) if p_on.exists() else QIcon.fromTheme("audio-card")
        self.icon_off = QIcon(str(p_off)) if p_off.exists() else QIcon.fromTheme("audio-volume-muted")

        self.app.setWindowIcon(self.icon_on); self.win.setWindowIcon(self.icon_on); self.setIcon(self.icon_on)

        self.menu = QMenu()
        self.act_status = self.menu.addAction(f"MacBook 12 DSP v{APP_VERSION}")
        self.act_status.setEnabled(False)
        self.menu.addSeparator()

        self.act_master = self.menu.addAction("Daemon Enabled")
        self.act_master.setCheckable(True)
        self.act_master.triggered.connect(lambda c: self._tog("dsp_enabled", c, True))
        self.act_mic = self.menu.addAction("Microphone Profile")
        self.act_mic.setCheckable(True)
        self.act_mic.triggered.connect(lambda c: self._tog("mic_enabled", c, True))

        prof_menu = self.menu.addMenu("Speaker Profile")
        self.prof_acts = {}
        for name in ALL_PROFILES:
            a = prof_menu.addAction(name)
            a.setCheckable(True)
            a.triggered.connect(lambda _, n=name: (self.ctrl.apply_profile(n), self.sync_ui()))
            self.prof_acts[name] = a

        hp_menu = self.menu.addMenu("Headphones Profile")
        hp_menu.setEnabled(False)
        self.menu.addSeparator()
        self.menu.addAction("Settings...", self.open_win)

        self._last_tray_state = None
        self.setContextMenu(self.menu)
        self.ctrl.state_changed.connect(self.on_state, Qt.ConnectionType.QueuedConnection)

        self.sync_ui(); self.show()
        QTimer.singleShot(1000, lambda: self.ctrl.sync(force_routing=True))
        self.ctrl.start_listener()

    def _tog(self, key, val, routing=False):
        self.ctrl.config[key] = val; self.ctrl.save_config(); self.ctrl.sync(force_routing=routing); self.sync_ui()

    def open_win(self):
        self.win.sync_widgets(); self.win.show(); self.win.raise_(); self.win.activateWindow()

    def sync_ui(self):
        c = self.ctrl.config
        if self.act_master.isChecked() != c["dsp_enabled"]:
            self.act_master.setChecked(c["dsp_enabled"])
        if self.act_mic.isChecked() != c.get("mic_enabled", True):
            self.act_mic.setChecked(c.get("mic_enabled", True))
        for name, act in self.prof_acts.items():
            chk = (c["active_profile"] == name)
            if act.isChecked() != chk:
                act.setChecked(chk)
        self.win.sync_widgets()

    def on_state(self, text, active):
        if QApplication.activePopupWidget() is not None:
            QTimer.singleShot(140, lambda: self.on_state(text, active))
            return
        if self._last_tray_state != (text, active):
            self._last_tray_state = (text, active)
            label = f"MacBook 12 DSP - {text}"
            self.act_status.setText(label)
            self.setToolTip(label)
            self.setIcon(self.icon_on if active else self.icon_off)
            self.win.footer_lbl.setText(f"CS4208 4-Channel TDM • 44.1 kHz / 32-bit Float • Vol: {self.ctrl.last_vol:.0f}% • {text}")
        if self.win.isVisible():
            self.win.footer_lbl.setText(f"CS4208 4-Channel TDM • 44.1 kHz / 32-bit Float • Vol: {self.ctrl.last_vol:.0f}% • {text}")
            if self.win.tabs.currentIndex() == 0:
                self.win.eq_canvas.update()

def main():
    sys.excepthook = lambda *a: None
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    tray = MacBookDspTray(app)
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
