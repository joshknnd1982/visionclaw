---
name: Make this program usable
description: Learns the window in front and plans the fixes for the whole program, asks Windows which controls it reports there, then makes the planned fixes after one question.
when: make this program usable, make this app usable, make this application usable, make it usable step by step, go through it and make it usable
type: accessibility
risk: change
lands: told
log: errors, objects
links:
- inspect: recipe program_access; words learn this window of the program and plan the fixes for all its windows; title learn this window and plan the fixes for the whole program
- facts: recipe ps_look; words which controls does windows itself report in this program's window; title ask Windows which controls it reports in this window
- fix: recipe fix_program; words make the planned fixes for every window of this program; title make the planned fixes; needs inspect
guards: no downloads
---
Say how many windows of the program are known and what was fixed, then what could not be fixed by an add-on and what to do instead, with the keyboard way first.
