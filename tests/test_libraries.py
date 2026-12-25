# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The libraries a Python program needs (claw/libraries.py, librarytools.py): what a program imports, what pip's report says, the one question, and the whole way with a
stand-in for pip: asked once, installed exactly as asked, looked for again, listed, removed. pip never runs and nothing goes online; the one thing that really runs is
this computer's Python saying which of two made-up modules it has."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness  # noqa: E402
from visionClaw.claw import accessible, languages, libraries, planner, toolpacks, uninstall  # noqa: E402

base = tempfile.mkdtemp(prefix="vc-libraries-")


def reading():
	texts = {
		"main.py": "import os, sys\nimport requests\nfrom PIL import Image\nimport helper\nfrom . import sibling\nfrom .pkg import thing\ntry:\n\timport numpy\nexcept ImportError:\n\tnumpy = None\n"
			"try:\n\timport yaml\nexcept (ValueError, ModuleNotFoundError):\n\tyaml = None\ntry:\n\timport pygame\nexcept KeyError:\n\tpass\ndef f():\n\timport wx.adv\n",
		"helper.py": "import serial\nimport main\n", "broken.py": "def (:\n"}
	found = libraries.imported(texts)
	assert found == {"os", "sys", "requests", "PIL", "pygame", "wx", "serial"}, found
	# A stand-in for a library, which a model made in a folder of its own to try the program, is not the library; a file beside the one that imports it, a package, and a folder the program names itself are the project's own.
	program = "import datetime\nimport holidays\nimport wx\n"
	assert libraries.imported({"us_holidays.py": program, "stubtest\\holidays.py": "import datetime\n"}) == {"datetime", "holidays", "wx"}
	assert libraries.imported({"holidays.py": "x = 1\n", "main.py": program}) == {"datetime", "wx"} == libraries.imported({"src/holidays.py": "x = 1\n", "src/main.py": program})
	assert libraries.imported({"main.py": "import sys\nsys.path.insert(0, 'lib')\n" + program, "lib/holidays.py": ""}) == {"sys", "datetime", "wx"}
	assert "holidays" in libraries.imported({"main.py": program, "stubtest/holidays.py": "", "stubtest/try.py": "import sys\nsys.path.insert(0, '..')\nimport main\n"})
	assert libraries.imported({"main.py": "import game.rules\nfrom game import board\n", "game/rules.py": "import board\nimport main\n", "game/board.py": ""}) == set()
	assert libraries.projectOf("PIL") == "pillow" and libraries.projectOf("wx") == "wxPython" and libraries.projectOf("requests") == "requests" and libraries.projectOf("yaml") == "PyYAML"
	assert libraries.missing(json.dumps({"os": True, "requests": False, "PIL": False, "wx": True})) == ["PIL", "requests"] and libraries.missing("no json") == [] and libraries.missing("") == []
	assert libraries.valid("scikit-learn") and not libraries.valid("--index-url=http://x") and not libraries.valid("a b") and not libraries.valid("")
	# The probe really asks a Python, and imports nothing.
	import subprocess
	out = subprocess.run([sys.executable, "-c", libraries.PROBE, "os", "json", "surely_not_a_module_xyz"], capture_output=True, text=True).stdout
	assert libraries.missing(out) == ["surely_not_a_module_xyz"], out
	args = libraries.dryArgs(["requests", "pillow"])
	assert args[:3] == ["-m", "pip", "install"] and "--dry-run" in args and args[args.index("--only-binary") + 1] == ":all:" and args[-2:] == ["requests", "pillow"] and "--report" in args


def item(name, version, asked=True, url=None, sha="a" * 64, **more):
	return {"requested": asked, "download_info": {"url": url or f"https://files.pythonhosted.org/packages/ab/cd/{name}-{version}-py3-none-any.whl", "archive_info": {"hashes": {"sha256": sha} if sha else {}}},
		"metadata": dict({"name": name, "version": version, "summary": f"The {name} library.", "author": "Some One", "license_expression": "MIT"}, **more)}


REPORT = "WARNING: something pip says first\n" + json.dumps({"version": "1", "install": [
	item("urllib3", "2.9.0", asked=False), item("requests", "2.40.1", summary="Python HTTP for Humans.", author="", author_email="Kenneth Reitz <me@example.org>", license_expression="", classifier=["License :: OSI Approved :: Apache Software License"]),
	item("pillow", "13.0.0", summary="Python Imaging <b>Library</b> (fork)", license_expression="MIT-CMU"), item("certifi", "2026.11.1", asked=False)]})


