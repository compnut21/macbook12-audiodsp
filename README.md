# MacBook10,1 (12-inch Retina) Linux Audio DSP

System-wide PipeWire 4-channel speaker DSP engine and PyQt6 tray controller for the 12-inch Retina MacBook (`MacBook8,1` / `MacBook9,1` / `MacBook10,1` — Cirrus Logic CS4208) on Linux.

<p align="center">
  <img src="assets/eq-live-demo.gif" alt="MacBook 12 Audio DSP — Live 8-Band Parametric EQ & Dynamic VarEQ Volume Sweep" width="700">
  <br>
  <em>Real-time 60 FPS REW-style 8-band parametric EQ &amp; dynamic 4-anchor <code>VarEQ</code> equal-loudness curve sweeping across all 16 macOS volume steps.</em>
</p>
<p align="center">
  <img src="assets/mic-live-demo.gif" alt="MacBook 12 Microphone DSP & Broadcast Channel Strip" width="700">
  <br>
  <em>Dual-mic differential beamformer, Apple ToneMeister EQ, and 60 FPS ITU-R LUFS Studio Channel Strip.</em>
</p>


## What It Does
- **Authentic Mac-Like Sound on Linux:** Reconstructs Apple's 4-speaker acoustic tuning so music, movies, and calls sound full, warm, and clear instead of thin or boxy.
- **Natural Volume Control:** Desktop volume keys and OSD work seamlessly across all 16 volume steps, automatically balancing bass warmth and clarity whether you're listening at a whisper or turned all the way up.
- **One-Click Sound Profiles:** Switch instantly between **Apple-Like** (default), **Music**, **Movie**, **Broadcast**, and **Workstation** (flat reference), or save your own tweaks into two custom profile slots.
- **Clean, Intuitive Control Window:** Fine-tune bass punch, vocal clarity, stereo width, late-night dynamic leveling (**Midnight Mode**), or an 8-band graphic equalizer directly from the system tray.
- **Native Mono Broadcast Mic (`1ch MONO`) with Raw Stereo Bypass:** Exposes a clean 1-channel mono source (`MacBook 12 Mic DSP`) to voice/call apps, or switches straight to the raw 2-channel (`FL` front / `FR` rear) CS4208 capsule feed when `Enable Microphone DSP` is unchecked.
- **Zero-Hassle Headphone & Bluetooth Switching:** Automatically steps aside when you plug in headphones or connect Bluetooth/AirPlay/USB audio, then re-engages the moment you switch back to internal speakers.

---

## Under the Hood: Active 2-Way DSP Architecture

The fanless 12-inch Retina MacBook packs four matched full-range micro-drivers across the keyboard deck (**`FL` outer left, `RL` inner left, `RR` inner right, `FR` outer right**) driven by a Cirrus Logic `CS4208` codec. On macOS, `coreaudiod` turns those four micro-drivers into a **virtual active 2-way speaker system** (`RL / RR` as dedicated woofers, `FL / FR` as dedicated tweeters) to eliminate Doppler intermodulation and aluminum chassis ringing.

`macbook12-audiodsp` reconstructs that exact architecture in native PipeWire (`44.1 kHz / 32-bit`):

```text
Stereo App Stream (Locked at 0 dBFS via monitor.channel-volumes = false)
  ├─► 1. Loudness & Excursion Front-End
  │     ├─► 55 Hz Sidechain Series RMS Normalizer (-12 dBFS threshold, 3:1, 5.56/100 ms)
  │     └─► [Dynamic] 4-Anchor VarEQ Sliding Excursion HPF (55 Hz @ low vol → 70 Hz @ max vol, 12 dB/oct)
  ├─► 2. Zero-Latency Psychoacoustic VirtBass
  │     └─► 42–95 Hz extraction → 2nd/3rd/4th harmonics (110–220 Hz) → zero-lookahead sidechain limiter
  ├─► 3. Tonal Contour & User Shaping
  │     ├─► Apple Tone2 (6-band acoustic contour) + [Dynamic] 4-Anchor VarEQ Low/Mid/Air Shelves
  │     └─► Vocal Dialogue Boost (2.6 kHz) + 8-Band ISO Octave Graphic EQ (125 Hz – 16 kHz)
  ├─► 4. 4-Band LR4 Multiband Compressor (180.18 Hz | 1147.32 Hz | 6794.81 Hz)
  │     └─► Normal mode (transient headroom + -3.0 dB master trim) or Midnight mode (evening leveling)
  └─► 5. Phase-Coherent 2250 Hz LR2 Active 2-Way Crossover & Per-Driver EQs (Tone3)
        ├─► Inner Woofer Pair (RL, RR < 2250 Hz): Tone3 cavity EQs + [Dynamic] Buzz LF anti-rattle guard
        ├─► Outer Tweeter Pair (FL, FR > 2250 Hz): Pre-EQ stage width + Tone3 EQs + [Dynamic] ControlFreakHF guard
        └─► [Dynamic] Post-Dynamics Master Volume (macOS 16-tick taper) → -1.5 dBFS Brickwall Limiters → CS4208

```

### Live Tray Daemon Control Loop (`src/macbook12_dsp_tray.py`)

