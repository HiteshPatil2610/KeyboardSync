# Legion C195 HID protocol notes

These notes combine public references, filtered Legion Space captures, the behavior of Lenovo's installed 24-zone lighting component, and controlled hardware tests. KeyboardSync contains no copied driver code.

## Device selection

The screen preview checks for one C195 (`048D:C195`) control interface 0 (`0xFF89:0x07`) and one LampArray interface 1 (`0x0059:0x01`). The tested release is 19, the minimum in the installed Lenovo 24-zone configuration. `--list-hid` reports these as `is_lighting_interface` and `is_lamp_array` without opening either handle.

## Preview protocol on the 16AFR10

The installed Lenovo SmartEngine 1.6.176.10092 component `SEBasicLighting64.dll` has a 24-zone implementation of `SwitchDynamicMode`. It uses the 960-byte report below with a one-byte payload. Other models may use different lengths. All vendor requests below are padded to 960 bytes with zeros. Standard reports use their exact lengths. See the [USB-IF LampArray specification](https://www.usb.org/sites/default/files/hutrr84_-_lighting_and_illumination_page.pdf) for the standard fields.

| Step | Interface | Feature reports in hex |
| --- | --- | --- |
| Check capabilities | LampArray | Read report 1 for a count of 24. Request each lamp with `02 <index LE16>` and read report 3. Check the index, RGB levels, intensity and programmability. |
| Read all zones | Vendor | Send `07 03 BC 03`, read report 7. Expect `07 03 7C 00` followed by 24 records of `<ID LE16> R G B`. The first 124 bytes include the header. IDs run from 1 through 24. |
| Request app control once | Vendor | `07 AA 01 00 00`, wait 150 ms. |
| Disable autonomous lighting | LampArray | `06 00`, wait 50 ms. |
| Update all lamps | LampArray | `05 01 00 00 17 00 R G B 01`. Complete update, inclusive indices 0 through 23 and intensity 1. |
| Release in order | LampArray then vendor | `06 01` then `07 AA 01 00 01`. Attempt both even if the first release fails. |

The preview reads the zones before requesting control, about 180 ms after the first color and then about once per second during active analysis. All 24 zones must agree on a color sent or in effect within the last 250 ms. This tolerance accounts for frames in flight. A failed check stops sync. The readback measures controller state. It cannot measure emitted light.

### Hardware checks on 2026-12-15

- The existing filtered captures contained 556 valid 24-zone replies. In the second lighting capture, frame 280 reported the new blue after the static write in frame 275.
- On the 16AFR10, the original `D0/A1` blue update with direct mode refreshed and a separate standard green range update both left 24 zones reporting red at 180 ms and 1 second.
- With Lenovo's handoff, green and blue both matched all 24 zones at both checks in the same session. The patched preview also sent `#158EDD` from a test image and read that exact value back on every zone.
- Release returned all zones to the original red. Profile 5 and brightness 9 remained unchanged. No saved-profile command was used. Windows Dynamic Lighting was off during the checks. Sustained tracking and perceived flicker need visual assessment.

## Manual range updates

The zone picker uses report 5 with little-endian first and last lamp indices, both inclusive. The completion flag is zero for intermediate ranges and one on the final range. UI zone 1 addresses lamp 0 and compares against vendor ID 1. The picker checks all 24 reported values after 180 ms and releases on a mismatch. Controller values alone cannot establish physical left-to-right order.

On the tested 16AFR10, all 24 controller values matched an eight-red, eight-green, eight-blue layout at 180 ms and again 1.5 seconds later. Release restored the initial red color, profile 5 and brightness 9. The 24 distinct single-lamp report sequence was tested with simulated HID.

## 24-zone layout

The tested LampArray reports increasing X coordinates for indices 0 through 23. OpenRGB's software layout uses a four-row, six-column grid of vendor IDs 1 through 24. The physical per-strip order still needs a visual test. The preview sends one color to the entire range, so orientation has no effect.

## Legacy CLI direct and saved-profile reports

Reports use report ID `0x07` and a 960-byte feature-report buffer. Gen10 stores payload length as a little-endian 16-bit value in bytes 2–3.

| Operation | Report bytes | Purpose |
| --- | --- | --- |
| Read active profile | `07 CA 01 00 ...` | Query the active profile before direct mode so the firmware's current profile can be targeted. |
| Enable direct mode | `07 D0 02 00 01 <profile> ...` | Enable streaming against the active profile. |
| Update zones | `07 A1 78 00` then 24 entries of `<id-lo> <id-hi> <red> <green> <blue>` | Set 24 independent zone colors; `0x78` is 120 payload bytes. |
| Disable direct mode | `07 D0 02 00 02 <profile> ...` | Return control to the firmware profile during orderly shutdown. |
| Update one saved profile color | `07 CB 46 00 <profile> <captured static-color fields> <red> <green> <blue> 18 <24 little-endian zone IDs>` | Apply one shared static color to LED IDs `0x01..0x18` in the selected saved profile. |

OpenRGB's generic Gen10 code handles `0xD0` and `0xA1`. Its reported hardware validation is for `0xC197`. The refreshed direct-mode test failed on this C195.

The `legion-c195` CLI backend sends `D0` once by default. `--c195-direct-refresh each-frame` requests the legacy per-frame experiment. The separate `legion-c195-profile` backend modifies a saved profile using `0xCB`. It requires `--confirm-device`, `--confirm-profile-write` and `--profile-id`. Repeated writes are capped at 2 FPS. Neither backend runs in the preview.

## Evidence and limits

- [OpenRGB Gen7/8 controller source at commit `8e12f5b`](https://github.com/CalcProgrammer1/OpenRGB/blob/8e12f5b645977b1445a01595d0fe9942b04d8e0e/Controllers/LenovoControllers/LenovoUSBController_Gen7_8/LenovoUSBController_Gen7_8.cpp) includes both Gen10 PIDs `0xC197` and `0xC195`, the Gen10 payload length, direct-mode reports, and `0xA1` LED updates.
- [OpenRGB's Legion 7 Gen 10 report](https://gitlab.com/CalcProgrammer1/OpenRGB/-/merge_requests/3111) reports direct-mode streaming tested on a related `0xC197` Legion 7 device. Its [RGB controller source](https://github.com/CalcProgrammer1/OpenRGB/blob/8e12f5b645977b1445a01595d0fe9942b04d8e0e/Controllers/LenovoControllers/LenovoUSBController_Gen7_8/RGBController_Lenovo_Gen7_8.cpp) identifies C195 as keyboard-only and omits Direct mode for it; this project's C195 `D0/A1` path is not hardware-validated.
- [KeyRGB's C195 protocol definitions at commit `105931a`](https://github.com/Rainexn0b/keyRGB/blob/105931af05f1fb259ddd5fd5fcc7750496f24621/keyrgb/core/backends/ite8258_zones_lenovo_legion/protocol.py) identify the C195 interface and 24 sequential zone IDs, while marking its backend experimental in the [protocol audit](https://github.com/Rainexn0b/keyRGB/blob/105931af05f1fb259ddd5fd5fcc7750496f24621/docs/B-backend-audits/05-ite8258.md).
- [OpenRGB's 24-zone C195 map](https://github.com/CalcProgrammer1/OpenRGB/blob/8e12f5b645977b1445a01595d0fe9942b04d8e0e/Controllers/LenovoControllers/LenovoUSBController_Gen7_8/RGBController_Lenovo_Gen7_8.cpp) gives IDs `1..24` matrix coordinates R1C1 through R4C6.
- [A C195 owner report](https://github.com/4JX/L5P-Keyboard-RGB/issues/234) describes 24 equally thin vertical strips on a related Legion 5 Pro. The screen mapping follows that physical description and the user's requested horizontal strip layout, but the exact ID orientation is not validated on the user's keyboard.
- [A report for the exact 16AFR10 model](https://github.com/4JX/L5P-Keyboard-RGB/issues/239) lists the same `048d:c195` device, but that reporter's original keyboard was not RGB and they had installed a replacement keyboard; it does not establish working RGB protocol behavior for this laptop.
- [HIDAPI's Python package documentation](https://trezor.github.io/cython-hidapi/api.html) documents interface enumeration, `usage_page`/`usage`, feature report reads and writes, and the `hid.device` API used by the optional backend.
- User-provided `legion-lighting2-c195-filtered.pcap` (SHA-256 `046BB9D90B4A443FC5BD36EF3F5BF6176C5D12594F5306DFEFA3239B15CCA754`): frames 107 and 189 contain the same 960-byte `SET_REPORT` request, command `0xCB`, profile `0x05`, shared RGB `FF 00 00`, and IDs `01..18`; frame 275 contains the same fields with RGB `15 8E DD`. This establishes the captured packet layout and observed colors, not that replaying it continuously is safe or responsive.

The preview only opens HID on **Start sync**. Stop, Close and handled errors attempt release. A forced process termination may skip cleanup. The separate manual picker changes saved profile 5. Closing the picker leaves its selected color saved.
