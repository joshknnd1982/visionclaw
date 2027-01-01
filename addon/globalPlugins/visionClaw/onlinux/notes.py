# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - its notes (claw/knowledge/*.md), which answer a question about a key, a setting or VisionClaw itself
# word for word. A note about Windows itself would be a false answer here: "how do I lock the computer" is not Windows+L in
# Sona. So each of those has a counterpart of the same name in onlinux/knowledge, written from the sources of Sona, Linda and
# MATE, which stands in its place whole. Of the other notes only single sections are about Windows' own keys; SECTIONS has
# what is said instead. Asked for through claw/host.note; on Windows nothing of this is read.

import os
import re

from ..claw import host

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "knowledge")
# VisionClaw's notes on itself say Linda, the trash and the file manager as its own sentences do; these two are about programs
# for Windows and how Windows installs them, where the word is meant.
_AS_WRITTEN = ("visionclaw-goose", "visionclaw-tools")
# {note: {the heading there: (the heading here, the section)}}. "" leaves the section out.
SECTIONS = {
	"visionclaw-computer": {
		"The Start menu, the Start button, the taskbar, the system tray and quick settings": (
			"The main menu, called the Start menu on Windows, the system tray, the notifications and the window that runs a command",
			"Say: open the main menu, go to the system tray, show my notifications, open the Run window. These are parts of the desktop itself, in no program's window. VisionClaw opens "
			"each with the desktop's own key, such as Alt+F1 for the main menu, and tells you that key for next time. Sona has no taskbar and no quick settings: VisionClaw says so, and what is there instead."),
		"Switching to a window, closing, minimizing and maximizing windows": (
			"Switching to a window, closing, minimizing and maximizing windows",
			"Say: switch to Firefox, close Pluma, minimize all windows, maximize this window. VisionClaw names the window it worked. A window that stays open after it was asked to close may be asking whether to "
			"save. The keys for this are Alt+Tab to switch, Alt+F4 to close, and in Sona Super+D to go to the Desktop."),
	},
	"powershell-errors": {
		"Access is denied, or it needs administrator rights": (
			"Access is denied, or it needs administrator rights",
			"The system did not allow it, often because it needs administrator rights, which VisionClaw does not use. It is not tried again in another form: what is not allowed stays not allowed. The step is yours "
			"to do: open a terminal, with Control+Alt+T in Sona, and put sudo before the command; it asks for your password."),
	},
	"api-java-access-bridge": {"Turning on the Java Access Bridge in the Ease of Access Center": ""},
}
_SECTION = re.compile(r"^## (.*)\n((?:(?!#{1,3} ).*(?:\n|\Z))*)", re.MULTILINE)


def text(path, windows):
	"""The note at a path as it is on Linux. windows: what the file says. A file that is none of VisionClaw's own notes is left as it is."""
	name = os.path.splitext(os.path.basename(path))[0]
	if os.path.normcase(os.path.dirname(os.path.abspath(path))) != os.path.normcase(os.path.join(os.path.dirname(os.path.abspath(host.__file__)), "knowledge")):
		return windows
	here = os.path.join(FOLDER, f"{name}.md")
	if os.path.isfile(here):
		with open(here, encoding="utf-8") as f:
			return f.read()
	if name.startswith("visionclaw-") and name not in _AS_WRITTEN:
		windows = host.asOnLinux(windows)
	wanted = {host.asOnLinux(title) if name.startswith("visionclaw-") else title: said for title, said in SECTIONS.get(name, {}).items()}

	def said(found):
		new = wanted.get(found.group(1).strip())
		return found.group(0) if new is None else f"## {new[0]}\n{new[1]}\n\n" if new else ""
	return _SECTION.sub(said, windows) if wanted else windows
