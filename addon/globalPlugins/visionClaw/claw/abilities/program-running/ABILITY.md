---
name: Say whether a program is running
description: Says whether a program of a given name is running, and how many copies.
type: system
when: is running, running right now, still running, is open in the background
explicit: yes
params:
- name | name | the program's name, without .exe | before: running, is running
powershell: Get-Process -Name {name} -ErrorAction SilentlyContinue
shows: ProcessName, Id, MainWindowTitle
each: {ProcessName}, number {Id}
count: copy of it is running | copies of it are running
none: No program called {name} is running.
---

The name is the program file's name, as notepad or chrome, which is not always what the program calls itself.
