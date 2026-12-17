# Decisions (2026-12-14)
- Card/PayPal via the owner's hosted Stripe Payment Link and PayPal donate page, opened in the browser. Avoids any secret or card data in the app.
- No crypto on-ramp: consumer on-ramps deliver to the buyer's own wallet (see PAYMENT_INTEGRATION.md).
- Safe mode is offered, never forced; it takes effect at the next start so the running state is never half-changed.
- Health journal stores event kinds only, bounded to 400 lines.
- No DMG background: needs Finder scripting of the user's desktop session.
- Signing/notarization wired behind environment variables; without them the build says RELEASE BLOCKER.

## 2026-12-15 · branch claude/sup-01
- A history file that cannot be read as a database is kept under a new name and a new history is started, instead of the app refusing to open. Reason: the owner can use the app and nothing is deleted. Open to the owner's review.
- Videos (replaced on 2026-12-15): the limit of three still pictures is gone. Sheets of nine pictures keep the limit of four pictures per look, and longer videos are read in parts. Still no claim of watching the video.
- The history shown to the model keeps naming attached files after an answer, because the engine uses those names to find a picture or video to edit. The copied `Files:` line is removed from the stored answer instead.
- The real-model test links the owner's model read-only into a temporary profile and is kept out of the offline regression.
- Long documents keep their reading limits; the model is told exactly what part it was given. Reason: the limits protect answer time and memory, and an honest partial answer is better than a silent one. Reading a long document in several passes is a possible later feature.
- Silence is removed from recordings before transcription rather than changing Whisper settings. Reason: measured; the setting change replaced one invented sentence with another.
- A text or Markdown file is made on the model's own guess only when the request points at a file or the chat already has files. Reason: the guess was wrong for plain writing requests; named formats are decided by words in the request and are not affected.
- The real save panel is shown in tests but its Save button is not pressed by code (macOS refuses); that click is simulated and labelled so. Reason: no way to press it without a person or Accessibility permission.
- The computer agent extends the existing Computer and Browse modes through one gate instead of adding a new engine. Reason and full mapping: COMPUTER_AGENT.md.
- A refusal without a reason is final for the task, for the same control by any way. With a reason, other content may be asked about again. Reason: the directive asks that refusals cannot be worked around, and an owner who says what to change expects a second question.
- After Pause the waiting step is dropped rather than done. Reason: the owner may have changed the window.
- Dexter-1 is not added after a trial in isolation: no better than the model already loaded on the same pictures, for 4.4 GB, a second Python stack and more memory. Measurements: `.engineering/DEXTER.md`.
- A task from the chat box needs an explicit choice for each message. The app does not guess from the words. Reason: the directive says ordinary chat must not operate the Mac.
- A task from the chat is stored as a message with its report, and its step record is erased when the last message that refers to it is deleted. Reason: deleting a chat must not leave a record behind. Regenerate and Edit are not offered there, because they would repeat real actions.
- The report is given to the model in later messages, marked as data. Reason: the report can contain text from a page or an app.
- A press that nobody can confirm is sent twice at most in one task, whatever way leads to it. Reason: in a real-model test the agent pressed "Add note" six times because the app gave no sign; with "Send" that would be six messages.
- A task by voice needs a call word with a pause after it. Reason: "Computer science is …" must stay a question, and the choice must not depend on a model's guess. Approvals stay on the screen, because a voice can be anyone's, or a loudspeaker's.
- The check of the result is a second prompt to the same model, not a second model. Reason: a second model would need more memory than most Macs have. The app's own record limits what it may say.
- Performance modes change thinking room, video detail, sleep and preloading, never the model or its weights. Reason: the owner chose the model, and a mode must not change the quality of answers silently.
