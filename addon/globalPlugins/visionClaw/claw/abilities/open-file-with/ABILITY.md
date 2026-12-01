---
name: Open a file with a program you name
description: Opens one of your files with the program you name, instead of the program Windows would use for it.
type: open-close
risk: PROCESS_START
when: open with, open in, open using
wants: document
params:
- program | program | the program's name, such as notepad | after: with, in, using
- file | file | the name of the file, with its ending
powershell: Start-Process -FilePath {program} -ArgumentList {file:arg}
none: The program was started with that file. Alt+Tab goes to its window if the focus is not there already.
---

Start-Process with -FilePath and -ArgumentList (read from this computer's PowerShell on 2026-11-21). The program is found by its name where Windows looks for programs; the file is found by its name in your own folders; neither is a path a model wrote. A program that is only in the Start menu is not found this way: say open and its name instead.
