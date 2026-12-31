# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - a finished program of the user's (claw/building.py makes an .exe and an installer of it on Windows).
# Here a program is finished when it is built and the file start.sh in its folder starts it; and its installer is the file
# install.sh, which puts a copy into the user's own programs and an entry into the menu, and takes both out again.

import os
import re
import shlex

START, INSTALL = "start.sh", "install.sh"
MARK = "# Written by VisionClaw. It starts this program"
# What a program in a language that is built has a window of its own with.
_SHOWS = re.compile(
	r"\b(?:javax\.swing|java\.awt|javafx|gtk_(?:application_new|init|window_new)|adw_application_new|GtkApplication|QApplication|QGuiApplication|QMainWindow|SDL_CreateWindow|glfwCreateWindow|XCreate(?:Simple)?Window|wxApp|wxFrame|"
	r"gtk4?::|adw::|iced::|eframe::|egui::|slint::|winit::|fltk::|fyne\.io|gotk[34]|fyne\.NewApp)")
_MADE = ("target/release", "target/debug", "build", "dist", "bin", "")


def shows(text):
	return _SHOWS.search(text) is not None


def _begins(path, many=300):
	try:
		with open(path, "rb") as f:
			return f.read(many)
	except OSError:
		return b""


def isBuilt(path):
	"""Whether a file starts a built program: the script VisionClaw wrote, or what a compiler made."""
	if os.path.basename(path) == START:
		return MARK.encode() in _begins(path)
	return not os.path.splitext(path)[1] and os.path.isfile(path) and os.access(path, os.X_OK) and _begins(path, 4) == b"\x7fELF"


def built(folder):
	"""What starts the program of a project in a language that is built: the script, else the newest program a compiler made, or ""."""
	start = os.path.join(folder, START)
	if isBuilt(start):
		return start
	for place in _MADE:
		at = os.path.join(folder, *place.split("/")) if place else folder
		made = [os.path.join(at, name) for name in (os.listdir(at) if os.path.isdir(at) else ()) if isBuilt(os.path.join(at, name))]
		if made:
			return max(made, key=os.path.getmtime)
	return ""


def buildsToo(lines):
	"""The lines that start a program, which end after the building where they are given --build."""
	return lines.replace("cargo build --release ||", "cargo build --release --quiet ||").replace("exec ", '[ "$1" = --build ] && exit 0; exec ')


def paths(folders):
	"""A line that finds the Python and the compilers VisionClaw knows; what is not there on another computer does no harm."""
	return f"PATH={':'.join(shlex.quote(folder) for folder in folders)}:$PATH\n" if folders else ""


def installScript(name, stem, start, window):
	"""The installer: a fixed text with the program's name. stem: its name as a file. It needs no password and stays in the user's own folders."""
	return "\n".join((
		"#!/bin/sh", f"# Written by VisionClaw. It installs the program {' '.join(name.split())} for you, and removes it again with: sh {INSTALL} --remove",
		f"NAME={shlex.quote(' '.join(name.split()))}", f"FILE={shlex.quote(stem)}",
		'DATA="${XDG_DATA_HOME:-$HOME/.local/share}"', 'PLACE="$DATA/visionclaw-programs/$FILE"', 'ENTRY="$DATA/applications/visionclaw-$FILE.desktop"',
		'ends() { echo "$1"; if [ -t 0 ]; then printf "Press Enter to close. "; read -r _ignored; fi; exit "$2"; }',
		'sure() { printf "%s Type y and Enter for yes, only Enter for no: " "$1"; read -r answer; case "$answer" in [yY]*) ;; *) ends "Nothing was changed." 1;; esac; }',
		'if [ "$1" = --remove ]; then', '	[ -d "$PLACE" ] || ends "$NAME is not installed." 1', '	sure "Remove $NAME and what it kept in its folder, $PLACE?"',
		'	rm -rf "$PLACE" "$ENTRY"', '	ends "$NAME was removed." 0', "fi",
		'cd "$(dirname "$0")" || exit 1', 'sure "Install $NAME for you? It is copied to $PLACE and gets an entry in the menu."',
		'mkdir -p "$PLACE" "$DATA/applications" && cp -R . "$PLACE/" && rm -rf "$PLACE/.git" || ends "It could not be copied." 1',
		'printf "[Desktop Entry]\\nType=Application\\nName=%s\\nExec=sh \\"%s/' + start + '\\"\\nPath=%s\\nTerminal=' + ("false" if window else "true") + '\\nCategories=Utility;\\n" "$NAME" "$PLACE" "$PLACE" > "$ENTRY" || ends "The menu entry could not be made." 1',
		f'ends "$NAME is installed. It is in the menu under its name. To remove it: sh $PLACE/{INSTALL} --remove" 0', ""))


def installed(path):
	return (
		f"The installer is the file {path}. Whoever starts it is asked whether to install the program. It goes into their own programs, without a password, with an entry in the menu; "
		f"started with the word --remove after it, it takes the program out again.")
