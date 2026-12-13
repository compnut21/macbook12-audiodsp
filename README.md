# MacBook10,1 (12-inch Retina) Linux Audio DSP

System-wide PipeWire 4-channel speaker DSP engine and PyQt6 mastering console for the 12-inch Retina MacBook (`MacBook8,1` / `MacBook9,1` / `MacBook10,1` — Cirrus Logic CS4208) on Linux.

<p align="center">
  <img src="assets/eq-live-demo.gif" alt="MacBook 12 Audio DSP — Speakers Mastering Console & Dynamic VarEQ Volume Sweep" width="760">
  <br>
  <em>Real-time 60 FPS REW-style 8-band parametric EQ (`20 Hz – 20 kHz`), dynamic 4-anchor <code>VarEQ</code> equal-loudness curve, and 4-band multiband compressor sweeping across volume steps.</em>
</p>
<p align="center">
  <img src="assets/mic-live-demo.gif" alt="MacBook 12 Microphone DSP & Studio Channel Strip" width="760">
  <br>
  <em>Dual-mic differential beamformer, 3-band Voice EQ, dynamics strip, and 60 FPS ITU-R LUFS meter.</em>
</p>

## What It Does
- **Authentic Mac-Like Sound on Linux:** Reconstructs Apple's `AID22` 4-speaker acoustic tuning so music, movies, and calls sound full, warm, and clear instead of thin or boxy.
- **Natural Volume Control:** Desktop volume keys and OSD work seamlessly across all 16 volume steps (`6.25%` per tick), automatically balancing bass warmth and clarity from a whisper up to full volume.
- **One-Click Sound Profiles & Dirty-State Saving:** Switch instantly between **Apple-Like** (default), **Music**, **Movie**, **Broadcast**, and **Workstation**, or save tweaked presets (`*`) into **User 1** and **User 2**.
- **Unified 4-Tab Mastering Console (`Speakers` | `Headphones` | `Microphone` | `Advanced`):**
  - **Speakers:** Full pre-EQ & dynamics chain (`Subsonic HPF`, `RMS Normalizer`, `Bass Exciter`, `VarEQ Loudness`, `4-Band Compressor` with macro `Threshold Offset` & `Ratio Multiplier` + per-band `R / S / M`), `2-Way Linkwitz–Riley (12 dB/oct)` crossover controls, and an interactive `20 Hz – 20 kHz` 8-band parametric EQ.
  - **Microphone:** Dual-mic differential beamformer (`Cardioid`, `Supercardioid`, `Omni`), `Pre-Gain`, `High-Pass`, `Noise Gate`, `Tone Conditioning` (`Warmth` & `Ultrasonic Notch`), `20 Hz – 20 kHz` 3-band Voice EQ, `Multiband AGC`, `Peak Limiter (6:1)`, toggleable `-1.5 dBFS` / `0.0 dBFS` brickwall ceiling, and a 60 FPS ITU-R LUFS / peak-hold meter.
- **Automatic Headphone & External Sink Switching:** Steps aside immediately when 3.5 mm headphones or Bluetooth/AirPlay/USB audio devices become active, then re-engages when switching back to internal speakers.

---

## Under the Hood: Active 2-Way DSP Architecture

The fanless 12-inch Retina MacBook packs four matched full-range micro-drivers across the keyboard deck (**`FL` outer left, `RL` inner left, `RR` inner right, `FR` outer right**) driven by a Cirrus Logic `CS4208` codec. On macOS, `coreaudiod` turns those four micro-drivers into a **virtual active 2-way speaker system** (`RL / RR` as dedicated woofers, `FL / FR` as dedicated tweeters) to eliminate Doppler intermodulation and aluminum chassis ringing.

`macbook12-audiodsp` reconstructs that exact architecture in native PipeWire (`44.1 kHz / 32-bit`):

```text
Stereo App Stream (Locked at 0 dBFS via monitor.channel-volumes = false)
  ├─► 1. Loudness & Excursion Front-End
  │     ├─► 55 Hz Sidechain Series RMS Normalizer (-12.0 dBFS threshold, 3:1, 5.56/100 ms)
  │     ├─► Zero-Latency Psychoacoustic VirtBass (42–95 Hz → 2nd/3rd/4th harmonics + sidechain limiter)
  │     └─► [Dynamic] Tone1 Subsonic HPF & 4-Anchor VarEQ Sliding Excursion Filter (55–75 Hz, 12 dB/oct)
  ├─► 2. Tonal Contour & User Shaping
  │     └─► 8-Band Parametric Contour EQ (Low/High Shelves + 6 Apple Tone2 Bands) + [Dynamic] VarEQ Shelves
  ├─► 3. 4-Band LR4 Multiband Compressor (180.18 Hz | 1147.32 Hz | 6794.81 Hz)
  │     └─► Volume-relative threshold tracking + macro Threshold Offset & Ratio Multiplier + per-band S/M
  └─► 4. Phase-Coherent 2250 Hz LR2 (12 dB/oct) 2×4 Active Crossover & Per-Driver EQs (Tone3)
        ├─► Inner Woofer Pair (RL, RR < 2250 Hz): Tone3 cavity EQs + [Dynamic] Buzz LF anti-rattle guard
        ├─► Outer Tweeter Pair (FL, FR > 2250 Hz): Stereo Width stage + Tone3 EQs + [Dynamic] ControlFreakHF guard
        └─► [Dynamic] Post-Dynamics Master Volume (macOS 16-tick taper) → -1.5 dBFS Brickwall Limiters → CS4208
```

