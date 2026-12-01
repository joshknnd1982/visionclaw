<!-- Written on 2026-11-21 from Microsoft Learn, read that day, for Windows PowerShell 5.1: about_PowerShell_exe
(learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_powershell_exe?view=powershell-5.1),
Get-Help (.../microsoft.powershell.core/get-help?view=powershell-5.1), Get-Command
(.../microsoft.powershell.core/get-command?view=powershell-5.1), about_Pipelines
(.../microsoft.powershell.core/about/about_pipelines?view=powershell-5.1) and Get-Process
(.../microsoft.powershell.management/get-process?view=powershell-5.1). In VisionClaw's own words; only names of
commands and parameters are Microsoft's. Every command line shown only looks, and was handed to VisionClaw's checker
that day. When it is brought up to date, read the pages again; write nothing from memory. Each section is short on
purpose: one section is one answer. Nothing may stand between this comment and the first heading but the title. -->
# PowerShell itself: commands, help and pipelines

## How a PowerShell command is named: a verb, a hyphen and a noun
A PowerShell command's name is a verb, a hyphen and a noun, as in Get-Process or Get-Help. What follows the name
are its parameters: a hyphen and the parameter's name, then its value, as in Get-Process -Name notepad. You never
have to write one: ask VisionClaw in plain words and it fills in a command of its own.

## How to try one PowerShell command without opening a PowerShell window
Say: run this PowerShell, then a colon, then the command, as in: run this PowerShell: Get-Process -Name notepad.
VisionClaw has PowerShell read the command without running it, says in plain words what it does, and asks before
it runs. What the command writes is read out to you.

## How to get help for a PowerShell command with Get-Help
Get-Help and a command's name says what the command does, as in: Get-Help Get-Process. Add -Examples for its
examples, -Full for everything, or -Parameter and a parameter's name for that one parameter. Get-Help about_* lists
the articles on PowerShell's concepts.

## Why Get-Help says only a little on some computers
Get-Help reads help files that are on the computer. The parts of PowerShell that come with Windows bring no help
files, so only basic information is given until help files are downloaded with Update-Help. VisionClaw runs
nothing that goes online, so it does not run Update-Help; the full help is on Microsoft's website.

## How to find out which PowerShell commands exist with Get-Command
Get-Command lists the commands on the computer: cmdlets, functions and other names for them. Narrow it by verb or
noun, as in: Get-Command -Noun Process. Get-Command -Name dir says which command the name dir stands for. In plain
words, ask VisionClaw: what does the PowerShell command, then its name, do.

## What a pipeline is, and what the bar character between two commands does
The bar character, |, between two commands hands what the first one finds to the next one, from left to right, one
thing at a time. Get-Process | Where-Object -Property MainWindowTitle lists the running programs and keeps those
that have a window title. In VisionClaw you can say sorted by name, or and count them, instead.

## How powershell.exe is started with a command, and what -Command and -NoProfile mean
The program powershell.exe takes what it is to run after -Command; where that is a hyphen it reads the commands
from its input. -NoProfile starts it without reading the user's profile. VisionClaw starts PowerShell this way
itself, without a window, so there is nothing for you to type.

## Why a PowerShell command cannot ask you a question when VisionClaw runs it
PowerShell started with -NonInteractive turns anything that would wait for typing, such as Read-Host or a
confirmation, into an error instead of waiting. VisionClaw starts it so, because a hidden question would leave you
waiting with nothing said. VisionClaw asks you itself, before the command runs.

## What PowerShell's exit code says
When powershell.exe has run what it was given, it ends with a number, its exit code: 0 when the last command
worked, 1 when it did not, and 1 as well when an error stopped the script. VisionClaw reads that number and
PowerShell's own error records to tell you whether a command worked.
