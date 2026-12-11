# Changelog

All notable changes to `macbook12-audiodsp` are documented in this file.

## - 2026-12-10
### Documentation
- Added comprehensive architectural, acoustic, and REW empirical rationale comments across `config/macbook12-dsp.conf`, `config/99-macbook12-clock.conf`, `src/macbook12_dsp_tray.py`, and `manage.sh`.
- Documented hardware driver dependency (`leifliddy/macbook12-audio-driver`) and native 44.1 kHz CS4208 sample-rate behavior.

### Known Notes for Upcoming Tuning
- **Lookahead Limiter Release (`lim_L` / `lim_R`):** Sharp sub-bass/808 transients can trigger an audible click with the current `0.08s` release time; slated for smoothing (`~0.22s` release or soft-knee pre-compression) during bass acoustics tuning.

## - 2026-12-10
### Added
- **System-Wide PipeWire 4-Channel Filter Chain (`config/macbook12-dsp.conf`):**
  - 135 Hz 4th-order Linkwitz-Riley excursion protection.
  - Generalized MacBook10,1 unibody chassis EQ (`150 Hz` upper-bass, `890 Hz` / `1375 Hz` unibody notches, `5500 Hz` glare reduction, `10500 Hz` air shelf).
  - 4-channel fan-out (`FL`, `FR`, `RL`, `RR`) with `-1.5 dBFS` lookahead safety limiter.
- **Native 44.1 kHz Clock Drop-In (`config/99-macbook12-clock.conf`):** Enables `44100 Hz` and `48000 Hz` graph rates for native CS4208 speaker playback.
- **PyQt6 System Tray Controller (`src/macbook12_dsp_tray.py`):** Live toggles for DSP bypass, volume-adaptive EQ, bass warmth, and voice clarity, plus automatic headphone/external sink bypass and 100% hardware sink volume enforcement.
- **Cross-Distro Installer (`manage.sh`):** Supports `-i` (install) and `-u` (uninstall) with dependency checks and system-wide/userspace separation.
