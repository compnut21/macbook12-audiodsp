# Apple macOS `coreaudiod` 12-inch Retina MacBook DSP Reference (`MacBook8,1` / `MacBook9,1` / `MacBook10,1`)

Human-readable DSP architecture and decoded filter parameters extracted from macOS Ventura (`/System/Library/Audio/Tunings/` — Apple internal codename `D20`, 4-channel CS4208 + dual-mic array).
Physical driver order (left -> right across keyboard deck): **`FL` (Outer Left), `RL` (Inner Left), `RR` (Inner Right), `FR` (Outer Right)**.

> **Hardware Topology & Channel Order Notes:**
> - **Identical Full-Range Drivers:** All four physical transducers are identical full-range micro-drivers; macOS runs them in a **virtual 2-way active role** (`LF` woofer role vs. `HF` tweeter role) via `Tone3` crossover filters to prevent Doppler intermodulation.
> - **Raw CS4208 Hardware TDM Slots (`0, 1, 2, 3`):** `0 = FL (Outer L)`, `1 = RR (Inner R)`, `2 = RL (Inner L)`, `3 = FR (Outer R)`.
> - **Linux PipeWire / ALSA `analog-surround-40` Map:** `[ FL, FR, RL, RR ]` (kernel driver remaps TDM slots to standard surround order).

---

## 1. Signal Chain Overview (`builtin_speaker_out.dspg`)

```text
App Stereo Input (L, R)
  └─► NFP (NonFiniteProtection)
  └─► Norm (Loudness Normalizer: -12 dB target, 3:1 leveling)
  └─► VirtBass (Virtual Bass Harmonic Exciter: 95.03 Hz -> 179.16 Hz)
  └─► Tone1 (Pre-Volume EQ)
  └─► Master Volume (`mvol`) & Balance
  └─► Tone2 (Post-Volume Loudness Contour EQ)
  └─► VarEQ (Volume-Variable Dynamic EQ @ 6.2%, 31.2%, 56.2%, 81.2%)
  └─► Comp (4-Band Dynamic Compressor)
  └─► EQSplit -> 4-Channel Routing (FL, RL, RR, FR)
        ├─► Virtual Woofer Pair Role (LF): Tone3 (Driver EQ + ~2.4 kHz LPF) -> ControlFreakLF (Dynamic Limiter) -> SpeakerProtect
        └─► Virtual Tweeter Pair Role (HF): Tone3 (Driver EQ + ~2.1 kHz HPF) -> ControlFreakHF (Dynamic Limiter) -> SpeakerProtect
  └─► Delay -> Ramp -> CS4208 Hardware Output (FL, RL, RR, FR)
```

---

## 2. Volume-Variable Dynamic EQ (`VarEQ` — 12-inch MacBook `D20`)

| Volume Anchor | Low-End Frequency | Low-End Gain | High / Presence Adjustment | Behavior |
| :--- | ---: | ---: | ---: | :--- |
| **6.2%** (Whisper) | `200 Hz` | `+13.0 dB` | `+8.0 dB @ 8 kHz`, `+3.0 dB @ 100 Hz` | Heavy Fletcher-Munson warmth & air |
| **31.2%** (Low) | `120 Hz` | `+4.0 dB` | `-2.0 dB @ 200 Hz`, `+3.0 dB @ 8 kHz` | Warm low-volume contour |
| **56.2%** (Medium) | `100 Hz` | `+3.0 dB` | `-2.0 dB @ 200 Hz`, `+1.5 dB @ 8 kHz` | Balanced midrange loudness |
| **81.2%** (Loud) | `100 Hz` | `+3.0 dB` | `-1.0 dB @ 250 Hz`, `-5.0 dB @ 8 kHz` | Flattens boost to preserve headroom |
| **> 81.2%** (Max) | `100 Hz` | `+3.0 dB` | `-4.0 dB @ 230 Hz`, `-3.0 dB @ 8 kHz` | Cuts upper-bass & treble to prevent distortion |

