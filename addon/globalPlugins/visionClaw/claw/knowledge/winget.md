<!-- Written on 2026-11-21 from Microsoft Learn, read that day: "Use WinGet to install and manage applications"
(learn.microsoft.com/windows/package-manager/winget/), the pages of its commands search, show, install, list and
uninstall (.../winget/search, .../winget/show, .../winget/install, .../winget/list, .../winget/uninstall) and
"Debugging and troubleshooting issues with the WinGet tool" (.../winget/troubleshooting). Learn has no table of
winget's exit codes: it points to the "Return codes" file of the winget project, which was not read, so no code is
given here. What VisionClaw itself does with winget is from its own code (claw/toolpacks.py, claw/psrules.py). In
VisionClaw's own words; only names of commands and options are Microsoft's. When it is brought up to date, read the
pages again; write nothing from memory. Each section is short on purpose: one section is one answer. Nothing may
stand between this comment and the first heading but the title. -->
# winget, the Windows Package Manager

## What winget is
winget is Windows' own command-line tool for finding, installing, upgrading and removing programs. It comes with
Windows 11 and newer Windows 10 as part of App Installer. Each thing it does is a word after its name: search,
show, install, list, uninstall. VisionClaw uses it for the command-line tools you ask for, each after a question.

## How winget search finds a program to install
winget search and some words looks for programs whose name, id or short name has those words in it; capital and
small letters count as the same and wildcards are not understood. --id looks in the ids only, and --exact wants
the very same spelling. It gives the id that install needs.

## How winget show tells about a program before it is installed
winget show and a program's id gives the details that were handed in with the program, where it comes from, and
which installer winget would choose for this computer. What was not handed in is not given. It installs nothing.
It is the way to hear what a program is before saying yes to it.

## How winget install installs a program, and what its options mean
winget install wants the program named exactly; --id with --exact does that. --version asks for one version,
--silent runs the installer without its own windows, and --accept-package-agreements agrees to the program's
licence terms without the question. Without it, winget asks, and installs nothing after a no.

## How winget list tells what is installed
winget list lists the programs installed on the computer, also those that were not installed through winget, and
says where a newer version is to be had. winget list --upgrade-available lists only those. In plain words, ask
VisionClaw: what tools did you download, for what VisionClaw itself installed.

## How winget uninstall removes a program
winget uninstall removes a program, which must be named exactly, as for install; --id with --exact does that. Say:
remove Coreutils, and VisionClaw asks, has winget uninstall it, looks again and tells you whether anything was
left. VisionClaw removes only what it installed itself.

## When winget needs administrator rights, and what Windows then asks
Some programs install for every user of the computer, which needs administrator rights. Started without them,
winget lets the installer ask Windows, and Windows asks you whether to allow it; after a no nothing is installed.
On a computer set to allow this without asking, VisionClaw's own question is the only one, and it says so.

## How to find out what a winget error code means
winget ends with a number that says whether it worked. Microsoft's pages do not list the numbers; they name the
command winget error, which takes such a number and says what it means for winget and for common installers.
VisionClaw reads winget's number and its words and tells you in a sentence what happened.

## Where winget keeps its log files
winget writes log files into the folder DiagOutputDir, under Packages, Microsoft.DesktopAppInstaller_8wekyb3d8bbwe
and LocalState in your account's local application data. They say what an install did, step by step. They are
plain text, for whoever needs to find out why an install failed.

## Why VisionClaw does not run winget in a script
A script that VisionClaw runs never installs or removes software, whoever wrote it, so a script that calls winget
is refused. VisionClaw calls winget itself, by its full file name, only for its own short list of tools, only
after its question, and writes down what it installed so that it can be removed in words.