def report():
	found = libraries.readReport(REPORT)
	assert [one["name"] for one in found] == ["pillow", "requests", "certifi", "urllib3"] and [one["asked"] for one in found] == [True, True, False, False]
	assert found[1]["by"] == "Kenneth Reitz" and found[1]["licence"] == "Apache Software License" and found[0]["summary"] == "Python Imaging b Library /b (fork).", found[:2]
	# A long summary is said in whole sentences, and one long sentence whole: nothing the user hears ends in the middle.
	for summary, heard in (("Reads files. " + "It does more than that and more. " * 9, "Reads files. "), ("Reads " + "one thing and " * 20 + "another", "Reads " + "one thing and " * 20 + "another.")):
		told = libraries.readReport(json.dumps({"install": [item("requests", "2.40.1", summary=summary)]}))[0]["summary"]
		assert told.startswith(heard) and "..." not in told and told.endswith("."), told
	for bad in (item("x", "1", url="https://evil.example/x-1-py3-none-any.whl"), item("x", "1", sha=""), item("x", "1", url="http://files.pythonhosted.org/x.whl"), item("bad name", "1")):
		try:
			libraries.readReport(json.dumps({"install": [bad]}))
			raise AssertionError("taken")
		except ValueError:
			pass
	question = libraries.question("C:\\Python", found, {"PIL": "pillow", "requests": "requests"})
	for part in ("This program needs libraries for Python that are not on this computer. Install them now? These are:", "pillow (the program imports PIL), version 13.0.0, by Some One, licence MIT-CMU: Python Imaging",
			"requests, version 2.40.1, by Kenneth Reitz, licence Apache Software License: Python HTTP for Humans.", "With them come what they need: certifi 2026.11.1, urllib3 2.9.0.",
			"from pypi.org as ready-made packages", "Nothing of them is built or run while they are installed.", "Nobody at VisionClaw has checked these libraries", "They go into the Python at C:\\Python.",
			"To remove one later with everything that came along, say: remove the library pillow."):
		assert part in question, (part, question)
	one = libraries.readReport(json.dumps({"install": [item("wxPython", "4.3.0", summary="Cross platform GUI toolkit for Python, Phoenix version")]}))
	question = libraries.question("C:\\Python", one, {"wx": "wxPython"}, why="A window that a screen reader can read needs wxPython.")
	assert question.startswith("A window that a screen reader can read needs wxPython. Install it now? It is: wxPython (the program imports wx), version 4.3.0") and libraries.choices(one) == ["Yes, install it", "No"], question
	# The library a screen reader reads the window through is said to be that; another library is not.
	assert "Phoenix version. A screen reader reads the program's window through it." in question and "screen reader reads" not in libraries.question("C:\\Python", found, {"PIL": "pillow", "requests": "requests"})
	args = libraries.installArgs(found)
	assert "--no-deps" in args and args[-4:] == ["pillow==13.0.0", "requests==2.40.1", "certifi==2026.11.1", "urllib3==2.9.0"] and "--dry-run" not in args and args[args.index("--only-binary") + 1] == ":all:"
	assert "pypi.org has no library called reqeusts" in libraries.lookFailed("ERROR: No matching distribution found for reqeusts", ["reqeusts"]) and "could not be reached" in libraries.lookFailed("Connection timed out", ["x"])
	assert "never use tkinter" in libraries.lacking(["wx"]) and "tkinter" not in libraries.lacking(["requests"]) and libraries.lacking(["a", "b"]).startswith("The program imports a and b, which are not on this computer and were not installed")
	# What Goose's model is told now: it imports what the program needs and installs nothing itself; a window is written with wxPython also where that is not here yet.
	kit = languages.kit(languages.PYTHON, "Python", look=lambda program: "C:\\Python\\python.exe") if "look" in languages.kit.__code__.co_varnames else None
	assert "import wx as usual" in accessible._NO_WX and "Never use tkinter" in accessible._NO_WX and "never install anything yourself" in languages._PYTHON_ALWAYS
	assert kit is None or "VisionClaw sees it, asks the person, and installs it" in kit.says


