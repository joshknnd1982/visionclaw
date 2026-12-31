# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux, in the screen reader Linda (NVDA's source brought to Linux). Nothing outside this package imports it
# on Windows: every import of it stands behind claw/host.LINUX.
#
#   gate.py          the tools that are there on Windows only, each with the sentence that says so
#   wording.py       VisionClaw's own sentences as they are true on Linux (claw/host.words)
#   x11.py           the windows on the screen: which is in front, their names, switching, closing, minimizing
#   picture.py       pictures of the screen and of the clipboard
#   typing_.py       typing text, and keys and mouse buttons that are held
#   programs.py      the programs that can be opened (.desktop files), folders, the trash; no Linda needed
#   facts.py         memory, processor, drives, graphics, battery, network, read from the kernel; no Linda needed
#   sound.py         the computer's volume and the microphone, through PipeWire's or PulseAudio's own programs
#   computerside.py  what computertools.py asks Windows for, answered on Linux with the parts above
#   child.py         programs that end with Linda, whatever way Linda ends (guard.py is the program that sees to it)
#   enginekeeper.py  the engine the models run in, llama.cpp's server from the system's packages
