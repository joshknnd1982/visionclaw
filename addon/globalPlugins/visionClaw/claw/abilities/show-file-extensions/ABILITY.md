---
name: Show file extensions in File Explorer
description: Sets File Explorer to show the endings of file names, such as .txt.
type: change
risk: REGISTRY_WRITE
when: show file extensions, show the file extensions, showing file extensions, turn on file extensions, see file extensions, file extensions visible, show extensions of files
wants: windows itself
powershell: Set-ItemProperty -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced' -Name 'HideFileExt' -Value 0
none: File Explorer is now set to show file extensions. A File Explorer window that is open may show them only after it is closed and opened again.
---

Sets the value HideFileExt to 0, which means shown: seen on this project's development computer on 2026-11-21, where 0 stood beside Windows' own report that extensions are shown. VisionClaw reads the value back and says what it was and what it is now; say undo that to put it back.
