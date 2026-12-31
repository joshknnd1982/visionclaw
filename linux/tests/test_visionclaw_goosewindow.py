# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The window of Goose Desktop in a real Linda: addon/appModules/goose.py with onlinux/goosepage.py.

The 31 windows that were read from the running Goose 1.64.0 on Windows (goosewindow.json) are shown again by a program of
the same kind (goosepage), and what VisionClaw makes of each of them through AT-SPI is compared with what it makes of what
was read through IAccessible2. Then its keys, what it says by itself, and browse mode are tried as a user does.
"""
import importlib
import json
import os
import shutil
import sys
import time
import types

import chromiumSession
import pytest
import webSession
from test_visionclaw import _ended
from visionclawRig import ADDON, HERE, Session

# What VisionClaw knows of a window, the same lines for both sides. A mark that says what a thing is stays, what is told by a
# place of its own (an id) does not.
REPORT = '''
def report(G, look, root):
	question = look.question()
	parts, clicks = [], []
	for part in G._walk(root, 100000):
		if part.role in G.ENTRIES + G.TOGGLES + (G.BUTTON, G.MENUBUTTON):
			parts.append([part.role, part.name, *G.nameOf(part), G.valueOf(part), bool(part.states & G.UNAVAILABLE), G.chosen(part.klass)])
		elif G.clickRole(part.klass):
			clicks.append(G.areaName(part))
	first = G.firstControl(look.overlay) if look.overlay is not None else None
	return {
		"title": look.title, "busy": look.busy, "status": look.statusText(), "stop": look.stop is not None, "box": look.box is not None,
		"messages": [[G.whose(message.klass), G.messageText(message)] for message in look.messages], "chats": [[G.chatName(row), G.isOpen(row)] for row in look.chats],
		"question": G.questionText(question) if question else "", "answers": [answer.name for answer in question[1]] if question else [],
		"overlay": G.overlayTitle(look.overlay) if look.overlay is not None else None, "first": first.name if first is not None else None,
		"suggestion": G.suggestion(look.suggestions) if look.suggestions is not None else None, "state": G.stateText(look), "parts": parts, "clicks": clicks}
'''
HERE_TOO = REPORT + '''
import time
from globalPlugins.visionClaw.claw import goosewindow as G
from globalPlugins.visionClaw.onlinux import goosepage as P


def made():
	import api
	module = api.getForegroundObject().appModule
	kept, P.LOOK_SECONDS = P.LOOK_SECONDS, 60
	try:
		page, root = P.rootOf(module.window, module)
		found = report(G, G.Look(root), root)
		assert P.isWhole(root), "Goose was silent"
	finally:
		P.LOOK_SECONDS = kept
	times = []
	for whole in (False, True):
		began = time.monotonic()
		assert module.look(whole=whole) is not None, "no look within its time"
		times.append(round(time.monotonic() - began, 3))
	return found, times


result = onMain(made)
'''


def _plainWindow():
	"""claw/goosewindow.py without a screen reader, and the recorded windows as its nodes."""
	package = types.ModuleType("visionClaw")
	package.__path__ = [str(ADDON / "globalPlugins" / "visionClaw")]
	sys.modules["visionClaw"] = package
	window = importlib.import_module("visionClaw.claw.goosewindow")

	class Kept(window.Node):
		def __init__(self, data, up=None, place=()):
			super().__init__()
			self.data, self.up, self.place = data, up, place

		def _fact(self, which):
			return self.place if which == "id" else self.data[("role", "name", "value", "states", "attributes").index(which)]

		def _kids(self):
			return [Kept(child, self, self.place + (number,)) for number, child in enumerate(self.data[5])]

		def _up(self):
			return self.up
	with open(HERE / "goosewindow.json", encoding="utf-8") as f:
		return window, {name: Kept(data) for name, data in json.load(f).items()}


class Goose:
	"""The program that shows Goose's windows."""

	def __init__(self, session, folder):
		self.session, self.desktop = session, session.desktop
		self.place = folder / "goose-desktop"
		shutil.copytree(HERE / "goosepage", self.place, copy_function=shutil.copyfile)
		shutil.copyfile(HERE / "goosewindow.json", self.place / "windows.json")
		os.chmod(self.place, 0o755)
		kept, chromiumSession.ELECTRON_APPS = chromiumSession.ELECTRON_APPS, folder
		self.show("home", wait=False)
		try:
			self.program = chromiumSession.startElectron(self.desktop, "goose-desktop", window="Goose")
		finally:
			chromiumSession.ELECTRON_APPS = kept
		self.did("shown home", since=0)
		time.sleep(2)

	@property
	def done(self):
		path = self.place / "done"
		return path.read_text(encoding="utf-8").splitlines() if path.exists() else []

	def show(self, name, wait=True):
		mark = len(self.done)
		(self.place / "show.new").write_text(name, encoding="utf-8")
		(self.place / "show.new").rename(self.place / "show")
		if wait:
			self.did("shown " + name, since=mark)

	def did(self, what, since, timeout=30):
		deadline = time.monotonic() + timeout
		while not any(line.startswith(what) for line in self.done[since:]):
			assert time.monotonic() < deadline, f"not within {timeout} s: {what}; there was {self.done[since:]}\n{self.session.nvda.describe()}"
			time.sleep(0.05)

	def says(self, name, *parts, timeout=20):
		"""Another window comes, and Linda says something of it by itself."""
		mark = self.desktop.mark()
		self.show(name)
		return self.session.heard(*parts, since=mark, timeout=timeout)

	def key(self, key, *parts, timeout=20):
		mark = self.desktop.mark()
		self.desktop.press(key)
		heard = self.session.heard(*parts, since=mark, timeout=timeout)
		print(f"--- {key}\n{heard}")
		return heard


