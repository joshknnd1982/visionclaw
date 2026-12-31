# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - a command in a terminal window of its own, in the place of a console window on Windows. The window
# stays open after the command, with a shell in it, so that what the command wrote can be read. Every terminal here is told
# what to run in its own way; the first one that is installed is used, that of the desktop before the others.

import os
import shlex
import subprocess

from ..claw import host

# (the program, what comes before the command to run). The command itself is always bash with a script of its own.
_TERMINALS = (
	("mate-terminal", ("--disable-factory", "-x")), ("gnome-terminal", ("--wait", "--")), ("konsole", ("-e",)),
	("xfce4-terminal", ("--disable-server", "-x")), ("xdg-terminal-exec", ()), ("kgx", ("-e",)), ("ptyxis", ("--",)), ("xterm", ("-e",)),
)


def find():
	"""(the terminal's program, what comes before the command), or None where no terminal is installed."""
	for name, before in _TERMINALS:
		path = host.program(name)
		if path:
			return path, before
	return None


def start(arguments, folder, env=None):
	"""Run a command (a list) in a window of its own, which closes with it. Gives the terminal's process, which ends when the
	window does. Raises OSError with a sentence for the user."""
	found = find()
	if found is None:
		raise OSError("No terminal program that VisionClaw knows is installed, such as MATE Terminal.")
	path, before = found
	# The folder and the search path are set inside: a terminal may start the command without VisionClaw's surroundings.
	script = f"cd {shlex.quote(folder)} || exit 1; "
	if env and env.get("PATH"):
		script += f"export PATH={shlex.quote(env['PATH'])}; "
	script += "exec " + " ".join(shlex.quote(str(one)) for one in arguments)
	return subprocess.Popen([path, *before, host.program("bash") or "bash", "-c", script], cwd=folder, env=env,
		stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def stays(command, folder, extraPath=""):
	"""Run a command as the user would type it in a window that stays open after it, with a shell."""
	env = dict(os.environ)
	if extraPath:
		env["PATH"] = extraPath + os.pathsep + env.get("PATH", "")
	return start([host.program("bash") or "bash", "-c", f"{command}\necho; echo \"The command ended with $?.\"; exec bash -i"], folder, env)
