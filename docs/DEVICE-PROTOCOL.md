# Legion C195 HID protocol notes

These notes record protocol facts used by the optional Windows output backend. They are a clean-room implementation based on public references; no driver source code was copied into KeyboardSync.

## Device selection

The backend selects Lenovo `VID_048D`, product `PID_C195`, and the HID interface with usage page `0xFF89` and usage `0x07`. Matching only the VID/PID could select a different interface, so the usage fields are checked before opening the device. `keyboardsync --list-hid` reports interface metadata without sending reports.

## 24-zone layout

The protocol references describe a four-row, six-column keyboard matrix with LED IDs `0x01` through `0x18`. IDs are row-major: `id = row * 6 + column + 1`. KeyboardSync divides the bottom screen band into a matching 4×6 grid and maps cells by row and column to IDs `1..24`. Confirm orientation on the actual unit before extended use.

## Direct streaming reports

Reports use report ID `0x07` and a 960-byte feature-report buffer. Gen10 stores payload length as a little-endian 16-bit value in bytes 2–3.

| Operation | Report bytes | Purpose |
| --- | --- | --- |
| Read active profile | `07 CA 01 00 ...` | Query the active profile before direct mode so the firmware's current profile can be targeted. |
| Enable direct mode | `07 D0 02 00 01 <profile> ...` | Enable streaming against the active profile. |
| Update zones | `07 A1 78 00` then 24 entries of `<id-lo> <id-hi> <red> <green> <blue>` | Set 24 independent zone colors; `0x78` is 120 payload bytes. |
| Disable direct mode | `07 D0 02 00 02 <profile> ...` | Return control to the firmware profile during orderly shutdown. |

The implementation intentionally does not send profile-save (`0xCB`), profile-switch (`0xC8`), or brightness (`0xCE`) commands. It reasserts direct mode before each color frame because the Gen10 integration notes report that this can keep streaming reliable.

## Evidence and limits

- [OpenRGB Gen7/8 controller source at commit `8e12f5b`](https://github.com/CalcProgrammer1/OpenRGB/blob/8e12f5b645977b1445a01595d0fe9942b04d8e0e/Controllers/LenovoControllers/LenovoUSBController_Gen7_8/LenovoUSBController_Gen7_8.cpp) includes both Gen10 PIDs `0xC197` and `0xC195`, the Gen10 payload length, direct-mode reports, and `0xA1` LED updates.
- [OpenRGB's Legion 7 Gen 10 report](https://gitlab.com/CalcProgrammer1/OpenRGB/-/merge_requests/3111) reports direct-mode streaming tested on a related `0xC197` Legion 7 device. It does not establish that the protocol has been verified on this project's `0xC195` Legion Pro 5.
- [KeyRGB's C195 protocol definitions at commit `105931a`](https://github.com/Rainexn0b/keyRGB/blob/105931af05f1fb259ddd5fd5fcc7750496f24621/keyrgb/core/backends/ite8258_zones_lenovo_legion/protocol.py) identify the C195 interface and 24 sequential zone IDs. Its backend is marked experimental in the [protocol audit](https://github.com/Rainexn0b/keyRGB/blob/105931af05f1fb259ddd5fd5fcc7750496f24621/docs/B-backend-audits/05-ite8258.md); the profile-writing path is not used here.
- [HIDAPI's Python package documentation](https://trezor.github.io/cython-hidapi/api.html) documents interface enumeration, `usage_page`/`usage`, feature report reads and writes, and the `hid.device` API used by the optional backend.

The hardware writer remains experimental. It has not been run against the user's laptop in this development session. Windows driver ownership and the visible LED order need an on-device check. Normal shutdown attempts to disable direct mode, but forced termination can skip cleanup.
