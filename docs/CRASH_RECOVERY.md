# Crash detection and recovery (health.py, release.py)

- **Session marker** `session.json`: written at start, marked clean at quit. A start after an unclean end records `abnormal_end` and shows "did not close normally… Your chats are saved."
- **Crash loop**: 3 abnormal ends in 30 minutes → the app offers safe mode (it does not switch by itself).
- **Safe mode** (`safe-mode` file, Preferences → Diagnostics): no schedules, no connected tools, no plugin skills, no voice warm-up. Chats, files and Qwen4 still work. Leaving it takes effect at the next start. Nothing is deleted.
- **AI engine state** (`Breaker`): HEALTHY → DEGRADED after 3 worker failures in 10 min (owner told) → RECOVERY ATTEMPT on Restart AI Engine → RECOVERED on the next good answer → HEALTHY. Failed requests are never retried by themselves; Stop by the owner is not a failure.
- **Watchdog**: records a window stall over 6 s; tells the owner when a model worker is silent for 5 minutes.
- **Journal** `health.jsonl`: 400 lines max, mode 600, event kinds and counts only, no message text.
- **Repair**: recreates missing folders and moves drafts/imports older than a day (not waiting in a draft) to `repair-holding/<time>/`. It never deletes.
- **Report**: Export Diagnostic Report saves checks and events with the home folder and key-like strings removed; nothing is sent.
- Crash recovery never repeats payments or any external action.

Fault-injection test (`./stage.command health`, throwaway folder): three killed workers, frozen window, restart, recovery, report, crash loop → safe mode → leave safe mode. All 22 checks passed.

## 2026-12-15 · branch claude/sup-01
- A terminate signal now ends the app the way Quit does: typed text is saved, temporary chats are removed, the engine process is stopped and the ending counts as clean (`ended_by_signal` in `release.py`; test `.engineering/tests/sigterm.zsh`).
- A forced kill cannot be handled. It is recorded as not clean and noticed at the next start (checked on the packaged app by `.engineering/tests/package/inspect_image.py --launch`). Up to the last half second of typing can be lost.
- The project's diagnostics window test now also runs offline with a stand-in engine (`.engineering/tests/healthwin.zsh`).
The rest of this document was not re-read against the code in this pass.

## 2026-12-15 · damaged data (branch claude/sup-01)
- **History file that is not a readable database** (not a database, or cut short): the file is kept unchanged as `history.damaged-<date>-<time>.db` beside the new `history.db`, with its journal files. A new empty history starts. A notice says so and stays until OK is pressed; Diagnostics names the kept file. If a model is already chosen, the first-run setup is not shown again. Nothing is deleted. The kept file is not repaired by the app.
- **Busy or locked database:** not set aside; the error is reported as before.
- **Unreadable settings numbers** (current chat, last message number): safe values are used and the setting is rewritten.
- **Unreadable stored records** (attachment list, file list, answer statistics, waiting-file card): left out of what is shown, answered from, listed and exported. The stored record is not rewritten. Clean-up that deletes files still stops on such a record.
- **Full disk:** sending, attaching and saving a setting say the disk is full. The typed message and attached files stay in the box.
- Tests: `.engineering/tests/faultswin.zsh` (four modes), `.engineering/tests/store/test_damage.py`.
