# DENBOX AI parity matrix (section 48)

14 December 2026, development copy, not installed. This compares kinds of feature, based on general knowledge of these products. The reference apps were not opened or measured side by side. "Verified" has the same meaning as in DENBOX-FEATURES.md, which holds the detail.

| Reference app | Feature | DENBOX equivalent | Status | Test | Evidence | Limitation |
|---|---|---|---|---|---|---|
| ChatGPT, Claude | Chat history, rename, pin, search, archive | Sidebar, Trash, message search | Verified | `stage.command chats` | context/validation/denbox-slice1, denbox-agent | Search matches words, not meaning |
| ChatGPT, Claude | Edit, retry, branch | Message versions and branches | Verified | chats | same | One language model only |
| ChatGPT, Claude | Temporary chat | Temporary chat, erased on leaving | Verified | chats, test_chats | same | |
| ChatGPT | Memory | Notes for every chat or one project | Verified | chats | denbox-agent/settings-memory.png | Written by the owner only, never inferred |
| ChatGPT, Claude | Projects | Project groups, notes and legal cases | Partly | chats, legal | same | No shared project files outside legal cases |
| Claude | Artifacts | Preview panel and Files library | Partly | chats, verify, `stage.command more` | denbox-slice5 | Editing and comparison for text files; Word, Excel and PDF cannot be edited in place |
| ChatGPT, Gemini | Web research | Public reference lookup, U.S. regulations, one approved web page at a time | Partly | legal, more | legal-phase2, denbox-slice5 | No general web search or deep research |
| ChatGPT, Gemini | Live voice | Voice chat, all on this Mac | Partly | `stage.command voice` | denbox-voice | Owner confirmed it works with their own microphone (2026-12-14). Takes turns: it cannot be talked over. macOS voices sound less natural than cloud voices |
| ChatGPT, Gemini | Pictures and video | Existing local engines | Implemented | not retested | assessment.md | Below cloud quality |
| VS Code, Cursor | Files, editor, search, Git, terminal | Code workspace | Verified | `stage.command code` | denbox-workspace | No language servers, debugger or extensions |
| Cursor, Claude Code, Codex | Coding agent | Agent with Ask, Plan, Edit, Agent modes | Verified | `stage.command agent`, test_agent | denbox-agent | Tested on a three-file project. One task at a time. Every command asks |
| Claude Code, Codex | Unattended runs | None | Blocked | none | | Needs an owner decision on command execution |
| Claude, ChatGPT | Computer and browser use | Separate browser window and app control, with approvals | Partly | `stage.command away` | denbox-browse | App control waits for the owner's macOS permission. No pointer, no sign-ins kept, real sites barely tested |
| Claude, ChatGPT, Cursor | Plugins, connectors, MCP | MCP connections, skills and plugins from a folder | Partly | `stage.command tools` | denbox-tools | Tools only in the coding agent. No browser sign-in, catalogue, hooks or plugin agents |
| ChatGPT, Claude | Scheduled tasks | Scheduled tasks | Partly | more, test_pages | denbox-slice5 | Only while the app is open |
| All | Signed download and updates | None | Blocked | none | | Needs a Developer ID, relocatable packaging and licence review |
