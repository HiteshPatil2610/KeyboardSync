# KeyboardSync assistant guide

Before making changes, read [`context/README.md`](context/README.md), then the project overview and progress tracker. Read the architecture and device notes when touching capture, color analysis, the UI, or HID code.

## Current user goal

The active phase connects the dominant screen color to the Lenovo Legion Pro 5 16AFR10 keyboard. Keep preview launch screen-only. Open the C195 HID interface only after the user presses **Start sync**; Stop and Close should attempt to return control to firmware lighting. Never update a saved profile from this preview.

## Project constraints

- Keep the app lightweight. It is Python with Tkinter, Pillow, MSS, and Windows `ctypes`; avoid adding large UI or image-processing dependencies without a clear need.
- Preserve the separate boundaries between screen capture, color analysis, policies, UI, and device output.
- Treat the C195 `D0/A1` stream and saved-profile `0xCB` behavior according to [`docs/DEVICE-PROTOCOL.md`](docs/DEVICE-PROTOCOL.md). Clearly distinguish captured or user-observed behavior from hardware behavior that remains unverified.
- Keep keyboard output opt-in. Never open HID or send reports automatically when the preview starts.
- Update the relevant `context/` handoff files after significant architecture, UI, device, or progress changes.

## Local development

- Windows project folder: `E:\E\Projects\Personal Projects\KeyboardSync`
- Use the existing `.venv\Scripts\python.exe` environment when available.
- Screen preview: `.venv\Scripts\python.exe -m keyboardsync.preview`
- Preview options: `--monitor 1`, `--fps 30` (default; maximum 30).
- The preview shows **SCREEN ONLY** until Start sync is pressed, then shows **SYNC ACTIVE**.