---

## 3. 12-inch Retina MacBook (`MacBook9,1` / `MacBook10,1` — `D20` Primary Tuning)

### Virtual Bass Harmonic Exciter (`VirtBass`)
- **Fundamental Cutoff:** `95.0282 Hz` | **Upper Harmonic Target:** `179.1645 Hz`
- **Drive / Harmonic Mix:** `7.7301 dB` drive, `5.8463` / `3.3955` harmonic weighting

### Pre-Volume Corrective EQ (`Tone1`)
| Band | Filter Type | Frequency (Hz) | Q | Gain (dB) |
| :--- | :--- | ---: | ---: | ---: |
| 1 | Low-Pass | 55.00 | 1.000 | +0.00 |

### Post-Volume Loudness Contour EQ (`Tone2`)
| Band | Filter Type | Frequency (Hz) | Q | Gain (dB) |
| :--- | :--- | ---: | ---: | ---: |
| 1 | Peaking (Bell) | 3119.27 | 1.190 | +2.12 |
| 2 | Peaking (Bell) | 148.99 | 2.039 | -2.03 |
| 3 | Peaking (Bell) | 411.17 | 2.000 | +2.50 |
| 4 | Peaking (Bell) | 298.96 | 2.275 | -3.24 |
| 5 | Peaking (Bell) | 13351.23 | 3.244 | -2.00 |
| 6 | Peaking (Bell) | 8320.31 | 2.647 | -1.50 |

### Per-Channel Driver Corrective EQ (`Tone3`)
| Band | Filter Type | Frequency (Hz) | Q | Gain (dB) |
| :--- | :--- | ---: | ---: | ---: |
| 1 | Notch / Band-Stop | 1006.58 | 671.053 | -2.66 |
| 2 | Low-Pass | 49.68 | 19.505 | +0.00 |
| 3 | High-Pass | 18000.00 | 11097.747 | +0.00 |
| 4 | High-Pass | 2000.00 | 666.667 | +0.00 |
| 5 | High-Pass | 2120.00 | 0.620 | +0.00 |
| 6 | Peaking (Bell) | 375.00 | 2.848 | +7.33 |
| 7 | Peaking (Bell) | 714.00 | 2.500 | +7.25 |
| 8 | Peaking (Bell) | 355.00 | 1.039 | +2.64 |
| 9 | Peaking (Bell) | 580.00 | 1.535 | -4.04 |
| 10 | Peaking (Bell) | 810.00 | 2.268 | -3.02 |
| 11 | Peaking (Bell) | 1000.00 | 0.620 | -10.26 |
| 12 | Peaking (Bell) | 950.00 | 3.039 | -16.61 |
| 13 | Peaking (Bell) | 2000.00 | 1.640 | -11.30 |
| 14 | Peaking (Bell) | 437.00 | 1.220 | +6.17 |
| 15 | Peaking (Bell) | 120.00 | 2.200 | -1.45 |
| 17 | Peaking (Bell) | 1120.00 | 1.612 | +9.06 |
| 18 | Peaking (Bell) | 650.00 | 2.756 | -20.53 |
| 19 | Low-Pass | 2360.00 | 0.450 | +0.00 |
| 20 | Peaking (Bell) | 9250.00 | 2.376 | -8.12 |
| 21 | Peaking (Bell) | 4297.00 | 2.836 | +8.24 |
| 22 | Peaking (Bell) | 1750.00 | 1.850 | -13.20 |
| 23 | Peaking (Bell) | 3450.00 | 2.829 | -8.94 |
| 24 | Peaking (Bell) | 5450.00 | 3.592 | -4.50 |
| 25 | Peaking (Bell) | 472.00 | 3.556 | +5.50 |
| 26 | Peaking (Bell) | 730.00 | 3.421 | +3.50 |
| 27 | Low-Pass | 2430.00 | 3.000 | +0.00 |
| 28 | Peaking (Bell) | 4325.34 | 1.910 | -11.95 |
| 29 | Peaking (Bell) | 10900.00 | 3.000 | -6.50 |
| 30 | Peaking (Bell) | 3500.00 | 3.000 | +3.30 |
| 31 | Peaking (Bell) | 3070.00 | 2.468 | -2.83 |

