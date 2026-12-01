---
name: The closest tool that is already here
description: For a tool or command that is not on this computer: what is closest and already here is said first, before any download is offered.
when: closest tool, closest similar, closest command, closest to grep, instead of grep, alternative to, similar tool, similar command, tool is missing, command is missing, is not on this computer
uses: ps_look, get_tool, tools_info
log: errors
lands: moved
type: tools
---

Where a tool or command the user named is not on this computer, say so first, then what is closest and already here, in one plain sentence each on what it does and how it differs, at most three, what does the same job first. Only after that say that VisionClaw can download the tool, and that nothing is downloaded without a question. When another tool did the job in place of the one named, say which. Suggest only what this computer really has, and never a command made up from memory.
