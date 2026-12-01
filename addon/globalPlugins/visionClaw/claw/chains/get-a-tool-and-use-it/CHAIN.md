---
name: Get a tool and use it
description: Says whether a command-line tool is on this computer, asks before it is downloaded, uses it for what you asked, and says what was downloaded and how to remove it.
when: and use it to, then use it to, and then use it to, get it and use it
inputs: tool
type: tools
risk: change
lands: stay
links:
- here: recipe ps_look; words is {tool} on this computer; title say whether {tool} is on this computer
- get: recipe get_tool; words download {tool}; title ask you about downloading {tool}
- use: recipe ps_look; words use {tool} to {after}; title use {tool} to {after}
- added: recipe tools_info; words what tools did you download; title say what was downloaded and how to remove it
---
Say whether the tool was there, whether it was downloaded, and what it found. Where another tool did the job, say which one.
