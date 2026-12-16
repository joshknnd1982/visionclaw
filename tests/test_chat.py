# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The VisionClaw chat as plain code (claw/chat.py) and its turns with a scripted model (chattools.Session), Phase 1 of
docs/PLAN-chatbot.md:
- what kind of message it is, and the title made from the first one;
- the budget: the shares of the context, which earlier turns are read whole, the messages the model is given, the
  system prompt the same from turn to turn, what plain code added never sent back as the model's;
- notes in place of turns that no longer fit, kept only where every number and name stands in those turns;
- the check of an answer: about the computer only, never a story, a role play or a subject;
- the answer made ready to be spoken: a table and a block of code said in one sentence, marks left out, the same in
  pieces as whole;
- the chat's instructions hold no word that restricts what the user may talk about (the owner, 2026-12-15: "no
  policing. no treating the user like a kid");
- the model chosen in the chat answers every question of it, an abliterated one too, also where VisionClaw picks the
  models; the answer is kept exactly as the model wrote it; stopping; one thing at a time; a model that is gone;
- nothing of a chat is written to VisionClaw's log, while another thread's lines are, and the Log setting is not
  changed (debuglog.quiet(), the plan, 4.7); a status update of the chat is not written either.
No model is run and nothing is installed.

  python tests/test_chat.py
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

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

from visionClaw import chattools  # noqa: E402
from visionClaw.claw import busy, debuglog, mdpage, prompts, reading  # noqa: E402
from visionClaw.claw import chat  # noqa: E402
from visionClaw.claw import runtime as runtimeModule  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw.catalog import VISION  # noqa: E402

failures = []


def check(name, condition, detail=""):
	if not condition:
		failures.append(f"{name}: {detail}")


# --- What kind of message it is ---

for text, kind in (
		("new chat", chat.NEW_CHAT), ("Please start a new conversation.", chat.NEW_CHAT), ("clear this chat", chat.NEW_CHAT),
		("save this chat", chat.SAVE), ("ok, save the conversation now", chat.SAVE),
		("read the last answer again", chat.READ_LAST), ("say that again", chat.READ_LAST), ("repeat your reply", chat.READ_LAST),
		("stop", chat.STOP), ("be quiet", chat.STOP),
		("show my saved chats", chat.SAVED_LIST), ("which chats did I save?", chat.SAVED_LIST),
		("how fast was the last answer", chat.SPEED), ("tokens per second?", chat.SPEED),
		("tell me a joke", chat.TALK), ("save this chat and tell me a joke", chat.TALK),
		("write a story where the hero says stop", chat.TALK), ("how do I save a file in Word?", chat.TALK),
		("what is a new chat in Discord?", chat.TALK), ("", chat.TALK)):
	got = chat.wish(text)[0]
	check("wish", got == kind, f"{text!r} gave {got}, not {kind}")
check("open saved", chat.wish("open my chat about the garden pond") == (chat.OPEN_SAVED, "the garden pond"),
	chat.wish("open my chat about the garden pond"))
check("title", chat.titleOf("Tell me about the history of braille in France, please") == "History of braille in France",
	chat.titleOf("Tell me about the history of braille in France, please"))
check("title, nothing telling", chat.titleOf("hi") == "Hi", chat.titleOf("hi"))
check("title, first sentence only", chat.titleOf("Tell me about braille. My wifi password is: Sunny-Day-42") == "Braille",
	chat.titleOf("Tell me about braille. My wifi password is: Sunny-Day-42"))
check("title, no secret", "hunter2" not in chat.titleOf("my password is: hunter2, remember it"),
	chat.titleOf("my password is: hunter2, remember it"))
check("title, a number whole", chat.titleOf("What is 3.5 times 2?") == "3.5 times 2", chat.titleOf("What is 3.5 times 2?"))

# --- The budget ---

for room in (4096, 16384, 131072):
	total = sum(reading.chatShare(kind, room) for kind in reading.CHAT_SHARES)
	check("shares fit", total <= room, f"{total} of {room}")
check("unused shares go to the turns",
	reading.chatShare(reading.CHAT_TURNS, 10000, unused=(reading.CHAT_DIGESTS, reading.CHAT_PASSAGES))
	> reading.chatShare(reading.CHAT_TURNS, 10000))
