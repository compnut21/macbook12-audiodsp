# Apple macOS `coreaudiod` 12-inch Retina MacBook DSP Reference (`MacBook8,1` / `MacBook9,1` / `MacBook10,1`)

Complete DSP architecture and decoded filter parameters extracted from macOS Ventura (`/System/Library/Audio/Tunings/`), covering the 4-channel Cirrus Logic `CS4208` speaker array and dual-microphone capture path.

> **Provenance & Model Identifiers:** All signal graphs, filter coefficients, channel bitmasks, and protection thresholds in this reference were decoded directly from macOS Ventura's `/System/Library/Audio/Tunings/` plain-text `.dspg` graphs and IEEE-754 binary `.austrip` / `.plist` presets, cross-checked against `CS4208` HDA widget pin configurations. Internally, Apple refers to the 12-inch Retina MacBook audio platform as **`D20`**, organized into tuning directories **`AID5`** (`MacBook8,1`), **`AID22`** (`MacBook9,1` / `MacBook10,1`), and **`AID23`** (`MacBook10,1` variant)—all three share identical speaker filter parameters.

---

## 1. Hardware Topology & Channel Mapping

- **Physical Speaker Layout (Left → Right across keyboard deck):** **`FL`** (Outer Left), **`RL`** (Inner Left), **`RR`** (Inner Right), **`FR`** (Outer Right).
- **Virtual 2-Way Active Architecture:** All four physical transducers are identical full-range micro-drivers. macOS assigns **`RL` / `RR`** to a low-frequency (`LF` woofer) role and **`FL` / `FR`** to a high-frequency (`HF` tweeter) role via `Tone3` crossover filtering to prevent Doppler intermodulation.
- **Raw `CS4208` Hardware TDM Slots (`0, 1, 2, 3`):** `0 = FL (Outer L)`, `1 = RR (Inner R)`, `2 = RL (Inner L)`, `3 = FR (Outer R)`.
- **Linux PipeWire / ALSA `analog-surround-40` Map:** `[ FL, FR, RL, RR ]` (remapped from TDM slots by `macbook12-audio-driver`).

---

## 2. Speaker Signal Chain (`builtin_speaker_out.dspg`)

```text
Stereo Input (2ch: L, R)
  └─► NFP -> Norm -> Tone1 -> VirtBass -> Tone2 -> VarEQ
  └─► split -> leftGain / rightGain (`mvol`, `mmut`) -> leftBalance / rightBalance -> join
  └─► Comp (4-Band Dynamic Compressor: 180.18 Hz | 1147.32 Hz | 6794.81 Hz)
  └─► EQSplit (2ch -> 4ch: Ch0=L, Ch1=R, Ch2=L, Ch3=R) -> Tone3 (4ch Per-Driver EQ)
  └─► toneSplit -> Virtual 2-Way Pair Routing:
        ├─► Virtual Woofer Pair (LW = Ch2, RW = Ch3) -> Buzz -> ControlFreakLF ──┐
        └─► Virtual Tweeter Pair (LT = Ch0, RT = Ch1) -> Delay (0.145 ms) -> ControlFreakHF ─┴─► freakJoin
  └─► SpeakerProtect (4ch) -> Ramp -> CS4208 Hardware Output
```

### Graph & AudioUnit Notes
- **Stereo / Spatial Processing:** Crosstalk cancellation (`box XTC` / `aufx axtc`) is commented out in `builtin_speaker_out.dspg`, and `AU/aid22-aumx-3dem-appl.aupreset` (Spatial Audio mixer) is not wired into the speaker graph. `builtin_speaker_out_general.austrip`, `_general_0.austrip`, and `_general_3.austrip` are byte-for-byte identical.
- **`ControlFreakLF` & `ControlFreakHF` (`cfrk`):** Per-pair dynamic band-energy controllers (`LF` on `RL/RR`, `HF` on `FL/FR`). Both 1,748-byte presets share identical dynamic detector/limiter curves (`w[12]=10.0`, `w[14]=20.0`, `w[16]=0.50`, `w[20]=100.0`, `w[22]=1500.0`, `w[24]=8000.0`) and differ only in two envelope weighting parameters (`word[10]: LF=0.0, HF=0.0290`; `word[18]: LF=1.0, HF=0.5000`).
- **`Norm` (`ldnm`):** Target `-12.0 dB`, Ratio `3.0:1`, Attack `5.56 ms`, Release `100.0 ms`, Max Gain `10.0 dB`, Detector HPF `55.0 Hz`, Floor `-20.0 dB`.

---

## 3. Volume-Variable Dynamic EQ (`VarEQ`)

Decoded from `VarEQ` (`vrq2`, 8 bands per volume anchor):

