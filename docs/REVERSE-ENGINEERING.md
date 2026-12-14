# Reverse-engineering notes

These notes separate behavior traced from source from hardware behavior that still needs validation. The implementation in this repository is independently written; it does not copy SyncRGB source.

## SyncRGB-Ambient-Light source findings

Review target: `shantoshdurai/SyncRGB-Ambient-Light`, commit `b3f3318d939abc705cbf02665bc34e615240e2b6`.

The relevant app is `asus-keyboard-sync`. Its high-level flow is:

```text
monitor capture -> color extraction -> color adjustment -> smoothing -> write threshold -> device writer
```

The Windows capture path tries DXCam and can fall back to MSS. The `vibrant` policy crops 15% from the top and bottom and 5% from the sides, samples a pixel grid, filters dark/low-chroma pixels, and selects a weighted hue bucket from an 18-bin histogram. Brightness and chroma affect each sample's weight, so the result is not a literal area-majority color. The runtime CLI uses a default sampling stride of 50 pixels; the standalone function default is 40. `average` mode computes a sampled mean after cropping the top and bottom. The loop then boosts saturation/intensity, applies an exponential moving average, and skips small changes.

The output module is ASUS-specific: Windows opens `\\.\ATKACPI` and invokes ASUS WMI/ATKACPI methods; Linux writes ASUS `asus-nb-wmi` sysfs nodes. That output path does not apply to this Lenovo keyboard.

Source references:

- [Color extraction and transforms](https://github.com/shantoshdurai/SyncRGB-Ambient-Light/blob/b3f3318d939abc705cbf02665bc34e615240e2b6/asus-keyboard-sync/keyboard_sync.py#L31-L148)
- [Capture and device update loop](https://github.com/shantoshdurai/SyncRGB-Ambient-Light/blob/b3f3318d939abc705cbf02665bc34e615240e2b6/asus-keyboard-sync/keyboard_sync.py#L498-L539)
- [ASUS controller implementation](https://github.com/shantoshdurai/SyncRGB-Ambient-Light/blob/b3f3318d939abc705cbf02665bc34e615240e2b6/asus-keyboard-sync/tuf_keyboard.py#L24-L54)

The checked SyncRGB tree had no root `LICENSE` or `COPYING` file. This project uses those observations as a behavioral reference and does not copy its implementation.

## Target keyboard evidence

- User-reported target: Windows, Lenovo Legion Pro 5 16AFR10, 24-zone RGB.
- User-reported HID identifier: `VID_048D&PID_C195`.
- Lenovo PSREF lists a 24-zone RGB configuration for this model family.
- A public report for the same model and ID describes a 4-zone keyboard, while other Gen 10 reports associate `048d:c195` with 24-zone keyboards. Therefore the ID alone does not prove keyboard layout or control semantics.
- On a related Gen 10 Legion Pro 5 using `048d:c195`, a report says standard HID LampArray writes were overridden by firmware, with a separate vendor HID interface implicated as the active control path. This is a lead for investigation, not verified behavior on the user's Windows unit.
- A community Linux project lists its `048d:c195` 24-zone backend as experimental. It is not evidence of Windows compatibility.

References: [Lenovo PSREF](https://psref.lenovo.com/Product/Legion/Legion_Pro_5_16AFR10), [16AFR10 device report](https://github.com/4JX/L5P-Keyboard-RGB/issues/239), [Gen 10 device discussion](https://github.com/4JX/L5P-Keyboard-RGB/issues/234), [LampArray behavior report](https://github.com/xz-dev/hid-rgb-ctl/issues/10), [experimental Linux backend](https://github.com/Rainexn0b/keyRGB#backends).

## Requested color behavior

The user wants the bottom 10–15% of the selected display divided into 24 equal cells, each analyzed independently and mapped to one keyboard zone. The C195 keyboard exposes a 4×6 zone matrix, so the current policy samples a matching 4×6 grid in row-major order. The band defaults to 12.5%, the average color is the default picker, dominant quantized color is available, and smoothing defaults to 0.15 to reduce rapid changes.

## Implementation boundary

The frame capture, color policy, zone frame, smoothing, and output interface are separate. Output defaults to console dry-run. An explicit opt-in C195 direct-HID backend targets the enumerated Windows interface, but is still unverified on this laptop. It avoids profile-save, profile-switch, and brightness writes; continue to label the hardware path experimental until the visible zone order and stability are confirmed on-device.
