---
name: Say what a PowerShell command does
description: Says what one PowerShell command does and which parameters it takes, from the help on this computer.
type: explain
when: command do, what does, parameters of, parameters does, help for, syntax of
wants: command
params:
- command | name | the command's name, as Verb-Noun
facts: command
---
