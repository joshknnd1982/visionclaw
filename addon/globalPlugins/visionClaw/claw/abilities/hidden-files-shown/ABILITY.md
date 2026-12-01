---
name: Say whether File Explorer shows hidden files
description: Says whether File Explorer shows files and folders that are marked as hidden.
type: system
when: hidden files shown, hidden files being shown, show hidden files, showing hidden files, see hidden files, hidden files in explorer
powershell: Get-ItemProperty -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced'
shows: Hidden
one: File Explorer has hidden files and folders {Hidden:showonly}.
---

Read from the value Hidden of your own part of the registry, where 1 means shown: seen on this project's development computer on 2026-11-21, where the value was 1 and Windows itself reported that all files are shown.
