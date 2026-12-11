# Apple macOS `coreaudiod` 4-Channel MacBook DSP Reference

Human-readable DSP architecture and decoded filter parameters extracted from macOS Ventura `/System/Library/Audio/Tunings/`.
Physical `MacBook10,1` driver order (left -> right across keyboard deck): **`FL` (Outer Left), `RL` (Inner Left), `RR` (Inner Right), `FR` (Outer Right)**.

---

## Signal Chain Overview (`builtin_speaker_out.dspg`)

```text
App Stereo Input (L, R)
  └─► NFP (NonFiniteProtection)
  └─► Norm (Loudness Normalizer: -12 dB target, 3:1 leveling)
  └─► VirtBass (Virtual Bass Harmonic Exciter: 119.65 Hz -> 301.23 Hz)
  └─► Tone1 (Pre-Volume EQ)
  └─► Master Volume (`mvol`) & Balance
  └─► XTC (Head-Model Crosstalk Cancellation, strictly band-limited 800 Hz – 9,000 Hz)
  └─► Tone2 (Post-XTC Loudness Contour EQ)
  └─► VarEQ (Volume-Variable Dynamic EQ @ 6.2%, 31.2%, 56.2%, 81.2%)
  └─► Comp (4-Band Dynamic Compressor)
  └─► EQSplit -> 4-Channel Routing (FL, RL, RR, FR)
        ├─► Woofer Pair Role (LF): Tone3 -> ControlFreakLF -> SpeakerProtect (x_lim=0.45mm)
        └─► Tweeter Pair Role (HF): Tone3 -> ControlFreakHF -> SpeakerProtect (x_lim=0.20mm)
  └─► AULowFlow -> Ramp -> CS4208 Hardware Output (FL, RL, RR, FR)
```

### Volume-Variable Dynamic EQ (`VarEQ` — `AID13`)
| Volume Anchor | Low-End Frequency | Low-End Gain | High/Presence Adjustment | Behavior |
| :--- | ---: | ---: | ---: | :--- |
| **6.2%** (Whisper) | `150 Hz` | `+17.0 dB` | `+2.0 dB @ 5 kHz` | Heavy Fletcher-Munson bass warmth |
| **31.2%** (Low) | `170 Hz` | `+13.5 dB` | `+1.0 dB @ 5 kHz` | Warm low-volume contour |
| **56.2%** (Medium) | `200 Hz` | `+6.0 dB` | `-2.0 dB @ 120 Hz` | Slides bass center upward as volume rises |
| **81.2%** (Loud) | `150 Hz` | `+2.0 dB` | `-2.0 dB @ 7 kHz` | Flattens boost to preserve headroom |
| **> 81.2%** (Max) | `150 Hz` | `-1.75 dB` | `-4.0 dB @ 6 kHz`, `-3.5 dB @ 1.6 kHz` | Actively cuts bass & upper-mids to prevent distortion |

---

## Primary 4-Channel MacBook Tuning (`AID13`)

### Virtual Bass Harmonic Exciter (`VirtBass`)
- **Fundamental Cutoff:** `119.6532 Hz` | **Upper Harmonic Target:** `301.2277 Hz`
- **Drive / Harmonic Mix:** `6.8772 dB` drive, `5.0753` / `5.0706` harmonic weighting

### Head-Model Crosstalk Cancellation (`XTC`)
- **Active Bandpass Window:** `800.0 Hz` (order `4`) to `9000.0 Hz` (order `4`)
- **Head Model IR:** `XTC-HeadModel-Darius-NoPinna-optimized-2014-06-03.ir`

### Pre-Volume Corrective EQ (`Tone1`)
| Band | Filter Type | Frequency (Hz) | Q | Gain (dB) |
| :--- | :--- | ---: | ---: | ---: |
| 1 | Low-Pass | 100.00 | 1.000 | +0.00 |

### Post-XTC Loudness Contour EQ (`Tone2`)
| Band | Filter Type | Frequency (Hz) | Q | Gain (dB) |
| :--- | :--- | ---: | ---: | ---: |
| 1 | High-Shelf | 6000.00 | 0.707 | -2.47 |
| 2 | Peaking (Bell) | 12597.22 | 1.561 | -4.00 |
| 3 | Peaking (Bell) | 6151.00 | 1.804 | -2.50 |
| 4 | Peaking (Bell) | 1244.00 | 1.646 | -3.00 |
| 5 | Peaking (Bell) | 8577.00 | 1.905 | -3.00 |
| 6 | Peaking (Bell) | 18779.51 | 1.796 | -4.50 |
| 7 | Peaking (Bell) | 3099.50 | 1.731 | -3.00 |
| 8 | Peaking (Bell) | 1891.82 | 1.500 | -2.70 |
| 9 | Peaking (Bell) | 404.28 | 1.932 | -3.25 |
| 10 | Peaking (Bell) | 807.00 | 1.843 | -1.50 |
| 11 | Peaking (Bell) | 99.99 | 0.710 | +2.00 |
| 12 | Peaking (Bell) | 4398.10 | 1.680 | -2.50 |
| 13 | High-Shelf | 2500.00 | 0.707 | +2.00 |

