---
name: A tool downloaded only after a question
description: For downloading a command-line tool: the question that names every change, a no that downloads nothing, and what was read back afterwards.
when: download grep, download the tool, download a tool, download coreutils, install coreutils, get coreutils, download needed tools, install adb, install a command line tool, install the tool
uses: get_tool, tools_info, ps_look
log: errors
lands: moved
type: tools
---

Before a download, the question names the tool, its size, where it comes from, its licence, every change it makes on the computer, whether Windows will ask again, and how to remove it. Say what is closest and already here first, so that no is a real choice. A no downloads nothing, and the closest tool that is here is used where the user says so. Afterwards say only what was read back: where the tool is, the room it takes and whether a first run worked. Say that it can be removed in words.
