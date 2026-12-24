# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Going on in the VisionClaw chat from the description window and from the Ask window (Group 8b, idea 15 of
docs/PLAN-chatbot.md), with a scripted model, a stand-in for NVDA's OCR and pictures the test draws:
- the words that mean the button, by plain code, on the set to write from, and that no known or older evaluation request
  and no message of another chat set is taken (chatfrom.wish);
- what is carried, by plain code: a description with its questions and answers, a request with its answer, a request made in
  the chat itself, a request that was stopped (chatfrom.fromDescription, fromTask);
- whole turns through the chat's Session: the picture attached from memory or from its file, the turns in their order, the
  sentence said once; a question about the picture asked right after goes to the model with the picture; "save that" means
  the description; the picture that cannot be attached; the same request not carried twice; refused while the chat answers
  or a request runs, with nothing added; a new chat forgets it; a name taken already;
- the two windows with the real wxPython: the button and its key, the typed words handed on, the words that mean the button,
  the window closed only where it went on;
- nothing of any of it in VisionClaw's log, no picture written to a file.
No model is run and nothing is shown on the screen. The plugin's own part is tested in tests/test_nvda_stub.py.

  python tests/test_chatfrom.py
"""
import builtins
import glob
import json
import os
import shutil
import sys
import tempfile
import threading
import types

import harness  # noqa: F401

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

from PIL import Image, ImageDraw  # noqa: E402

from visionClaw import chattools  # noqa: E402
from visionClaw.claw import busy, chat, chatdo, chatdocs, chatfrom, chatpics, debuglog  # noqa: E402
from visionClaw.claw import runtime as runtimeModule  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw import task as taskModule  # noqa: E402
from visionClaw.claw.catalog import VISION  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
failures = []


def check(name, condition, detail=""):
	if not condition:
		failures.append(f"{name}: {detail}")


def load(name):
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as handle:
		return json.load(handle)


# --- The words that mean the button ---

for case in load("chat-from")["items"]:
	check(f"wish {case['message']!r}", chatfrom.wish(case["message"]) == case["expect"], chatfrom.wish(case["message"]))
for text in ("", None, "   ", "...", "chat", "the chat", "continue in"):
	check(f"no wish {text!r}", not chatfrom.wish(text))

# No request VisionClaw knows, and no message of another set for the chat, is taken for it.
taken = []
for path in sorted(glob.glob(os.path.join(HERE, "eval", "*.json"))):
	name = os.path.basename(path)[:-5]
	if name.startswith("chat-from"):
		continue
	with open(path, encoding="utf-8") as handle:
		data = json.load(handle)

	def walk(value):
		if isinstance(value, dict):
			for key, one in value.items():
				if key in ("request", "message", "say", "text") and isinstance(one, str):
					if chatfrom.wish(one):
						taken.append((name, one))
				else:
					walk(one)
		elif isinstance(value, list):
			for one in value:
				if isinstance(one, str):
					if chatfrom.wish(one):
						taken.append((name, one))
				else:
					walk(one)
	walk(data)
check("no other request taken", not taken, taken)

# --- What is carried ---

told = chatfrom.fromDescription("the window", "A window with **two** buttons.", [("Which is on the left?", "Cancel is.")])
check("description's turns", told.turns == [
	("Describe the window.", "A window with **two** buttons.", ""), ("Which is on the left?", "Cancel is.", "")], told.turns)
check("described without what", chatfrom.fromDescription("", "A cat.", []).turns[0][0] == "Describe the picture.")
unfinished = chatfrom.fromDescription("the screen", "", [])
check("no description, no turn", unfinished.turns == [], unfinished.turns)

done = taskModule.Task("make nvda speak faster")
done.setState(taskModule.DONE, "Finished.")
done.answer = "The rate is now 60; it was 50."
carried = chatfrom.fromTask(done)
check("request's turn", carried.turns[0][:2] == ("make nvda speak faster", "The rate is now 60; it was 50."), carried.turns)
check("request's note", carried.turns[0][2].startswith("(VisionClaw ") and "60" in carried.turns[0][2]
	and carried.turns[0][2] != carried.turns[0][1], carried.turns)
stopped = taskModule.Task("read the page")
stopped.setState(taskModule.CANCELLED, "Stopped.")
check("a stopped request says so", chatfrom.fromTask(stopped).turns[0][1] == chatfrom.STOPPED, chatfrom.fromTask(stopped).turns)
failed = taskModule.Task("read the page")
failed.setState(taskModule.FAILED, "The model did not start.")
check("a failed request says so", chatfrom.fromTask(failed).turns[0][1] == chatfrom.FAILED, chatfrom.fromTask(failed).turns)
check("no request yet", chatfrom.fromTask(None).turns == [])
own = taskModule.Task("lower the volume")
own.fromChat = True
own.answer = "Done."
own.setState(taskModule.DONE, "Finished.")
check("a request of the chat's own is in it already", chatfrom.fromTask(own).turns == [], chatfrom.fromTask(own).turns)

# --- Whole turns ---

SEES = [{"kind": "model", "name": "a.gguf"}, {"kind": "mmproj", "name": "p.gguf"}]
EVERYDAY = {"id": "qwen9", "role": VISION, "name": "Qwen3.5 9B", "quant": "Q4_K_M", "small": False, "file": "a.gguf",
	"files": SEES}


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
	inChat = runtimeModule.ModelRuntime.inChat
	inHardCase = runtimeModule.ModelRuntime.inHardCase
	noting = runtimeModule.ModelRuntime.noting

	def __init__(self, models):
		self.catalog = models
		self._settings = lambda: {"visionModel": "qwen9", "coderModel": "qwen9"}
		self._local = threading.local()
		self.calls = []
		self.gate = None

	def contextCeiling(self, role):
		return None

	def gemmaThinking(self):
		return "follow"

	def loaded(self, role):
		return True

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		self.calls.append([dict(m) for m in messages])
		if self.gate is not None:
			self.gate.wait(10)
		answer = "The dog is brown."
		if onText is not None:
			onText(answer)
		return answer


class Speaker:
	def __init__(self, cancel, onFirst):
		self.onFirst = onFirst

	def feed(self, text):
		if text:
			self.onFirst()

	def flush(self):
		pass


def textOf(message):
	content = message["content"]
	if isinstance(content, list):
		return " ".join(part.get("text", "") for part in content if isinstance(part, dict))
	return content


def hasPicture(message):
	content = message["content"]
	return isinstance(content, list) and any(part.get("type") == "image_url" for part in content if isinstance(part, dict))


def drawing(size=(640, 400)):
	image = Image.new("RGB", size, (250, 250, 250))
	draw = ImageDraw.Draw(image)
	draw.rectangle((60, 60, 300, 300), fill=(120, 80, 40))
	return image


OCR_LINES = [[{"x": 20, "y": 330, "width": 160, "height": 30, "text": "PRIVATEWORD"},
	{"x": 190, "y": 330, "width": 90, "height": 30, "text": "Rex"}]]
folder = tempfile.mkdtemp(prefix="vc-chatfrom-")
try:
	debuglog.start(os.path.join(folder, "logs"), debuglog.DETAILED)
	work = os.path.join(folder, "work")
	runtime = Runtime(Models([EVERYDAY]))
	said = []
	plugin = types.SimpleNamespace(
		models=runtime.catalog, runtime=runtime, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(),
		dataDir=folder, workDir=work, clawTask=None, orchestrator=None, skills=None, _speakingCancel=None)

	def newSession():
		made = chattools.Session(
			plugin, said.append, lambda cancel, onFirst: Speaker(cancel, onFirst), lambda f, *a: f(*a), model="")
		made.ocr = lambda image, cancel=None: OCR_LINES
		return made

	def carry(session, what):
		ended = []
		refused = session.carry(what, ended.append, after=0)
		if not refused:
			session.thread.join(20)
			check("carry ended", not session.busy() and len(ended) == 1, ended)
		return refused

	def ask(session, message):
		shown, ended = [], []
		refused = session.send(message, "auto", shown.append, ended.append)
		if refused:
			return refused
		session.thread.join(30)
		check("turn ended", not session.thread.is_alive(), message)
		return "".join(shown)

	# A description with its picture and one question: the turns in order, the picture attached, one sentence said.
	session = newSession()
	picture = drawing()
	described = chatfrom.fromDescription(
		"the window", "A photo of a dog on a PRIVATEDESCRIPTION lawn.", [("Is it wet?", "The PRIVATEANSWER grass looks wet.")],
		image=picture)
	check("carried", carry(session, described) == "")
	turns = session.conversation.turns
	check("turns", [(turn.role, turn.state) for turn in turns] == [
		(chat.VISIONCLAW, chat.DONE), (chat.YOU, chat.DONE), (chat.VISIONCLAW, chat.DONE), (chat.YOU, chat.DONE),
		(chat.VISIONCLAW, chat.DONE)], [(turn.role, turn.state) for turn in turns])
	check("in their order", [turn.text for turn in turns[1:]] == [
		"Describe the window.", "A photo of a dog on a PRIVATEDESCRIPTION lawn.", "Is it wet?",
		"The PRIVATEANSWER grass looks wet."], [turn.text for turn in turns])
	first = turns[0].text
	check("where it is from", first.startswith("Continued from the description window") and "can be wrong" in first, first)
	check("the picture is said", "640 by 400 pixels" in first and "2 words" in first, first)
	check("said once", said == [first], said)
	check("one file attached", [item.name for item in session.files] == ["the picture you had described"],
		[item.name for item in session.files])
	check("in memory only", not os.path.exists(session.files[0].path) and session.files[0].doc.info.get("image") is not None,
		session.files[0].path)
	check("the chat's title", session.conversation.title and "window" in session.conversation.title.lower(), session.conversation.title)
	check("not saved yet", session.conversation.saved is False)

	# The next question is about that picture, with the description and the earlier answer before it.
	runtime.calls.clear()
	answer = ask(session, "what colour is the dog?")
	check("asked with the picture", runtime.calls and hasPicture(runtime.calls[-1][-1]), len(runtime.calls))
	sent = [textOf(message) for message in runtime.calls[-1]]
	check("the model reads what was said before", any("PRIVATEDESCRIPTION" in text for text in sent)
		and any("PRIVATEANSWER" in text for text in sent), sent)
	check("the description is the model's own turn", any(
		message["role"] == "assistant" and "PRIVATEDESCRIPTION" in textOf(message) for message in runtime.calls[-1]))
	check("the answer", "The dog is brown." in answer, answer)

	check("the picture named once", answer.startswith("Read from the picture you had described by the model:"), answer)

	# What is asked next is about the picture, as in the description window, also where nobody named the thing before; a
	# question about something else is not.
	for message in ("what colour is the door?", "what's on the left?", "is anyone smiling?", "can you see any cars?",
			"what is on the lawn?", "is there a fence?", "who is in it?"):
		way = chatdo.route(message, session.files, None, recentPicture=session.recentPicture)
		check(f"about the picture: {message}", way.kind == chatdo.PICTURE, way.kind)
	for message in ("how do I keep the lawn green?", "what is the capital of France?", "tell me a joke", "who wrote Dracula?",
			"what's the best way to wash the dog?"):
		way = chatdo.route(message, session.files, None, recentPicture=chatpics.Target(session.files[0]))
		check(f"not about the picture: {message}", way.kind != chatdo.PICTURE, way.kind)
	# A picture attached in the chat itself is asked about as before.
	attached = chatdocs.Attached("Door.png", chatpics.readPicture("Door.png", image=drawing(), name="Door.png"), 1)
	check("an attached picture as before", chatdo.route(
		"what colour is the door?", [attached], None, recentPicture=chatpics.Target(attached)).kind == chatdo.PICTURE and chatdo.route(
		"what colour is the sofa?", [attached], None, recentPicture=chatpics.Target(attached)).kind != chatdo.PICTURE)

	# The answer that "save that" and "put that in my email" mean is the description, not the sentence about attaching.
	session = newSession()
	carry(session, chatfrom.fromDescription("the photo", "A quiet beach.", [], image=drawing()))
	check("the last answer is the description", session.conversation.lastAnswer().text == "A quiet beach.",
		session.conversation.lastAnswer().text)
	check("save that", chatdo.route("save that as a word document", session.files, None).kind == chatdo.SAVE)

	# A second picture gets a name of its own, and the newest is the one meant.
	carry(session, chatfrom.fromDescription("the photo", "A cat asleep.", [], image=drawing((300, 200))))
	check("names", [item.name for item in session.files] == ["the picture you had described", "the picture you had described 2"],
		[item.name for item in session.files])
	runtime.calls.clear()
	ask(session, "what is in this picture?")
	check("the newest picture", session.recentPicture is not None and session.recentPicture.item is session.files[1])

	# Described from a file: the file itself is attached, with its own name.
	path = os.path.join(folder, "Beach.png")
	drawing((500, 300)).save(path)
	session = newSession()
	carry(session, chatfrom.fromDescription("the picture file", "A beach.", [], image=drawing(), path=path))
	check("the file itself", [item.name for item in session.files] == ["Beach.png"] and session.files[0].path == path,
		[(item.name, item.path) for item in session.files])
	check("its size", "500 by 300 pixels" in session.conversation.turns[0].text, session.conversation.turns[0].text)
	# The same file again: it is there already, and what was said about it is carried all the same.
	carry(session, chatfrom.fromDescription("the picture file", "A beach at noon.", [], image=drawing(), path=path))
	check("attached once", len(session.files) == 1, [item.name for item in session.files])
	check("carried all the same", session.conversation.lastAnswer().text == "A beach at noon.")
	check("that picture is meant", session.recentPicture is not None and session.recentPicture.item is session.files[0])
	# A file that is gone by now: the picture VisionClaw still has in memory.
	session = newSession()
	carry(session, chatfrom.fromDescription("the picture file", "A beach.", [], image=drawing(),
		path=os.path.join(folder, "gone.png")))
	check("from memory where the file is gone", [item.name for item in session.files] == ["the picture you had described"],
		[item.name for item in session.files])

	# No room for another file: what was said is carried, and why the picture is not is said.
	session = newSession()
	for number in range(chatdocs.MAX_FILES):
		doc = chatpics.readPicture(f"p{number}", image=drawing((40, 40)), name=f"p{number}")
		session.files.append(chatdocs.Attached("", doc, number + 1))
	carry(session, chatfrom.fromDescription("the photo", "One too many.", [], image=drawing()))
	check("not attached", len(session.files) == chatdocs.MAX_FILES)
	check("why", "was not attached" in session.conversation.turns[0].text, session.conversation.turns[0].text)
	check("the words are there", session.conversation.lastAnswer().text == "One too many.")

	# Only a picture, its description never finished.
	session = newSession()
	carry(session, chatfrom.fromDescription("the screen", "", [], image=drawing()))
	check("picture alone", len(session.files) == 1 and len(session.conversation.turns) == 1, len(session.conversation.turns))

	# A request of the Ask window: its words, its answer, and a note for the model that VisionClaw did it.
	session = newSession()
	said.clear()
	check("request carried", carry(session, chatfrom.fromTask(done)) == "")
	turns = session.conversation.turns
	check("request's turns", [turn.text for turn in turns[1:]] == ["make nvda speak faster", "The rate is now 60; it was 50."],
		[turn.text for turn in turns])
	check("from the Ask window", turns[0].text.startswith("Continued from the Ask VisionClaw window") and said == [turns[0].text],
		(turns[0].text, said))
	runtime.calls.clear()
	ask(session, "tell me a joke about being fast")
	check("the model is told VisionClaw did it", any(textOf(message).startswith("(VisionClaw ") and "60" in textOf(message)
		for message in runtime.calls[-1] if message["role"] == "assistant"), [textOf(m) for m in runtime.calls[-1]])
	# The same request again is there already: nothing is added, and nothing is said.
	before, said[:] = len(session.conversation.turns), []
	check("not twice", carry(session, chatfrom.fromTask(done)) == "" and len(session.conversation.turns) == before, len(turns))
	check("nothing said for nothing", said == [], said)
	# A new chat has none of it, so there it is carried again.
	session.newChat()
	carry(session, chatfrom.fromTask(done))
	check("carried into a new chat", len(session.conversation.turns) == 3, len(session.conversation.turns))
	# No request yet: the chat as it is.
	session = newSession()
	said.clear()
	check("nothing to carry", carry(session, chatfrom.fromTask(None)) == "" and session.conversation.empty() and not said, said)
	# What was typed and not sent is said to be in the Message box.
	carry(session, chatfrom.fromTask(None, typed="and what about the voice"))
	check("typed words are said", said and "Message box" in said[-1] and "Enter" in said[-1], said)
	check("typed words are no turn", session.conversation.empty(), [turn.text for turn in session.conversation.turns])

	# Refused with nothing added: a request that still runs, and a chat that still answers.
	session = newSession()
	plugin.clawTask = taskModule.Task("still running")
	check("a request runs", session.mayCarry() == chattools.busyRequest()
		and carry(session, chatfrom.fromTask(done)) == chattools.busyRequest(), session.mayCarry())
	check("nothing added", session.conversation.empty() and not session.files)
	plugin.clawTask = None
	runtime.gate = threading.Event()
	session.send("hello", "auto", lambda text: None, lambda turn: None)
	check("the chat answers", session.mayCarry() == chattools.busyChat()
		and carry(session, chatfrom.fromTask(done)) == chattools.busyChat())
	runtime.gate.set()
	session.thread.join(20)
	runtime.gate = None
	check("free again", session.mayCarry() == "")

	# Nothing of it is in VisionClaw's log, and no picture was written.
	written = ""
	for path_ in glob.glob(os.path.join(folder, "logs", "**", "*"), recursive=True):
		if os.path.isfile(path_):
			with open(path_, encoding="utf-8", errors="replace") as handle:
				written += handle.read()
	for private in ("PRIVATEDESCRIPTION", "PRIVATEANSWER", "PRIVATEWORD", "quiet beach", "speak faster", "you had described"):
		check(f"not in the log: {private}", private not in written)
	left = [name for _root, _dirs, names in os.walk(folder) for name in names if name.endswith((".png", ".jpg", ".jpeg"))]
	check("no picture written", left == ["Beach.png"], left)
finally:
	debuglog.stop() if hasattr(debuglog, "stop") else None
	shutil.rmtree(folder, ignore_errors=True)

# --- The two windows ---

try:
	import wx
except ImportError:
	wx = None
if wx is not None:
	_quiet = lambda *args, **kwargs: None  # noqa: E731
	sys.modules["logHandler"] = types.SimpleNamespace(log=types.SimpleNamespace(
		debug=_quiet, debugWarning=_quiet, info=_quiet, warning=_quiet, error=_quiet, exception=_quiet))
	gui = types.ModuleType("gui")
	gui.mainFrame = types.SimpleNamespace(prePopup=_quiet, postPopup=_quiet)
	gui.messageBox = lambda *args, **kwargs: wx.NO
	sys.modules["gui"] = gui
	spokenUi = []
	sys.modules["ui"] = types.SimpleNamespace(message=spokenUi.append)
	sys.modules.setdefault("api", types.ModuleType("api"))
	from visionClaw import clawui, dialogs  # noqa: E402
	app = wx.App(False)

	def buttons(window):
		return [child for child in window.GetChildren() if isinstance(child, wx.Button)]

	def labels(window):
		return [button.GetLabel() for button in buttons(window)]

	def keysOf(window):
		"""The Alt keys of a window's labels and buttons: each may be used once."""
		found = []
		for child in window.GetChildren():
			label = child.GetLabel() if isinstance(child, (wx.Button, wx.StaticText, wx.CheckBox)) else ""
			at = label.replace("&&", "").find("&")
			if at >= 0:
				found.append(label.replace("&&", "")[at + 1].lower())
		return found

	def press(window, label):
		button = next(one for one in buttons(window) if one.GetLabel() == label)
		event = wx.CommandEvent(wx.wxEVT_BUTTON, button.GetId())
		event.SetEventObject(button)
		button.ProcessEvent(event)

	CONTINUE = "Contin&ue in chat"
	# The Ask window: the button after Send, with a key of its own; what is typed goes with it.
	asked, sent = [], []

	def onward(answer):
		def run(typed):
			asked.append(typed)
			return answer
		return run

	class Voice:
		def ready(self):
			return True

		def listening(self):
			return False

		def downloading(self):
			return False

		def stop(self):
			pass

	window = clawui.AskDialog(None, lambda request, reasoning: sent.append(request), lastTask=done, voice=Voice(),
		onContinue=onward(False))
	check("ask buttons", labels(window) == ["Speak your request (&V)", "Attac&h files...", "&Send", CONTINUE, "&Close"], labels(window))
	closed = []
	window.Destroy = lambda destroy=window.Destroy: (closed.append(True), destroy())
	check("ask keys", len(keysOf(window)) == len(set(keysOf(window))), keysOf(window))
	window.request.SetValue("  and the voice too ")
	press(window, CONTINUE)
	check("typed words handed on", asked == ["and the voice too"], asked)
	check("the window stays where it did not go on", closed == [] and window.request.GetValue().strip() == "and the voice too")
	window._close()
	window = clawui.AskDialog(None, lambda request, reasoning: sent.append(request), onContinue=onward(True))
	asked.clear()
	closed = []
	window.Destroy = lambda destroy=window.Destroy: (closed.append(True), destroy())
	window.request.SetValue("continue this in the chat")
	window._send()
	check("the words mean the button", asked == [""] and sent == [], (asked, sent))
	check("the window closed", closed == [True], closed)
	window = clawui.AskDialog(None, lambda request, reasoning: sent.append(request), onContinue=onward(True))
	window.request.SetValue("make nvda speak faster")
	window._send()
	check("any other request goes its way", sent == ["make nvda speak faster"] and asked == [""], (sent, asked))
	# Without the chat behind it, as before: no button, and the words are a request like any other.
	window = clawui.AskDialog(None, lambda request, reasoning: sent.append(request))
	check("no button without it", CONTINUE not in labels(window), labels(window))
	window.request.SetValue("continue in chat")
	window._send()
	check("sent as before", sent[-1] == "continue in chat", sent)

	# The description window.
	asked.clear()
	questions = []
	window = dialogs.ResultDialog(None, "A dog.", onAsk=lambda question, dialog: questions.append(question),
		onContinue=lambda typed, dialog: asked.append(typed))
	check("description buttons", labels(window) == ["As&k", "&Copy", CONTINUE, "C&lose"], labels(window))
	check("description keys", len(keysOf(window)) == len(set(keysOf(window))), keysOf(window))
	window.question.SetValue(" what breed is it ")
	press(window, CONTINUE)
	check("the typed question handed on", asked == ["what breed is it"] and questions == [], (asked, questions))
	window.question.SetValue("let's talk about this in the chat")
	window.ask()
	check("the words mean the button there too", asked == ["what breed is it", ""] and questions == [], (asked, questions))
	window.question.SetValue("what is the chat about")
	window.ask()
	check("a question is a question", questions == ["what is the chat about"] and len(asked) == 2, (questions, asked))
	window.Destroy()
	plain = dialogs.ResultDialog(None, "A dog.", onAsk=lambda question, dialog: questions.append(question))
	check("no button without it there", CONTINUE not in labels(plain), labels(plain))
	plain.Destroy()
	# A description still being written: the window that opens with its first sentence has the button too.
	streamed = dialogs.StreamingResult(lambda: None, lambda question, dialog: None, None, lambda typed, dialog: None)
	check("streamed window is given it", streamed._onContinue is not None)
else:
	print("wxPython is not installed; the windows were skipped.")

print(f"{len(failures)} failed")
for line in failures:
	print("FAIL", line)
if not failures:
	print("OK")
sys.exit(1 if failures else 0)
