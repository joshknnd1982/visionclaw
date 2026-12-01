---
name: Say what a command-line tool is for
description: Says in plain words what a command-line tool such as tac, nl or grep does, whether it is on this computer, and what does the same job here.
type: tools
when: what does, what do, what is, whats, what are, tell me about, explain, what would
wants: known tool
params:
- tool | name | the name of the tool that is asked about
facts: about
---

Said by plain code. What each tool of Microsoft Coreutils does was written from Microsoft's own list of its commands. An everyday word that is also a tool's name, such as sort or head, is taken for a tool only where you say tool, command or program.
