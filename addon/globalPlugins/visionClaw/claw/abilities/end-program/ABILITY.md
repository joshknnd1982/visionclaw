---
name: End a program that does not respond
description: Ends a running program at once, without letting it save, for a program that hangs.
type: open-close
risk: PROCESS_STOP
when: force close, force quit, force it to end, force to end, end the program, kill the program, end task, kill the task
params:
- name | name | the program's name, without .exe | after: force close, force quit, kill, end; before: is hung, is frozen, is not responding, hangs, has frozen
powershell: Stop-Process -Name {name}
none: Windows was told to end {name}. Work in it that was not saved is lost.
---

Stop-Process with -Name (read from this computer's PowerShell on 2026-11-21) ends every running copy of that name, and the program gets no chance to save. To close a program the gentle way, say close and its name: that asks the program itself, and it can ask about unsaved work. VisionClaw never ends NVDA, Windows' own programs or what sound needs.