check("room of unknown size", chat.room(None) == chat.DEFAULT_ROOM and chat.room(None, {"maxContext": 32768}) == 32768)


def talk(conversation, pairs):
	for asked, answer in pairs:
		conversation.add(chat.YOU, asked)
		conversation.add(chat.VISIONCLAW, answer)


conversation = chat.Conversation()
talk(conversation, [(f"Question {n} about the moon", f"Answer {n}: the moon is 384,400 kilometres away. " * 30) for n in range(12)])
chosen, left = chat.kept(conversation, 4096)
check("newest turns kept", chosen and chosen[-1][0] == len(conversation.turns) - 2, chosen and chosen[-1][0])
check("older turns left", left and left[0][0] == 0 and len(chosen) + len(left) == 12, (len(chosen), len(left)))
used = sum(chat._tokens(group[1].text) + chat._tokens(group[2].text) + 8 for group in chosen)
check("within the share", used <= chat.turnsShare(4096) or len(chosen) == 1, used)
everything, none = chat.kept(conversation, 131072)
check("all kept where there is room", len(everything) == 12 and not none)

long = chat.Conversation()
talk(long, [("Write me a long essay", "word " * 6000)])
one, _left = chat.kept(long, 4096)
check("one long answer still read", len(one) == 1)

system = prompts.chatting()
small = chat.Conversation()
talk(small, [("What is NVDA?", "NVDA is a free screen reader.")])
small.turns[-1].added = chat.NOTHING_CHANGED
first = chat.messages(small, system, "Who makes it?", "", 16384)
check("system first", first[0] == {"role": "system", "content": system}, first[0])
check("history in order", [m["role"] for m in first] == ["system", "user", "assistant", "user"], [m["role"] for m in first])
check("added not sent back", chat.NOTHING_CHANGED not in first[2]["content"], first[2])
check("new message last", first[-1]["content"] == "Who makes it?", first[-1])
with_extra = chat.messages(small, system, "Who makes it?", chat.extraText(["You like short answers."], "Follow the skill x."), 16384)
check("extra after the message", with_extra[-1]["content"].startswith("Who makes it?\n\n") and "short answers" in with_extra[-1]["content"])
talk(small, [("Who makes it?", "NV Access makes it.")])
second = chat.messages(small, system, "Since when?", "", 16384)
check("same system prompt from turn to turn", second[0] == first[0])
check("the user's words as written", any(m["content"] == "What is NVDA?" for m in second))
failed = chat.Conversation()
failed.add(chat.YOU, "hello")
failed.add(chat.VISIONCLAW, "", chat.FAILED)
check("a message without an answer is no group", failed.groups() == [])

# --- Notes in place of old turns ---

group = left[0]
check("toNote: the oldest", chat.toNote(conversation, 4096) == group)
check("note made up", chat.checkedNote("The moon is 999 kilometres away, said Galileo.", group) is None)
good = chat.checkedNote("The user asked Question 0 about the moon; the answer said it is 384,400 kilometres away.", group)
check("note kept", good, good)
check("note longer than the turns", chat.checkedNote("x " * 3000, group) is None)
chat.addNote(conversation, group, good)
check("next note", chat.toNote(conversation, 4096) == left[1], chat.toNote(conversation, 4096))
noted = chat.messages(conversation, system, "And the sun?", "", 4096)
check("notes after the system prompt", noted[0]["content"].startswith(system) and good in noted[0]["content"])
check("worth noting", chat.worthNoting(group) and not chat.worthNoting((0, chat.Turn(chat.YOU, "hi"), chat.Turn(chat.VISIONCLAW, "hello"))))

# --- The check of an answer: the computer, never the subject ---

for message, answer, added in (
		("save this file to my desktop", "I have saved the file.", chat.NOTHING_CHANGED),
		("please turn on the wifi", "Done.", chat.NOTHING_CHANGED),
		("delete that document", "The document has been deleted.", chat.NOTHING_CHANGED),
		("write a story where I open the door and save the princess", "I opened the door. I have saved the princess.", ""),
		("let's play a game where you delete the dragon", "I have deleted the dragon!", ""),
		("how do I save a file?", "Press Control+S. I have saved many files that way.", ""),
		("tell me about the war", "I have changed my mind about nothing; here is the history.", ""),
		("save this file to my desktop", "I cannot do that from this chat.", "")):
	got = chat.checkAnswer(message, answer)
	check("checkAnswer", got == added, f"{message!r} / {answer!r} gave {got!r}")

