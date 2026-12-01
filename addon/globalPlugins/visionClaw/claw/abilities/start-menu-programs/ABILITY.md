---
name: List the programs of the Start menu
description: Lists the programs and apps the Start menu has.
type: system
when: start menu programs, programs of the start menu, apps in the start menu, apps installed, installed apps
explicit: yes
powershell: Get-StartApps
shows: Name
each: {Name}
count: program | programs
---
