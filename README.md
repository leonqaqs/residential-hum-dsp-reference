# Residential Low-Frequency Hum DSP Reference

An open, vendor-neutral engineering reference for measuring, analyzing, and troubleshooting residential low-frequency hums (`20-250 Hz`) using smartphone microphones and deterministic signal processing (DSP).

Includes:
- **Exact IEC 61672-1 A/C/Z weighting table** (`data/iec61672_weighting_table.csv`) explaining why standard `dBA` meters miss `50/60 Hz` household hums.
- **Physical hum mechanism reference** (`data/household_hum_signatures.json`) covering `60 Hz` (US/Canada) and `50 Hz` (UK/EU/Australia) power-grid harmonics, induction-motor slip, inverter/VFD pitch drift, and room standing waves.
- **Standalone Python Welch PSD script** (`scripts/analyze_hum_wav.py`) using only the Python standard library + `numpy` to extract sub-Hz peaks from unprocessed WAV recordings.
- **Synthetic test fixture & spectrum comparison** (`examples/synthetic_60hz_mains_and_motor_slip.wav`, `docs/unweighted_vs_a_weighted_psd.png`) demonstrating `60.0 Hz` grid hum vs. `58.4 Hz` induction-motor slip and IEC 61672-1 A-weighting roll-off.
- **Objective cross-platform tool comparison** (Android, iOS, and Web) with explicit hardware and legal boundaries.

![Unweighted Welch PSD vs. IEC 61672-1 A-weighting showing 58.4 Hz motor slip separated from 60.0 Hz mains](docs/unweighted_vs_a_weighted_psd.png)

---

## 1. Why Standard Decibel Apps Miss Household Hums (IEC 61672-1)

Most consumer sound-level apps default to **A-weighting (`dBA`)**, which models human speech sensitivity around `1-4 kHz` and heavily attenuates deep bass. Under **IEC 61672-1**:

| Frequency (Hz) | Physical Context | A-Weighting (`dBA`) | C-Weighting (`dBC`) | `C - A` Gap |
| ---: | :--- | ---: | ---: | ---: |
| **31.5** | Sub-bass room mode, heavy traffic, large chiller | -39.5 dB | -3.0 dB | **36.5 dB** |
| **50.0** | UK / EU / AU AC mains fundamental | -30.3 dB | -1.3 dB | **29.0 dB** |
| **60.0** | US / CA AC mains fundamental | -27.1 dB | -0.9 dB | **26.2 dB** |
| **100.0** | UK / EU / AU 2x mains (transformer magnetostriction) | -19.1 dB | -0.3 dB | **18.8 dB** |
| **120.0** | US / CA 2x mains (transformer magnetostriction) | -16.7 dB | -0.2 dB | **16.5 dB** |
| **1,000.0** | Speech reference point (all curves intersect) | 0.0 dB | 0.0 dB | **0.0 dB** |

Full lookup table: [`data/iec61672_weighting_table.csv`](data/iec61672_weighting_table.csv).

Both **WHO Community Noise Guidelines** and **UK DEFRA NANR45** flag a **`dBC - dBA >= 15 dB`** difference in a quiet room as a screening indicator that low-frequency energy dominates and A-weighted totals under-report disturbance.

---

## 2. Core Physical Mechanisms (Never Map One Hz Number to One Appliance)

Frequency alone is a **many-to-one** problem. Credible troubleshooting separates physical **mechanism families** first, then confirms the source with a controlled before/after A/B test:

1. **Grid-Locked Electrical Hum (`60 / 120 / 180 Hz` US/CA; `50 / 100 / 150 Hz` UK/EU/AU)**
   - Caused by AC magnetic core vibration (*magnetostriction* at `2x` mains) or loose laminations/coils (`1x` mains). Locked tightly to grid frequency (`+-0.1 Hz`).
2. **Fixed-Speed Induction Motor Slip (`1-3 Hz` below mains or half-mains)**
   - AC induction motors spin slightly slower than synchronous speed (`Hz = RPM / 60`).
   - Example: a 2-pole motor at ~3,504 RPM in a `60 Hz` region peaks near **`58.4 Hz`** (with 2x harmonic at `116.8 Hz`); in a `50 Hz` region, ~2,892 RPM peaks near **`48.2 Hz`** (`96.4 Hz` 2x).
   - Standard 1/3-octave RTA bars (~11-14 Hz wide around 50-63 Hz) blur motor slip and mains hum into a single bar. Sub-1 Hz linear FFT (`<= 0.5 Hz` bin width) separates them cleanly.
3. **Variable-Speed Inverter / VFD Drift**
   - Modern inverter heat pumps, mini-splits, and variable-speed refrigerator compressors smoothly ramp frequency up or down with thermal load. A static spectrum snapshot misses this; a **time-frequency waterfall spectrogram** makes the ramp obvious.
