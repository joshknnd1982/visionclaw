# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - in the place of the jobs that are done with PowerShell on Windows. What a script would find out or do
# there is done on Linux's own command line by the tool command_line (cmdtools.py): Goose works the commands out with the user's
# model, and plain code judges each one before it runs (claw/goose.py), as in any task of Goose's. No check is left out for it.
# VisionClaw's checker of scripts reads them with Windows PowerShell's own parser and by rules about Windows' commands, folders
# and registry; what it cannot explain does not run, so a PowerShell script that is handed over is not run here.
#
# The history is that of the commands that worked, which command_line keeps with the words they were asked for with.

from ..claw import host
from ..claw.tools import ToolError

LISTED = 10
_NO_SCRIPT = (
	"Before a script runs, VisionClaw has to be able to explain it, and it can do that only with the PowerShell of Windows. Nothing was run. "
	"To have the same done here, say in your own words what it is to do, or type a command of Linux itself.")
_ABOUT = (
	"What VisionClaw does on Windows with PowerShell is done here on the command line. Say in your own words what you want to know or have done, such as: how many files are in my Downloads folder; which programs use the most memory; "
	"pack my folder Letters into a zip file. Goose works out the commands with your model, and VisionClaw reads each one before it runs and asks you about any that changes something outside its own folder, deletes or installs. "
	"You can also type a command itself, such as: df -h. To hear which commands were run, say: what commands did you run. To run one once more, say: run it again, with the words you asked for it with.")
_ALL = (" all ", " every ", " everything ", " whole ", " entire ")


def _kept(plugin):
	from .. import goosebridge
	return goosebridge.bridgeFor(plugin).home


def _one(item):
	return f"On {item.get('day') or 'an earlier day'}, for: {str(item['what']).rstrip('.')}. The {'commands were' if len(item['ran']) > 1 else 'command was'}: {'; then: '.join(item['ran'])}"


def historyText(home, asked=""):
	found = home.commands()
	if not found:
		return "No command that VisionClaw ran on the command line is kept: none was run, or their list was deleted."
	many = {"all", "every", "list", "commands", "each"} & set("".join(char if char.isalnum() else " " for char in str(asked).lower()).split())
	if not many or len(found) == 1:
		return "The last command that worked. " + _one(found[0]) + (f"\n{len(found)} are kept; ask for the list to hear them all." if len(found) > 1 else "")
	return "\n".join([f"{len(found)} commands that worked are kept, the newest first."] + [f"{number}. {_one(item)}" for number, item in enumerate(found[:LISTED], 1)])


def forget(home, asked, confirm, agree):
	"""As with the history on Windows: all of it only after a question that is always asked."""
	found = home.commands()
	if not found:
		return "There is no command to forget."
	whole = any(word in f" {str(asked).lower()} " for word in _ALL)
	(agree if whole else confirm)(f"Delete the list of all {len(found)} commands that are kept? This cannot be undone." if whole and len(found) > 1 else f"Delete this from the list of commands? {_one(found[0])}\nThis cannot be undone.")
	home.forgetCommands(None if whole else [found[0]["what"]])
	return "The list of commands is empty now." if whole or len(found) == 1 else "It is deleted from the list of commands."


def forTool(name, plugin, tools, confirm, agree):
	"""What the tool does on Linux, or None for one that is not of this file."""
	def onCommandLine(task, asked="", **_form):
		return tools.get("command_line").fn(task, asked=asked or getattr(task, "request", ""))

	def words(task, asked):
		return asked or getattr(task, "request", "") or ""

	def keep(task, name="", asked=""):
		found = _kept(plugin).commands()
		if not found:
			raise ToolError("There is no command to keep: none has worked yet.")
		return f"VisionClaw keeps each command that worked by itself, with the words you asked for it with, so there is nothing more to do. {_one(found[0])}"

	def notRun(task, **_form):
		raise ToolError(host.notHere("running a PowerShell script", _NO_SCRIPT))
	return {
		"ps_look": onCommandLine, "ps_do": onCommandLine, "ps_write": onCommandLine, "ps_run": notRun, "ps_keep": keep, "ps_abilities": lambda task, asked="": _ABOUT,
		"ps_history": lambda task, asked="": historyText(_kept(plugin), words(task, asked)), "ps_forget": lambda task, asked="": forget(_kept(plugin), words(task, asked), confirm, agree)}.get(name)
