# MacBook10,1 (12-inch Retina) Linux Audio DSP (`v0.3`)

System-wide PipeWire 4-channel speaker DSP profile and companion system tray controller for the 12-inch MacBook (`MacBook10,1` / A1534) on Linux.

## Overview
The ultra-thin, fanless 12-inch MacBook relies heavily on macOS CoreAudio DSP to shape its four micro-drivers (`FL`, `FR`, `RL`, `RR`). Without a DSP on Linux, the speakers suffer from severe sub-135 Hz mechanical cone distortion/buzz, aluminum unibody chassis resonances (~890 Hz and ~1375 Hz), and upper-mid metallic glare.

### What's Included in `v0.3`
- **System-Wide PipeWire Filter Chain (`config/macbook12-dsp.conf` & `config/99-macbook12-clock.conf`):**
  - **135 Hz 4th-Order Excursion Protection:** Eliminates sub-135 Hz cone over-excursion and chassis buzz.
  - **Generalized Unibody Acoustic EQ:** Flattens aluminum chassis ringing (~890 Hz and ~1375 Hz), tames metallic glare (~5.5 kHz), and restores clean upper-bass punch (~150 Hz).
  - **4-Channel TDM Fan-Out & Native 44.1 kHz Clock:** Routes stereo audio across all four drivers (`FL`, `FR`, `RL`, `RR`) at the amp's native 44.1 kHz sample rate with a lookahead safety limiter.
- **Userspace System Tray Controller (`src/macbook12_dsp_tray.py`):**
  - Native taskbar icon (PyQt6) with instant **DSP Bypass** (A/B comparison), **Volume-Adaptive EQ**, **Bass Warmth (+2.5 dB)**, and **Voice Clarity (+2.0 dB)** toggles.
  - **Automatic Headphone & External Output Bypass:** Watches PulseAudio/PipeWire events (`pactl subscribe`) with ~0% idle CPU to bypass DSP when headphones are plugged in or external Bluetooth/AirPlay/USB DAC sinks are selected.
  - Persists settings automatically in `~/.config/macbook12-dsp/config.json`.

---

## Requirements & Dependencies

1. **Hardware & Kernel Driver:**
   - Apple MacBook10,1 (2017 12-inch Retina) running the out-of-tree CS4208 audio driver: [`leifliddy/macbook12-audio-driver`](https://github.com/leifliddy/macbook12-audio-driver) (with 4-channel speaker support enabled).
2. **Audio Stack:**
   - **PipeWire `1.0.0+`** and **WirePlumber `0.5.0+`**
   - **SWH LADSPA plugins** (`fast_lookahead_limiter_1913.so`)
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

## Roadmap toward `v1.0`
- [x] `v0.1` System-wide 4-channel acoustic baseline, excursion protection & PyQt6 tray controller
- [x] `v0.3` Toggleable psychoacoustic sub-harmonic bass synthesis & smoothed limiters *(Known issues: Sub-Harmonic Bass requires excursion retuning; Stereo Stage Widening decoupled pending `v0.4` redesign)*
- [x] `v0.2` Outer-edge upper-band stereo stage widening & live slider Control Window
- [ ] Optional gentle multiband dynamics for late-night/low-volume listening
- [ ] `v1.0` Public release

---

## AI Co-Pilot Disclaimer ✨
This PipeWire filter graph, installer script, and PyQt6 tray controller were co-designed, tuned from REW acoustic sweeps, and debugged in real time with **Google Gemini**. Because even tiny laptop speakers deserve a little machine-learning magic.
