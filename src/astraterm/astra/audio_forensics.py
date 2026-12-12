"""Earnings call & FOMC press conference audio cadence forensics + GPT-6.3 Astra native audio payloads."""
from __future__ import annotations

import base64
import pathlib
import wave
from typing import Any

import numpy as np


def analyze_audio_wav(wav_path: str | pathlib.Path, pause_threshold_ms: int = 450) -> dict[str, Any]:
    """Analyze a PCM .wav earnings/FOMC audio clip for hesitation pauses, energy shifts, and spectral tension."""
    p = pathlib.Path(wav_path)
    if not p.exists():
        raise FileNotFoundError(f"Audio file not found: {p}")

    with wave.open(str(p), "rb") as wf:
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)

    if sampwidth == 2:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    elif sampwidth == 1:
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float64) - 128.0) / 128.0
    else:
        raise ValueError(f"Unsupported WAV sample width: {sampwidth} bytes (use 8-bit or 16-bit PCM)")

    if n_channels > 1:
        data = data.reshape(-1, n_channels).mean(axis=1)

    duration_sec = float(data.size / max(framerate, 1))
    frame_ms = 50
    frame_len = max(1, int(framerate * frame_ms / 1000))
    n_win = data.size // frame_len
    if n_win < 2:
        raise ValueError("Need at least 100 ms of WAV audio to compare both halves.")

    rms_vals: list[float] = []
    centroids: list[float] = []
    freqs = np.fft.rfftfreq(frame_len, d=1.0 / framerate)

    for i in range(n_win):
        seg = data[i * frame_len : (i + 1) * frame_len]
        rms = float(np.sqrt(np.mean(seg ** 2)))
        rms_vals.append(rms)
        spec = np.abs(np.fft.rfft(seg))
        spec_sum = float(np.sum(spec))
        centroid = float(np.sum(freqs * spec) / spec_sum) if spec_sum > 1e-9 else 0.0
        centroids.append(centroid)

    rms_arr = np.asarray(rms_vals, dtype=float)
    cent_arr = np.asarray(centroids, dtype=float)
    silence_cut = max(0.015, float(np.percentile(rms_arr, 20) * 0.6))

    # Detect contiguous silence/hesitation spans >= pause_threshold_ms
    hesitations: list[dict[str, float]] = []
    in_pause = False
    start_idx = 0
    min_frames = max(1, (pause_threshold_ms + frame_ms - 1) // frame_ms)
    for i, r in enumerate(rms_arr):
        if r < silence_cut:
            if not in_pause:
                in_pause = True
                start_idx = i
        else:
            if in_pause:
                if (i - start_idx) >= min_frames:
                    hesitations.append(
                        {
                            "start_sec": round(start_idx * frame_ms / 1000.0, 2),
                            "end_sec": round(i * frame_ms / 1000.0, 2),
                            "duration_ms": round((i - start_idx) * frame_ms, 1),
                        }
                    )
                in_pause = False
    if in_pause and (n_win - start_idx) >= min_frames:
        hesitations.append(
            {
                "start_sec": round(start_idx * frame_ms / 1000.0, 2),
                "end_sec": round(n_win * frame_ms / 1000.0, 2),
                "duration_ms": round((n_win - start_idx) * frame_ms, 1),
            }
        )

    mid = n_win // 2
    voiced_first = cent_arr[:mid][rms_arr[:mid] >= silence_cut]
    voiced_second = cent_arr[mid:][rms_arr[mid:] >= silence_cut]
    cent_first = float(np.mean(voiced_first)) if voiced_first.size else 0.0
    cent_second = float(np.mean(voiced_second)) if voiced_second.size else 0.0
    spectral_shift_pct = ((cent_second / cent_first) - 1.0) * 100.0 if cent_first > 1e-6 else 0.0

    rms_first = float(np.mean(rms_arr[:mid])) if mid > 0 else 0.0
    rms_second = float(np.mean(rms_arr[mid:])) if mid < n_win else 0.0

    if abs(spectral_shift_pct) >= 15.0 or len(hesitations) >= 2:
        tension_verdict = "ELEVATED SECOND-HALF CADENCE SHIFT — INSPECT TIMESTAMPS"
    elif len(hesitations) == 1:
        tension_verdict = "MODERATE HESITATION DETECTED"
    else:
        tension_verdict = "STEADY DELIVERY / LOW ACOUSTIC SHIFT"

    return {
        "file": p.name,
        "sample_rate_hz": framerate,
        "duration_sec": round(duration_sec, 2),
        "hesitation_count": len(hesitations),
        "hesitation_windows": hesitations,
        "prepared_half_rms": round(rms_first, 4),
        "qa_half_rms": round(rms_second, 4),
        "prepared_spectral_centroid_hz": round(cent_first, 1),
        "qa_spectral_centroid_hz": round(cent_second, 1),
        "comparison": "first_half_vs_second_half",
        "qa_spectral_shift_pct": round(spectral_shift_pct, 1),
        "verdict": tension_verdict,
    }


def build_astra_native_audio_payload(
    audio_path: str | pathlib.Path,
    ticker: str,
    candle_summary: str = "",
    model: str = "gpt-6.3-astra",
) -> dict[str, Any]:
    """Build an OpenAI Responses API payload feeding native audio tokens directly to gpt-6.3-astra."""
    p = pathlib.Path(audio_path)
    if not p.exists():
        raise FileNotFoundError(f"Audio file not found: {p}")
    mime = {".wav": "audio/wav", ".mp3": "audio/mpeg", ".m4a": "audio/mp4",
            ".webm": "audio/webm", ".ogg": "audio/ogg"}.get(p.suffix.lower())
    if not mime:
        raise ValueError("Expected WAV, MP3, M4A, WebM or Ogg audio.")
    prefix = f"data:{mime};base64,"
    if len(prefix) + 4 * ((p.stat().st_size + 2) // 3) > 50 * 1024**2:
        raise ValueError("Inline audio URL exceeds 50 MiB. Use a smaller clip.")
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return {
        "model": model,
        "input": [
            {
                "role": "system",
                "content": (
                    "You are an institutional forensic earnings & FOMC audio analyst running on GPT-6.3 Astra. "
                    "Analyze raw audio tone, hesitations, hedging, vocal tension, and guidance shifts directly from sound tokens "
                    "and correlate timestamps with intraday market moves. Cite exact timestamps and never fabricate quotes."
                ),
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_text",
                        "text": (
                            f"Analyze this live call audio for {ticker.upper()}. "
                            f"Flag hesitation spikes, guidance hedges, and Q&A defensive shifts. "
                            f"Intraday context: {candle_summary or 'Standard regular trading session.'}"
                        ),
                    },
                    {
                        "type": "input_audio",
                        "audio_url": prefix + b64,
                    },
                ],
            },
        ],
    }
