# Device and reverse-engineering notes

## User-reported target

- Lenovo Legion Pro 5 16AFR10 running Windows.
- Keyboard: 24-zone RGB.
- HID ID: `VID_048D&PID_C195` (decimal `1165:49557`).
- The lighting interface observed in HID enumeration is usage page `0xFF89`, usage `0x07`.

## What the evidence says

- User-provided USBPcap captures show Legion Space sending a C195 `SET_REPORT` with command `0xCB` to set a shared static color in profile `0x05`; one captured packet contained red (`FF 00 00`) and another contained blue (`15 8E DD`). This is evidence of the Legion Space packet shape, not proof that it is a safe or responsive ambient-lighting stream.
- The project has an experimental `D0/A1` direct-stream backend based on public OpenRGB references. C195 direct mode is not established by the cited hardware validation, which is for related PID `0xC197`.
- OpenRGB's Gen10 C197 implementation notes say direct color updates may be ignored unless `D0` is reasserted before streaming updates. The preview now does this before every changed `A1` report as a testable hypothesis; C195 behavior remains unverified.
- The saved-profile `0xCB` path is separate and can alter the chosen saved profile. It is capped at 2 FPS and requires explicit confirmation flags and a profile ID.
- The user reports manually selected colors can change the keyboard LED. Earlier dynamic runs showed flicker or held the existing lighting instead of following color consistently. The exact cause remains unknown; a competing lighting service, device mode, or undocumented protocol behavior may be involved.
- The latest HID listing from the user's machine finds the exact lighting interface (`0xFF89:0x07`). The preview previously displayed `Synced #... to all 24 zones`, but the keyboard did not visibly change. That status only proved the HIDAPI call returned without an error; the device does not acknowledge a visible LED update.
- The preview stays screen-only until the user presses Start sync. That control uses the experimental `D0/A1` backend, reasserts `D0` before each changed `A1` update, never updates a saved profile, and attempts to disable direct mode on Stop or Close.

## Safe assumptions for handoff

- Do not treat a device enumeration match as proof a write is safe or works.
- Do not use profile 5 for exploratory repeated writes: it is saved user state.
- Keep experimental hardware paths opt-in; never enable them on preview launch.
- Read [`../docs/DEVICE-PROTOCOL.md`](../docs/DEVICE-PROTOCOL.md) and [`../docs/REVERSE-ENGINEERING.md`](../docs/REVERSE-ENGINEERING.md) for packet fields, citations, and detailed evidence boundaries.
