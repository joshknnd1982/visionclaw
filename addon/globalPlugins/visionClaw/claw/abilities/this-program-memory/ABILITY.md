---
name: Say how much memory the program in front uses
description: Says how much memory the program you are in uses and when it was started.
type: system
app type: not windows shell
when: this program using, memory is this program, how much memory is this, this app using, this program use, memory does this
params:
- app | name | which program is in front | here: app
powershell: Get-Process -Name {app} -ErrorAction SilentlyContinue
shows: ProcessName, Id, WorkingSet64, StartTime
each: {ProcessName} uses {WorkingSet64:size} and was started on {StartTime}
none: Windows gave nothing for the program in front.
---
