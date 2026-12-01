---
name: A native helper only looks
description: A guard for native helpers: a helper looks and never presses, changes, writes, starts or goes online, and is asked about every time.
when: native helper, native helpers, c++ helper, c++ helpers, native deep query
uses: native_look, native_build, native_remove
log: errors
lands: stay
type: guard
last resort: yes
rung: 7
---

A native helper only looks: it never presses a control, sets a value, sends keys or the mouse, writes a file, starts a program or goes online, and it never reads what was typed into a field or a password. VisionClaw runs only a helper whose checksum is the one it was built with, on the window in front, never on its own windows, and ends it after half a minute. Say that these checks prevent accidents and are no promise, and that this is why the user is asked before every run and three times before one is built.
