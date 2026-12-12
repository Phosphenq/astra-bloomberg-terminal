"""GPT-6.3 Astra native chart image & screen-recording video payload builder."""
from __future__ import annotations

import base64
import pathlib
from typing import Any

MIME_MAP = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


def build_astra_chart_video_payload(
    media_path: str | pathlib.Path,
    ticker: str,
    quant_context: dict[str, Any] | None = None,
    model: str = "gpt-6.3-astra",
) -> dict[str, Any]:
    """Build a Responses request from a local chart image or an uploaded video file ID."""
    is_video = isinstance(media_path, str) and media_path.startswith("file-") and not pathlib.Path(media_path).suffix
    if is_video:
        media_block = {"type": "input_video_reference", "execution": "server", "file_id": media_path}
    else:
        p = pathlib.Path(media_path)
        mime = MIME_MAP.get(p.suffix.lower())
        if not mime:
            raise ValueError("Use a local PNG, JPEG or WebP image. For video, pass the uploaded file ID (file-...).")
        b64 = base64.b64encode(p.read_bytes()).decode("ascii")
        media_block = {"type": "input_image", "image_url": f"data:{mime};base64,{b64}"}

    ctx_str = ""
    if quant_context:
        ctx_str = f" Quantitative anchor metrics: {quant_context}."

    return {
        **({"tools": [{"type": "video_read", "execution": "server"}]} if is_video else {}),
        "model": model,
        "input": [
            {
                "role": "system",
                "content": (
                    "You are a senior quantitative market technician running on GPT-6.3 Astra. "
                    "Inspect candlestick structure, volume profile, liquidity sweeps, and regime breaks directly from visual frames. "
                    "Never invent numbers not visible in the chart or provided in quantitative anchors."
                ),
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_text",
                        "text": (
                            f"Inspect this chart {'video' if is_video else 'image'} for {ticker.upper()}. "
                            f"Identify market structure, invalidation levels, and TradingView Pine Script v6 rules.{ctx_str}"
                        ),
                    },
                    media_block,
                ],
            },
        ],
    }