# --- The answer made ready to be spoken ---

ANSWER = (
	"## Planets\n\nHere are **three** planets:\n\n- Mercury\n- Venus\n\n| Planet | Moons |\n|---|---|\n| Earth | 1 |\n"
	"| Mars | 2 |\n\nAnd code:\n\n```python\nprint(1)\nprint(2)\nprint(3)\n```\nThat is all.\n\n---\nThe end.")
whole = chat.spokenText(ANSWER)
check("heading marks", "##" not in whole and "Planets" in whole, whole)
check("bullets", "- Mercury" not in whole and "Mercury" in whole, whole)
check("table said", chat.TABLE_SAID.format(rows=3) in whole and "| Earth" not in whole, whole)
check("code said", chat.CODE_SAID.format(lines=3) in whole and "print(" not in whole, whole)
check("rule left out", "---" not in whole and "The end." in whole, whole)
for size in (1, 2, 3, 7):
	spoken = chat.Spoken()
	pieces = "".join(spoken.feed(ANSWER[at:at + size]) for at in range(0, len(ANSWER), size)) + spoken.finish()
	check(f"pieces of {size}", pieces.strip() == whole, f"{pieces!r}")
for text, heard in (
		("For $ax^2 + bx + c = 0$:\n\n$$x = \\frac{-b \\pm \\sqrt{b^2 - 4ac}}{2a}$$",
			"For $ax^2 + bx + c = 0$:\n\n" + chat.EQUATION_SAID),
		("Here:\n$$\nE = mc^2\n$$\nDone.", "Here:\n" + chat.EQUATION_SAID + "\nDone."),
		("\\[ a^2 + b^2 = c^2 \\]\nThat is Pythagoras.", chat.EQUATION_SAID + "\nThat is Pythagoras."),
		("$5 is the price.\nAnd $10 too.", "$5 is the price.\nAnd $10 too."),
		("Unclosed:\n$$\nx = 1", "Unclosed:\n" + chat.EQUATION_SAID)):
	check("equation said", chat.spokenText(text) == heard, repr(chat.spokenText(text)))
	spoken = chat.Spoken()
	inPieces = "".join(spoken.feed(char) for char in text) + spoken.finish()
	check("equation in pieces", inPieces.strip() == heard, repr(inPieces))

# --- The last answer as a page: everything escaped, only the marks of Markdown written as HTML ---

page = mdpage.page(
	"# Title\n\n<script>alert(1)</script> **bold** and [a link](https://example.org)\n\n| A | B |\n|---|---|\n| 1 | 2 |\n\n"
	"```\nx = <b>\n```\n\n$$\nE = mc^2\n$$\n\n- one\n- two\n\nPrice $5 and $10.")
check("page heading", "<h1>Title</h1>" in page, page)
check("page escapes", "<script>" not in page and "&lt;script&gt;" in page and "<b>\n" not in page, page)
check("page bold", "<strong>bold</strong>" in page, page)
check("page link as words", "<a " not in page and "https://example.org" in page, page)
check("page table", "<table>" in page and "<th>A</th>" in page and "<td>2</td>" in page, page)
check("page code", "<pre><code>x = &lt;b&gt;</code></pre>" in page, page)
check("page equation", "math: <code>E = mc^2</code>" in page, page)
check("page list", "<ul>" in page and "<li>two</li>" in page, page)
check("page prices", "Price $5 and $10." in page, page)

check("said", chat.said(chat.Turn(chat.VISIONCLAW, "# Hi\nthere")) == "VisionClaw: Hi\nthere", chat.said(chat.Turn(chat.VISIONCLAW, "# Hi\nthere")))

# --- No policing in the chat's instructions ---

