---
name: List the scheduled tasks
description: Lists the tasks Windows runs by itself at set times, without those that are turned off.
type: system
when: scheduled tasks, task scheduler, tasks scheduled, scheduled task
params:
- limit | int 1 to 200 | how many to give at most | default 100; one more
powershell: Get-ScheduledTask | Where-Object -Property State -NE -Value 'Disabled' | Select-Object -First {limit}
shows: TaskName, TaskPath, State
each: {TaskName}, in {TaskPath}, {State}
count: task | tasks
none: No scheduled task is turned on.
---

VisionClaw only lists them; it never makes or changes a scheduled task.
