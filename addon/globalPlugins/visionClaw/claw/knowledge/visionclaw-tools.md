# VisionClaw's notes on command-line tools: finding them, the closest similar, downloading after a question, removing

Written on 2026-11-20 from VisionClaw's own code (claw/toolpacks.py, claw/psalike.py, tooltools.py), and on 2026-12-23 with claw/anytool.py and claw/cmdline.py; what a phone needs is from developer.android.com, read that day. These notes are asked only when a question names a command-line tool such as grep, Coreutils, winget, or the tools VisionClaw downloads.

## What VisionClaw does when you name a tool such as grep

Name the tool in what you ask, as in: use grep to find the lines that mention budget in my work folder. If the tool is on this computer, VisionClaw says what it will run and asks, then runs it by its full path and says what it wrote. If it is not here, VisionClaw says so, says what is closest and already here, and asks whether to download it.

## Which tool is tried first: VisionClaw's own, PowerShell's, then a download

VisionClaw's own small tools search text, count lines, compare files and work out checksums with no download and no question. Next come the commands PowerShell and Windows have. Only then a tool that must be downloaded. A worse tool is never used in silence: VisionClaw says which one did the job.

## What is closest to a tool that is not on this computer

Ask: what can I use instead of grep, or: what is the closest thing to sed. VisionClaw names at most three things that are here and do the same job or part of it, each with one sentence on what it does and how it differs, and says whether it could download the tool itself. Nothing is downloaded by asking.

## How to have VisionClaw download grep and the other Coreutils tools

Say: download grep, or: install Coreutils. VisionClaw can download one set of tools, Microsoft Coreutils for Windows: grep and about 75 other command-line tools. It always asks first, and its question says what the tools are, where they come from, what the install changes on the computer and how to remove them. Saying no downloads nothing.

## How to install adb, yt-dlp, pandoc, exiftool or any other command-line tool

Say: install, and the tool's name, as in install adb. VisionClaw finds it in winget, Windows' own package manager, and asks first: the question says the tool's version, its maker, its licence, where it comes from and how to remove it. For a tool VisionClaw does not know, say: install the command line tool, and its name. To get a newer one, say: update, and its name.

## How to turn on USB debugging so that adb finds an Android phone

On the phone, open Settings, About phone, and press Build number seven times; on a Samsung phone it is under Software information. Go back, open System, Developer options, and turn on USB debugging. Connect the phone with a USB cable, unlock it, and choose Allow. Then say: list my phones with adb.

## How to hear an Android phone on the computer or work it with the computer's keyboard

Say: play my phone's sound on this computer, or: use my phone with this keyboard. scrcpy does both, and VisionClaw offers to install it. USB debugging must be on first. It runs in a window of its own; to end it, go to that window, press Control+C and close it with Alt+F4.

## What installing Coreutils changes on the computer

It installs into the folder Windows keeps programs in, for every user, which needs administrator rights. It adds one entry to Windows' list of installed programs and one key to the registry. VisionClaw installs it so that the system PATH and what find and sort mean stay as Windows has them. The question offers putting the commands on the PATH as your own choice.

## How to hear which tools VisionClaw downloaded and how much room they take

Ask: what tools did you download. VisionClaw says each set of tools it installed, its version, the day, the request that led to it, how much room it takes, when a tool of it was last used, and how to remove it. It also says what was on the computer already and what it can download.

## How to remove a tool VisionClaw downloaded

Say: remove grep, or: remove Coreutils, or: remove the tools you downloaded. VisionClaw asks first, has winget uninstall it, looks again, and says whether anything was left behind. It removes only what it installed itself. A set of tools that was not used for 60 days is offered for removal once; nothing is ever removed by itself.

## What a tool of Coreutils does, such as tac, nl or wc

Ask: what does the tac tool do. VisionClaw says in plain words what the tool is for, whether it is on this computer, and what does the same job here. To run one that only reads on a file, say: run wc on, and the file's name. Tools that delete, such as rm, are never run: ask VisionClaw to delete a file and it goes to the Recycle Bin.

## Why a word such as sort, find or head is not taken for a tool

Many tools are named with everyday words. VisionClaw takes such a word for a tool only where you say tool, command or program, as in: the sort tool. So sort this column by date stays a request about the column.

## What VisionClaw never does with tools

It never downloads without asking, never installs anything a model named by itself, never downloads a tool but through winget or from its own short list, never changes the PATH unless you chose that, and never leaves an installer or a second copy behind. Everything it installed is in its list of tools and can be removed in words.
