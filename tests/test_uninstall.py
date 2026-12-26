# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""What VisionClaw installed goes away again in one request and with one question (claw/uninstall.py; the owner, 2026-12-24: "visionclaw must be smart enough to
uninstall those libraries without multiple requests like that"): the two sets of wordings, what goes along and what stays, the question, and the whole way from the
words to the answer with stand-ins for pip, winget and the model. One part is real: a Python of the test's own, with small libraries the test makes, and pip
offline. Nothing on this computer is installed or removed.

  python tests/test_uninstall.py          everything but the real Python
  python tests/test_uninstall.py real     the real Python too, about 25 seconds"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import zipfile

import harness  # noqa: F401
from visionClaw.claw import chatdo, libraries, planner, toolpacks, uninstall as U

HERE = os.path.dirname(os.path.abspath(__file__))
FIRST = "write a program in Python with a window that tells me the next US public holidays, use the library holidays"
SECOND = "write a program that says the weather in my town, use the library requests"
THERE = [
	U.Item("holidays", asked=FIRST, version="0.111", when="2026-12-24", where="P"), U.Item("python-dateutil", also=("dateutil",), along=True, asked=FIRST, version="4.0.0", when="2026-12-24", where="P"),
	U.Item("tzdata", along=True, asked=FIRST, version="2026.6", when="2026-12-24", where="P"), U.Item("requests", asked=SECOND, where="P"), U.Item("certifi", along=True, asked=SECOND, where="P"),
	U.Item("idna", along=True, asked=SECOND, where="P"), U.Item("urllib3", along=True, asked=SECOND, where="P"), U.Item("fd", U.TOOL)]
NEEDS = {"holidays": ["python-dateutil"], "python-dateutil": ["tzdata"], "tzdata": [], "requests": ["certifi", "idna", "urllib3"], "certifi": [], "idna": [], "urllib3": [], "pip": []}


class Registry:
	"""Every tool is there."""

	tools = {}

	def has(self, names):
		return True

	def get(self, name):
		return None


def read(name):
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as f:
		return [(item["request"], item["what"]) for item in json.load(f)["wordings"]]


def words():
	U.setItems(THERE)
	for name in ("libraries-away", "libraries-away-held"):
		for text, what in read(name):
			meant = U.wish(text)
			got = "" if meant is None else "how" if meant.asks else sorted(meant.names) if meant.scope == U.NAMES else meant.scope
			assert got == (sorted(what) if isinstance(what, list) else what), (text, got, what)
			# The same in the Ask window and in the chat, and the request stays whole.
			if what and what != "how":
				assert planner.hint(text) == toolpacks.REMOVE_TOOL and planner.decided(text, Registry()) == toolpacks.REMOVE_TOOL and (planner.plainSplit(text) or [text]) == [text], (text, planner.hint(text), planner.plainSplit(text))
				way = chatdo.route(text, registry=Registry())
				assert way.kind == chatdo.DO and way.recipe == toolpacks.REMOVE_TOOL, (text, way)
			elif what == "how":
				assert planner.hint(text) == toolpacks.TOOLS_INFO, (text, planner.hint(text))
			else:
				assert planner.hint(text) != toolpacks.REMOVE_TOOL or toolpacks.wish(text).get("away") is None, text
	# One library asked for: "the library" is that one; two of them: it is asked which.
	U.setItems(THERE[:3])
	assert U.wish("remove the library").names == ("holidays",)
	U.setItems(THERE)
	assert U.wish("remove the library").scope == U.OPEN
	# Nothing installed: the words for libraries are still understood, a bare word is none.
	U.setItems([])
	assert U.wish("remove the libraries").scope == U.LIBRARIES and U.wish("remove holidays") is None and U.wish("remove the library") is None and not U.maybe("get rid of the dependencies you added")
	# Words that stay open go to the model, only where something is there and the words may mean it.
	U.setItems(THERE)
	for text in ("get rid of that date thing you installed for me", "remove the dependencies", "uninstall the stuff pip dragged in", "please delete what goose installed yesterday evening because I dislike it"):
		assert U.wish(text) is None and U.maybe(text) and planner._NEEDS[toolpacks.REMOVE_TOOL](text), text
	for text in ("delete my photos", "remove the add-on clock", "uninstall Zoom", "delete the last file you made", "how do I delete a file"):
		assert not U.maybe(text), text
	import oldersets
	older = oldersets.texts(leftOut=("libraries-away",))
	taken = [(text, name) for text, name in older.items() if U.wish(text) is not None]
	assert len(older) > 10000 and not taken, taken[:8]