### Live Tray Daemon Control Loop (`src/macbook12_dsp_tray.py`)

Alongside the static PipeWire graphs, the userspace PyQt6 tray service runs an event-driven daemon (`pactl subscribe` + `1s` fallback):
- **Dynamic Volume & `VarEQ` Tracking:** Reads desktop volume changes in real time and pushes updated `VarEQ` shelf gains, sliding excursion HPF cutoffs (`55–75 Hz`), volume-relative compressor thresholds, and post-dynamics master gains directly to PipeWire via `pw-cli set-param` with zero audio dropouts.
- **Instant Profile & Parameter Updates:** Hot-swaps presets, `User 1` / `User 2` custom slots, and all speaker/microphone DSP parameters without restarting PipeWire.
- **Automatic Output Routing:** Bypasses speaker DSP immediately when wired headphones (`analog-output-headphones`) or external Bluetooth/AirPlay/USB DAC sinks become active.

For the complete decoded Apple CoreAudio filter tables (`Tone1`–`Tone3`, `VarEQ`, `VirtBass`, `Comp`, `Buzz`, `ControlFreakLF/HF`, `SpeakerProtect`, and the dual-microphone array), see the [Apple CoreAudio DSP Reference](docs/APPLE_COREAUDIOD_REFERENCE.md).

---

## Requirements & Dependencies

1. **Hardware & Kernel Driver:** 12-inch Retina MacBook (`MacBook8,1` / `9,1` / `10,1`) with the 4-channel CS4208 audio driver: [leifliddy/macbook12-audio-driver](https://github.comleifliddy/macbook12-audio-driver).
2. **Audio & UI Stack:** PipeWire `1.0.0+`, WirePlumber `0.5.0+`, SWH LADSPA plugins (`sc4_1882`, `sc4m_1916`, `harmonic_gen_1220`, `fast_lookahead_limiter_1913`), PyQt6, `pactl`, and `pw-cli`.

- **Fedora / Ultramarine:** `sudo dnf install python3-pyqt6 ladspa-swh-plugins pipewire-utils pulseaudio-utils`
- **Ubuntu (24.04+) / Debian (13+):** `sudo apt install python3-pyqt6 swh-plugins pipewire-bin pulseaudio-utils` *(GNOME users on Debian/Fedora also need `gnome-shell-extension-appindicator`)*
- **Arch Linux / EndeavourOS / Manjaro:** `sudo pacman -S python-pyqt6 swh-plugins pipewire wireplumber libpulse`

---

## Installation & Usage

```bash
git clone https://github.com/compnut21//macbook12-audiodsp.git

cd macbook12-audiodsp
./manage.sh -i
```

*(Run `./manage.sh -u` to uninstall the global PipeWire configs, tray binary, and systemd user service.)*

> **Note (Beta):** Headset-specific mic jack detection is not yet implemented—toggle off **Microphone Profile** in the tray menu (or switch Pattern to **Omni** mode) when using a 3.5 mm TRRS headset mic.

---

## Roadmap
- **`v0.7.0` — Modular Architecture, Headless Daemon, CLI (`macbook12-dsp-cli`), & Native `libpulse` C-API:** Decouple the background DSP engine from PyQt6 into modular sub-apps (`daemon`, `cli`, `tray-ui`) for tiling WMs (`i3` / `Sway` / `Hyprland`) and headless setups, replace subprocess polling with direct `ctypes` `libpulse` bindings, and add automated `pytest` PipeWire port-graph verification.
- **`v0.8.0` — Headphones DSP, 3.5 mm Headset Detection, Vocal/Center Focus, & Reference Workstation Voicing:** Auto-switching 3.5 mm headphones EQ/crossfeed/limiter tab, 4-pole TRRS headset mic detection, Mid/Side Vocal/Center Focus boost, and acoustic-flat `Workstation` reference profile (compression-free with driver correction + subtle low-end exciter).
- **`v0.9.0` / `v1.0.0` — Native Distro Packaging:** Declarative `pyproject.toml`, XDG `/usr/share/pipewire/pipewire.conf.d/` drop-ins, Arch AUR `PKGBUILD`, and Fedora COPR RPM spec.
