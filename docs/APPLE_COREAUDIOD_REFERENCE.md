# Apple macOS `coreaudiod` 12-inch Retina MacBook DSP Reference (`MacBook8,1` / `MacBook9,1` / `MacBook10,1`)

Complete DSP architecture and decoded filter parameters extracted from macOS Ventura (`/System/Library/Audio/Tunings/`), covering the 4-channel Cirrus Logic `CS4208` speaker array and dual-microphone capture path.

> **Provenance & Model Identifiers:** All signal graphs, filter coefficients, channel bitmasks, and protection thresholds in this reference were decoded directly from macOS Ventura's `/System/Library/Audio/Tunings/` plain-text `.dspg` graphs and IEEE-754 binary `.austrip` / `.plist` presets, cross-checked against `CS4208` HDA widget pin configurations. Internally, Apple refers to the 12-inch Retina MacBook audio platform as **`D20`**, organized into tuning directories **`AID5`** (`MacBook8,1`), **`AID22`** (`MacBook9,1` / `MacBook10,1`), and **`AID23`** (`MacBook10,1` variant)—all three share identical speaker filter parameters.

---

## 1. Hardware Topology & Channel Mapping

All four physical transducers are identical full-range micro-drivers. macOS assigns the inner pair (**`RL` / `RR`**) to a low-frequency (`LF` woofer) role and the outer pair (**`FL` / `FR`**) to a high-frequency (`HF` tweeter) role via `Tone3` crossover filtering to prevent Doppler intermodulation.

| Physical Position (L → R) | PipeWire Channel | `Tone3` Channel | CS4208 TDM Slot | Active Acoustic Role |
| :--- | :--- | :--- | ---: | :--- |
| **Outer Left** | `FL` | `Ch0` (`LT`) | `0` | High-Frequency (`HF` Tweeter) |
| **Inner Left** | `RL` | `Ch2` (`LW`) | `2` | Low-Frequency (`LF` Woofer) |
| **Inner Right** | `RR` | `Ch3` (`RW`) | `1` | Low-Frequency (`LF` Woofer) |
| **Outer Right** | `FR` | `Ch1` (`RT`) | `3` | High-Frequency (`HF` Tweeter) |

> **Hardware & Enclosure Quirks:** Left and right speaker chambers in the 12-inch MacBook unibody are physically asymmetric—the left chamber shares chassis volume with the logic board and USB-C port assembly, while the right chamber sits alongside the terraced battery pack. Apple compensates for these differing internal cavity volumes and slight driver offset with distinct per-channel `Tone3` curves (`RL` vs. `RR`, `FL` vs. `FR`) and asymmetric tweeter arrival delays (`0.104 ms` on `FL` vs. `0.145 ms` on `FR`).

---

## 2. Speaker Signal Chain (`builtin_speaker_out.dspg`)

```text
App Stereo Input (2ch: L, R)
  └─► NFP (NonFiniteProtection — NaN / Inf & DC Safety Guard)
  └─► Norm (Loudness Normalizer — 55.0 Hz Detector HPF, -12.0 dB Target, 3.0:1 Leveling, 5.56 / 100 ms)
  └─► Tone1 (Pre-Volume Sub-Bass Low-Pass — 55.0 Hz, Q = 1.000)
  └─► VirtBass (Virtual Bass Harmonic Exciter — 95.03 Hz -> 179.16 Hz Harmonics)
  └─► Tone2 (Post-Volume 6-Band Global Loudness Contour EQ)
  └─► VarEQ (Volume-Variable Dynamic EQ @ 6.2%, 31.2%, 56.2%, 81.2% Anchors)
  └─► Master Volume (`mvol`, `mmut`) & Left/Right Balance (`leftGain` / `rightGain`)
  └─► Comp (4-Band LR4 Dynamic Compressor — 180.18 Hz | 1147.32 Hz | 6794.81 Hz)
  └─► EQSplit (2ch -> 4ch: Ch0=L, Ch1=R, Ch2=L, Ch3=R) -> Tone3 (4ch Per-Driver Cavity EQ)
  └─► toneSplit -> Virtual 2-Way Pair Routing:
        ├─► Inner Woofer Pair (LW = Ch2, RW = Ch3) -> Buzz (22.4 ms, 7.57:1) -> ControlFreakLF ──┐
        └─► Outer Tweeter Pair (LT = Ch0, RT = Ch1) -> Delay (0.104 / 0.145 ms) -> ControlFreakHF ─┴─► freakJoin
  └─► SpeakerProtect (4ch Thermal & Excursion Guard) -> Ramp -> CS4208 Hardware Output (FL, RL, RR, FR)
```

