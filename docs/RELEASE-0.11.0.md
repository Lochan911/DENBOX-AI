# DENBOX AI 0.11.0 — report before any release decision (15 December 2026)

**Status: unsigned development build. Not ready for public release. Not installed, not published.** The ten parts follow section 14 of the master directive.

## 1 and 10. The build
| | |
|---|---|
| Image | `dist/DENBOX-AI-0.11.0-macOS-arm64.dmg` (329.7 MB), with `.sha256` and a bill of materials `.cdx.json` beside it |
| SHA-256 | `906f572940ce389be0ea968c15e25e6c2fc969b29498517cdf54073c5a06952c` |
| Folder | `Harbor-Project/.engineering/worktrees/sup-01/` |
| Source | branch `claude/sup-01`, commit `94a257a`; local only, not pushed. Later commits hold documents and test tools |
| Signature | ad hoc. `spctl` rejects it, as expected without an Apple Developer ID |
| Guides | `docs/INSTALL.md`, `READ ME FIRST.txt` in the image, `docs/DEPENDENCIES.md` |

## 2. Features
"Public build" is what a new customer gets. "Your Mac" adds the engines that Harbor already installed here.

| Area | Works | Limits |
|---|---|---|
| Chat | streaming, versions, branches, projects, search, export, temporary chats, memory notes, scheduled tasks | no side-by-side model comparison |
| Models | Hugging Face search, checked downloads, pause and resume, import, removal, first run without a model | MLX only. No GGUF, no automatic choice by task, no model updates |
| Documents | PDF, Office, text, pictures with OCR; legal case workspace with quotes checked | no search by meaning over a library; citations only in legal cases |
| Videos and recordings | the whole length searched for scenes, up to 108 pictures and 3 hours of speech, with the coverage stated | your Mac only; the public build has no decoder or speech engine and says so |
| Agent in Mac apps and on the web | from the chat or by voice; asks, records and checks every step; pause, stop, continue, repeat | no dragging; only one display tested |
| Code agent, terminal, Git | yes | needs a model that reads pictures |
| Pictures, videos, voice chat | yes | your Mac only |
| Performance | three modes, live readings | public build: the readings depend on a local model being used |
| Diagnostics | crash detection, safe mode, repair that never deletes, private report | no automatic updates |
| Tools, skills, plugins | reviewed before use | – |

**Asked for in the directive and not built:** local knowledge bases with semantic search and citations, custom assistants, model comparison and routing, GGUF, fine-tuning, drag gestures. The app does not claim them.

## 3. Tests
All on one Mac (M4 Max, 48 GB, macOS 27.2.1). Evidence: `.engineering/coordination/SUP-01/evidence/`.

| Run | Result | Real or made up |
|---|---|---|
| Full regression | 55 of 55 | window real, models replaced by stand-ins |
| Agent with Qwen4, chat and voice | pass | real model; made-up app and shop; computer-made speech |
| Attachments and voice with the real model | pass | real Qwen4 and Whisper |
| App control: scrolling, pictures, places, stop | pass, 10 rounds | real helper, made-up app |
| Calculator, Dictionary, Chess; blocked apps | pass | real apps |
| example.com and Wikipedia | pass | real websites |
| 70-minute video, 3 questions | 3 of 3 (2 of 3 before two fixes) | real models, made-up video |
| Image inspection | 37 of 37 | the packaged app, empty profile, no network |
| Update from 0.10.13, going back, updating again | pass, chats kept | both packaged apps, made-up chats |

Failures on the way, all followed to their cause: a button pressed six times, speech to text hanging, the end of long videos missed, one outdated test, and eleven findings of an independent review.

**Not tested:** other Macs and macOS versions, 8 or 16 GB of memory, several displays, the stop key pressed by a finger, the helper with its own macOS permission (tests run with the test program's permission), the real-model agent inside the packaged app, cloud AI, payments.

## 4. Benchmarks
| | 0.10.13 | 0.11.0 |
|---|---|---|
| Window on screen, median of 20 | not measured (0.55 s in 0.10.8) | 0.61 s |
| First start of a fresh copy | 2.85 s | 2.82 s |
| Memory of the app process when idle, no model | 174 MB | 174 MB |
| Processor when idle (% of one core) | 1.5 | 1.5 |
| Image size | 329.5 MB | 329.7 MB |

WebKit's helper processes are not in these figures. Agent tasks took 14 to 41 s with Qwen4; pressing a place 1.27 s; a question about a 70-minute video about 4 minutes. More: `docs/BENCHMARKS.md`.

## 5. Known limitations
- The check after a task uses the same model, so it can share a blind spot. The app's own record limits what it may claim.
- A step already being carried out when you press Stop can still take effect.
- Events shorter than the distance between pictures can be missed in a video.
- The protection against a dialog that opens just before an approved key has no automatic test.
- Full list: `docs/KNOWN_ISSUES.md`.

## 6. Security
**Good:** everything local unless cloud is turned on; each agent step needs a single-use permission; a refusal holds by every other way; password managers, terminals, browsers and System Settings are closed to the app agent; private fields are never read or filled; page and app text is treated as data; downloads are pinned and checked; keys live in the Keychain.

**Open:** no Developer ID signature; the video decoder runs with time limits and without network formats, but not in a sandbox; the review was made by another AI instance, not by an outside security firm. Details: `docs/THREAT_MODEL.md`.

**Dexter-1:** downloaded and tested apart from the app, then left out. Your own model did at least as well on 160 test pictures (`.engineering/DEXTER.md`).

## 7. What blocks a release
1. Apple Developer ID and notarization (your account).
2. Tests on other Macs, older macOS and 16 GB.
3. One real cloud test with your own Hugging Face token, entered in the app.
4. Your decision on the licences in `docs/DEPENDENCIES.md`.
5. A place to host the image, and a privacy page.
6. Optional: your Stripe and PayPal links. They stay off until then.

## 8. Compared with 0.10.13
New: agent tasks from chat and voice, one gate for every step, scrolling, sliders, unnamed controls and places in the picture, stop inside the helper, a check of the result, continuing a task, long videos, performance modes. Full list: `docs/CHANGELOG.md`. Nothing was removed. After updating, macOS asks again for Accessibility and Screen Recording.

## 9. What I would do next
1. You try 0.11.0 on your own Mac, with the new permissions and the stop key.
2. Signing and a second Mac.
3. A local knowledge base with search by meaning and citations: the biggest missing feature.
4. A decoder and speech engine for the public build, or leaving video and voice out of its description.
5. GGUF and model comparison, if you want them in 1.0.
