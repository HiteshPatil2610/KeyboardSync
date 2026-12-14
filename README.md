# KeyboardSync

KeyboardSync is a modular screen-to-keyboard color prototype for Windows. It is being developed for a Lenovo Legion Pro 5 16AFR10 with a 24-zone RGB keyboard (`VID_048D&PID_C195`).

The project includes a modular screen-analysis core, a safe console preview, an experimental direct-HID writer, and a captured profile-update path for the C195 device. Both hardware outputs are opt-in and have not been verified on this exact laptop.

## What it does today

- Captures one selected monitor.
- Takes the bottom 12.5% of the screen by default and averages the whole band into one shared color for all 24 keyboard zones.
- Keeps an optional mode that analyzes 24 equal-width vertical strips independently and maps them from left to right across keyboard zones.
- Uses the sampled area's average color by default; you can switch to its most frequent quantized color.
- Smooths color changes to reduce flicker.
- Prints the colors as a dry-run by default.
- Can send the shared color to the Legion C195 HID interface through either an experimental direct stream or an explicitly confirmed saved-profile update.
- Includes a separate full-screen dominant-hue preview that does not access the keyboard.

The default `bottom-uniform` policy samples the bottom 10% to 15% of the screen, analyzes that entire band as one region, and repeats the resulting color for all 24 zones. This gives the whole keyboard one shared color that follows the screen's lower edge. The default `average` picker averages the sampled pixels; use `--picker dominant` to select the most frequent 4-bit RGB color bin instead. `bottom-band` remains available for independent colors per zone, and `uniform` samples the full screen as one shared color.

In `bottom-band` mode, the bottom band is divided into 24 vertical strips and mapped left to right. A user with a related C195 model reports the physical lighting as 24 thin vertical strips, but the ID order has not been confirmed on your laptop; add `--reverse-zones` if it appears mirrored. `bottom-uniform` sends one color to every zone, so orientation does not matter.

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

Capture one frame and preview the same bottom-band color for all 24 zones:

```powershell
keyboardsync --mode bottom-uniform --band-height 0.125 --picker average --monitor 1 --frames 1
```

The output should show the same RGB value repeated 24 times. Omit `--mode` to use this mode by default.

To preview different colors from each of the 24 screen cells instead:

```powershell
keyboardsync --mode bottom-band --band-height 0.125 --picker average --monitor 1 --frames 1
```

Inspect the matching keyboard HID interfaces without writing to them:

```powershell
keyboardsync --list-hid
```

Run the dry-run continuously at 20 frames per second, using one shared bottom-band color:

```powershell
keyboardsync --mode bottom-uniform --monitor 1 --fps 20 --frames 0
```

After checking the preview, enable the experimental direct-HID output explicitly:

```powershell
keyboardsync --backend legion-c195 --confirm-device --mode bottom-uniform --band-height 0.125 --picker average --monitor 1 --fps 20 --smoothing 0.2 --color-deadband 3 --c195-direct-refresh once --frames 0
```

The C195 backend reads the active profile, enables direct mode once, and sends zone colors only when the filtered output changes. The C195 `D0/A1` streaming path remains unverified. `--c195-direct-refresh each-frame` reasserts direct mode before every changed color frame for a controlled comparison; use it only if the one-time mode does not hold. The backend does not save or switch profiles or change brightness, and it asks the keyboard to leave direct mode on normal exit or Ctrl+C.

The captures also show Legion Space updating a static lighting profile with report `0xCB`. The optional `legion-c195-profile` backend uses that captured report format to write one shared color to the 24 zones of a selected profile. This changes the saved profile; it is not a confirmed low-latency streaming API. It is restricted to uniform color modes, requires both confirmation flags and an explicit profile ID, and repeated updates are capped at 2 frames per second. The captures used profile ID `5`; using that ID can replace its saved static-color settings. Start with a one-frame dry-run unless you have decided to overwrite a profile.

If you choose to update a saved profile, the hardware command is:

```powershell
keyboardsync --backend legion-c195-profile --confirm-device --confirm-profile-write --profile-id 5 --mode bottom-uniform --band-height 0.125 --picker average --monitor 1 --fps 2 --frames 0
```

To send one fixed red color instead of sampling the screen, use `--solid-color FF0000` and one frame:

```powershell
keyboardsync --backend legion-c195-profile --confirm-device --confirm-profile-write --profile-id 5 --solid-color FF0000 --frames 1
```

