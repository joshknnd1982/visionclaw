<!-- Written on 2026-11-21 from Microsoft Learn, read that day, for Windows PowerShell 5.1: Get-ChildItem, Get-Content,
Set-Content, Copy-Item and Move-Item (learn.microsoft.com/powershell/module/microsoft.powershell.management/, each
page with ?view=powershell-5.1), Select-String (.../microsoft.powershell.utility/select-string?view=powershell-5.1)
and about_CommonParameters (.../microsoft.powershell.core/about/about_commonparameters?view=powershell-5.1) for
-WhatIf. In VisionClaw's own words; only names of commands and parameters are Microsoft's. Every command line shown
only looks, and was handed to VisionClaw's checker that day. When it is brought up to date, read the pages again;
write nothing from memory. Each section is short on purpose: one section is one answer. Nothing may stand between
this comment and the first heading but the title. -->
# PowerShell's commands for files and folders

## How to list the files and folders of a folder with Get-ChildItem
Get-ChildItem lists what is in a folder. -Recurse also lists what is in the folders below it, and -Depth with a
number says how many levels down. -File lists files only, -Directory folders only, and -Filter keeps names that
fit, as in: Get-ChildItem -Recurse -File -Filter *.txt. Hidden files are listed only with -Force.

## How to find text in files with Select-String, PowerShell's grep
Select-String looks for text line by line and gives the file's name, the line's number and the line. It reads
what it looks for as a regular expression unless -SimpleMatch is added, and does not tell capital letters from
small ones unless -CaseSensitive is added. -Context with a number adds the lines around each find.

## How to read a file, or only its first or last lines, with Get-Content
Get-Content reads a file a line at a time. -TotalCount with a number gives that many lines from the beginning, and
-Tail gives that many from the end, as in: Get-Content -LiteralPath 'notes.txt' -Tail 5. In plain words, ask
VisionClaw: read the last 5 lines of, then the file's name.

## What Set-Content does to a file, and how it differs from Add-Content
Set-Content writes new content into a file and replaces what the file held. Add-Content adds to the end and keeps
what is there. Because Set-Content replaces, VisionClaw copies a file before a command changes it, names the file
in its question, and puts it back when you say: undo that.

## How Copy-Item copies a file or folder
Copy-Item copies a file or folder to another place and leaves the original where it is. A new name written into
-Destination copies and renames in one go. For a folder with everything in it, -Recurse is added. In plain words,
ask VisionClaw: copy, then the file's name, to my, then the folder's name.

## How Move-Item moves a file or folder, and what happens when the name is taken
Move-Item moves a file or folder with everything in it: it appears in the new place and is gone from the old one.
Where something of that name is already in the new place, Move-Item reports an error and moves nothing. VisionClaw
keeps it that way: it never writes over what is there.

## What -LiteralPath means, and why VisionClaw names every file with it
A place given with -LiteralPath is used exactly as written: no character in it is read as a wildcard. Between
single quotation marks PowerShell changes nothing in it either. VisionClaw names every file and folder this way,
with its full name, so that a star or a bracket in a file's name cannot mean other files.

## What -WhatIf does: hearing what a command would do without doing it
A command that changes something, run with -WhatIf, writes a message that says what it would do, and does not do
it. In VisionClaw's question before a command, the answer Say first what it would do has PowerShell do this for
the whole script, where it is offered; then you are asked again before anything is changed.
