# Project overview

## Purpose

KeyboardSync is a small Windows-first Python project for exploring screen-to-keyboard color synchronization on the user's Lenovo Legion Pro 5 16AFR10. The keyboard is reported as 24-zone RGB and enumerates as `VID_048D&PID_C195`.

The user wants an ambient effect based on screen color. The longer-term concept is to sample the bottom 10–15% of a display, split it into 24 equal-width cells, and map those cells to the keyboard zones. The first validated analysis stage instead selects one dominant color from the complete screen. The current task connects that color to all 24 keyboard zones with an explicit Start/Stop control.

## Current focus

- Keep the overlay screen-only until the user presses Start sync.
- Analyze the entire selected display using a weighted hue histogram, with a separate white candidate and a neutral average fallback.
- Update at a 30 frames/sec target and display the measured rate so the user can judge responsiveness.
- When requested, apply the selected color to all 24 zones through temporary C195 direct mode, with output smoothing and change filtering.

## Environment and launch

- Operating system: Windows.
- Local project: `E:\E\Projects\Personal Projects\KeyboardSync`.
- Python environment: `.venv\Scripts\python.exe` (user installed Python 3.14.11 and the project dependencies there).
- Open the preview: `Open-KeyboardSync-Screen-Preview.bat` or `.venv\Scripts\python.exe -m keyboardsync.preview`.
- The overlay defaults to monitor 1 and 30 fps. It accepts `--monitor N` and `--fps 1..30`.

## Boundaries

Screen analysis and keyboard output remain separate systems. Preview launch is screen-only; HID opens only after the user presses Start sync. The active preview integration uses the experimental direct stream and must never write to a saved profile.

## Repository map

- `src/keyboardsync/` — implementation.
- `docs/DEVICE-PROTOCOL.md` — protocol facts and hardware caveats.
- `docs/REVERSE-ENGINEERING.md` — source and evidence notes.
- `context/` — assistant/developer handoff material.
- `CLAUDE.md` — root-level instructions for Claude and other coding assistants.
