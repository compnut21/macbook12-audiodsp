# Changelog

All notable changes to `macbook12-audiodsp` are documented in this file.

## - 2026-12-10
### Changed
- **Control Window Polish (`src/macbook12_dsp_tray.py`):** Applied the custom `macbook12-dsp.svg` window icon and replaced the static footer text with live routing/codec state (`Speakers`, `Headphones`, `Bypassed`, or `External Output`).

## - 2026-12-10
### Added
- **Outer-Edge Stereo Stage Widening (`config/macbook12-dsp.conf`):**
  - 350 Hz 4th-order Linkwitz-Riley crossover keeping low frequencies centered across all 4 drivers while encoding >350 Hz into Mid (`L+R`) and Side (`L-R`).
  - Outer-edge spatial emphasis feeding variable Side expansion (`0.0` to `+4.5 dB`) plus a proportional 3.5 kHz Side presence shelf to outer drivers (`FL/FR`) while keeping inner drivers (`RL/RR`) center-anchored.
- **Persistent DSP Control Window (`src/macbook12_dsp_tray.py`):**
  - Left-clicking the tray icon opens a Wayland-compatible control window with click-to-tick sliders for Bass Warmth (`0.0–5.0 dB`), Voice Clarity (`0.0–4.0 dB`), and Stereo Stage Widening (`0.0–4.5 dB`), plus a **Reset Defaults** button.
  - Right-click tray toggles dynamically display active dB amounts and audio format status (`44.1 kHz / 32-bit Float`).

## - 2026-12-10
### Documentation
- Added comprehensive architectural, acoustic, and REW empirical rationale comments across `config/macbook12-dsp.conf`, `config/99-macbook12-clock.conf`, `src/macbook12_dsp_tray.py`, and `manage.sh`.
- Documented hardware driver dependency (`leifliddy/macbook12-audio-driver`) and native 44.1 kHz CS4208 sample-rate behavior.

## - 2026-12-10
### Added
- **System-Wide PipeWire 4-Channel Filter Chain (`config/macbook12-dsp.conf`):**
  - 135 Hz 4th-order Linkwitz-Riley excursion protection.
  - Generalized MacBook10,1 unibody chassis EQ (`150 Hz` upper-bass, `890 Hz` / `1375 Hz` unibody notches, `5500 Hz` glare reduction, `10500 Hz` air shelf).
  - 4-channel fan-out (`FL`, `FR`, `RL`, `RR`) with `-1.5 dBFS` lookahead safety limiter.
- **Native 44.1 kHz Clock Drop-In (`config/99-macbook12-clock.conf`):** Enables `44100 Hz` and `48000 Hz` graph rates for native CS4208 speaker playback.
- **PyQt6 System Tray Controller (`src/macbook12_dsp_tray.py`):** Live toggles for DSP bypass, volume-adaptive EQ, bass warmth, and voice clarity, plus automatic headphone/external sink bypass and 100% hardware sink volume enforcement.
- **Cross-Distro Installer (`manage.sh`):** Supports `-i` (install) and `-u` (uninstall) with dependency checks and system-wide/userspace separation.
