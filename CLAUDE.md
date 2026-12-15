# KeyboardSync assistant guide

Before making changes, read [`context/README.md`](context/README.md), then the project overview and progress tracker. Read the architecture and device notes when touching capture, color analysis, the UI, or HID code.

## Current user goal

The full-screen preview connects one dominant color to the Lenovo Legion Pro 5 16AFR10 keyboard. Keep preview launch screen-only. Open the C195 control and LampArray interfaces only after **Start sync**. Release both on Stop, Quit or failure. Never update a saved profile from this preview. Windows X and Escape hide both live tools to the tray. Preserve active output while hidden.

## Project constraints

- Keep the app lightweight. It is Python with Tkinter, Pillow, MSS, and Windows `ctypes`; avoid adding large UI or image-processing dependencies without a clear need.
- Preserve the separate boundaries between screen capture, color analysis, policies, UI, and device output.
- See [`docs/DEVICE-PROTOCOL.md`](docs/DEVICE-PROTOCOL.md) for the verified C195 handoff, range writes, and zone readback. The legacy `D0/A1` CLI experiment failed the color check. Keep `0xCB` profile writes separate.
- Keep keyboard output opt-in. Never open HID or send reports automatically when the preview starts.
- Update the relevant `context/` handoff files after significant architecture, UI, device, or progress changes.

## Local development

- Windows project folder: `E:\E\Projects\Personal Projects\KeyboardSync`
- Use the existing `.venv\Scripts\python.exe` environment when available.
- Screen preview: `.venv\Scripts\python.exe -m keyboardsync.preview`
- Preview options: `--monitor 1`, `--fps 30` (default; maximum 30).
- The preview shows **SCREEN ONLY** until Start sync is pressed, then shows **SYNC ACTIVE**.
