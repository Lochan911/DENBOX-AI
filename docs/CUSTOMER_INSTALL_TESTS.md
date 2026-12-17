# Customer install tests (2026-12-14)

Test Mac: Apple M4 Max, 48 GB, macOS 27.2.1. The only Mac available. **No other Mac, no older macOS, no fresh macOS user
account and no 8/16 GB machine was available.** "New customer" below means: an empty data folder, and no Harbor
runtime, oMLX, model or optional engine visible to the app (DENBOX_RUNTIME pointed at a folder that does not exist).
It does not mean a clean Mac.

## A. The packaged artifact (dist/DENBOX-AI-0.10.0-macOS-arm64.dmg)

Driven by hand through the real window with computer use. All results observed, not inferred.

| Step | Result |
|---|---|
| Build: `package/build.command 0.10.0` (runs check.command first) | PASS; 330 MB image, app 1.0 GB, ad hoc signed |
| App copied out of the mounted image (`ditto`, like a drag), `codesign --verify --strict --deep` | PASS after fix (first build FAILED: dmgbuild set a Finder flag on the app; removed, and the build now checks this itself) |
| First launch with an empty data folder | PASS: window in 3 s; "Get started" with the three choices; status "No AI model chosen" |
| Preferences → Models: recommendations for 48 GB, sizes and estimates | PASS |
| Download Qwen3-1.7B-4bit (0.92 GB) from Hugging Face | PASS: pinned to commit 3b1b1768f8f8, every file checked, test answer "ready", state READY |
| Use this model, ask "Name the capital of France in one word." | PASS: "Paris" |
| Quit, then `codesign --verify --strict --deep` on the used app | PASS: the app bundle was not changed by running it |
| Reopen with HTTPS blocked (proxy to a closed port) | PASS: chat and model choice kept, no setup screen; "What is 12 times 12?" answered 144 |
| Models page while offline (failure path) | PASS: each recommendation says there is no connection; nothing crashes (wording since improved) |
| **Final image** (after UI fixes; sha256 d0829b69…900e, 318 MB): copied out, strict signature check, launched on the same customer data, asked a question | PASS: answered; bundle unchanged after quitting. The full download path above was run on the previous 0.10.0 build of the same day, which differs only in UI wording, CSS and search filtering |

Defects found here and fixed: Finder flag breaking the signature; "Details" button clipped; a one-word test reply shown
as "tokens/s measured" (now: memory used by the test answer); unclear offline wording.

## B. Development copy, scripted window test (`./stage.command fresh`, tests/fresh.html)

Real window, real Hugging Face download of the recommended compact model (Qwen3-VL-4B-Instruct-4bit, 3.1 GB), pause
and resume over HTTP Range, checksum verification, test answer, a text answer, a picture answer, a wrong token, an
oversized model, then a second launch with HTTPS blocked. Results: see "Fresh run" in TEST_MATRIX.md.

## Not tested (and therefore not claimed)

- Gatekeeper on a downloaded (quarantined) copy, and any Developer ID / notarized build: no certificate is available.
- Running from /Applications (installing there was not authorised); macOS 14, 15 or 26; Macs with 8 or 16 GB.
  The runtime is built for macOS 14 (MLX `minos 14.0`, every wheel tagged ≤ 14) but has never run on macOS 14.
- Cloud answers: no customer Hugging Face token was available, so only the refusal of a wrong token was tested.
- Gated models (needs a token with approved access).
- Speech, transcription, pictures and video engines on a customer install: they are not shipped and say so.
