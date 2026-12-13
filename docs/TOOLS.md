# Developer Tools, CLI, & Modular Architecture Reference

Starting in `v0.7.0`, `macbook12-audiodsp` separates the core PipeWire DSP engine and hardware guard from the PyQt6 graphical interface into a clean, zero-GUI Python package (`src/macbook12_dsp/`).

---

## 1. Package Layout (`src/macbook12_dsp/`)

| Module / Entrypoint | Dependencies | Purpose |
| :--- | :--- | :--- |
| `src/macbook12_dsp/hardware.py` | Python Stdlib | Enforces the strict `/sys/class/dmi/id/product_name` allowlist (`MacBook8,1`, `MacBook9,1`, `MacBook10,1`) and auto-detects the Cirrus Logic `CS4208` ALSA card index and HDA PCI slot (`pci-0000_00_1b.0` vs. `pci-0000_00_1f.3`). |
| `src/macbook12_dsp/constants.py` | Python Stdlib | Shared Apple `D20` acoustic filter tables (`Tone2`, `Tone3`), built-in presets (`Apple-Like`, `Music`, `Movie`, `Broadcast`, `Workstation`), `DEFAULT_CONFIG`, and 4-anchor `VarEQ` loudness math. |
| `src/macbook12_dsp/pulse.py` | `ctypes` + `libpulse.so.0` | Thread-safe C-API wrapper over `pa_threaded_mainloop` for sub-millisecond volume queries, active port detection, mute sync, and stream routing without forking `pactl` processes. |
| `src/macbook12_dsp/engine.py` | Stdlib + `libpulse` | Headless `DspEngine` controller managing PipeWire filter-chain parameters (`pw-cli set-param`), automatic headphone/external sink bypass, and `pactl subscribe` event listening. |
| `src/macbook12_dsp/cli.py` & `src/macbook12-dsp-cli` | Stdlib + `libpulse` | Command-line interface and headless background daemon (`macbook12-dsp-cli daemon`) for tiling window managers (`i3`, `Sway`, `Hyprland`), SSH sessions, and shell scripts. |
| `src/macbook12_dsp_tray.py` | `PyQt6` + `macbook12_dsp` | 4-tab PyQt6 Mastering Console (`Speakers`, `Headphones`, `Microphone`, `Advanced`) and system tray icon wrapping `DspEngine`. |
| `tests/test_dsp_graph.py` | `unittest` (Stdlib) | Automated regression suite verifying DMI allowlist enforcement, PCI slot detection, `config/macbook12-dsp.conf` node/port parity, and preset schema parity. |

---

## 2. CLI & Headless Daemon Usage (`macbook12-dsp-cli`)

### Inspect Hardware & Live DSP Telemetry
```bash
macbook12-dsp-cli status
```

### Switch Active Speaker Profile
```bash
macbook12-dsp-cli profile Music
macbook12-dsp-cli profile Movie
macbook12-dsp-cli profile Broadcast
macbook12-dsp-cli profile Workstation
macbook12-dsp-cli profile Apple-Like
```

### Enable or Bypass Speaker DSP
```bash
macbook12-dsp-cli on
macbook12-dsp-cli off
```

### Control Microphone DSP & Polar Beamformer Pattern
```bash
macbook12-dsp-cli mic on
macbook12-dsp-cli mic off
macbook12-dsp-cli mic cardioid
macbook12-dsp-cli mic supercardioid
macbook12-dsp-cli mic omni
```

### Set Any Config Parameter Live
```bash
macbook12-dsp-cli set hpf_freq 48.0
macbook12-dsp-cli set virtbass_pct 85.0
macbook12-dsp-cli set width_enabled true
macbook12-dsp-cli set mic_brickwall_enabled false
```

### Run Headless Daemon (No PyQt6 Required)
```bash
macbook12-dsp-cli daemon
```
*(Pass `--force-hw` before the subcommand only when testing on non-MacBook hardware.)*

---

## 3. Running the Regression Test Suite

```bash
python3 -m unittest discover -s tests -p "test_*.py" -v
```
