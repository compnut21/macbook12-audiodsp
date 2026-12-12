# MacBook10,1 (12-inch Retina) Linux Audio DSP (`v0.4.0`)

System-wide PipeWire 4-channel speaker DSP profile and companion system tray controller for the 12-inch MacBook (`MacBook10,1` / A1534) on Linux.

## Overview
The ultra-thin, fanless 12-inch MacBook relies heavily on macOS CoreAudio DSP to shape its four matched full-range micro-drivers (left-to-right: `FL` outer left, `RL` inner left, `RR` inner right, `FR` outer right). Without a DSP on Linux, the speakers suffer from severe sub-145 Hz mechanical cone distortion/buzz, aluminum unibody chassis resonances (~890 Hz and ~1375 Hz), and upper-mid metallic glare.

### What's Included in `v0.4.0`
- **System-Wide PipeWire Filter Chain (`config/macbook12-dsp.conf` & `config/99-macbook12-clock.conf`):**
  - **145 Hz Damped Excursion Protection (`Q=0.65`):** Eliminates sub-145 Hz cone over-excursion and group-delay ringing.
  - **Generalized Unibody Acoustic EQ:** Flattens aluminum chassis ringing (~890 Hz and ~1375 Hz), tames metallic glare (~5.5 kHz), and restores clean upper-bass punch (+3.5 dB @ 165 Hz).
  - **Mono Psychoacoustic Sub-Harmonic Sidechain (`28–115 Hz -> 190–330 Hz`):** Extracts deep bass, levels with `sc4m`, generates 2nd–5th harmonics (`harmonicGen`), and sums equally across all four identical drivers behind a `-9.5 dBFS` sidechain limiter.
  - **4-Channel TDM Fan-Out & Smoothed Output Limiters:** Routes stereo audio across all four identical drivers (`FL`, `FR`, `RL`, `RR`) at the amp's native 44.1 kHz sample rate with `-1.5 dBFS` (`0.24s` release) lookahead safety limiters.
- **Userspace System Tray Controller (`src/macbook12_dsp_tray.py`):**
  - Native taskbar icon (PyQt6) with persistent Wayland-compatible Control Window (click-to-tick sliders), **DSP Bypass**, **Volume-Adaptive EQ**, **Bass Warmth**, **Sub-Harmonic Bass**, and **Voice Clarity** controls.
  - **Automatic Headphone & External Output Bypass:** Watches PulseAudio/PipeWire events (`pactl subscribe` with auto-reconnect) at ~0% idle CPU to bypass DSP when headphones are plugged in or external Bluetooth/AirPlay/USB DAC sinks are selected.
  - Persists settings automatically in `~/.config/macbook12-dsp/config.json`.

---

## Requirements & Dependencies