### Per-Channel Driver Corrective EQ (`Tone3`)
| Band | Filter Type | Frequency (Hz) | Q | Gain (dB) |
| :--- | :--- | ---: | ---: | ---: |
| 1 | Peaking (Bell) | 536.34 | 2.200 | -8.25 |
| 2 | Peaking (Bell) | 1141.09 | 1.975 | +4.43 |
| 3 | High-Pass | 2495.07 | 1.000 | +0.00 |
| 4 | Peaking (Bell) | 1788.00 | 3.263 | -3.00 |
| 5 | Peaking (Bell) | 989.38 | 3.000 | -3.19 |
| 6 | Low-Pass | 2500.00 | 2492.961 | +0.00 |
| 7 | Notch / Band-Stop | 20.00 | 4891.108 | -3.00 |
| 9 | Peaking (Bell) | 2801.40 | 2.000 | -3.57 |
| 10 | Peaking (Bell) | 6000.00 | 3.000 | +3.00 |
| 11 | Notch / Band-Stop | 86.83 | 57.885 | +0.00 |
| 12 | Peaking (Bell) | 12653.16 | 3.000 | +4.19 |
| 13 | Peaking (Bell) | 2520.14 | 1.200 | -6.82 |
| 14 | Peaking (Bell) | 116.86 | 0.707 | +3.08 |
| 15 | Peaking (Bell) | 2441.13 | 2.456 | -4.94 |
| 16 | Peaking (Bell) | 3978.03 | 3.000 | +4.82 |
| 17 | Type 0 | 743.03 | 817.336 | +2.19 |
| 18 | Peaking (Bell) | 918.44 | 2.000 | -4.57 |
| 19 | Peaking (Bell) | 7698.34 | 1.400 | -4.32 |

### 4-Band Dynamic Compressor (`Comp`)
- **Crossovers (LR4):** `200.2297 Hz` | `1649.8413 Hz` | `8114.6294 Hz`
| Band | Frequency Range | Threshold (dBFS) | Ratio |
| :--- | :--- | ---: | ---: |
| Band 1 (Low) | `< 200.2297 Hz` | -33.0 dB | 3.9623:1 |
| Band 2 (Low-Mid) | `200.2297 – 1649.8413 Hz` | -28.0215 dB | 2.5:1 |
| Band 3 (Presence) | `1649.8413 – 8114.6294 Hz` | -14.056 dB | 1.8:1 |
| Band 4 (Air) | `> 8114.6294 Hz` | -13.7687 dB | 1.4514:1 |

### Thermal & Excursion Protection (`SpeakerProtect`)
- **Woofer Role (`LF`):** Max excursion `x_lim = 0.0 mm`, thermal voice-coil resonance `5.0 Hz`, temp limit `90.0°C`
- **Tweeter Role (`HF`):** Max excursion `x_lim = 0.20 mm`, thermal voice-coil resonance `2290.0 Hz`

---

## Comparison 4-Channel MacBook Tuning (`AID18`)

### Virtual Bass Harmonic Exciter (`VirtBass`)
- **Fundamental Cutoff:** `124.667 Hz` | **Upper Harmonic Target:** `281.3016 Hz`
- **Drive / Harmonic Mix:** `6.0907 dB` drive, `2.0` / `4.0` harmonic weighting

### Head-Model Crosstalk Cancellation (`XTC`)
- **Active Bandpass Window:** `535.0819 Hz` (order `2`) to `9713.2686 Hz` (order `4`)
- **Head Model IR:** `XTC-HeadModel-Darius-NoPinna-optimized-2014-06-03.ir`

### Pre-Volume Corrective EQ (`Tone1`)
| Band | Filter Type | Frequency (Hz) | Q | Gain (dB) |
| :--- | :--- | ---: | ---: | ---: |
| 1 | Low-Pass | 69.85 | 1.000 | +0.00 |

