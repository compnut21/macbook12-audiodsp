## v0.3.1-dev (2026-12-11)

### Fixed
- **Sub-Harmonic Bass Excursion:** Raised sidechain upper bandpass to `190–330 Hz` (`-9.5 dBFS` limit, exponential `0.48` max blend) to eliminate mechanical excursion on heavy `50–65 Hz` sub-kicks.
- **4-Channel Stereo Stage Widening:** Replaced decoupled matrix with Mid-preserving `800 Hz – 9,000 Hz` band-limited Side expansion (`100%` on outer `FL/FR` drivers, `25%` center anchor on inner `RL/RR` drivers).

### Added
- **Apple CoreAudio DSP Reference (`docs/APPLE_COREAUDIOD_REFERENCE.md`):** Decoded Apple's `AID13` / `AID18` / `AID22` 4-channel speaker and microphone AudioUnit parameter tables (`Tone2`, `Tone3`, `VarEQ`, `VirtBass`, `XTC`, `Comp`, `SpeakerProtect`).

# Changelog

All notable changes to macbook12-audiodsp are documented in this file.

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
