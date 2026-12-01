---
name: Hide file extensions in File Explorer
description: Sets File Explorer to hide the endings of file names of kinds it knows.
type: change
risk: REGISTRY_WRITE
when: hide file extensions, hide the file extensions, stop showing file extensions, turn off file extensions, hide extensions of files
wants: windows itself
powershell: Set-ItemProperty -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced' -Name 'HideFileExt' -Value 1
none: File Explorer is now set to hide file extensions. A File Explorer window that is open may change only after it is closed and opened again.
---

Sets the value HideFileExt to 1, the opposite of the 0 that was seen to mean shown on 2026-11-21. With extensions hidden NVDA no longer says whether a file is a .txt or a .exe, so think twice. VisionClaw reads the value back and says what it was and what it is now; say undo that to put it back.
