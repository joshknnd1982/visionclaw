---
name: Say whether a command or tool is on this computer
description: Says whether a command-line tool or a PowerShell command of a given name is on this computer, and what is closest to it where it is not.
type: tools
when: on this computer, on this pc, on my computer, on my pc, on this machine, installed on
wants: tool
params:
- name | name | the command's or tool's name | before: on this, on my, installed, available
facts: here
---
