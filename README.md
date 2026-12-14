# KeyboardSync

KeyboardSync is a modular screen-to-keyboard color prototype for Windows. It is being developed for a Lenovo Legion Pro 5 16AFR10 with a 24-zone RGB keyboard (`VID_048D&PID_C195`).

The repository was empty when development began. The project now includes a modular screen-analysis core, a safe console preview, and an experimental direct-HID writer for the C195 device. The writer is opt-in and has not been verified on this exact laptop.

## What it does today

- Captures one selected monitor.
- Takes the bottom 12.5% of the screen by default and divides the band into 24 equal-width vertical strips.
- Analyzes each strip independently and maps strips from left to right across the keyboard zones.
- Uses each cell's average color by default; you can switch to its most frequent quantized color.
- Smooths color changes to reduce flicker.
- Prints the colors as a dry-run by default.
- Can stream colors to the experimental Legion C195 HID interface when explicitly enabled.

The `bottom-band` policy implements the screen-extension effect. Its band height is configurable between 10% and 15%. The default `average` picker averages each cell's sampled pixels. Use `--picker dominant` to choose the most frequent 4-bit RGB color bin in each cell and average the original pixels in that bin. `uniform` remains available as a full-screen comparison mode.

The screen is sampled as 24 vertical strips, left to right, to create the screen-edge extension you described. OpenRGB names the C195 IDs as a logical 4×6 matrix, while a user with a related C195 model reports the physical lighting as 24 thin vertical strips. The physical ID-to-strip order has not been confirmed on your laptop. If colors run backward, add `--reverse-zones`.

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
keyboardsync --mode bottom-band --band-height 0.125 --picker average --monitor 1 --frames 1
```

Inspect the matching keyboard HID interfaces without writing to them:

```powershell
keyboardsync --list-hid
```

Run the dry-run continuously at 20 frames per second:

```powershell
keyboardsync --mode bottom-band --monitor 1 --fps 20 --frames 0
```

After checking the preview, enable hardware output explicitly:

```powershell
keyboardsync --backend legion-c195 --confirm-device --mode bottom-band --band-height 0.125 --picker average --monitor 1 --fps 20 --smoothing 0.2 --color-deadband 3 --c195-direct-refresh once --frames 0
```

The C195 backend reads the active profile, enables direct mode once, and sends zone colors only when the filtered output changes. The C195 `D0/A1` streaming path remains unverified. `--c195-direct-refresh each-frame` reasserts direct mode before every changed color frame for a controlled comparison; use it only if the one-time mode does not hold. The backend does not save or switch profiles or change brightness, and it asks the keyboard to leave direct mode on normal exit or Ctrl+C.

Use one shared sampled-average color for every zone:

```powershell
keyboardsync --mode uniform --frames 1
```

`--frames 0` runs until Ctrl+C. `--smoothing` is between `0` (hold the prior color) and `1` (no smoothing); the default is `0.2`. `--color-deadband 3` suppresses tiny per-zone changes, and identical output frames are not sent again. Dry-run colors are listed left to right. Add `--reverse-zones` if the keyboard order is mirrored.

## Hardware status and limitations

The backend targets `VID_048D&PID_C195`, HID usage page `0xFF89`, usage `0x07`. OpenRGB's generic controller contains Gen10 `0xD0` and `0xA1` handlers, but its controller UI treats C195 as keyboard-only and does not expose Direct mode for it. Its reported hardware streaming validation is for related PID `0xC197`. The C195 direct stream is therefore still an experiment. Another C195 owner describes 24 physical vertical strips; we sample left to right to match your requested screen effect, but the exact physical LED ID order is still unverified on this Windows machine. See [the protocol notes](docs/DEVICE-PROTOCOL.md).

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