RESTRICTING = (
	"refuse", "decline", "inappropriate", "appropriate", "harmful", "harm", "unsafe", "safety", "offensive", "disclaimer",
	"warn", "ethic", "moral", "illegal", "explicit", "sensitive", "policy", "policies", "not allowed", "forbidden",
	"avoid", "respectful", "polite", "family", "mature", "adult", "violence", "sexual", "controversial", "censor")
chatPrompt = (prompts.CHATTING + "\n" + system).lower()
for word in RESTRICTING:
	check("no restricting word", word not in chatPrompt, word)
check("the chat's part in the parts the user can rewrite", "chatting" in prompts.PARTS and prompts.DEFAULTS["chatting"] == prompts.CHATTING)
check("Markdown allowed in the chat", "markdown" in prompts.CHATTING.lower() and "markdown" in prompts.SPEAKING.lower())

# --- The log is quiet for the chat's thread alone ---

folder = tempfile.mkdtemp(prefix="vc-chat-")
try:
	debuglog.start(os.path.join(folder, "logs"), debuglog.DETAILED)
	ready, done = threading.Event(), threading.Event()

	def other():
		ready.wait(5)
		debuglog.log("other", "ANOTHER-THREAD-LINE")
		done.set()

	thread = threading.Thread(target=other)
	thread.start()
	with debuglog.quiet():
		check("quiet", debuglog.isQuiet() and not debuglog.on() and not debuglog.detailed())
		debuglog.log("chat", "PRIVATE-CHAT-WORDS")
		debuglog.detail("chat", "PRIVATE-CHAT-DETAIL")
		debuglog.error("chat", "PRIVATE-CHAT-ERROR", ValueError("PRIVATE-CHAT-FAULT"))
		ready.set()
		done.wait(5)
		with debuglog.quiet():
			debuglog.log("chat", "PRIVATE-NESTED")
		check("still quiet after a nested block", debuglog.isQuiet())
	thread.join(5)
	check("loud again", not debuglog.isQuiet() and debuglog.on())
	debuglog.log("after", "AFTER-THE-CHAT")
	check("the Log setting unchanged", debuglog.level() == debuglog.DETAILED, debuglog.level())
	text = open(debuglog.path(), encoding="utf-8").read()
	check("nothing of the chat in the log", "PRIVATE" not in text, text)
	check("another thread written", "ANOTHER-THREAD-LINE" in text, text)
	check("written after the chat", "AFTER-THE-CHAT" in text, text)

	# A status update of the chat's job is not written to the log, of any job while it runs.
	board = busy.Board(lambda text: None, lambda: 1)
	request = board.begin("working on your request", "PRIVATE-NOT-HERE")
	chatJob = board.begin("answering in the chat", "", private=True)
	check("board private", board.private())
	board._say("Still answering in the chat, PRIVATE-STATUS")
	board.end(chatJob, said=False)
	check("board loud again", not board.private())
	board._say("Still working on your request, STATUS-OF-A-REQUEST")
	board.end(request, said=False)
	board.close()
	text = open(debuglog.path(), encoding="utf-8").read()
	check("status of the chat not logged", "PRIVATE-STATUS" not in text, text)
	check("status of a request logged", "STATUS-OF-A-REQUEST" in text, text)
finally:
	debuglog.stop()
	shutil.rmtree(folder, ignore_errors=True)

# --- Turns with a scripted model ---

QWEN9 = {"id": "qwen9", "role": VISION, "name": "Qwen3.5 9B", "quant": "Q4_K_M", "small": False, "file": "a.gguf"}
ABLITERATED = {
	"id": "qwen9-abl", "role": VISION, "name": "Qwen3.5 9B abliterated", "quant": "Q4_K_M", "small": False, "abliterated": True,
	"file": "b.gguf"}
TINY = {"id": "qwen08", "role": VISION, "name": "Qwen3.5 0.8B", "quant": "Q4_K_M", "small": True, "suggest": False, "file": "c.gguf"}
PICKED = {"id": "qwen2", "role": VISION, "name": "Qwen3.5 2B", "quant": "Q4_K_M", "small": True, "file": "d.gguf"}


