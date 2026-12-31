# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - work on the command line, whatever the tool (claw/cmdline.py says why and what the words ask).
#
#   command_line   done without a question first, and what came out is said: a command typed as one is run as it stands, in Windows
#                  PowerShell; anything said in other words is worked out by Goose in a project of its own, "Command line". Plain code
#                  judges every command before it runs, as in any task of Goose's (goose.judge)
#   command_help   a question about a command answered by the user's model; nothing is run
#
# A tool that is not on this computer is offered through winget, after a question that names everything (claw/anytool.py; the owner, 2026-12-23: "visionclaw plus goose
# must be able to help the user easily run terminal commands such as android ADB, and install such tools as well"). A command that waits for typing, or goes on
# until it is ended, gets a window of its own. Where a phone's tool finds no phone, plain code says what to do on the phone.

import os
import subprocess
import time

from . import computertools, goosebridge, powershelltools, psrun, tooltools
from .claw import anytool, cmdline, debuglog, goose, host, llm, prompts, psabilities, scrub
from .claw.task import TALK
from .claw.tools import FILE, VERBATIM, Result, ToolError, notChosen

# How long a tool is looked for outside the places Windows starts programs from, and how deep.
LOOK_SECONDS, LOOK_DEPTH = 8.0, 4
RUN, NOT = "Yes, run it", "No"
CREATE_NEW_CONSOLE = 0x00000010
ADB_SECONDS = 15


# How many commands that fit equally well are offered.
MOST_OFFERED = 6


def _builtIn(plugin, tool, cancel):
	"""Whether a name is a command of PowerShell's own, or one of its short names, such as ls: then no program is looked for."""
	try:
		facts = plugin.psFacts
		facts.ensure(cancel)
		return bool(facts.has(tool))
	except Exception as e:
		debuglog.error("tools", "What PowerShell itself has could not be asked", e)
		return False


def elsewhere(tool, cancel=None, roots=None, clock=time.monotonic):
	"""A tool's program where Windows does not look for it: the user's own folders (Android's tools are a folder one unpacks) and
	where programs are installed; its path, or None."""
	wanted, started = {tool.lower() + ending for ending in (".exe", ".cmd", ".bat")}, clock()
	if host.LINUX:
		return host.program(tool) or None
	if roots is None:
		env = os.environ
		roots = [os.path.join(env.get("LOCALAPPDATA", ""), "Android", "Sdk"), *computertools.userFolders().values(), os.path.join(env.get("LOCALAPPDATA", ""), "Programs"),
			env.get("ProgramFiles", ""), env.get("ProgramFiles(x86)", "")]
		roots += [os.path.join(env.get("SystemDrive", "C:") + os.sep, name) for name in (tool, "platform-tools", "tools", "adb")]
	for root in roots:
		if not root or not os.path.isabs(root) or not os.path.isdir(root):
			continue
		for folder, subfolders, names in os.walk(root):
			if clock() - started > LOOK_SECONDS or (cancel is not None and cancel.is_set()):
				return None
			if folder[len(root):].count(os.sep) >= LOOK_DEPTH:
				subfolders[:] = []
			subfolders[:] = [name for name in subfolders if not name.startswith((".", "$")) and name.lower() != "node_modules"]
			for name in names:
				if name.lower() in wanted:
					return os.path.join(folder, name)
	return None