class Pip:
	"""A Python with pip, of the test's own: what is installed, what was run."""

	def __init__(self):
		self.has, self.ran, self.report, self.fails, self.others = {"os", "sys", "json"}, [], REPORT, False, {}

	def __call__(self, path, arguments, cancel=None, timeout=None, cwd=None, **more):
		self.ran.append(list(arguments))
		done = lambda out="", err="", code=0: types.SimpleNamespace(out=out, err=err, exit=code)  # noqa: E731
		if arguments[0] == "-c" and arguments[1] == uninstall.NEEDS:
			needs = {"pillow": [], "requests": ["certifi", "urllib3"], "certifi": [], "urllib3": [], "pip": [], **self.others}
			return done(json.dumps({name: needs[name] for name in needs if name in self.others or name == "pip" or {"pillow": "PIL"}.get(name, name) in self.has}))
		if arguments[0] == "-c":
			return done(json.dumps({name: name in self.has for name in arguments[2:]}))
		if "--dry-run" in arguments:
			return done(self.report) if self.report else done(err="ERROR: No matching distribution found for " + arguments[-1], code=1)
		if arguments[:3] == ["-m", "pip", "install"]:
			if self.fails:
				return done(err="ERROR: Could not install packages due to an OSError", code=1)
			self.has |= {"requests", "PIL", "certifi", "urllib3"}
			return done("Successfully installed")
		if arguments[:3] == ["-m", "pip", "uninstall"]:
			self.has -= {{"pillow": "PIL"}.get(name, name) for name in arguments[3:]}
			return done("Successfully uninstalled")
		raise AssertionError(arguments)


def wholeWay():
	from visionClaw import librarytools
	pip, asked, answers, said, changed = Pip(), [], [], [], []

	def ask(question, choices):
		asked.append((question, list(choices)))
		return answers.pop(0)
	plugin = types.SimpleNamespace(clawAsk=ask, dataDir=os.path.join(base, "data"), tools=toolpacks.Tools(os.path.join(base, "data", "tools"), run=None))
	own = librarytools.Libraries(plugin, run=pip, onInstalled=lambda: changed.append(1))
	python = os.path.join(base, "Python", "python.exe")
	os.makedirs(os.path.dirname(python))
	open(python, "w").close()
	# Everything is here: nothing is asked, and pip is not run.
	assert own.need(python, ["os", "json", "input()"], say=said.append) == "" and not asked and all(run[0] == "-c" for run in pip.ran)
	# Two are missing: one question; a no installs nothing, is said, and is not asked again for the same program; the model is told to do without.
	answers[:] = [1]
	told = own.need(python, ["os", "requests", "PIL"], say=said.append)
	assert told == libraries.lacking(["PIL", "requests"]) and len(asked) == 1 and asked[0][1] == ["Yes, install them", "No"] and said[-1] == libraries.SAID_NO and not any("--no-deps" in run for run in pip.ran), (told, said)
	assert said[0] == libraries.LOOKING and "pillow (the program imports PIL)" in asked[0][0]
	count = len(pip.ran)
	assert own.need(python, ["requests", "PIL"], say=said.append) == told and len(asked) == 1 and len(pip.ran) == count + 1, "asked once only"
	# Asked for by the user again: the question comes again; a yes installs exactly what the question named, and the Python is asked again before it is said to be here.
	answers[:] = [0]
	told = own.need(python, ["requests", "PIL"], say=said.append, asked=True, request="compile my Weather program")
	install = next(run for run in pip.ran if "--no-deps" in run)
	assert told == "" and install[-4:] == ["pillow==13.0.0", "requests==2.40.1", "certifi==2026.11.1", "urllib3==2.9.0"] and changed == [1], (told, install)
	assert said[-1].startswith("VisionClaw installed pillow 13.0.0 and requests 2.40.1, and 2 more that came along, into the Python at " + os.path.dirname(python)), said[-1]
	shelf = libraries.Shelf(plugin.tools)
	assert sorted(entry["name"] for entry in shelf.ours()) == ["certifi", "pillow", "requests", "urllib3"] and shelf.oursOf("PIL")["name"] == "pillow" and shelf.oursOf("requests")["request"] == "compile my Weather program"
	assert "pillow 13.0.0" in shelf.infoText() and "2 that came along with them" in shelf.infoText()
	# Removed with everything that came along, in one run of pip; what something else needs by now stays; the Python itself says what is gone (the whole way with its question is in test_uninstall.py).
	uninstall.setSource(lambda: uninstall.read(plugin.tools.data()["tools"], libraries.PREFIX, lambda name: (libraries.importOf(name),)))
	pip.others = {"aiohttp": ["certifi"]}
	wanted = [item for item in uninstall.items() if item.name == "requests"]
	made = own.plan(wanted)
	assert [item.name for item in made.gone] == ["requests", "urllib3"] and [(item.name, users) for item, users in made.stays] == [("certifi", ["aiohttp"])] and not made.breaks, (made.gone, made.stays)
	gone, left = own.uninstall(made.gone)
	assert [item.name for item in gone] == ["requests", "urllib3"] and not left and shelf.oursOf("requests") is None and shelf.oursOf("certifi") and len([run for run in pip.ran if "uninstall" in run]) == 1 and changed == [1, 1]
	# A Python that cannot be asked afterwards: nothing is said to be gone.
	needs, own.needs = own.needs, lambda python, cancel=None: {}
	assert own.uninstall([item for item in uninstall.items() if item.name == "pillow"])[1] and shelf.oursOf("pillow")
	own.needs = needs
	uninstall.setSource(None)
	# pip finds nothing under that name, or cannot install: said, nothing recorded, and the model told to do without.
	pip.has, pip.report = {"os"}, ""
	told = own.need(python, ["reqeusts"], say=said.append)
	assert told == libraries.lacking(["reqeusts"]) and "pypi.org has no library called reqeusts" in said[-1] and len(asked) == 2
	pip.report, pip.fails = REPORT, True
	answers[:] = [0]
	told = own.need(python, ["requests"], say=said.append)
	assert told == libraries.lacking(["requests"]) and "could not be installed. pip said: ERROR: Could not install packages" in said[-1] and shelf.oursOf("requests") is None, (told, said[-1])


