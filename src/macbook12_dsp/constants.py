"""Shared Acoustic Constants, Apple D20 Filter Tables, Profiles, & 4-Anchor VarEQ Math."""

import json
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "macbook12-dsp"
CONFIG_FILE = CONFIG_DIR / "config.json"
ICON_DIR = Path.home() / ".local" / "share" / "macbook12-dsp" / "assets"

TONE2_APPLE = [
    [80.00, 0.707, 0.00], [148.99, 2.039, -2.03], [298.96, 2.275, -3.24], [411.17, 2.000, 2.50],
    [3119.27, 1.190, 2.12], [8320.31, 2.647, -1.50], [13351.23, 3.244, -2.00], [15000.00, 0.707, 0.00],
]
ISO_8BAND_FLAT = [
    [63.0, 0.707, 0.0], [125.0, 1.414, 0.0], [250.0, 1.414, 0.0], [500.0, 1.414, 0.0],
    [1000.0, 1.414, 0.0], [2000.0, 1.414, 0.0], [4000.0, 1.414, 0.0], [8000.0, 0.707, 0.0],
]
TONE3_DRIVER_GAINS = (
    ("fl_e1", 5.50), ("fl_e2", -13.20), ("fl_e3", -8.94), ("fl_e4", 8.24), ("fl_e5", -4.50), ("fl_e6", -8.12),
    ("fr_e1", -2.83), ("fr_e2", 3.30), ("fr_e3", -11.95), ("fr_e4", -6.50),
    ("rl_e1", 2.64), ("rl_e2", 7.33), ("rl_e3", -4.04), ("rl_e4", 7.25), ("rl_e5", -3.02), ("rl_e6", -16.61), ("rl_e7", -10.26),
    ("rr_e1", -1.45), ("rr_e2", 6.17), ("rr_e3", -20.53), ("rr_e4", 3.50), ("rr_e5", 9.06), ("rr_e6", -11.30),
)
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
    "dsp_enabled": True, "hpf_enabled": True, "hpf_freq": 55.0, "xo_enabled": True, "xo_freq": 2250.0,
    "mb_thr_off": 0.0, "mb_rat_mult": 1.0, "tone3_enabled": True, "mb_solo": [False]*4, "mb_mute": [False]*4,
    "mic_enabled": True, "mic_beam_mode": "Cardioid", "mic_hpf_enabled": True, "mic_hpf_freq": 80.0,
    "mic_tm_lo_en": True, "mic_tm_lo_db": 3.0, "mic_tm_hi_en": True, "mic_tm_hi_freq": 18500.0,
    "mic_eq_lo": 0.0, "mic_eq_lo_f": 160.0, "mic_eq_lo_q": 0.707,
    "mic_eq_mid": 0.0, "mic_eq_mid_f": 3150.0, "mic_eq_mid_q": 1.400,
    "mic_eq_hi": 0.0, "mic_eq_hi_f": 8000.0, "mic_eq_hi_q": 0.707,
    "mic_gate_enabled": False, "mic_gate_thr": -42.0, "mic_gate_range": -30.0,
    "mic_lvl_enabled": False, "mic_lim_enabled": False, "mic_plosive_sc": True, "mic_sib_sc": True,
    "mic_lvl_thr": -20.0, "mic_pk_thr": -12.0, "mic_pre_db": 0.0, "mic_out_enabled": True, "mic_gain_db": 0.0,
    "mic_brickwall_enabled": True, "active_profile": "Apple-Like", **PRESETS["Apple-Like"],
    "user_profiles": {"User 1": json.loads(json.dumps(PRESETS["Apple-Like"])), "User 2": json.loads(json.dumps(PRESETS["Workstation"]))},
}

def compute_vareq(vol_pct: float, vareq_on: bool, depth_pct: float = 100.0):
    v = max(0.0, min(100.0, vol_pct)) / 100.0
    if not vareq_on:
        return 75.0, 115.0, 0.0, 200.0, 0.0, 0.0
    if v <= 0.062:
        hpf, lo_f, lo_db, mid_f, mid_db, hi_db = 55.0, 165.0, 16.0, 200.0, 0.0, 8.0
    elif v <= 0.312:
        t = (v - 0.062) / 0.250
        hpf, lo_f, lo_db, mid_f, mid_db, hi_db = 55.0, 165.0 - 45.0 * t, 16.0 - 9.5 * t, 200.0, -2.0 * t, 8.0 - 5.0 * t
    elif v <= 0.562:
        t = (v - 0.312) / 0.250
        hpf, lo_f, lo_db, mid_f, mid_db, hi_db = 55.0, 120.0 - 15.0 * t, 6.5 - 2.0 * t, 200.0, -2.0, 3.0 - 1.5 * t
    elif v <= 0.812:
        t = (v - 0.562) / 0.250
        hpf, lo_f, lo_db, mid_f, mid_db, hi_db = 55.0 + 15.0 * t, 105.0, 4.5 - 10.5 * t, 200.0 + 30.0 * t, -2.0 + 0.5 * t, 1.5 - 4.5 * t
    else:
        t = (v - 0.812) / 0.188
        hpf, lo_f, lo_db, mid_f, mid_db, hi_db = 70.0, 105.0, -6.0, 230.0, -1.5, -3.0 - 1.0 * t
    sc = max(0.0, min(1.5, depth_pct / 100.0))
    return hpf, lo_f, lo_db * sc, mid_f, mid_db * sc, hi_db * sc
