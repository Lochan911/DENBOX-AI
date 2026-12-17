# Benchmarks (M4 Max, 2026-12-14)

| Measure | Before (6d5374f) | After | Note |
|---|---|---|---|
| Page bundle built.html | 1,568,616 B | 1,589,095 B | +1.3 % for Diagnostics, Setup, Support, composer |
| Startup health check (`health.check`) | — | 8 ms median of 5 | synthetic folder without a chat database; checks run in parallel |
| QR verification per code shown | 0 (hash only) | 30 ms median of 5 | adds decode-back check |
| Diagnostics page first results | — | < 1 s in window test | |
| Verify Model Files | — | ~20 GB read, minutes | runs off the main thread with progress |

Not measured: cold start-to-window on a clean Mac (none available), and memory over long sessions. Model speed is unchanged (same Qwen4 path).

## 0.10.0 models on the bundled runtime (M4 Max 48 GB only; other Macs will be slower)
| Model | Download | Load | First token | Generation (≥ 218 tokens) | Peak memory | App estimate |
|---|---|---|---|---|---|---|
| Qwen3-VL-4B-Instruct-4bit (compact, text+pictures) | 3.1 GB, ~25 min at 1.6–2 MB/s | 1.7 s | 0.11 s | 162 tokens/s | 3.3 GB | 5.3 GB (conservative) |
| Qwen3-1.7B-4bit (small, text) | 0.98 GB, ~5 min | 1.0 s | 0.06 s | 326 tokens/s | 1.2 GB | 2.9 GB (conservative) |
Packaged app: window and first health record 3 s after `open`. App 1.0 GB on disk; image 330 MB.

## 2026-12-15 · branch claude/sup-01 (development images, no model loaded)
Measured on an M4 Max, 48 GB, macOS 27.2.1; details and limits in `.engineering/coordination/SUP-01/PERF.md`.
- Packaged 0.10.8, window on screen after start: p50 0.55 s, p95 0.57 s (20 launches, not cold after a restart).
- Idle memory about 320 MB. Idle processor use 4.2 to 4.4% of one core on screen, above the 2% target (open).
- With 10,000 chats (staged copy): chat list loaded in 0.57 s, search at most 190 ms.
Earlier figures in this file were not rerun.

## 2026-12-15 · 0.11.0 (M4 Max, 48 GB; one Mac only)
| Measure | Result | How |
|---|---|---|
| Press a named control, step to receipt | see TEST_MATRIX `trials.py` | earlier run, not repeated |
| Press a place in the picture, whole step | median 1.27 s | `reach.py 10`, no waiting for the owner |
| Scroll, whole step | median 0.75 s | the same |
| Read the text in a window picture | median 0.14 s | the same |
| Stop key to DENBOX | 256 and 267 ms, including starting the program that sends the key | two measurements |
| Stop to the first refused step | 0.13 ms at most in 40 trials | `test_gate.py` |
| 24-minute video, Balanced, per question | 13 to 16 s | real models |
| 70-minute video, Thorough, per question | 236 to 255 s | real models |
| Agent tasks with the real model | 14 to 43 s, 1 to 9 steps | `stage.command away` |

Packaged 0.11.0, no model, 200 made-up chats: window p50 0.61 s, p95 0.62 s (20 starts); first start 2.8 s; app process 174 MB and 1.5% of one core when idle, the same as 0.10.13 (174 MB, 1.5%). WebKit helpers not measured. Data: `SUP-01/evidence/perf-package-0.11.0.json`.
