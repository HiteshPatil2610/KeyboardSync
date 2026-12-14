# KeyboardSync

KeyboardSync is a modular screen-to-keyboard color prototype for Windows. It is being developed for a Lenovo Legion Pro 5 16AFR10 with a 24-zone RGB keyboard (`VID_048D&PID_C195`).

The repository was empty when development began. The project now includes a modular screen-analysis core, a safe console preview, and an experimental direct-HID writer for the C195 device. The writer is opt-in and has not been verified on this exact laptop.

## What it does today

- Captures one selected monitor.
- Takes the bottom 12.5% of the screen by default and divides that band into 24 equal-width cells.
- Analyzes each cell independently and maps the colors left-to-right to 24 logical keyboard zones.
- Lets you choose the most frequent quantized color in each cell or the cell's average color.
- Smooths color changes to reduce flicker.
- Prints the colors as a dry-run by default.
- Can stream colors to the experimental Legion C195 HID interface when explicitly enabled.

The `bottom-band` policy implements the screen-extension effect. Its band height is configurable between 10% and 15%. The default `dominant` picker chooses the most frequent 4-bit RGB color bin in each cell and averages the original pixels in that bin. Use `--picker average` to average the cell's sampled pixels instead. `uniform` remains available as a full-screen comparison mode.

The 24 screen cells map in left-to-right order to C195 zone IDs `1..24`. The keyboard's published zone layout is 4 rows by 6 columns, so the flattened mapping is row-major. This assumes the published zone order matches your keyboard's visible left-to-right orientation; confirm it visually before relying on the mapping.

## Setup

Install Python 3.11 or newer, then from this folder run:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
```

For the optional HID backend, install its extra:

```powershell
python -m pip install -e ".[hid]"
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

Inspect the matching keyboard HID interfaces without writing to them:

```powershell
keyboardsync --list-hid
```

Run the dry-run continuously at 10 frames per second:

```powershell
keyboardsync --mode bottom-band --monitor 1 --fps 10 --frames 0
```

After checking the preview, enable hardware output explicitly:

```powershell
keyboardsync --backend legion-c195 --confirm-device --mode bottom-band --band-height 0.125 --picker dominant --monitor 1 --fps 10 --frames 0
```

The C195 backend reads the active profile, enables direct mode, and streams zone colors. It does not save or switch profiles or change brightness. On normal exit or Ctrl+C it asks the keyboard to leave direct mode. Close Lenovo lighting utilities or other RGB tools if they are already controlling the HID interface.

Use one shared sampled-average color for every zone:

```powershell
keyboardsync --mode uniform --frames 1
```

`--frames 0` runs until Ctrl+C. `--smoothing` is between `0` (hold the prior color) and `1` (no smoothing). The dry-run output lists one hex color per logical zone, ordered from left to right.

## Hardware status and limitations

The backend targets `VID_048D&PID_C195`, HID usage page `0xFF89`, usage `0x07`. OpenRGB's Gen10 controller code explicitly includes PID `0xC195` and implements direct mode (`0xD0`) plus per-LED updates (`0xA1`). Its related Legion 7 Gen 10 report documents successful direct-mode streaming on PID `0xC197`; that is encouraging protocol evidence, not a test on your C195 keyboard. The KeyRGB project documents C195 as a 4×6/24-zone device with IDs `1..24`. See [the protocol notes](docs/DEVICE-PROTOCOL.md).

The C195 HID backend is experimental and unverified on this laptop. The project does not auto-detect and start writing: dry-run is the default, and hardware access requires both `--backend legion-c195` and `--confirm-device`. Direct mode is restored on normal shutdown; a forced process termination or system crash can bypass that cleanup. Actual LED order and Windows driver access still need confirmation on the machine.

No SyncRGB or ASUS driver source was copied into this project. The original repository is used as a behavioral reference only.

## Layout

```text
src/keyboardsync/
  backend.py       dry-run and experimental C195 HID output
  capture.py       monitor capture
  cli.py           command-line entry point
  models.py        RGB and zone-frame types
  pipeline.py      policy + smoothing orchestration
  policies.py      bottom-band cell analysis and comparison policy
  smoothing.py     per-zone exponential smoothing
docs/
  DEVICE-PROTOCOL.md  clean-room notes and hardware verification status
```
