---
name: List the installed programs
description: Lists the programs Windows has as installed, all of them or those with a word in their name, each with its version and maker.
type: system
when: installed programs, programs are installed, programs installed, installed software, software is installed, installed apps
params:
- text | contains | a word that is in the program's name | optional; after: have, with, has, containing, called, named
powershell: Get-ItemProperty -Path 'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*', 'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*', 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*' | Where-Object { $_.DisplayName -like {text} } | Sort-Object -Property DisplayName
shows: DisplayName, DisplayVersion, Publisher
each: {DisplayName}, version {DisplayVersion:or}, by {Publisher:or}
count: program | programs
none: Windows has no installed program with that in its name.
---

Read from the three Uninstall keys of the registry, where programs write their name, version and maker when they are installed: the keys and their values DisplayName, DisplayVersion and Publisher were read on this project's development computer on 2026-11-21. Apps from the Microsoft Store are not there. Nothing is installed or removed.
