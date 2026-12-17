# DENBOX AI v0.16.0 — Developer Preview (Unsigned / Not Notarized)

**For developers and technical testers only.** Not recommended for ordinary use or anything production-critical.
This is a pre-release. It is not a stable consumer release, and it is not linked to any automatic-update channel.

## What it is

DENBOX AI is a private AI workspace for Apple silicon Macs. Chats, documents and files stay on your Mac, and the
language model runs locally with MLX. Cloud models are optional, off by default, and used only after you choose
one and agree to what is sent. No AI model is included in the download: you choose one in the app, which shows
whether it fits your Mac before downloading, or you point it at an MLX model folder you already have.

Requirements: a Mac with Apple silicon (M1 or later) and macOS 14 or later. The memory needed depends on the model.

## Licence

DENBOX AI is distributed under the [MIT License](../LICENSE), Copyright (c) 2026 Lochan Pokharel. Bundled
third-party components keep their own licences ([THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md),
[docs/DEPENDENCIES.md](DEPENDENCIES.md)), and every AI model keeps its publisher's licence.

## Important: this build is not signed by Apple

This app has **no Developer ID signature** (it is signed ad hoc only) and **has not been notarized by Apple**.
Apple has not checked it. macOS will probably refuse to open it normally and say that it cannot verify the app.

- Do not override macOS protections unless you trust the source and have checked the download yourself. Compare
  the file's SHA-256 with `SHA256SUMS.txt` in this release (`shasum -a 256 <file>` in Terminal).
- Apple's instructions: https://support.apple.com/en-us/102445
- An informed tester who has checked the download can try to open the app once. If macOS then offers it, go to
  **System Settings → Privacy & Security** and click **Open Anyway** for DENBOX AI.
- Never disable Gatekeeper, System Integrity Protection or other system-wide security settings for this app.
  If macOS reports **malware**, do not open the app; delete it and report it (see SECURITY.md).

## What is new in 0.16.0

- **Check a model folder**: Preferences → Models reads any model folder without running anything and lists every
  problem, each with what to do.
- **Safer diagnostic reports**: tokens, passwords, e-mail addresses and personal folder names are removed.
- **Remove data from this Mac**: choose what to move to the Trash. Uninstalling the app keeps your data.
- **Back up and restore** your chats, files, cases and knowledge documents, checked file by file.
- The About page states the licence. Full list: [docs/CHANGELOG.md](CHANGELOG.md).

## Known limitations

- Unsigned and not notarized (see above). Signing needs an Apple Developer Program membership, which the project
  does not have yet.
- No automatic updates. To update, download a newer release and replace the app; your data folder is kept.
- Picture, video and speech engines are optional and are not included in this download.
- Test results for this exact build are in `BUILD_VERIFICATION.md`, attached to this release.