### 4-Band Dynamic Compressor (`Comp`)
- **Crossovers (LR4):** `180.1849 Hz` | `1147.3245 Hz` | `6794.814 Hz`

| Band | Frequency Range | Threshold (dBFS) | Ratio |
| :--- | :--- | ---: | ---: |
| Band 1 (Low) | `< 180.1849 Hz` | -22.4602 dB | 3.4:1 |
| Band 2 (Low-Mid) | `180.1849 – 1147.3245 Hz` | -15.8771 dB | 2.8:1 |
| Band 3 (Presence) | `1147.3245 – 6794.814 Hz` | -15.0397 dB | 1.6:1 |
| Band 4 (Air) | `> 6794.814 Hz` | -15.133 dB | 1.8:1 |

### Thermal & Excursion Protection (`SpeakerProtect` & `Delay`)
- **Woofer Pair Role (`LF`):** Max excursion `x_lim = 115.0 mm`, thermal voice-coil resonance `14.0 Hz`, temp limit `50.0°C`
- **Tweeter Pair Role (`HF`):** Max excursion `x_lim = 0.20 mm`, thermal voice-coil resonance `2290.0 Hz`
- **Tweeter Time-Alignment Delay (`Delay`):** `0.145 ms` (`tweetDelay_4XOver`)

---

## 4. 12-inch Retina MacBook (`MacBook8,1` — Early `D20` Revision A)

### Virtual Bass Harmonic Exciter (`VirtBass`)
- **Fundamental Cutoff:** `95.0282 Hz` | **Upper Harmonic Target:** `179.1645 Hz`
- **Drive / Harmonic Mix:** `7.7301 dB` drive, `5.8463` / `3.3955` harmonic weighting

### Pre-Volume Corrective EQ (`Tone1`)
| Band | Filter Type | Frequency (Hz) | Q | Gain (dB) |
| :--- | :--- | ---: | ---: | ---: |
| 1 | Low-Pass | 55.00 | 1.000 | +0.00 |

### Post-Volume Loudness Contour EQ (`Tone2`)
| Band | Filter Type | Frequency (Hz) | Q | Gain (dB) |
| :--- | :--- | ---: | ---: | ---: |
| 1 | Peaking (Bell) | 3119.27 | 1.190 | +2.12 |
| 2 | Peaking (Bell) | 148.99 | 2.039 | -2.03 |
| 3 | Peaking (Bell) | 411.17 | 2.000 | +2.50 |
| 4 | Peaking (Bell) | 298.96 | 2.275 | -3.24 |
| 5 | Peaking (Bell) | 13351.23 | 3.244 | -2.00 |
| 6 | Peaking (Bell) | 8320.31 | 2.647 | -1.50 |

