# Permissions (Preferences → Setup)

| Permission | Used for | Requested when | If declined |
|---|---|---|---|
| Files and folders | Only files you pick, drop or paste | Never (no Full Disk Access) | — |
| Microphone | Live voice chat; processed on this Mac | First voice chat, by helper "DENBOX Microphone" | Voice off, typing works |
| Accessibility | Computer use, apps you allow | First computer-use task, by "DENBOX Control" | Computer use off |
| Screen Recording | Optional pictures for computer use | Same | Agent works from controls only |
| Keychain | Passwords for your connections | When you save one | Cannot save connection passwords |
| Network | Web search, pages, connections when you ask | — | Everything else offline |
| Notifications, Camera | Not used | Never | — |

Status shown is read from real outcomes (voice session result, computer-use status check); nothing is shown as granted without macOS having granted it. "Open System Settings" opens the matching Privacy pane. The Setup page opens once on the first start of the packaged app.

## 2026-12-15 · checked on development image 0.10.9
The main app declares no permission text. The microphone helper declares one (microphone, for voice chat). No other usage description exists in the app or its three helper apps (`.engineering/tests/package/inspect_image.py`). The permission prompts themselves, and denied or restricted states, were not exercised. The rest of this document was not re-read in this pass.
