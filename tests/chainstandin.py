# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Stand-ins for the tests of skill chains (tests/test_skillchain.py, tests/test_chain_run.py): tools that write down
what would have happened and change nothing on the computer, and a model that answers from a script.

Every tool a built-in chain needs is here under its real name, so that the ten chains of claw/chains can be made
ready and run from start to end. state: what the stand-ins keep and what a test sets: the settings, the open
windows, what was typed, what PowerShell was asked, whether grep is here; state["answers"] are the user's answers to
the tools' own questions, in order (True for yes); state["asked"] collects those questions."""
import json
import re

import harness  # noqa: F401
from visionClaw.claw import computer, orchestrator, planner, skillchain, skills, tools
from visionClaw.claw import task as taskModule

V = tools.VERBATIM
WINDOWS = [
	{"hwnd": 1, "title": "Inbox - Mail", "app": "mail", "front": True, "minimized": False},
	{"hwnd": 2, "title": "Settings", "app": "ApplicationFrameHost", "front": False, "minimized": False},
]


def text(description, **extra):
	return dict({"type": "string", "description": description}, **extra)


def makeRegistry(state):
	"""The stand-in tools. Nothing here touches the computer."""
	reg = tools.Registry()
	state.setdefault("settings", {"speech.rate": 50, "keyboard.speakTypedCharacters": "on"})
	state.setdefault("windows", [dict(window) for window in WINDOWS])
	state.setdefault("asked", [])
	state.setdefault("answers", [])
	state.setdefault("ran", [])
	asked = {"asked": text("what the user asked for, in their own words", auto=True)}

	def add(name, description, fn, fields=None, **kind):
		def run(task, **form):
			state["ran"].append(name)
			return fn(task, **form)
		reg.add(tools.Tool(name, description, run, fields if fields is not None else dict(asked), **kind))

	def confirm(question):
		"""A tool's own question before it changes something. Yes unless the test says otherwise."""
		state["asked"].append(question)
		return state["answers"].pop(0) if state["answers"] else True

	def settingOf(words):
		low = words.lower()
		return "keyboard.speakTypedCharacters" if re.search(r"echo|typing|typed", low) else "speech.rate"

	def findSetting(task, words):
		state.setdefault("found", []).append(words)
		key = settingOf(words)
		label = "keyboard: speak typed characters" if key.startswith("keyboard") else "speech: rate"
		allowed = "on or off" if key.startswith("keyboard") else "a number from 0 to 100"
		return f"{key}: {label}. Now: {state['settings'][key]}. Allowed: {allowed}."

	add("find_setting", "find an NVDA setting by words", findSetting, {"words": text("keywords", auto=True)}, looks=True,
		title="Finding the setting")

	def setSetting(task, setting, value, asked):
		key = settingOf(asked)
		old = state["settings"][key]
		number = re.search(r"\b(\d{1,3})\b", asked)
		new = ("off" if re.search(r"\boff\b|stop", asked.lower()) else "on") if key.startswith("keyboard") else (
			int(number.group(1)) if number else (old + 10 if re.search(r"faster|up", asked.lower()) else old - 10))
		if not confirm(f"Change {key} from {old} to {new}? You asked: {asked}"):
			return "You said no, so nothing was changed."
		if not state.get("stuck"):
			state["settings"][key] = new
		return f"{key} was {old} and is now {new}."

	add("set_setting", "change an NVDA setting", setSetting, {
		"setting": text("the id from find_setting", auto=settingOf), "value": text("the new value", auto=lambda part: "x"),
		"asked": text("what the user asked for", auto=True)}, changes=True, before="find_setting", title="Changing the setting")
	add("look_up", "ask NVDA, the program, the window and Windows about a question",
		lambda task, question: "From NVDA: title: Reports the title of the window. Keys: NVDA+t.",
		{"question": text("the question", auto=True)}, looks=True, title="Asking NVDA, the program, the window and Windows")
	add("find_command", "find an NVDA command by words", lambda task, words: "dateTime: Reports the time. Keys: NVDA+f12.",
		{"words": text("keywords", auto=True)}, looks=True, title="Finding the command")
	add("run_command", "run an NVDA command", lambda task, command, asked: "The time is 10:15.",
		{"command": text("the command", auto=lambda part: "dateTime"), "asked": text("asked", auto=True)},
		before="find_command", title="Running the command", tell=V)

	def findThing(task, words):
		name = computer.wanted(words) or words
		if state.get("unknown") and state["unknown"] in name.lower():
			raise tools.ToolError(f"Nothing called {name} was found on this computer.")
		task.thing = name
		return f"Found 1: {name}, a program."

	add("find_thing", "find what the user wants opened by its name", findThing, {"words": text("the name", auto=True)},
		looks=True, title="Finding what to open")

	def openThing(task, thing, asked):
		name = getattr(task, "thing", "it")
		state.setdefault("opened", []).append(name)
		if not state.get("opens nothing"):
			for window in state["windows"]:
				window["front"] = False
			state["windows"].append({"hwnd": 9, "title": f"Untitled - {name.title()}", "app": name.lower(), "front": True, "minimized": False})
		return f"Opened {name.title()}."

	add("open_thing", "open one thing found by find_thing", openThing,
		{"thing": text("the id", auto=lambda part: "1"), "asked": text("asked", auto=True)}, changes=True, before="find_thing",
		title="Opening it", tell=V)

	def listWindows(task, about):
		return computer.windowsText(state["windows"])

	add("list_windows", "list the windows that are open", listWindows, {"about": text("what the user asked for", auto=True)},
		looks=True, title="Listing the open windows")

	def windowAction(task, window, action, asked):
		meant = computer.windowsMeant(asked, state["windows"])
		if not meant:
			raise tools.ToolError("No window of that name is open.")
		if not state.get("closes nothing"):
			state["windows"].remove(meant[0])
		return f"Closed the window {meant[0]['title']}."

	add("window_action", "switch to, close, minimize, maximize or restore a window", windowAction, {
		"window": text("the window", auto=lambda part: "1"),
		"action": text("what", enum=computer.WINDOW_ACTIONS, auto=computer.windowActionOf),
		"asked": text("asked", auto=True)}, changes=True, before="list_windows", title="Working the window", tell=V)
	add("focus_info", "say where the user is",
		lambda task, asked: next((f"You are in the window {w['title']}." for w in state["windows"] if w.get("front")), "You are on the desktop."),
		looks=True, title="Finding out where you are", tell=V)
	add("recycle_bin", "say what the Recycle Bin holds", lambda task, asked: "The Recycle Bin holds 12 items, 5 MB in all.",
		looks=True, title="Checking the Recycle Bin", tell=V)
	add("read_place", "say what is in a part of Windows", lambda task, asked: "The system tray has 3 icons: Volume, Network, Dropbox.",
		looks=True, title="Reading a part of Windows", tell=V)
	add("version_info", "say which version is installed", lambda task, asked: "NVDA is version 2026.3.1.", looks=True,
		title="Reading the version", tell=V)

	def typeText(task, text):
		state.setdefault("typed", []).append(text)
		return f"Typed: {text}"

	add("type_text", "type text into the program", typeText, {"text": text("the text", auto=True)}, changes=True,
		title="Typing", tell=V)
	add("press_keys", "press keys in the program", lambda task, keys: state.setdefault("pressed", []).append(keys) or f"Pressed {keys}.",
		{"keys": text("the keys", auto=True)}, changes=True, title="Pressing keys", tell=V)

	def psLook(task, asked):
		state.setdefault("ps", []).append(asked)
		low = asked.lower()
		if state.get("ps fails") and state["ps fails"] in low:
			raise tools.ToolError(state.get("ps error", "The file is used by another program."))
		if "first lines" in low:
			name = re.search(r"of (\S+)\s*$", asked)
			return f"The first 3 lines of {name.group(1) if name else 'the file'}:\nBudget for March\nThe dentist is on Friday.\nEnd"
		if "on this computer" in low:
			return ("grep is on this computer, in Microsoft Coreutils." if state.get("grep")
				else "grep is not on this computer. The closest that is here is Select-String, which finds lines in files.")
		if re.search(r"\buse grep\b", low):
			return ("grep found 1 line:\n4:Ana goes to the dentist on Friday." if state.get("grep") else
				"grep is not on this computer, so VisionClaw's own search did it. 1 line:\nminutes.txt, line 4: Ana goes to the dentist on Friday.")
		if "how big" in low:
			return "The folder Downloads takes 120 MB in 14 files."
		if "largest" in low or "biggest" in low or "newest" in low:
			return state.get("largest", "The 2 largest files:\n1. setup.exe, 80 MB, in Downloads\n2. movie.mp4, 30 MB, in Downloads")
		if "duplicate" in low:
			return state.get("duplicates", "2 files are the same:\n1. a.txt, 1 KB, in Downloads\n2. a-copy.txt, 1 KB, in Downloads")
		if "memory" in low:
			return "This program uses 180 MB of memory."
		if "count" in low or "how many" in low:
			return "There are 14 files in Documents."
		if state.get("nothing found"):
			return "No line in those files has it."
		return state.get("search", "Found 2 lines:\nplan.txt, line 3: The dentist is on Friday.\nold.txt, line 9: dentist again")

	add("ps_look", "find something out with a command", psLook, looks=True, title="Finding it out with a command", tell=V)

	def psDo(task, asked):
		state.setdefault("ps", []).append(asked)
		if not confirm(f"Run a command that changes something? You asked: {asked}"):
			return "You said no, so the script was not run and nothing was changed."
		return "What changed: It made the folder Taxes in Documents. To put it back, say: undo that."

	add("ps_do", "do something with a command, after asking", psDo, changes=True, title="Getting a command ready", tell=V)
	add("find_files", "look through the user's folders", lambda task, asked: "2 files have it in their name:\n1. plan.txt, in Documents\n2. old.txt, in Documents",
		looks=True, title="Looking through your folders", tell=V)

	def changeFile(task, asked):
		job = computer.fileTask(asked)
		if not confirm(f"Change a file? You asked: {asked}"):
			return "You said no, so nothing was changed."
		state.setdefault("files", []).append(asked)
		return f"Done: {asked}."

	add("change_file", "make, rename, move, copy or recycle a file or folder", changeFile, changes=True, title="Working on your file", tell=V)

	def getTool(task, asked):
		if not confirm(f"Download Microsoft Coreutils, which has grep? You asked: {asked}"):
			return "You said no, so nothing was downloaded and nothing was changed."
		state["grep"] = True
		return "Microsoft Coreutils for Windows was installed. It takes 8.9 MB. To remove it, say: remove coreutils."

	add("get_tool", "download a command-line tool, after asking", getTool, changes=True, title="Getting ready to ask about a download", tell=V)
	add("tools_info", "say which tools VisionClaw downloaded",
		lambda task, asked: ("VisionClaw installed Microsoft Coreutils for Windows, 8.9 MB. To remove it, say: remove coreutils."
			if state.get("grep") else "VisionClaw has not downloaded or installed any tool on this computer."),
		looks=True, title="Looking at the tools VisionClaw downloaded", tell=V)
	add("nvda_log", "read NVDA's own log", lambda task, asked: state.get("log", "NVDA's log has 1 error in the last 10 minutes, from the add-on Clock: KeyError 'time'."),
		looks=True, title="Reading NVDA's log", tell=V)
	add("about_focus", "say what the control the user is on is", lambda task, asked: "You are on the button Send, in the window Inbox - Mail.",
		looks=True, title="Looking at the control you are on", tell=V)
	add("nvda_info", "say what NVDA has and uses", lambda task, asked: "3 add-ons are running: Clock, VisionClaw, NVDA Coach.",
		looks=True, title="Looking at NVDA", tell=V)
	add("learn_program", "learn this window of the program", lambda task, asked: "Learned the window Main of Space Trader: 3 fixes planned for 2 windows.",
		looks=True, title="Learning this window", tell=V)
	add("learn_layout", "learn how this window is laid out", lambda task, asked: (
		"This is the window Main of the program spacetrader. Deep look: 9 things NVDA knows in 3 parts. At the top: a menu bar. "
		"In the centre: the list Cargo. At the bottom: 2 buttons: Buy and Sell."),
		looks=True, title="Learning how this window is laid out", tell=V)

	def fixProgram(task, asked):
		if not confirm("Make 3 fixes for Space Trader as one add-on?"):
			return "You said no, so nothing was changed."
		state["fixed"] = True
		return "Made 3 fixes for Space Trader. They work in both of its windows."

	add("fix_program", "make the planned fixes", fixProgram, changes=True, before="learn_program", title="Making the fixes", tell=V)

	def createAddon(task, asked):
		if not confirm(f"Turn on the add-on? You asked: {asked}"):
			return "You said no, so nothing was changed."
		state.setdefault("addons", []).append(asked)
		return "Made the add-on Say the time. It says the time when you press NVDA+shift+t. It is turned on."

	add("create_addon", "write an add-on", createAddon, changes=True, title="Writing the add-on", tell=V)
	add("list_helpers", "list what VisionClaw has made",
		lambda task, asked: ("VisionClaw has made 1 thing:\n1. Say the time, an add-on, turned on." if state.get("addons") or state.get("made")
			else "VisionClaw has not made anything yet."), looks=True, title="Looking at what VisionClaw made", tell=V)

	def repairAddon(task, addon, problem, asked):
		state["repair"] = (addon, problem)
		if not confirm(f"Turn on the corrected add-on {addon}?"):
			return "You said no, so nothing was changed."
		return "Corrected the add-on Say the time: the method that says the time now reads the time first."

	add("repair_addon", "debug and correct an add-on", repairAddon, {
		"addon": text("the add-on, from list_helpers"), "problem": text("what is wrong, in words", maxLength=200),
		"asked": text("asked", auto=True)}, changes=True, before="list_helpers", title="Correcting the add-on", tell=V)
	add("own_errors", "read VisionClaw's own log", lambda task, asked: "VisionClaw's log has 1 error: a KeyError in the tool that reads the time.",
		looks=True, title="Reading VisionClaw's own log", tell=V)

	def fixSelf(task, asked):
		if not confirm("Put the corrected function in place?"):
			return "You said no, so nothing was changed."
		state["own fix"] = True
		return "Corrected the function that reads the time. A model wrote the correction, and it may be wrong."

	add("fix_self", "correct a bug in VisionClaw's own code", fixSelf, changes=True, title="Correcting VisionClaw's own code", tell=V)
	add("own_fixes", "list VisionClaw's corrections of its own code", lambda task, asked: "1 correction is in place: the function that reads the time.",
		looks=True, title="Listing the corrections", tell=V)
	add(tools.ANSWER, "tell the user the result", lambda task: "", {})
	return reg


