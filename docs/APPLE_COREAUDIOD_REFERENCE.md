# Apple macOS `coreaudiod` 12-inch Retina MacBook DSP Reference (`MacBook8,1` / `MacBook9,1` / `MacBook10,1`)

Human-readable DSP architecture and decoded filter parameters extracted from macOS Ventura (`/System/Library/Audio/Tunings/` — Apple internal codename `D20`, 4-channel CS4208 + dual-mic array).
Physical driver order (left -> right across keyboard deck): **`FL` (Outer Left), `RL` (Inner Left), `RR` (Inner Right), `FR` (Outer Right)**.

> **Hardware Topology & Channel Order Notes:**
> - **Identical Full-Range Drivers:** All four physical transducers are identical full-range micro-drivers; macOS runs them in a **virtual 2-way active role** (`LF` woofer role vs. `HF` tweeter role) via `Tone3` crossover filters to prevent Doppler intermodulation.
> - **Raw CS4208 Hardware TDM Slots (`0, 1, 2, 3`):** `0 = FL (Outer L)`, `1 = RR (Inner R)`, `2 = RL (Inner L)`, `3 = FR (Outer R)`.
> - **Linux PipeWire / ALSA `analog-surround-40` Map:** `[ FL, FR, RL, RR ]` (kernel driver remaps TDM slots to standard surround order).

---

## 1. Signal Chain Overview (`builtin_speaker_out.dspg`)

Exact verified signal topology from `AID22/DSP/Graphs/builtin_speaker_out.dspg` (plus verification status of binary `.aupreset` blocks):

- **Verified from plain-text `.dspg` & IEEE-754 float headers:** Graph node order, 2ch -> 4ch `EQSplit`, `Tone1`, `Tone2`, `Tone3` per-channel bitmasks (`1=Ch0 [LT/FL]`, `2=Ch1 [RT/FR]`, `4=Ch2 [LW/RL]`, `8=Ch3 [RW/RR]`), `Comp` crossovers/thresholds/ratios, `VirtBass` frequencies, `Delay` (`0.145 ms`), `SpeakerProtect` limits.
- **Verified stereo/spatial status (`AID22`):** Crosstalk cancellation (`box XTC` / `aufx axtc`) is commented out in `builtin_speaker_out.dspg`; `AU/aid22-aumx-3dem-appl.aupreset` (Spatial Audio mixer) is not wired into `builtin_speaker_out.dspg`; `builtin_speaker_out_general.austrip`, `_general_0.austrip`, and `_general_3.austrip` are identical (`True`).
- **Verified `ControlFreakLF` vs. `ControlFreakHF` (`cfrk`) binary diff:** Only 2 float parameters differ across all 1,748 bytes (`word[10]: LF=0.0, HF=0.0290`; `word[18]: LF=1.0, HF=0.5000`); no static biquad EQ tables exist inside `cfrk`.
- **Verified `Norm` (`ldnm`), `Buzz` (`buzk`), `Tone1`/`Tone2` (`tmst`), and `Delay` (`cdly`) parameters (`AID22`):**
  - `Norm`: Target `-12.0 dB`, Ratio `3.0:1`, Attack `5.56 ms`, Release `100.0 ms`, Max Gain `10.0 dB`, Detector HPF `55.0 Hz`, Floor `-20.0 dB`.
  - `Buzz` (LF anti-rattle detector on `RL/RR`): Band thresholds at `93.75 Hz` (`-6.18 dB`, `7.57:1`), `121.07 Hz` (`-8.16 dB`, `1.46:1`), and `186.16 Hz` (`-8.80 dB`), time constant `22.42 ms`.
  - `Delay` (`cdly`): `0.104 ms` (`Ch0 / LT`) and `0.145 ms` (`Ch1 / RT`).