@pytest.fixture
def goose(desktop, tmp_path):
	webSession.requireBrowseLibraries()
	return Goose(Session(desktop, tmp_path), tmp_path)


def test_everyWindow(goose):
	"""Each window means the same to VisionClaw through AT-SPI as it did through IAccessible2 on Windows."""
	window, kept = _plainWindow()
	space = {}
	exec(REPORT, space)
	module = goose.session.run("import api\nmodule = api.getForegroundObject().appModule\nresult = [type(module).__module__, module.appName]")
	assert module == ["appModules.goose", "goose-desktop"], module
	wrong, slowest = [], [0, 0]
	for name, root in kept.items():
		goose.show(name)
		time.sleep(0.5)
		wanted = json.loads(json.dumps(space["report"](window, window.Look(root), root)))
		found, times = goose.session.run(HERE_TOO, timeout=120)
		slowest = [max(pair) for pair in zip(slowest, times)]
		print(f"{name}: {len(found['parts'])} controls, {len(found['clicks'])} areas, {len(found['messages'])} messages; a quick look took {times[0]} s, a whole one {times[1]} s")
		for fact, value in wanted.items():
			if found[fact] == value:
				continue
			if isinstance(value, list) and len(value) == len(found[fact]):
				wrong += [f"{name}, {fact} {number}: {there!r} instead of {one!r}" for number, (one, there) in enumerate(zip(value, found[fact])) if one != there]
			else:
				wrong.append(f"{name}, {fact}: {found[fact]!r} instead of {value!r}")
	print(f"The slowest quick look took {slowest[0]} s, the slowest whole one {slowest[1]} s.")
	print("\n".join(wrong))
	assert not wrong, f"{len(wrong)} differences"
	_ended(goose.session)


def test_keysAndSpeech(goose):
	session, desktop = goose.session, goose.desktop
	goose.key("alt+0", "Alt+1 goes to the message box")
	# The focus is in the message box already, where Goose puts it, and Linda says nothing of what does not change.
	desktop.press("Tab")
	time.sleep(1)
	mark = len(goose.done)
	goose.key("alt+1", "Message to Goose")
	goose.did("focused dynamic-textarea", since=mark)
	goose.key("alt+2", "Goose asks nothing at the moment")
	goose.key("alt+4", "Goose is ready. Nothing has been asked in this chat yet")
	goose.key("alt+5", "Goose has nothing to stop")
	# An answer comes, and is read by itself.
	print(goose.says("answer", "A heading", "Here is the answer."))
	goose.key("alt+3", "Goose: A heading")
	goose.key("alt+3", "You: Tell me something")
	goose.key("alt+4", "Goose is ready for your next message")
	# It asks for permission.
	print(goose.says("permission", "Goose asks for your permission", "Shell command: echo hello", "Allow Once"))
	mark = len(goose.done)
	goose.key("alt+2", "It wants to do this: Shell command: echo hello", "Allow Once")
	goose.did("focused Allow Once", since=mark)
	goose.show("running")
	time.sleep(2)
	mark = len(goose.done)
	goose.key("alt+4", "Alt+5 stops it")
	goose.key("alt+5", "Stopping Goose")
	goose.did("pressed Stop", since=mark)
	print(goose.says("stopped", "Goose has"))
	# A window drawn over the page is said, and gets the focus.
	mark = len(goose.done)
	print(goose.says("diagnostics", "Report a Problem"))
	goose.did("focused ", since=mark)
	goose.show("sessions")
	time.sleep(2)
	goose.key("alt+1", "This page of Goose has no message box. Control+T begins a new chat")
	# The list of chats is a window of Linda's own; the chosen one is pressed when Goose is in front again.
	goose.show("answer")
	time.sleep(2)
	goose.key("alt+6", "Goose's chats", "New Chat")
	mark, done = desktop.mark(), len(goose.done)
	desktop.press("Return")
	print(session.heard("Opened: New Chat", since=mark))
	goose.did("pressed ", since=done)
	# Behind another window, only what matters is said.
	log = session.log
	assert "Goose's window:" not in log and "failed" not in log, log[-3000:]
	_ended(session)


def _browse(session, desktop):
	"""Browse mode, as a user turns it on where Linda is in focus mode: Goose's own page puts the focus into its message box."""
	look = """
		import api
		focus = api.getFocusObject()
		page = focus.treeInterceptor
		result = [str(focus.role), focus.name, type(page).__name__, page is not None and bool(page.passThrough), focus.appModule.appName]
	"""
	found = session.run(look)
	print(found)
	assert found[2] != "NoneType", found
	if found[3]:
		desktop.press("Insert+space")
		time.sleep(0.5)
		found = session.run(look)
	assert not found[3], found


def test_browseMode(goose):
	session, desktop = goose.session, goose.desktop
	goose.show("first")
	time.sleep(3)
	_browse(session, desktop)
	desktop.press("Control+Home")
	time.sleep(1)
	print("--- the page\n" + "\n".join(desktop.spokenSince(0)))
	goose.key("b", "Use a Local Model", "button")
	goose.key("b", "Connect to a Provider", "button")
	goose.key("shift+b", "Use a Local Model")
	mark = len(goose.done)
	desktop.press("Return")
	goose.did("pressed ", since=mark)
	goose.show("answer")
	time.sleep(3)
	_browse(session, desktop)
	desktop.press("Control+Home")
	time.sleep(1)
	goose.key("d", "You message", "Tell me something")
	goose.key("d", "Goose message", "A heading")
	goose.key("shift+d", "You message")
	_ended(session)
