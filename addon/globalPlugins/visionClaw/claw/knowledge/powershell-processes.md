<!-- Written on 2026-11-21 from Microsoft Learn, read that day: Get-Process, Start-Process and Stop-Process for Windows
PowerShell 5.1 (learn.microsoft.com/powershell/module/microsoft.powershell.management/, each page with
?view=powershell-5.1), and for .NET Framework 4.8 Process.CloseMainWindow
(learn.microsoft.com/dotnet/api/system.diagnostics.process.closemainwindow?view=netframework-4.8) and
Process.MainWindowTitle (.../system.diagnostics.process.mainwindowtitle?view=netframework-4.8). In VisionClaw's own
words; only names of commands, parameters and members are Microsoft's. Every command line shown only looks, and was
handed to VisionClaw's checker that day. When it is brought up to date, read the pages again; write nothing from
memory. Each section is short on purpose: one section is one answer. Nothing may stand between this comment and the
first heading but the title. -->
# PowerShell's commands for running programs

## How to list the programs that are running with Get-Process
Get-Process lists every running program, which Windows calls a process. -Name with a program's name, or -Id with
its number, gives that one, as in: Get-Process -Name notepad. The name is the program file's name without .exe.
In plain words, ask VisionClaw: with PowerShell, is, then the name, running.

## How to list only the running programs that have a window
Each running program has a main window title, which is empty where the program has no window. So this line lists
the programs that have one: Get-Process | Where-Object -Property MainWindowTitle. The main window is the one that
has the focus at that moment, which is not always the program's first window.

## How to find a running program's file version, and when that needs administrator rights
Get-Process with -FileVersionInfo gives the version information of the program's file, as in:
Get-Process -Name notepad -FileVersionInfo. With -Module it lists the files the program has loaded. For a program
that another account started, both need PowerShell run as administrator, which VisionClaw does not do.

## How Start-Process starts a program or opens a document
Start-Process starts what -FilePath names: a program, or a document, which is then opened by the program Windows
uses for it. -ArgumentList hands the program its arguments. Starting a program changes what is in front of you, so
VisionClaw asks first; to open something by its name, simply say: open, and the name.

## How Stop-Process ends a program, and what it needs
Stop-Process ends running programs, named with -Name or by their number with -Id. To end a program another account
started, PowerShell must be run as administrator. VisionClaw never ends NVDA, Windows' own programs or what sound
needs, and asks before it ends anything.

## Closing a program the gentle way and forcing it to end: the difference
Asking a program to close its main window is what closing it from its system menu does: the program may ask
whether to save, or refuse. Forcing it to end stops it at once, and what was being edited in it can be lost. So
close a program by saying: close, and its name; force it only when it no longer answers.

## Why a request to close a program can come back as not sent
The request to close a main window is not sent where the program has no main window, or where that window is
turned off for the moment, as it is while one of the program's dialogs is open. Then go to that dialog with
Alt+Tab, answer it with the keyboard, and close the program again.
