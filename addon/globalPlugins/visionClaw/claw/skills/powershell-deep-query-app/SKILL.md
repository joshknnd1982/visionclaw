---
name: Ask Windows about a program from outside NVDA
description: For finding out why a program is hard to use: what Windows itself reports of it from outside NVDA, beside what NVDA says of the same window.
when: deep query this program, deep query this app, deep query this window, deep query the program, from outside nvda, windows itself reports, windows itself report, digitally signed, who signed, who made this program, where does this program keep, running from
uses: ps_look, check_access, object_facts
log: errors
lands: stay
type: query
---

Say what Windows reports about the program from outside NVDA: the file it runs from, who made and signed it, when it started, and the controls of its window by kind and name. Only names and structure are read, never what a document or a message says, and never a password field's value. Say where this differs from what NVDA says of the same window: that often shows why it is hard to use. What a control that is only drawn means cannot be read this way: say so, and that the window's picture can be asked about.
