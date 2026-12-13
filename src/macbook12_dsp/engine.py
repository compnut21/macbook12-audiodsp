"""Headless PipeWire DSP Engine — zero PyQt6 dependency."""

import json, re, subprocess, threading
from .constants import CONFIG_DIR, CONFIG_FILE, DEFAULT_CONFIG, PRESETS, TONE2_APPLE, TONE3_DRIVER_GAINS, compute_vareq
from .hardware import DSP_MIC_NODE, DSP_SINK_NAME, DSP_SOURCE_NAME, PORT_HEADPHONES, PORT_SPEAKERS, probe_hardware
from .pulse import PulseClient

def _run(cmd, check=False):
    try:
        return subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL).strip()
    except subprocess.CalledProcessError:
        if check:
            raise
        return ""

class DspEngine:
    def __init__(self, force_hw: bool = False):
        self.hw = probe_hardware(force=force_hw)
        self.pa = PulseClient()
        self.config = self.load_config()
        self.node_id = None
        self.mic_node_id = None
        self.mode = "unknown"
        self.last_vol = 65.0
        self.last_hpf = 60.3
        self.last_lo_db = 2.92
        self.last_hi_db = -0.08
        self.last_side_g = 0.0
        self._last_param_str = ""
        self._last_mic_param_str = ""
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._ev_timer = None
        self._post_timer = None
        self._pw_pending = None
        self._pw_cond = threading.Condition()
        self.on_state_callbacks = []
        threading.Thread(target=self._pw_worker, daemon=True).start()

    def _emit_state(self, text: str, active: bool):
        for cb in self.on_state_callbacks:
            try:
                cb(text, active)
            except Exception:
                pass

    def load_config(self) -> dict:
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

    def apply_profile(self, name: str):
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

    def find_node_id(self, target_name: str):
        cid = None
        for line in _run(["pw-cli", "ls", "Node"]).splitlines():
            m = re.match(r"^\s*id\s+(\d+),", line)
            if m:
                cid = m.group(1)
            elif cid and target_name in line:
                return cid
        return None

    def apply_params(self, vol_pct: float):
        if not self.node_id:
            self.node_id = self.find_node_id(DSP_SINK_NAME)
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
        vol_db = -26.0 * (1.0 - (max(0.0, min(100.0, vol_pct)) / 100.0))
        comp_on = bool(self.config.get("comp_enabled", True))
        x1, x2, x3 = [float(v) for v in self.config.get("mb_xovers", [180.18, 1147.32, 6794.81])]
        thrs = [float(v) for v in self.config.get("mb_thr", [-22.46, -15.88, -15.04, -15.13])]
        rats = [float(v) for v in self.config.get("mb_rat", [3.4, 2.8, 1.6, 1.8])]
        mks = [float(v) for v in self.config.get("mb_mk", [3.0, 0.0, 1.1, 1.0])]
        solos, mutes = self.config.get("mb_solo", [False]*4), self.config.get("mb_mute", [False]*4)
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
            f'"comp_mix_L:Gain 1" {dry_g:.1f} "comp_mix_L:Gain 2" {wet_g:.1f} "comp_mix_R:Gain 1" {dry_g:.1f} "comp_mix_R:Gain 2" {wet_g:.1f}',
            mb_params,
            f'"sum_FL:Gain 2" {side_g:.4f} "sum_FR:Gain 2" {-side_g:.4f}',
            f'"cf_hf_sc4:Threshold level (dB)" {max(-40.0, min(0.0, -12.50 - vol_db)):.2f} "buzz_lf_sc4:Threshold level (dB)" {max(-40.0, min(0.0, -6.18 - vol_db)):.2f}',
            f'"vol_FL:Gain 1" {lin_vol:.5f} "vol_FR:Gain 1" {lin_vol:.5f} "vol_RL:Gain 1" {lin_vol:.5f} "vol_RR:Gain 1" {lin_vol:.5f}',
        ]
        t3_en = bool(self.config.get("tone3_enabled", True))
        parts.append(" ".join(f'"{n}:Gain" {g if t3_en else 0.0:.2f}' for n, g in TONE3_DRIVER_GAINS))
        for idx, (freq, q_val, gain) in enumerate(self.config["tone2_bands"], start=1):
            parts.append(f'"t2_{idx}_L:Freq" {freq:.2f} "t2_{idx}_L:Q" {q_val:.3f} "t2_{idx}_L:Gain" {gain:.2f} "t2_{idx}_R:Freq" {freq:.2f} "t2_{idx}_R:Q" {q_val:.3f} "t2_{idx}_R:Gain" {gain:.2f}')

        param_str = " ".join(parts)
        if param_str == self._last_param_str:
            return
        self._last_param_str = param_str
        self._enqueue_pw_params(self.node_id, param_str)

    def _enqueue_pw_params(self, nid: str, p_str: str):
        with self._pw_cond:
            self._pw_pending = (str(nid), p_str)
            self._pw_cond.notify()

    def _pw_worker(self):
        while not self._stop_event.is_set():
            with self._pw_cond:
                while self._pw_pending is None and not self._stop_event.is_set():
                    self._pw_cond.wait(timeout=0.5)
                if self._stop_event.is_set():
                    return
                item = self._pw_pending
                self._pw_pending = None
            if item:
                nid, p_str = item
                try:
                    _run(["pw-cli", "set-param", nid, "Props", f"{{ params = [ {p_str} ] }}"], check=True)
                except subprocess.CalledProcessError:
                    if nid == str(self.node_id):
                        self.node_id = None; self._last_param_str = ""
                    elif nid == str(self.mic_node_id):
                        self.mic_node_id = None; self._last_mic_param_str = ""

    def apply_params(self, vol_pct: float):
        if not self.node_id:
            self.node_id = self.find_node_id(DSP_SINK_NAME)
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
        vol_db = -26.0 * (1.0 - (max(0.0, min(100.0, vol_pct)) / 100.0))
        comp_on = bool(self.config.get("comp_enabled", True))
        x1, x2, x3 = [float(v) for v in self.config.get("mb_xovers", [180.18, 1147.32, 6794.81])]
        thrs = [float(v) for v in self.config.get("mb_thr", [-22.46, -15.88, -15.04, -15.13])]
        rats = [float(v) for v in self.config.get("mb_rat", [3.4, 2.8, 1.6, 1.8])]
        mks = [float(v) for v in self.config.get("mb_mk", [3.0, 0.0, 1.1, 1.0])]
        solos, mutes = self.config.get("mb_solo", [False]*4), self.config.get("mb_mute", [False]*4)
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
            f'"comp_mix_L:Gain 1" {dry_g:.1f} "comp_mix_L:Gain 2" {wet_g:.1f} "comp_mix_R:Gain 1" {dry_g:.1f} "comp_mix_R:Gain 2" {wet_g:.1f}',
            mb_params,
            f'"sum_FL:Gain 2" {side_g:.4f} "sum_FR:Gain 2" {-side_g:.4f}',
            f'"cf_hf_sc4:Threshold level (dB)" {max(-40.0, min(0.0, -12.50 - vol_db)):.2f} "buzz_lf_sc4:Threshold level (dB)" {max(-40.0, min(0.0, -6.18 - vol_db)):.2f}',
            f'"vol_FL:Gain 1" {lin_vol:.5f} "vol_FR:Gain 1" {lin_vol:.5f} "vol_RL:Gain 1" {lin_vol:.5f} "vol_RR:Gain 1" {lin_vol:.5f}',
        ]
        t3_en = bool(self.config.get("tone3_enabled", True))
        parts.append(" ".join(f'"{n}:Gain" {g if t3_en else 0.0:.2f}' for n, g in TONE3_DRIVER_GAINS))
        for idx, (freq, q_val, gain) in enumerate(self.config["tone2_bands"], start=1):
            parts.append(f'"t2_{idx}_L:Freq" {freq:.2f} "t2_{idx}_L:Q" {q_val:.3f} "t2_{idx}_L:Gain" {gain:.2f} "t2_{idx}_R:Freq" {freq:.2f} "t2_{idx}_R:Q" {q_val:.3f} "t2_{idx}_R:Gain" {gain:.2f}')

        param_str = " ".join(parts)
        if param_str == self._last_param_str:
            return
        self._last_param_str = param_str
        self._enqueue_pw_params(self.node_id, param_str)

    def _enqueue_pw_params(self, nid: str, p_str: str):
        with self._pw_cond:
            self._pw_pending = (str(nid), p_str)
            self._pw_cond.notify()

    def _pw_worker(self):
        while not self._stop_event.is_set():
            with self._pw_cond:
                while self._pw_pending is None and not self._stop_event.is_set():
                    self._pw_cond.wait(timeout=0.5)
                if self._stop_event.is_set():
                    return
                item = self._pw_pending
                self._pw_pending = None
            if item:
                nid, p_str = item
                try:
                    _run(["pw-cli", "set-param", nid, "Props", f"{{ params = [ {p_str} ] }}"], check=True)
                except subprocess.CalledProcessError:
                    if nid == str(self.node_id):
                        self.node_id = None; self._last_param_str = ""
                    elif nid == str(self.mic_node_id):
                        self.mic_node_id = None; self._last_mic_param_str = ""

    def apply_mic_params(self):
        if not self.mic_node_id:
            self.mic_node_id = self.find_node_id(DSP_MIC_NODE)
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
        gate_thr, gate_rng = float(self.config.get("mic_gate_thr", -42.0)), float(self.config.get("mic_gate_range", -30.0))
        lvl_on, lim_on = bool(self.config.get("mic_lvl_enabled", False)), bool(self.config.get("mic_lim_enabled", False))
        lvl_thr, pk_thr = float(self.config.get("mic_lvl_thr", -20.0)), float(self.config.get("mic_pk_thr", -12.0))
        pl_sc = 130.0 if self.config.get("mic_plosive_sc", True) else 20.0
        sib_sc = 6.0 if self.config.get("mic_sib_sc", True) else 0.0
        pre_lin = 10.0 ** (max(0.0, float(self.config.get("mic_pre_db", 0.0))) / 20.0)
        out_lin = (10.0 ** (max(0.0, float(self.config.get("mic_gain_db", 0.0))) / 20.0)) if self.config.get("mic_out_enabled", True) else 1.0
        bw_db = -1.5 if self.config.get("mic_brickwall_enabled", True) else 0.0
        p_str = (
            f'"mic_hp_FL:Freq" {hpf:.1f} "mic_hp_FR:Freq" {hpf:.1f} "mic_pre_FL:Gain 1" {pre_lin:.4f} "mic_pre_FR:Gain 1" {pre_lin:.4f} '
            f'"mic_beam:Gain 1" {g1:.3f} "mic_beam:Gain 2" {g2:.3f} "mic_prox:Gain" {prox:.2f} '
            f'"mic_tm_lo:Gain" {tm_lo_g:.2f} "mic_tm_hi:Freq" {tm_hi_f:.1f} "mic_tm_hi:Gain" {-22.0 if tm_hi else 0.0:.2f} '
            f'"mic_eq_lo:Freq" {flo:.1f} "mic_eq_lo:Gain" {elo:.2f} "mic_eq_lo:Q" {qlo:.3f} "mic_eq_mid:Freq" {fmid:.1f} "mic_eq_mid:Gain" {emid:.2f} "mic_eq_mid:Q" {qmid:.3f} "mic_eq_hi:Freq" {fhi:.1f} "mic_eq_hi:Gain" {ehi:.2f} "mic_eq_hi:Q" {qhi:.3f} '
            f'"mic_gate:Threshold (dB)" {gate_thr:.1f} "mic_gate:Range (dB)" {gate_rng:.1f} "mic_gate:Output select (-1 = key listen, 0 = gate, 1 = bypass)" {0 if gate_on else 1} '
            f'"mic_lvl_sc1:Freq" {pl_sc:.1f} "mic_lvl_sc2:Freq" {pl_sc:.1f} "mic_pk_sc:Gain" {sib_sc:.1f} '
            f'"mbv_c1:Threshold level (dB)" {lvl_thr:.1f} "mbv_c2:Threshold level (dB)" {lvl_thr:.1f} "mbv_c3:Threshold level (dB)" {lvl_thr - 2.0:.1f} "mic_pk:Threshold level (dB)" {pk_thr:.1f} '
            f'"mic_lmix:Gain 1" {0.0 if lvl_on else 1.0:.1f} "mic_lmix:Gain 2" {1.0 if lvl_on else 0.0:.1f} '
            f'"mic_pmix:Gain 1" {0.0 if lim_on else 1.0:.1f} "mic_pmix:Gain 2" {1.0 if lim_on else 0.0:.1f} '
            f'"mic_gain:Gain 1" {out_lin:.4f} "mic_lim:Limit (dB)" {bw_db:.1f}'
        )
        if p_str == self._last_mic_param_str:
            return
        self._last_mic_param_str = p_str
        self._enqueue_pw_params(self.mic_node_id, p_str)

    def sync_mic(self, force_routing: bool = False):
        if force_routing:
            _run(["amixer", "-c", str(self.hw.alsa_card), "sset", "Internal Mic Boost", "2"])
            _run(["amixer", "-c", str(self.hw.alsa_card), "sset", "Capture", "63", "cap"])
        _, def_src = self.pa.get_defaults()
        if not self.config.get("mic_enabled", True):
            if def_src != self.hw.hw_source_name:
                self.pa.set_default_source(self.hw.hw_source_name)
                self.pa.move_all_source_outputs(self.hw.hw_source_name)
            return
        for ch in ("FL", "FR"):
            _run(["pw-link", f"{self.hw.hw_source_name}:capture_{ch}", f"{DSP_MIC_NODE}:input_{ch}"])
        if force_routing or def_src in ("", self.hw.hw_source_name, DSP_SOURCE_NAME):
            if def_src != DSP_SOURCE_NAME:
                self.pa.set_default_source(DSP_SOURCE_NAME)
                self.pa.move_all_source_outputs(DSP_SOURCE_NAME)
        self.apply_mic_params()

    def get_telemetry(self) -> dict:
        clients = []
        cur_app, cur_fmt = "", ""
        for line in _run(["pactl", "list", "sink-inputs"]).splitlines():
            s = line.strip()
            if s.startswith("Sample Specification:"):
                cur_fmt = s.split(":", 1)[1].strip()
            elif s.startswith("application.name = "):
                cur_app = s.split("=", 1)[1].strip().strip('"')
                if cur_app and "pipewire" not in cur_app.lower():
                    clients.append(f"  • {cur_app} ({cur_fmt})")
        client_str = "\n".join(clients) if clients else "  • Idle (No active client streams)"
        if not self.mic_node_id:
            self.mic_node_id = self.find_node_id(DSP_MIC_NODE)
        hw_sink, port = self.pa.get_hw_sink_and_port(self.hw.hw_sink_prefix)
        jack = "Speakers (CS4208 4-Ch TDM)" if port == PORT_SPEAKERS else "Analog Headphones (Bypassed)"
        lin_v = 0.0 if self.last_vol <= 0.5 else 3.5 * (10.0 ** ((-26.0 * (1.0 - (self.last_vol / 100.0))) / 20.0))
        return {
            "path": (
                f"Hardware Platform:   {self.hw.model} (ALSA Card {self.hw.alsa_card} • {self.hw.hw_sink_prefix.rstrip('.')})\n"
                f"Active Client Streams:\n{client_str}\n\n"
                f"DSP Input Node:      {DSP_SINK_NAME} (ID {self.node_id or 'N/A'} • 2ch F32LE 44100 Hz)\n"
                f"DSP Output Node:     effect_output.macbook12_dsp (4ch F32LE 44100 Hz)\n"
                f"Mic Output Node:     {DSP_SOURCE_NAME if self.config.get('mic_enabled', True) else self.hw.hw_source_name} ({'1ch MONO F32LE' if self.config.get('mic_enabled', True) else '2ch Raw FL/FR Bypass'})\n"
                f"Hardware Target:     {hw_sink or 'CS4208'} ({jack})"
            ),
            "dsp": (
                f"Active Profile:       {self.config['active_profile']}\n"
                f"System Volume:        {self.last_vol:.0f}%  (Post-Dynamics Gain: {lin_v:.2f}x / +10.9 dB Max)\n"
                f"VarEQ Cutoff & Curve: {self.last_hpf:.1f} Hz HPF | Low {self.last_lo_db:+.2f} dB | High {self.last_hi_db:+.2f} dB\n"
                f"Active 2-Way Split:   {self.config.get('xo_freq', 2250.0):.0f} Hz LR2 ({'On' if self.config.get('xo_enabled', True) else 'Full-Range Parallel'})\n"
                f"HF Outer Stage Mix:   ±{self.last_side_g:.3f}\n"
                f"Mic Capture DSP:      {'Active' if self.config.get('mic_enabled', True) else 'Bypassed'} • {self.config.get('mic_beam_mode', 'Cardioid')} • AGC {'On' if self.config.get('mic_lvl_enabled', False) else 'Off'} • Limiter {'On' if self.config.get('mic_lim_enabled', False) else 'Off'}"
            ),
            "hw": (
                f"Codec & Topology:     Cirrus Logic CS4208 • FL (HF) | RL (LF) — RR (LF) | FR (HF)\n"
                f"Active Output Port:   {jack}\n"
                f"Hardware Sink Lock:   100% (0 dBFS Unity Gain)\n"
                f"Driver Protection:    -1.5 dBFS Brickwall Limiters • 0.24s Release"
            ),
        }

    def sync(self, force_routing: bool = False):
        with self._lock:
            if force_routing or self.mode == "unknown":
                self.sync_mic(force_routing=force_routing)
            hw_sink, port = self.pa.get_hw_sink_and_port(self.hw.hw_sink_prefix)
            default_sink, _ = self.pa.get_defaults()

            if port == PORT_HEADPHONES and hw_sink:
                if default_sink != hw_sink:
                    self.pa.set_default_sink(hw_sink)
                    self.pa.move_all_sink_inputs(hw_sink)
                self.mode = "headphones"
                self._emit_state("Headphones Bypass", False)
                return

            if not self.config["dsp_enabled"]:
                if hw_sink and default_sink != hw_sink:
                    self.pa.set_default_sink(hw_sink)
                    self.pa.move_all_sink_inputs(hw_sink)
                self.mode = "bypassed"
                self._emit_state("Off", False)
                return

            if hw_sink:
                _, dsp_muted = self.pa.get_sink_vol_and_mute(DSP_SINK_NAME)
                self.pa.set_sink_mute(hw_sink, dsp_muted)
                self.pa.set_sink_unity_volume(hw_sink, channels=4)

            if force_routing or self.mode in ("headphones", "bypassed", "unknown"):
                if default_sink in ("", hw_sink, DSP_SINK_NAME):
                    self.pa.set_default_sink(DSP_SINK_NAME)
                    self.pa.move_all_sink_inputs(DSP_SINK_NAME)
                    default_sink = DSP_SINK_NAME
                self.mode = "speakers"

            if default_sink != DSP_SINK_NAME:
                self._emit_state("External Output", False)
                return

            vol, _ = self.pa.get_sink_vol_and_mute(DSP_SINK_NAME)
            self.apply_params(vol)
            self._emit_state(self.config["active_profile"], True)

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
                    self.node_id = None; self.mic_node_id = None
                    self._last_param_str = ""; self._last_mic_param_str = ""
                    self._stop_event.wait(1.0)
                    self.sync(force_routing=True)
        threading.Thread(target=_watch, daemon=True).start()

    def stop(self):
        self._stop_event.set()
        self.pa.close()
