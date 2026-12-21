# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""An answer of the VisionClaw chat sent to a program (Group 8b, idea 14 of docs/PLAN-chatbot.md; claw/chatsend.py and the
turn in chatmore.py), written before the code, from what the plan says: '"put that in my email" types it into the program
that was in front, after a question, checked as type_text is':
- what the user's own message asks is read by plain code (chatsend.wish): which answer (the last, or the one before it),
  which part (all of it, a paragraph, the list), and where (the program named, or where the user was); saving as a new file,
  copying, sending to a person, typing words the message itself gives, and a question are none of it;
- the text is the answer made plain by plain code (Markdown's marks taken out, nothing of its words lost);
- the program that was in front when the chat was opened is gone to, and the chat is come back to however it ends; where the
  message names another program than the one that was in front, nothing is typed and that is said;
- the typing is VisionClaw's own type_text, run through the orchestrator's tools, so that its checks before the step, its
  question and its read-back apply; the chat tells it where the text is from (task.typedLead), so that its question, asked
  whatever the settings say, says so;
- nothing of it reaches VisionClaw's log; nothing is typed into the real computer here: a stand-in for the tools.
Every file is in a folder of the test's own, deleted at the end.

	python tests/test_chatsend.py
"""
import builtins
import contextlib
import json
import os
import shutil
import sys
import tempfile
import types

import harness  # noqa: F401

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

from visionClaw import chattools  # noqa: E402
from visionClaw.claw import busy, changes, chat, chatdo, chatsend, debuglog  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw import tools as toolsModule  # noqa: E402

failures = []


def check(name, condition, detail=""):
	if not condition:
		failures.append(name)
		print(f"FAIL {name}: {detail}")


HERE = os.path.dirname(os.path.abspath(__file__))

# --- What the words ask ---

with open(os.path.join(HERE, "eval", "chat-send.json"), encoding="utf-8") as handle:
	cases = json.load(handle)["items"]
for case in cases:
	found = chatsend.wish(case["message"])
	way = chatdo.route(case["message"], [], None)
	expect = case["expect"]
	if expect is None:
		check(f"not sent: {case['message']!r}", found is None, found and chatsend.described(found))
		check(f"route: not sent: {case['message']!r}", way.kind != chatdo.SEND, way.kind)
		continue
	if found is None:
		check(f"sent: {case['message']!r}", False, "None")
		continue
	got = chatsend.described(found)
	for key, value in expect.items():
		check(f"{case['message']!r}: {key}", got.get(key) == value, (key, got.get(key), value))
	check(f"route: {case['message']!r}", way.kind == chatdo.SEND, way.kind)


def _olderMessages():
	found = []
	folder = os.path.join(HERE, "eval")
	for name in sorted(os.listdir(folder)):
		if not name.startswith("chat-") or name.startswith("chat-send") or not name.endswith(".json"):
			continue
		with open(os.path.join(folder, name), encoding="utf-8") as handle:
			data = json.load(handle)
		items = [*data.get("items", []), *data.get("save", []), *data.get("none", [])] if isinstance(data, dict) else data
		for one in items:
			text = one if isinstance(one, str) else next((one.get(key) for key in ("message", "ask", "save") if
				isinstance(one, dict) and isinstance(one.get(key), str)), None)
			if text:
				found.append((name, text))
	return found


older = _olderMessages()
check("older chat sets: read", len(older) > 1000, len(older))
for setName, text in older:
	got = chatsend.wish(text)
	check(f"older chat sets: not sent: {setName}: {text!r}", got is None, got and chatsend.described(got))

# --- The text: the answer made plain, a part of it ---

MARKDOWN = ("# A reply to Sam\n\nDear Sam,\n\nThank you for the **invitation** to the *picnic* on `Saturday`. See "
	"[the map](https://example.org/map).\n\n- Sandwiches\n- A blanket\n\n| Food | Who |\n|---|---|\n| Cake | Ann |\n\nBest "
	"wishes,\nJosh")
plain = chatsend.plainText(MARKDOWN)
check("plain: no Markdown marks left", not any(mark in plain for mark in ("**", "`", "# ", "](", "|---")), plain)
check("plain: every word kept", all(word in plain for word in ("A reply to Sam", "Dear Sam,", "invitation", "picnic", "Saturday",
	"the map (https://example.org/map)", "- Sandwiches", "- A blanket", "Cake", "Ann", "Best wishes,", "Josh")), plain)
check("plain: paragraphs kept apart by an empty line", "Dear Sam,\n\nThank you" in plain, plain)
check("plain: a line of a paragraph kept on its own line", "Best wishes,\nJosh" in plain, plain)
check("part: all", chatsend.partOf(MARKDOWN, chatsend.ALL, 0) == (plain, ""))
check("part: the first paragraph (a heading is no paragraph)", chatsend.partOf(MARKDOWN, chatsend.PARAGRAPH, 1)[0] == "Dear Sam,",
	chatsend.partOf(MARKDOWN, chatsend.PARAGRAPH, 1))
check("part: the second paragraph", chatsend.partOf(MARKDOWN, chatsend.PARAGRAPH, 2)[0].startswith("Thank you for the invitation"),
	chatsend.partOf(MARKDOWN, chatsend.PARAGRAPH, 2))
check("part: the last paragraph", chatsend.partOf(MARKDOWN, chatsend.PARAGRAPH, -1)[0] == "Best wishes,\nJosh",
	chatsend.partOf(MARKDOWN, chatsend.PARAGRAPH, -1))
check("part: a paragraph that is not there, said", chatsend.partOf(MARKDOWN, chatsend.PARAGRAPH, 20)[0] == "" and "paragraph" in
	chatsend.partOf(MARKDOWN, chatsend.PARAGRAPH, 20)[1], chatsend.partOf(MARKDOWN, chatsend.PARAGRAPH, 20))
check("part: the list", chatsend.partOf(MARKDOWN, chatsend.LIST, 0)[0] == "- Sandwiches\n- A blanket",
	chatsend.partOf(MARKDOWN, chatsend.LIST, 0))
check("part: no list, said", chatsend.partOf("Just words.", chatsend.LIST, 0)[0] == "")
# A short line that is wholly bold is a heading (found with the real model: its letter's title was typed as the first
# paragraph); a bold sentence is a paragraph.
LETTER = "**Request for Heating Repair**\n\nDear Ann,\n\nThe heating has stopped.\n\n**Please reply soon.**"
check("part: a bold line is a heading", chatsend.partOf(LETTER, chatsend.PARAGRAPH, 1)[0] == "Dear Ann," and
	chatsend.partOf(LETTER, chatsend.PARAGRAPH, -1)[0] == "Please reply soon.", chatsend.blocksOf(LETTER))
check("plain: a bold heading kept as words", chatsend.plainText(LETTER).startswith("Request for Heating Repair\n\nDear Ann,"))

# --- Which answer ---

turns = [chat.Turn(chat.YOU, "write a reply to Sam"), chat.Turn(chat.VISIONCLAW, "Dear Sam, thank you."),
	chat.Turn(chat.YOU, "now one to Ann"), chat.Turn(chat.VISIONCLAW, "Dear Ann, thank you."),
	chat.Turn(chat.YOU, "put that in my email"), chat.Turn(chat.VISIONCLAW, "")]
check("answer: the last", chatsend.answerOf(turns, chatsend.LAST, turns[-1]) == "Dear Ann, thank you.")
check("answer: the one before it", chatsend.answerOf(turns, chatsend.BEFORE, turns[-1]) == "Dear Sam, thank you.")
check("answer: none yet", chatsend.answerOf(turns[:1] + turns[-1:], chatsend.LAST, turns[-1]) == "")
# A turn of this idea's own is no answer (found with the real model: "put your previous answer in Word" typed the answer that
# had just been sent).
sentTurns = turns[:-1] + [chat.Turn(chat.VISIONCLAW, "Typed the chat's last answer into Untitled - Notepad: 4 words.",
	forModel=chatsend.forModelText("Untitled - Notepad")), chat.Turn(chat.YOU, "put your previous answer in Word"),
	chat.Turn(chat.VISIONCLAW, "")]
check("answer: a turn that typed is no answer", chatsend.answerOf(sentTurns, chatsend.LAST, sentTurns[-1]) ==
	"Dear Ann, thank you." and chatsend.answerOf(sentTurns, chatsend.BEFORE, sentTurns[-1]) == "Dear Sam, thank you.")

# --- The program ---

NOTEPAD = {"hwnd": 11, "title": "Untitled - Notepad", "app": "notepad", "own": False}
OUTLOOK = {"hwnd": 12, "title": "RE: Picnic - Message (HTML)", "app": "outlook", "own": False}
BROWSER = {"hwnd": 13, "title": "Inbox - Gmail - Google Chrome", "app": "chrome", "own": False}
WORD = {"hwnd": 14, "title": "Letter.docx - Word", "app": "winword", "own": False}
WRITER = {"hwnd": 15, "title": "Letter.odt - LibreOffice Writer", "app": "soffice", "own": False}
check("fits: an email in a mail program", chatsend.fits(chatsend.EMAIL, OUTLOOK) == "")
check("fits: an email in a browser (mail on the web)", chatsend.fits(chatsend.EMAIL, BROWSER) == "")
check("fits: Notepad", chatsend.fits(chatsend.NOTEPAD, NOTEPAD) == "")
check("fits: where the user was, anything", chatsend.fits(chatsend.HERE, NOTEPAD) == "")
check("fits: a document in Word and Writer", chatsend.fits(chatsend.DOCUMENT, WORD) == "" and chatsend.fits(chatsend.DOCUMENT,
	WRITER) == "")
check("fits: Writer", chatsend.fits(chatsend.WRITER, WRITER) == "" and chatsend.fits(chatsend.WRITER, WORD) != "")
said = chatsend.fits(chatsend.WORD, NOTEPAD)
check("does not fit: Word named, Notepad in front, said with what to do", "Untitled - Notepad" in said and "Word" in said and
	"NVDA+Alt+Q" in said, said)
check("does not fit: an email named, Notepad in front", chatsend.fits(chatsend.EMAIL, NOTEPAD) != "")

# --- Whole turns ---


class Speaker:
	def __init__(self, cancel, onFirst):
		self.onFirst = onFirst

	def feed(self, text):
		if text:
			self.onFirst()

	def flush(self):
		pass


class Runtime:
	@contextlib.contextmanager
	def chatting(self, entry):
		yield

	@contextlib.contextmanager
	def noting(self, speeds):
		yield

	def entry(self, role):
		return {"id": "qwen9", "role": "vision", "name": "Qwen3.5 9B", "quant": "Q4_K_M", "file": "a.gguf", "thinking": False,
			"files": [], "small": False, "suggest": True}

	def contextCeiling(self, role):
		return None

	def gemmaThinking(self):
		return "follow"

	def inChat(self):
		return False

	def chat(self, *args, **kwargs):
		raise AssertionError("no model is asked to send an answer")


class StandInRegistry:
	"""The orchestrator's tools, standing in for type_text: what it was given, the task it ran in, and what it says."""

	def __init__(self, plugin):
		self.plugin, self.calls, self.result = plugin, [], None

	def call(self, task, name, form):
		self.calls.append({"name": name, "form": dict(form), "lead": getattr(task, "typedLead", ""), "request": task.request,
			"clawTask": self.plugin.clawTask is task, "fromChat": getattr(task, "fromChat", False),
			"cancel": task.cancel})
		if self.result is not None:
			return self.result
		return True, f"Typed: {form['text']}. The control in focus now holds the typed text."


root = tempfile.mkdtemp(prefix="vc-chatsend-")


def chatOn(window=NOTEPAD, answer=MARKDOWN, registry=True):
	record = {"switched": [], "back": 0, "spoken": []}
	plugin = types.SimpleNamespace(
		models=types.SimpleNamespace(get=lambda ident: None, isInstalled=lambda entry: True, entries=lambda: []),
		runtime=Runtime(), board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=root,
		clawTask=None, skills=None, _speakingCancel=None, workDir=os.path.join(root, "work"))
	plugin.changes = changes.ChangeLog(os.path.join(root, "changes.json"))
	stand = StandInRegistry(plugin)
	plugin.orchestrator = types.SimpleNamespace(registry=stand) if registry else None
	session = chattools.Session(plugin, record["spoken"].append, lambda cancel, onFirst: Speaker(cancel, onFirst), lambda f, *a: f(*a))
	session.windowBefore = lambda: window
	session.switchTo = lambda target, cancel=None: record["switched"].append(target) or True
	session.comeBack = lambda: record.__setitem__("back", record["back"] + 1) or True
	session.speak = record["spoken"].append
	session.askUser = lambda question, choices, cancel=None: 0
	if answer:
		session.conversation.turns.append(chat.Turn(chat.YOU, "write a reply to Sam"))
		session.conversation.turns.append(chat.Turn(chat.VISIONCLAW, answer))
	return session, record, stand


def turn(session, message):
	shown, ended = [], []
	refused = session.send(message, "auto", shown.append, ended.append)
	if refused:
		return refused
	session.thread.join(30)
	check(f"ended: {message!r}", not session.thread.is_alive())
	answer = session.conversation.turns[-1]
	text = answer.text + ("\n" + answer.added if answer.added else "")
	if os.environ.get("VC_SHOW"):
		print(f"--- {message}\n{text}")
	return text


logs = os.path.join(root, "logs")
os.makedirs(logs)
debuglog.start(logs, debuglog.DETAILED)
debuglog.log("test", "OUTSIDE-THE-CHAT line")
try:
	session, record, stand = chatOn()
	text = turn(session, "put that in Notepad")
	call = stand.calls[0] if stand.calls else {}
	check("typed: through type_text, once", len(stand.calls) == 1 and call.get("name") == "type_text", stand.calls)
	check("typed: the answer made plain", call.get("form", {}).get("text") == plain, call.get("form"))
	check("typed: the user's own message as what was asked", call.get("form", {}).get("asked") == "put that in Notepad" and
		call.get("request") == "put that in Notepad", call)
	check("typed: the question says where the text is from", call.get("lead") == chatsend.leadText(chatsend.LAST), call)
	check("typed: the task is the one the questions see, from the chat, stopped with the chat", call.get("clawTask") and
		call.get("fromChat") and call.get("cancel") is not None, call)
	check("typed: the program that was in front gone to, and back", record["switched"] == [NOTEPAD] and record["back"] == 1,
		record)
	check("typed: said, with the program and how long, not the whole text again", "Untitled - Notepad" in text and "word" in
		text and text.count("Sandwiches") == 0, text)
	check("typed: how to take it back", "Control+Z" in text, text)
	check("typed: going there and back spoken", any("Untitled - Notepad" in line for line in record["spoken"]) and
		any("chat" in line.lower() for line in record["spoken"]), record["spoken"])
	check("typed: the plugin's task as it was", session.plugin.clawTask is None, session.plugin.clawTask)

	session, record, stand = chatOn()
	text = turn(session, "put the first paragraph in my email")
	check("an email named, Notepad in front: nothing typed, said", not stand.calls and not record["switched"] and
		"Untitled - Notepad" in text, (stand.calls, text))
	session.windowBefore = lambda: OUTLOOK
	turn(session, "put that in my email")
	check("after a turn that typed nothing, the last answer is still the chat's", stand.calls and stand.calls[0]["form"]["text"]
		== plain, stand.calls)
	session, record, stand = chatOn(window=OUTLOOK)
	text = turn(session, "put the first paragraph in my email")
	check("a part: the first paragraph", stand.calls and stand.calls[0]["form"]["text"] == "Dear Sam," and
		"Typed the first paragraph of the chat's last answer" in text, (stand.calls, text))
	session, record, stand = chatOn(window=BROWSER)
	turn(session, "type the list into my reply")
	check("a part: the list, into mail on the web", stand.calls and stand.calls[0]["form"]["text"] == "- Sandwiches\n- A blanket",
		stand.calls)
	session, record, stand = chatOn()
	session.conversation.turns.append(chat.Turn(chat.YOU, "and a short one"))
	session.conversation.turns.append(chat.Turn(chat.VISIONCLAW, "Thanks, Sam!"))
	turn(session, "put your previous answer in Notepad")
	check("the answer before the last", stand.calls and stand.calls[0]["form"]["text"] == plain and stand.calls[0]["lead"] ==
		chatsend.leadText(chatsend.BEFORE), stand.calls)
	session, record, stand = chatOn(answer="")
	text = turn(session, "put that in Notepad")
	check("no answer yet: said, nothing typed", not stand.calls and not record["switched"] and text.strip() == chatsend.NO_ANSWER,
		text)
	session, record, stand = chatOn(window=None)
	text = turn(session, "put that where I was")
	check("no program in front: said, nothing typed", not stand.calls and text.strip() == chatdo.NO_WINDOW, text)
	session, record, stand = chatOn(window={"hwnd": 9, "title": "VisionClaw chat", "app": "nvda", "own": True})
	text = turn(session, "put that where I was")
	check("VisionClaw's own window was in front: nothing typed", not stand.calls and text.strip() == chatdo.NO_WINDOW, text)
	session, record, stand = chatOn(answer="Word " * 3000)
	text = turn(session, "put that in Notepad")
	check("too long: said with what to do instead, nothing typed", not stand.calls and "save that as a Word document" in text,
		text)
	session, record, stand = chatOn()
	session.switchTo = lambda target, cancel=None: False
	text = turn(session, "put that in Notepad")
	check("the window could not be brought to the front: nothing typed", not stand.calls and "Untitled - Notepad" in text, text)
	session, record, stand = chatOn()
	stand.result = (True, "You said no, so nothing was changed.")
	text = turn(session, "put that in Notepad")
	check("the user said no: nothing typed, said, and back", "Nothing was typed" in text and record["back"] == 1, text)
	session, record, stand = chatOn()
	stand.result = (False, "Nothing was typed: the page is in browse mode, where letters move NVDA's reading position.")
	text = turn(session, "put that in Notepad")
	check("type_text refused: its own sentence said, and back", "browse mode" in text and record["back"] == 1, text)
	session, record, stand = chatOn(registry=False)
	text = turn(session, "put that in Notepad")
	check("no tools to type with: said", text.strip() == chatsend.CANNOT_TYPE and not record["switched"], text)
	check("the answer in the chat as it was", session.conversation.turns[1].text == MARKDOWN)

	log = ""
	for name in os.listdir(logs):
		with open(os.path.join(logs, name), encoding="utf-8", errors="replace") as handle:
			log += handle.read()
	check("log: the line outside the chat is there", "OUTSIDE-THE-CHAT" in log)
	for words in ("Sandwiches", "Notepad", "put that", "Dear Sam"):
		check(f"log: nothing of the chat ({words})", words not in log, words)
finally:
	debuglog.stop()

shutil.rmtree(root, ignore_errors=True)
print(f"{len(failures)} failed")
if failures:
	sys.exit(1)
print("OK")
