# Legion C195 HID protocol notes

These notes record protocol facts used by the optional Windows output backend. They are a clean-room implementation based on public references; no driver source code was copied into KeyboardSync.

## Device selection

The backend selects Lenovo `VID_048D`, product `PID_C195`, and the HID interface with usage page `0xFF89` and usage `0x07`. Matching only the VID/PID could select a different interface, so the usage fields are checked before opening the device. `keyboardsync --list-hid` reports interface metadata without sending reports.

## 24-zone layout

OpenRGB represents the 24 LED IDs `0x01` through `0x18` as a logical four-row, six-column matrix, with `id = row * 6 + column + 1`. That software topology does not prove the physical LEDs form four horizontal bands. A C195 owner on a related Legion 5 Pro model describes 24 equally thin vertical lighting strips. `bottom-band` samples 24 equal-width strips and maps them left-to-right to IDs `1..24`; `bottom-uniform` instead sends one shared color to all 24 IDs, so physical zone orientation does not matter for that mode. Add `--reverse-zones` to `bottom-band` if the visible order is mirrored. This physical mapping remains to be confirmed on the user's 16AFR10.

## Direct streaming reports

Reports use report ID `0x07` and a 960-byte feature-report buffer. Gen10 stores payload length as a little-endian 16-bit value in bytes 2–3.

| Operation | Report bytes | Purpose |
| --- | --- | --- |
| Read active profile | `07 CA 01 00 ...` | Query the active profile before direct mode so the firmware's current profile can be targeted. |
| Enable direct mode | `07 D0 02 00 01 <profile> ...` | Enable streaming against the active profile. |
| Update zones | `07 A1 78 00` then 24 entries of `<id-lo> <id-hi> <red> <green> <blue>` | Set 24 independent zone colors; `0x78` is 120 payload bytes. |
| Disable direct mode | `07 D0 02 00 02 <profile> ...` | Return control to the firmware profile during orderly shutdown. |
| Update one saved profile color | `07 CB 46 00 <profile> <captured static-color fields> <red> <green> <blue> 18 <24 little-endian zone IDs>` | Apply one shared static color to LED IDs `0x01..0x18` in the selected saved profile. |

Important limitation: OpenRGB's generic controller has `0xD0` and `0xA1` handlers for Gen10 packets, but its RGB controller identifies C195 as keyboard-only and does not expose its Direct mode. The user's Legion Space capture shows C195 static-color profile-group updates (`0xCB`); the reported direct-stream hardware validation is for related PID `0xC197`. The user reports that a manual C195 direct-stream color command changed the keyboard LED, while earlier dynamic tracking flickered or failed to follow changes reliably. This remains user-observed evidence, not a validated high-rate contract for the 16AFR10.

KeyboardSync keeps both hardware paths opt-in. The command-line `legion-c195` backend uses the experimental `D0/A1` stream and sends `D0` once at startup by default. Its optional `--c195-direct-refresh each-frame` setting reasserts `D0` before each changed `A1` frame. The screen-preview **Start sync** control now uses that refresh behavior because the user saw no visible LED change even though HIDAPI reported successful writes. OpenRGB's Gen10 notes report that direct updates may be ignored without reasserting `D0`, but its demonstrated device was the related C197, not this C195. This is a protocol hypothesis for the preview, not proof of C195 support, and repeated mode reports may also cause flicker. The preview status says **Sent** when the HID write call succeeds; the keyboard provides no visual confirmation to the app. The `legion-c195-profile` backend builds a uniform `0xCB` report from the captured packet layout, but it modifies the selected saved profile and is not a confirmed low-latency streaming contract. It requires `--confirm-device`, `--confirm-profile-write`, and an explicit `--profile-id`; repeated updates are limited to 2 FPS. The capture targeted profile ID `5`. The project does not send any report automatically.

## Evidence and limits

- [OpenRGB Gen7/8 controller source at commit `8e12f5b`](https://github.com/CalcProgrammer1/OpenRGB/blob/8e12f5b645977b1445a01595d0fe9942b04d8e0e/Controllers/LenovoControllers/LenovoUSBController_Gen7_8/LenovoUSBController_Gen7_8.cpp) includes both Gen10 PIDs `0xC197` and `0xC195`, the Gen10 payload length, direct-mode reports, and `0xA1` LED updates.
- [OpenRGB's Legion 7 Gen 10 report](https://gitlab.com/CalcProgrammer1/OpenRGB/-/merge_requests/3111) reports direct-mode streaming tested on a related `0xC197` Legion 7 device. Its [RGB controller source](https://github.com/CalcProgrammer1/OpenRGB/blob/8e12f5b645977b1445a01595d0fe9942b04d8e0e/Controllers/LenovoControllers/LenovoUSBController_Gen7_8/RGBController_Lenovo_Gen7_8.cpp) identifies C195 as keyboard-only and omits Direct mode for it; this project's C195 `D0/A1` path is not hardware-validated.
- [KeyRGB's C195 protocol definitions at commit `105931a`](https://github.com/Rainexn0b/keyRGB/blob/105931af05f1fb259ddd5fd5fcc7750496f24621/keyrgb/core/backends/ite8258_zones_lenovo_legion/protocol.py) identify the C195 interface and 24 sequential zone IDs, while marking its backend experimental in the [protocol audit](https://github.com/Rainexn0b/keyRGB/blob/105931af05f1fb259ddd5fd5fcc7750496f24621/docs/B-backend-audits/05-ite8258.md).
- [OpenRGB's 24-zone C195 map](https://github.com/CalcProgrammer1/OpenRGB/blob/8e12f5b645977b1445a01595d0fe9942b04d8e0e/Controllers/LenovoControllers/LenovoUSBController_Gen7_8/RGBController_Lenovo_Gen7_8.cpp) gives IDs `1..24` matrix coordinates R1C1 through R4C6.
- [A C195 owner report](https://github.com/4JX/L5P-Keyboard-RGB/issues/234) describes 24 equally thin vertical strips on a related Legion 5 Pro. The screen mapping follows that physical description and the user's requested horizontal strip layout, but the exact ID orientation is not validated on the user's keyboard.
- [A report for the exact 16AFR10 model](https://github.com/4JX/L5P-Keyboard-RGB/issues/239) lists the same `048d:c195` device, but that reporter's original keyboard was not RGB and they had installed a replacement keyboard; it does not establish working RGB protocol behavior for this laptop.
- [HIDAPI's Python package documentation](https://trezor.github.io/cython-hidapi/api.html) documents interface enumeration, `usage_page`/`usage`, feature report reads and writes, and the `hid.device` API used by the optional backend.
- User-provided `legion-lighting2-c195-filtered.pcap` (SHA-256 `046BB9D90B4A443FC5BD36EF3F5BF6176C5D12594F5306DFEFA3239B15CCA754`): frames 107 and 189 contain the same 960-byte `SET_REPORT` request, command `0xCB`, profile `0x05`, shared RGB `FF 00 00`, and IDs `01..18`; frame 275 contains the same fields with RGB `15 8E DD`. This establishes the captured packet layout and observed colors, not that replaying it continuously is safe or responsive.

The screen-preview integration opens the direct backend only after the user presses **Start sync**. It sends the same smoothed color to all 24 zones and uses no `0xCB` profile writes. The user's earlier report of flickering makes visual checking necessary. The profile backend leaves its selected profile data changed; normal shutdown only closes its HID handle. The direct backend attempts to disable direct mode on orderly shutdown, but forced termination can skip cleanup.
