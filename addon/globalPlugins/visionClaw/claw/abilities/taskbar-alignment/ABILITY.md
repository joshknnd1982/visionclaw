---
name: Say where the taskbar's buttons are
description: Says whether the buttons of the taskbar begin at the left or sit in the centre.
type: system
when: taskbar aligned, taskbar alignment, taskbar on the left, taskbar in the middle, taskbar in the centre, taskbar left or, taskbar buttons
powershell: Get-ItemProperty -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced'
shows: TaskbarAl
one: The taskbar's buttons are {TaskbarAl:align}.
none: Windows keeps no value for where the taskbar's buttons are, as when it was never changed here.
---

Read from the value TaskbarAl, where 0 is left and 1 is the centre (Microsoft Learn, "Reference for Windows 11 settings", Personalization, Taskbar, Alignment, read on 2026-11-21). The keys are the same either way: Windows+T goes to the taskbar and Control+Escape opens the Start menu. VisionClaw does not change this value: its kind could not be read on the day, because the computer it was written on has none. Say open taskbar settings to change it there.
