---
name: Put the mouse buttons the usual way round
description: Sets the mouse so that the left button is the main one again.
type: change
risk: REGISTRY_WRITE
when: mouse buttons back, unswap the mouse buttons, unswap mouse buttons, mouse buttons the normal way, mouse buttons the usual way, right handed mouse
wants: windows itself
powershell: Set-ItemProperty -LiteralPath 'HKCU:\Control Panel\Mouse' -Name 'SwapMouseButtons' -Value '0'
none: The mouse buttons are now stored the usual way round. Windows reads this value when you sign in, so the change is in force after you have signed out and in again.
---

Sets the value SwapMouseButtons to 0: seen on this project's development computer on 2026-11-21, where 0 stood beside Windows' own report that the buttons are not swapped. VisionClaw reads the value back and says what it was and what it is now; say undo that to put it back.
