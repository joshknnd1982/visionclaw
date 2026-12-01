<!-- Written on 2026-11-21 from pages read that day: Microsoft Learn, "Coreutils for Windows"
(learn.microsoft.com/windows/core-utils/overview) and "Commands" (learn.microsoft.com/windows/core-utils/commands);
Microsoft Learn, "Moving from Mac (Unix) to Windows" (learn.microsoft.com/windows/dev-environment/mac-to-windows),
for the names PowerShell also has; and the project's own README (github.com/microsoft/coreutils, README.md), for
that it is in preview, the shell conflicts and the Windows caveats. How VisionClaw installs and runs the tools is
from its own code (claw/toolpacks.py) and is answered in visionclaw-tools.md. In VisionClaw's own words; only the
tools' names are the project's. When it is brought up to date, read the pages again; write nothing from memory. Each
section is short on purpose: one section is one answer. Nothing may stand between this comment and the first heading
but the title. -->
# Coreutils for Windows: Microsoft's UNIX-style command-line tools

## What Coreutils for Windows is
Coreutils for Windows is a set of UNIX-style command-line tools that Microsoft maintains and that run on Windows
itself: grep, find, cat, head, tail, sort, wc and many more, nearly eighty in all. They are one program that
answers to each tool's name, such as grep.exe. Every tool says how it is used with --help.

## Whether Coreutils for Windows is finished: it is in preview
The project says of itself that it is in preview, so tools and their options may still change. VisionClaw
therefore asks each installed tool for its own --help before it uses an option, and runs for you only tools and
options that read and change nothing.

## How Coreutils for Windows is installed
Microsoft's page gives one command for it: winget install Microsoft.Coreutils. You do not type it: say download
grep, or install Coreutils, and VisionClaw asks first, with everything the install changes named, and installs
after your yes. Saying no downloads nothing.

## Why ls, cat, cp, sort and other names run PowerShell's own command instead of the tool
PowerShell has names of its own, such as ls, cat, cp, mv, rm, sort, tee, echo, sleep and pwd, and they win over
the tools of the same name. Adding .exe, as in ls.exe, means the tool. VisionClaw runs every tool by its full
file name, so it always gets the tool it names.

## What find and sort mean once Coreutils is installed
Windows has had commands called find and sort since DOS, with switches that begin with a slash. Coreutils brings
versions that understand the old switches too, so older batch files keep working. VisionClaw installs Coreutils
so that find and sort stay as Windows has them, unless you choose otherwise in its question.

## Which UNIX tools Coreutils for Windows does not bring
Left out because Windows has a command of that name already: dir, expand, more and whoami. Left out because
Windows has no signals: kill and timeout. Also left out are tools about UNIX permissions and users, such as chmod
and chown. VisionClaw says what is closest when you ask for one of them.

## How the tools behave differently on Windows: line endings, NUL, slashes, links
Windows text files often end their lines with two characters, which most of the tools handle, though a tool that
works byte by byte can notice. There is no /dev/null; its name on Windows is NUL. Both the slash and the backslash
separate folders. Making a symbolic link needs Developer Mode or administrator rights.

## Whether Coreutils needs a newer PowerShell
The tools' own integration with typing in PowerShell needs PowerShell 7.4 or later. VisionClaw does not use that
integration: it works with Windows PowerShell 5.1, which comes with Windows, and starts each tool by its full
file name without a shell. Nothing newer has to be installed for VisionClaw to use the tools.
