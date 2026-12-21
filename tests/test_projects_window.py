# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Projects in the chat's window (Group 8c, idea 20 of docs/PLAN-chatbot.md, projectsui.py), with the real wxPython and a
scripted model: a project started, given instructions and files, opened, left, renamed and deleted in words and with the
buttons of the Projects window (Alt+J); what is asked first (the chat that is open, instructions replaced, a project deleted, to a
stand-in for the Recycle Bin); a no that changes nothing; the title of the window; nothing while an answer is written;
nothing in VisionClaw's log. Nothing is shown on the screen, and every file is the test's own. Skipped without wxPython.

  python tests/test_projects_window.py
"""
import builtins
import contextlib
import os
import shutil
import sys
import tempfile
import threading
import time
import types

import harness  # noqa: F401

try:
	import wx
except ImportError:
	print("wxPython is not installed; skipped.\nOK")
	sys.exit(0)

gui = types.ModuleType("gui")
gui.mainFrame = None
gui.messageBox = lambda *args, **kwargs: wx.NO
sys.modules["gui"] = gui
said = []
sys.modules["ui"] = types.SimpleNamespace(message=lambda text: said.append(text), browseableMessage=lambda *a, **k: None)
builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

from visionClaw import chattools, chatui, projectsui  # noqa: E402
from visionClaw.claw import busy, chatprojects, debuglog  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402

failures = []


def check(name, condition, detail=""):
	if not condition:
		failures.append(f"{name}: {detail}")


class Runtime:
	gate = None

	def __init__(self):
		self.sent = []

	@contextlib.contextmanager
	def chatting(self, entry):
		yield

	@contextlib.contextmanager
	def noting(self, speeds):
		yield

	def entry(self, role):
		return {"id": "qwen9", "role": "vision", "name": "Qwen3.5 9B", "quant": "Q4_K_M", "file": "a.gguf", "thinking": False}

	def contextCeiling(self, role):
		return None

	def gemmaThinking(self):
		return "follow"

	def inChat(self):
		return False

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		self.sent.append(messages)
		if self.gate is not None:
			self.gate.wait(5)
		onText("All right.")
		return "All right."


class Speaker:
	def __init__(self, cancel, onFirst):
		self.onFirst = onFirst

	def feed(self, text):
		if text:
			self.onFirst()

	def flush(self):
		pass


def pump(condition, seconds=5):
	end = time.time() + seconds
	while time.time() < end:
		wx.Yield()
		if condition():
			return True
		time.sleep(0.01)
	return condition()


app = wx.App(False)
wx.Dialog.Show = lambda self, show=True: True
folder = tempfile.mkdtemp(prefix="vc-projectswin-")
try:
	data, docs = os.path.join(folder, "data"), os.path.join(folder, "Documents")
	os.makedirs(os.path.join(docs, "Photos of beds"))
	paths = {}
	for name, text in (("plan.md", "The rhubarb goes by the wall.\n"), ("costs.txt", "Compost, 14 dollars.\n"), ("seeds.txt", "Beans.\n")):
		paths[name] = os.path.join(docs, name)
		with open(paths[name], "w", encoding="utf-8", newline="\n") as f:
			f.write(text)
	debuglog.start(os.path.join(data, "logs"), debuglog.DETAILED)
	models = types.SimpleNamespace(
		get=lambda ident: None, isInstalled=lambda entry: True, entries=lambda: [], paths=lambda entry: [],
		selected=lambda role, preferred: None)
	runtime = Runtime()
	plugin = types.SimpleNamespace(
		models=models, runtime=runtime, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=data,
		clawTask=None, orchestrator=None, skills=None, _speakingCancel=None)
	session = chattools.Session(plugin, said.append, Speaker, wx.CallAfter)
	session.userFolders = lambda: {"documents": docs}
	asked, recycled, typed, yes, picked, choices, hits, folders, saves = [], [], [], [], [], [], [], [], []

	def ask(parent, question, title):
		asked.append(question)
		return yes.pop(0) if yes else True

	def askText(parent, question, value, lines):
		asked.append((question, value, lines))
		return typed.pop(0) if typed else None

	def chooseOne(parent, question, labels):
		choices.append(labels)
		return picked.pop(0) if picked else 0

	def recycle(path):
		recycled.append(path)
		shutil.rmtree(path)

	def askSave(parent):
		asked.append("save?")
		return saves.pop(0) if saves else "no"

	toChoose = []
	session.findFile = lambda words, cancel=None: list(hits)
	window = chatui.ChatDialog(
		None, session, voice=None, names=[], onModel=lambda ident: None, onClosed=lambda: None, message=said.append, askSave=askSave,
		openPage=lambda html, title: None, copy=lambda text: None, recycle=recycle, chooseFiles=lambda parent: toChoose.pop(0),
		clipFiles=lambda: [], clipPicture=lambda: None, findFiles=lambda words, cancel=None: list(hits), chooseOne=chooseOne,
		askPassword=lambda parent, name: None, background=lambda work, then: then(work()), projectAsk=ask, projectText=askText,
		chooseFolder=lambda parent: folders.pop(0))

	def send(text):
		del asked[:]
		window.message.SetValue(text)
		window.send()
		check(f"done {text!r}", pump(lambda: not session.busy()))
		pump(lambda: False, 0.05)
		return said[-1]

	names = lambda: [item.name for item in session.files]  # noqa: E731
	check("alt j", window.projectsBtn.GetLabel() == "Pro&jects")
	text = send("open my garden project")
	check("none of that name", text.startswith("There is no project called garden"), text)
	check("none", send("what projects do I have?") == chatprojects.NO_PROJECTS)
	text = send("start a project called Garden")
	check("started", text.startswith("Made the project Garden, and this chat belongs to it.") and session.project is not None, text)
	check("the title", window.GetTitle() == "VisionClaw chat, project Garden", window.GetTitle())
	check("no model was asked", not runtime.sent)
	text = send("in this project, always call me Josh")
	check("instructions", session.project.instructions == "always call me Josh" and chatprojects.WORDS_ONLY in text, text)
	text = send("add this file to the project")
	check("nothing attached", text == chatprojects.NO_ATTACHED, text)

	hits[:] = [("plan.md", "Documents", "today", paths["plan.md"]), ("costs.txt", "Documents", "today", paths["costs.txt"])]
	picked[:] = [1]
	text = send("add the costs list to the project")
	check("which one", choices and choices[-1] == ["plan.md, in Documents", "costs.txt, in Documents"], choices)
	check("added and attached", names() == ["costs.txt"] and text.startswith("Added costs.txt to the project Garden."), text)
	hits[:] = []
	text = send("add the moon map to the project")
	check("not found", "Nothing called the moon map was found" in text, text)
	check("in the list of files", any("costs.txt" in line for line in window.filesList.GetStrings()), window.filesList.GetStrings())

	# Instructions replaced: asked about, and a no leaves them.
	yes[:] = [False]
	text = send("change the project's instructions to: answer in one sentence")
	check("a no leaves them", session.projectNow().instructions == "always call me Josh" and "always call me Josh" in asked[-1], (asked, text))
	send("change the project's instructions to: answer in one sentence")
	check("a yes replaces them", session.projectNow().instructions == "answer in one sentence", session.projectNow().instructions)

	# A message goes to the model with them; closing asks about the chat.
	send("tell me about soil")
	check("the model is told", "answer in one sentence" in runtime.sent[-1][0]["content"])
	saves[:] = ["cancel"]
	send("close the project")
	check("cancel stays", asked == ["save?"] and session.project is not None and not session.conversation.empty(), asked)
	saves[:] = ["yes"]
	text = send("close the project")
	garden = session.projectStore().named("Garden")
	check("left", session.project is None and text == chatprojects.closedText("Garden") and window.GetTitle() == "VisionClaw chat"
		and not session.files, text)
	check("its chat is in it", len(os.listdir(garden.chats)) == 1 and not os.path.exists(os.path.join(data, "chats")))

	text = send("open my garden project")
	check("opened", text.startswith("The project Garden is open. 1 file is attached: costs.txt.") and "Control+L" in text, text)
	check("shown in the Conversation box", window.conversation.GetValue().startswith("The project Garden is open."), window.conversation.GetValue()[:80])
	check("the chat of the project in Control+L", (window.showSaved(), window._savedDialog.list.GetCount())[1] == 1)
	window._savedDialog.close()
	send("tell me about compost")
	window.newChat()
	check("control n keeps it", pump(lambda: not session.busy()) and session.project is not None and names() == ["costs.txt"]
		and window.GetTitle() == "VisionClaw chat, project Garden", names())

	# The Projects window.
	window.showProjects()
	desk = window._projectsDialog
	check("the window", desk.list.GetStrings() == ["Garden, open now"] and "Files and folders (1):" in desk.detail.GetValue(), desk.detail.GetValue())
	labels = [child.GetLabel() for child in desk.GetChildren() if isinstance(child, wx.Button)]
	keys = [label[label.index("&") + 1].lower() for label in labels + [child.GetLabel() for child in desk.GetChildren() if isinstance(child, wx.StaticText)]]
	check("every control its own key", len(keys) == len(set(keys)), sorted(keys))
	toChoose[:] = [[paths["plan.md"], paths["costs.txt"]]]
	desk._do(desk.addFiles)
	pump(lambda: not session.busy())
	pump(lambda: False, 0.05)
	check("files added", sorted(names()) == ["costs.txt", "plan.md"] and "in it already" in said[-1], said[-1])
	folders[:] = [os.path.join(docs, "Photos of beds")]
	desk._do(desk.addFolder)
	pump(lambda: not session.busy())
	pump(lambda: False, 0.05)
	check("a folder", "the folder Photos of beds" in said[-1] and "Files and folders (3):" in desk.detail.GetValue(), desk.detail.GetValue())
	picked[:] = [2]
	desk._do(desk.takeOut)
	check("taken out", len(session.projectNow().files) == 2 and os.path.isdir(os.path.join(docs, "Photos of beds")), said[-1])
	typed[:] = ["Be brief.\nCall me Josh."]
	desk._do(desk.instructions)
	check("instructions in the window", session.projectNow().instructions == "Be brief.\nCall me Josh." and asked[-1][2] is True)
	typed[:] = ["Taxes"]
	desk._do(lambda project: window.newProject(), needs=False)
	check("a second project", session.project.name == "Taxes" and desk.list.GetStrings() == ["Garden", "Taxes, open now"], desk.list.GetStrings())
	typed[:] = ["garden"]
	desk._do(lambda project: window.newProject(), needs=False)
	check("the same name twice", said[-1] == "There is a project called Garden already." and session.project.name == "Taxes", said[-1])
	desk.list.SetSelection(1)
	typed[:] = ["Tax return"]
	desk._do(window.renameProject)
	check("renamed", session.project.name == "Tax return" and window.GetTitle().endswith("project Tax return"), window.GetTitle())
	desk.list.SetSelection(0)
	desk._show()
	desk.open()
	pump(lambda: not session.busy())
	pump(lambda: False, 0.05)
	check("opened from the window", session.project.name == "Garden" and window._projectsDialog is None and len(session.files) == 2, names())

	# Deleted: always asked about, to the Recycle Bin; a no keeps it; the open chat stays.
	send("tell me about snails")
	yes[:] = [False]
	text = send("delete the project")
	check("no", text == chatprojects.NOT_DELETED and not recycled and "not touched" in asked[-1], (asked, text))
	text = send("delete this project")
	check("deleted", recycled and text == chatprojects.deletedText("Garden") and session.project is None, text)
	check("the chat stays, unsaved", not session.conversation.empty() and session.conversation.path is None and not session.conversation.saved)
	check("the user's files are there", all(os.path.isfile(path) for path in paths.values()))

	# While an answer is written nothing of a project changes, and a private chat leaves its project.
	runtime.gate = threading.Event()
	window.message.SetValue("tell me about frogs")
	window.send()
	pump(lambda: session.busy())
	window._project(chatprojects.Wish(chatprojects.OPEN, "Tax return"))
	check("busy", session.project is None and said[-1] == chattools.busyChat(), said[-1])
	runtime.gate.set()
	pump(lambda: not session.busy())
	runtime.gate = None

	debuglog.log("test", "AFTER")
	logged = open(debuglog.path(), encoding="utf-8").read().lower()
	check("log works", "after" in logged)
	for word in ("garden", "tax return", "snails", "josh.", "costs.txt", "frogs"):
		check("not in the log", word not in logged, word)
	window._closing = True
	window.Destroy()
finally:
	debuglog.stop()
	shutil.rmtree(folder, ignore_errors=True)

if failures:
	print("\n".join(failures))
	print(f"{len(failures)} failed")
	sys.exit(1)
print("OK")
