# Changelog

All notable changes to macbook12-audiodsp are documented in this file.

## v0.4.1-dev (2026-12-11 — Pre-v0.5.0 Milestone)
### Changed & Verified
- **Complete Apple CoreAudio Reference (`docs/APPLE_COREAUDIOD_REFERENCE.md`):** Decoded and documented the full speaker and dual-microphone DSP graphs (`builtin_speaker_out.dspg`, `builtin_microphone_general.dspg`) and binary presets (`AID5` / `AID22` / `AID23`, codename `D20`) in exact signal-chain order.
- **4-Anchor `VarEQ` & `Tone2` / `Tone3` Parity:** Implemented piecewise-linear 4-anchor `VarEQ` interpolation (`55 -> 70 -> 90 Hz` HPF, `165 -> 120 -> 105 Hz` low-shelf, `200 -> 230 Hz` mud dip, `8000 Hz` high-shelf), Apple's 6-band `Tone2` contour, and per-channel `Tone3` driver EQs behind a phase-coherent `2250 Hz` LR4 2-way active crossover (`RL/RR` LF vs. `FL/FR` HF).
- **Gain Staging, Series `Norm`, & `Comp` Headroom:** Switched `Norm` to 100% series leveling, centered zero-latency `VirtBass` (`110–220 Hz`), aligned `Comp` (`Normal` / `Midnight`) thresholds and `-3.0 dB` master trim with a `3.5x` (`+10.88 dB`) macOS 16-tick volume taper, and moved `Outer Stage Width` ahead of asymmetric `Tone3` EQs.

## v0.4.0 (2026-12-11)
### Added
- Clean-slate 4-channel PipeWire speaker graph (`config/macbook12-dsp.conf`) with post-dynamics In-DSP Master Volume (`monitor.channel-volumes = false`), 4-tab PyQt6 Control Window, 7 profiles (`Apple-Like`, `Music`, `Movie`, `Broadcast`, `Workstation`, `User 1`, `User 2`), and live telemetry.

## v0.3.0 – v0.3.1 (2026-12-11)
### Added & Fixed
- Mono Chebyshev sub-harmonic bass synthesis (`190–330 Hz`), smoothed `0.24s` output limiters, and initial CoreAudio `D20` table extraction.

## v0.1.0 – v0.2.1 (2026-12-10)
### Added
- Initial system-wide PipeWire 4-channel filter chain, outer-edge stereo stage widening, PyQt6 system tray controller, automatic headphone/external sink bypass, and cross-distro `manage.sh` installer.
