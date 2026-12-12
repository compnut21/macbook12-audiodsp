#!/usr/bin/env python3
"""
MacBook10,1 (12-inch Retina) PipeWire Speaker DSP & Tray Controller
Active 2-way PipeWire DSP (RL/RR inner LF woofers, FL/FR outer HF tweeters at 2250 Hz LR2),
post-dynamics In-DSP Master Volume, 4-anchor VarEQ adaptive loudness, & 3-Tab PyQt6 Control UI.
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
from PyQt6.QtGui import QAction, QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (
    QStyle, QStyleOptionSlider,
    QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFrame,
    QHBoxLayout, QLabel, QListWidget, QMenu, QPushButton, QRadioButton,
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
GRID_F = (60, 100, 200, 500, 1000, 2000, 5000, 10000, 20000)
_LOG_SPAN = math.log10(20000.0 / 60.0)
GRID_DB = (-12, -6, 0, 6, 12)

def _t2_with_gains(gains):
    return [[TONE2_APPLE[i][0], TONE2_APPLE[i][1], gains[i]] for i in range(8)]

STATIC_PROFILES = ["Apple-Like", "Music", "Movie", "Broadcast", "Workstation"]
ALL_PROFILES = STATIC_PROFILES + ["User 1", "User 2"]

PRESETS = {
    "Apple-Like": {"vareq_enabled": True, "width_enabled": False, "width_db": 3.0, "comp_enabled": True, "comp_mode": "Normal", "norm_enabled": True, "virtbass_pct": 75.0, "tone2_bands": [list(b) for b in TONE2_APPLE]},
    "Music": {"vareq_enabled": True, "width_enabled": True, "width_db": 4.5, "comp_enabled": True, "comp_mode": "Normal", "norm_enabled": False, "virtbass_pct": 85.0, "tone2_bands": _t2_with_gains((1.00, -1.00, -2.75, 2.50, 2.50, -0.50, -1.50, 0.50))},
    "Movie": {"vareq_enabled": True, "width_enabled": True, "width_db": 5.5, "comp_enabled": True, "comp_mode": "Midnight", "norm_enabled": True, "virtbass_pct": 65.0, "tone2_bands": _t2_with_gains((1.50, -1.00, -3.00, 2.00, 3.20, -1.00, -1.50, 1.00))},
    "Broadcast": {"vareq_enabled": False, "width_enabled": False, "width_db": 0.0, "comp_enabled": True, "comp_mode": "Normal", "norm_enabled": True, "virtbass_pct": 25.0, "tone2_bands": _t2_with_gains((-1.50, -3.50, -2.50, 1.50, 3.00, -1.50, -2.50, 1.00))},
    "Workstation": {"vareq_enabled": False, "width_enabled": False, "width_db": 0.0, "comp_enabled": False, "comp_mode": "Normal", "norm_enabled": False, "virtbass_pct": 0.0, "tone2_bands": [list(b) for b in ISO_8BAND_FLAT]},
}

DEFAULT_CONFIG = {
    "dsp_enabled": True,
    "mic_enabled": True,
    "mic_beam_mode": "Cardioid",
    "mic_hpf_enabled": True,
    "mic_tm_lo_en": True, "mic_tm_hi_en": True,
    "mic_eq_lo": 0.0, "mic_eq_lo_f": 160.0, "mic_eq_lo_q": 0.707,
    "mic_eq_mid": 0.0, "mic_eq_mid_f": 3150.0, "mic_eq_mid_q": 1.400,
    "mic_eq_hi": 0.0, "mic_eq_hi_f": 8000.0, "mic_eq_hi_q": 0.707,
    "mic_lvl_enabled": False,
    "mic_lim_enabled": False,
    "mic_plosive_sc": True,
    "mic_sib_sc": True,
    "mic_lvl_thr": -20.0,
    "mic_pk_thr": -12.0,
    "mic_pre_db": 0.0,
    "mic_gain_db": 0.0,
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

def compute_vareq(vol_pct, vareq_on):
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
    return hpf, lo_f, lo_db, mid_f, mid_db, hi_db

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
        self.headset_mic = False
        self.last_vol = 65.0
        self.last_hpf = 60.3
        self.last_lo_db = 2.92
        self.last_hi_db = -0.08
        self.last_side_g = 0.0
        self._last_param_str = ""
        self._lock = threading.Lock()
        self._stop_event = threading.Event()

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
            CONFIG_FILE.write_text(json.dumps(self.config, indent=2) + "\n")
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

    def get_hw_source_port(self):
        out = run_cmd(["pactl", "list", "sources"])
        in_hw, active_port, hs_avail = False, "analog-input-internal-mic", False
        for line in out.splitlines():
            if line.startswith("\tName: "):
                in_hw = (line.split(":", 1)[1].strip() == HW_SOURCE_NAME)
            elif in_hw:
                s = line.strip()
                if s.startswith("analog-input-mic:") and "not available" not in s:
                    hs_avail = True
                elif s.startswith("Active Port:"):
                    active_port = s.split(":", 1)[1].strip()
        if active_port == "analog-input-mic" and not hs_avail:
            run_cmd(["pactl", "set-source-port", HW_SOURCE_NAME, "analog-input-internal-mic"])
            return "analog-input-internal-mic"
        return active_port if (active_port == "analog-input-mic" and hs_avail) else "analog-input-internal-mic"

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
        hpf, lo_f, lo_db, mid_f, mid_db, hi_db = compute_vareq(vol_pct, self.config["vareq_enabled"])
        self.last_vol, self.last_hpf, self.last_lo_db, self.last_hi_db = vol_pct, hpf, lo_db, hi_db

        lin_vol = 0.0 if vol_pct <= 0.5 else 3.5 * (10.0 ** ((-26.0 * (1.0 - (vol_pct / 100.0))) / 20.0))
        side_g = (0.85 * (max(0.0, min(7.5, self.config["width_db"])) / 7.5)) if self.config["width_enabled"] else 0.0
        self.last_side_g = side_g

        norm_wet = 1.00 if self.config["norm_enabled"] else 0.0
        vb_lin = (max(0.0, min(100.0, self.config["virtbass_pct"])) / 100.0) * 0.45

        # Keep mvol post-dynamics for 32-bit float headroom, but offset Apple AID22 Comp thresholds
        # by -vol_db so Comp engages at the exact same acoustic level per volume tick as macOS.
        vol_db = -26.0 * (1.0 - (max(0.0, min(100.0, vol_pct)) / 100.0))
        comp_on = bool(self.config.get("comp_enabled", True))
        is_mid = self.config.get("comp_mode") == "Midnight"
        mb_specs = [
            ("mb1_sc4", -24.0 if is_mid else max(-40.0, min(0.0, -22.46 - vol_db)), 4.0 if is_mid else 3.4, 3.5 if is_mid else 3.0),
            ("mb2_sc4", -22.0 if is_mid else max(-40.0, min(0.0, -15.88 - vol_db)), 3.5 if is_mid else 2.8, 3.0 if is_mid else 0.0),
            ("mb3_sc4", -22.0 if is_mid else max(-40.0, min(0.0, -15.04 - vol_db)), 3.5 if is_mid else 1.6, 3.5 if is_mid else 1.1),
            ("mb4_sc4", -22.0 if is_mid else max(-40.0, min(0.0, -15.13 - vol_db)), 3.0 if is_mid else 1.8, 2.5 if is_mid else 1.0),
        ]
        mb_params = " ".join(
            f'"{n}:Threshold level (dB)" {thr:.2f} "{n}:Ratio (1:n)" {rat:.2f} "{n}:Makeup gain (dB)" {mk:.2f}'
            for n, thr, rat, mk in mb_specs
        )
        dry_g, wet_g = (0.0, 1.0) if comp_on else (1.0, 0.0)

        parts = [
            f'"norm_mix_L:Gain 1" {1.0 - norm_wet:.3f} "norm_mix_L:Gain 2" {norm_wet:.3f}',
            f'"norm_mix_R:Gain 1" {1.0 - norm_wet:.3f} "norm_mix_R:Gain 2" {norm_wet:.3f}',
            f'"hp1_L:Freq" {hpf:.2f} "hp1_R:Freq" {hpf:.2f}',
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
        self.headset_mic = (self.get_hw_source_port() == "analog-input-mic")
        bm = "Omni" if self.headset_mic else self.config.get("mic_beam_mode", "Cardioid")
        g1, g2, prox = (1.0, -1.0, 12.0) if bm == "Cardioid" else ((1.0, -0.63, 9.5) if bm == "Supercardioid" else (0.5, 0.5, 0.0))
        hpf = 80.0 if self.config.get("mic_hpf_enabled", True) else 20.0
        tm_lo = bool(self.config.get("mic_tm_lo_en", self.config.get("mic_tonemeister", True)))
        tm_hi = bool(self.config.get("mic_tm_hi_en", self.config.get("mic_tonemeister", True)))
        elo, flo, qlo = float(self.config.get("mic_eq_lo", 0.0)), float(self.config.get("mic_eq_lo_f", 160.0)), float(self.config.get("mic_eq_lo_q", 1.200))
        emid, fmid, qmid = float(self.config.get("mic_eq_mid", 0.0)), float(self.config.get("mic_eq_mid_f", 3150.0)), float(self.config.get("mic_eq_mid_q", 1.400))
        ehi, fhi, qhi = float(self.config.get("mic_eq_hi", 0.0)), float(self.config.get("mic_eq_hi_f", 8000.0)), 0.707
        lvl_on = bool(self.config.get("mic_lvl_enabled", False))
        lim_on = bool(self.config.get("mic_lim_enabled", False))
        lvl_thr = float(self.config.get("mic_lvl_thr", -20.0))
        pk_thr = float(self.config.get("mic_pk_thr", -12.0))
        pl_sc = 130.0 if self.config.get("mic_plosive_sc", True) else 20.0
        sib_sc = 6.0 if self.config.get("mic_sib_sc", True) else 0.0
        pre_lin = 10.0 ** (max(0.0, float(self.config.get("mic_pre_db", 0.0))) / 20.0)
        out_lin = 10.0 ** (max(0.0, float(self.config.get("mic_gain_db", 0.0))) / 20.0)
        p_str = (
            f'"mic_hp_FL:Freq" {hpf:.1f} "mic_hp_FR:Freq" {hpf:.1f} "mic_pre_FL:Gain 1" {pre_lin:.4f} "mic_pre_FR:Gain 1" {pre_lin:.4f} '
            f'"mic_beam:Gain 1" {g1:.3f} "mic_beam:Gain 2" {g2:.3f} "mic_prox:Gain" {prox:.2f} '
            f'"mic_tm_lo:Gain" {3.0 if tm_lo else 0.0:.2f} "mic_tm_hi:Gain" {-22.0 if tm_hi else 0.0:.2f} '
            f'"mic_eq_lo:Freq" {flo:.1f} "mic_eq_lo:Gain" {elo:.2f} "mic_eq_lo:Q" {qlo:.3f} "mic_eq_mid:Freq" {fmid:.1f} "mic_eq_mid:Gain" {emid:.2f} "mic_eq_mid:Q" {qmid:.3f} "mic_eq_hi:Freq" {fhi:.1f} "mic_eq_hi:Gain" {ehi:.2f} "mic_eq_hi:Q" {qhi:.3f} '
            f'"mic_lvl_sc1:Freq" {pl_sc:.1f} "mic_lvl_sc2:Freq" {pl_sc:.1f} "mic_pk_sc:Gain" {sib_sc:.1f} "mbv_c1:Threshold level (dB)" {lvl_thr:.1f} "mbv_c2:Threshold level (dB)" {lvl_thr:.1f} "mbv_c3:Threshold level (dB)" {lvl_thr - 2.0:.1f} "mic_pk:Threshold level (dB)" {pk_thr:.1f} '
            f'"mic_lmix:Gain 1" {0.0 if lvl_on else 1.0:.1f} "mic_lmix:Gain 2" {1.0 if lvl_on else 0.0:.1f} '
            f'"mic_pmix:Gain 1" {0.0 if lim_on else 1.0:.1f} "mic_pmix:Gain 2" {1.0 if lim_on else 0.0:.1f} '
            f'"mic_gain:Gain 1" {out_lin:.4f}'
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
        self.headset_mic = (self.get_hw_source_port() == "analog-input-mic")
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
                f"Active 2-Way Split:   2250 Hz LR2 (RL/RR Woofers < 2.25 kHz | FL/FR Tweeters > 2.25 kHz)\n"
                f"HF Outer Stage Mix:   ±{self.last_side_g:.3f}\n"
                f"Mic Capture DSP:      {'Active' if self.config.get('mic_enabled', True) else 'Bypassed'} • {'Headset Mic (Beamformer Bypassed)' if self.headset_mic else self.config.get('mic_beam_mode', 'Cardioid')} • AGC {'On' if self.config.get('mic_lvl_enabled', False) else 'Off'} • Limiter {'On' if self.config.get('mic_lim_enabled', False) else 'Off'}"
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
                        if "on sink" in line or "on source" in line or "on card" in line or "on server" in line:
                            if "on card" in line or "on server" in line:
                                self.node_id = None
                                self.mic_node_id = None
                                self._last_param_str = ""
                                self._last_mic_param_str = ""
                            self.sync(force_routing=True)
                            threading.Timer(0.35, lambda: self.sync(force_routing=True)).start()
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
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self.orientation() == Qt.Orientation.Horizontal:
                ratio = event.position().x() / max(1, self.width())
            else:
                ratio = 1.0 - (event.position().y() / max(1, self.height()))
            val = self.minimum() + round(ratio * (self.maximum() - self.minimum()))
            self.setValue(max(self.minimum(), min(self.maximum(), val)))
        super().mousePressEvent(event)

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
    for i, f in enumerate(60.0 * ((20000.0 / 60.0) ** (k / 140.0)) for k in range(141))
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

def _vareq_resp_trig(c1, s1, c2, s2, vol_pct, vareq_on):
    hpf, lo_f, lo_db, mid_f, mid_db, hi_db = compute_vareq(vol_pct, vareq_on)
    return _bq_db_trig("hp", c1, s1, c2, s2, hpf, 0.707, 0.0) + _bq_db_trig("ls", c1, s1, c2, s2, lo_f, 1.25, lo_db) + _bq_db_trig("pk", c1, s1, c2, s2, mid_f, 1.60, mid_db) + _bq_db_trig("hs", c1, s1, c2, s2, 8000.0, 0.707, hi_db)

class ScaleBar(QWidget):
    def __init__(self, slider, lo, hi, marks):
        super().__init__()
        self.sl, self.lo, self.hi, self.marks = slider, lo, hi, marks
        self.setFixedHeight(15)

    def paintEvent(self, _):
        p = QPainter(self); p.setFont(QFont("Sans", 7))
        opt = QStyleOptionSlider(); self.sl.initStyleOption(opt)
        sr = self.sl.style().subControlRect(QStyle.ComplexControl.CC_Slider, opt, QStyle.SubControl.SC_SliderHandle, self.sl)
        hw = sr.width() if sr.isValid() else 16
        x0, x1 = hw / 2.0, max(hw / 2.0 + 1.0, self.width() - hw / 2.0)
        for val, txt in self.marks:
            x = round(x0 + (x1 - x0) * ((val - self.lo) / max(1e-6, self.hi - self.lo)))
            p.setPen(QColor("#475569")); p.drawLine(x, 0, x, 4)
            p.setPen(QColor("#94a3b8"))
            p.drawText(x - 20, 4, 40, 11, Qt.AlignmentFlag.AlignCenter, txt)

class EqCanvas(QWidget):
    def __init__(self, ctrl, on_change):
        super().__init__(); self.ctrl, self.on_change, self.sel_disp, self.dragging, self.active_param = ctrl, on_change, 4, None, "q"
        self.setMinimumHeight(215)
    def _r(self): return 40, 10, self.width() - 52, self.height() - 32
    def _fx(self, f): l, _, w, _ = self._r(); return l + w * (math.log10(max(60.0, min(20000.0, f)) / 60.0) / _LOG_SPAN)
    def _xf(self, x): l, _, w, _ = self._r(); return 60.0 * ((20000.0 / 60.0) ** max(0.0, min(1.0, (x - l) / max(1, w))))
    def _dy(self, d): _, t, _, h = self._r(); return t + h * (0.5 - max(-15.0, min(15.0, d)) / 30.0)
    def _yd(self, y): _, t, _, h = self._r(); return (0.5 - max(0.0, min(1.0, (y - t) / max(1, h)))) * 30.0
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
            b[0] = round(max(60.0, min(20000.0, b[0] * (1.03 if step > 0 else 1.0 / 1.03))), 1)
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
            p.setPen(QColor("#8b95a5")); p.drawText(x - 15, t + h + 14, 30, 14, Qt.AlignmentFlag.AlignCenter, f"{f // 1000}k" if f >= 1000 else str(f))
        for db in GRID_DB:
            y = int(self._dy(db)); p.setPen(QPen(QColor("#3b4252" if db == 0 else "#262b36"), 1.5 if db == 0 else 1)); p.drawLine(l, y, l + w, y)
            p.setPen(QColor("#8b95a5")); p.drawText(4, y - 7, 32, 14, Qt.AlignmentFlag.AlignRight, f"{db:+d}")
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
            t2 = sum(_bq_db_trig("ls" if ib == 0 else ("hs" if ib == 7 else "pk"), c1, s1, c2, s2, f0, 0.707 if ib in (0, 7) else q, g) for ib, (f0, q, g) in enumerate(bands)); vd = _vareq_resp_trig(c1, s1, c2, s2, self.ctrl.last_vol, self.ctrl.config["vareq_enabled"]); x = l + w * u
            yv, yt = self._dy(vd), self._dy(t2 + vd)
            vp.moveTo(QPointF(x, yv)) if j == 0 else vp.lineTo(QPointF(x, yv)); tp.moveTo(QPointF(x, yt)) if j == 0 else tp.lineTo(QPointF(x, yt)); fp.lineTo(QPointF(x, yt))
        fp.lineTo(l + w, self._dy(0.0)); gr = QLinearGradient(0, t, 0, t + h); gr.setColorAt(0.0, QColor(56, 189, 248, 58)); gr.setColorAt(1.0, QColor(244, 63, 94, 42))
        p.fillPath(fp, gr)
        dp = QPainterPath()
        hpf_now = self.ctrl.last_hpf
        for j, (u, c1, s1, c2, s2) in enumerate(_PLOT_GRID):
            lf_prot = _bq_db_trig("hp", c1, s1, c2, s2, hpf_now, 0.707, 0.0) + 2.0 * _bq_db_trig("hp", c1, s1, c2, s2, 70.0, 0.707, 0.0)
            hf_prot = _bq_db_trig("pk", c1, s1, c2, s2, 9250.0, 2.376, -4.0) + _bq_db_trig("hs", c1, s1, c2, s2, 16500.0, 0.707, -9.0)
            yd = self._dy(lf_prot + hf_prot)
            dp.moveTo(QPointF(l + w * u, yd)) if j == 0 else dp.lineTo(QPointF(l + w * u, yd))
        p.setPen(QPen(QColor("#64748b"), 1.2, Qt.PenStyle.DotLine)); p.drawPath(dp)
        p.setPen(QPen(QColor("#38bdf8"), 2.3)); p.drawPath(tp)
        p.setPen(QPen(QColor("#facc15"), 1.8, Qt.PenStyle.DashLine)); p.drawPath(vp)
        p.setPen(QColor("#38bdf8")); p.drawText(l + w - 310, t + 4, 95, 14, Qt.AlignmentFlag.AlignRight, "— Total Response")
        p.setPen(QColor("#facc15")); p.drawText(l + w - 210, t + 4, 95, 14, Qt.AlignmentFlag.AlignRight, "-- VarEQ Dynamic")
        p.setPen(QColor("#94a3b8")); p.drawText(l + w - 110, t + 4, 106, 14, Qt.AlignmentFlag.AlignRight, "... Driver Bandpass")
        for di, slot in enumerate(TONE2_DISPLAY_ORDER):
            f0, _, g = bands[slot]; x, y, r = self._fx(f0), self._dy(g), (9 if di == self.sel_disp else 7)
            p.setBrush(QColor(EQ_COLORS[di])); p.setPen(QPen(QColor("#ffffff" if di == self.sel_disp else "#111318"), 2)); p.drawEllipse(QPointF(x, y), r, r)
            p.setPen(QColor("#111318")); p.setFont(QFont("Sans", 7, QFont.Weight.Bold)); p.drawText(int(x - r), int(y - r), r * 2, r * 2, Qt.AlignmentFlag.AlignCenter, str(di + 1))

class WheelFader(ClickSlider):
    def __init__(self, on_wheel_q):
        super().__init__(Qt.Orientation.Vertical)
        self._on_wheel_q = on_wheel_q
    def wheelEvent(self, e):
        self._on_wheel_q(0.15 if e.angleDelta().y() > 0 else -0.15)
        e.accept()

class MicMeter(QWidget):
    def __init__(self):
        super().__init__()
        self.rms_db, self.pk_db, self.hold_db, self._hold_ticks = -60.0, -60.0, -60.0, 0
        self._rms_sq = 1e-6
        self._grad = None
        self.setFixedHeight(25)

    def resizeEvent(self, e):
        w = max(1, self.width() - 96)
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
        w, bh = self.width() - 96, 11
        p.fillRect(0, 2, w, bh, QColor("#14171f"))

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
        for db in (-48, -36, -24, -18, -14, -6, 0):
            x = int(w * ((db + 60.0) / 60.0))
            is_tgt = db in (-18, -14)
            p.setPen(QColor("#10b981" if is_tgt else "#475569"))
            p.drawLine(x, bh + 3, x, bh + 6)
            p.setPen(QColor("#34d399" if is_tgt else "#64748b"))
            p.drawText(max(0, min(w - 18, x - 9)), bh + 5, 18, 10, Qt.AlignmentFlag.AlignCenter, str(db))

        p.setPen(QColor("#cbd5e1")); p.setFont(QFont("Sans", 7))
        p.drawText(w + 4, 0, 92, bh + 4, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{self.rms_db:.0f} LUFS | {self.hold_db:.0f} dB")

class MicCanvas(QWidget):
    BANDS = (("mic_eq_lo_f", "mic_eq_lo", "mic_eq_lo_q", "#14b8a6", 160.0, 0.707),
             ("mic_eq_mid_f", "mic_eq_mid", "mic_eq_mid_q", "#38bdf8", 3150.0, 1.400),
             ("mic_eq_hi_f", "mic_eq_hi", "mic_eq_hi_q", "#f97316", 8000.0, 0.707))
    def __init__(self, ctrl, on_change):
        super().__init__(); self.ctrl, self.on_change, self.sel, self.drag = ctrl, on_change, 1, None
        self.setMinimumHeight(112)
        self.setToolTip("Drag node: Frequency & Gain • Scroll wheel: Q bandwidth")
    def _r(self): return 25, 8, self.width() - 32, self.height() - 26
    def _fx(self, f): l, _, w, _ = self._r(); return l + w * (math.log10(max(60.0, min(20000.0, f)) / 60.0) / _LOG_SPAN)
    def _xf(self, x): l, _, w, _ = self._r(); return 60.0 * ((20000.0 / 60.0) ** max(0.0, min(1.0, (x - l) / max(1, w))))
    def _dy(self, d): _, t, _, h = self._r(); return t + h * (0.5 - max(-18.0, min(18.0, d)) / 36.0)
    def _yd(self, y): _, t, _, h = self._r(); return (0.5 - max(0.0, min(1.0, (y - t) / max(1, h)))) * 36.0
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            c = self.ctrl.config
            best = min(range(3), key=lambda i: math.hypot(e.position().x() - self._fx(c.get(self.BANDS[i][0], self.BANDS[i][4])), e.position().y() - self._dy(c.get(self.BANDS[i][1], 0.0))))
            if math.hypot(e.position().x() - self._fx(c.get(self.BANDS[best][0], self.BANDS[best][4])), e.position().y() - self._dy(c.get(self.BANDS[best][1], 0.0))) < 18:
                self.sel = self.drag = best; self.update()
    def mouseMoveEvent(self, e):
        if self.drag is not None:
            fk, gk, _, _, _, _ = self.BANDS[self.drag]
            self.ctrl.config[fk] = round(self._xf(e.position().x()), 1)
            self.ctrl.config[gk] = max(-12.0, min(12.0, round(self._yd(e.position().y()) * 4.0) / 4.0))
            self.on_change(commit=True); self.update()
    def mouseReleaseEvent(self, _): self.drag = None
    def wheelEvent(self, e):
        if self.sel == 2:
            return
        _, _, qk, _, _, qd = self.BANDS[self.sel]
        self.ctrl.config[qk] = max(0.35, min(4.0, round(float(self.ctrl.config.get(qk, qd)) + (0.15 if e.angleDelta().y() > 0 else -0.15), 2)))
        self.on_change(commit=True); self.update()
    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); l, t, w, h = self._r()
        p.fillRect(self.rect(), QColor("#111318")); p.fillRect(l, t, w, h, QColor("#171a21")); p.setFont(QFont("Sans", 7))
        for f in (60, 150, 400, 1000, 3500, 8000, 20000):
            x = int(self._fx(f)); p.setPen(QPen(QColor("#262b36"), 1)); p.drawLine(x, t, x, t + h)
            p.setPen(QColor("#8b95a5")); p.drawText(x - 14, t + h + 4, 28, 13, Qt.AlignmentFlag.AlignCenter, f"{f//1000}k" if f >= 1000 else str(f))
        for db in (-12, 0, 12):
            y = int(self._dy(db)); p.setPen(QPen(QColor("#3b4252" if db == 0 else "#262b36"), 1.2 if db == 0 else 1)); p.drawLine(l, y, l + w, y)
            p.setPen(QColor("#8b95a5")); p.drawText(0, y - 6, 22, 12, Qt.AlignmentFlag.AlignRight, f"{db:+d}")
        c = self.ctrl.config; hpf = 80.0 if c.get("mic_hpf_enabled", True) else 20.0
        tm_lo, tm_hi = bool(c.get("mic_tm_lo_en", True)), bool(c.get("mic_tm_hi_en", True))
        flo, elo, qlo = float(c.get("mic_eq_lo_f", 160.0)), float(c.get("mic_eq_lo", 0.0)), float(c.get("mic_eq_lo_q", 1.200))
        fmid, emid, qmid = float(c.get("mic_eq_mid_f", 3150.0)), float(c.get("mic_eq_mid", 0.0)), float(c.get("mic_eq_mid_q", 1.400))
        fhi, ehi, qhi = float(c.get("mic_eq_hi_f", 8000.0)), float(c.get("mic_eq_hi", 0.0)), 0.707
        path = QPainterPath()
        for j, (u, c1, s1, c2, s2) in enumerate(_PLOT_GRID):
            db = (_bq_db_trig("hp", c1, s1, c2, s2, hpf, 0.707, 0.0)
                  + (_bq_db_trig("ls", c1, s1, c2, s2, 110.0, 0.707, 3.0) if tm_lo else 0.0)
                  + (_bq_db_trig("pk", c1, s1, c2, s2, 18500.0, 1.410, -22.0) if tm_hi else 0.0)
                  + _bq_db_trig("pk", c1, s1, c2, s2, flo, qlo, elo) + _bq_db_trig("pk", c1, s1, c2, s2, fmid, qmid, emid) + _bq_db_trig("hs", c1, s1, c2, s2, fhi, qhi, ehi))
            pt_xy = QPointF(l + w * u, self._dy(db)); path.moveTo(pt_xy) if j == 0 else path.lineTo(pt_xy)
        p.setPen(QPen(QColor("#38bdf8"), 2.0)); p.drawPath(path)
        vals = ((flo, elo, qlo), (fmid, emid, qmid), (fhi, ehi, qhi))
        for i, (_, _, _, col, _, _) in enumerate(self.BANDS):
            fi, gi, _ = vals[i]; x, y, r = self._fx(fi), self._dy(gi), (8 if i == self.sel else 6)
            p.setBrush(QColor(col)); p.setPen(QPen(QColor("#ffffff" if i == self.sel else "#111318"), 1.5)); p.drawEllipse(QPointF(x, y), r, r)
            p.setPen(QColor("#111318")); p.setFont(QFont("Sans", 6, QFont.Weight.Bold)); p.drawText(int(x - r), int(y - r), r * 2, r * 2, Qt.AlignmentFlag.AlignCenter, str(i + 1))
        p.setPen(QColor("#64748b")); p.setFont(QFont("Sans", 7, QFont.Weight.Bold))
        p.drawText(l + 6, t + 2, 110, 13, Qt.AlignmentFlag.AlignLeft, "VOICE EQUALIZER")
        sf, sg, sq = vals[self.sel]; ftxt = f"{sf/1000:.1f}kHz" if sf >= 1000 else f"{int(sf)}Hz"
        p.setPen(QColor("#cbd5e1")); p.setFont(QFont("Sans", 7)); p.drawText(l + w - 180, t + 2, 176, 13, Qt.AlignmentFlag.AlignRight, f"Band {self.sel+1}: {ftxt} • {sg:+.1f}dB • {'Shelf' if self.sel == 2 else f'Q {sq:.2f}'}")

class ControlWindow(QDialog):
    def __init__(self, ctrl, on_sync):
        super().__init__()
        self.ctrl = ctrl
        self.on_sync = on_sync
        self.setWindowTitle(f"MacBook 12 Audio DSP v{APP_VERSION}")
        self.setWindowFlags(Qt.WindowType.Window)
        self.setMinimumWidth(680)

        root = QVBoxLayout(self); root.setContentsMargins(14, 12, 14, 12); root.setSpacing(10)

        top = QHBoxLayout(); top.setSpacing(10)
        self.cb_master = QCheckBox("DSP / Auto-Routing")
        self.cb_master.toggled.connect(lambda c: self._set("dsp_enabled", c, True))
        top.addWidget(self.cb_master); top.addStretch(); top.addWidget(QLabel("Profile:"))
        self.cb_profile = QComboBox(); self.cb_profile.addItems(ALL_PROFILES); self.cb_profile.setMinimumWidth(165)
        self.cb_profile.currentTextChanged.connect(self._on_profile)
        top.addWidget(self.cb_profile)
        self.btn_save = QPushButton("Save Profile"); self.btn_save.clicked.connect(self._on_save)
        top.addWidget(self.btn_save)
        root.addLayout(top)

        self.tabs = QTabWidget()

        t1 = QWidget(); c1 = QHBoxLayout(t1); c1.setContentsMargins(12, 12, 12, 12); c1.setSpacing(18)
        l1 = QVBoxLayout(); l1.setSpacing(10); l1.addWidget(_hdr("Loudness & Multiband Dynamics"))
        self.cb_vareq = QCheckBox("Adaptive Loudness")
        self.cb_vareq.toggled.connect(lambda c: self._set("vareq_enabled", c))
        row_mb = QHBoxLayout(); row_mb.setSpacing(10)
        self.cb_comp = QCheckBox("Multiband Dynamics")
        self.cb_comp.toggled.connect(lambda c: self._set("comp_enabled", c))
        self.rb_norm = QRadioButton("Normal")
        self.rb_mid = QRadioButton("Midnight")
        self.bg_comp = QButtonGroup(self)
        self.bg_comp.addButton(self.rb_norm); self.bg_comp.addButton(self.rb_mid)
        self.rb_norm.toggled.connect(lambda c: self._set("comp_mode", "Normal") if c else None)
        self.rb_mid.toggled.connect(lambda c: self._set("comp_mode", "Midnight") if c else None)
        row_mb.addWidget(self.cb_comp); row_mb.addStretch()
        row_mb.addWidget(self.rb_norm); row_mb.addWidget(self.rb_mid)
        self.cb_norm = QCheckBox("Loudness Normalizer (RMS)")
        self.cb_norm.toggled.connect(lambda c: self._set("norm_enabled", c))
        l1.addWidget(self.cb_vareq); l1.addLayout(row_mb); l1.addWidget(self.cb_norm); l1.addStretch()

        r1 = QVBoxLayout(); r1.setSpacing(12); r1.addWidget(_hdr("4-Channel Array & Bass"))
        self.lbl_vb, self.sl_vb = self._slider(r1, "Virtual Bass Exciter", 0, 100, 1.0, "virtbass_pct")
        self.cb_width, self.sl_width = self._slider(r1, "Outer Stage Width", 0, 75, 0.1, "width_db", "width_enabled")
        lbl_arr = QLabel("Active 2-Way Split (2250 Hz LR2): Inner RL/RR Woofers • Outer FL/FR Tweeters")
        lbl_arr.setStyleSheet("color: palette(mid); font-size: 11px;")
        lbl_arr.setWordWrap(True)
        r1.addWidget(lbl_arr); r1.addStretch()
        c1.addLayout(l1, 1); c1.addWidget(_vline()); c1.addLayout(r1, 1)
        self.tabs.addTab(t1, "General")

        t4 = QWidget(); v4 = QVBoxLayout(t4); v4.setContentsMargins(10, 10, 10, 10); v4.setSpacing(8)
        pills = QHBoxLayout(); pills.setSpacing(4)
        self.eq_pills = []
        for di in range(8):
            b = QPushButton(); b.setCheckable(True); b.setStyleSheet("font-size: 11px; padding: 3px 5px;")
            b.clicked.connect(lambda _, idx=di: (setattr(self.eq_canvas, "sel_disp", idx), self.sync_widgets(), self.eq_canvas.update()))
            pills.addWidget(b, 1); self.eq_pills.append(b)
        v4.addLayout(pills)

        self.eq_canvas = EqCanvas(self.ctrl, self._on_canvas_change)
        v4.addWidget(self.eq_canvas, 1)

        insp = QHBoxLayout(); insp.setSpacing(8)
        self.lbl_eq_sel = QLabel("Band 5:")
        self.lbl_eq_sel.setStyleSheet("font-weight: 600;")
        self.sp_eq_f = QDoubleSpinBox(); self.sp_eq_f.setRange(60.0, 20000.0); self.sp_eq_f.setDecimals(1); self.sp_eq_f.setSingleStep(10.0); self.sp_eq_f.setSuffix(" Hz")
        self.sp_eq_g = QDoubleSpinBox(); self.sp_eq_g.setRange(-12.0, 12.0); self.sp_eq_g.setDecimals(2); self.sp_eq_g.setSingleStep(0.25); self.sp_eq_g.setSuffix(" dB")
        self.sp_eq_q = QDoubleSpinBox(); self.sp_eq_q.setRange(0.10, 10.00); self.sp_eq_q.setDecimals(2); self.sp_eq_q.setSingleStep(0.05); self.sp_eq_q.setPrefix("Q ")
        self.sl_eq_fine = ClickSlider(Qt.Orientation.Horizontal); self.sl_eq_fine.setRange(0, 1000)

        self.sp_eq_f.valueChanged.connect(lambda v: (self._set_eq_param("freq"), self._set_t2(self.eq_canvas.selected_slot(), 0, v)))
        self.sp_eq_g.valueChanged.connect(lambda v: (self._set_eq_param("gain"), self._set_t2(self.eq_canvas.selected_slot(), 2, v)))
        self.sp_eq_q.valueChanged.connect(lambda v: (self._set_eq_param("q"), self._set_t2(self.eq_canvas.selected_slot(), 1, v)))
        for sp, key in ((self.sp_eq_f, "freq"), (self.sp_eq_g, "gain"), (self.sp_eq_q, "q")):
            sp.installEventFilter(self)
            sp.setProperty("eq_param", key)
        self.sl_eq_fine.valueChanged.connect(self._on_fine_slider)

        insp.addWidget(self.lbl_eq_sel); insp.addWidget(self.sp_eq_f); insp.addWidget(self.sp_eq_g); insp.addWidget(self.sp_eq_q)
        insp.addWidget(self.sl_eq_fine, 1)
        v4.addLayout(insp)

        utils = QHBoxLayout(); utils.setSpacing(6)
        for btxt, fn in [
            ("+1 dB Low Shelf", lambda: self._set_t2(0, 2, min(12.0, self.ctrl.config["tone2_bands"][0][2] + 1.0))),
            ("Apple Default", self._apple_t2),
            ("Flatten (ISO)", self._flat_t2),
            ("Smooth Curve", self._smooth_t2),
            ("+1 dB High Shelf", lambda: self._set_t2(7, 2, min(12.0, self.ctrl.config["tone2_bands"][7][2] + 1.0))),
        ]:
            b = QPushButton(btxt); b.clicked.connect(fn); utils.addWidget(b, 1)
        v4.addLayout(utils)
        self.tabs.addTab(t4, "Equalizer")

        t_mic = QWidget(); cm = QHBoxLayout(t_mic); cm.setContentsMargins(10, 10, 10, 10); cm.setSpacing(12)
        lw = QWidget(t_mic); lw.setFixedWidth(225)
        lm = QVBoxLayout(lw); lm.setContentsMargins(0, 0, 0, 0); lm.setSpacing(9)
        self.cb_mic_en = QCheckBox("Enable Microphone DSP")
        self.cb_mic_en.toggled.connect(lambda c: self._set("mic_enabled", c, True))
        row_bm = QHBoxLayout(); row_bm.setSpacing(6); row_bm.addWidget(QLabel("Pattern:"))
        self.cb_beam = QComboBox(); self.cb_beam.addItems(["Cardioid", "Supercardioid", "Omni"])
        self.cb_beam.currentTextChanged.connect(lambda s: self._set("mic_beam_mode", s))
        row_bm.addWidget(self.cb_beam); row_bm.addStretch()
        self.cb_mhpf = QCheckBox("High-Pass (80 Hz)")
        self.cb_mhpf.toggled.connect(lambda c: self._set("mic_hpf_enabled", c))
        self.cb_tm_lo = QCheckBox("Proximity Warmth (110 Hz)")
        self.cb_tm_lo.toggled.connect(lambda c: self._set("mic_tm_lo_en", c))
        self.cb_tm_hi = QCheckBox("Ultrasonic Notch (18.5 kHz)")
        self.cb_tm_hi.toggled.connect(lambda c: self._set("mic_tm_hi_en", c))
        b_mrst = QPushButton("Reset"); b_mrst.setFixedWidth(90); b_mrst.clicked.connect(self._reset_mic)
        lm.addWidget(self.cb_mic_en)
        self.lbl_mpre, self.sl_mpre = self._slider(lm, "Pre-Gain (+0.0 dB)", 0, 240, 0.1, "mic_pre_db", marks=((0, "0"), (60, "+6"), (120, "+12"), (180, "+18"), (240, "+24dB")), step=60)
        lm.addLayout(row_bm); lm.addWidget(self.cb_mhpf); lm.addWidget(self.cb_tm_lo); lm.addWidget(self.cb_tm_hi)
        lm.addStretch(); lm.addWidget(b_mrst)

        rm = QVBoxLayout(); rm.setSpacing(8)
        self.mic_canvas = MicCanvas(self.ctrl, self._on_canvas_change); rm.addWidget(self.mic_canvas, 1)
        self.mic_meter = MicMeter(); rm.addWidget(self.mic_meter)
        r_stages = QHBoxLayout(); r_stages.setSpacing(12)

        st1 = QVBoxLayout(); st1.setSpacing(4)
        r_s1 = QHBoxLayout(); r_s1.setSpacing(8)
        self.cb_mlvl = QCheckBox("Multiband AGC"); self.cb_mlvl.toggled.connect(lambda c: self._set("mic_lvl_enabled", c))
        self.cb_mplos = QCheckBox("Subsonic SC"); self.cb_mplos.toggled.connect(lambda c: self._set("mic_plosive_sc", c))
        self.cb_msib = QCheckBox("HF De-Esser"); self.cb_msib.toggled.connect(lambda c: self._set("mic_sib_sc", c))
        r_s1.addWidget(self.cb_mlvl); r_s1.addWidget(self.cb_mplos); r_s1.addWidget(self.cb_msib); r_s1.addStretch()
        st1.addLayout(r_s1)
        self.lbl_mlvl_thr, self.sl_mlvl_thr = self._slider(st1, "AGC Threshold", -30, -6, 1.0, "mic_lvl_thr", marks=((-30, "-30"), (-24, "-24"), (-18, "-18"), (-12, "-12"), (-6, "-6dB")), step=6)

        st2 = QVBoxLayout(); st2.setSpacing(4)
        self.cb_mlim = QCheckBox("Peak Limiter"); self.cb_mlim.toggled.connect(lambda c: self._set("mic_lim_enabled", c))
        st2.addWidget(self.cb_mlim)
        self.lbl_mpk_thr, self.sl_mpk_thr = self._slider(st2, "Limiter Ceiling", -20, -2, 1.0, "mic_pk_thr", marks=((-20, "-20"), (-14, "-14"), (-8, "-8"), (-2, "-2dB")), step=6)

        r_stages.addLayout(st1, 3); r_stages.addWidget(_vline()); r_stages.addLayout(st2, 2)
        rm.addLayout(r_stages)

        self.lbl_mgain, self.sl_mgain = self._slider(rm, "Output Gain", 0, 180, 0.1, "mic_gain_db", marks=((0, "0"), (60, "+6"), (120, "+12"), (180, "+18dB")), step=60)
        cm.addWidget(lw, 0); cm.addWidget(_vline()); cm.addLayout(rm, 1)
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
        h5.addWidget(nav); h5.addWidget(st, 1)
        self.tabs.addTab(t5, "Advanced")

        root.addWidget(self.tabs); root.addWidget(_hline())
        ft = QHBoxLayout()
        self.footer_lbl = QLabel("CS4208 4-Channel TDM • 44.1 kHz / 32-bit Float")
        self.footer_lbl.setStyleSheet("color: palette(mid); font-size: 11px;")
        ft.addWidget(self.footer_lbl); ft.addStretch()
        b_rst = QPushButton("Reset Profile"); b_rst.clicked.connect(lambda: self._on_profile(self.ctrl.config["active_profile"]))
        b_cls = QPushButton("Close"); b_cls.clicked.connect(self.hide)
        ft.addWidget(b_rst); ft.addWidget(b_cls); root.addLayout(ft)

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
        self.ctrl.config[key] = val
        if routing:
            self.ctrl.save_config(); self.ctrl.sync(force_routing=True); self.on_sync()
            if key == "mic_enabled" and self.isVisible() and self.tabs.currentIndex() == 2:
                self._stop_meter(); self._start_meter()
        else:
            self.sync_widgets(); self._sync_timer.start()

    def eventFilter(self, obj, event):
        if event.type() == event.Type.FocusIn and obj.property("eq_param"):
            self._set_eq_param(obj.property("eq_param"))
        return super().eventFilter(obj, event)

    def _set_eq_param(self, param):
        if self.eq_canvas.active_param != param:
            self.eq_canvas.active_param = param
            self.sync_widgets()

    def _on_fine_slider(self, pos):
        slot = self.eq_canvas.selected_slot()
        p = self.eq_canvas.active_param
        t = pos / 1000.0
        if p == "q" and slot in (0, 7):
            p = "gain"
        if p == "freq":
            self._set_t2(slot, 0, round(60.0 * ((20000.0 / 60.0) ** t), 1))
        elif p == "gain":
            self._set_t2(slot, 2, round((-12.0 + 24.0 * t) * 4.0) / 4.0)
        else:
            self._set_t2(slot, 1, round(0.10 + 9.90 * t, 2))

    def _flush_sync(self):
        self.ctrl.save_config()
        self.ctrl.apply_params(self.ctrl.last_vol)
        self.ctrl.apply_mic_params()

    def _reset_mic(self):
        for k, v in (("mic_beam_mode", "Cardioid"), ("mic_hpf_enabled", True), ("mic_tm_lo_en", True), ("mic_tm_hi_en", True), ("mic_eq_lo", 0.0), ("mic_eq_lo_f", 160.0), ("mic_eq_lo_q", 0.707), ("mic_eq_mid", 0.0), ("mic_eq_mid_f", 3150.0), ("mic_eq_mid_q", 1.400), ("mic_eq_hi", 0.0), ("mic_eq_hi_f", 8000.0), ("mic_eq_hi_q", 0.707), ("mic_lvl_enabled", False), ("mic_lim_enabled", False), ("mic_plosive_sc", True), ("mic_sib_sc", True), ("mic_lvl_thr", -20.0), ("mic_pk_thr", -12.0), ("mic_pre_db", 0.0), ("mic_gain_db", 0.0)):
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
        self._pending_profile = name
        self._prof_timer.start()

    def _apply_pending_profile(self):
        if self._pending_profile:
            self.ctrl.apply_profile(self._pending_profile)
            self.on_sync()

    def _on_save(self):
        self.ctrl.save_user_profile(); self.on_sync()

    def sync_widgets(self):
        c = self.ctrl.config
        self.cb_master.blockSignals(True); self.cb_master.setChecked(c["dsp_enabled"]); self.cb_master.blockSignals(False)
        agc_en = bool(c.get("mic_lvl_enabled", False))
        lim_en = bool(c.get("mic_lim_enabled", False))
        for w in (self.cb_mplos, self.cb_msib, self.lbl_mlvl_thr, self.sl_mlvl_thr): w.setEnabled(agc_en)
        for w in (self.lbl_mpk_thr, self.sl_mpk_thr): w.setEnabled(lim_en)
        for w, val in [(self.cb_mic_en, c.get("mic_enabled", True)), (self.cb_mhpf, c.get("mic_hpf_enabled", True)), (self.cb_tm_lo, c.get("mic_tm_lo_en", True)), (self.cb_tm_hi, c.get("mic_tm_hi_en", True)), (self.cb_mlvl, agc_en), (self.cb_mplos, c.get("mic_plosive_sc", True)), (self.cb_mlim, lim_en), (self.cb_msib, c.get("mic_sib_sc", True))]:
            w.blockSignals(True); w.setChecked(val); w.blockSignals(False)
        hs = bool(self.ctrl.headset_mic)
        self.cb_beam.setEnabled(not hs)
        self.cb_beam.setToolTip("Disabled: 3.5 mm headset mic is mono (beamformer auto-bypassed)" if hs else "Select dual-mic array polar pickup pattern")
        self.cb_beam.blockSignals(True); self.cb_beam.setCurrentText("Omni" if hs else c.get("mic_beam_mode", "Cardioid")); self.cb_beam.blockSignals(False)
        self.lbl_mlvl_thr.setText(f"AGC Threshold ({c.get('mic_lvl_thr', -20.0):.0f} dB)")
        self.lbl_mpk_thr.setText(f"Limiter Ceiling ({c.get('mic_pk_thr', -12.0):.0f} dB)")
        self.lbl_mpre.setText(f"Pre-Gain (+{c.get('mic_pre_db', 0.0):.1f} dB)")
        self.lbl_mgain.setText(f"Output Gain (+{c.get('mic_gain_db', 0.0):.1f} dB)")
        for sl, val in [(self.sl_mpre, int(round(c.get("mic_pre_db", 0.0) * 10))), (self.sl_mlvl_thr, int(round(c.get("mic_lvl_thr", -20.0)))), (self.sl_mpk_thr, int(round(c.get("mic_pk_thr", -12.0)))), (self.sl_mgain, int(round(c.get("mic_gain_db", 0.0) * 10)))]:
            sl.blockSignals(True); sl.setValue(val); sl.blockSignals(False)
        if self.isVisible() and self.tabs.currentIndex() == 2:
            self.mic_canvas.update()
        self.cb_profile.blockSignals(True); self.cb_profile.setCurrentText(c["active_profile"]); self.cb_profile.blockSignals(False)
        self.btn_save.setEnabled(c["active_profile"] in ("User 1", "User 2"))

        comp_on = bool(c.get("comp_enabled", True))
        is_mid = c.get("comp_mode") == "Midnight"
        for w, val in [(self.cb_vareq, c["vareq_enabled"]), (self.cb_width, c["width_enabled"]),
                       (self.cb_comp, comp_on), (self.cb_norm, c["norm_enabled"])]:
            w.blockSignals(True); w.setChecked(val); w.blockSignals(False)

        self.rb_norm.blockSignals(True); self.rb_mid.blockSignals(True)
        self.rb_norm.setChecked(not is_mid); self.rb_mid.setChecked(is_mid)
        self.rb_norm.setEnabled(comp_on); self.rb_mid.setEnabled(comp_on)
        self.rb_norm.blockSignals(False); self.rb_mid.blockSignals(False)

        self.cb_width.setText(f"Outer Stage Width (+{c['width_db']:.1f} dB)")
        self.lbl_vb.setText(f"Virtual Bass Exciter ({c['virtbass_pct']:.0f}%)")

        for sl, val in [(self.sl_width, int(round(c["width_db"] * 10))),
                        (self.sl_vb, int(round(c["virtbass_pct"]))),
                        ]:
            sl.blockSignals(True); sl.setValue(val); sl.blockSignals(False)

        bands = c["tone2_bands"]
        for di, slot in enumerate(TONE2_DISPLAY_ORDER):
            f0 = bands[slot][0]
            self.eq_pills[di].setChecked(di == self.eq_canvas.sel_disp)
            self.eq_pills[di].setText(f"{di + 1}: {f0/1000:.1f}kHz" if f0 >= 1000 else f"{di + 1}: {int(f0)}Hz")
        sel_di = self.eq_canvas.sel_disp
        sel_slot = self.eq_canvas.selected_slot()
        is_shelf = sel_slot in (0, 7)
        if is_shelf and self.eq_canvas.active_param == "q":
            self.eq_canvas.active_param = "gain"
        self.sp_eq_q.setEnabled(not is_shelf)
        f0, q_val, gain = bands[sel_slot]
        self.lbl_eq_sel.setText(f"Band {sel_di + 1}:")
        for w, val in [(self.sp_eq_f, f0), (self.sp_eq_g, gain), (self.sp_eq_q, 0.707 if is_shelf else q_val)]:
            w.blockSignals(True); w.setValue(val); w.blockSignals(False)
        ap = self.eq_canvas.active_param
        spos = int(round((math.log10(max(60.0, f0) / 60.0) / _LOG_SPAN) * 1000)) if ap == "freq" else (
            int(round(((gain + 12.0) / 24.0) * 1000)) if ap == "gain" else int(round(((q_val - 0.10) / 9.90) * 1000)))
        self.sl_eq_fine.blockSignals(True); self.sl_eq_fine.setValue(max(0, min(1000, spos))); self.sl_eq_fine.blockSignals(False)
        if self.isVisible() and self.tabs.currentIndex() == 1:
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

        self.act_master = self.menu.addAction("DSP / Auto-Routing")
        self.act_master.setCheckable(True)
        self.act_master.triggered.connect(lambda c: self._tog("dsp_enabled", c, True))
        self.act_mic = self.menu.addAction("Mic DSP")
        self.act_mic.setCheckable(True)
        self.act_mic.triggered.connect(lambda c: self._tog("mic_enabled", c, True))

        prof_menu = self.menu.addMenu("Active Profile")
        self.prof_acts = {}
        for name in ALL_PROFILES:
            a = prof_menu.addAction(name)
            a.setCheckable(True)
            a.triggered.connect(lambda _, n=name: (self.ctrl.apply_profile(n), self.sync_ui()))
            self.prof_acts[name] = a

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
            self.win.footer_lbl.setText(text)
        if self.win.isVisible() and self.win.tabs.currentIndex() == 1:
            self.win.eq_canvas.update()

def main():
    sys.excepthook = lambda *a: None
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    tray = MacBookDspTray(app)
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
