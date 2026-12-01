---
name: Set the mouse pointer's speed
description: Sets how fast the mouse pointer moves, from 1, the slowest, to 20.
type: change
risk: REGISTRY_WRITE
when: mouse pointer speed to, mouse pointer speed, mouse speed to, pointer speed to, set the mouse speed, make the mouse pointer speed
params:
- speed | int 1 to 20 | the speed, from 1 to 20
powershell: Set-ItemProperty -LiteralPath 'HKCU:\Control Panel\Mouse' -Name 'MouseSensitivity' -Value ([string]{speed})
none: The mouse pointer's speed is now stored as {speed}. Windows reads this value when you sign in, so the change is in force after you have signed out and in again.
---

Sets the value MouseSensitivity: seen on this project's development computer on 2026-11-21, where it was 10 and Windows itself reported the speed as 10 (SystemParametersInfo, Microsoft Learn, which gives the scale from 1 to 20). VisionClaw reads the value back and says what it was; say undo that to put it back.
