# MacBook10,1 (12-inch Retina) Linux Audio DSP (`v0.4.1`)

System-wide PipeWire 4-channel speaker DSP engine and PyQt6 tray controller for the 12-inch Retina MacBook (`MacBook8,1` / `MacBook9,1` / `MacBook10,1` — Cirrus Logic CS4208) on Linux.

## Overview
The fanless 12-inch Retina MacBook uses four micro-drivers arranged left-to-right across the keyboard deck (**`FL` outer left, `RL` inner left, `RR` inner right, `FR` outer right**) and relies heavily on macOS CoreAudio DSP (`D20`) to sound full and balanced.

`macbook12-audiodsp` recreates Apple's macOS CoreAudio (`D20`) 2-way active speaker DSP architecture in native PipeWire:

```text
Stereo App Input (Locked at 0 dBFS via monitor.channel-volumes = false)
  └─► RMS Loudness Normalizer (sc4_1882)
  └─► Volume-Adaptive Excursion HPF (55 Hz @ Low Vol → 90 Hz @ Max Vol)
  └─► Zero-Latency Psychoacoustic VirtBass (95→179 Hz fundamental -> 110–220 Hz harmonics)
  └─► Apple Tone2 Contour + 4-Anchor VarEQ Loudness Shelves + 8-Band ISO Graphic EQ
  └─► 4-Band LR4 Dynamic Compressor (180 Hz | 1.15 kHz | 6.8 kHz — Normal / Midnight)
  └─► 2250 Hz LR4 2-Way Active Crossover (RL/RR Woofers + FL/FR Tweeters) & Tone3 Driver EQs
  └─► Post-Dynamics In-DSP Master Volume → -1.5 dBFS Brickwall Limiters → CS4208 TDM
```

### What It Does
- **Authentic Mac-Like Sound on Linux:** Reconstructs Apple's 4-speaker acoustic tuning so music, movies, and calls sound full, warm, and clear instead of thin or boxy.
- **Natural Volume Control:** Desktop volume keys and OSD work seamlessly across all 16 volume steps, automatically balancing bass warmth and clarity whether you're listening at a whisper or turned all the way up.
- **One-Click Sound Profiles:** Switch instantly between **Apple-Like** (default), **Music**, **Movie**, **Broadcast**, and **Workstation** (flat reference), or save your own tweaks into two custom profile slots.
- **Clean, Intuitive Control Window:** Fine-tune bass punch, vocal clarity, stereo width, late-night dynamic leveling (**Midnight Mode**), or an 8-band graphic equalizer directly from the system tray.
- **Zero-Hassle Headphone & Bluetooth Switching:** Automatically steps aside when you plug in headphones or connect Bluetooth/AirPlay/USB audio, then re-engages the moment you switch back to internal speakers.

---

## Requirements & Dependencies

1. **Hardware & Kernel Driver:** 12-inch Retina MacBook (`MacBook8,1` / `9,1` / `10,1`) with the 4-channel CS4208 audio driver: [`leifliddy/macbook12-audio-driver`](https://github.com).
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
- [x] **`v0.4.0` – `v0.4.1-dev` — Verified 2-Way Active DSP, Post-Dynamics Volume & 4-Tab UI:** Post-dynamics In-DSP Master Volume (`monitor.channel-volumes = false`), 4-anchor `VarEQ` frequency/gain interpolation (`55–90 Hz` HPF + low/high shelves), `Tone2` + per-driver `Tone3` EQs, `2250 Hz` LR4 2-way active crossover, 4-band LR4 compressor (`Normal` / `Midnight`), 7 profiles, and live telemetry.
- [ ] **`v0.5.0` — Next Release (Preset Voicing, Media Calibration & Code Cleanup):** Empirical preset voicing (`Apple-Like`, `Music`, `Movie`, `Broadcast`, `Workstation`), structural cleanup/documentation of `config/macbook12-dsp.conf` and `src/macbook12_dsp_tray.py`, and merging `v0.4.1-dev` into `main` for the `v0.5.0` release.
- [ ] **Future Plans (Pre-`v1.0.0`):** Dual-microphone array PipeWire capture DSP (`80 Hz` HPF + `ToneMeister` EQ + spectral noise suppression), REW sweep verification, custom icon assets, and Control Window screenshots / tab-preview GIF.
- [ ] **`v1.0.0` — Public-Ready Goalpost:** Feature-complete speaker + microphone DSP suite, polished documentation, and first stable `v1.0.0` public release.

---

## AI Co-Pilot Disclaimer ✨
This PipeWire filter graph, installer script, and PyQt6 tray controller were co-designed, tuned from REW acoustic sweeps, and debugged in real time with **Google Gemini**. Because even tiny laptop speakers deserve a little machine-learning magic.