class Scripted:
	"""A model that answers from a script. choices: {part: recipe} for the model that chooses; a part that is not
	there gets what the words point to. slots: the values it writes when asked for a slot, in order. forms: {field:
	value} for fields a form leaves to it. calls: every question it was put, as (system, user)."""

	def __init__(self, choices=None, slots=(), forms=None, small=False, one=False, parts=None):
		self.choices, self.slots, self.forms = dict(choices or {}), list(slots), dict(forms or {})
		# What it answers when asked to split a request; a test that expects plain code to split gives none.
		self.parts = parts
		self.small, self.one = small, one
		self.calls = []
		self.memory = {"vision": True, "coder": False}

	def hasModel(self, role):
		return True

	def entry(self, role):
		return {"thinking": False, "suggest": False} if self.small else {"thinking": False}

	def oneModel(self):
		return self.one

	def loaded(self, role):
		return self.memory.get(role, True)

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		if cancel is not None and cancel.is_set():
			return None
		system, user = messages[0]["content"], messages[1]["content"]
		self.calls.append((system, user))
		schema = (((options or {}).get("response_format") or {}).get("json_schema") or {}).get("schema", {}).get("properties")
		if schema is None:
			return "Here is what was found."
		if "parts" in schema:
			if self.parts is None:
				raise AssertionError("the model was asked to split: " + user)
			return json.dumps({"parts": self.parts})
		if "choice" in schema:
			part = re.search(r'The user asked: "(.*?)"\n', user).group(1)
			wanted = self.choices.get(part) or planner.hint(part)
			offered = schema["choice"]["enum"]
			return json.dumps({"choice": wanted if wanted in offered else offered[0]})
		if system == skillchain.SLOT_SYSTEM:
			return json.dumps({"value": self.slots.pop(0) if self.slots else ""})
		return json.dumps({name: self.forms.get(name, (spec.get("enum") or ["x"])[0]) for name, spec in schema.items()})


