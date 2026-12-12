# Changelog

All notable changes to macbook12-audiodsp are documented in this file.

## v0.4.1 (2026-12-11)
### Changed & Verified
- **Verified `VarEQ`, `Comp`, & `Buzz` Binary Parameters:** Applied Apple's exact `Comp` Band 1 `+3.0 dB` low-end makeup gain (`+1.1 dB` presence, `+1.0 dB` air), `VarEQ` combined low-end lift (`+4.5 dB` to `+16.0 dB`) with `70–95 Hz` sliding excursion HPF, zero-latency `VirtBass` (`110–220 Hz`), and phase-matched `2250 Hz` LR4 2-way active crossover (`RL/RR` LF vs. `FL/FR` HF).
- **Exact `AID22` Per-Channel `Tone3` & `Tone2` Curves (`config/macbook12-dsp.conf`):** Replaced full-range REW chassis cuts with Apple's exact `Tone2` 6-band contour EQ and per-channel `Tone3` asymmetric driver corrections (`Ch0=FL`, `Ch1=FR`, `Ch2=RL`, `Ch3=RR`) plus zero-allocation `bq_allpass` (`~0.145 ms`) tweeter crossover alignment.
- **Unified `VarEQ` & `Virtual Bass` (`src/macbook12_dsp_tray.py`):** Consolidated `Adaptive Loudness` (`VarEQ` 100–160 Hz sliding cutoff + contour) and `Virtual Bass Exciter` (`95 -> 179 Hz`), enabled `RMS Loudness Normalizer` by default in `Apple-Like`, and verified `XTC` / `3dem` spatializers are inactive in `builtin_speaker_out.dspg`.

## v0.4.0 (2026-12-11)
### Added
- **Clean-Slate 4-Channel `D20` PipeWire Graph (`config/macbook12-dsp.conf`):** Rebuilt signal chain around Apple's `D20` architecture (`RMS Normalizer` -> `VirtBass` + `Sub-Harmonic` exciters -> `Unibody + VarEQ + 8-Band ISO EQ` -> `4-Band LR4 Compressor` -> `4-Channel FL | RL — RR | FR Spatial Matrix` -> `Post-Dynamics In-DSP Master Volume` -> `-1.5 dBFS` brickwall limiters).
- **Post-Dynamics In-DSP Master Volume (`monitor.channel-volumes = false`):** Keeps pre-DSP input locked at `0 dBFS` so compressors and harmonic exciters never starve at low volume while native keyboard OSD volume scales post-dynamics output smoothly.
- **4-Tab Hybrid Control Window (`src/macbook12_dsp_tray.py`):** Reorganized UI into **General** (`Adaptive Loudness`, `Adaptive Bass Cutoff`, `Multiband Dynamics` `Normal`/`Midnight`, `RMS Loudness Normalizer`, `4-Channel Array Imaging`), **Effects** (`Virtual Bass`, `Sub-Harmonic Synthesis`, `Vocal / Dialogue Clarity`, `High-Frequency Air`), **Equalizer** (8-band vertical ISO graphic EQ with `Smooth Curve` & `±1 dB` shelf utilities), and **Advanced** (live 1-second telemetry inspector).
- **7 Sound Profiles:** Added `Apple-Like` (default), `Music`, `Movie`, `Broadcast`, `Workstation`, and writable `User 1` / `User 2` custom profile slots.

## v0.3.1 (2026-12-11)
### Fixed
- **Sub-Harmonic Bass Excursion:** Raised sidechain upper bandpass to `190–330 Hz` (`-9.5 dBFS` limit, exponential `0.48` max blend) to eliminate mechanical excursion on heavy `50–65 Hz` sub-kicks.

### Changed
- **Stereo Stage Widening UI:** Disabled/greyed out in the Control Window and tray menu (`Coming in v0.4.0`) pending the clean-slate 4-channel `D20`-inspired DSP rewrite.

### Added
- **Apple CoreAudio `D20` Reference (`docs/APPLE_COREAUDIOD_REFERENCE.md`):** Decoded 12-inch Retina MacBook (`MacBook8,1` / `MacBook9,1` / `MacBook10,1`) 4-channel speaker and dual-microphone AudioUnit parameter tables (`Tone2`, `Tone3`, `VarEQ`, `VirtBass`, `Comp`, `SpeakerProtect`).

## v0.3.0 (2026-12-11)
### Added
- Mono Psychoacoustic Sub-Harmonic Bass synthesis (28-115 Hz sidechain extraction, 8:1 SC4M dynamic leveling, Chebyshev 2nd-5th harmonic generation, 145-310 Hz LR4 bandpass, and dedicated -3.0 dBFS brickwall limiter).
- Live Sub-Harmonic Bass toggle and 0%-100% slider in the Control Window and system tray menu, plus expanded slider ceilings across Bass Warmth, Voice Clarity, and Stereo Stage Widening.

### Fixed
- Smoothed per-channel output lookahead limiter release time from 0.08s to 0.24s to eliminate transient clicking on heavy 808/sub-bass tracks.
- Improved PipeWire `effect_input.macbook12_dsp` node resolution on startup and PipeWire restarts.

### Known Issues (Scheduled for v0.4)
- **Stereo Stage Widening:** Currently decoupled/non-functional in `v0.3.0` (UI control retained; scheduled redesign in `v0.4`).
- **Sub-Harmonic Bass Excursion:** Needs dramatic bandpass & harmonic-gain retuning (`145 Hz` lower bound still induces mechanical excursion on heavy `50–65 Hz` sub-kicks even at low blend percentages).

## v0.2.1 (2026-12-10)
### Changed
- Applied custom macbook12-dsp.svg window icon and dynamic routing footer to the Control Window.

## v0.2.0 (2026-12-10)
### Added
- Outer-Edge Stereo Stage Widening (350 Hz LR4 crossover, Mid-Side expansion 0.0 to +4.5 dB on outer FL/FR drivers, center-anchored inner RL/RR drivers).
- Persistent DSP Control Window with click-to-tick sliders, Reset Defaults button, and dynamic tray menu labels.

## v0.1.1 (2026-12-10)
### Documentation
- Added comprehensive architectural, acoustic, and REW empirical rationale comments across config/macbook12-dsp.conf, config/99-macbook12-clock.conf, src/macbook12_dsp_tray.py, and manage.sh.

## v0.1.0 (2026-12-10)
### Added
- System-wide PipeWire 4-channel filter chain (135 Hz LR4 excursion protection, unibody chassis EQ, 44.1 kHz clock, and -1.5 dBFS lookahead limiter).
- PyQt6 system tray controller with live toggles, volume-adaptive EQ, and automatic headphone/external output bypass.
- Cross-distro installer script (manage.sh).
