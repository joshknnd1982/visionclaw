---
name: List the running programs that have a window
description: Lists the programs that are running and have a window, each with its window's title and the memory it uses.
type: system
when: programs with a window, programs that have a window, running programs that have, running programs with, list of running programs
powershell: Get-Process | Where-Object { $_.MainWindowTitle } | Sort-Object -Property ProcessName
shows: ProcessName, Id, MainWindowTitle, WorkingSet64
each: {ProcessName}: {MainWindowTitle}, {WorkingSet64:size}
count: program with a window | programs with a window
none: Windows named no program with a window.
---

A program's name here is its file's name, which is what to say when asking about one program. Alt+Tab moves between these windows.
