# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""VisionClaw in a real Linda, in the sandbox of Linda's own tests (tests/linux/rig of github.com/sona-linux/linda).

This file and the tests beside it are copied into Linda's folder tests/linux and run there (.github/workflows/nix.yml).
VISIONCLAW_ADDON names the add-on as the package made it. A second, small add-on, the driver, runs lines of Python inside
Linda and writes down what came of them, so that a test can use VisionClaw's tools as the orchestrator does, without a model.
"""
import json
import os
import re
import shutil
import tempfile
import textwrap
import time
from pathlib import Path

import ownGuiSession

MODEL = "qwen3.5-2b"
ADDON = Path(os.environ["VISIONCLAW_ADDON"])
HERE = Path(__file__).resolve().parent
# A list of keys as the Sona desktop has it, which the computer of the tests has not.
SONA_KEYS = HERE / "keys-as-sona-has-them.txt"

DRIVER = '''
import glob
import json
import os
import threading
import time
import traceback

import globalPluginHandler

FOLDER = os.environ["VISIONCLAW_DRIVER"]


def visionClaw():
	for plugin in globalPluginHandler.runningPlugins:
		if type(plugin).__module__ == "globalPlugins.visionClaw":
			return plugin
	return None


def tool(name, request="", /, first=(), **fields):
	"""(whether it worked, what it said) of one of VisionClaw's tools, called as the orchestrator calls it for a request.
	first: the tools that look before it in the same request, such as list_items before click_item."""
	from globalPlugins.visionClaw.claw import host, task
	registry = visionClaw().orchestrator.registry
	request = host.asked(request)
	job = task.Task(request or name)
	for before in first:
		worked, said = registry.call(job, before, registry.get(before).autoForm(request))
		if not worked:
			return worked, f"{before}: {said}"
	words = registry.get(name).autoForm(request)
	words.update(fields)
	return registry.call(job, name, words)


def onMain(fn, *args):
	"""Something done in Linda's main thread, and what came of it."""
	import wx
	done, kept = threading.Event(), {}

	def work():
		try:
			kept["result"] = fn(*args)
		except BaseException as e:
			kept["error"] = e
		finally:
			done.set()
	wx.CallAfter(work)
	if not done.wait(60):
		raise TimeoutError("Linda's main thread did not do it within a minute")
	if "error" in kept:
		raise kept["error"]
	return kept.get("result")


def windowParts():
	"""(the window in front, [what Linda calls each list and box in it: its role, its name, whether it is read-only])."""
	import api
	import controlTypes
	from controlTypes import Role, State
	window = api.getForegroundObject()
	found = []
	for part in window.recursiveDescendants:
		if State.INVISIBLE not in part.states and (part.role == Role.COMBOBOX or State.FOCUSABLE in part.states and part.role in (
				Role.LIST, Role.EDITABLETEXT, Role.TREEVIEW, Role.SLIDER, Role.SPINBUTTON, Role.CHECKBOX, Role.BUTTON)):
			found.append((controlTypes.Role(part.role).displayString, part.name or "", State.READONLY in part.states))
	return window.name, found


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	def __init__(self):
		super().__init__()
		threading.Thread(target=self.work, daemon=True, name="driver").start()

	def work(self):
		while True:
			for path in sorted(glob.glob(os.path.join(FOLDER, "*.py"))):
				with open(path, encoding="utf-8") as f:
					code = f.read()
				os.remove(path)
				threading.Thread(target=self.run, args=(path, code), daemon=True).start()
			time.sleep(0.05)

	def run(self, path, code):
		names = {"visionClaw": visionClaw, "tool": tool, "onMain": onMain, "windowParts": windowParts}
		try:
			exec(compile(code, path, "exec"), names)
			answer = {"result": names.get("result")}
		except BaseException:
			answer = {"error": traceback.format_exc()}
		with open(path + ".part", "w", encoding="utf-8") as f:
			json.dump(answer, f, default=repr)
		os.replace(path + ".part", path[:-3] + ".json")
