---
name: Set the delay before keys repeat
description: Sets how long Windows waits before a held key starts to repeat, from 0, the shortest, to 3, the longest.
type: change
risk: REGISTRY_WRITE
when: keyboard repeat delay to, repeat delay to, key repeat delay to, set the repeat delay, delay before keys repeat
params:
- delay | int 0 to 3 | the delay, from 0 to 3
powershell: Set-ItemProperty -LiteralPath 'HKCU:\Control Panel\Keyboard' -Name 'KeyboardDelay' -Value ([string]{delay})
none: The keyboard's repeat delay is now stored as {delay}. Windows reads this value when you sign in, so the change is in force after you have signed out and in again.
---

Sets the value KeyboardDelay: seen on this project's development computer on 2026-11-21, where it was 0, as Windows itself reported (SystemParametersInfo, Microsoft Learn: 0 is about a quarter of a second and 3 about one second). VisionClaw reads the value back and says what it was; say undo that to put it back.