1. **Hardware & Kernel Driver:**
   - Apple MacBook10,1 (2017 12-inch Retina) running the out-of-tree CS4208 audio driver: [`leifliddy/macbook12-audio-driver`](https://github.com) (with 4-channel speaker support enabled).
2. **Audio Stack:**
   - **PipeWire `1.0.0+`** and **WirePlumber `0.5.0+`**
   - **SWH LADSPA plugins** (`fast_lookahead_limiter_1913.so`, `sc4m_1916.so`, `harmonic_gen_1220.so`)
   - **PyQt6** + `pactl` / `pw-cli` utilities

### Install Dependencies by Distro

- **Fedora / Ultramarine:**
  ```bash
  sudo dnf install python3-pyqt6 ladspa-swh-plugins pipewire-utils pulseaudio-utils
  ```
- **Ubuntu (24.04+) / Debian (13+):**
  ```bash
  sudo apt install python3-pyqt6 swh-plugins pipewire-bin pulseaudio-utils
  ```
  > **GNOME Users (Debian / Fedora):** Install `gnome-shell-extension-appindicator` and enable it so system tray icons appear in the top bar. (Ubuntu GNOME and KDE Plasma support tray icons out of the box.)
- **Arch Linux / EndeavourOS / Manjaro:**
  ```bash
  sudo pacman -S python-pyqt6 swh-plugins pipewire wireplumber libpulse
  ```

---

## Installation & Usage

Clone the repository and run the installer as your **normal user** (`sudo` will be prompted only to install the global PipeWire configs into `/etc/pipewire/pipewire.conf.d/`):

```bash
git clone https://github.com/compnut21/macbook12-audiodsp.git
cd macbook12-audiodsp
./manage.sh -i
```

### Uninstalling
To remove the system-wide PipeWire configs, tray binary, and systemd user service:

```bash
./manage.sh -u
```

---

## Roadmap toward `v1.0.0`
- [x] **`v0.1.0` — Core Foundation:** System-wide 4-channel acoustic baseline, excursion protection, and PyQt6 system tray controller.
- [x] **`v0.2.0` — Live Control Window:** Persistent Wayland-compatible Control Window with click-to-tick dB sliders and dynamic tray labels.
- [x] **`v0.3.0` — Psychoacoustic Sub-Harmonic Bass & Smoothed Limiters:** Mono `28–115 Hz` Chebyshev sub-harmonic generator, expanded slider ceilings, `0.24s` smoothed output limiters, and PipeWire reconnect stability *(Known issues: Sub-Harmonic Bass requires bandpass/excursion retuning; Stereo Stage Widening decoupled pending `v0.3.1` redesign)*.
- [x] **`v0.3.1` — Sub-Harmonic Retune & CoreAudio `D20` Reference:** Retuned sub-harmonic bandpass (`190–330 Hz`, `-9.5 dBFS` limit) to eliminate `50–65 Hz` kick excursion; disabled Stereo Stage Widening UI pending the `v0.4.0` 4-channel rewrite; documented Apple's `D20` (`MacBook8,1/9,1/10,1`) CoreAudio DSP tables (`docs/APPLE_COREAUDIOD_REFERENCE.md`).
- [x] **`v0.4.0` — Clean-Slate 4-Channel `D20` Rewrite, In-DSP Volume & Multiband Dynamics:** Post-dynamics **In-DSP Master Volume** (`monitor.channel-volumes = false`), `D20`-inspired **Adaptive Loudness (`VarEQ`)** & **Adaptive Bass Cutoff (`115–160 Hz`)**, **4-Band Multiband Dynamics** (`Normal` / `Midnight` modes at `180 Hz`, `1.15 kHz`, `6.8 kHz`), **4-Channel Array Imaging** (`FL | RL — RR | FR`), dual low-end exciters (`Virtual Bass` + `Sub-Harmonic Synthesis`), vertical **8-Band Graphic Equalizer**, **7 Profiles** (`Apple-Like`, `Music`, `Movie`, `Broadcast`, `Workstation`, `User 1`, `User 2`), and live 1-second **Advanced** telemetry.
- [ ] **`v0.5.0` — Feature Complete:** 3-state **Midnight Mode (`Off` / `On` / `Max`)** dynamic volume leveler, **Center-Channel Dialogue Extraction** (`1.2–3.8 kHz` Mid boost), and one-click **Content Presets** (`Reference`, `Music`, `Movie`, `Voice`).
- [ ] **`v0.6.0` — REW Protection & THD Hardening:** Tighten excursion protections and per-driver THD ceilings across all four matched drivers using raw REW sweeps and distortion measurements.
- [ ] **`v0.7.0–v1.0.0` — Final Voicing & Showcase:** Preset fine-tuning against REW target curves, Control Window/tray screenshots, `README.md` overhaul, and `v1.0.0` public release.

---

## AI Co-Pilot Disclaimer ✨
This PipeWire filter graph, installer script, and PyQt6 tray controller were co-designed, tuned from REW acoustic sweeps, and debugged in real time with **Google Gemini**. Because even tiny laptop speakers deserve a little machine-learning magic.
