#!/usr/bin/env python3
"""
Standalone Welch PSD low-frequency hum analyzer (20-250 Hz).
Requires only Python 3 standard library + numpy.

Usage:
    python3 scripts/analyze_hum_wav.py sample.wav --grid 60
    python3 scripts/analyze_hum_wav.py sample.wav --grid 50
"""

import argparse
import sys
import wave
import numpy as np


def read_wav_mono(path: str) -> tuple[int, np.ndarray]:
    with wave.open(path, "rb") as wf:
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        sr = wf.getframerate()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)

    if sampwidth != 2:
        raise ValueError(f"Only 16-bit PCM WAV is supported (got {sampwidth * 8}-bit).")

    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)
    return sr, samples


def welch_psd_db(samples: np.ndarray, sr: int, nfft: int = 131072) -> tuple[np.ndarray, np.ndarray]:
    n = len(samples)
    if n < 4096:
        raise ValueError("Recording is too short; capture at least 5-15 seconds.")
    seg_len = min(nfft, 1 << (n.bit_length() - 1))
    hop = seg_len // 2
    window = np.hanning(seg_len)
    win_norm = np.sum(window ** 2)

    acc = np.zeros(seg_len // 2 + 1, dtype=np.float64)
    count = 0
    for start in range(0, n - seg_len + 1, hop):
        seg = samples[start : start + seg_len]
        seg = (seg - np.mean(seg)) * window
        spec = np.fft.rfft(seg)
        acc += (np.abs(spec) ** 2) / (sr * win_norm)
        count += 1

    psd = acc / max(count, 1)
    freqs = np.fft.rfftfreq(seg_len, d=1.0 / sr)
    db = 10.0 * np.log10(np.maximum(psd, 1e-18))
    return freqs, db


def refine_peak_freq(freqs: np.ndarray, db: np.ndarray, idx: int) -> float:
    if idx <= 0 or idx >= len(db) - 1:
        return float(freqs[idx])
    y0, y1, y2 = db[idx - 1], db[idx], db[idx + 1]
    denom = y0 - 2.0 * y1 + y2
    if abs(denom) < 1e-12:
        return float(freqs[idx])
    delta = 0.5 * (y0 - y2) / denom
    delta = float(np.clip(delta, -0.5, 0.5))
    return float(freqs[idx] + delta * (freqs[1] - freqs[0]))


def classify_peak(freq: float, grid: float) -> str:
    for mult in (1, 2, 3):
        target = grid * mult
        if abs(freq - target) <= 0.25:
            return f"Grid-locked ({mult}x {int(grid)} Hz mains)"
    if (grid - 3.0) <= freq <= (grid - 0.5):
        return f"Induction motor slip (2-pole, ~{int(round(freq * 60))} RPM)"
    half = grid / 2.0
    if (half - 2.0) <= freq <= (half - 0.3):
        return f"Induction motor slip (4-pole, ~{int(round(freq * 60))} RPM)"
    return "Non-grid / variable-speed / room-mode candidate"


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze 20-250 Hz peaks in a 16-bit PCM WAV file.")
    parser.add_argument("wav_path", help="Path to uncompressed 16-bit PCM WAV file")
    parser.add_argument("--grid", type=float, choices=[50.0, 60.0], default=60.0, help="Regional AC mains frequency (50 or 60 Hz)")
    parser.add_argument("--top", type=int, default=6, help="Number of top narrowband peaks to display")
    args = parser.parse_args()

    sr, samples = read_wav_mono(args.wav_path)
    freqs, db = welch_psd_db(samples, sr)
    df = freqs[1] - freqs[0]

    mask = (freqs >= 20.0) & (freqs <= 250.0)
    f_band = freqs[mask]
    db_band = db[mask]
    floor_db = float(np.median(db_band))

    # Simple local-maxima peak finder with 0.8 Hz minimum spacing
    # (preserves 1-3 Hz induction-motor slip peaks adjacent to 50/60 Hz mains)
    peaks = []
    for i in range(1, len(db_band) - 1):
        if db_band[i] > db_band[i - 1] and db_band[i] >= db_band[i + 1]:
            prom = db_band[i] - floor_db
            if prom >= 6.0:
                f_exact = refine_peak_freq(f_band, db_band, i)
                peaks.append((prom, f_exact, db_band[i]))
    peaks.sort(reverse=True)

    selected = []
    for prom, f, level in peaks:
        if all(abs(f - sf) >= 0.8 for _, sf, _ in selected):
            selected.append((prom, f, level))
        if len(selected) >= args.top:
            break

    print(f"File: {args.wav_path} | SR: {sr} Hz | Duration: {len(samples)/sr:.1f}s | Bin width: {df:.2f} Hz")
    print(f"20-250 Hz median floor: {floor_db:.1f} dBFS/Hz (uncalibrated relative scale, NOT statutory dB SPL)\n")
    if not selected:
        print("No narrowband peaks >= +6 dB above local floor in 20-250 Hz.")
        return 0

    print(f"{'Peak (Hz)':>10} | {'Level (dBFS/Hz)':>15} | {'Prominence':>10} | Mechanism Hint ({int(args.grid)} Hz Grid)")
    print("-" * 82)
    for prom, f, level in selected:
        print(f"{f:10.2f} | {level:15.1f} | {prom:+9.1f} dB | {classify_peak(f, args.grid)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
