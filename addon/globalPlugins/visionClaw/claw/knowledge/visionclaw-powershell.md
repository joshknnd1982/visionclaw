<!-- Written on 2026-11-20 from VisionClaw's own code: claw/psabilities.py and claw/abilities (abilities), claw/psforms.py
(forms), claw/pocket.py (VisionClaw's own small tools), claw/psfacts.py (what PowerShell says about itself), claw/psflow.py,
claw/pscheck.py and claw/psdescribe.py (the check, the plain words, the question, undo, the history), claw/pswriter.py and
claw/psloop.py (a script written in pieces, and the tries) and powershelltools.py (the tools). When the code changes, read it again and bring these up to date; do not write them from memory. Each section
is short on purpose: one section is one answer, and it is given to the user word for word by the smallest models. Nothing
may stand between this comment and the first heading but the title, or it becomes a section. -->
# VisionClaw and PowerShell: commands with your final say

## What VisionClaw can do with PowerShell and commands, and what an ability is
VisionClaw can find things out and do things through Windows PowerShell. You ask in plain words and never read or write a
command. For each job VisionClaw has a fixed text of its own, an ability, and fills in what your words name. Say: what can
you do with PowerShell, to hear every ability.

## Searching for text in files, counting lines, comparing files, a checksum, the size of a folder
Say: find the lines that mention, then the word, then in my, then the folder's name, then folder. Or: how many lines are
in, then a file's name with its ending. Or: are, then two file names, the same. Or: how big is my Music folder. VisionClaw's
own tools do this; they only read, in your own folders, and nothing is asked.

## Whether PowerShell is run without asking, and what the question before a command says
Nothing goes through PowerShell without your yes. Before every command you hear what you asked, what it looks at, what it
changes and which files it makes. The answers are: Run it; Say first what it would do; Read me the exact script; No, do
not run it. In the settings file you can choose to be asked only when something changes.

## Running a PowerShell script of your own that you wrote yourself
Say: run this PowerShell, then a colon, then your script. PowerShell's own parser reads it without running it, VisionClaw
says in plain words what it does, and asks. A script it cannot explain is not run: nothing that deletes, goes online,
installs software, changes security settings or needs administrator rights.

## What PowerShell did VisionClaw run, the history of scripts, keeping and forgetting a script
Say: what PowerShell did you run, to hear the last run; add with the script to hear the script itself. Say: keep that last
PowerShell script and call it, then a name. Say: forget the PowerShell history, to delete the last run's history, or all
of it after a question.

## Undoing what a command changed, and whether PowerShell deletes or overwrites files
Say: undo that. A file a command made goes to the Recycle Bin; a file it changed is put back from the copy VisionClaw
kept before the command ran. VisionClaw never writes over a file that is there and never deletes anything with a command.

## Saving a list as a file, copying a list to the clipboard, sorting and counting what was found
After what you ask for, add: and save the list as a file called, then a name ending in .csv; or: put the list on the
clipboard; or: sorted by name; or: and count them. Saving makes a new file and the clipboard is replaced, so both are
asked about first.

## Why VisionClaw used its own tool and not PowerShell, and how to make it use PowerShell
For text and files VisionClaw has small tools of its own that only read. They are tried first, because they start nothing
and need no question. Say with PowerShell, or use PowerShell to, in your request, and PowerShell does the job instead,
after the question.

## Which PowerShell version is on this computer, the script execution policy, and whether a command or tool such as grep is here
Say: which version of PowerShell do I have; what's my PowerShell execution policy; is grep on this computer; what does the
PowerShell command, then its name, do. VisionClaw asks the PowerShell on this computer about itself with a fixed command
that only reads. It never changes the script policy.

## Having a PowerShell script or command written for something no ability does
Say: write a PowerShell command that, and what it should do; or begin with use PowerShell to. Where no ability does it,
the model writes a short script one small piece at a time. Plain code finds every file and folder you name, checks each
piece, says what the script does and asks before it runs. This needs a model of 4B or more.

## What happens when a PowerShell command fails, and how often VisionClaw tries again
VisionClaw reads what PowerShell reported, says what went wrong and tries another way, at most six times, each said as
a try with its number. A script that changes something is never tried again by itself: VisionClaw stops, says what
changed, and asks whether to put it back. When Windows did not allow it, it stops.

## What VisionClaw cannot do with PowerShell yet
A script written for you is short, and a model can be wrong about what answers your question; the answer says that a
model wrote it. A script that must work a place out while it runs is not run. VisionClaw downloads no tools and runs
nothing as administrator. This part has not been run inside NVDA yet.