'''
MANIFEST = '''name = visionClawDriver
summary = "Runs the tests of VisionClaw"
description = """For VisionClaw's tests"""
author = "VisionClaw"
version = 1.0.0
minimumNVDAVersion = 2024.1
lastTestedNVDAVersion = 2026.3
platforms = linux
'''


def plain(text):
	"""Speech as it is compared: Linda's own dictionary parts words such as VisionClaw before they are spoken, and she says the
	plus of a key and the dot of a file's name as words."""
	return "".join(re.sub(r"(?<=\w)\.(?=\w)", "dot", str(text).lower().replace("+", "plus")).split())


def getModel(session, wanted="Qwen3.5-2B-Q4_K_M.gguf"):
	"""Download the model of the tests in VisionClaw's own window, where Enter on its button begins it."""
	mark = session.desktop.mark()
	session.desktop.press("Insert+alt+m")
	session.heard("VisionClaw models", since=mark)
	time.sleep(2)
	started = time.monotonic()
	session.desktop.press("Return")
	try:
		session.heard("ready to use", since=mark, timeout=1200)
	finally:
		print(f"=== downloading ({time.monotonic() - started:.0f} s)\n" + "\n".join(session.spoken(mark))[:4000], flush=True)
	files = sorted(path.name for path in (session.data / "visionclaw" / "models").rglob("*") if path.is_file())
	print(files)
	assert wanted in files
	session.desktop.press("Escape")
	time.sleep(1)


class Session:
	"""One Linda with VisionClaw in it, beside the GTK window of Linda's own tests. ready: a Linda folder with VisionClaw and
	the driver in it already, which it is started with as it is."""

	def __init__(self, desktop, tmp_path, settings=None, env=None, data=None, ready=None):
		self.desktop = desktop
		self.count = 0
		self.folder = tmp_path / ("driver-again" if ready else "driver")
		self.folder.mkdir()
		# In the home folder, as it is for a user: the trash takes files only of the drive it is on itself.
		self.data = Path(data) if data else Path(tempfile.mkdtemp(prefix=".data-", dir=os.environ["HOME"]))
		self.data.mkdir(exist_ok=True)
		config = Path(ready) if ready else self._config(tmp_path / "config", settings)
		self.nvda = ownGuiSession.startAtFixture(desktop, config, {
			"VISIONCLAW_DRIVER": str(self.folder), "XDG_DATA_HOME": str(self.data), "XDG_CACHE_HOME": str(tmp_path / "cache"), **(env or {})})
		# Without a model VisionClaw opens the window that offers them, three seconds after it started.
		self.heard("VisionClaw models", since=0, timeout=40)
		time.sleep(1)
		self.desktop.press("Escape")
		time.sleep(0.5)

	@staticmethod
	def _config(config, settings):
		ownGuiSession.sessionConfig(config)
		if settings:
			with open(config / "nvda.ini", "a", encoding="utf-8") as f:
				f.write("[visionClaw]\n" + "".join(f"\t{name} = {value}\n" for name, value in settings.items()))
		shutil.copytree(ADDON, config / "addons" / "visionClaw", copy_function=shutil.copyfile)
		for folder, _folders, _names in os.walk(config / "addons"):
			os.chmod(folder, 0o755)
		driver = config / "addons" / "visionClawDriver"
		(driver / "globalPlugins").mkdir(parents=True)
		(driver / "manifest.ini").write_text(MANIFEST, encoding="utf-8")
		(driver / "globalPlugins" / "visionClawDriver.py").write_text(DRIVER, encoding="utf-8")
		return config

	@property
	def log(self):
		"""VisionClaw's own log."""
		return "\n".join(path.read_text(encoding="utf-8", errors="replace") for path in sorted((self.data / "visionclaw" / "logs").glob("*.log")))

	def begin(self, code):
		"""Start lines of Python inside Linda; result(number) waits for them."""
		self.count += 1
		path = self.folder / f"{self.count:04d}.py"
		part = path.with_suffix(".new")
		part.write_text(textwrap.dedent(code), encoding="utf-8")
		part.rename(path)
		return self.count

	def result(self, number, timeout=60):
		path = self.folder / f"{number:04d}.json"
		deadline = time.monotonic() + timeout
		while not path.exists():
			assert self.nvda.process.poll() is None, self.nvda.describe()
			assert time.monotonic() < deadline, f"nothing came back within {timeout} s\n{self.nvda.describe()}\n{self.log[-6000:]}"
			time.sleep(0.05)
		answer = json.loads(path.read_text(encoding="utf-8"))
		assert "error" not in answer, answer["error"]
		return answer["result"]

	def run(self, code, timeout=60):
		return self.result(self.begin(code), timeout)

	def tool(self, name, request="", /, timeout=60, **fields):
		"""(whether it worked, what it said) of one tool."""
		worked, said = self.run(f"result = tool({name!r}, {request!r}, **{fields!r})", timeout)
		print(f"--- {name} ({request or fields}): {'worked' if worked else 'did not work'}\n{said}")
		return worked, said

	def ask(self, name, request, /, *question, answer=("Return",), timeout=60, **fields):
		"""A tool that asks before it changes something: the question is heard, answered by keys, and the tool goes on. Enter
		says yes; Down and Enter say no."""
		mark = self.desktop.mark()
		number = self.begin(f"result = tool({name!r}, {request!r}, **{fields!r})")
		heard = self.heard("VisionClaw asks", *question, since=mark)
		time.sleep(0.5)
		self.desktop.press(*answer)
		worked, said = self.result(number, timeout)
		print(f"--- {name} ({request}), asked:\n{heard}\n{'worked' if worked else 'did not work'}: {said}")
		return worked, said

	def does(self, name, request, /, timeout=60, answer=("Return",), **fields):
		"""A tool that may ask before it does something: each question is answered with yes, or by other keys, as soon as it
		was heard."""
		mark = self.desktop.mark()
		number = self.begin(f"result = tool({name!r}, {request!r}, **{fields!r})")
		deadline = time.monotonic() + timeout
		while time.monotonic() < deadline and not (self.folder / f"{number:04d}.json").exists():
			if plain("VisionClaw asks") in plain("".join(self.spoken(mark))):
				time.sleep(0.5)
				mark = self.desktop.mark()
				self.desktop.press(*answer)
			time.sleep(0.05)
		worked, said = self.result(number, 5)
		print(f"--- {name} ({request}): {'worked' if worked else 'did not work'}\n{said}")
		return worked, said

	def spoken(self, mark=0):
		return self.desktop.spokenSince(mark)

	def heard(self, *parts, since, timeout=20):
		"""Wait until something with each of these parts was spoken after the mark; the whole of what was."""
		deadline = time.monotonic() + timeout
		while True:
			spoken = "\n".join(self.spoken(since))
			if all(plain(part) in plain(spoken) for part in parts):
				return spoken
			assert self.nvda.process.poll() is None, self.nvda.describe()
			assert time.monotonic() < deadline, f"not heard within {timeout} s: {parts}\nheard: {spoken}\n{self.log[-5000:]}"
			time.sleep(0.05)
