# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""An answer of the VisionClaw chat saved as a new file (Phase 7a of docs/PLAN-chatbot.md, claw/chatsave.py), written
before the code, from what the plan and the owner asked:
- "save that as a Word document in Documents" is read by plain code for the kind, the name and the folder
  (chatsave.wish); a message that asks something else, a question about saving, a statement, the chat's own "save this
  chat", and the document or file in front (Phase 6, 7b) are no such request;
- the user is asked first, where "Confirm changes" is on; the kind is asked where the words do not say it;
- only in the user's own folders, never over a file that is there (a number is added, and said), read back with Phase
  2a's reader before it is said to be saved, and the file is offered to be opened ("open it");
- only the user's own message starts it: a line of an answer or of an attached file that says to save does nothing;
- no model is asked; nothing of it is written to VisionClaw's log; the change is on the list of changes for "undo that".
Every file is written in a folder of the test's own, which is deleted at the end. No model runs, nothing goes online, no
program is opened.

	python tests/test_chatsave.py
"""
import builtins
import contextlib
import os
import shutil
import sys
import tempfile
import types

import harness  # noqa: F401

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

from visionClaw import chattools  # noqa: E402
from visionClaw.claw import busy, changes, chat, chatdo, chatsave, debuglog, documents, scrub  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw.documents import model, write  # noqa: E402

failures = []


def check(name, condition, detail=""):
	if not condition:
		failures.append(name)
		print(f"FAIL {name}: {detail}")


ANSWER = """# Garden plan

A short plan for the spring garden.

## Vegetables

- Tomatoes
- Beans

## Costs

| Item | Cost |
| --- | --- |
| Seeds | $12.50 |
| Soil | 1,200 |