### Graph & Spatial Status Notes
- **Stereo / Spatial Processing:** Crosstalk cancellation (`box XTC` / `aufx axtc`) is commented out in `builtin_speaker_out.dspg`, and `AU/aid22-aumx-3dem-appl.aupreset` (Spatial Audio mixer) is not wired into the speaker graph. `builtin_speaker_out_general.austrip`, `_general_0.austrip`, and `_general_3.austrip` are byte-for-byte identical.

---

## 3. Speaker DSP Stages (In Exact Signal-Flow Order)

### Loudness Normalizer (`Norm` / `ldnm`)
- **Target Level:** `-12.0 dB` | **Compression Ratio:** `3.0:1` | **Max Makeup Gain:** `+10.0 dB`
- **Envelope & Detector:** Attack `5.56 ms`, Release `100.0 ms`, Detector HPF `55.0 Hz`, Noise-Gate Floor `-20.0 dB`

### Pre-Volume Corrective EQ (`Tone1`)

| Band | Filter Type | Frequency | Q | Gain |
| :--- | :--- | ---: | ---: | ---: |
| 1 | Low-Pass | 55.00 Hz | 1.000 | +0.00 dB |

### Virtual Bass Harmonic Exciter (`VirtBass`)
- **Fundamental Cutoff:** `95.0282 Hz` | **Upper Harmonic Target:** `179.1645 Hz`
- **Drive / Harmonic Mix:** `7.7301 dB` drive, `5.8463` / `3.3955` harmonic weighting

### Post-Volume Loudness Contour EQ (`Tone2`)

| Band | Filter Type | Frequency | Q | Gain |
| :--- | :--- | ---: | ---: | ---: |
| 1 | Peaking (Bell) | 3119.27 Hz | 1.190 | +2.12 dB |
| 2 | Peaking (Bell) | 148.99 Hz | 2.039 | -2.03 dB |
| 3 | Peaking (Bell) | 411.17 Hz | 2.000 | +2.50 dB |
| 4 | Peaking (Bell) | 298.96 Hz | 2.275 | -3.24 dB |
| 5 | Peaking (Bell) | 13351.23 Hz | 3.244 | -2.00 dB |
| 6 | Peaking (Bell) | 8320.31 Hz | 2.647 | -1.50 dB |
| ~~7–12~~ | ~~Peaking *(Disabled)*~~ | ~~260 / 1007 / 770 / 7049 / 787 / 9296 Hz~~ | ~~0.10–1155~~ | ~~-2.50 to +3.28 dB~~ |

### Volume-Variable Dynamic EQ (`VarEQ`)

Decoded from `VarEQ` (`vrq2`, 8 bands per volume anchor):

| Volume Anchor | Band 0 HPF | Band 1 Low-Shelf (`Q=2.0`) | Band 2 Bell | Band 5 High-Shelf | Band 6 Low Bell (`Q=1.45`) | Combined Low Lift |
| :--- | ---: | :--- | :--- | :--- | :--- | ---: |
| **6.2%** (Whisper) | 55.00 Hz | 200.00 Hz (**+13.00 dB**) | OFF | 8000.00 Hz (+8.00 dB) | 100.00 Hz (**+3.00 dB**) | **+16.00 dB** |
| **31.2%** (Low) | 55.00 Hz | 120.00 Hz (**+4.00 dB**) | 200.00 Hz (-2.00 dB) | 8000.00 Hz (+3.00 dB) | 100.00 Hz (**+2.50 dB**) | **+6.50 dB** |
| **56.2%** (Medium) | 55.00 Hz | 100.00 Hz (**+3.00 dB**) | 200.00 Hz (-2.00 dB) | 8000.00 Hz (+1.50 dB) | 100.00 Hz (**+1.50 dB**) | **+4.50 dB** |
| **81.2%** (Loud) | 70.00 Hz | 100.00 Hz (-4.00 dB) | 230.00 Hz (-1.50 dB) | 8000.00 Hz (-3.00 dB) | 115.00 Hz (-2.00 dB) | -6.00 dB |


