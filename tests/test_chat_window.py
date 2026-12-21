# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The VisionClaw chat window (chatui.ChatDialog) and the window of saved chats, with the real wxPython, the real turns
(chattools.Session) and a scripted model, Phase 1 of docs/PLAN-chatbot.md: its controls and labels in order; Enter sends
and Shift+Enter does not; the answer is shown as it comes and the reading position stays; the box of tokens per second is
filled once the answer is complete; Escape stops an answer, and closes the window when none is written; closing asks
whether to save (Yes saves, No saves nothing, Cancel stays); Control+N, Control+S, Control+L, Control+B, Control+R,
Control+O, Control+Shift+C, Alt+Up and Alt+Down; commands in words; the Model list; asking by voice puts the words into
the Message box without sending them and keeps them out of the log; the saved chats window opens, renames and deletes
(asked first, to a stand-in for the Recycle Bin), and keeps the open chat right; attaching files (Phase 2b): Control+O and
the Attach files button with a stand-in for Windows' file window, Control+V of copied files and of a picture, a file named
in words found by a stand-in and chosen among several, a locked PDF opened with a password typed into a stand-in and kept
nowhere, Delete in the list of attached files, "show me where" as a page, a part read aloud; nothing of any of it is
written to VisionClaw's log. Nothing is shown on the screen, no model is run, no microphone is opened, no file of the
user's is read: the documents are made by the test in a folder of its own. Skipped without wxPython.

  python tests/test_chat_window.py
