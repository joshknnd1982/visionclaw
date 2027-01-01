# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux, in the screen reader Linda (NVDA's source brought to Linux). Nothing outside this package imports it
# on Windows: every import of it stands behind claw/host.LINUX.
#
#   the words
#   gate.py          the tools whose work belongs to the package there, each with the sentence that says so
#   wording.py       VisionClaw's own sentences as they are true on Linux (claw/host.words); sentences.py: those without _()
#   labels.py        what Linda says of the lists and boxes in VisionClaw's own windows
#   notes.py         the notes on the system's keys and on VisionClaw itself that are others there, in the folder knowledge
#
#   the desktop
#   x11.py           the windows on the screen: which is in front, their names, switching, closing, minimizing
#   desk.py          the system tray, the taskbar, the notifications, the menu and the quick settings
#   picture.py       pictures of the screen and of the clipboard
#   keys.py          typing for the user; mouse.py: the pointer; fingers.py: one finger or a pen; joystick.py: a game controller
#   programs.py      the programs that can be opened (.desktop files), folders, the trash; no Linda needed
#   facts.py         memory, processor, drives, graphics, battery, network, read from the kernel; room.py: what fills the drives
#   sound.py         the computer's volume and the microphone, through PipeWire's or PulseAudio's own programs
#   computerside.py  what computertools.py asks Windows for, answered on Linux with the parts above
#   deeplook.py      the native helpers (looker.py, and filter.cpp for one that is built), through AT-SPI
#
#   programs and the engine
#   child.py         programs that end with Linda, whatever way Linda ends (guard.py is the program that sees to it)
#   runner.py        running a program and reading what it says; terminal.py: in a window of its own
#   enginekeeper.py  the engine the models run in, llama.cpp's server from the system's packages; janaskeeper.py: the second one
#   abilities.py     what PowerShell does on Windows, done by VisionClaw itself: each ability's words, and how it is carried out
#   looks.py         those that only look, with processes.py; doings.py: those that change something, with desktopsettings.py
#   files.py         which places of a home folder are secret or start programs; alike.py: what does the job of a tool
#   commands.py      what no ability does, on the command line
#   nixtools.py      command-line tools through Nix; archives.py: from a project's releases on GitHub
#   carried.py       a copy of VisionClaw with everything in it, to carry away
#
#   the user's own programs, and Goose
#   goosehere.py     where Goose is, and what in a command points beyond a project; goosepage.py: the window of Goose Desktop
#   pyenv.py         the Python they run in; finished.py: a finished one; drive.py: trying its window; android.py: an app
#
#   documents
#   writer.py        LibreOffice Writer in Word's place, with writerside.py beside it; pdfpages.py; speller.py