### Master Volume & Balance (`mvol`, `mmut`)
- **Position:** Inserted between `VarEQ` and `Comp` (`leftGain` / `rightGain` → `leftBalance` / `rightBalance`), scaling signal level into the downstream dynamic protection stages (`Comp`, `Buzz`, `ControlFreakLF/HF`, and `SpeakerProtect`).

### Per-Channel Driver Corrective EQ (`Tone3`)
Grouped by physical driver (retaining original preset slot numbers). Left and right enclosures use distinct corrective curves to compensate for asymmetric internal chassis volumes (logic board vs. battery placement):

| Slot | Target Channel | Filter Type | Frequency | Q | Gain |
| :--- | :--- | :--- | ---: | ---: | ---: |
| 25 | `FL (Ch0)` | Peaking (Bell) | 472.00 Hz | 3.556 | +5.50 dB |
| 22 | `FL (Ch0)` | Peaking (Bell) | 1750.00 Hz | 1.850 | -13.20 dB |
| 23 | `FL (Ch0)` | Peaking (Bell) | 3450.00 Hz | 2.829 | -8.94 dB |
| 21 | `FL (Ch0)` | Peaking (Bell) | 4297.00 Hz | 2.836 | +8.24 dB |
| 24 | `FL (Ch0)` | Peaking (Bell) | 5450.00 Hz | 3.592 | -4.50 dB |
| 20 | `FL (Ch0)` | Peaking (Bell) | 9250.00 Hz | 2.376 | -8.12 dB |
| 31 | `FR (Ch1)` | Peaking (Bell) | 3070.00 Hz | 2.468 | -2.83 dB |
| 30 | `FR (Ch1)` | Peaking (Bell) | 3500.00 Hz | 3.000 | +3.30 dB |
| 28 | `FR (Ch1)` | Peaking (Bell) | 4325.34 Hz | 1.910 | -11.95 dB |
| 29 | `FR (Ch1)` | Peaking (Bell) | 10900.00 Hz | 3.000 | -6.50 dB |
| 8 | `RL (Ch2)` | Peaking (Bell) | 355.00 Hz | 1.039 | +2.64 dB |
| 6 | `RL (Ch2)` | Peaking (Bell) | 375.00 Hz | 2.848 | +7.33 dB |
| 9 | `RL (Ch2)` | Peaking (Bell) | 580.00 Hz | 1.535 | -4.04 dB |
| 7 | `RL (Ch2)` | Peaking (Bell) | 714.00 Hz | 2.500 | +7.25 dB |
| 10 | `RL (Ch2)` | Peaking (Bell) | 810.00 Hz | 2.268 | -3.02 dB |
| 12 | `RL (Ch2)` | Peaking (Bell) | 950.00 Hz | 3.039 | -16.61 dB |
| 11 | `RL (Ch2)` | Peaking (Bell) | 1000.00 Hz | 0.620 | -10.26 dB |
| 15 | `RR (Ch3)` | Peaking (Bell) | 120.00 Hz | 2.200 | -1.45 dB |
| 14 | `RR (Ch3)` | Peaking (Bell) | 437.00 Hz | 1.220 | +6.17 dB |
| 18 | `RR (Ch3)` | Peaking (Bell) | 650.00 Hz | 2.756 | -20.53 dB |
| 26 | `RR (Ch3)` | Peaking (Bell) | 730.00 Hz | 3.421 | +3.50 dB |
| 17 | `RR (Ch3)` | Peaking (Bell) | 1120.00 Hz | 1.612 | +9.06 dB |
| 13 | `RR (Ch3)` | Peaking (Bell) | 2000.00 Hz | 1.640 | -11.30 dB |
| 5 | `RR (Ch3)` | High-Pass | 2120.00 Hz | 0.620 | +0.00 dB |
| 19 | `RR (Ch3)` | Low-Pass | 2360.00 Hz | 0.450 | +0.00 dB |
| 27 | `RR (Ch3)` | Low-Pass | 2430.00 Hz | 3.000 | +0.00 dB |
| ~~1~~ | ~~None *(Disabled)*~~ | ~~Notch~~ | ~~1006.58 Hz~~ | ~~671.053~~ | ~~-2.66 dB~~ |
| ~~2–4~~ | ~~All 4 Channels *(Bypassed)*~~ | ~~LPF / HPF~~ | ~~49.68 / 18000 / 2000 Hz~~ | ~~19.5–11098~~ | ~~+0.00 dB~~ |
| ~~16~~ | ~~`RL/RR (Ch2–3, Disabled)`~~ | ~~Peaking (Bell)~~ | ~~250.00 Hz~~ | ~~2.100~~ | ~~+3.06 dB~~ |

