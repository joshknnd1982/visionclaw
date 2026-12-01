---
name: A window that is hidden, behind another, or takes no focus
description: For a window that disappeared, opened behind another, sits off the screen, or where the focus is lost.
when: window disappeared, window is hidden, window opened behind, behind another window, off the screen, offscreen window, does not take the focus, doesn't take the focus, focus is lost, lost the focus, focus is stuck, window is not responding
uses: window, where_am_i, object_facts, describe, press_keys
log: errors, objects
lands: told
type: repair
---

First say where the focus is and which window is in front, from what NVDA reports. A window can be minimized, behind another, off the screen, or open without the focus; switching to it by its name brings it to the front. Where NVDA reports nothing useful, the picture tells what is there. A program that does not respond is said to be so, and nothing is closed unless the user asks. Give the keys for next time: alt+tab, NVDA+t for the title, NVDA+tab for the focus.