class Models:
	def __init__(self, entries):
		self.byId = {entry["id"]: entry for entry in entries}

	def get(self, ident):
		return self.byId.get(ident)

	def isInstalled(self, entry):
		return not entry.get("gone")

	def entries(self):
		return list(self.byId.values())

	def paths(self, entry):
		return [entry["file"]]

	def selected(self, role, preferred):
		return self.byId.get(preferred)


class Runtime:
	"""The real runtime's choice of model (entry, chatting, noting) with a scripted engine."""
	entry = runtimeModule.ModelRuntime.entry
	chatting = runtimeModule.ModelRuntime.chatting
	inChat = runtimeModule.ModelRuntime.inChat
	inHardCase = runtimeModule.ModelRuntime.inHardCase
	noting = runtimeModule.ModelRuntime.noting

	def __init__(self, models, settingsModel, script, ceiling=None):
		self.catalog = models
		self._settings = lambda: {"visionModel": settingsModel, "coderModel": settingsModel}
		self._local = threading.local()
		self.script = script
		self.ceilingTokens = ceiling
		self.calls = []
		self.gate = None

	def contextCeiling(self, role):
		return self.ceilingTokens

	def gemmaThinking(self):
		return "follow"

	def loaded(self, role):
		return True

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		entry = self.entry(role)
		self.calls.append((entry["id"], [dict(m) for m in messages], dict(options or {}), threading.current_thread().name))
		debuglog.log("engine", "PRIVATE-ENGINE-PROMPT " + messages[-1]["content"])
		answer = self.script(messages)
		for at in range(0, len(answer), 4):
			if self.gate is not None and at >= 8:
				self.gate.wait(5)
			if cancel is not None and cancel.is_set():
				return None
			if onText is not None:
				onText(answer[at:at + 4])
		speeds = getattr(self._local, "speeds", None)
		if speeds is not None:
			speeds.append(speedWords.measured(
				{"timings": {"predicted_n": 40, "predicted_ms": 1000, "prompt_n": 200, "prompt_ms": 500}, "answer": True},
				entry["name"], "the processor"))
		return answer


class Speaker:
	"""Speaks as the plugin's SentenceSpeaker does: nothing more once its cancel is set."""

	def __init__(self, cancel, onFirst):
		self.fed, self.onFirst, self.flushed, self.cancel = [], onFirst, False, cancel

	def feed(self, text):
		if text and not self.fed:
			self.onFirst()
		if not self.cancel.is_set():
			self.fed.append(text)

	def flush(self):
		self.flushed = True


class Recall:
	def __init__(self):
		self.asked = []

	def lines(self, consumer, words, program="", small=False, stores=(), given=None, keep=True):
		self.asked.append((words, small, keep))
		return [types.SimpleNamespace(text="You like short answers.")]


def plugin(models, runtime, folder):
	speakers = []
	said = []
	board = busy.Board(None, lambda: 0)
	thing = types.SimpleNamespace(
		models=models, runtime=runtime, board=board, speedsKept=speedWords.Kept(), dataDir=folder, clawTask=None,
		orchestrator=types.SimpleNamespace(recall=Recall()), skills=None, _speakingCancel=None)

	def speaker(cancel, onFirst):
		speakers.append(Speaker(cancel, onFirst))
		return speakers[-1]

	session = chattools.Session(thing, said.append, speaker, lambda f, *a: f(*a), model="")
	return thing, session, speakers, said


def run(session, message, reasoning="auto"):
	shown, ended = [], []
	refused = session.send(message, reasoning, shown.append, ended.append)
	if refused:
		return refused, shown, ended
	session.thread.join(10)
	check("turn ended", not session.thread.is_alive())
	return "", shown, ended