def goes():
	names = lambda items: [item.name for item in items]  # noqa: E731
	libs = [item for item in THERE if item.kind == U.LIBRARY]
	one = lambda *wanted, needs=NEEDS: U.plan([item for item in libs if item.name in wanted], libs, needs)  # noqa: E731
	assert names(one("holidays").gone) == ["holidays", "python-dateutil", "tzdata"] and not one("holidays").stays and not one("holidays").breaks
	# What another library needs by now stays, and is said, with what it needs itself.
	made = one("holidays", needs=dict(NEEDS, pandas=["python-dateutil"]))
	assert names(made.gone) == ["holidays"] and [(item.name, users) for item, users in made.stays] == [("python-dateutil", ["pandas"])], (made.gone, made.stays)
	# One that came along, named alone: what needs it is said.
	assert [(user, item.name) for user, item in one("tzdata").breaks] == [("python-dateutil", "tzdata")]
	# Could not be read: only what was asked for.
	assert names(one("holidays", needs={}).gone) == ["holidays"]
	text = U.question(one("holidays"), [("Next US public holidays", ["holidays"], True)])
	assert text == (
		"Remove the Python library holidays 0.111, and python-dateutil 4.0.0 and tzdata 2026.6, which came along and are needed by nothing else? VisionClaw installed all of this on 2026-12-24, and what it did not install stays. "
		"Your program Next US public holidays uses holidays: its finished program has it inside and still runs. You can have everything installed again any time."), text
	text = U.question(one("holidays", "requests"), [("Weather", ["requests"], False)], [THERE[-1]])
	assert text.startswith("Remove the 2 Python libraries holidays 0.111 and requests, and python-dateutil 4.0.0, tzdata 2026.6, certifi, idna and urllib3, which came along and are needed by nothing else; and the tool fd?") and (
		"when you run it, VisionClaw asks whether to install it again" in text), text
	# What VisionClaw itself builds with: it says that it asks again when it needs it.
	text = U.question(U.plan([U.Item("pyinstaller", version="6.22.3", where="P")], [U.Item("pyinstaller", where="P"), U.Item("altgraph", along=True, where="P")], {"pyinstaller": ["altgraph"], "altgraph": []}))
	assert text.startswith("Remove the Python library pyinstaller 6.22.3, and altgraph, which came along") and "where it needs that again, it asks you again" in text and "where it needs that again" not in U.question(one("holidays")), text
	assert U.result(one("holidays").gone) == "Removed: holidays, python-dateutil and tzdata."
	# What a model chose is held to the list.
	system, user, schema = U.form("get rid of the date thing", THERE)
	assert f"1. holidays, a Python library, asked for with: {FIRST}\n" in user and "8. fd, a command-line tool" in user and "came along with another" in user and "2026" not in system
	assert U.chosen({"gone": [2, 2, 9, "x", 0]}, THERE) == [THERE[1]] and U.chosen({}, THERE) == [] and U.chosen(None, THERE) == []
	assert libraries.usedBy({"main.py": "import holidays\nfrom dateutil import parser\n"}, THERE) == ["holidays", "python-dateutil"] and libraries.usedBy({"main.py": "import wx\n"}, THERE) == []


