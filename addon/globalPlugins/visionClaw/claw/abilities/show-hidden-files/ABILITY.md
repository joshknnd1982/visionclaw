---
name: Show hidden files in File Explorer
description: Sets File Explorer to show files and folders that are marked as hidden.
type: change
risk: REGISTRY_WRITE
when: show hidden files, show the hidden files, showing hidden files, see hidden files, hidden files visible, show hidden folders
wants: windows itself
powershell: Set-ItemProperty -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced' -Name 'Hidden' -Value 1
none: File Explorer is now set to show hidden files and folders. A File Explorer window that is open may show them only after it is closed and opened again.
---

Sets the value Hidden to 1, which means shown: seen on this project's development computer on 2026-11-21, where 1 stood beside Windows' own report that all files are shown. VisionClaw has no ability that hides them again, because the value for that was not read on the day: say undo that, or change it in File Explorer's options. VisionClaw reads the value back and says what it was and what it is now; say undo that to put it back.