### 4-Band Dynamic Compressor (`Comp`)
- **Crossovers (LR4):** `180.1849 Hz` | `1147.3245 Hz` | `6794.8140 Hz` | **Master Output Trim:** `-3.00 dB`

| Band | Frequency Range | Threshold | Ratio | Attack / Release | Makeup Gain |
| :--- | :--- | ---: | ---: | ---: | ---: |
| Band 1 (Low) | < 180.1849 Hz | -22.4602 dBFS | 3.4:1 | 3.28 ms / 50.0 ms | **+3.00 dB** |
| Band 2 (Low-Mid) | 180.1849 – 1147.3245 Hz | -15.8771 dBFS | 2.8:1 | 0.06 ms / 50.0 ms | +0.00 dB |
| Band 3 (Presence) | 1147.3245 – 6794.8140 Hz | -15.0397 dBFS | 1.6:1 | 0.08 ms / 50.0 ms | **+1.10 dB** |
| Band 4 (Air) | > 6794.8140 Hz | -15.1330 dBFS | 1.8:1 | 1.08 ms / 50.0 ms | **+1.00 dB** |

### Anti-Rattle Low-End Limiter (`Buzz` on `RL / RR`)
Wired directly ahead of `ControlFreakLF` (`EQJoinLF -> Buzz -> ControlFreakLF`) with a `22.4240 ms` envelope time constant (`5` sub-bands; upper split references at `1282.97`, `1636.31`, `3308.89`, `4925.60`, and `10000.00 Hz`):

| Sub-Band | Center / Cutoff | Threshold | Ratio |
| :--- | ---: | ---: | ---: |
| Low-Excursion Guard | 93.7456 Hz | -6.1823 dBFS | 7.57:1 |
| Mid-Bass Guard | 121.0719 Hz | -8.1571 dBFS | 1.46:1 |
| Upper-Bass Guard | 186.1645 Hz | -8.7953 dBFS | 1.00:1 |

### Pair 2-Way Crossover & Dynamic Band Controllers (`ControlFreakLF` & `ControlFreakHF` / `cfrk`)
Executes the symmetric 2-way active split (`ControlFreakLF` `< ~2.25 kHz` on `RL / RR`; `ControlFreakHF` `> ~2.25 kHz` on `FL / FR`) and per-band dynamic excursion/sibilance limiting downstream of `mvol`:

| Controller Pair | Active Role | Envelope Hold | Ratio Weighting | Dynamic Detector Curves |
| :--- | :--- | ---: | ---: | :--- |
| `ControlFreakLF` (`RL / RR`) | Woofer Pair (`< ~2.25 kHz`) | 0.0 ms | 1.00 | 18 sub-band dynamic cells (`20.0 ms` attack, `0.10 ms` release) |
| `ControlFreakHF` (`FL / FR`) | Tweeter Pair (`> ~2.25 kHz`) | 29.0 ms | 0.50 | Identical 18 sub-band curves with HF sibilance/breakup hold |