def wholeWay():
	"""From the words to the answer, with the add-on's own tool."""
	import visionClaw
	sys.modules["config"] = types.SimpleNamespace(conf={"visionClaw": {}})
	visionClaw.taketools = sys.modules["visionClaw.taketools"] = types.SimpleNamespace(kitFor=lambda plugin: types.SimpleNamespace(infoText=lambda: "", ours=lambda ident: False))
	from visionClaw import librarytools, tooltools
	base = tempfile.mkdtemp(prefix="vc-uninstall-")
	try:
		python = os.path.join(base, "python.exe")
		open(python, "w").close()
		has, ran, asked, answers, model = dict(NEEDS), [], [], [], []

		def pip(path, arguments, **_more):
			ran.append(list(arguments))
			if arguments[0] == "-c":
				return types.SimpleNamespace(out=json.dumps(has), err="", exit=0)
			assert arguments[:5] == ["-m", "pip", "uninstall", "--disable-pip-version-check", "--yes"], arguments
			for name in arguments[5:]:
				has.pop(name, None)
			return types.SimpleNamespace(out="", err="", exit=0)

		def ask(question, choices):
			asked.append((question, choices))
			return answers.pop(0)
		entry = lambda item: {  # noqa: E731
			"id": libraries.PREFIX + item.name + "|" + python, "name": item.name, "version": item.version or "1.0", "route": "pip", "python": python, "when": "2026-12-24", "request": item.asked, "commands": [], "along": item.along, "state": "installed"}

		def fresh():
			has.clear()
			has.update(NEEDS)
			plugin.tools.data()["tools"][:] = [entry(item) for item in THERE if item.kind == U.LIBRARY]
			asked.clear()
			ran.clear()
		plugin = types.SimpleNamespace(dataDir=base, clawAsk=ask, board=None, runtime=types.SimpleNamespace(entry=lambda role: {"suggest": False}))
		tooltools.startUp(plugin)
		own = librarytools.Libraries(plugin, run=pip)
		own.programs = lambda items: [("Next US public holidays", ["holidays"], True)] if any(item.name == "holidays" for item in items) else []
		plugin.goose = types.SimpleNamespace(builder=types.SimpleNamespace(libraries=own))
		tools = {}
		tooltools.register(lambda name, about, fn, fields, **options: tools.update({name: fn}), plugin, lambda *a, **k: "", None, None, lambda question: ask(question, ["Yes", "No"]))
		say = lambda words: tools["remove_tool"](types.SimpleNamespace(request=words, cancel=None, check=lambda: None, emit=lambda *a: None), words)  # noqa: E731
		uninstalls = lambda: [run[5:] for run in ran if "uninstall" in run]  # noqa: E731
		# The owner's case: one request, one question, one run of pip, all three gone.
		fresh()
		answers[:] = [0]
		told = say("remove the library holidays")
		assert told == "Removed: holidays, python-dateutil and tzdata." and len(asked) == 1 and uninstalls() == [["holidays", "python-dateutil", "tzdata"]] and asked[0][1] == ["Yes, remove all of it", "No"], (told, asked, ran)
		assert "still runs" in asked[0][0] and [item.name for item in U.items()] == ["requests", "certifi", "idna", "urllib3"], U.items()
		# All the libraries; a no removes nothing.
		fresh()
		answers[:] = [1]
		assert say("delete the libraries") == "You said no, so nothing was removed." and not uninstalls() and len(U.items()) == 7
		answers[:] = [0]
		assert say("get rid of all the python packages you installed").startswith("Removed: holidays, python-dateutil, tzdata, requests") and len(uninstalls()) == 1 and not U.items()
		assert say("remove the libraries") == U.NOTHING and len(asked) == 2
		# One that came along, named alone: what needs it can go with it.
		fresh()
		answers[:] = [0]
		assert say("uninstall tzdata") == "Removed: tzdata, python-dateutil and holidays." or uninstalls() == [["tzdata", "python-dateutil", "holidays"]], uninstalls()
		assert asked[0][1] == ["Yes, and python-dateutil too", "Yes, only tzdata", "No"] and "python-dateutil needs tzdata and would no longer work." in asked[0][0], asked
		# One pip leaves there is said to be there still.
		fresh()
		answers[:] = [0]
		stubborn = lambda path, arguments, **more: types.SimpleNamespace(out=json.dumps(NEEDS), err="", exit=0)  # noqa: E731
		own.run = stubborn
		told = say("remove the library requests")
		assert told == "Still there, because they could not be removed: requests, certifi, idna and urllib3." and len(U.items()) == 7, told
		own.run = pip
		# The words name nothing on the list: a library of the user's own is left alone, and said so.
		assert "VisionClaw did not install a Python library called pandas" in say("remove the Python library pandas") and len(asked) == 1
		# Words that stay open: a model that is too small is not asked, the user chooses from the list; a larger one chooses, and the question names it.
		fresh()
		answers[:] = [1, 0]
		assert say("get rid of that weather thing you installed").startswith("Removed: requests") and asked[0][0] == "Which of what VisionClaw installed do you want to remove?" and asked[0][1] == ["holidays, a Python library", "requests, a Python library", "All of them", "None"], asked
		fresh()
		answers[:] = [0]
		plugin.runtime = types.SimpleNamespace(entry=lambda role: {})
		was, tooltools.llm.LLM = tooltools.llm.LLM, lambda runtime, task: types.SimpleNamespace(json=lambda role, system, user, schema, maxTokens=0: model.append(user) or {"gone": [1]})
		try:
			assert say("get rid of that date thing you installed").startswith("Removed: holidays, python-dateutil and tzdata") and len(asked) == 1 and "that date thing" in model[0]
			answers[:] = []
			tooltools.llm.LLM = lambda runtime, task: types.SimpleNamespace(json=lambda *a, **k: {"gone": []})
			assert say("get rid of that garden thing you installed") == U.NONE_MEANT and len(asked) == 1
		finally:
			tooltools.llm.LLM = was
		# How it is done, asked: the words for it, and nothing is removed.
		fresh()
		told = tools["tools_info"](types.SimpleNamespace(request="can I delete the libraries? if so, how?", cancel=None), "can I delete the libraries? if so, how?")
		assert "To remove all of them, say: remove the libraries." in told and "say: remove the library holidays." in told and not uninstalls() and not asked, told
	finally:
		U.setSource(None)
		shutil.rmtree(base, ignore_errors=True)