### Post-XTC Loudness Contour EQ (`Tone2`)
| Band | Filter Type | Frequency (Hz) | Q | Gain (dB) |
| :--- | :--- | ---: | ---: | ---: |
| 1 | Type 0 | 372.68 | 635.045 | -2.00 |
| 2 | Peaking (Bell) | 12230.37 | 0.791 | -2.13 |
| 3 | Type 0 | 1154.42 | 1984.336 | -3.10 |
| 4 | Peaking (Bell) | 214.98 | 1.787 | -1.92 |
| 5 | Low-Shelf | 6504.56 | 2785.671 | -2.17 |
| 6 | Peaking (Bell) | 8387.76 | 1.403 | -2.00 |
| 7 | Low-Shelf | 442.64 | 663.955 | -1.10 |
| 8 | High-Shelf | 9050.12 | 0.700 | -1.47 |
| 9 | Peaking (Bell) | 436.27 | 1.122 | -2.00 |
| 10 | Peaking (Bell) | 4846.61 | 0.682 | -0.84 |
| 11 | Peaking (Bell) | 787.05 | 1.155 | -2.47 |
| 12 | Peaking (Bell) | 2039.84 | 0.776 | -1.80 |
| 13 | Peaking (Bell) | 10978.93 | 1.431 | -2.77 |
| 14 | Peaking (Bell) | 1874.28 | 1.000 | -2.88 |
| 15 | Peaking (Bell) | 391.90 | 1.068 | -0.17 |
| 16 | Peaking (Bell) | 954.17 | 1.000 | -4.87 |
| 17 | Peaking (Bell) | 4138.87 | 1.000 | -3.00 |
| 18 | High-Shelf | 5135.55 | 1.000 | -6.33 |
| 19 | Type 0 | 332.60 | 399.236 | -4.04 |
| 20 | Type 0 | 3500.00 | 4000.002 | +2.40 |
| 21 | Peaking (Bell) | 3283.50 | 1.000 | -5.00 |
| 22 | Peaking (Bell) | 2251.66 | 1.000 | -1.82 |
| 23 | Type 0 | 2197.07 | 3295.611 | -3.48 |
| 24 | Peaking (Bell) | 270.32 | 1.000 | -5.58 |
| 25 | Peaking (Bell) | 742.59 | 1.249 | -3.48 |

### Per-Channel Driver Corrective EQ (`Tone3`)
| Band | Filter Type | Frequency (Hz) | Q | Gain (dB) |
| :--- | :--- | ---: | ---: | ---: |
| 2 | High-Pass | 4000.00 | 2.590 | +0.00 |
| 26 | Notch / Band-Stop | 323.66 | 0.819 | -0.50 |
| 27 | All-Pass / Phase | 250.00 | 0.800 | -1.00 |
| 31 | Peaking (Bell) | 761.82 | 0.647 | -6.00 |

### 4-Band Dynamic Compressor (`Comp`)
- **Crossovers (LR4):** `313.0642 Hz` | `1526.7388 Hz` | `5994.2012 Hz`
| Band | Frequency Range | Threshold (dBFS) | Ratio |
| :--- | :--- | ---: | ---: |
| Band 1 (Low) | `< 313.0642 Hz` | -23.8526 dB | 2.9623:1 |
| Band 2 (Low-Mid) | `313.0642 – 1526.7388 Hz` | -20.0274 dB | 2.7:1 |
| Band 3 (Presence) | `1526.7388 – 5994.2012 Hz` | -11.9875 dB | 1.0:1 |
| Band 4 (Air) | `> 5994.2012 Hz` | -22.7055 dB | 1.0:1 |

### Thermal & Excursion Protection (`SpeakerProtect`)
- **Woofer Role (`LF`):** Max excursion `x_lim = 79.7 mm`, thermal voice-coil resonance `12.0 Hz`, temp limit `50.0°C`
- **Tweeter Role (`HF`):** Max excursion `x_lim = 0.20 mm`, thermal voice-coil resonance `2290.0 Hz`

---

## Comparison 4-Channel MacBook Tuning (`AID22`)

### Virtual Bass Harmonic Exciter (`VirtBass`)
- **Fundamental Cutoff:** `95.0282 Hz` | **Upper Harmonic Target:** `179.1645 Hz`
- **Drive / Harmonic Mix:** `7.7301 dB` drive, `5.8463` / `3.3955` harmonic weighting

### Pre-Volume Corrective EQ (`Tone1`)
| Band | Filter Type | Frequency (Hz) | Q | Gain (dB) |
| :--- | :--- | ---: | ---: | ---: |
| 1 | Low-Pass | 55.00 | 1.000 | +0.00 |

### Post-XTC Loudness Contour EQ (`Tone2`)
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

### Thermal & Excursion Protection (`SpeakerProtect`)
- **Woofer Role (`LF`):** Max excursion `x_lim = 115.0 mm`, thermal voice-coil resonance `14.0 Hz`, temp limit `50.0°C`
- **Tweeter Role (`HF`):** Max excursion `x_lim = 0.20 mm`, thermal voice-coil resonance `2290.0 Hz`
