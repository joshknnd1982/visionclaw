# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - in the place of the jobs that are done with PowerShell on Windows. What one of VisionClaw's abilities
# does, VisionClaw does by itself (abilities.py). Anything else a script would find out or do there is done on Linux's own
# command line by the tool command_line (cmdtools.py): Goose works the commands out with the user's model, and plain code judges
# each one before it runs (claw/goose.py), as in any task of Goose's. No check is left out for it.
# VisionClaw's checker of scripts reads them with Windows PowerShell's own parser and by rules about Windows' commands, folders
# and registry; what it cannot explain does not run, so a PowerShell script that is handed over is not run here.
#
# The history is that of the commands that worked, which command_line keeps with the words they were asked for with.

from ..claw import host, psabilities
from ..claw.tools import ToolError

LISTED = 10
# The kinds of request (claw/planner.RECIPES) and the tools (powershelltools.register) that are said by the word PowerShell on Windows.
JOBS = {
	"ps_script": ("hear why a PowerShell script is not run here", "say why a PowerShell script the user wrote out is not run on this computer, and how the same is done here"),
	"ps_write": ("have something done on the command line", "have commands worked out and run on the command line for something that none of VisionClaw's abilities does, where the user names a script or PowerShell as the means; "
		"each command is read by plain code before it runs, and one that changes something is asked about"),
	"ps_history": ("say which commands were run", "say which commands VisionClaw ran on the command line, and what each was asked for with"),
	"ps_forget": ("delete the list of the commands that were run", "delete the last command from the list of those that were run, or the whole list"),
	"ps_keep": ("hear how a command is kept", "say how the last command that was run is kept, and how it is run again"),
	"ability_info": ("say what VisionClaw can do with commands", "say what VisionClaw can do by itself and on the command line of this computer"),
}
TOOLS = {
	"ps_look": ("find something out on this computer through one of VisionClaw's abilities, which only looks: text in files, facts about files, folders, programs, services and the system", "Finding it out"),
	"ps_do": ("do something on this computer through one of VisionClaw's abilities that changes something, after saying what it changes and asking", "Getting it ready"),
	"ps_write": (JOBS["ps_write"][1], "Working out the commands"), "ps_run": (JOBS["ps_script"][1], "Looking at your script"), "ps_history": (JOBS["ps_history"][1], "Looking at the commands that were run"),
	"ps_forget": (JOBS["ps_forget"][1], "Deleting from the list of commands"), "ps_keep": (JOBS["ps_keep"][1], "Looking at how the command is kept"),
}
_NO_SCRIPT = (
	"Before a script runs, VisionClaw has to be able to explain it, and it can do that only with the PowerShell of Windows. Nothing was run. "
	"To have the same done here, say in your own words what it is to do, or type a command of Linux itself.")
_ABOUT = (
	"What none of these does is done on the command line. Say in your own words what you want to know or have done: Goose works out the commands with your model, and VisionClaw reads each one before it runs and asks you about any that changes something outside its own folder, deletes or installs. "
	"You can also type a command itself, such as: df -h. To hear which commands were run, say: what commands did you run. To run one once more, say: run it again, with the words you asked for it with.")
_ALL = (" all ", " every ", " everything ", " whole ", " entire ")


def _kept(plugin):
	from .. import goosebridge
	return goosebridge.bridgeFor(plugin).home


def _one(item):
	return f"On {item.get('day') or 'an earlier day'}, for: {str(item['what']).rstrip('.')}. The {'commands were' if len(item['ran']) > 1 else 'command was'}: {'; then: '.join(item['ran'])}"


def historyText(home, asked=""):
	"""The commands that are kept. What one of VisionClaw's own abilities changed is on the list of changes."""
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


def named(add):
	"""The same add(), with what these tools are and do on Linux."""
	def here(name, description, fn, fields, **options):
		said, title = TOOLS.get(name, (description, options.get("title")))
		return add(name, said, fn, fields, **dict(options, title=title))
	return here


def forTool(name, plugin, tools, confirm, agree, fn=None):
	"""What the tool does on Linux, or None for one that is not of this file. fn: what it does before this."""
	def onCommandLine(task, asked="", **_form):
		return tools.get("command_line").fn(task, asked=asked or getattr(task, "request", ""))

	def firstItself(task, asked="", **_form):
		try:
			return fn(task, asked=asked)
		except psabilities.NoAbility:
			return onCommandLine(task, asked)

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
		"ps_look": firstItself, "ps_do": firstItself, "ps_write": onCommandLine, "ps_run": notRun, "ps_keep": keep, "ps_abilities": lambda task, asked="": f"{fn(task, asked=asked)} {_ABOUT}",
		"ps_history": lambda task, asked="": historyText(_kept(plugin), words(task, asked)), "ps_forget": lambda task, asked="": forget(_kept(plugin), words(task, asked), confirm, agree)}.get(name)