def _wheel(folder, name, needs=()):
	"""A small library as a finished package, so that pip has something real to install without the internet."""
	module, info = name.replace("-", "_"), f"{name.replace('-', '_')}-1.0.dist-info"
	path = os.path.join(folder, f"{module}-1.0-py3-none-any.whl")
	with zipfile.ZipFile(path, "w") as z:
		z.writestr(f"{module}/__init__.py", "DAY = 'Christmas Day'\n")
		z.writestr(f"{info}/METADATA", f"Metadata-Version: 2.1\nName: {name}\nVersion: 1.0\n" + "".join(f"Requires-Dist: {one}\n" for one in needs))
		z.writestr(f"{info}/WHEEL", "Wheel-Version: 1.0\nGenerator: test\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
		z.writestr(f"{info}/RECORD", f"{module}/__init__.py,,\n{info}/METADATA,,\n{info}/WHEEL,,\n{info}/RECORD,,\n")
	return path


def real():
	"""A Python of its own, three real libraries, the real pip: what needs what is read from it, one run takes all of them out, and what was there before stays."""
	from visionClaw import librarytools, psrun
	base = tempfile.mkdtemp(prefix="vc-uninstall-real-")
	try:
		subprocess.run([sys.executable, "-m", "venv", os.path.join(base, "own")], check=True, capture_output=True)
		python = os.path.join(base, "own", "Scripts", "python.exe")
		wheels = os.path.join(base, "wheels")
		os.makedirs(wheels)
		_wheel(wheels, "vc-days", ["vc-dates>=1", "vc-extra; extra == 'more'"])
		_wheel(wheels, "vc-dates", ["vc-zones"])
		_wheel(wheels, "vc-zones")
		_wheel(wheels, "vc-before", [])
		pip = lambda *arguments: subprocess.run([python, "-m", "pip", *arguments], check=True, capture_output=True, text=True).stdout  # noqa: E731
		pip("install", "--disable-pip-version-check", "--no-index", "--find-links", wheels, "vc-days", "vc-before")
		plugin = types.SimpleNamespace(dataDir=base, clawAsk=None, board=None, tools=toolpacks.Tools(os.path.join(base, "tools"), run=None))
		own = librarytools.Libraries(plugin, run=lambda path, arguments, **options: psrun.native(path, arguments, **options))
		for name, along in (("vc-days", False), ("vc-dates", True), ("vc-zones", True)):
			plugin.tools.data()["tools"].append({"id": libraries.PREFIX + name + "|" + python, "name": name, "version": "1.0", "python": python, "when": "today", "request": "", "commands": [], "along": along, "state": "installed"})
		U.setSource(lambda: U.read(plugin.tools.data()["tools"], libraries.PREFIX))
		needs = own.needs(python)
		assert needs["vc-days"] == ["vc-dates"] and needs["vc-dates"] == ["vc-zones"], needs
		made = own.plan([item for item in U.items() if item.name == "vc-days"])
		assert [item.name for item in made.gone] == ["vc-days", "vc-dates", "vc-zones"], made.gone
		gone, left = own.uninstall(made.gone)
		there = pip("list", "--disable-pip-version-check")
		assert len(gone) == 3 and not left and not U.items() and "vc-before" in there and "vc-d" not in there and "vc-z" not in there, (gone, left, there)
	finally:
		U.setSource(None)
		shutil.rmtree(base, ignore_errors=True)


for part in (words, goes, wholeWay) + ((real,) if "real" in sys.argv[1:] else ()):
	part()
	print(f"{part.__name__}: OK")
print("OK")
