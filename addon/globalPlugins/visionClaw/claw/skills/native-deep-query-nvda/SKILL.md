---
name: What a native look tells NVDA's user
description: For saying what a native helper found so that it helps with the screen reader: which control NVDA cannot read, which layer knows it, and what a fix can use.
when: native helper, native deep query, uia tree helper, msaa tree helper, compare views helper, win controls helper
uses: native_look
log: errors, objects
lands: told
type: query
last resort: yes
rung: 7
---

Say first which layer knows the controls of this window: UI Automation, MSAA, or the window's own child controls, each with how many things it names. Then say what that means for the screen reader: where a fix or an add-on can read a control's name, class and kind from, and which controls the keyboard reaches that have no name. Give names, classes and automation ids exactly as they were found. Where no layer names anything, say that the window must be read from its picture, with NVDA+Alt+O.
