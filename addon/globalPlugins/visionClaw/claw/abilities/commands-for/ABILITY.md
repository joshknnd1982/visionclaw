---
name: Find PowerShell commands for something
description: Lists the PowerShell commands on this computer whose names have a word in them.
type: tools
when: commands are there for, commands for, which commands, cmdlets for, commands about
explicit: yes
params:
- word | contains | one word the commands are about | after: for, about
facts: commands
---