### Tweeter Time-Alignment Delay (`Delay` / `cdly` on `FL / FR`)
Compensates for physical acoustic path-length differences between the outer tweeter pair (`FL`, `FR`) and inner woofer pair (`RL`, `RR`) ahead of `ControlFreakHF`:

| Target Channel | Delay Time | Purpose |
| :--- | ---: | :--- |
| `FL` (`Ch0` / Outer Left) | 0.104 ms | Acoustic arrival alignment with `RL` (`Ch2`) |
| `FR` (`Ch1` / Outer Right) | 0.145 ms | Acoustic arrival alignment with `RR` (`Ch3`) |

### Thermal & Excursion Driver Protection (`SpeakerProtect` / `atsp` → `Ramp` → `CS4208`)
Final hardware protection stage modeling voice-coil temperature and cone excursion ahead of the `Ramp` block and Cirrus Logic `CS4208` output:

| Driver Pair | Active Role | Voice-Coil Thermal Limit | Primary Resonance (`f0`) | Upper Reference / Protection Ceilings |
| :--- | :--- | ---: | ---: | :--- |
| `LF` (`RL / RR`) | Inner Woofers | 115.0 °C | 391.0 Hz | Dual excursion/thermal guard thresholds (`5.5` / `76.0`) |
| `HF` (`FL / FR`) | Outer Tweeters | — | — | High-frequency protection thresholds (`12.0` / `8.0`) up to `5000.0 Hz` |

---

## 4. Dual-Microphone Array DSP (`builtin_microphone_general.dspg`)

> **Hardware Capture Topology (`numChansIn = 3` vs. 2 Physical Mics):**
> The 12-inch MacBook has **2 physical MEMS microphones** along the left edge (`Ch 0` Front/Primary Mic, `Ch 1` Rear/Secondary Mic). On the `CS4208` codec, `NID 0x19` (`0x90a60100`, `[Fixed] Int Mic`) routes to stereo `ADC1` (`NID 0x06`), while `NID 0x1a`, `0x1b`, and `0x1c` are physically unconnected (`0x400000f0`, `[N/A]`). macOS `AppleHDA` appends a 3rd software reference channel (`Ch 2`) to feed `BeamItFD`'s second input bus. On Linux, `macbook12-audio-driver` exposes the 2 physical mics directly (`front-left,front-right` stereo capture).

```text
Hardware Capture (3ch CoreAudio Stream: Ch0=Mic1, Ch1=Mic2, Ch2=Software Ref)
  └─► dcBlocker (80.0 Hz HPF, 3ch)
  └─► reblocker (480-sample frame alignment, 3ch)
  └─► micSense (`aufx sens`: per-channel spectral noise reduction, -9 / -12 dB)
  └─► preDSPGain (+34.0 dB pre-FFT mic boost)
  └─► ANALY_MIC (Time -> Frequency FFT domain, 3ch)
  └─► BF (`aufx bmfd` BeamItFD: 3,000–10,000 Hz spatial window, -60 dB off-axis floor, 500 ms adapt -> 1ch)
  └─► SYNTH_bfOut (Frequency -> Time iFFT synthesis, 1ch mono)
  └─► ToneMeister (`aufx tmst`: 110 Hz +3.0 dB shelf, 18.5 kHz -22.0 dB cut)
  └─► userGain (`mvol`, `mmut`) -> Mono System Input (1ch)
```

### Mic Analytical Corrective EQ (`ToneMeister`)

| Band | Filter Type | Frequency | Q | Gain |
| :--- | :--- | ---: | ---: | ---: |
| ~~1~~ | ~~Low-Pass *(Bypassed `Q = 666.667`)*~~ | ~~40.00 Hz~~ | ~~666.667~~ | ~~+0.00 dB~~ |
| 2 | Shelf (`type = 11`) | 110.00 Hz | 0.707 | +3.00 dB |
| 3 | Peaking (Bell) | 18500.00 Hz | 1.410 | -22.00 dB |

