"""Unit tests for GPT-6.3 Astra audio forensics, vision payload builder, IC memo & 24h Watchtower guard."""
from __future__ import annotations

import pathlib

import pytest

from astraterm.astra.audio_forensics import (
    analyze_audio_wav,
    build_astra_native_audio_payload,
)
from astraterm.astra.memo_engine import generate_ic_memo
from astraterm.astra.persistent_watchtower import WatchtowerBudgetGuard
from astraterm.astra.vision_chart import build_astra_chart_video_payload
from astraterm.data._http import SAMPLE_DIR


def test_audio_forensics_detects_hesitation_and_qa_shift() -> None:
    wav_path = SAMPLE_DIR / "sample_fomc_clip.wav"
    res = analyze_audio_wav(wav_path)
    assert res["sample_rate_hz"] == 16000
    assert abs(res["duration_sec"] - 12.0) < 0.1
    assert res["hesitation_count"] >= 2
    assert res["qa_spectral_shift_pct"] > 15.0
    assert "ELEVATED" in res["verdict"]


def test_audio_forensics_missing_file_raises() -> None:
    with pytest.raises(FileNotFoundError):
        analyze_audio_wav("does_not_exist_12345.wav")


def test_build_astra_native_audio_payload() -> None:
    wav_path = SAMPLE_DIR / "sample_fomc_clip.wav"
    payload = build_astra_native_audio_payload(wav_path, ticker="NVDA", candle_summary="Down 1.4% during Q&A")
    assert payload["model"] == "gpt-6.3-astra"
    user_blocks = payload["input"][1]["content"]
    assert user_blocks[1]["type"] == "input_audio"
    assert user_blocks[1]["audio_url"].startswith("data:audio/wav;base64,")
    assert len(user_blocks[1]["audio_url"]) > 1000


def test_build_astra_chart_video_payload_image_and_video(tmp_path: pathlib.Path) -> None:
    img = tmp_path / "chart.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\nFAKEPNG")
    p_img = build_astra_chart_video_payload(img, "NVDA", {"hurst": 0.61})
    assert p_img["input"][1]["content"][1]["type"] == "input_image"

    vid = tmp_path / "clip.mp4"
    vid.write_bytes(b"\x00\x00\x00\x18ftypmp42")
    with pytest.raises(ValueError, match="uploaded file ID"):
        build_astra_chart_video_payload(vid, "BTCUSDT")
    p_vid = build_astra_chart_video_payload("file-abc123", "BTCUSDT")
    assert p_vid["tools"] == [{"type": "video_read", "execution": "server"}]
    assert p_vid["input"][1]["content"][1] == {
        "type": "input_video_reference", "execution": "server", "file_id": "file-abc123"
    }


def test_watchtower_budget_guard_cached_discount_and_cap() -> None:
    g = WatchtowerBudgetGuard(max_hours=24.0, max_budget_usd=1.00)
    # 1M cached input tokens cost $0.40 (vs $8.00 uncached -> $7.60 saved)
    s1 = g.record_cycle(uncached_input=0, cached_input=1_000_000, output=0, state_payload="state-1")
    assert s1["allow_continue"] is True
    assert abs(s1["total_cost_usd"] - 0.40) < 1e-5
    assert abs(s1["cache_savings_usd"] - 7.60) < 1e-5

    # Add 20,000 output tokens ($0.80 at $40/1M) -> total $1.20 >= $1.00 cap -> HALT
    s2 = g.record_cycle(uncached_input=0, cached_input=0, output=20_000, state_payload="state-2")
    assert s2["allow_continue"] is False
    assert any("BUDGET_CAP_REACHED" in r for r in s2["halt_reasons"])


def test_watchtower_stale_loop_circuit_breaker() -> None:
    g = WatchtowerBudgetGuard(max_hours=24.0, max_budget_usd=50.0, max_identical_cycles=3)
    assert g.record_cycle(100, 1000, 100, "same-state")["allow_continue"] is True
    assert g.record_cycle(100, 1000, 100, "same-state")["allow_continue"] is True
    res = g.record_cycle(100, 1000, 100, "same-state")
    assert res["allow_continue"] is False
    assert any("STALE_LOOP_HALT" in r for r in res["halt_reasons"])


@pytest.mark.parametrize("sym", ["NVDA", "AAPL", "SPY", "BTCUSDT"])
def test_generate_ic_memo_offline_complete(sym: str) -> None:
    memo = generate_ic_memo(sym, offline=True)
    assert memo["symbol"] == sym
    assert memo["engine_mode"] == "deterministic_quant_synthesis"
    assert len(memo["bull_points"]) >= 1
    assert len(memo["bear_points"]) >= 1
    assert "INVESTMENT COMMITTEE MEMO" in memo["markdown"]
    assert "## 4. Bull Case" in memo["markdown"]


def test_budget_preflight_does_not_spend_or_assume_cache_hits():
    guard = WatchtowerBudgetGuard(max_budget_usd=1.0)
    guard.record_cycle(0, 1_000_000, 0, "first")
    assert guard.can_start_cycle(0, 15_000)
    assert not guard.can_start_cycle(0, 20_000)
    assert not guard.can_start_cycle(100_000, 0)
    assert guard.cycles_completed == 1
    assert guard.total_cost_usd == 0.40


def test_model_timeout_is_visible_and_unverified_stances_are_excluded(monkeypatch):
    import json

    def timeout(req, **kwargs):
        if req.full_url.endswith("/chat/completions"):
            body = json.loads(req.data)
            assert "wallstreet_2027_top_trade" not in body["messages"][1]["content"]
            assert "temperature" not in body
        raise TimeoutError

    monkeypatch.setattr("urllib.request.urlopen", timeout)
    memo = generate_ic_memo("NVDA", api_key="dummy")
    assert memo["warning"] and memo["warning"] in memo["markdown"]
    assert memo["source_mode"] == "offline_snapshot"
    assert memo["engine_mode"] == "deterministic_quant_synthesis"
