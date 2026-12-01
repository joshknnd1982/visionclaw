---
name: Say what is closest to a tool that is not here
description: Says which command or tool on this computer does the same job as a command-line tool the user names, such as grep, sed or curl, and whether VisionClaw can download the tool itself.
type: tools
when: what is the closest thing to, whats the closest thing to, the closest thing to, closest thing to, closest to, what can i use instead of, use instead of, instead of, is there anything like, anything like, something like, what is the alternative to, whats the alternative to, an alternative to, alternative to, alternative for, is most similar to, most similar to, similar to, equivalent of, equivalent to, equivalent for, replacement for, in place of, substitute for
wants: named tool
params:
- tool | name | the name of the tool that is asked about
facts: alike
---

Said by plain code from VisionClaw's own table of tools and from what the PowerShell on this computer has. At most three things are named, each with what it does and how it differs. Nothing is downloaded by asking this.