Water in the morning.
"""

# --- What the words ask: plain code ---

ALL = tuple(write.ENDINGS)
for message, ending, folder, name, extra in (
		("save that as a Word document in Documents", ".docx", "documents", "", {}),
		("Save that as a Word document.", ".docx", "", "", {}),
		("please save your answer as a text file on my desktop", ".txt", "desktop", "", {}),
		("save it as an Excel workbook called Garden costs", ".xlsx", "", "Garden costs", {}),
		("save the table as a spreadsheet", "", "", "", {"choices": (".xlsx", ".ods", ".csv"), "table": True}),
		("put that in a Word document", ".docx", "", "", {}),
		("put that in a new Word document", ".docx", "", "", {}),
		("make that into a PowerPoint presentation", ".pptx", "", "", {}),
		("turn your last answer into slides", "", "", "", {"choices": (".pptx", ".odp")}),
		("export that to Excel", ".xlsx", "", "", {}),
		("save that as Garden plan.docx", ".docx", "", "Garden plan", {}),
		('save that as "Spring plan" in my Documents folder', "", "documents", "Spring plan", {"choices": ALL}),
		("save this as markdown", ".md", "", "", {}),
		("save that as a web page in Downloads", ".html", "downloads", "", {}),
		("save that as a CSV file", ".csv", "", "", {}),
		("save that in LibreOffice Writer format", ".odt", "", "", {}),
		("save it as an OpenDocument spreadsheet", ".ods", "", "", {}),
		("save that as a LibreOffice Impress presentation", ".odp", "", "", {}),
		("can you save that as a Word document?", ".docx", "", "", {}),
		("could you please save the list to a text file called shopping", ".txt", "", "shopping", {}),
		("save that in Documents", "", "documents", "", {"choices": ALL}),
		("save that in the Taxes folder in my documents", "", "documents", "", {"choices": ALL, "inside": "Taxes"}),
		("save it to my Taxes folder", "", "", "", {"choices": ALL, "inside": "Taxes"}),
		("save the poem as a Word document", ".docx", "", "", {}),
		("save that to a file", "", "", "", {"choices": ALL}),
		("save the last answer", "", "", "", {"choices": ALL}),
		("write that to a text file", ".txt", "", "", {}),
		("save that as a Word document too", ".docx", "", "", {}),
		("make a Word document of that", ".docx", "", "", {}),
		("create an Excel spreadsheet from that table", ".xlsx", "", "", {"table": True}),
		("save that as a word doc", ".docx", "", "", {}),
		("save that as a LibreOffice Calc spreadsheet in Downloads", ".ods", "downloads", "", {}),
		("save that as notes.txt on the desktop", ".txt", "desktop", "notes", {})):
	found = chatsave.wish(message)
	if found is None:
		check(f"wish {message!r}", False, "None")
		continue
	check(f"wish {message!r}: kind", found.ending == ending, found.ending)
	check(f"wish {message!r}: folder", found.folder == folder, found.folder)
	check(f"wish {message!r}: name", found.name == name, found.name)
	if not ending:
		check(f"wish {message!r}: choices", tuple(found.choices) == tuple(extra.get("choices", ALL)), found.choices)
	check(f"wish {message!r}: table", found.table == bool(extra.get("table")), found.table)
	check(f"wish {message!r}: inside", found.inside == extra.get("inside", ""), found.inside)
	check(f"wish {message!r}: nothing unsupported", not found.unsupported, found.unsupported)

for message, said in (("also save it as a PDF", "PDF"), ("save that as a pdf file", "PDF"), ("save that as an RTF file", "RTF")):
	found = chatsave.wish(message)
	check(f"unsupported {message!r}", found is not None and found.unsupported == said, found and found.unsupported)

for message in (
		"save this chat", "save this conversation as a text file", "save the document", "save this file",
		"save the file as report.docx", "save", "save that", "how do I save this as a Word document?",
		"I saved that as a Word document", "can I save that as a PDF?", "save that as a Word document and email it to Bob",
		"save my work", "what is a Word document?", "open my documents folder",
		"write a poem and save it as a Word document", "save a copy of the document", "save the settings",
		"save NVDA's configuration", "keep that in mind", "put the kettle on", "make that shorter",
		"turn that into a poem", "export my bookmarks", "save that password", "save that in your memory",
		"what does the file say?", ""):
	check(f"no wish {message!r}", chatsave.wish(message) is None, chatsave.wish(message))

for message in ("open it", "Open it.", "yes, open it", "open the file", "open that document", "please open it now",
		"open the workbook", "open the presentation", "open the saved file"):
	check(f"open {message!r}", chatsave.openWish(message), message)
for message in ("open notepad", "open my documents", "open it in Word and print it", "can you open it?", "open the lease",
		"how do I open it?", ""):
	check(f"no open {message!r}", not chatsave.openWish(message), message)

# Names: the first heading, else the words that asked for the answer, else VisionClaw's own; never a name Windows refuses.
blocks = write.fromMarkdown(ANSWER)
check("name: the first heading", chatsave.nameFor(chatsave.wish("save that as a Word document"), blocks, "make me a plan") == "Garden plan")
poem = write.fromMarkdown("Roses are red,\nviolets are blue.")
check("name: from the request", chatsave.nameFor(chatsave.wish("save that as a Word document"), poem, "write a poem about my cat") == "Poem about my cat",
	chatsave.nameFor(chatsave.wish("save that as a Word document"), poem, "write a poem about my cat"))
check("name: the user's own", chatsave.nameFor(chatsave.wish('save that as a text file called "Plan: spring?"'), blocks, "x") == "Plan spring",
	chatsave.nameFor(chatsave.wish('save that as a text file called "Plan: spring?"'), blocks, "x"))
# The words of the request, without the words that ask (found with the real model on 2026-12-16: "Give me a table
# comparing three screen readers by.xlsx", "List the keyboard shortcuts for copy paste cut undo.csv").
plain = write.fromMarkdown("Some words.")
for asked, name in (
		("Give me a table comparing three screen readers by price, platform and braille support.", "Table comparing three screen readers by price"),
		("List the keyboard shortcuts for copy, paste, cut, undo and redo in Windows as a table.", "Keyboard shortcuts for copy paste cut undo and redo"),
		("Can you make me a packing list for a weekend trip?", "Packing list for a weekend trip"),
		("Please write a short letter to my landlord asking to fix the heating.", "Short letter to my landlord asking to fix the heating"),
		("Explain photosynthesis", "Photosynthesis"),
		("Make", chatsave.DEFAULT_NAME)):
	got = chatsave.nameFor(chatsave.wish("save that as a Word document"), plain, asked)
	check(f"name from the request: {asked!r}", got == name, got)
# A table saved alone is not named by a heading that comes after it.
schedule = write.fromMarkdown("A sample schedule.\n\n| Day | Subject |\n|---|---|\n| Monday | Maths |\n\n### Tips for it\n\n- Rest")
got = chatsave.nameFor(chatsave.wish("save the table as an Excel workbook"), schedule, "Make a weekly study schedule as a table.")
check("name: a table with no heading over it", got == "Weekly study schedule as a table", got)
got = chatsave.nameFor(chatsave.wish("save that as a Word document"), schedule, "Make a weekly study schedule as a table.")
check("name: the whole answer, its heading after the table", got == "Weekly study schedule as a table", got)
check("name: VisionClaw's own", chatsave.nameFor(chatsave.wish("save that as a Word document"), poem, "???") == chatsave.DEFAULT_NAME)
check("name: the table's heading", chatsave.nameFor(chatsave.wish("save the table as an Excel workbook"), blocks, "x") == "Costs",
	chatsave.nameFor(chatsave.wish("save the table as an Excel workbook"), blocks, "x"))
# The table alone: with the heading over it.
only = chatsave.blocksFor(chatsave.wish("save the table as an Excel workbook"), blocks)
check("table only", [block.kind for block in only] == [model.HEADING, model.TABLE] and only[0].text == "Costs",
	[(block.kind, block.text) for block in only])
check("no table", chatsave.blocksFor(chatsave.wish("save the table as an Excel workbook"), poem) == [])

# The answer that is meant: the last one with words, never a turn of the saving itself.
conversation = chat.Conversation()
check("source: none yet", chatsave.source(conversation) is None)
conversation.add(chat.YOU, "make a garden plan")
first = conversation.add(chat.VISIONCLAW, ANSWER)
conversation.add(chat.YOU, "save that as a Word document")
conversation.add(chat.VISIONCLAW, 'Saved the last answer as a Word document, "Garden plan.docx", in Documents.',
	forModel=chatsave.forModelText("the last answer", "Word document", "Garden plan.docx", "Documents"))
check("source: past the saving", chatsave.source(conversation) is first)
check("source: what asked for it", chatsave.askedFor(conversation, first) == "make a garden plan")
conversation.add(chat.YOU, "write more")
conversation.add(chat.VISIONCLAW, "", chat.FAILED)
check("source: past a failed one", chatsave.source(conversation) is first)

# --- The chat's own route: saving comes first; "open it" only right after a save ---

check("route: save", chatdo.route("save that as a Word document in Documents", [], None).kind == chatdo.SAVE)
check("route: save beside a file", chatdo.route("save the table as a spreadsheet", [], None).kind == chatdo.SAVE)
check("route: open after a save", chatdo.route("open it", [], None, saved={"path": "x"}).kind == chatdo.OPENED)
check("route: open without a save", chatdo.route("open it", [], None).kind != chatdo.OPENED)

# --- Whole turns, with the user's own folders in a folder of the test's own ---


class Runtime:
	"""No model answers a turn of saving: a stand-in that fails the test where one is asked."""

	def __init__(self, talk=""):
		self.talk = talk
		self.asked = []
		self.small = False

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
		if onText is not None:
			onText(self.talk)
		return self.talk


class Speaker:
	def __init__(self, cancel, onFirst):
		self.fed, self.onFirst = [], onFirst

	def feed(self, text):
		if text and not self.fed:
			self.onFirst()
		self.fed.append(text)

	def flush(self):
		pass


root = tempfile.mkdtemp(prefix="vc-chatsave-")
own = {key: os.path.join(root, "own", key.capitalize()) for key in ("desktop", "documents", "downloads", "pictures", "music", "videos")}
for path in own.values():
	os.makedirs(path)


def chatOn(answers=(), confirm=True, runtime=None, recorded=True):
	data = tempfile.mkdtemp(prefix="data-", dir=root)
	record = {"asked": [], "opened": [], "spoken": []}
	plugin = types.SimpleNamespace(
		models=types.SimpleNamespace(get=lambda ident: None, isInstalled=lambda entry: True),
		runtime=runtime or Runtime(), board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=data,
		clawTask=None, skills=None, _speakingCancel=None)
	if recorded:
		plugin.changes = changes.ChangeLog(os.path.join(data, "changes.json"))
	session = chattools.Session(plugin, record["spoken"].append, lambda cancel, onFirst: Speaker(cancel, onFirst), lambda f, *a: f(*a))
	pending = list(answers)

	def askUser(question, choices, cancel=None):
		record["asked"].append((question, list(choices)))
		return pending.pop(0) if pending else None

	session.askUser = askUser
	session.userFolders = lambda: dict(own)
	session.openFile = lambda path: record["opened"].append(path)
	session.confirmChanges = lambda: confirm
	session.language = lambda: "en_GB"
	session.conversation.add(chat.YOU, "make a garden plan")
	session.conversation.add(chat.VISIONCLAW, ANSWER)
	return session, record


def turn(session, message):
	shown, ended = [], []
	refused = session.send(message, "auto", shown.append, ended.append)
	if refused:
		return refused, None
	session.thread.join(30)
	check(f"ended: {message!r}", not session.thread.is_alive())
	return "", session.conversation.turns[-1]


def there(*parts):
	return os.path.exists(os.path.join(*parts))


logs = os.path.join(root, "logs")
os.makedirs(logs)
debuglog.start(logs, debuglog.DETAILED)
debuglog.log("test", "OUTSIDE-THE-CHAT line")
try:
	# "save that as a Word document in Documents": asked, saved, read back, offered to be opened, on the list of changes.
	session, record = chatOn(answers=[0])
	refused, answer = turn(session, "save that as a Word document in Documents")
	path = os.path.join(own["documents"], "Garden plan.docx")
	check("word: not refused", not refused, refused)
	check("word: saved", there(path), os.listdir(own["documents"]))
	check("word: asked first", len(record["asked"]) == 1 and '"Garden plan.docx"' in record["asked"][0][0]
		and "Word document" in record["asked"][0][0] and "Documents" in record["asked"][0][0], record["asked"])
	check("word: said", 'Saved the last answer as a Word document, "Garden plan.docx", in Documents.' in answer.text, answer.text)
	check("word: read back", "reads back the same" in answer.text, answer.text)
	check("word: offered to open", 'Say "open it" to open it.' in answer.text, answer.text)
	check("word: undo said", '"undo that"' in answer.text, answer.text)
	check("word: no model asked", not session.plugin.runtime.asked, session.plugin.runtime.asked)
	check("word: told to the model as a note", answer.forModel.startswith("(VisionClaw saved"), answer.forModel)
	check("word: done", answer.state == chat.DONE, answer.state)
	doc = documents.read(path)
	check("word: a real heading", any(block.kind == model.HEADING and block.text == "Garden plan" and block.level == 1 for block in doc.blocks))
	check("word: a real table", any(block.kind == model.TABLE and block.rows[0] == ["Item", "Cost"] for block in doc.blocks))
	check("word: its title", doc.title == "Garden plan", doc.title)
	with open(path, "rb") as handle:
		first = handle.read()
	check("word: the language", b"en-GB" in __import__("zipfile").ZipFile(path).read("word/styles.xml"))
	entries = session.plugin.changes._load()
	check("word: on the list of changes", entries and entries[-1]["setting"] == "file:write" and entries[-1]["new"] == path, entries)
	check("word: the request not kept", entries and entries[-1]["request"] == scrub.CHAT_REQUEST, entries and entries[-1]["request"])
	check("word: its digest kept", entries and len(entries[-1].get("digest", "")) == 64 and entries[-1].get("size") == len(first), entries)

	# "open it", right after: opened, and no model.
	refused, opened = turn(session, "open it")
	check("open: opened", record["opened"] == [path], record["opened"])
	check("open: said", 'Opening "Garden plan.docx".' in opened.text, opened.text)
	check("open: no model asked", not session.plugin.runtime.asked)

	# The same again: never over the file that is there; a number is added, and the question says so.
	record["asked"].clear()
	session.askUser = lambda question, choices, cancel=None: record["asked"].append((question, list(choices))) or 0
	refused, again = turn(session, "save that as a Word document in Documents")
	second = os.path.join(own["documents"], "Garden plan (2).docx")
	check("again: a number added", there(second), os.listdir(own["documents"]))
	with open(path, "rb") as handle:
		check("again: the first file unchanged", handle.read() == first)
	check("again: asked with the number", record["asked"] and '"Garden plan (2).docx"' in record["asked"][0][0]
		and "nothing is written over" in record["asked"][0][0], record["asked"])
	check("again: the source past the save turns", "Garden plan (2).docx" in again.text and "Garden plan" in again.text, again.text)

	# "open it" after another message is no longer about the file.
	session.conversation.add(chat.YOU, "thanks")
	session.conversation.add(chat.VISIONCLAW, "You are welcome.")
	check("open: only right after", chatdo.route("open it", [], None, saved=session.savedNow()).kind != chatdo.OPENED, session.savedNow())

	# No to the question: nothing written.
	session, record = chatOn(answers=[1])
	refused, answer = turn(session, "save that as a text file in Downloads")
	check("no: nothing written", not os.listdir(own["downloads"]), os.listdir(own["downloads"]))
	check("no: said", answer.text.strip() == chatsave.NOT_SAVED, answer.text)

	# Nobody to ask, and "Confirm changes" on: nothing is written.
	session, record = chatOn()
	session.askUser = None
	refused, answer = turn(session, "save that as a text file in Downloads")
	check("nobody asked: nothing written", not os.listdir(own["downloads"]))

	# "Confirm changes" off: no question, saved.
	session, record = chatOn(confirm=False)
	refused, answer = turn(session, "save that as a text file in Downloads")
	check("no confirm: saved", there(own["downloads"], "Garden plan.txt"), os.listdir(own["downloads"]))
	check("no confirm: no question", not record["asked"], record["asked"])

	# The kind not said: asked, the kinds for a table first; then the usual question.
	session, record = chatOn(answers=[0, 0])
	refused, answer = turn(session, "save the table in Downloads")
	check("kind: asked", record["asked"] and record["asked"][0][0] == chatsave.KIND_QUESTION, record["asked"])
	check("kind: a spreadsheet first", record["asked"] and record["asked"][0][1][0].startswith("Excel workbook"), record["asked"])
	check("kind: every kind offered", record["asked"] and len(record["asked"][0][1]) == len(write.ENDINGS), record["asked"])
	check("kind: saved", there(own["downloads"], "Costs.xlsx"), os.listdir(own["downloads"]))
	workbook = documents.read(os.path.join(own["downloads"], "Costs.xlsx"))
	check("kind: the table's sheet", [block.rows for block in workbook.blocks if block.kind == model.TABLE][0][0] == ["Item", "Cost"])
	check("kind: no word about text left out", "not in it" not in answer.text, answer.text)
	# The kind question answered with Cancel: nothing written.
	session, record = chatOn(answers=[None])
	refused, answer = turn(session, "save that in Music")
	check("kind cancelled: nothing", not os.listdir(own["music"]) and answer.text.strip() == chatsave.NOT_SAVED, answer.text)

	# A table asked for where the answer has none.
	session, record = chatOn(answers=[0])
	session.conversation.add(chat.YOU, "write a poem")
	session.conversation.add(chat.VISIONCLAW, "Roses are red.")
	refused, answer = turn(session, "save the table as an Excel workbook")
	check("no table: said", answer.text.strip() == chatsave.NO_TABLE, answer.text)

	# No answer yet.
	session, record = chatOn(answers=[0])
	session.conversation.turns.clear()
	refused, answer = turn(session, "save that as a Word document")
	check("no answer: said", answer.text.strip() == chatsave.NO_ANSWER, answer.text)
	check("no answer: nothing asked", not record["asked"])

	# A folder inside the user's own: found by its name; one not there is said, and nothing is written.
	session, record = chatOn(answers=[0])
	refused, answer = turn(session, "save it as a text file in my Taxes folder")
	check("no such folder: said", 'No folder called "Taxes"' in answer.text, answer.text)
	os.makedirs(os.path.join(own["documents"], "Taxes"))
	session, record = chatOn(answers=[0])
	refused, answer = turn(session, "save it as a text file in my Taxes folder")
	check("folder inside: saved", there(own["documents"], "Taxes", "Garden plan.txt"), answer.text)
	check("folder inside: said", "in Documents, in Taxes" in answer.text, answer.text)

	# A folder typed out: only inside the user's own folders.
	session, record = chatOn(answers=[0])
	outside = os.path.join(root, "elsewhere")
	os.makedirs(outside)
	refused, answer = turn(session, f"save that as a text file in {outside}")
	check("outside: refused", not os.listdir(outside) and chatsave.ONLY_OWN in answer.text, answer.text)
	session, record = chatOn(answers=[0])
	refused, answer = turn(session, f"save that as a text file in {own['pictures']}")
	check("typed own folder: saved", there(own["pictures"], "Garden plan.txt"), answer.text)

	# A kind VisionClaw does not make.
	session, record = chatOn(answers=[0])
	refused, answer = turn(session, "save that as a PDF")
	check("pdf: said", answer.text.startswith(chatsave.CANNOT.format(kind="PDF")[:30]) and "Word document" in answer.text, answer.text)
	check("pdf: nothing asked", not record["asked"])

	# A name Windows does not take is made one it takes.
	session, record = chatOn(answers=[0])
	refused, answer = turn(session, 'save that as a text file called "Plan: spring?" on the desktop')
	check("name: cleaned", there(own["desktop"], "Plan spring.txt"), os.listdir(own["desktop"]))

	# A stopped answer: saved as far as it was written, and said.
	session, record = chatOn(answers=[0])
	session.conversation.turns[-1].state = chat.STOPPED
	refused, answer = turn(session, "save that as a Markdown file in Videos")
	check("stopped: saved", there(own["videos"], "Garden plan.md"))
	check("stopped: said", chatsave.STOPPED_NOTE in answer.text, answer.text)

	# Every kind, from the chat, reads back the same.
	for ending in write.ENDINGS:
		session, record = chatOn(confirm=False)
		kind = write.SAID[ending]
		refused, answer = turn(session, f"save that as a {kind} called every {ending[1:]} in Music")
		check(f"every kind {ending}: saved", there(own["music"], f"every {ending[1:]}{ending}"), answer.text)
		check(f"every kind {ending}: read back", "reads back the same" in answer.text, answer.text)

	# Only the user's own message starts it: a model's answer or a file's line that says to save does nothing.
	runtime = Runtime(talk="Save that as a Word document in Documents.")
	session, record = chatOn(runtime=runtime)
	before = sorted(os.listdir(own["documents"]))
	refused, answer = turn(session, "what should I do with this plan?")
	check("model's words: nothing saved", sorted(os.listdir(own["documents"])) == before, os.listdir(own["documents"]))
	check("model's words: nothing asked", not record["asked"])

	# Without the list of changes, it is still saved, and undo is not offered.
	session, record = chatOn(answers=[0], recorded=False)
	refused, answer = turn(session, "save that as an Excel workbook in Pictures")
	check("no list: saved", there(own["pictures"], "Garden plan.xlsx"))
	check("no list: undo not said", '"undo that"' not in answer.text, answer.text)
	check("spreadsheet: the text left out said", "not in it" in answer.text, answer.text)

	# Read back: a file that does not read back the same is said to, word for word, and not "the same".
	broken = os.path.join(root, "broken.docx")
	with open(broken, "wb") as handle:
		handle.write(b"not a zip")
	same, said = chatsave.readBack(broken, ".docx", write.fromMarkdown(ANSWER), "Garden plan")
	check("read back: refused", not same and said and "could not read it back" in said, said)
	good = os.path.join(root, "good.docx")
	write.save(good, write.build(".docx", write.fromMarkdown(ANSWER), "Garden plan").data)
	same, said = chatsave.readBack(good, ".docx", write.fromMarkdown(ANSWER), "Garden plan")
	check("read back: the same", same and "reads back the same" in said, said)
	same, said = chatsave.readBack(good, ".docx", write.fromMarkdown(ANSWER + "\nOne more line."), "Garden plan")
	check("read back: a difference said", not same and "One more line" in said and "reads back the same" not in said, said)

	# The question and the answer never name the model or two models.
	for text in (chatsave.NOT_SAVED, chatsave.NO_ANSWER, chatsave.NO_TABLE, chatsave.ONLY_OWN, chatsave.KIND_QUESTION):
		check(f"plain words: {text[:30]!r}", "model" not in text.lower(), text)
finally:
	debuglog.stop()
	text = ""
	for name in os.listdir(logs):
		with open(os.path.join(logs, name), encoding="utf-8", errors="replace") as handle:
			text += handle.read()
	check("log: other lines written", "OUTSIDE-THE-CHAT" in text, text[:300])
	for word in ("garden", "word document", "taxes", "saved the last answer", "plan spring"):
		check(f"log: nothing of {word!r}", word not in text.lower(), text[-600:])
	shutil.rmtree(root, ignore_errors=True)

check("the test's folder is gone", not os.path.exists(root))
if failures:
	print(f"\n{len(failures)} failed.")
	sys.exit(1)
print("All chat-saving tests passed.")
print("OK")
