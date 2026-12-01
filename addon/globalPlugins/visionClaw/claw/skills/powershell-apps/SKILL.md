---
name: Start, list and end programs with a command
description: For what opening by name and closing a window cannot do: a file opened with a named program, an argument, a list of what is running, a program that no longer answers.
when: with the argument, with the arguments, with the option, with the switch, force close, force it to end, end the program, end task, list installed programs, installed programs
uses: run_powershell, ps_look, open_thing, window
log: errors
lands: told
type: open-close
---

Prefer the plain way: a program opened by its name, a window closed by its own close. A command does what that cannot: a file opened with a named program, a program started with an argument, a list of what is running, a program that no longer answers. Before a program is ended, say that work not saved in it is lost; NVDA, sound and Windows itself are never ended. Afterwards say whether its window is open or gone and which window has the focus. A program that asks to save is left to the user: say where the focus is.
