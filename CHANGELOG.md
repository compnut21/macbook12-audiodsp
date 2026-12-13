## v0.6.0 (2026-12-12)

- **Dual-Microphone Array Beamformer & Studio Capture DSP (`config/macbook12-mic.conf`):**
  - Added dedicated 2-channel-to-1-channel mono PipeWire capture graph (`MacBook 12 Mic DSP`) with `Cardioid` (`FL - FR`), `Supercardioid` (`FL - 0.63*FR`), and `Omni` (`0.5*(FL + FR)`) polar beamformer modes, proximity bass compensation, and `20–200 Hz` sliding High-Pass Filter.
  - Added `Tone Conditioning` (`0.0 to +12.0 dB` low-end `Warmth` shelf & `12–20 kHz` `-22 dB` `Ultrasonic Notch`), `Noise Gate` (`Threshold` & `Range`), `3-Band Voice EQ` (`20 Hz – 20 kHz`), `Multiband AGC` (`Subsonic SC` + `HF De-Esser`), `Peak Limiter (6:1)`, and toggleable `-1.5 dBFS` / `0.0 dBFS` final brickwall ceiling.
- **Unified 4-Tab Mastering Console UI (`Speakers` | `Headphones` | `Microphone` | `Advanced`):**
  - Upgraded both EQ analyzers (`EqCanvas` & `MicCanvas`) to a `20 Hz – 20 kHz` 3-decade grid (`-6` to `+12 dB` display, `±12 dB` adjustable range, `Q 0.10–10.00`), custom `ClickSlider` bar faders with `0.1 dB` / `0.01×` precision, and dynamic `Band X • Scroll: Freq/Gain/Q` badges.
  - Added `Subsonic HPF` (`Tone1`, `20–100 Hz`), macro `Threshold Offset` & `Ratio Multiplier` sliders synced with the 4-band compressor, per-band compressor `R / S / M` controls, and a 60 FPS ITU-R LUFS / peak-hold meter.
  - Added dirty-state `*` tracking on modified profiles with one-click saving to `User 1` / `User 2` and retuned `Music`, `Movie`, `Broadcast`, and `Workstation` presets.

## v0.5.0 (2026-12-12)

- **Official Apple `D20` (`AID22`) Acoustic Baseline:**
  - Replaced `Norm` with stereo sidechain-filtered `sc3_1427` (`55.0 Hz` detector HPF, `5.56 ms` attack, `100.0 ms` release, `-12.0 dB` target, `3.0:1` ratio, `1.0 dB` knee, `+4.0 dB` makeup).
  - Matched Apple's exact `AID22` 4-anchor `VarEQ` loudness curve (`55–70 Hz` `12 dB/oct` HPF, `+16.0 -> -6.0 dB` low-shelf, `200–230 Hz` mud dip, `8000 Hz` high-shelf) and `Comp` ratios/makeups (`50.0 ms` release, `1.0 dB` knee) with post-dynamics volume-relative threshold tracking.
  - Switched the `2250 Hz` active 2-way crossover to `12 dB/oct` `LR2` (`Q = 0.500`) with inverted tweeter polarity for `0°` phase-coherent midrange summing, and added `Buzz` (`22.4 ms`, `7.57:1`) LF and `ControlFreakHF` (`29.0 ms`, `2.0:1`) HF dynamic protection guards.
  - Configured KDE Plasma desktop volume step to `6.25%` (16 ticks) in `manage.sh` and baked 65% `Apple-Like` defaults into `config/macbook12-dsp.conf`.
- **Interactive REW-Style 8-Band Parametric EQ & Streamlined 3-Tab UI:**
  - Consolidated into a clean 3-tab PyQt6 window (`General`, `Equalizer`, `Advanced`) featuring a 60 FPS REW-style 8-band parametric EQ canvas (`60 Hz – 20 kHz`) with live `-- VarEQ Dynamic` and `... Driver Bandpass` overlays.
  - Mapped Bands 2–7 to Apple's `Tone2` contour filters and Bands 1 & 8 to dedicated Low/High Shelves (`Q = 0.707` locked), paired with a context-aware `Freq / Gain / Q` fine-tune slider and wheel control.
  - Streamlined the system tray menu (`DSP / Auto-Routing`, `Active Profile`, `Settings...`) with thread-safe `QueuedConnection` D-Bus updates and hardware mute sync.

## v0.4.0 (2026-12-11)
### Added
- Clean-slate 4-channel PipeWire speaker graph (`config/macbook12-dsp.conf`) with post-dynamics In-DSP Master Volume (`monitor.channel-volumes = false`), 4-tab PyQt6 Control Window, 7 profiles (`Apple-Like`, `Music`, `Movie`, `Broadcast`, `Workstation`, `User 1`, `User 2`), and live telemetry.

## v0.3.0 – v0.3.1 (2026-12-11)
### Added & Fixed
- Mono Chebyshev sub-harmonic bass synthesis (`190–330 Hz`), smoothed `0.24s` output limiters, and initial CoreAudio `D20` table extraction.

## v0.1.0 – v0.2.1 (2026-12-10)
### Added
- Initial system-wide PipeWire 4-channel filter chain, outer-edge stereo stage widening, PyQt6 system tray controller, automatic headphone/external sink bypass, and cross-distro `manage.sh` installer.