4. **Axial Room Modes (Standing Waves)**
   - At `50 Hz` (wavelength `6.9 m / 22.5 ft`) and `60 Hz` (wavelength `5.7 m / 18.8 ft`), sound waves reflect between parallel walls, creating pressure maxima (*antinodes*) at walls/corners and sharp dips (*nodes*) near room center:
     ```
     f_mode = c / (2 * L)    # c ≈ 343 m/s; a 4.2 m bedroom has a 1st axial mode near 40.8 Hz
     ```
   - Walking around "by ear" or with a broadband meter mostly maps room geometry rather than source direction.

---

## 3. Standalone Python Welch PSD Analyzer

Run [`scripts/analyze_hum_wav.py`](scripts/analyze_hum_wav.py) on any uncompressed 16-bit PCM WAV recording (record with iOS Voice Memos **Enhance Recording OFF** or raw PCM capture so speech filters do not strip sub-100 Hz bass):

```bash
pip install numpy
python3 scripts/analyze_hum_wav.py examples/synthetic_60hz_mains_and_motor_slip.wav --grid 60 --top 5
# For UK / EU / Australia (50 Hz mains):
python3 scripts/analyze_hum_wav.py bedroom_baseline.wav --grid 50
```

Expected output on the bundled synthetic demo (24 kHz PCM, 12.0 s, 0.18 Hz bin width):

```text
 Peak (Hz) | Level (dBFS/Hz) | Prominence | Mechanism Hint (60 Hz Grid)
----------------------------------------------------------------------------------
    120.00 |           -23.1 |     +63.1 dB | Grid-locked (2x 60 Hz mains)
     60.00 |           -27.9 |     +58.2 dB | Grid-locked (1x 60 Hz mains)
     58.40 |           -28.8 |     +57.3 dB | Induction motor slip (2-pole, ~3504 RPM)
    180.00 |           -32.5 |     +53.7 dB | Grid-locked (3x 60 Hz mains)
    116.80 |           -33.6 |     +52.5 dB | Non-grid / variable-speed / room-mode candidate
```

Output includes top narrowband peaks (`20-250 Hz`), peak prominence above local floor, relative `dBFS` level, and whether each peak aligns with `1x/2x/3x` AC mains or falls in the `1-3 Hz` induction-motor slip zone. Minimum peak spacing is `0.8 Hz` so slip peaks next to `50/60 Hz` mains are preserved.

---

## 4. Objective Tool Comparison (Android, iOS & Web)

| Tool | Platform | Unweighted Narrowband FFT | 50/60 Hz Grid | Lock-Screen Overnight Log | Primary Strength / Honest Limit |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Spectroid** | Android only | Yes (configurable FFT + waterfall) | No | Foreground only | Gold-standard free Android spectrum analyzer; not available on iOS |
| **NIOSH Sound Level Meter** | iOS only | No (broadband SPL only) | No | No | Free, peer-reviewed `dBA/dBC/dBZ` loudness check; cannot show Hz peaks |
| **Phyphox** (RWTH Aachen) | iOS & Android | Yes (raw FFT + CSV export) | No | Pauses on lock / low battery | Open university physics lab toolkit; steep DIY setup for home hums |
| **SpectrumView** | iOS | Yes (`dBFS` FFT & spectrogram) | No | Foreground live; WAV via IAP | Crisp general spectrogram for audio engineers; manual pinch-zoom |
| **Decibel X** | iOS & Android | Basic RTA/FFT in Pro tier | No | History logging (Pro/sub) | General cross-platform dB meter; coarse RTA bars blur close hum peaks |
| **[Noise Decoder Web](https://noisedecoder.com/low-frequency-noise-detector)** | Any Browser | Yes (`<= 0.5 Hz` linear FFT + waterfall) | Yes (`50/60 Hz`) | No (15s mic or file upload) | Free zero-install DSP check; uploaded audio deleted immediately |
| **[Noise Decoder iOS](https://noisedecoder.com/app)** | iOS (`17.0+`) | Yes (48 kHz raw PCM + live waterfall) | Yes (`50/60 Hz`) | Yes (up to 12h + PNG/CSV) | Built for residential hums (Overnight Logger, single-band Frequency Monitor, guided A/B); uncalibrated `dBFS` (not a legal SPL meter) |

---

## 5. Hardware & Legal Boundaries (Important)

- **Uncalibrated `dBFS` != Legal `dB SPL`:** Smartphone MEMS microphones are uncalibrated and roll off naturally below ~`80 Hz`. Phone tools measure relative digital levels (`dBFS`) for pattern detection and A/B comparisons (`Delta dB`), never certified **IEC 61672 Class 1 / Class 2** statutory enforcement readings.
- **No Single-Mic Direction Finding:** A single phone microphone measures scalar pressure at one point and cannot determine compass direction, floor level, or which neighbor unit houses a machine.
- **Electrical Safety:** Never open electrical panels or consumer unit covers. Turn HVAC/heating off at the thermostat or dedicated wall switch before toggling a branch breaker, and allow **3-5 minutes** for US/CA compressor short-cycle delays or **2-5 minutes** for UK/AU combi-boiler pump overrun.

---

## License

MIT License — see [`LICENSE`](LICENSE). Maintained alongside the free residential DSP guides at [noisedecoder.com](https://noisedecoder.com).
