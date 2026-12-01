---
name: Set how fast keys repeat
description: Sets how fast a key repeats while it is held down, from 0, the slowest, to 31, the fastest.
type: change
risk: REGISTRY_WRITE
when: keyboard repeat rate to, keyboard repeat rate, key repeat rate to, repeat rate to, keyboard repeat speed, keys repeat faster, keys repeat slower
params:
- speed | int 0 to 31 | the rate, from 0 to 31
powershell: Set-ItemProperty -LiteralPath 'HKCU:\Control Panel\Keyboard' -Name 'KeyboardSpeed' -Value ([string]{speed})
none: The keyboard's repeat rate is now stored as {speed}. Windows reads this value when you sign in, so the change is in force after you have signed out and in again.
---

Sets the value KeyboardSpeed: seen on this project's development computer on 2026-11-21, where it was 31, as Windows itself reported (SystemParametersInfo, Microsoft Learn: 0 is about 2.5 repeats a second and 31 about 30). VisionClaw reads the value back and says what it was; say undo that to put it back.
