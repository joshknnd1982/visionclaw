---
name: Work the computer itself
description: For opening programs, folders and settings by name, the Recycle Bin, windows, files and the computer's volume: say what was done and where the focus is now.
when: rename the file, delete the file, move the file, copy the file, create a folder, new folder, recycle bin, recycling bin, system volume, computer volume, control panel, windows settings, downloads folder, documents folder, disk space, free space, shut down, restart my computer, lock my computer, switch to, minimize all windows, close the window, task manager, file explorer
uses: open_thing, recycle_bin, empty_bin, system_volume, window, files, file_task, computer_info, power
log: errors
lands: told
type: system
---

Say what was done in the words of the result, then which window has the focus now, so the user knows where the keyboard is. Say numbers and names exactly as they are given. Name the key that does the same next time, as Windows names it: Windows+E opens File Explorer, Windows+I opens Windows Settings, Windows+D shows the desktop, alt+tab switches between windows, alt+f4 closes the window in front. Never say that something was opened, closed, emptied or changed unless the result says so.