def register(add, plugin, text, onMain, confirm, mustAgree):
	asked = text("what the user asked for, in their own words", maxLength=2000, auto=True)

	def known(task, words, look=False):
		"""(the wish, its file or None, whether it is PowerShell's own command)."""
		wish = cmdline.wish(words) or cmdline.wish(getattr(task, "request", "") or "") or cmdline.wish(words, chosen=True)
		if not wish:
			raise ToolError("The request does not say what to do on the command line.")
		tool = wish["tool"]
		path = psabilities.programPath(tool) if tool else None
		if tool and not path:
			# Installed while NVDA runs, or put where its installer does not tell Windows.
			path = tooltools.shelfFor(plugin).find(tool) or ownFfmpeg(tool)
		builtIn = bool(tool and not path and _builtIn(plugin, tool, task.cancel))
		if tool and not path and not builtIn and look and not cmdline.isCmdlet(tool):
			path = elsewhere(tool, task.cancel)
			task.check()
		return wish, path, builtIn

	def ownFfmpeg(tool):
		"""FFmpeg as VisionClaw got it for the engine (engineupdate.py), or None."""
		keeper = getattr(plugin, "engines", None)
		try:
			folder = keeper.ffmpegDir() if keeper is not None and tool.lower() in ("ffmpeg", "ffprobe") else ""
		except Exception as e:
			debuglog.error("tools", "VisionClaw's own FFmpeg could not be looked for", e)
			folder = ""
		path = os.path.join(folder or "", tool.lower() + ("" if host.LINUX else ".exe"))
		return path if folder and os.path.isfile(path) else None

	def adbServer(path):
		"""adb's own server started outside the job a command runs in: it would end with the command, and with it every connection to a phone."""
		try:
			subprocess.Popen(
				[path, "start-server"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=host.flags(psrun.CREATE_NO_WINDOW), close_fds=True).wait(ADB_SECONDS)
		except (OSError, subprocess.TimeoutExpired) as e:
			debuglog.error("tools", "adb's server did not start", e)

	def inWindow(task, folder, command, kind, path):
		"""A command in a console window of its own, which stays open after it so that what it wrote can be read."""
		if host.LINUX:
			from .onlinux import terminal
			try:
				terminal.stays(command, folder, os.path.dirname(path) if path else "")
			except OSError as e:
				raise ToolError(f"No window was opened for it: {e} Nothing was run.")
			return cmdline.opened(command, kind)
		env = psrun.childEnvironment()
		if path:
			env["PATH"] = os.path.dirname(path) + os.pathsep + env.get("PATH", "")
		try:
			subprocess.Popen([psrun.powershellPath(), "-NoLogo", "-NoProfile", "-NoExit", "-Command", command], cwd=folder, env=env, creationflags=CREATE_NEW_CONSOLE, close_fds=True)
		except OSError as e:
			raise ToolError(f"Windows did not open a window for it: {e}. Nothing was run.")
		return cmdline.opened(command, kind)

	def place(bridge, task, tell=True):
		"""The project folder this work is done in, made where it is not there yet."""
		there = bridge.home.project(cmdline.PLACE)
		if there is not None:
			folder = there[0]
		else:
			folder, said = bridge.make(cmdline.PLACE)
			if tell:
				task.emit(TALK, said)
		if not computertools.insideOwn(folder, computertools.userFolders()):
			raise ToolError(f"{folder} is not in one of your own folders, so nothing is run there.")
		return folder

	def typed(task, bridge, command, tool, path, ready=False):
		"""A command the user typed, run as it stands. ready: it is plain code's own, for one of a few wishes, and needs no question."""
		folder, shown = place(bridge, task), command
		if path and tool.lower() == "adb":
			adbServer(path)
		judged = goose.judge(goose.SHELL, {"command": command}, folder, bridge.checker(folder, task.cancel), True, True, False, goosebridge.free())
		if judged.answer == goose.REFUSE:
			raise ToolError(cmdline.typedRefusal(judged.why))
		if not ready and judged.answer == goose.ASK and not judged.looks and not (judged.kind == "outside" and not judged.noFirst):
			# What only looks is what the user typed it for, wherever it looks.
			if plugin.clawAsk(cmdline.typedQuestion(judged, command), [RUN, NOT]) != 0:
				return "You said no, so nothing was run."
		if path and not psabilities.programPath(tool):
			# It is not where Windows looks: named by its whole path when it runs; what is judged and said is what the user typed.
			command = "'" + path.replace("'", "'\\''") + "'" + command[len(command.split()[0]):] if host.LINUX else "& '" + path.replace("'", "''") + "'" + command[len(command.split()[0]):]
		if cmdline.stays(shown):
			return inWindow(task, folder, shown, cmdline.stays(shown), path)
		seconds = powershelltools.timeout()
		board = getattr(plugin, "board", None)
		job = board.begin(f"running {tool}", "Waiting for the command to end", cancel=task.cancel) if board is not None else None
		try:
			done = (psrun.shell if host.LINUX else psrun.run)(command, cancel=task.cancel, timeout=seconds, cwd=folder)
		finally:
			if job is not None:
				board.end(job, said=False)
		said = cmdline.came(shown, done, seconds)
		if tool.lower() in cmdline.PHONE_TOOLS and cmdline.phoneTrouble(said):
			said += "\n" + cmdline.phoneTrouble(said)
		if done.ended == psrun.STOPPED:
			task.emit(TALK, said)
			task.check()
		if not done.worked and not str(done.out or "").strip():
			raise ToolError(said)
		return Result(said, {"exit": done.exit, "ended": done.ended, "asWritten": True})

	def keep(task, bridge, what, commands):
		"""A command that worked is kept with the words it was asked for with, unless something in it is a secret, or nothing may be kept now."""
		text = " ".join([what, *commands])
		if commands and bridge.remembers(task) and not scrub.has(text):
			bridge.home.ran(what, commands, time.strftime("%Y-%m-%d"))

	def once(task, bridge, wish):
		"""The command worked out before that the user wants run once more. Exactly that command, judged and asked about as if it were typed now; one that took several steps is worked out anew."""
		names = wish["again"]
		if len(names) > 1:
			index = plugin.clawAsk("Which command do you mean?", [*names[:MOST_OFFERED], "None of these"])
			if index is None or not 0 <= index < len(names[:MOST_OFFERED]):
				raise ToolError("You chose none, so nothing was run.")
			names = [names[index]]
		kept = next((item for item in bridge.home.commands() if item["what"] == names[0]), None)
		if kept is None or len(kept.get("ran") or ()) != 1:
			return None, names[0]
		command = kept["ran"][0]
		tool = command.split()[0].strip("&'\"")
		task.emit(TALK, f"The command from {kept.get('day') or 'before'} for: {names[0].rstrip('.')}. It runs once more: {command}")
		return typed(task, bridge, command, tool, None), names[0]

	def run(task, asked):
		before = cmdline.wish(str(asked or "")) or cmdline.wish(str(getattr(task, "request", "") or "")) or {}
		if before.get("again"):
			done, asked = once(task, goosebridge.bridgeFor(plugin), before)
			if done is not None:
				return done
		wish, path, builtIn = known(task, str(asked or getattr(task, "request", "") or ""), look=True)
		tool, bridge = wish["tool"], goosebridge.bridgeFor(plugin)
		if tool and not path and not builtIn:
			if tool.lower() in ("ffmpeg", "ffprobe"):
				raise ToolError(cmdline.missing(tool))  # VisionClaw has a way of its own to get it
			if anytool.known(tool) is not None or cmdline.onlyItself(tool):
				# Offered with a question that names everything; for grep and the like Goose takes what is closest here.
				path = tooltools.forCommand(plugin, task, tool, wish["what"])
		if tool:
			tooltools.shelfFor(plugin).used(tool)
		if wish.get("command") and (path or builtIn or cmdline.isCmdlet(wish["command"])):
			done = typed(task, bridge, wish["command"], tool, path, bool(wish.get("ready")))
			if not wish.get("ready") and (getattr(done, "data", None) or {}).get("exit") == 0:
				keep(task, bridge, wish["what"], [wish["command"]])
			return done
		use, suited = "", anytool.suited(wish["what"]) if not tool else None
		if suited is not None:
			# The words name no tool, and plain code knows the one that does this. Without it Goose works with what is here.
			path = tooltools.shelfFor(plugin).find(suited.commands[0], suited)
			if path is None and bridge.home.ready():
				path, told = tooltools.getAny(plugin, task, suited.commands[0], wish["what"], why=f"{suited.name} does what you asked for, and it is not on this computer.")
				task.emit(TALK, told)
			tool, use = (suited.commands[0], suited.what) if path else ("", "")
		if not bridge.home.ready():
			raise ToolError(cmdline.NEEDS_GOOSE)
		if tool.lower() == "adb" and path:
			adbServer(path)
			if cmdline.wantsPhone(wish["what"]):
				# Looked at before a model is loaded: without a phone nothing can come of it.
				trouble = cmdline.phoneTrouble(psrun.native(path, ["devices"], cancel=task.cancel, timeout=ADB_SECONDS).out)
				task.check()
				if trouble:
					raise ToolError(trouble)
		task.emit(TALK, cmdline.doing(wish["what"], bridge.modelName()))
		folder = place(bridge, task)
		done = bridge.handOver(task, folder, cmdline.brief(wish["what"], tool, path, goosebridge.shell(), builtIn, use), wish["what"], plain=True)
		data = getattr(done, "data", None) or {}
		if data.get("reason") == "end_turn" and data.get("ran"):
			keep(task, bridge, wish["what"], data["ran"])
		return done

	def explain(task, asked):
		wish, path, builtIn = known(task, str(asked or getattr(task, "request", "") or ""))
		what, tool = wish["what"], wish["tool"]
		role = goosebridge.bridgeFor(plugin).role(coding=False)
		if (plugin.runtime.entry(role) or {}).get("suggest") is False:
			raise ToolError("The model you use is too small to answer a question about commands reliably. Choose a larger one with NVDA+Alt+M, and ask again.")
		given = cmdline.helpFacts(tool, path, builtIn)
		model = llm.LLM(plugin.runtime, task)
		said = cmdline.unmarked(model.text(
			role, prompts.speaking(cmdline.HELP_TASK), f"The user asked: {what}" + (f"\nKnown on this computer: {given}" if given else "")
			+ f"\n{goose.SHELL_WORDS.get(goosebridge.shell(), '')}.", maxTokens=500, reasoning=llm.OFF, exact=True))
		if not said:
			raise ToolError("Your model gave no answer.")
		if not cmdline.explains(said):
			more = cmdline.unmarked(model.text(role, prompts.speaking(cmdline.HELP_MORE), f"The user asked: {what}\nThe command: {said}", maxTokens=300, reasoning=llm.OFF, exact=True))
			said += "\n" + (more if cmdline.explains(more) else cmdline.ONLY_COMMAND)
		last = " ".join(part for part in (cmdline.FROM_MODEL, cmdline.doIt(what)) if part)
		return Result("\n".join(part for part in (given if tool and not path and not builtIn else "", said, last) if part), {"asWritten": True})

	add(cmdline.DO, "do something on the command line of this computer with any command or tool, and say what came out",
		run, {"asked": asked}, changes=True, title="Working on the command line", tell=VERBATIM, readback=FILE,
		precheck=notChosen("it takes only the user's own words, which plain code reads; every command is judged by plain code before it runs"))
	add(cmdline.HELP, "answer a question about a command, a command-line tool or the terminal; nothing is run",
		explain, {"asked": asked}, looks=True, title="Answering about the command line", tell=VERBATIM)