### Verified Linux Hardware Geometry & Channel Mapping (`MacBook10,1` / `CS4208`)
- **Physical Placement:** Dual MEMS pinholes (`0.5 mm` diameter) along the **right-hand chassis edge**, ordered from display hinge to palm-rest edge as: `hinge → 3.5 mm TRRS jack → rear mic → front mic → front deck edge`.
- **Element Spacing & Transit Delay:** **`13.5 mm`** center-to-center spacing, yielding an endfire acoustic transit delay of $\tau = 13.5\text{ mm} / 343,000\text{ mm/s} = 0.03936\text{ ms}$ ($\approx 1.74\text{ samples}$ at `44.1 kHz`, modeled via an `8.2 kHz` `Q=0.65` fractional allpass filter).
- **Linux Capture Channel Map (`alsa_input.pci-0000_00_1f.3.analog-stereo`):** **`FL` (`Ch 0`) = Front Pinhole** (closer to palm rest), **`FR` (`Ch 1`) = Rear Pinhole** (closer to hinge).
- **ALSA Hardware PGA Staging:** `Internal Mic Boost = +20.00 dB` (step 2/2) + `Capture = +12.00 dB` (63/63) + `Digital = 0.00 dB` (`+32.00 dB` total codec gain prior to PipeWire `0.0 dB` unity `Pre-Gain`).

---

## 5. Apple Platform Tuning Directories (`AID5` vs. `AID22` vs. `AID23`)

A byte-level and IEEE-754 parameter audit across all three macOS Ventura `D20` tuning directories confirms exact acoustic parity across all three 12-inch Retina MacBook generations, with only minor board-ID and microphone pre-gain differences:

| Tuning Directory | Target Hardware Model(s) | Speaker DSP (`Tone1`–`Tone3`, `VarEQ`, `VirtBass`, `Comp`, `Delay`, `SpeakerProtect`) | Speaker Graph `freakJoin` Order | Mic `preDSPGain` | Mic `ToneMeister` EQ |
| :--- | :--- | :--- | :--- | ---: | :--- |
| **`AID5`** | `MacBook8,1` (Early 2015, Broadwell) | **100% Identical** filter coefficients (`-31.75 dB` initial `leftGain`/`rightGain`) | `[LT, RT, LW, RW]` (`;new LT RT LW RW`) | **+44.0 dB** | `-6.0 dB` notch @ `15.84 kHz` |
| **`AID22`** | `MacBook9,1` (2016) & `MacBook10,1` (2017) | **100% Identical** filter coefficients (`-22.00 dB` initial `leftGain`/`rightGain`) | `[LW, RW, LT, RT]` (`;back to LW RW LT RT`) | **+34.0 dB** | `+3.0 dB` shelf @ `110 Hz` + `-22.0 dB` notch @ `18.5 kHz` |
| **`AID23`** | `MacBook10,1` (2017 Board Variant) | **Byte-for-Byte Identical to `AID22`** | **Identical to `AID22`** | **+34.0 dB** | **Byte-for-Byte Identical to `AID22`** |

### Key Takeaways for Linux (`macbook12-audiodsp`)
- **`AID22` vs. `AID23`:** Every `.dspg` graph, `.austrip` effect strip, `BeamItFD` steering matrix, and `micSense` noise profile in `AID23` is **100% byte-for-byte identical** to `AID22`; only the `aid22-*` / `aid23-*` filename prefixes and `.propstrip` path strings differ to match Apple's `AppleHDA` board-ID lookup table.
- **`AID5` (`MacBook8,1`) Compatibility:** All speaker crossover, cavity EQ (`Tone3`), dynamic loudness (`VarEQ`), and protection parameters match `AID22`/`AID23` identically. On the microphone path, `AID5` uses the exact same `FL = Front`, `FR = Rear` channel polarity and `0°` endfire steering (`Azimuth = 0.0`, `Elevation = 90.0`, `Distance = 1.0`), retaining Apple's Early 2015 EVT prototype `ToneMeister` tuning (`D20 TM EVT ANALYTICAL EQ MOD with F0 more 6k` — unvoiced flat low end with `+44.0 dB` pre-gain) that Apple never updated to the 2016 `AID22` production mic curve (`+3.0 dB` `110 Hz` warmth shelf + `18.5 kHz` notch + `+34.0 dB` pre-gain).

