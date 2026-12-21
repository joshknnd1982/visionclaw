# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A private chat (Group 8b, idea 19 of docs/PLAN-chatbot.md, claw/chatprivate.py), in folders of the test's own:
- what the words ask, on the set to write from; no message of another chat set, no known request and no request of an older
  evaluation set is taken;
- what is held back while the chat lasts: the list of changes never reaches its file, the copies for "undo that" carry a mark,
  PowerShell's history is not written, the place in a book and a scratchpad line are in memory only or not at all;
- a chat made private later takes back what it wrote before; made ordinary again, what was held is kept as for any chat;
- when it ends, every file of the data folder is read: none holds a word of the chat, no copy and no entry is left; what the
  user asked for stays; also where its last thread was still at work, and where NVDA closed in the middle;
- a search VisionClaw would make by itself is asked about first; the last request is forgotten; nothing is in the log.
The window (the check box, the words, no question at close) is in tests/test_chat_window.py.

  python tests/test_chatprivate.py
"""
import builtins
import contextlib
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

from visionClaw import chattools  # noqa: E402
from visionClaw.claw import bookplaces, busy, changes, chat, chatdocs, chatprivate, debuglog, documents, pskeep, scratchpad  # noqa: E402
from visionClaw.claw import scrub, websearch  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw.documents import edit  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
failures = []


def check(name, condition, detail=""):
	if not condition:
		failures.append(f"{name}: {detail}")


# --- What the words ask ---
with open(os.path.join(HERE, "eval", "chat-private.json"), encoding="utf-8") as handle:
	for case in json.load(handle)["items"]:
		got = chatprivate.wish(case["message"])
		check(f"wish {case['message']!r}", got == case["expect"], got)
taken = []


def walk(name, value, top=True):
	if isinstance(value, dict):
		for key, one in value.items():
			if key != "about":
				walk(name, one, False)
	elif isinstance(value, list):
		for one in value:
			walk(name, one, False)
	elif isinstance(value, str) and chatprivate.wish(value) is not None:
		taken.append((name, value))


for path in sorted(glob.glob(os.path.join(HERE, "eval", "*.json"))):
	if not os.path.basename(path).startswith("chat-private"):
		with open(path, encoding="utf-8") as handle:
			walk(os.path.basename(path), json.load(handle))
check("nothing else taken", not taken, taken)
check("save this chat is still saving", chat.wish("save this chat")[0] == chat.SAVE and chat.wish("new chat")[0] == chat.NEW_CHAT)

# --- The block every thread of the chat enters ---
check("not private outside", not debuglog.isPrivate())
with debuglog.quiet():
	check("an ordinary chat is not private", debuglog.isQuiet() and not debuglog.isPrivate())
	with debuglog.quiet(private=True):
		with debuglog.quiet():
			check("private inside", debuglog.isPrivate())
			handed = debuglog.carried(debuglog.isPrivate)
	check("private no more", not debuglog.isPrivate())
got = []
thread = threading.Thread(target=lambda: got.append(handed()))
thread.start()
thread.join()
check("carried to another thread", got == [True] and not debuglog.isPrivate(), got)

# --- Whole turns ---


class Runtime:
	def __init__(self):
		self.asked, self.hold = [], None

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
		self.asked.append(messages[-1]["content"])
		if self.hold is not None:
			self.hold.wait(10)
		text = "Zanzibar cloves grow in shade."
		if onText is not None:
			onText(text)
		return text


class Speaker:
	def __init__(self, cancel, onFirst):
		self.onFirst = onFirst

	def feed(self, text):
		if text:
			self.onFirst()

	def flush(self):
		pass


root = tempfile.mkdtemp(prefix="vc-chatprivate-")
own = {key: os.path.join(root, "own", key.capitalize()) for key in ("desktop", "documents", "downloads", "pictures", "music", "videos")}
for path in own.values():
	os.makedirs(path)
NOTE = "# Quokka list\n\nBuy oat milk for the quokka.\n"


def chatOn(answers=(), name="quokka.md"):
	data = tempfile.mkdtemp(prefix="data-", dir=root)
	note = os.path.join(own["documents"], name)
	with open(note, "w", encoding="utf-8", newline="\n") as handle:
		handle.write(NOTE)
	record = {"asked": []}
	plugin = types.SimpleNamespace(
		models=types.SimpleNamespace(get=lambda ident: None, isInstalled=lambda entry: True), runtime=Runtime(),
		board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=data, clawTask=None, skills=None,
		_speakingCancel=None, changes=changes.ChangeLog(os.path.join(data, "changes.json")))
	session = chattools.Session(plugin, lambda text: None, lambda cancel, onFirst: Speaker(cancel, onFirst), lambda f, *a: f(*a))
	pending = list(answers)

	def askUser(question, choices, cancel=None):
		record["asked"].append((question, list(choices)))
		return pending.pop(0) if pending else 0

	session.askUser = askUser
	session.userFolders = lambda: dict(own)
	session.confirmChanges = lambda: True
	session.language = lambda: "en_US"
	session.files.append(chatdocs.Attached(note, documents.read(note), 1))
	return session, record, note


def turn(session, message):
	refused = session.send(message, "auto", None, lambda turn: None)
	check(f"sent {message!r}", not refused, refused)
	session.thread.join(30)
	return session.conversation.turns[-1]


def left(session, words=("quokka", "zanzibar", "cloves", "oat")):
	"""Every file of the data folder whose name or contents hold a word of the chat."""
	found = []
	for parent, _folders, names in os.walk(session.plugin.dataDir):
		for name in names:
			path = os.path.join(parent, name)
			with open(path, "rb") as handle:
				held = (path[len(session.plugin.dataDir):] + handle.read().decode("utf-8", "replace")).lower()
			if any(word in held for word in words):
				found.append(path)
	return found


def stored(session):
	try:
		with open(os.path.join(session.plugin.dataDir, "changes.json"), encoding="utf-8") as handle:
			return json.load(handle)
	except OSError:
		return []


def copies(session):
	folder = os.path.join(session.plugin.dataDir, edit.BACKUP_FOLDER)
	return [os.path.join(folder, name) for name in os.listdir(folder)] if os.path.isdir(folder) else []


CHANGE = "replace oat milk with rye bread in the document"
debuglog.start(os.path.join(root, "logs"), debuglog.DETAILED)
try:
	# An ordinary chat, as before: the entry is in the file, the copy is kept, nothing about a private chat is said.
	session, record, note = chatOn()
	answer = turn(session, CHANGE)
	check("ordinary: changed", "rye bread" in open(note, encoding="utf-8").read(), (answer.text, record["asked"]))
	check("ordinary: kept", len(stored(session)) == 1 and len(copies(session)) == 1 and left(session), stored(session))
	check("ordinary: nothing said of private", "private" not in answer.shown(), answer.shown())

	# A private chat: the same, and nothing on the disk but the marked copy while it lasts.
	session, record, note = chatOn()
	said = session.setPrivate(True)
	check("on", session.private and said.startswith("This is a private chat now.") and "stays" in said, said)
	answer = turn(session, CHANGE)
	check("private: changed", "rye bread" in open(note, encoding="utf-8").read(), answer.text)
	check("private: said", f"kept until {chatprivate.UNTIL}" in answer.shown() and chatprivate.STAYS in answer.shown(), answer.shown())
	check("private: not in the file", stored(session) == [], stored(session))
	pending = session.plugin.changes.pending()
	check("private: undo has it", len(pending) == 1 and pending[0]["setting"] == "file:edit", pending)
	check("private: the copy is marked", len(copies(session)) == 1 and os.path.isfile(os.path.join(copies(session)[0], pskeep.PRIVATE)),
		copies(session))
	check("private: the copy is there to put back", any(name.endswith(".md") for name in os.listdir(copies(session)[0])))
	turn(session, "what grows in shade?")
	session.plugin.clawTask = types.SimpleNamespace(fromChat=True, finished=True, request="quokka")
	stood = session.leavePrivate()
	check("closed: one change stands", stood == 1 and chatprivate.STAYS_ONE in chatprivate.closedText(stood), stood)
	check("closed: nothing left", left(session) == [] and copies(session) == [] and session.plugin.changes.pending() == [],
		(left(session), copies(session)))
	check("closed: the words are gone from memory", session.conversation.empty() and not session.files and session.plugin.clawTask is None)
	check("closed: the switch is off", not session.private)
	check("closed: what the user asked for stays", "rye bread" in open(note, encoding="utf-8").read())
	answer = turn(session, "what grows in shade?")
	check("the next chat is ordinary", chatprivate.STAYS not in answer.shown() and not session.private)

	# The undo while it lasts, and none standing at the end.
	session, record, note = chatOn()
	session.setPrivate(True)
	turn(session, CHANGE)
	entry = session.plugin.changes.pending()[0]
	backup = next(value for value in chatprivate._paths(entry) if edit.BACKUP_FOLDER in value)
	check("the copy is the file as it was", open(backup, encoding="utf-8").read() == NOTE)
	session.plugin.changes.markUndone(entry)
	check("undone: none stands", session.leavePrivate() == 0 and "changed on your computer" not in chatprivate.closedText(0))

	# Made private later: what the chat wrote before goes from the disk; made ordinary again, it is kept.
	session, record, note = chatOn()
	turn(session, CHANGE)
	other = session.plugin.changes.add("speech:rate", "rate", 50, 60, "50", "60", "faster")
	check("before: two in the file", len(stored(session)) == 2, stored(session))
	session.setPrivate(True)
	check("later: only the other stays in the file", [one["setting"] for one in stored(session)] == ["speech:rate"], stored(session))
	check("later: the copy is marked", os.path.isfile(os.path.join(copies(session)[0], pskeep.PRIVATE)))
	check("already", session.setPrivate(True).startswith("This is a private chat already."))
	check("off", session.setPrivate(False) == chatprivate.OFF_TEXT and not session.private)
	check("off: kept again", len(stored(session)) == 2 and not os.path.isfile(os.path.join(copies(session)[0], pskeep.PRIVATE)),
		stored(session))
	check("off: twice", session.setPrivate(False) == chatprivate.ALREADY_OFF)
	session.setPrivate(True)
	session.newChat()
	check("a new private chat", session.private and left(session) == [] and [one["setting"] for one in stored(session)] == ["speech:rate"]
		and not copies(session), (left(session), stored(session)))
	check("the other change can still be undone", [one["setting"] for one in session.plugin.changes.pending()] == ["speech:rate"])

	# A file saved from the chat: it stays, and that is said.
	session, record, note = chatOn()
	session.setPrivate(True)
	turn(session, "what grows in shade?")
	answer = turn(session, "save that as a Word document called Cloves")
	check("saved: stays, said", os.path.isfile(os.path.join(own["documents"], "Cloves.docx")) and chatprivate.STAYS in answer.shown(),
		answer.shown())
	session.leavePrivate()
	check("saved: still there", os.path.isfile(os.path.join(own["documents"], "Cloves.docx")) and left(session) == [], left(session))

	# The chat's own file: only where it is asked for, and then it is the user's.
	session, record, note = chatOn()
	turn(session, "what grows in shade?")
	path = session.save()
	said = session.setPrivate(True)
	check("saved before: said", chatprivate.SAVED_BEFORE in said, said)
	turn(session, "tell me more about quokkas")
	session.leavePrivate()
	content = open(path, encoding="utf-8").read()
	check("saved before: as it was", "grows in shade" in content and "more about quokkas" not in content, content)

	# Still at work when the window closes: forgotten again once the thread has ended.
	session, record, note = chatOn()
	session.setPrivate(True)
	gate = session.plugin.runtime.hold = threading.Event()
	session.send("what grows in shade?", "auto", None, lambda turn: None)
	working = session.thread
	session.leavePrivate()
	with debuglog.quiet(private=True):
		session.plugin.changes.add("file:edit", "quokka", "a", "b", "a", "b", "quokka")
	check("a late change is not in the file", stored(session) == [])
	gate.set()
	working.join(20)
	for thread in threading.enumerate():
		if thread.name == "visionClaw-chat-forget":
			thread.join(20)
	check("a late change is forgotten", session.plugin.changes.pending() == [] and left(session) == [], left(session))

	# Made private while an answer that was begun before is still at work, and then closed: what it wrote down goes too.
	session, record, note = chatOn()
	gate = session.plugin.runtime.hold = threading.Event()
	session.send("what grows in shade?", "auto", None, lambda turn: None)
	working = session.thread
	session.setPrivate(True)
	session.leavePrivate()
	with debuglog.quiet():
		session.plugin.changes.add("file:edit", "quokka", "a", "b", "a", "b", "quokka")
	check("begun before: in the file for now", len(stored(session)) == 1)
	gate.set()
	working.join(20)
	for thread in threading.enumerate():
		if thread.name.startswith("visionClaw-chat-"):
			thread.join(20)
	check("begun before: gone in the end", stored(session) == [] and session.plugin.changes.pending() == [], stored(session))
	with debuglog.quiet():
		session.plugin.changes.add("file:edit", "wombat", "a", "b", "a", "b", "wombat")
	check("begun before: the next chat's are its own", len(stored(session)) == 1, stored(session))

	# NVDA closed in the middle: the list was never written, and the marked copy goes at the next start; others stay.
	session, record, note = chatOn()
	turn(session, CHANGE)
	session.newChat()
	session.files.append(chatdocs.Attached(note, documents.read(note), 1))
	session.setPrivate(True)
	turn(session, "replace rye bread with oat cakes in the document")
	check("two copies", len(copies(session)) == 2, copies(session))
	check("the sweep", chatprivate.clean(session.plugin.dataDir) == 1 and len(copies(session)) == 1 and len(stored(session)) == 1,
		(copies(session), stored(session)))
	check("the sweep on an empty folder", chatprivate.clean(tempfile.mkdtemp(prefix="none-", dir=root)) == 0)

	# PowerShell: no history in a private chat, its copies marked; made private later, only the chat's own runs go.
	data = tempfile.mkdtemp(prefix="ps-", dir=root)
	keep = pskeep.Keep(os.path.join(data, pskeep.FOLDER))
	facts = {"finished": True, "exit": 0, "seconds": 1, "errors": [], "warnings": [], "native": []}
	began = chatprivate.now() - 5
	keep.write(keep.newRun(), "list my printers", "Get-Printer", "looks", "yes", facts, "none")
	with debuglog.quiet():
		run = keep.newRun()
		keep.backup(run, [note])
		keep.write(run, "quokka", "Get-Date", "looks", "yes", facts, "today")
	with debuglog.quiet(private=True):
		held = keep.newRun()
		keep.backup(held, [note])
		check("ps: no history", keep.write(held, "quokka", "Get-Date", "looks", "yes", facts, "today") == "" and len(keep.runs()) == 2)
	stores = chatprivate.Stores(data, None)
	stores.hold(began)
	check("ps: the chat's run goes", [keep.facts(one)["asked"] for one, _path in keep.runs()] == ["list my printers"], keep.runs())
	check("ps: both copies marked", all(os.path.isfile(os.path.join(keep.backups, one, pskeep.PRIVATE)) for one in (run, held)))
	stores.forget()
	check("ps: both copies gone", os.listdir(keep.backups) == [], os.listdir(keep.backups))
	from visionClaw.claw import psdescribe
	report = types.SimpleNamespace(backups=["a"])
	with debuglog.quiet(private=True):
		check("ps: until when", f"until {chatprivate.UNTIL}" in psdescribe.backups(report, 14), psdescribe.backups(report, 14))
	check("ps: days", "for 14 days" in psdescribe.backups(report, 14))

	# Scratchpads: from any chat only what the user asks for; from a private one not the task's list of what was done either.
	pads = scratchpad.Pads(os.path.join(data, "pads"))
	pads.start("Tidy up")
	with debuglog.quiet():
		check("pads: learned by itself", pads.learn("notepad", "quokka line", scratchpad.BY_VISIONCLAW, "quokka") is None)
		check("pads: the user's own", pads.learn("notepad", "my line", scratchpad.BY_YOU) is not None)
		pads.describe("the window", "a quokka")
		check("pads: what was done", pads.record("one", "done.") is not None)
	with debuglog.quiet(private=True):
		check("pads: private", pads.record("two", "done.") is None)
	check("pads: no description", not pads.descriptions().descriptions)
	check("pads: elsewhere as before", pads.learn("notepad", "a line", scratchpad.BY_VISIONCLAW) is not None)

	# What tools and the PowerShell loop write by themselves: nothing from a private chat; lessons from no chat.
	from visionClaw.claw import accessnotes, direct, memory, planning
	lessons = memory.Memory(os.path.join(data, "lessons.json"))
	ways = direct.AppWays(os.path.join(data, "appways.json"))
	counts = planning.Outcomes(os.path.join(data, "went.json"))
	notes = accessnotes.AccessNotes(os.path.join(data, "access"))
	with debuglog.quiet():
		check("lessons: from no chat", lessons.add("quokka: a longer lesson about scripts", "powershell") is False)
	with debuglog.quiet(private=True):
		ways.set("quokka", "press:menu", "keyboard")
		counts.keep("quokka", True)
		noted = notes.keepFound({"app": "quokka"}, "a quokka line")
		ways.set("wombat", "mouse", direct.VIEW)
	check("by themselves: nothing", ways.get("quokka", "press:menu") is None and not counts.counts() and not noted and
		not glob.glob(os.path.join(data, "access", "*")), (counts.counts(), noted))
	check("what the user says of a mouse", ways.get("wombat", "mouse") == direct.VIEW)

	# The place in a book.
	session, record, note = chatOn()
	doc = types.SimpleNamespace(kind="epub", blocks=[None] * 100)
	books = [types.SimpleNamespace(doc=doc, path=f"C:\\x\\{name}.epub", name=f"{name}.epub",
		bookId={"name": f"{name}.epub", "size": 1, "sha256": name}) for name in ("quokka", "wombat", "emu")]
	at = [0]
	real = chattools.chatdocs.positionOf
	chattools.chatdocs.positionOf = lambda reading: (at[0], 0)
	try:
		def readTo(number, block, asked=False):
			at[0] = block
			session.keepPlace(types.SimpleNamespace(item=books[number]), asked)

		def kept():
			return {place.name: place.block for place in bookplaces.Places(os.path.join(session.plugin.dataDir, bookplaces.FILE)).places}
		readTo(0, 10)
		session.newChat()
		readTo(0, 20)
		readTo(1, 5)
		check("books: ordinary", kept() == {"quokka.epub": 20, "wombat.epub": 5}, kept())
		session.setPrivate(True)
		check("books: as before the chat", kept() == {"quokka.epub": 10}, kept())
		readTo(0, 30)
		readTo(1, 6)
		check("books: held", kept() == {"quokka.epub": 10}, kept())
		check("books: the chat knows", session.bookPlaces().find(books[0].bookId)[0].block == 30)
		readTo(2, 7, asked=True)
		check("books: kept where asked", kept() == {"quokka.epub": 10, "emu.epub": 7}, kept())
		session.bookPlaces().forget(session.bookPlaces().find(books[0].bookId)[0])
		check("books: forgetting is real", kept() == {"emu.epub": 7}, kept())
		session.leavePrivate()
		check("books: after", kept() == {"emu.epub": 7} and session.bookPlaces().names() == ["emu.epub"], kept())
		session.setPrivate(True)
		readTo(0, 40)
		session.setPrivate(False)
		check("books: ordinary again", kept() == {"quokka.epub": 40, "emu.epub": 7}, kept())
		session.setPrivate(True)
		check("books: private once more", kept() == {"emu.epub": 7}, kept())
	finally:
		chattools.chatdocs.positionOf = real

	# A search VisionClaw would make by itself is asked about; one the user asks for is made, and the browser's history said.
	session, record, note = chatOn(answers=[1])
	want = types.SimpleNamespace(reason=websearch.CHANGES, query="weather", leans=False, leftOut=())
	check("search: ordinary, not asked", session.askSearch(want, "weather", "duckduckgo", None) and not record["asked"])
	session.setPrivate(True)
	task = types.SimpleNamespace(cancel=threading.Event(), check=lambda: None, setState=lambda *a: None, state="")
	check("search: asked, no", not session.askSearch(want, "weather", "duckduckgo", task), record["asked"])
	check("search: the question", "for: weather" in record["asked"][0][0] and "history" in record["asked"][0][0]
		and record["asked"][0][1] == [chatprivate.SEARCH, chatprivate.NO_SEARCH], record["asked"])
	check("search: asked, yes", session.askSearch(want, "weather", "duckduckgo", task))
	want.reason = websearch.SAID
	check("search: the user's own words", session.askSearch(want, "weather", "duckduckgo", task) and len(record["asked"]) == 2)

	written = ""
	for path in glob.glob(os.path.join(root, "logs", "**", "*"), recursive=True):
		if os.path.isfile(path):
			with open(path, encoding="utf-8", errors="replace") as handle:
				written += handle.read().lower()
	check("nothing in the log", not any(word in written for word in ("quokka", "zanzibar", "rye bread")))
finally:
	debuglog.stop()
	shutil.rmtree(root, ignore_errors=True)

print(f"{len(failures)} failed")
for line in failures:
	print("FAIL", line)
if not failures:
	print("OK")
sys.exit(1 if failures else 0)
