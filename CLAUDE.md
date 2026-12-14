# KeyboardSync assistant guide

Before making changes, read [`context/README.md`](context/README.md), then the project overview and progress tracker. Read the architecture and device notes when touching capture, color analysis, the UI, or HID code.

## Current user goal

The active phase is a **screen-only color preview** for the Lenovo Legion Pro 5 16AFR10. The user wants to inspect the chosen color and confirm the screen analysis before connecting it to keyboard lighting. Keep `keyboardsync.preview` screen-only: do not instantiate an output backend, open a HID device, send reports, or alter a saved lighting profile as part of preview work.

## Project constraints

- Keep the app lightweight. It is Python with Tkinter, Pillow, MSS, and Windows `ctypes`; avoid adding large UI or image-processing dependencies without a clear need.
- Preserve the separate boundaries between screen capture, color analysis, policies, UI, and device output.
- Treat the C195 `D0/A1` stream and saved-profile `0xCB` behavior according to [`docs/DEVICE-PROTOCOL.md`](docs/DEVICE-PROTOCOL.md). Clearly distinguish captured or user-observed behavior from hardware behavior that remains unverified.
- Keep keyboard output opt-in in the CLI. Never add automatic keyboard writes to a screen-preview flow.
- Update the relevant `context/` handoff files after significant architecture, UI, device, or progress changes.

## Local development

- Windows project folder: `E:\E\Projects\Personal Projects\KeyboardSync`
- Use the existing `.venv\Scripts\python.exe` environment when available.
- Screen preview: `.venv\Scripts\python.exe -m keyboardsync.preview`
- Preview options: `--monitor 1`, `--fps 30` (default; maximum 30).
- The visible **SCREEN ONLY** preview must not affect keyboard LEDs.