`--frames 1` sends one sampled color update and exits. `--frames 0` keeps sampling and may repeatedly change the selected saved profile; stop it with Ctrl+C. The profile-update path has only been matched to your Legion Space capture, not validated as continuous ambient lighting on the laptop.

## Color picker window

Double-click `Open-KeyboardSync-Color-Picker.bat` to open the lightweight Tkinter color picker. It uses standard Tkinter controls, offers eight named presets and a custom color picker, and shows a preview before applying. Press **Apply to keyboard** to write the color to saved profile 5. It adds no GUI packages and uses the same captured C195 profile report as the command-line backend.

The project environment and HID extra must already be installed. The Apply button updates saved profile 5, so its color is persistent. The app opens the keyboard HID interface only after you press Apply.

## Screen color preview

Double-click `Open-KeyboardSync-Screen-Preview.bat` to open a small always-on-top preview. It samples the complete selected monitor and ranks 10-degree hue bins by saturation-squared times brightness. The Windows capture path scales the monitor into a 64×36 analysis image; other capture paths analyze at up to 96×54. The winning hue and its neighboring bins are averaged into a representative screen color. Bright near-white pixels vote in a separate white bin, so white can be selected when it dominates the screen; mid-gray and very dark pixels do not vote. If neither a clear hue nor white dominates, the preview falls back to the sampled average. The preview shows each frame's measurement directly for easy comparison.

The overlay window is masked out of its own sample so the displayed swatch cannot feed back into the detected color. The window shows the selected hex color, histogram weight, color and white coverage, and an increasing frame counter to make live updates visible. The preview displays each frame's measured color without temporal smoothing. On Windows, it uses GDI to scale the monitor into a small 64×36 sample before analysis, requests 1 ms timer resolution while open for steadier frame scheduling, and reports the measured capture rate beside its 30 fps target. The timer request is released when the preview closes. It imports no keyboard backend and never sends HID reports or changes a lighting profile. Press **Pause** to hold the current result or **Close** to exit. The default update rate is 30 frames per second.

You can also start it from a terminal with `.venv\Scripts\python.exe -m keyboardsync.preview`. Add `--monitor 2` for another monitor or `--fps 5` for a slower update rate.

For a shared full-screen color instead of sampling only the bottom band:

```powershell
keyboardsync --mode uniform --frames 1
```

`--frames 0` runs until Ctrl+C. `--smoothing` is between `0` (hold the prior color) and `1` (no smoothing); the default is `0.2`. `--color-deadband 3` suppresses tiny per-zone changes, and identical output frames are not sent again. Dry-run colors are listed left to right. Add `--reverse-zones` if the keyboard order is mirrored.

## Hardware status and limitations

The backend targets `VID_048D&PID_C195`, HID usage page `0xFF89`, usage `0x07`. OpenRGB's generic controller contains Gen10 `0xD0` and `0xA1` handlers, but its controller UI treats C195 as keyboard-only and does not expose Direct mode for it. Its reported hardware streaming validation is for related PID `0xC197`. The C195 direct stream is therefore still an experiment. Another C195 owner describes 24 physical vertical strips; we sample left to right to match your requested screen effect, but the exact physical LED ID order is still unverified on this Windows machine. See [the protocol notes](docs/DEVICE-PROTOCOL.md).

Both C195 hardware paths are experimental and unverified on this laptop. The project does not auto-detect and start writing: dry-run is the default. Direct streaming requires `--backend legion-c195 --confirm-device`; profile updates additionally require `--confirm-profile-write` and `--profile-id`, and persist in the chosen profile. Direct mode is restored on normal shutdown; a forced process termination or system crash can bypass that cleanup. Actual LED behavior and Windows driver access still need on-device confirmation.

No SyncRGB or ASUS driver source was copied into this project. The original repository is used as a behavioral reference only.

## Layout

```text
src/keyboardsync/
  backend.py       dry-run and experimental C195 HID outputs
  capture.py       monitor capture
  cli.py           command-line entry point
  gui.py           preset and custom color picker window
  hue_analysis.py  full-screen weighted dominant-hue analyzer
  models.py        RGB and zone-frame types
  pipeline.py      policy + smoothing orchestration
  policies.py      shared bottom-band and per-cell color policies
  preview.py       screen-only color preview overlay
  smoothing.py     per-zone exponential smoothing
docs/
  DEVICE-PROTOCOL.md  clean-room notes and hardware verification status
```
