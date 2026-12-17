# DENBOX AI 0.15.0 — release report (2026-12-16)

**Image:** dist/DENBOX-AI-0.15.0-macOS-arm64.dmg (320 MB), sha256 `d6c83ea197f2bc42b52cb2dc45088a649a4e0bb1d6bf37afc8242c7202abc506`
**Source:** branch `claude/final` (from `claude/sup-01` 007e286). **Installed:** yes, on the owner's Mac, at the owner's request.
**Verdict:** NOT READY FOR PUBLIC RELEASE (signing, notarization and the other owner-only blockers in RELEASE_BLOCKERS.md).

## New in 0.15.0
Animated support button (beer foam erupting, cookies, hot coffee; same support page). Tests updated for 0.11–0.14 changes.

## Verified on this Mac (M4 Max, 48 GB, macOS 27)
| Check | Result |
|---|---|
| ./check.command | PASS |
| .engineering/tests/regression.py | 55/55 |
| Window suites on 0.14 code: smoke verify more tools attach health support code legal knowledge assistants compare voice away | PASS |
| chats, agent (after updating 3 outdated checks) | PASS |
| Final code: unit, regression 55/55, smoke, chats with the new button | PASS |
| inspect_image.py --launch on the image | 37/37 |
| Customer check (app copied out of the image, test profile): answer, button rotation, support page with nine options and BTC default, bundle unchanged after quitting | PASS |
| Installed: identical to image, opened twice, owner data 3 chats / 23 messages unchanged | PASS |

## Observed and not explained
Once, during the first chats run, the support page was open during a chat step without the test opening it. Not
reproduced with a recorder on every request to open it; the app opens it only on a click. The recorder stays in the test.

## Not verified
Developer ID signature, notarization, Gatekeeper on another Mac; other Macs and macOS versions; cloud AI end-to-end; card/PayPal links.

## Rollback
App: ~/Library/Application Support/DENBOX backups/2026-12-16-before-0.15.0. Source: rollback/2026-12-16-before-final/ or branch claude/sup-01.
