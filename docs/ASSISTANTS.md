# Assistants: component specification

Status: on branch `claude/sup-01`, not installed. Each claim below is marked **[observed]** (seen in a test run), **[measured]** (a number from a run on this Mac, M4 Max 48 GB), **[spec]** (what the code is written to do, read from the source) or **[assumption]** (not tested).

## 1. Identity and responsibility
| Part | File | Does | Does not |
|---|---|---|---|
| Storage | `store.py`: table `assistants(id, name, instructions, docs, updated)`, column `rooms.assistant`, `Store.assistants()`, `Store.assistant(id)`, actions `assistantSave`, `assistantDelete`, `new` with `assistant` | keeps assistants, links a chat to one, validates input | read documents, talk to a model |
| Answering | `studio.py` `ask` (copied to `release.py`) | puts the assistant's instructions before the chat's own; switches Knowledge on and limits it to the assistant's documents | decide what the answer says |
| Search limit | `knowledge.py` `search(db, query, limit, docs)`; `coordinator.py` reads `HARBOR_KNOWLEDGE_DOCS` | searches only the given documents, by words and by meaning | rank by assistant; widen the search when nothing is found |
| Prompt | `worker4.py` (chat), `talkworker.py` (voice) | sends up to 6,000 characters of instructions to the model | treat document text as instructions |
| Interface | `assistants.js`, `studio.html` (sidebar button, command list, empty chat, chip below the message box, Preferences page) | shows, edits, starts chats | store anything itself |

Upstream: the owner (names and instructions), Knowledge (documents). Downstream: the local model.

## 2. Contracts
- `assistantSave {id?: int, name: str, instructions: str, docs: [int]}` → the full chat packet plus `assistantSaved: id`, or `{assistantError: str}` with nothing saved. **[spec, observed in tests/test_assistants.py]**
  - name: trimmed, 1–60 characters; empty is refused.
  - instructions: trimmed, cut to 4,000 characters (`ASSISTANT_TEXT`).
  - docs: positive integers below 2^62. Anything else refuses the whole save. Stored sorted and once each, at most 500.
  - an `id` that no longer exists makes a new assistant. At most 200 assistants (`ASSISTANT_COUNT`); editing still works at the limit.
- `assistantDelete {id}`: deletes the assistant and unlinks its chats, which keep every message. Its documents stay in Knowledge. **[spec, observed]**
- `new {assistant}`: the chat is named after the assistant and linked to it. Ignored for temporary chats, legal cases and unknown numbers. **[spec, observed]**
- Copies and branches of a chat keep its assistant. **[observed]**
- Packet: `rooms[i][12]` is the chat's assistant number or null. `assistants` is `[[id, name, instructions, docs, damaged]]`, by name. **[spec]**

## 3. States of a chat
| Assistant | Knowledge switch | Documents searched |
|---|---|---|
| none | off | none |
| none | on | all |
| without documents | off / on | none / all (the switch decides) |
| with documents | ignored and hidden | only its own; none left → a fixed message, no model answer |
| with an unreadable document list | – | no answer: a message asks to save it again |
| any, legal case | – | none (cases have their own documents) |
| with documents, cloud model chosen | – | no answer: a message asks for a model on this Mac |

Persistence: in `history.db` with the chats, so a chat backup covers both. Chat export (JSON) does not include assistants or the link: an imported chat is an ordinary chat. **[spec, limitation]**

## 4. Security
- The owner's instructions are trusted; they are labelled as the owner's in the system prompt. Document passages remain data and are labelled so. An instruction planted in a document was not obeyed in the Knowledge window test. **[observed, 0.12.0]**
- Restricting to an assistant's documents is done by the database query, not by asking the model. A passage from another document cannot reach the model. **[spec, observed in unit test]**
- A removed or unreadable document list never widens the search to all documents. **[spec, observed]**
- Database values are bound as parameters. Document numbers must be integers before they reach SQL. **[spec, observed: a text value is refused]**

## 5. Failure behaviour
| Fault | Result | Evidence |
|---|---|---|
| empty name | refused with a reason, nothing saved | unit test, window test |
| malformed document list | refused, nothing saved | unit test |
| its documents removed from Knowledge | says so; the edit page offers to forget them | unit test, window test |
| stored list damaged | answers nothing, asks to save again; saving repairs it | unit test |
| deleted while one of its chats is open | the chat becomes ordinary, messages kept | window test |
| main button narrowed to an icon by a page style | found in a screenshot, fixed; the window test now measures button widths | window test |
| deleted while it is answering | that answer finishes with the instructions read at the start | **[assumption]**, not tested |
| 201st assistant | refused with a reason | unit test |
| older history without assistants | opens unchanged, gains the table and column | unit test |

## 6. Cost
**[measured]** Real Qwen4 through `coordinator.py`, 3 runs per case, question "What is 17 plus 25?", each run a fresh process (it loads the model: 4.6–4.8 s of each run). All 9 answers were "42".

| Instructions | Prompt tokens | Median seconds, start to answer |
|---|---|---|
| none | 83 | 6.37 |
| about 1,000 characters | 312 | 6.51 |
| 4,000 characters (the most) | 945 | 6.99 |

So the longest instructions cost about 0.6 s per answer here: roughly 0.7 ms per added prompt token, about 4.6 characters per token for this English text. Storage is one row per assistant. Search limited to an assistant's documents filters in SQL before ranking, so it compares fewer sentences, not more (**[spec]**, not timed).

Search over documents is unchanged from Knowledge: a 200-page PDF adds in 37 s; a search took 15 ms after the first (**[measured]**, docs/TEST_MATRIX.md).

## 7. Not done
- Assistants and their links are not in chat exports.
- No per-assistant model choice, temperature, starter questions or picture.
- Answer quality depends on the model following instructions. That was observed for one made-up instruction (pirate voice), not measured over many.