Alongside the static PipeWire graph, the userspace PyQt6 tray service runs a zero-polling event loop (`pactl subscribe` + `1s` fallback):
- **Dynamic Volume & `VarEQ` Tracking:** Reads desktop volume changes in real time and pushes updated `VarEQ` shelf gains, sliding excursion HPF cutoffs (`55–90 Hz`), and post-dynamics master gains directly to PipeWire via `pw-cli set-param` with zero audio dropouts.
- **Instant Profile & Toggle Switching:** Hot-swaps `Normal` / `Midnight` compressor targets, `VirtBass` harmonic drive, `Outer Stage Width`, and 8-band ISO EQ curves without restarting PipeWire.
- **Automatic Sink Routing:** Bypasses DSP immediately when wired headphones (`alsa_output...analog-stereo`) or external Bluetooth/AirPlay/USB DAC sinks become active.

For the complete decoded Apple CoreAudio filter tables (`Tone1`–`Tone3`, `VarEQ`, `VirtBass`, `Comp`, `Buzz`, `ControlFreakLF/HF`, `SpeakerProtect`, and the dual-microphone array), see the [Apple CoreAudio DSP Reference](docs/APPLE_COREAUDIOD_REFERENCE.md).

---

## Requirements & Dependencies

1. **Hardware & Kernel Driver:** 12-inch Retina MacBook (`MacBook8,1` / `9,1` / `10,1`) with the 4-channel CS4208 audio driver: [leifliddy/macbook12-audio-driver](https://github.com/leifliddy/macbook12-audio-driver).
2. **Audio & UI Stack:** PipeWire `1.0.0+`, WirePlumber `0.5.0+`, SWH LADSPA plugins (`sc4_1882`, `sc4m_1916`, `harmonic_gen_1220`, `fast_lookahead_limiter_1913`), PyQt6, `pactl`, and `pw-cli`.

- **Fedora / Ultramarine:** `sudo dnf install python3-pyqt6 ladspa-swh-plugins pipewire-utils pulseaudio-utils`
- **Ubuntu (24.04+) / Debian (13+):** `sudo apt install python3-pyqt6 swh-plugins pipewire-bin pulseaudio-utils` *(GNOME users on Debian/Fedora also need `gnome-shell-extension-appindicator`)*
- **Arch Linux / EndeavourOS / Manjaro:** `sudo pacman -S python-pyqt6 swh-plugins pipewire wireplumber libpulse`

---

## Installation & Usage

```bash
git clone https://github.com/compnut21/macbook12-audiodsp.git
cd macbook12-audiodsp
./manage.sh -i

```

*(Run `./manage.sh -u` to uninstall the global PipeWire configs, tray binary, and systemd user service.)*

---

## Roadmap toward `v1.0.0`
- [x] **`v0.1.0` – `v0.3.1` — Foundation, Live UI & CoreAudio Decoding:** System-wide 4-channel PipeWire baseline, Wayland PyQt6 tray controller, automatic headphone bypass, and complete macOS CoreAudio (`D20`) table extraction (`docs/APPLE_COREAUDIOD_REFERENCE.md`).
- [x] **`v0.4.0` – `v0.4.1-dev` — Verified Active 2-Way DSP, Post-Dynamics Volume & 4-Tab UI:** Post-dynamics In-DSP Master Volume (`monitor.channel-volumes = false`), 4-anchor `VarEQ` frequency/gain interpolation (`55–90 Hz` HPF + low/high shelves), `Tone2` + per-driver `Tone3` EQs, `2250 Hz` LR4 active 2-way crossover, 4-band LR4 compressor (`Normal` / `Midnight`), 7 profiles, and live telemetry.
- [x] **`v0.5.0` — Complete Apple `D20` Baseline, Dynamic Guards & Clean Architecture:** 1:1 `AID22` `Norm` (55 Hz sidechain), 4-anchor `VarEQ`, `Tone2`/`Tone3`, 4-band `Comp`, `2250 Hz` LR2 active 2-way crossover, `Buzz` (22.4 ms LF) & `ControlFreakHF` (29 ms HF) guards, KDE 16-tick (`6.25%`) volume step, and finalized CoreAudio reference docs.
- [x] **`v0.6.0` — Dual-Mic Differential Beamformer, `ToneMeister` EQ & Studio Channel Strip:** 13.5 mm endfire beamformer (`Cardioid` / `Supercardioid` / `Omni`), `80 Hz` HPF + `ToneMeister` EQ, 3-band `LR4` vocal compressor with plosive/sibilance sidechains, and 60 FPS ITU-R `LUFS` broadcast meter.
- [ ] **Future Plans (Pre-`v1.0.0`):** REW sweep verification and final `v1.0.0` documentation polish.
- [ ] **`v1.0.0` — Public-Ready Goalpost:** Feature-complete speaker + microphone DSP suite, polished documentation, and first stable `v1.0.0` public release.

---

## Built with an AI Co-Pilot 🤖✨

This PipeWire DSP engine, CoreAudio binary reverse-engineering, installer script, and PyQt6 tray app were architected, tuned, and debugged in a marathon late-night session with **Google Gemini**. Because even an ultra-thin fanless laptop deserves big-speaker soul.