def namedOnes():
	"""Which library the words name (tests/eval/libraries-named.json: 12 of 12, and 16 of 16 held out at the first run, 2026-12-24), and no older request names one."""
	import oldersets
	with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval", "libraries-named.json"), encoding="utf-8") as f:
		sets = json.load(f)
	for text, wanted in sets["dev"] + sets["held"]:
		assert libraries.named(text) == [libraries.importOf(name) for name in wanted], (text, libraries.named(text))
	taken = [(name, text) for text, name in oldersets.texts().items() if name != "libraries-named.json" and libraries.named(text)]
	assert not taken, taken[:8]
	assert "make no stand-in for it" in libraries.without(["holidays"]) and "import them as usual" in libraries.asIs(["a", "b"]) and libraries.asked(["bs4"]) == "You asked for the library beautifulsoup4, and it is not on this computer."
	program = {"main.py": "import datetime\ntry:\n\timport holidays\nexcept ImportError:\n\tholidays = None\n"}
	assert libraries.imported(program) == {"datetime"} and libraries.imported(program, optional=True) == {"datetime", "holidays"}
	# A library whose parts are loaded only when they are asked for goes into the finished file whole; one file alone, and what PyInstaller has a hook for, do not need it.
	place = os.path.join(base, "site")
	for name in ("vc_parts/__init__.py", "vc_single.py", "PyInstaller/__init__.py", "PyInstaller/hooks/hook-vc_known.py", "vc_known/__init__.py"):
		os.makedirs(os.path.dirname(os.path.join(place, name)), exist_ok=True)
		open(os.path.join(place, name), "w").close()
	out = subprocess.run([sys.executable, "-c", libraries.UNKNOWN_TO_PYINSTALLER, "json", "vc_parts", "vc_single", "vc_known", "vc_nowhere"], capture_output=True, text=True, env=dict(os.environ, PYTHONPATH=place))
	assert json.loads(out.stdout) == ["vc_parts"], (out.stdout, out.stderr)


def words():
	assert toolpacks.wish("remove the Python library pandas")["library"] == "pandas" and planner.hint("remove the Python library requests") == toolpacks.REMOVE_TOOL
	assert toolpacks.wish("which python libraries did you install")["libraries"] and planner.hint("which python libraries did you install") == toolpacks.TOOLS_INFO
	for text in ("remove grep", "delete the book from my library", "what tools did you download", "remove the python library called my favourite one please now"):
		assert not (toolpacks.wish(text) or {}).get("library") and not (toolpacks.wish(text) or {}).get("libraries"), text
	import oldersets
	older = oldersets.texts(leftOut=("libraries-away",))
	taken = [(name, text) for text, name in older.items() if libraries.wish(text) is not None]
	assert libraries.wish("delete the library folder") is None and libraries.wish("remove the library pandas")["library"] == "pandas"
	assert len(older) > 3000 and not taken, taken[:8]


def main():
	try:
		reading()
		report()
		wholeWay()
		namedOnes()
		words()
	finally:
		shutil.rmtree(base, ignore_errors=True)
	print("OK")


if __name__ == "__main__":
	main()
