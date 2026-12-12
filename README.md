# MacBook10,1 (12-inch Retina) Linux Audio DSP (`v0.4.1`)

System-wide PipeWire 4-channel speaker DSP engine and PyQt6 tray controller for the 12-inch Retina MacBook (`MacBook8,1` / `MacBook9,1` / `MacBook10,1` — Cirrus Logic CS4208) on Linux.

## Overview
The fanless 12-inch Retina MacBook uses four micro-drivers arranged left-to-right across the keyboard deck (**`FL` outer left, `RL` inner left, `RR` inner right, `FR` outer right**) and relies heavily on macOS CoreAudio DSP (`D20`) to sound full and balanced.

`macbook12-audiodsp` pairs **empirical REW unibody acoustic corrections** (taming the `890 Hz` and `1375 Hz` aluminum chassis resonances and `5.5 kHz` upper-mid glare) with a **clean-slate PipeWire signal chain modeled on Apple's `D20` architecture**:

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

### Key Features (`v0.4.1`)
- **Post-Dynamics In-DSP Master Volume (`monitor.channel-volumes = false`):** Keeps the pre-DSP stream locked at full-scale `0 dBFS` so compressors and harmonic exciters never starve at low volume, while native desktop volume keys/OSD scale post-dynamics output cleanly.
- **Adaptive Loudness (`VarEQ`) & Adaptive Bass Cutoff (`115–160 Hz`):** Continuously adjusts Fletcher-Munson warmth, high-volume headroom flattening (`>80%`), and excursion cutoff frequency against system volume.
- **4-Band Multiband Dynamics (`Normal` & `Midnight` Modes):** Phase-coherent 4-band LR4 compression (`180 Hz`, `1.15 kHz`, `6.8 kHz`) prevents bass hits from ducking vocals in `Normal` mode and levels dynamic range for late-night/spoken-word playback in `Midnight` mode.
- **4-Channel Array Imaging (`FL | RL — RR | FR`):** Band-limited (`800 Hz – 9 kHz`) outer-driver stereo stage expansion paired with an inner-driver (`RL / RR`) center vocal anchor.
- **4-Tab Hybrid Control Window & 7 Profiles:**
  - **Tabs:** `General`, `Effects` (`Virtual Bass`, `Sub-Harmonic Synthesis`, `Vocal Clarity`, `Air`), `Equalizer` (8-band vertical ISO octave EQ with `Smooth Curve` and `±1 dB` shelf utilities), and `Advanced` (live 1-second PipeWire stream & DSP telemetry).
  - **Profiles:** `Apple-Like` (default), `Music`, `Movie`, `Broadcast`, `Workstation` (flat monitor reference), plus two writable custom slots (`User 1`, `User 2`).
- **Automatic Headphone & External Output Bypass:** Event-driven (`pactl subscribe`, ~0% idle CPU) bypass when wired headphones or external Bluetooth/AirPlay/USB DAC sinks are active.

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
- [ ] **Future Plans (Pre-`v1.0.0`):** Dual-microphone array PipeWire capture DSP (`80 Hz` HPF + `ToneMeister` EQ + spectral noise suppression), REW sweep verification, and Control Window UI screenshots.
- [ ] **`v1.0.0` — Public-Ready Goalpost:** Feature-complete speaker + microphone DSP suite, polished documentation, and first stable `v1.0.0` public release.

---

## AI Co-Pilot Disclaimer ✨
This PipeWire filter graph, installer script, and PyQt6 tray controller were co-designed, tuned from REW acoustic sweeps, and debugged in real time with **Google Gemini**. Because even tiny laptop speakers deserve a little machine-learning magic.
