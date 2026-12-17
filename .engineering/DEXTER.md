# Dexter-1, evaluated on 2026-12-15

Decision: **not added to DENBOX**. It stays an isolated trial in `build/lab/dexter/` (git-ignored). Deleting that folder removes all of it.

## What it is and where it came from
- `SteelmanLabs/Dexter-1-0.8B`, revision `145b45ae6225c1623f0da38c93705b7cb0a6a4c6`, Apache-2.0, based on Holo-3.1-0.8B. All 16 files match the hashes the publisher lists. The weights are safetensors (4,433,456,944 bytes), so loading them runs no code.
- Code `Steelman-Labs/dexter` at `d0599e341ebfc1e4327d3c1020105bc5c9c7f20e`, Apache-2.0. Only its model classes were run. Its client, which moves the real mouse, was never started. Its "tell your agent to install" text was not followed.
- It asks for Python 3.13; its model part ran on 3.12. Packages (torch, transformers 5.3.0, lerobot 0.5.1 and what they need) were installed as ready-made wheels only.

## How it was tested
`zsh .engineering/tests/dexter.zsh 40 <folder>`: no network, no reading of the home folder outside the lab, no real mouse, drawn 1280x800 screens, a drawn pointer. `.engineering/tests/where.py` asks the owner's Qwen4 about the same 160 pictures, in the way the app's look step does. REAL models, SYNTHETIC screens, M4 Max with 48 GB.

| 40 of each | Dexter-1: right control clicked | Qwen4: right place named |
|---|---|---|
| Button with text | 40 | 40 |
| Tick box | 40 | 39 |
| Icon without text | 35 (5 wrong) | 40 |
| Not on the screen | 40 refused | 39 refused, 1 wrong |
| Time | 270 ms a step, mostly 2 steps | 1,407 ms, one look |
| Memory at the peak | 3.3 GB on top of the language model | 23.2 GB, already loaded for the task |

Not tested: real apps, dragging, scrolling, small or crowded windows, other screen sizes.

## Why not
The model that is already loaded is at least as accurate on these screens. Every press waits for the owner's click, so a second saved per press is not felt. The price would be a 4.4 GB download, a second Python stack and more memory. It is worth another look if dragging is added: that is what it is made for and what DENBOX cannot do. It would then only propose places to the same gate.
