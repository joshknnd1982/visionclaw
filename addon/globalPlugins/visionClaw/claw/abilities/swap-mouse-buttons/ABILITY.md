---
name: Swap the mouse buttons
description: Sets the mouse so that the right button is the main one, as for a left-handed person.
type: change
risk: REGISTRY_WRITE
when: swap the mouse buttons, swap my mouse buttons, swap mouse buttons, mouse buttons swapped for left, left handed mouse, mouse for my left hand
wants: windows itself
powershell: Set-ItemProperty -LiteralPath 'HKCU:\Control Panel\Mouse' -Name 'SwapMouseButtons' -Value '1'
none: The mouse buttons are now stored as swapped. Windows reads this value when you sign in, so the change is in force after you have signed out and in again.
---

Sets the value SwapMouseButtons to 1: seen on this project's development computer on 2026-11-21, where 0 stood beside Windows' own report that the buttons are not swapped. NVDA's own commands that press a mouse button for you follow what Windows uses. VisionClaw reads the value back and says what it was and what it is now; say undo that to put it back.
