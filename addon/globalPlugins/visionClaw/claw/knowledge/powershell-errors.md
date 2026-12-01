<!-- Written on 2026-11-21 from VisionClaw's own code, not from Microsoft's pages: claw/pserrors.py, whose categories
were made from error records that Windows PowerShell 5.1 wrote on the owner's computer on 2026-11-20, and
claw/psloop.py for what is tried again. When the code changes, read it again and bring these up to date; do not
write them from memory. Each section is short on purpose: one section is one answer. Nothing may stand between this
comment and the first heading but the title. -->
# What went wrong with a PowerShell command, and what you can do

## Windows security stopped the script, or says it was blocked by antivirus software
Windows' own security stopped the command before it ran; nothing was changed. VisionClaw says so plainly, may try
once more with the very same script handed over in its other plain way, says that it did, and then stops. It never
disguises a script to get past a block, and nothing else is tried.

## VisionClaw did not run the script, by one of its own rules
One of VisionClaw's rules forbids what the script does: deleting for good, going online, installing software,
security settings, anything that runs by itself later, or something plain code cannot explain. The answer names
the rule and what you can do instead. Ask for the same thing in plain words.

## PowerShell cannot read the script, an unexpected token, or it was written for another shell
The script is not valid Windows PowerShell 5.1: a mark is missing, or it was written for a newer PowerShell or for
a UNIX shell, as with two ampersands between commands. A script of your own: correct it and say it again. A script
VisionClaw wrote: it writes it again by itself with only what this PowerShell has.

## A command is not recognized, or a program the script needs is not on this computer
PowerShell found no command or program of that name here. VisionClaw then tries a command that PowerShell itself
has. Ask: is, then the name, on this computer, to check; or: what can I use instead of, then the name, to hear
what is closest. A tool that can be downloaded is offered, never fetched unasked.

## A parameter cannot be found, or a value does not fit a parameter
A command was given a parameter it does not have, or a value of the wrong kind for one. For a script VisionClaw
wrote, it corrects that and tries again. For a script of your own, hear what the command takes first: say run
this PowerShell, a colon, Get-Help, the command's name, then -Full.

## Cannot find path: a file, folder or drive the script names is not there
A place the script names does not exist. A script VisionClaw wrote is written again with only the places
VisionClaw itself found by their names. Where you named the place, check the name with its ending, and say which
folder it is in, as in: in my Documents folder.

## Access is denied, or it needs administrator rights
Windows did not allow it, often because it needs administrator rights, which VisionClaw does not use yet. It is
not tried again in another form: what is not allowed stays not allowed. The step is yours to do: Windows+X opens
the Quick Link menu, where the entry with Admin in its name opens PowerShell as administrator.

## The file is being used by another program
Another program has the file open at that moment. VisionClaw waits a little and tries again, at most three more
times, and the waiting ends when you stop the request with NVDA+Alt+X. If it still fails, close the file in the
program that has it open, then ask again.

## A module or a type cannot be found
The script needs a part of PowerShell or a kind of object that this computer does not have. VisionClaw then does
it with commands that are here. For a script of your own, that part would have to be installed, which VisionClaw
does not do with a script.

## You cannot call a method on a null-valued expression, or a property cannot be found
The script went on with something that turned out empty, or asked an object for something that kind of object does
not have. It is a mistake in the script, not in your computer. VisionClaw corrects a script it wrote and tries
again; a script of your own needs that line changed.

## The script tried to ask a question, or to reach the internet
A script that VisionClaw runs can ask nothing: everything it needs is given to it beforehand, and VisionClaw asks
you itself before it runs. A script that tries to go online is stopped and not tried again: what VisionClaw runs
stays on this computer.

## Nothing of that name: no such service, program or object was found
The command worked, but nothing on this computer has the name it asked for, such as a service or a running
program. Ask VisionClaw to list what there is first, as in: list the services, and then use the name exactly as it
is listed.

## A date or number was not recognized, a value could not be converted, or letters came back damaged
The script handled a date or a number as text in a form this computer's regional settings do not read, used a
value as the wrong kind, or read a text file in the wrong way of writing letters. VisionClaw corrects a script it
wrote. Nothing on the computer is wrong.

## The script wrote nothing, or a program it ran ended with a number
Wrote nothing means the command ran and found nothing: ask more widely, or check the name or folder. A program
that ends with a number other than 0 says that it did not work; VisionClaw reads that number with what the
program wrote, and tells you.

## It did not finish in time and was ended, or it wrote too much
A command that has not finished after its time, 60 seconds unless you chose otherwise, is ended with everything it
started. One that writes more than can be taken is ended too. Ask for less at once: one folder, fewer things, or
only the parts that matter.

## Which errors VisionClaw never tries again by itself
Never tried again: what Windows did not allow, what Windows security stopped, what would go online, what you said
no to, and what you stopped. A script that changes something is never tried again by itself either: VisionClaw
stops, says what did change, and asks whether to leave it or put it back.
