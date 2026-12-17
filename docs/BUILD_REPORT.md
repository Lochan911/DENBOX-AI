# Build report — DENBOX AI 0.9.1 (development), 2026-12-14

**Release status: NOT READY FOR PUBLIC RELEASE** (Developer ID signing and notarization need the owner's Apple credentials; card/PayPal need the owner's links). Installed Harbor is unchanged (`inspect.command` PASS on the installed core).

Artifacts: `dist/DENBOX AI.app` (ad hoc signed, verifies), `dist/DENBOX-AI-0.9.1-macOS-arm64.dmg` sha256 172f96bc90fc7beeadce9c79ca9486337191595f4642386cf046476a70b992e4. Program file list `MANIFEST.sha256` (132 files) inside the app.

Phases:
1 Audit + git checkpoint 6d5374f — done.
2 Support page — crypto verified (decode-back), card/PayPal built and off, on-ramp researched and not offered.
3 DMG — app + Applications link + read-me; signing/notarization path in build.command; background picture not done.
4 Setup & permissions + startup checks — done.
5 Diagnostics, recovery, safe mode — done; fault-injection tested.
6 Attachment defect — fixed: files stage, send only on Send.
7 Composer — states, guards, Reduce Motion — done.
8 Performance — see BENCHMARKS.md (limited measurements).
9 Sources — SOURCES.md. 10 Tests — TEST_MATRIX.md.
11 Independent review — 8 findings; 6 fixed and re-tested, 2 low left (KNOWN_ISSUES.md).
12 Docs — this folder. CLAUDE.md and CONTINUITY.md serve as the agent guide and progress log.

Window suites after final changes: attach, health, support, smoke PASS; chats, verify, more, tools, voice, agent, code, legal PASS on the pre-review-fix build; away PASS on rerun with the screen unlocked.
Rollbacks: rollback/2026-12-14-before-attachments/, rollback/2026-12-14-before-review-fixes/, git 6d5374f.

## 0.10.0 (2026-12-14)
- `package/runtime.command` → build/runtime 815 MB (Python 3.12.16 + 88 pinned packages, macOS 14 wheels).
- `package/build.command 0.10.0` → dist/DENBOX AI.app (1.0 GB) and dist/DENBOX-AI-0.10.0-macOS-arm64.dmg
  (318 MB, sha256 d0829b69e8d63803871112878831de998bb1f8798d4576c6d81bc786d391900e). Ad hoc signed, not notarized
  (the build prints both RELEASE BLOCKER lines). The build checks the app copied out of the image with
  `codesign --verify --strict --deep`.
- Rebuilt after the signing changes (build script only; app source unchanged): sha256
  2a99a265b37de544f2cbf108cc8cd10937d2c7dc998eb71a07185d15b4110c71 (321 MB). The hand tests in
  CUSTOMER_INSTALL_TESTS.md ran on d0829b69…, built from the same app source.
- Rebuilt after the cloud-setup fixes: sha256 f1128fd9cf88cd603250837229dc27de485276bbc7b908b407c0fa0b7bcb7e83 (321 MB). Build's copy-out signature check passed; chats window
  suite PASS; cloud section checked in a window test (consent keeps position, empty and invalid token messages visible).

## 2026-12-15 · branch claude/sup-01, development image 0.10.8 (unsigned)
- Built by `package/build.command 0.10.8` in about two minutes. Ad hoc signature only; Gatekeeper rejects it. Not notarized.
- The app no longer contains the build Mac's home folder path; the build stops if it would. Runtime command scripts and `studio.py` are left out.
- Two builds from one commit differ in 3 of 25,935 files: one compiled Python file (`transformers/pipelines/.../automatic_speech_recognition.cpython-312.pyc`), the main program's signature, and the signature's seal.
- A CycloneDX bill of materials is written beside the image.
- Checked by `.engineering/tests/package/inspect_image.py --launch`: 37 of 37, including three isolated starts. Not checked: another Mac, a fresh account, /Applications.

## 2026-12-15 · repeatable app contents (branch claude/sup-01, commit 4afad78)
Two unsigned builds of 0.10.12 from the same commit have identical contents: 25,935 of 25,935 files inside `DENBOX AI.app` match by SHA-256. The build now compiles Python files in one process, which removed the three files that used to differ. The disk images themselves still differ in SHA-256, because the image container stores its own creation details. Signing with a Developer ID will add a timestamped signature, so signed builds will differ in their signatures by design.

## 2026-12-15 · why the disk image itself is not repeatable
Two builds of one commit give the same app, file for file (25,935 files, compared by SHA-256), but two different disk image files. The image is a new file system made by `hdiutil` through `dmgbuild` on every build: it gets a new volume identifier and new creation times, and the window layout file inside it stores an alias record with those values. This was reasoned from how the tools work and from the measured result (same contents, different image hash); the differing bytes were not traced one by one. Decision: a build is compared by the manifest of the app inside the image (`MANIFEST.sha256`, and `inspect_image.py`), not by the image hash. The image hash published beside a release identifies that one image. A signed and notarized image would differ again, because signatures and the notarization ticket carry times.

## 2026-12-15 · 0.10.13 (unsigned, development branch)
Built from `7320f95` on `claude/sup-01`. `dist/DENBOX-AI-0.10.13-macOS-arm64.dmg`, SHA-256 `bb9d1cba46eea332159347fc555b265b5af01241a857f822fa53dbb37d56129e`. Image inspection 37 of 37 with launch. Not signed, not notarized, not installed.