- **Verified `SpeakerProtect` (`atsp`) & `Delay` (`cdly`) parameters (`AID22`):** `LF` thermal ceiling `115.0°C` (`w[42]`), driver resonance `f0 = 391.0 Hz` (`w[16]`), excursion/limit thresholds (`w[14]=5.5`, `w[18]=76.0`); `HF` thermal/excursion thresholds (`w[56]=12.0`, `w[58]=8.0`, `w[66]=20.0`, `w[74]=5000.0 Hz`); `Delay` = `0.104 ms` (`Ch0/LT`) and `0.145 ms` (`Ch1/RT`).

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

---

## 2. Volume-Variable Dynamic EQ (`VarEQ` — Verified `AID22` 4-Anchor Table)

Decoded directly from `AID22/DSP/Strips/builtin_speaker_out_general.austrip` (`VarEQ` `vrq2`, 8 bands per volume anchor):

| Volume Anchor | Band 0 (`HPF`) | Band 1 (`Low-Shelf`, `Q=2.0`) | Band 2 (`Bell`) | Band 5 (`High-Shelf`) | Band 6 (`Low Bell`) | Combined Low-End Lift |
| :--- | ---: | :--- | :--- | :--- | :--- | ---: |
| **6.2%** (Whisper) | `55 Hz` | `200 Hz` **`+13.0 dB`** | OFF | `8000 Hz` `+8.0 dB` | `100 Hz` **`+3.0 dB`** (`Q=1.45`) | **`+16.0 dB`** |
| **31.2%** (Low) | `55 Hz` | `120 Hz` **`+4.0 dB`** | `200 Hz` `-2.0 dB` | `8000 Hz` `+3.0 dB` | `100 Hz` **`+2.5 dB`** (`Q=1.45`) | **`+6.5 dB`** |
| **56.2%** (Medium) | `55 Hz` | `100 Hz` **`+3.0 dB`** | `200 Hz` `-2.0 dB` | `8000 Hz` `+1.5 dB` | `100 Hz` **`+1.5 dB`** (`Q=1.45`) | **`+4.5 dB`** |
| **81.2%** (Loud) | `70 Hz` | `100 Hz` `-4.0 dB` | `230 Hz` `-1.5 dB` | `8000 Hz` `-3.0 dB` | `115 Hz` `-2.0 dB` | `-6.0 dB` (Headroom) |

---

## 3. 12-inch Retina MacBook (`MacBook8,1` / `MacBook9,1` / `MacBook10,1` — Unified `D20` Tuning)

> **Model Parity Verified (`AID5` vs. `AID22` vs. `AID23`):** All three `D20` speaker tuning archives (`MacBook8,1`, `MacBook9,1`, and `MacBook10,1`) share identical `VirtBass`, `Tone1`, `Tone2`, `Tone3`, `Comp`, `Delay`, and `SpeakerProtect` parameters.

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

### Per-Channel Driver Corrective EQ (`Tone3` — Verified `AID22` Channel Masks)
Each slot carries an IEEE-754 channel bitmask (`1=Ch0 [LT/FL]`, `2=Ch1 [RT/FR]`, `4=Ch2 [LW/RL]`, `8=Ch3 [RW/RR]`, `15=All 4ch`). Left and right enclosures have distinct corrective bands due to asymmetric internal chassis volumes (logic board vs. battery placement):

| Slot | Channel Mask | Filter Type | Frequency (Hz) | Q | Gain (dB) |
| :--- | :--- | :--- | ---: | ---: | ---: |
| ~~1~~ | ~~`0` (None / Disabled)~~ | ~~Notch~~ | ~~1006.58~~ | ~~671.053~~ | ~~-2.66~~ |
| 2–4 | `15` (All 4ch — Bypassed `Q >= 19.5`) | LPF / HPF | 49.68 / 18k / 2k | 19.5–11k | +0.00 |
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

### 4-Band Dynamic Compressor (`Comp` — Verified `AID22` `mstk` Dump)
- **Crossovers (LR4):** `180.1849 Hz` | `1147.3245 Hz` | `6794.8140 Hz` | **Master Output Trim:** `-3.00 dB`

