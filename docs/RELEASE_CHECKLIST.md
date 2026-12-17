# Release checklist
- [ ] `./check.command` PASS
- [ ] Window suites PASS: smoke chats verify more tools away voice agent code legal attach health support
- [ ] `package/build.command X.Y.Z` with `DENBOX_SIGN_ID` and `DENBOX_NOTARY_PROFILE` set; notarytool status **Accepted**; `spctl` accepts the DMG
- [ ] Open the DMG on a second Mac or new user account; first-run Setup page appears; Diagnostics all OK
- [ ] Preferences → Diagnostics → Check Application Integrity: OK
- [ ] Support page: nine codes verified, BTC default; Stripe link tested in test mode first
- [ ] Rollback copy of the previous app kept; CONTINUITY.md and CHANGELOG.md updated

## 2026-12-15 · additions from branch claude/sup-01
- Build only with `package/build.command` from this branch or later: it stops if the app would contain the build Mac's home folder path. Do not publish images 0.9.0 to 0.10.0.
- After building, run `.engineering/tests/package/inspect_image.py <image> --launch` and keep its output with the image.
- Still required before any release and not done: Developer ID signature, notarization and stapling, Gatekeeper acceptance, a check on a second Mac or fresh account, a real model run, the owner's explicit publication approval.
