<!-- The counterpart of claw/knowledge/visionclaw-powershell.md on Linux (claw/host.note). Written on 2026-12-31 from
VisionClaw's own code: claw/psabilities.py with onlinux/abilities.py, looks.py and doings.py (abilities), claw/pocket.py
(VisionClaw's own small tools), onlinux/commands.py and cmdtools.py (the command line) and onlinux/nixtools.py (tools). When the
code changes, read it again and bring these up to date; do not write them from memory. Each section is short on purpose: one
section is one answer, and it is given to the user word for word by the smallest models. Nothing may stand between this comment
and the first heading but the title, or it becomes a section. -->
# VisionClaw's abilities and commands, with your final say

## What VisionClaw can do with commands on this computer, and what an ability is
You ask in plain words and never read or write a command. For many jobs VisionClaw has a fixed way of its own, an ability, and
fills in what your words name. What no ability does is done on the command line by Goose, with your model. Say: which abilities
do you have, to hear every one. PowerShell is a part of Windows and is not used here.

## Searching for text in files, counting lines, comparing files, a checksum, the size of a folder
Say: find the lines that mention, then the word, then in my, then the folder's name, then folder. Or: how many lines are in,
then a file's name with its ending. Or: what is the difference between,
then two file names. Or: how big is my Music folder. VisionClaw's own
tools do this; they only read, in your own folders, and nothing is asked.

## Whether VisionClaw asks before it changes something, and what the question says
An ability that only looks runs at once; only reading the clipboard and looking at a window with a helper are asked about. One that changes something says first what it would change, from what to what or which
file it would make, and does it only after your yes. That question is asked whatever the settings say. On the command line, a
command that changes something, deletes, installs or goes online is asked about one by one.

## Running a PowerShell script of your own
A PowerShell script is not run on Linux: before a script runs, VisionClaw has to be able to explain it, and it can do that only
with the PowerShell of Windows. Say in your own words what the script is to do, or type a command of Linux itself.

## Which commands did VisionClaw run, the history of commands, and forgetting a command
Say: what commands did you run, to hear the last one that worked, with the words you asked for it with. Say: forget the last
command, or: forget all the commands. Each is asked about first. This is the list of the command line; what an ability
changed is on the list of changes: ask what did you change.

## Undoing what an ability changed, and whether VisionClaw deletes or overwrites files
Say: undo that. A setting goes back to what it was, a file an ability made goes to the trash, a renamed file gets its old name
back, and a line that was added is taken off. An ability never writes over a file that is there and never deletes one.

## Saving a list as a file, copying a list to the clipboard, sorting and counting what was found
After what you ask for, add: and save the list as a file called, then a name ending in .csv; or: put the list on the clipboard;
or: sorted by name; or: and count them. Saving makes a new file and the clipboard is replaced, so both are asked about first.

## Whether a command or tool such as grep is here, and what a tool does
Say: is grep on this computer; what does the grep command do; what can I use instead of awk. Where a tool is not here,
VisionClaw names what does the same job, and can get it through Nix after asking you.

## What VisionClaw cannot do with its abilities on Linux
Reading the registry, showing or hiding the endings of files, saying where the taskbar's buttons are and everything about
PowerShell itself are about Windows; VisionClaw says so when you ask. What the system keeps as its own setting, such as the time
zone on Sona, is changed in Sona Manager.