| Volume Anchor | Band 0 (`HPF`) | Band 1 (`Low-Shelf`, `Q=2.0`) | Band 2 (`Bell`) | Band 5 (`High-Shelf`) | Band 6 (`Low Bell`) | Combined Low-End Lift |
| :--- | ---: | :--- | :--- | :--- | :--- | ---: |
| **6.2%** (Whisper) | `55 Hz` | `200 Hz` **`+13.0 dB`** | OFF | `8000 Hz` `+8.0 dB` | `100 Hz` **`+3.0 dB`** (`Q=1.45`) | **`+16.0 dB`** |
| **31.2%** (Low) | `55 Hz` | `120 Hz` **`+4.0 dB`** | `200 Hz` `-2.0 dB` | `8000 Hz` `+3.0 dB` | `100 Hz` **`+2.5 dB`** (`Q=1.45`) | **`+6.5 dB`** |
| **56.2%** (Medium) | `55 Hz` | `100 Hz` **`+3.0 dB`** | `200 Hz` `-2.0 dB` | `8000 Hz` `+1.5 dB` | `100 Hz` **`+1.5 dB`** (`Q=1.45`) | **`+4.5 dB`** |
| **81.2%** (Loud) | `70 Hz` | `100 Hz` `-4.0 dB` | `230 Hz` `-1.5 dB` | `8000 Hz` `-3.0 dB` | `115 Hz` `-2.0 dB` | `-6.0 dB` (Headroom) |

---

## 4. Speaker Processing Stages & Filter Tables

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
| ~~7–12~~ | ~~Peaking *(Disabled `en=0`)*~~ | ~~260 / 1007 / 770 / 7049 / 787 / 9296~~ | ~~0.10–1155~~ | ~~-2.50 to +3.28~~ |

### Per-Channel Driver Corrective EQ (`Tone3`)
Each slot carries an IEEE-754 channel bitmask (`1 = Ch0 [LT / FL]`, `2 = Ch1 [RT / FR]`, `4 = Ch2 [LW / RL]`, `8 = Ch3 [RW / RR]`, `15 = All 4 channels`). Left and right enclosures use distinct corrective curves to compensate for asymmetric internal chassis volumes (logic board vs. battery placement):

| Slot | Channel Mask | Filter Type | Frequency (Hz) | Q | Gain (dB) |
| :--- | :--- | :--- | ---: | ---: | ---: |
| ~~1~~ | ~~`0` (None / Disabled)~~ | ~~Notch~~ | ~~1006.58~~ | ~~671.053~~ | ~~-2.66~~ |
| ~~2–4~~ | ~~`15` (All 4ch — Bypassed `Q >= 19.5`)~~ | ~~LPF / HPF~~ | ~~49.68 / 18k / 2k~~ | ~~19.5–11k~~ | ~~+0.00~~ |
| 5 | `8` (`Ch3`: RW / RR) | High-Pass | 2120.00 | 0.620 | +0.00 |
| 6 | `4` (`Ch2`: LW / RL) | Peaking (Bell) | 375.00 | 2.848 | +7.33 |
| 7 | `4` (`Ch2`: LW / RL) | Peaking (Bell) | 714.00 | 2.500 | +7.25 |
| 8 | `4` (`Ch2`: LW / RL) | Peaking (Bell) | 355.00 | 1.039 | +2.64 |
| 9 | `4` (`Ch2`: LW / RL) | Peaking (Bell) | 580.00 | 1.535 | -4.04 |
| 10 | `4` (`Ch2`: LW / RL) | Peaking (Bell) | 810.00 | 2.268 | -3.02 |
| 11 | `4` (`Ch2`: LW / RL) | Peaking (Bell) | 1000.00 | 0.620 | -10.26 |
| 12 | `4` (`Ch2`: LW / RL) | Peaking (Bell) | 950.00 | 3.039 | -16.61 |
| 13 | `8` (`Ch3`: RW / RR) | Peaking (Bell) | 2000.00 | 1.640 | -11.30 |
| 14 | `8` (`Ch3`: RW / RR) | Peaking (Bell) | 437.00 | 1.220 | +6.17 |
| 15 | `8` (`Ch3`: RW / RR) | Peaking (Bell) | 120.00 | 2.200 | -1.45 |
| ~~16~~ | ~~`12` (`Ch2,Ch3` — Disabled)~~ | ~~Peaking (Bell)~~ | ~~250.00~~ | ~~2.100~~ | ~~+3.06~~ |
| 17 | `8` (`Ch3`: RW / RR) | Peaking (Bell) | 1120.00 | 1.612 | +9.06 |
| 18 | `8` (`Ch3`: RW / RR) | Peaking (Bell) | 650.00 | 2.756 | -20.53 |
| 19 | `8` (`Ch3`: RW / RR) | Low-Pass | 2360.00 | 0.450 | +0.00 |
| 20 | `1` (`Ch0`: LT / FL) | Peaking (Bell) | 9250.00 | 2.376 | -8.12 |
| 21 | `1` (`Ch0`: LT / FL) | Peaking (Bell) | 4297.00 | 2.836 | +8.24 |
| 22 | `1` (`Ch0`: LT / FL) | Peaking (Bell) | 1750.00 | 1.850 | -13.20 |
| 23 | `1` (`Ch0`: LT / FL) | Peaking (Bell) | 3450.00 | 2.829 | -8.94 |
| 24 | `1` (`Ch0`: LT / FL) | Peaking (Bell) | 5450.00 | 3.592 | -4.50 |
| 25 | `1` (`Ch0`: LT / FL) | Peaking (Bell) | 472.00 | 3.556 | +5.50 |
| 26 | `8` (`Ch3`: RW / RR) | Peaking (Bell) | 730.00 | 3.421 | +3.50 |
| 27 | `8` (`Ch3`: RW / RR) | Low-Pass | 2430.00 | 3.000 | +0.00 |
| 28 | `2` (`Ch1`: RT / FR) | Peaking (Bell) | 4325.34 | 1.910 | -11.95 |
| 29 | `2` (`Ch1`: RT / FR) | Peaking (Bell) | 10900.00 | 3.000 | -6.50 |
| 30 | `2` (`Ch1`: RT / FR) | Peaking (Bell) | 3500.00 | 3.000 | +3.30 |
| 31 | `2` (`Ch1`: RT / FR) | Peaking (Bell) | 3070.00 | 2.468 | -2.83 |