class Run:
	"""One request carried out with the stand-ins. answers: the user's answers to VisionClaw's own questions, in
	order, as the index chosen (0 where the list is used up); toolAnswers: the answers to the stand-in tools' own
	questions (True for yes); state: what the stand-in tools start with."""

	def __init__(self, request=None, answers=(), model=None, chainsFolder=None, skillsFolder=None, here=None, ask="long",
			toolAnswers=None, **state):
		self.state = dict(state)
		# The user's answers to the stand-in tools' own questions, in order (True for yes); yes where there are none.
		if toolAnswers is not None:
			self.state["answers"] = list(toolAnswers)
		self.questions = []
		self.answers = list(answers)
		self.model = model or Scripted()
		self.registry = makeRegistry(self.state)
		self.orch = orchestrator.Orchestrator(self.model, self.registry, self._ask, lambda: "Program: notepad. Window title: Notes.", None)
		recipes = set(planner.available(self.registry))
		self.skills = skills.Skills(skillsFolder, recipes=recipes) if skillsFolder else skills.Skills(_EMPTY, recipes=recipes)
		self.orch.skills = self.skills
		self.chains = skillchain.Chains(chainsFolder or _EMPTY, recipes=recipes, registry=self.registry, skills=self.skills)
		self.orch.chains = self.chains
		self.orch.chainAsk = lambda: ask
		self.orch.program = lambda: self.state.get("program", "notepad")
		if here is not None:
			self.orch.here = lambda facts: here() if callable(here) else here
		self.task = None
		if request is not None:
			self.run(request)

	def _ask(self, question, choices):
		self.questions.append((question, list(choices)))
		answer = self.answers.pop(0) if self.answers else 0
		if callable(answer):
			answer = answer(self, question, choices)
		return answer

	def run(self, request):
		self.task = self.orch.run(taskModule.Task(request))
		return self.task

	def statuses(self):
		return [(step.tool, step.status) for step in self.task.steps]

	def said(self, words, kind=None):
		return any(words in logged for _t, k, logged in self.task.log if kind in (None, k))

	def steps(self):
		"""The steps the user heard counted: every STEP event."""
		return [logged for _t, kind, logged in self.task.log if kind == taskModule.STEP]


import os  # noqa: E402
import tempfile  # noqa: E402

_EMPTY = tempfile.mkdtemp(prefix="vc-chains-empty-")


def folder(files):
	"""A temporary folder of chains or skills: {folder name: the text of its CHAIN.md or SKILL.md}; kind by the text."""
	root = tempfile.mkdtemp(prefix="vc-chains-")
	for name, body in files.items():
		os.makedirs(os.path.join(root, name))
		kind = "CHAIN.md" if "\nlinks:" in body else "SKILL.md"
		with open(os.path.join(root, name, kind), "w", encoding="utf-8") as f:
			f.write(body)
	return root
