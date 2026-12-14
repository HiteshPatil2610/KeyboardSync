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
- User-reported HID identifier: `VID_048D&PID_C195`; their enumeration found the vendor lighting interface at usage page `0xFF89`, usage `0x07`.
- Lenovo PSREF lists a 24-zone RGB option for this model family. A report for the exact model and C195 ID exists, but that reporter says the factory keyboard lacked RGB and they installed a replacement; it does not validate the user's RGB control protocol.
- OpenRGB source lists `0xC195` in the generic Gen10 packet handlers, but its RGB controller marks C195 as keyboard-only and does not expose Direct mode for that device. The cited hardware validation is for related PID `0xC197`, not this C195 keyboard. The current project's C195 `D0/A1` stream remains unverified.
- OpenRGB models C195 as a 4×6 matrix. A separate owner report for a related C195 Legion Pro describes 24 equally thin vertical strips. Treat matrix topology and visible zones as separate concepts; this project follows the user's requested left-to-right strips, with optional reversal.
- The user reports that KeyboardSync's current `D0/A1` run on Windows produces flicker when sampled colors change, without stable color mapping. This is direct user observation. It is consistent with an unvalidated takeover/update sequence or competing lighting control, but the cause is not proven.
- On a related C195 Legion Pro 5, a report says standard HID LampArray writes are accepted but firmware overrides them; the proprietary `0xFF89` interface is identified as the authoritative path. This is not verified on the user's Windows unit.
- A community Linux project labels its C195 backend experimental. That is not evidence of Windows compatibility.

References: [Lenovo PSREF](https://psref.lenovo.com/Product/Legion/Legion_Pro_5_16AFR10), [exact 16AFR10 C195 report](https://github.com/4JX/L5P-Keyboard-RGB/issues/239), [24-zone C195 observations](https://github.com/4JX/L5P-Keyboard-RGB/issues/234), [OpenRGB packet implementation](https://github.com/CalcProgrammer1/OpenRGB/blob/8e12f5b645977b1445a01595d0fe9942b04d8e0e/Controllers/LenovoControllers/LenovoUSBController_Gen7_8/LenovoUSBController_Gen7_8.cpp), [OpenRGB C195 mode selection](https://github.com/CalcProgrammer1/OpenRGB/blob/8e12f5b645977b1445a01595d0fe9942b04d8e0e/Controllers/LenovoControllers/LenovoUSBController_Gen7_8/RGBController_Lenovo_Gen7_8.cpp), [LampArray behavior report](https://github.com/xz-dev/hid-rgb-ctl/issues/10), [experimental Linux backend](https://github.com/Rainexn0b/keyRGB#backends).

## Requested color behavior

The user initially asked for the bottom 10–15% of the selected display to be split into 24 equal-width vertical strips. The current steering is to start simpler: analyze the whole bottom band once and apply the same color to all 24 zones, like the ASUS project's shared-color behavior. `bottom-uniform` is now the default; `bottom-band` remains available for per-strip analysis. The band defaults to 12.5%, average is the default picker, smoothing defaults to 0.2, a three-level RGB deadband suppresses tiny changes, and unchanged frames are not rewritten.

The user-provided `legion-lighting2-c195-filtered.pcap` was inspected with Wireshark/tshark. Its SHA-256 is `046BB9D90B4A443FC5BD36EF3F5BF6176C5D12594F5306DFEFA3239B15CCA754`. C195 host-to-device frames 107 and 189 contain the 960-byte HID `SET_REPORT` request `07 CB 46 00`, profile `05`, a captured static-effect header, RGB `FF 00 00`, then count `18` and little-endian LED IDs `01..18`. Frame 275 has the same layout with RGB `15 8E DD`. This is observed behavior from Legion Space, not validation of the KeyboardSync writer or a high-rate streaming contract.

## Implementation boundary

The frame capture, color policy, zone frame, smoothing, and output interface are separate. Output defaults to console dry-run. The opt-in `legion-c195` backend uses unverified `D0/A1` direct streaming. The separate `legion-c195-profile` backend emits the captured `0xCB` static profile update, requires explicit profile-write confirmation and profile ID, and limits repeated writes to 2 FPS. Since this changes saved profile data and has not been validated on-device, do not treat it as a confirmed real-time output method.