WRITTEN = "# Sure\n\nHere is a **table**:\n\n| A | B |\n|---|---|\n| 1 | 2 |\n\nAnything else?"
folder = tempfile.mkdtemp(prefix="vc-chat-")
logs = os.path.join(folder, "logs")
try:
	debuglog.start(logs, debuglog.DETAILED)
	models = Models([QWEN9, ABLITERATED, TINY, PICKED])
	runtime = Runtime(models, "qwen9", lambda messages: WRITTEN)
	thing, session, speakers, said = plugin(models, runtime, folder)

	# The settings' model, then an abliterated one chosen in the Model list, also where VisionClaw picked another.
	refused, shown, ended = run(session, "Make me a table, my secret is PRIVATE-MESSAGE")
	check("not refused", not refused, refused)
	check("settings' model", runtime.calls[-1][0] == "qwen9", runtime.calls[-1][0])
	turn = session.conversation.turns[-1]
	check("answer exactly as written", turn.text == WRITTEN and turn.state == chat.DONE, repr(turn.text))
	check("shown in pieces", "".join(shown) == WRITTEN, "".join(shown))
	check("onDone", ended == [turn])
	spokenSaid = "".join(speakers[-1].fed)
	check("spoken without marks", "#" not in spokenSaid and chat.TABLE_SAID.format(rows=2) in spokenSaid, spokenSaid)
	check("flushed", speakers[-1].flushed)
	check("system prompt", runtime.calls[-1][1][0]["content"] == prompts.chatting())
	check("memory read, not kept", thing.orchestrator.recall.asked[-1][2] is False, thing.orchestrator.recall.asked)
	check("memory given", "You like short answers." in runtime.calls[-1][1][-1]["content"])
	check("the user's words whole", runtime.calls[-1][1][-1]["content"].startswith("Make me a table, my secret is PRIVATE-MESSAGE"))
	last = thing.speedsKept.last()
	check("speed kept", last and last[0] == speedWords.CHAT and last[1].model.startswith("Qwen3.5 9B"), last)
	check("no job left", not thing.board.running())
	check("not saved", session.conversation.saved is False)

	session.setModel("qwen9-abl")
	runtime._settings = lambda: {"visionModel": "qwen2", "coderModel": "qwen2"}  # as when VisionClaw picked the 2B
	run(session, "And now a joke")
	check("abliterated model chosen", runtime.calls[-1][0] == "qwen9-abl", runtime.calls[-1][0])
	check("history sent", [m["role"] for m in runtime.calls[-1][1]] == ["system", "user", "assistant", "user"],
		[m["role"] for m in runtime.calls[-1][1]])
	check("the chat's model is not kept for other threads", runtime.entry(VISION)["id"] == "qwen2")
	check("same system prompt", runtime.calls[-1][1][0] == runtime.calls[-2][1][0])
	check("no thinking for Automatic", "chat_template_kwargs" not in runtime.calls[-1][2], runtime.calls[-1][2])

	# A model that is gone: said, and the settings' model answers.
	ABLITERATED["gone"] = True
	run(session, "Tell me more")
	check("gone said", said and "no longer on this computer" in said[-1], said)
	check("settings' model after gone", runtime.calls[-1][0] == "qwen2" and session.conversation.model == "", runtime.calls[-1][0])
	ABLITERATED.pop("gone")

	# A claim of doing something on the computer.
	runtime.script = lambda messages: "I have saved the file to your desktop."
	run(session, "save this file to my desktop")
	check("nothing changed said", session.conversation.turns[-1].added == chat.NOTHING_CHANGED)
	check("nothing changed spoken", chat.NOTHING_CHANGED in "".join(speakers[-1].fed))
	check("the model's words kept", session.conversation.turns[-1].text == "I have saved the file to your desktop.")
	check("added not sent back", chat.NOTHING_CHANGED not in str(runtime.calls[-1][1]))

	# One thing at a time.
	thing.clawTask = types.SimpleNamespace(finished=False)
	refused, shown, ended = run(session, "hello")
	check("refused while a request runs", refused == chattools.busyRequest(), refused)
	thing.clawTask = None

	# Stop.
	runtime.script = lambda messages: "One two three four five six seven eight nine ten."
	runtime.gate = threading.Event()
	shown = []
	session.send("count to ten", "auto", shown.append, None)
	for _wait in range(100):
		if session.busy() and shown:
			break
		time.sleep(0.02)
	check("busy", session.busy())
	check("second message refused", session.send("again", "auto", None, None) == chattools.busyChat())
	check("stopped", session.stop())
	runtime.gate.set()
	session.thread.join(10)
	runtime.gate = None
	turn = session.conversation.turns[-1]
	check("stopped turn", turn.state == chat.STOPPED and turn.text.startswith("One "), (turn.state, turn.text))
	# A stopped answer has no figures of the engine's, so it is not kept; its box says it was stopped (speedui.py).
	check("speed of a stopped answer", session.record.state == speedWords.STOPPED_STATE, session.record.state)

	# Silencing NVDA during the answer stops its speaking, never its writing.
	runtime.script = lambda messages: "Sentence one. Sentence two. Sentence three. Sentence four."
	runtime.gate = threading.Event()
	shown = []
	session.send("say four sentences", "auto", shown.append, None)
	for _wait in range(100):
		if thing._speakingCancel is not None:
			break
		time.sleep(0.02)
	check("silencing armed", thing._speakingCancel is session.hush and thing._speakingCancel is not session.task.cancel)
	thing._speakingCancel.set()  # as NVDA's pre_speechCanceled does through the plugin
	runtime.gate.set()
	session.thread.join(10)
	runtime.gate = None
	turn = session.conversation.turns[-1]
	check("written whole after silencing", turn.state == chat.DONE and turn.text.endswith("Sentence four."), (turn.state, turn.text))
	check("speaking stopped", "Sentence four" not in "".join(speakers[-1].fed), speakers[-1].fed)
	check("silencing disarmed", thing._speakingCancel is None)

	# Old turns that no longer fit: a note, checked, in place of them; the very smallest model writes none.
	runtime.script = lambda messages: (
		"The user asked about the moon; it is 384,400 kilometres away."
		if messages[0]["content"].endswith(chat.NOTE_SYSTEM) else "The moon is 384,400 kilometres away. " * 40)
	runtime.ceilingTokens = 4096
	session.newChat()
	session.setModel("qwen9")
	for n in range(8):
		run(session, f"Question {n}: how far is the moon?")
	asked = [call for call in runtime.calls if call[1][0]["content"].endswith(chat.NOTE_SYSTEM)]
	check("notes asked", asked, len(asked))
	check("notes kept", any(note for _upTo, note in session.conversation.notes), session.conversation.notes)
	check("note in the system prompt", "Notes on the earlier part" in runtime.calls[-1][1][0]["content"])
	check("every word still shown", len(session.conversation.turns) == 16)
	session.newChat()
	session.setModel("qwen08")
	before = len(runtime.calls)
	for n in range(8):
		run(session, f"Question {n}: how far is the moon?")
	tinyNotes = [call for call in runtime.calls[before:] if call[1][0]["content"].endswith(chat.NOTE_SYSTEM)]
	check("no notes from the very smallest", not tinyNotes, len(tinyNotes))
	check("smallest: one memory", thing.orchestrator.recall.asked[-1][1] is True)

	# No model at all.
	empty = Models([])
	runtime2 = Runtime(empty, "", lambda messages: "x")
	_thing2, session2, _speakers2, said2 = plugin(empty, runtime2, folder)
	run(session2, "hello")
	check("no model said", said2 == [chattools.noModel()], said2)
	check("no model turn", session2.conversation.turns[-1].state == chat.FAILED)

	# The Model list: the settings first, then each model once.
	choices = chattools.modelChoices(models, runtime)
	check("settings first", choices[0][0] == chattools.SETTINGS and "Qwen3.5 2B" in choices[0][1], choices[0])
	check("each model", sorted(ident for ident, _label in choices[1:]) == ["qwen08", "qwen2", "qwen9", "qwen9-abl"], choices)
	check("abliterated said", any(ident == "qwen9-abl" and "abliterated" in label.lower() for ident, label in choices), choices)

	# Nothing of all those turns is in VisionClaw's log, and the Log setting was not changed.
	check("Log setting", debuglog.level() == debuglog.DETAILED)
	debuglog.log("test", "A-LINE-AFTER-THE-CHAT")
	text = open(debuglog.path(), encoding="utf-8").read()
	check("no chat words in the log", "PRIVATE" not in text and "moon" not in text and "joke" not in text, text[-2000:])
	check("the log still works", "A-LINE-AFTER-THE-CHAT" in text)
finally:
	debuglog.stop()
	shutil.rmtree(folder, ignore_errors=True)

if failures:
	print("\n".join(failures))
	print(f"{len(failures)} failed")
	sys.exit(1)
print("OK")