### 4-Band Dynamic Compressor (`Comp`)
- **Crossovers (LR4):** `180.1849 Hz` | `1147.3245 Hz` | `6794.8140 Hz` | **Master Output Trim:** `-3.00 dB`

| Band | Frequency Range | Threshold (dBFS) | Ratio | Makeup Gain |
| :--- | :--- | ---: | ---: | ---: |
| Band 1 (Low) | `< 180.1849 Hz` | -22.4602 dB | 3.4:1 | **+3.00 dB** |
| Band 2 (Low-Mid) | `180.1849 – 1147.3245 Hz` | -15.8771 dB | 2.8:1 | +0.00 dB |
| Band 3 (Presence) | `1147.3245 – 6794.8140 Hz` | -15.0397 dB | 1.6:1 | **+1.10 dB** |
| Band 4 (Air) | `> 6794.8140 Hz` | -15.1330 dB | 1.8:1 | **+1.00 dB** |

### Anti-Rattle Low-End Limiter (`Buzz` on `RL / RR`)
Wired directly ahead of `ControlFreakLF` (`EQJoinLF -> Buzz -> ControlFreakLF`) with a `22.4240 ms` envelope time constant (`5` sub-bands; upper split references at `1282.97`, `1636.31`, `3308.89`, `4925.60`, and `10000.00 Hz`):

| Sub-Band | Center / Cutoff Frequency | Threshold (dBFS) | Ratio |
| :--- | ---: | ---: | ---: |
| Low-Excursion Guard | `93.7456 Hz` | -6.1823 dB | 7.57:1 |
| Mid-Bass Guard | `121.0719 Hz` | -8.1571 dB | 1.46:1 |
| Upper-Bass Guard | `186.1645 Hz` | -8.7953 dB | 1.00:1 |

### Driver Protection & Time Alignment (`SpeakerProtect` & `Delay`)
- **Woofer Pair (`LF` / `RL, RR`):** Voice-coil thermal limit `115.0°C` (`w[42]`), driver resonance `f0 = 391.0 Hz` (`w[16]`), protection thresholds `5.5` (`w[14]`) / `76.0` (`w[18]`).
- **Tweeter Pair (`HF` / `FL, FR`):** High-frequency protection thresholds `12.0` (`w[56]`) / `8.0` (`w[58]`), upper reference `5000.0 Hz` (`w[74]`).
- **Time-Alignment Delay (`Delay`):** `0.104 ms` (`Ch0 / LT`) and `0.145 ms` (`Ch1 / RT`).

---

## 5. Dual-Microphone Array DSP (`builtin_microphone_general.dspg`)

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

| Band | Filter Type | Frequency (Hz) | Q | Gain (dB) |
| :--- | :--- | ---: | ---: | ---: |
| ~~1~~ | ~~Low-Pass *(Bypassed `Q = 666.667`)*~~ | ~~40.00~~ | ~~666.667~~ | ~~+0.00~~ |
| 2 | Shelf (`type = 11`) | 110.00 | 0.707 | +3.00 |
| 3 | Peaking (Bell) | 18500.00 | 1.410 | -22.00 |