| Band | Frequency Range | Threshold (dBFS) | Ratio | Makeup Gain |
| :--- | :--- | ---: | ---: | ---: |
| Band 1 (Low) | `< 180.1849 Hz` | -22.4602 dB | 3.4:1 | **+3.00 dB** |
| Band 2 (Low-Mid) | `180.1849 – 1147.3245 Hz` | -15.8771 dB | 2.8:1 | +0.00 dB |
| Band 3 (Presence) | `1147.3245 – 6794.8140 Hz` | -15.0397 dB | 1.6:1 | **+1.10 dB** |
| Band 4 (Air) | `> 6794.8140 Hz` | -15.1330 dB | 1.8:1 | **+1.00 dB** |

### Anti-Rattle Low-End Limiter (`Buzz` — Verified `AID22` `buzk` Dump on `RL / RR`)
Wired directly ahead of `ControlFreakLF` (`EQJoinLF -> Buzz -> ControlFreakLF`) with `22.4240 ms` envelope time constant (`w[8] = 5.0` bands, upper split references at `1282.97`, `1636.31`, `3308.89`, `4925.60`, and `10000.00 Hz`):

| Sub-Band | Center / Cutoff Frequency | Threshold (dBFS) | Ratio |
| :--- | ---: | ---: | ---: |
| Low-Excursion Guard | `93.7456 Hz` | -6.1823 dB | 7.57:1 |
| Mid-Bass Guard | `121.0719 Hz` | -8.1571 dB | 1.46:1 |
| Upper-Bass Guard | `186.1645 Hz` | -8.7953 dB | 1.00:1 |

### Driver Protection & Time Alignment (`SpeakerProtect` & `Delay` — Verified `AID22` `atsp` / `cdly`)
- **Woofer Pair Role (`LF` / `RL, RR`):** Voice-coil thermal limit `115.0°C` (`w[42]`), enclosure/driver resonance `f0 = 391.0 Hz` (`w[16]`), protection thresholds `5.5` (`w[14]`) / `76.0` (`w[18]`)
- **Tweeter Pair Role (`HF` / `FL, FR`):** High-frequency protection thresholds `12.0` (`w[56]`) / `8.0` (`w[58]`), upper reference `5000.0 Hz` (`w[74]`)
- **Time-Alignment Delay (`Delay`):** `0.104 ms` (`Ch0 / LT`) and `0.145 ms` (`Ch1 / RT`)

---

## 4. Dual-Microphone Array DSP (`D20` — Verified `AID22` `builtin_microphone_general.dspg`)

> **Hardware Capture Topology Note (`numChansIn = 3` vs. 2 Physical Mics):**
> The 12-inch MacBook has **2 physical MEMS microphones** along the left edge (`Ch 0` Front/Primary Mic, `Ch 1` Rear/Secondary Mic). Confirmed directly from `CS4208` widget pin configs (`NID 0x19 = 0x90a60100 [Fixed] Int Mic` routed to stereo `ADC1` `NID 0x06`, while `NID 0x1a/0x1b/0x1c = 0x400000f0 [N/A]`): only **2 physical mics** exist on the hardware; macOS `AppleHDA` appends a 3rd software/loopback reference channel (`Ch 2`) for `BeamItFD` (`BF`). On Linux, `leifliddy/macbook12-audio-driver` exposes the 2 physical mics directly (`front-left,front-right` / 2ch capture), which captures 100% of the physical microphone hardware.

```text
Hardware Capture (3ch TDM: Ch0=Mic1, Ch1=Mic2, Ch2=Ref/Pad)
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

- **Mic Analytical Corrective EQ (`ToneMeister`):**

| Band | Filter Type | Frequency (Hz) | Q | Gain (dB) |
| :--- | :--- | ---: | ---: | ---: |
| ~~1~~ | ~~Low-Pass *(Bypassed `Q = 666.667`)*~~ | ~~40.00~~ | ~~666.667~~ | ~~+0.00~~ |
| 2 | Shelf (`type = 11`) | 110.00 | 0.707 | +3.00 |
| 3 | Peaking (Bell) | 18500.00 | 1.410 | -22.00 |
