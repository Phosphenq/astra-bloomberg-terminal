# GPT-6.3 Astra Institutional Finance Guide (`gpt-6.3-astra`)

[![Ask ChatGPT](https://img.shields.io/badge/Ask_ChatGPT-Run_Astra_6.3_Deal_Workflow-10A37F?style=for-the-badge&logo=openai&logoColor=white)](https://chatgpt.com/?q=Open%20https%3A%2F%2Fgithub.com%2FPhosphenq%2Fastra-bloomberg-terminal%20and%20read%20docs%2Fgpt-6-3-astra-finance-guide.md.%20Walk%20me%20through%20how%20to%20use%20GPT-6.3%20Astra%20DeepFinance%2C%20Native%20Audio%2C%20and%20Persistent%20Mode%20on%20my%20next%20stock%20analysis.)

## Memos

Run `astraterm memo NVDA --offline --json` first. The local engine calculates risk, valuation and a rule-based stance. With `OPENAI_API_KEY` set and offline mode disabled, the memo command sends a market dossier to Chat Completions. It sends neither a complete 10-K nor the unverified outlook sample. Check `engine_mode`, `sources` and `warning`.

## Media requests

The builders below return JSON for [GPT-6.3 Astra](https://developers.openai.com/api/docs/models/gpt-6.3-astra) on the Responses API. They do not upload files or submit requests.

```python
from astraterm.astra import build_astra_native_audio_payload, build_astra_chart_video_payload

audio = build_astra_native_audio_payload("call.wav", "NVDA")
image = build_astra_chart_video_payload("chart.png", "NVDA")
video = build_astra_chart_video_payload("file-abc123", "NVDA")
```

- For [audio](https://developers.openai.com/api/docs/guides/audio-understanding), keep each recording under 20 minutes and each encoded URL within 50 MiB. The local `audio-check` command compares the first and second halves of a WAV file. Pauses alone cannot establish intent or identify a Q&A boundary.
- For [video](https://developers.openai.com/api/docs/guides/tools-video-understanding), upload your clip separately with purpose `user_data` and replace the example ID. The request uses server-side `video_read`.

## Budget checks for sequential loops

`WatchtowerBudgetGuard` is a helper for your own loop. It does not launch a persistent session or impose a billing limit. Verify [pricing](https://developers.openai.com/api/docs/pricing) for your tier and context. The example uses standard short-context text rates. Extra tools, media and cache writes may cost more. The preflight assumes no cache hits.

```python
from astraterm.astra import WatchtowerBudgetGuard

guard = WatchtowerBudgetGuard(max_hours=24, max_budget_usd=5)
if guard.can_start_cycle(max_input_tokens=152000, max_output_tokens=1200):
    # Enforce the token ceilings in your client. Record actual usage after the call.
    status = guard.record_cycle(2500, 149500, 1000, state_payload="example")
    print(status["allow_continue"], status["remaining_budget_usd"])
```

Call the preflight before each request. Stop if it returns false or if the previous cycle reported a halt. Three identical consecutive payloads trigger the default stale-data stop. A stable prefix alone cannot guarantee cache hits.
