# Project overview

## Purpose

KeyboardSync is a small Windows-first Python project for exploring screen-to-keyboard color synchronization on the user's Lenovo Legion Pro 5 16AFR10. The keyboard is reported as 24-zone RGB and enumerates as `VID_048D&PID_C195`.

The user wants an ambient effect based on the screen's lower edge: sample the bottom 10–15% of a display, split it into 24 equal-width cells, and eventually map each cell to a keyboard zone. The first behavior to validate was simplified to one shared color across all zones. The current active phase is earlier in that pipeline: analyze the whole screen, choose a representative dominant hue (including white), and show it in a live overlay without touching the keyboard.

## Current focus

- Keep the dominant-color overlay screen-only.
- Analyze the entire selected display using a weighted hue histogram, with a separate white candidate and a neutral average fallback.
- Update at a 30 frames/sec target and display the measured rate so the user can judge responsiveness.
- Let the user visually compare the sampled color to the screen before asking to connect this system to the keyboard.

## Environment and launch

- Operating system: Windows.
- Local project: `E:\E\Projects\Personal Projects\KeyboardSync`.
- Python environment: `.venv\Scripts\python.exe` (user installed Python 3.14.11 and the project dependencies there).
- Open the screen-only overlay: `Open-KeyboardSync-Screen-Preview.bat` or `.venv\Scripts\python.exe -m keyboardsync.preview`.
- The overlay defaults to monitor 1 and 30 fps. It accepts `--monitor N` and `--fps 1..30`.

## Boundaries

Screen analysis and keyboard output are separate systems. The screen preview must not open HID or apply any color to the keyboard. The project also has a color-picker UI and experimental output backends, but keep them out of the active preview task unless the user explicitly asks to integrate or operate them.

## Repository map

- `src/keyboardsync/` — implementation.
- `docs/DEVICE-PROTOCOL.md` — protocol facts and hardware caveats.
- `docs/REVERSE-ENGINEERING.md` — source and evidence notes.
- `context/` — assistant/developer handoff material.
- `CLAUDE.md` — root-level instructions for Claude and other coding assistants.
