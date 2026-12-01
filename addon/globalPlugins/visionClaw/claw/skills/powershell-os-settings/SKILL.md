---
name: Change a setting of Windows itself
description: For a preference of Windows read or changed through a command: the value as it is, the question, the value read back, and how to undo it.
when: windows setting with powershell, file extensions, hidden files, dark mode, light mode, taskbar alignment, swap mouse buttons, pointer speed, keyboard repeat rate, keyboard repeat delay, time zone, regional format
uses: ps_look, run_powershell, open_thing
log: errors
lands: stay
type: change
verifies: run_powershell
check: changed
---

For a setting of Windows itself, say its value as it is now, then what would change, by the setting's own name, and ask. Afterwards read the value again and say it as read back, never as hoped. Say when a change shows only in windows opened afterwards or after signing in again, and that undo that puts the old value back. NVDA's own settings are changed by asking for them by name, never by a script. What needs administrator rights or is a security setting is not changed: say so, and that Windows+I opens Settings.
