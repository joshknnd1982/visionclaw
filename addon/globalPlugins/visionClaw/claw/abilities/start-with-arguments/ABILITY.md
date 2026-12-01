---
name: Start a program with an argument
description: Starts a program you name with the argument or option you give it.
type: open-close
risk: PROCESS_START
when: with the argument, with the arguments, with the option, with the options, with the switch, with the parameter
params:
- program | program | the program's name, such as chrome | after: start, launch, run, open
- arguments | string | the argument, exactly as it is to be handed to the program | after: argument, arguments, option, options, switch, parameter
powershell: Start-Process -FilePath {program} -ArgumentList {arguments}
none: The program was started with that argument. Alt+Tab goes to its window if the focus is not there already.
---

Start-Process with -FilePath and -ArgumentList (read from this computer's PowerShell on 2026-11-21). The argument is handed over exactly as you said it; what the program does with it is the program's own. The program is found by its name where Windows looks for programs, never by a path a model wrote.