"""
import builtins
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

said = []
gui = types.ModuleType("gui")
gui.mainFrame = None
gui.messageBox = lambda *args, **kwargs: wx.NO
sys.modules["gui"] = gui
sys.modules["ui"] = types.SimpleNamespace(message=lambda text: said.append(text), browseableMessage=lambda *a, **k: None)
builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

from visionClaw import chattools, chatui  # noqa: E402
import chatdocbuild  # noqa: E402
import docbuild  # noqa: E402
from visionClaw.claw import busy, chat, debuglog, mdpage  # noqa: E402
from visionClaw.claw import runtime as runtimeModule  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw.catalog import VISION  # noqa: E402

failures = []


def check(name, condition, detail=""):
	if not condition:
		failures.append(f"{name}: {detail}")


QWEN9 = {"id": "qwen9", "role": VISION, "name": "Qwen3.5 9B", "quant": "Q4_K_M", "small": False, "file": "a.gguf"}
ABLITERATED = {
	"id": "qwen9-abl", "role": VISION, "name": "Qwen3.5 9B abliterated", "quant": "Q4_K_M", "small": False, "abliterated": True,
	"file": "b.gguf"}


class Models:
	def __init__(self, entries):
		self.byId = {entry["id"]: entry for entry in entries}

	def get(self, ident):
		return self.byId.get(ident)

	def isInstalled(self, entry):
		return True

	def entries(self):
		return list(self.byId.values())

	def paths(self, entry):
		return [entry["file"]]

	def selected(self, role, preferred):
		return self.byId.get(preferred)


class Runtime:
	entry = runtimeModule.ModelRuntime.entry
	chatting = runtimeModule.ModelRuntime.chatting
	noting = runtimeModule.ModelRuntime.noting

	def __init__(self, models):
		self.catalog = models
		self._settings = lambda: {"visionModel": "qwen9", "coderModel": "qwen9"}
		self._local = threading.local()
		self.answers = []
		self.asked = []
		self.gate = None

	def contextCeiling(self, role):
		return None

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		self.asked.append((self.entry(role)["id"], messages[-1]["content"]))
		answer = self.answers.pop(0) if self.answers else "All right."
		for at in range(0, len(answer), 5):
			if self.gate is not None and at >= 5:
				self.gate.wait(5)
			if cancel is not None and cancel.is_set():
				return None
			onText(answer[at:at + 5])
		speeds = getattr(self._local, "speeds", None)
		if speeds is not None:
			speeds.append(speedWords.measured(
				{"timings": {"predicted_n": 30, "predicted_ms": 1000, "predicted_per_second": 30.0}, "answer": True},
				self.entry(role)["name"], "the processor"))
		return answer


class Speaker:
	def __init__(self, cancel, onFirst):
		self.onFirst = onFirst

	def feed(self, text):
		if text:
			self.onFirst()
			spoken.append(text)

	def flush(self):
		pass


class FakeVoice:
	def __init__(self):
		self.started = None

	def ready(self):
		return True

	def listening(self):
		return False

	def downloading(self):
		return False

	def stop(self):
		pass

	def start(self, onState, onDone, names=(), quiet=False):
		self.started = (onState, onDone, tuple(names), quiet)


def pump(condition, seconds=5):
	end = time.time() + seconds
	while time.time() < end:
		wx.Yield()
		if condition():
			return True
		time.sleep(0.01)
	wx.Yield()
	return condition()


def key(window, code, control=False, shift=False, alt=False, focus=None):
	"""Press a key in the window as its char hook sees it; focus: the control that has the focus then."""
	if focus is not None:
		window.FindFocus = lambda: focus
	event = wx.KeyEvent(wx.wxEVT_CHAR_HOOK)
	event.SetKeyCode(code)
	event.SetControlDown(control)
	event.SetShiftDown(shift)
	event.SetAltDown(alt)
	skipped = {"skipped": False}
	event.Skip = lambda skip=True: skipped.update(skipped=skip)
	window._onKey(event)
	return skipped["skipped"]


spoken = []
app = wx.App(False)
folder = tempfile.mkdtemp(prefix="vc-chatwin-")
try:
	debuglog.start(os.path.join(folder, "logs"), debuglog.DETAILED)
	models = Models([QWEN9, ABLITERATED])
	runtime = Runtime(models)
	plugin = types.SimpleNamespace(
		models=models, runtime=runtime, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=folder,
		clawTask=None, orchestrator=None, skills=None, _speakingCancel=None)
	session = chattools.Session(plugin, said.append, Speaker, wx.CallAfter)
	asked, pages, copied, recycled, chosen, closed = [], [], [], [], [], []

	def recycle(path):
		# The Recycle Bin, as the window sees it: the file is gone from the folder.
		recycled.append(path)
		os.remove(path)
	answers = ["no"]

	def askSave(parent):
		asked.append("save?")
		return answers.pop(0) if answers else "no"

	voice = FakeVoice()
	# Stand-ins for every window and the clipboard: nothing real opens in the test.
	toChoose, onClip, found, choices, passwords, pictureOnClip = [], [], [], [], [], [None]

	def chooseOne(parent, question, labels):
		choices.append((question, labels))
		return 1

	def askPassword(parent, name):
		passwords.append(name)
		return "secret"

	standIns = dict(
		chooseFiles=lambda parent: toChoose.pop(0) if toChoose else [], clipFiles=lambda: list(onClip),
		clipPicture=lambda: pictureOnClip[0], findFiles=lambda words, cancel=None: list(found), chooseOne=chooseOne,
		askPassword=askPassword, background=lambda work, then: then(work()))
	window = chatui.ChatDialog(
		None, session, voice=voice, names=["Notepad"], onModel=chosen.append, onClosed=lambda: closed.append(True),
		message=said.append, askSave=askSave, openPage=lambda html, title: pages.append((html, title)), copy=copied.append,
		recycle=recycle, **standIns)

	# The controls and labels, in their order.
	labels = [child.GetLabel() for child in window.GetChildren() if isinstance(child, wx.StaticText)]
	check("labels", labels == [
		"&Conversation:", "&Message (Enter sends, Shift+Enter makes a new line):", "Attached &files (Delete takes one away):",
		"M&odel:", "&Reasoning:", "&Tokens per second of the last answer:"], labels)
	check("files list empty", window.filesList.GetStrings() == [chatui.noFilesItem()], window.filesList.GetStrings())
	boxes = [child for child in window.GetChildren() if isinstance(child, wx.TextCtrl)]
	check("box order", boxes == [window.conversation, window.message, window.speedBox.box], boxes)
	check("read only", not window.conversation.IsEditable() and not window.speedBox.box.IsEditable() and window.message.IsEditable())
	buttons = [child.GetLabel() for child in window.GetChildren() if isinstance(child, wx.Button)]
	check("buttons", buttons == [
		"Attac&h files...", "&Send", "Speak (&V)", "Sto&p", "&New chat", "Save&d chats", "Pro&jects", "S&ave", "E&xport chat",
		"Read answer as a pa&ge", "C&lose"], buttons)
	check("help shown", window.conversation.GetValue() == chatui.helpText())
	check("title", window.GetTitle() == "VisionClaw chat")
	models_ = [window.model.GetString(at) for at in range(window.model.GetCount())]
	check("model list", models_[0].startswith("As my settings say") and any("abliterated" in m for m in models_), models_)

	# Shift+Enter is a new line, not a send.
	window.message.SetValue("Hello")
	check("shift enter skipped", key(window, wx.WXK_RETURN, shift=True, focus=window.message))
	check("nothing sent", not runtime.asked)

	# Enter sends; the answer is shown as it comes, and the reading position stays where it was.
	runtime.answers.append("# Hi\n\nHello there, **friend**. | A | B |")
	runtime.gate = threading.Event()
	check("enter handled", not key(window, wx.WXK_RETURN, focus=window.message))
	check("message cleared", window.message.GetValue() == "")
	check("busy", session.busy())
	check("speed not yet", window.speedBox.value() == speedWords.text(session.record) and session.record.state == speedWords.WORKING)
	window.conversation.SetInsertionPoint(0)
	runtime.gate.set()
	runtime.gate = None
	check("answer shown", pump(lambda: not session.busy() and "Hello there" in window.conversation.GetValue()),
		window.conversation.GetValue())
	pump(lambda: False, 0.2)
	check("shown exactly", window.conversation.GetValue() == "You: Hello\n\nVisionClaw: # Hi\n\nHello there, **friend**. | A | B |",
		window.conversation.GetValue())
	check("reading position kept", window.conversation.GetInsertionPoint() == 0, window.conversation.GetInsertionPoint())
	check("speed filled", window.speedBox.value().startswith("The answer the model wrote: 30 tokens"), window.speedBox.value())
	check("spoken", "".join(spoken).startswith("Hi"), spoken)

	# Keys.
	key(window, ord("R"), control=True)
	check("control r", said[-1] == chat.spokenText(session.conversation.lastAnswer().shown()), said[-1])
	key(window, ord("B"), control=True)
	check("control b", pages and pages[-1][0] == mdpage.page(session.conversation.lastAnswer().shown()) and "<h1>" in pages[-1][0],
		pages)
	key(window, ord("C"), control=True, shift=True)
	check("control shift c", copied == [session.conversation.lastAnswer().shown()], copied)
	key(window, ord("O"), control=True)
	check("control o, nothing chosen", not session.files and not session.busy())
	key(window, wx.WXK_UP, alt=True, focus=window.message)
	check("alt up", said[-1].startswith("VisionClaw: Hi"), said[-1])
	key(window, wx.WXK_UP, alt=True)
	check("alt up again", said[-1] == "You: Hello", said[-1])
	key(window, wx.WXK_UP, alt=True)
	check("alt up at the first", said[-1] == "You: Hello", said[-1])
	key(window, wx.WXK_DOWN, alt=True)
	check("alt down", said[-1].startswith("VisionClaw:"), said[-1])
	check("alt down in a list is the list's", key(window, wx.WXK_DOWN, alt=True, focus=window.model))
	key(window, wx.WXK_ESCAPE, focus=window.message)
	check("escape with nothing written closes after the question", asked == ["save?"] and closed == [True], (asked, closed))
	check("no saved file after No", not os.path.isdir(os.path.join(folder, chat_folder := "chats")) or not os.listdir(
		os.path.join(folder, chat_folder)))

	# Opened again: the conversation stays while NVDA runs.
	closed.clear()
	window = chatui.ChatDialog(
		None, session, voice=voice, names=["Notepad"], onModel=chosen.append, onClosed=lambda: closed.append(True),
		message=said.append, askSave=askSave, openPage=lambda html, title: pages.append((html, title)), copy=copied.append,
		recycle=recycle, **standIns)
	check("conversation kept", "Hello there" in window.conversation.GetValue())

	# The Model list.
	window.model.SetSelection(2)
	window._modelChanged()
	check("model chosen", chosen[-1] == "qwen9-abl" and session.conversation.model == "qwen9-abl", chosen)
	window.message.SetValue("Second")
	window.send()
	pump(lambda: not session.busy())
	check("chosen model asked", runtime.asked[-1][0] == "qwen9-abl", runtime.asked)

	# Escape while an answer is written stops it, and does not close.
	runtime.answers.append("Counting one two three four five")
	runtime.gate = threading.Event()
	window.message.SetValue("count")
	window.send()
	pump(lambda: session.busy())
	key(window, wx.WXK_ESCAPE, focus=window.message)
	check("escape stops", said[-1] == "Stopping." and not closed)
	runtime.gate.set()
	runtime.gate = None
	check("stopped", pump(lambda: not session.busy() and "(Stopped.)" in window.conversation.GetValue()),
		window.conversation.GetValue())
	window.stop()
	check("stop with nothing", said[-1] == "No answer is being written.")

	# Commands in words.
	window.message.SetValue("how fast was the last answer")
	window.send()
	check("speed in words", said[-1] == speedWords.lastText(plugin.speedsKept), said[-1])
	window.message.SetValue("save this chat")
	window.send()
	saved = os.listdir(os.path.join(folder, "chats"))
	check("saved in words", len(saved) == 1 and said[-1].startswith("Saved as Hello"), (saved, said[-1]))
	key(window, ord("S"), control=True)
	check("control s same file", os.listdir(os.path.join(folder, "chats")) == saved)

	# Control+N: a new chat, no question for a saved one.
	asked.clear()
	key(window, ord("N"), control=True)
	check("new chat", asked == [] and session.conversation.empty() and window.conversation.GetValue() == chatui.helpText()
		and said[-1] == "New chat.", (asked, said[-1]))

	# The saved chats: opened, the chat in the window asked about first.
	chatui.SavedChatsDialog.Show = lambda self, show=True: True
	window.message.SetValue("A garden question")
	window.send()
	pump(lambda: not session.busy())
	answers[:] = ["cancel"]
	key(window, ord("L"), control=True)
	saved = window._savedDialog
	check("saved window", saved is not None and saved.list.GetCount() == 1, saved and saved.list.GetCount())
	saved.open()
	check("cancel keeps", "garden" in window.conversation.GetValue().lower() and window._savedDialog is saved)
	answers[:] = ["no"]
	saved.open()
	check("opened", "Hello there" in window.conversation.GetValue() and said[-1].startswith("Opened the chat Hello"), said[-1])
	check("saved window closed", window._savedDialog is None)

	# Renamed while open: the open chat is saved under its new name.
	key(window, ord("L"), control=True)
	saved = window._savedDialog
	saved._askText = lambda parent, question, value: "Greetings"
	saved.rename()
	check("renamed", saved.items[0].title == "Greetings" and session.conversation.title == "Greetings"
		and os.path.basename(session.conversation.path).endswith("greetings.md"), (saved.items[0].title, session.conversation.path))
	# Deleted, after a question, to the Recycle Bin.
	saved._ask = lambda parent, question, title: False
	saved.delete()
	check("delete asked, no", recycled == [])
	saved._ask = lambda parent, question, title: True
	path = saved.items[0].path
	saved.delete()
	check("deleted to the bin", recycled == [path] and said[-1] == "Deleted. It is in the Recycle Bin.", recycled)
	check("open chat no longer saved", session.conversation.path is None and session.conversation.saved is False)
	saved.close()

	# In words: open a saved chat.
	session.save()
	window.message.SetValue("open my chat about greetings")
	asked.clear()
	window.send()
	check("open in words", said[-1].startswith("Opened the chat Greetings"), said[-1])
	window.message.SetValue("open my chat about volcanoes")
	window.send()
	check("none found", said[-1] == "No saved chat is about volcanoes.", said[-1])

	# Asking by voice: quiet, into the Message box, never sent.
	window.speak()
	check("voice quiet", voice.started and voice.started[3] is True and voice.started[2] == ("Notepad",), voice.started)
	before = len(runtime.asked)
	voice.started[1]("tell me a joke", "")
	check("voice words in the box", window.message.GetValue() == "tell me a joke" and len(runtime.asked) == before)

	# Going on here from the description window (Group 8b, idea 15): what it showed is at the end of the conversation, the
	# reading position where it begins, the picture attached, and what was typed there in the Message box, not sent.
	from PIL import Image as Pictures
	from visionClaw.claw import chatfrom
	asked_ = len(runtime.asked)
	before = window.conversation.GetValue()
	window.message.SetValue("tell me")
	session.ocr = lambda image, cancel=None: []
	carried = chatfrom.fromDescription("the photo", "A quiet harbour.", [("Is there a boat?", "Two boats.")],
		image=Pictures.new("RGB", (320, 200), "white"), typed="how many people")
	check("carried on", window.carry(carried) is True)
	check("conversation has it", pump(lambda: not session.busy() and "The picture is attached, 320 by 200 pixels"
		in window.conversation.GetValue()), window.conversation.GetValue()[-400:])
	shown = window.conversation.GetValue()
	check("after what was there", shown.startswith(before) and shown.endswith(
		"You: Describe the photo.\n\nVisionClaw: A quiet harbour.\n\nYou: Is there a boat?\n\nVisionClaw: Two boats."), shown[-400:])
	rest = window.conversation.GetRange(window.conversation.GetInsertionPoint(), window.conversation.GetLastPosition())
	check("reading position at the new part", rest.startswith("VisionClaw: Continued from the description window."), rest[:120])
	check("typed words wait", window.message.GetValue() == "tell me how many people" and len(runtime.asked) == asked_,
		window.message.GetValue())
	check("picture in the list", pump(lambda: "the picture you had described" in window.filesList.GetStrings()[-1]),
		window.filesList.GetStrings())
	session.thread.join(10)
	check("said once", len([line for line in said if line.startswith("Continued from the description window.")]) == 1, said[-3:])
	session.detach(session.files[:])
	window._showFiles()

	# A request of the Ask window running: the chat waits.
	plugin.clawTask = types.SimpleNamespace(finished=False)
	window.message.SetValue("hello")
	window.send()
	check("refused while a request runs", said[-1] == chattools.busyRequest() and window.message.GetValue() == "hello")
	plugin.clawTask = None

	# Attaching files (Phase 2b), with documents the test makes.
	made, _set = chatdocbuild.buildSet("chat-docs", os.path.join(folder, "docs"))
	garden, recipe = made["garden"], made["recipe"]
	toChoose.append([garden])
	key(window, ord("O"), control=True)
	check("control o attaches", pump(lambda: not session.busy() and len(session.files) == 1), said[-3:])
	check("attach said", any(line.startswith("Attached ") and os.path.basename(garden) in line for line in said[-3:]), said[-3:])
	check("files list", pump(lambda: window.filesList.GetStrings()[0].startswith("1. " + os.path.basename(garden))),
		window.filesList.GetStrings())
	check("attach in the conversation", "VisionClaw: Attached " in window.conversation.GetValue())
	toChoose.append([garden])
	window.attachFiles()
	pump(lambda: not session.busy())
	check("same file not twice", len(session.files) == 1 and said[-1].endswith("is attached already."), said[-1])
	# Control+V: copied files are attached; a picture copied from a program is attached as it is (Phase 3), in memory
	# only; text is pasted as usual.
	onClip[:] = [recipe]
	check("control v handled", not key(window, ord("V"), control=True, focus=window.message))
	check("control v attaches", pump(lambda: not session.busy() and len(session.files) == 2), [f.name for f in session.files])
	onClip[:] = []
	from PIL import Image
	pictureOnClip[0] = Image.new("RGB", (300, 200), "white")
	session.ocr = lambda image, cancel=None: []
	key(window, ord("V"), control=True, focus=window.message)
	check("picture attached", pump(lambda: not session.busy() and len(session.files) == 3), [f.name for f in session.files])
	check("picture said", any("Attached the picture you copied" in line for line in said[-3:]), said[-3:])
	check("picture in no file", not any(os.path.exists(item.path) for item in session.files[2:]),
		[item.path for item in session.files])
	pictureOnClip[0] = None
	session.files[2:] = []
	check("text pasted as usual", key(window, ord("V"), control=True, focus=window.message))
	# Read aloud, and "show me where".
	window.message.SetValue("read the section Costs")
	window.send()
	check("read aloud", pump(lambda: not session.busy() and "Rain barrel" in window.conversation.GetValue()),
		window.conversation.GetValue()[-300:])
	window.message.SetValue("show me where")
	window.send()
	check("where page", pages and "where the answer came from" in pages[-1][1] and "Rain barrel" in pages[-1][0], pages[-1:])
	# The Export chat button (Group 8b, idea 18) is the same as typing "export this chat"; what is typed stays typed.
	window.message.SetValue("half a message")
	window.exportBtn.GetEventHandler().ProcessEvent(wx.CommandEvent(wx.EVT_BUTTON.typeId, window.exportBtn.GetId()))
	check("export asked", pump(lambda: not session.busy() and any(turn.text == "export this chat" for turn in session.conversation.turns)),
		[turn.text for turn in session.conversation.turns[-2:]])
	check("export leaves what is typed", window.message.GetValue() == "half a message", window.message.GetValue())
	# The internet (Phase 5): the window gives the session the user's own browser, which brings this window back to the
	# front, and "open source 2" opens a page the last search read again in the browser; nothing else is opened.
	from visionClaw import chatweb
	from visionClaw.claw import websearch
	check("browser given", isinstance(session.browser, chatweb.NvdaBrowser) and session.browser.dialog is window)
	session.webFound = websearch.Found("rain")
	session.webFound.pages = [websearch.Page(1, "https://a.example/rain", "a.example", "Rain", "Rain today."),
		websearch.Page(2, "https://b.example/", "b.example", "B", "Sun.")]
	opened = []
	window._openAddress = opened.append
	window.message.SetValue("open source 2")
	window.send()
	check("open source", opened == ["https://b.example/"] and said[-1] == "Opening source 2, b.example, in your browser.",
		(opened, said[-1:]))
	window.message.SetValue("open source 7")
	window.send()
	check("no source 7", len(opened) == 1 and "no source 7" in said[-1], said[-1:])
	check("no turn for it", "open source" not in window.conversation.GetValue())
	# A file named in words: one found is attached; of several, the one chosen.
	locked = os.path.join(folder, "docs", "Locked report.pdf")
	docbuild.lockedPdf(locked, user="secret")
	found[:] = [("Garden plan.docx", "Documents", "today", garden), ("Locked report.pdf", "Documents", "today", locked)]
	window.message.SetValue("attach the report")
	window.send()
	check("several offered", choices and len(choices[-1][1]) == 2, choices)
	pump(lambda: not session.busy())
	check("chosen attached", any(item.name == "Locked report.pdf" for item in session.files), [f.name for f in session.files])
	check("password asked once", passwords == ["Locked report.pdf"], passwords)
	found[:] = []
	window.message.SetValue("attach my tax return")
	window.send()
	check("none found", said[-1].startswith("No document with tax return in its name"), said[-1])
	# Delete in the list takes the selected file away.
	count = len(session.files)
	window.filesList.SetSelection(0)
	key(window, wx.WXK_DELETE, focus=window.filesList)
	check("delete takes away", len(session.files) == count - 1 and said[-1].startswith("Took ") and
		"not changed on your computer" in said[-1], said[-1])
	check("list renumbered", window.filesList.GetStrings()[0].startswith("1. "), window.filesList.GetStrings())
	key(window, ord("N"), control=True)
	check("new chat drops files", not session.files and window.filesList.GetStrings() == [chatui.noFilesItem()])

	# Close with something unsaved: Cancel stays, Yes saves and closes.
	window.message.SetValue("one more")
	window.send()
	pump(lambda: not session.busy())
	answers[:] = ["cancel"]
	check("cancel stays", window.close() is False and not closed)
	answers[:] = ["yes"]
	check("yes closes", window.close() is True and closed == [True])
	check("saved at close", session.conversation.saved and os.path.isfile(session.conversation.path))
	pump(lambda: False, 0.2)

	# A private chat (Group 8b, idea 19): the check box and the words, no question about saving, and nothing left.
	from visionClaw.claw import chatprivate
	session.newChat()
	keepAnswers, closed[:], asked[:] = [False, True], [], []
	kept = []

	def askKeep(parent):
		kept.append("keep?")
		return keepAnswers.pop(0)

	window = chatui.ChatDialog(
		None, session, voice=voice, names=["Notepad"], onModel=chosen.append, onClosed=lambda: closed.append(True),
		message=said.append, askSave=askSave, askKeep=askKeep, openPage=lambda html, title: pages.append((html, title)),
		copy=copied.append, recycle=recycle, **standIns)
	check("private: off at first", not window.privateBox.GetValue() and window.privateBox.GetLabel() == "Pr&ivate chat (nothing of it is kept)")

	def tick(value):
		window.privateBox.SetValue(value)
		event = wx.CommandEvent(wx.EVT_CHECKBOX.typeId, window.privateBox.GetId())
		window.privateBox.GetEventHandler().ProcessEvent(event)

	tick(True)
	check("private: on, said", session.private and said[-1] == chatprivate.ON_TEXT, said[-1])
	check("private: the title", window.GetTitle() == "VisionClaw chat, private", window.GetTitle())
	window.message.SetValue("is this chat private?")
	window.send()
	check("private: asked about", said[-1] == chatprivate.ALREADY_ON and session.conversation.empty(), said[-1])
	window.message.SetValue("Tell me about axolotls")
	window.send()
	pump(lambda: not session.busy())
	key(window, ord("S"), control=True)
	check("private: save asks", kept == ["keep?"] and said[-1] == chatprivate.NOT_KEPT and session.conversation.path is None, said[-1])
	window.message.SetValue("make this an ordinary chat")
	window.send()
	check("private: off in words", not session.private and not window.privateBox.GetValue() and said[-1] == chatprivate.OFF_TEXT
		and window.GetTitle() == "VisionClaw chat", said[-1])
	answers[:] = ["cancel"]
	window.message.SetValue("start a private chat")
	window.send()
	check("private: the ordinary chat is asked about first", asked == ["save?"] and not session.private and
		not session.conversation.empty())
	answers[:] = ["no"]
	window.message.SetValue("start a private chat")
	window.send()
	check("private: a new one", session.private and window.privateBox.GetValue() and session.conversation.empty()
		and said[-1].startswith(chatprivate.NEW_TEXT), said[-1])
	window.message.SetValue("Tell me about axolotls")
	window.send()
	pump(lambda: not session.busy())
	key(window, ord("N"), control=True)
	check("private: a new one without a question", len(asked) == 2 and session.private and session.conversation.empty()
		and said[-1] == chatprivate.GONE_NEW, (asked, said[-1]))
	window.message.SetValue("Tell me about axolotls again")
	window.send()
	pump(lambda: not session.busy())
	# wx's timers need a running event loop, which a test has not: what is said later is written down here.
	later, callLater = [], wx.CallLater
	wx.CallLater = lambda ms, fn, *args: later.append((ms, fn, args))
	try:
		check("private: closes without a question", window.close() is True and closed == [True] and len(asked) == 2, asked)
	finally:
		wx.CallLater = callLater
	check("private: forgotten", session.conversation.empty() and not session.private)
	check("private: said after closing", [(ms, args) for ms, _fn, args in later] == [(chatui.CLOSED_MS, (chatprivate.CLOSED,))], later)
	check("private: no file", not any("axolotl" in name.lower() for _p, _f, names in os.walk(folder) for name in names))

	# Nothing of the chat in VisionClaw's log.
	debuglog.log("test", "AFTER-THE-WINDOW")
	logText = open(debuglog.path(), encoding="utf-8").read()
	for word in ("Hello there", "garden", "joke", "count", "Greetings", "volcanoes", "Rain barrel", "tax return",
			"secret", "axolotl"):
		check("not in the log", word.lower() not in logText.lower(), word)
	check("log works", "AFTER-THE-WINDOW" in logText)
finally:
	debuglog.stop()
	shutil.rmtree(folder, ignore_errors=True)

if failures:
	print("\n".join(failures))
	print(f"{len(failures)} failed")
	sys.exit(1)
print("OK")
