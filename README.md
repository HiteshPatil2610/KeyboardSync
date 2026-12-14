# KeyboardSync

KeyboardSync is a modular screen-to-keyboard color prototype for Windows. It is being developed for a Lenovo Legion Pro 5 16AFR10 with a 24-zone RGB keyboard (`VID_048D&PID_C195`).

The repository was empty when development began. This first version provides a clean screen-analysis core and a console dry-run. It does **not** write to the keyboard yet: the HID identifier is known, but the exact control report and Windows ownership path have not been validated on this machine.

## What it does today

- Captures one selected monitor.
- Takes the bottom 12.5% of the screen by default and divides that band into 24 equal-width cells.
- Analyzes each cell independently and maps the colors left-to-right to 24 logical keyboard zones.
- Lets you choose the most frequent quantized color in each cell or the cell's average color.
- Smooths color changes to reduce flicker.
- Prints the colors as a dry-run. No HID/USB writes are sent.

The `bottom-band` policy implements the requested screen-extension effect. Its band height is configurable between 10% and 15%. The default `dominant` picker chooses the most frequent 4-bit RGB color bin in each cell and averages the original pixels in that bin. Use `--picker average` to average the cell's sampled pixels instead. `uniform` remains available as a full-screen comparison mode.

## Setup

Install Python 3.11 or newer, then from this folder run:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
```

## Usage

List monitors:

```powershell
keyboardsync --list-monitors
```

Capture one frame and print 24 colors from the bottom screen band:

```powershell
keyboardsync --mode bottom-band --band-height 0.125 --picker dominant --monitor 1 --frames 1
```

Run continuously at 10 frames per second:

```powershell
keyboardsync --mode bottom-band --monitor 1 --fps 10 --frames 0
```

Use one shared sampled-average color for every zone:

```powershell
keyboardsync --mode uniform --frames 1
```

`--frames 0` runs until Ctrl+C. `--smoothing` is between `0` (hold the prior color) and `1` (no smoothing). The dry-run output lists one hex color per logical zone, ordered from left to right.

## Current hardware boundary

The screen capture, policy, zone frame, smoothing, and output interface are independent modules. The actual Legion HID backend is intentionally not implemented until the command format and control ownership are confirmed. In particular, an advertised HID LampArray interface may not be the interface that visibly controls this keyboard.

No SyncRGB or ASUS driver source was copied into this project. The original repository is used as a behavioral reference only.

## Layout

```text
src/keyboardsync/
  backend.py       dry-run output and backend interface
  capture.py       monitor capture
  cli.py           command-line entry point
  models.py        RGB and zone-frame types
  pipeline.py      policy + smoothing orchestration
  policies.py      bottom-band cell analysis and comparison policy
  smoothing.py     per-zone exponential smoothing
```
