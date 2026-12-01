---
name: Say whether File Explorer shows file extensions
description: Says whether File Explorer shows the endings of file names, such as .txt, or hides them.
type: system
when: file extensions shown, file extensions hidden, show file extensions, showing file extensions, see file extensions, file extensions in explorer, hide file extensions
powershell: Get-ItemProperty -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced'
shows: HideFileExt
one: File Explorer has file extensions {HideFileExt:showhide}.
---

Read from the value HideFileExt of your own part of the registry, where 0 means shown: seen on this project's development computer on 2026-11-21, where the value was 0 and Windows itself (SHGetSetSettings, Microsoft Learn) reported that extensions are shown. NVDA reads a file's name as File Explorer shows it, so with extensions hidden you do not hear whether a file is a .txt or a .exe.