### Per-Channel Driver Corrective EQ (`Tone3`)
| Band | Filter Type | Frequency (Hz) | Q | Gain (dB) |
| :--- | :--- | ---: | ---: | ---: |
| 1 | Notch / Band-Stop | 1006.58 | 671.053 | -2.66 |
| 2 | Low-Pass | 49.68 | 19.505 | +0.00 |
| 3 | High-Pass | 18000.00 | 11097.747 | +0.00 |
| 4 | High-Pass | 2000.00 | 666.667 | +0.00 |
| 5 | High-Pass | 2120.00 | 0.620 | +0.00 |
| 6 | Peaking (Bell) | 375.00 | 2.848 | +7.33 |
| 7 | Peaking (Bell) | 714.00 | 2.500 | +7.25 |
| 8 | Peaking (Bell) | 355.00 | 1.039 | +2.64 |
| 9 | Peaking (Bell) | 580.00 | 1.535 | -4.04 |
| 10 | Peaking (Bell) | 810.00 | 2.268 | -3.02 |
| 11 | Peaking (Bell) | 1000.00 | 0.620 | -10.26 |
| 12 | Peaking (Bell) | 950.00 | 3.039 | -16.61 |
| 13 | Peaking (Bell) | 2000.00 | 1.640 | -11.30 |
| 14 | Peaking (Bell) | 437.00 | 1.220 | +6.17 |
| 15 | Peaking (Bell) | 120.00 | 2.200 | -1.45 |
| 17 | Peaking (Bell) | 1120.00 | 1.612 | +9.06 |
| 18 | Peaking (Bell) | 650.00 | 2.756 | -20.53 |
| 19 | Low-Pass | 2360.00 | 0.450 | +0.00 |
| 20 | Peaking (Bell) | 9250.00 | 2.376 | -8.12 |
| 21 | Peaking (Bell) | 4297.00 | 2.836 | +8.24 |
| 22 | Peaking (Bell) | 1750.00 | 1.850 | -13.20 |
| 23 | Peaking (Bell) | 3450.00 | 2.829 | -8.94 |
| 24 | Peaking (Bell) | 5450.00 | 3.592 | -4.50 |
| 25 | Peaking (Bell) | 472.00 | 3.556 | +5.50 |
| 26 | Peaking (Bell) | 730.00 | 3.421 | +3.50 |
| 27 | Low-Pass | 2430.00 | 3.000 | +0.00 |
| 28 | Peaking (Bell) | 4325.34 | 1.910 | -11.95 |
| 29 | Peaking (Bell) | 10900.00 | 3.000 | -6.50 |
| 30 | Peaking (Bell) | 3500.00 | 3.000 | +3.30 |
| 31 | Peaking (Bell) | 3070.00 | 2.468 | -2.83 |

### 4-Band Dynamic Compressor (`Comp`)
- **Crossovers (LR4):** `180.1849 Hz` | `1147.3245 Hz` | `6794.814 Hz`

| Band | Frequency Range | Threshold (dBFS) | Ratio |
| :--- | :--- | ---: | ---: |
| Band 1 (Low) | `< 180.1849 Hz` | -22.4602 dB | 3.4:1 |
| Band 2 (Low-Mid) | `180.1849 – 1147.3245 Hz` | -15.8771 dB | 2.8:1 |
| Band 3 (Presence) | `1147.3245 – 6794.814 Hz` | -15.0397 dB | 1.6:1 |
| Band 4 (Air) | `> 6794.814 Hz` | -15.133 dB | 1.8:1 |

### Thermal & Excursion Protection (`SpeakerProtect` & `Delay`)
- **Woofer Pair Role (`LF`):** Max excursion `x_lim = 115.0 mm`, thermal voice-coil resonance `14.0 Hz`, temp limit `50.0°C`
- **Tweeter Pair Role (`HF`):** Max excursion `x_lim = 0.20 mm`, thermal voice-coil resonance `2290.0 Hz`
- **Tweeter Time-Alignment Delay (`Delay`):** `0.145 ms` (`tweetDelay_4XOver`)

---

## 5. Dual-Microphone Array DSP (`D20` — Post-v1.0 Reference)

- **DC Blocker High-Pass (`dcBlocker`):** `80.0 Hz`
- **Dual-Mic Beamformer (`BF`):** Active `3,000 Hz – 10,000 Hz` spatial window, `-60 dB` off-axis floor, `500 ms` adaptation
- **Mic Analytical Corrective EQ (`ToneMeister`):**

| Band | Filter Type | Frequency (Hz) | Q | Gain (dB) |
| :--- | :--- | ---: | ---: | ---: |
| 1 | Low-Pass | 40.00 | 666.667 | +0.00 |
| 2 | All-Pass / Phase | 110.00 | 0.707 | +3.00 |
| 3 | Peaking (Bell) | 18500.00 | 1.410 | -22.00 |
