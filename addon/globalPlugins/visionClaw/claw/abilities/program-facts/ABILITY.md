---
name: Say the facts about a running program
description: Says where a running program's file is, when it was started, how much memory it uses, its window's title and whether it responds.
type: system
when: facts about the program, facts about program, program is not responding, program not responding, where the program runs from, about the running program
params:
- name | name | the program's name, without .exe | after: the program, about program, about
powershell: Get-Process -Name {name} -ErrorAction SilentlyContinue
shows: ProcessName, Id, Path, StartTime, WorkingSet64, MainWindowTitle, Responding
each: {ProcessName}, number {Id}: its file is {Path:or}. Started {StartTime:or}. It uses {WorkingSet64:size}. Window title: {MainWindowTitle:or}. Responding: {Responding:yesno}.
count: copy is running | copies are running
none: No program called {name} is running.
---

The name is the program file's name, as notepad or chrome. Windows keeps a program's path and start time from other accounts' programs to itself.
