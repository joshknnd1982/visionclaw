# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The whole chat saved as a document from the VisionClaw chat (Group 8b, idea 18 of docs/PLAN-chatbot.md,
claw/chatexport.py), in folders of the test's own:
- what a message asks, by plain code, on the set to write from; no message of another chat set, no known request and no
  request of an older evaluation set is taken;
- the document: the title, a heading for each message of the user's, an answer's own headings under it, lists and tables kept,
  a long message whole, a stopped answer said, what looks like a secret left out of VisionClaw's words;
- every kind written and read back with VisionClaw's own readers: the same headings, lists and tables;
- whole turns: asked first, the kind asked where the words name none, never over a file, "open it", "undo that" on the list of
  changes, a no, an empty chat, a chat opened again, no model asked; "save that" after "are you sure?" is the answer, not the
  check; nothing in VisionClaw's log.

  python tests/test_chatexport.py
"""
import builtins
import contextlib
import glob
import json
import os
import shutil
import sys
import tempfile
import types

import harness  # noqa: F401

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

import eval_chatexport  # noqa: E402
from visionClaw import chattools  # noqa: E402
from visionClaw.claw import busy, changes, chat, chatexport, chatsave, chatsend, debuglog, documents  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw.documents import model  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
failures = []


def check(name, condition, detail=""):
	if not condition:
		failures.append(f"{name}: {detail}")


# --- What a message asks ---
with open(os.path.join(HERE, "eval", "chat-export.json"), encoding="utf-8") as handle:
	for case in json.load(handle)["items"]:
		got = eval_chatexport.described(chatexport.wish(case["message"]))
		check(f"wish {case['message']!r}", got == case["expect"], got)
check("save this chat is the chat's own", chat.wish("save this chat")[0] == chat.SAVE and chatexport.wish("save this chat") is None)
check("the button's words", chatexport.wish(chatexport.WORDS) is not None and chat.wish(chatexport.WORDS)[0] == chat.TALK)
taken = []
for path in sorted(glob.glob(os.path.join(HERE, "eval", "*.json"))):
	name = os.path.basename(path)[:-5]
	if name.startswith("chat-export"):
		continue
	with open(path, encoding="utf-8") as handle:
		data = json.load(handle)

	def walk(value):
		if isinstance(value, dict):
			for key, one in value.items():
				if isinstance(one, str):
					if key in ("request", "message", "say", "ask", "save", "text") and chatexport.wish(one) is not None:
						taken.append((name, one))
				else:
					walk(one)
		elif isinstance(value, list):
			for one in value:
				if isinstance(one, str):
					if chatexport.wish(one) is not None:
						taken.append((name, one))
				else:
					walk(one)
	walk(data)
# Written for Phase 7a as requests that are not about the last answer: the whole chat is this idea's.
taken = [one for one in taken if one not in (("chat-save-held", "save this chat as a Word document"),
	("chat-save-held2", "export the chat to a text file"))]
check("nothing else taken", not taken, taken)

# --- The document ---
LONG = "I have a long story about my garden, and it goes on for quite a while before it comes to the question I want to ask you, which is this one.\nWhat should I plant first?"
ANSWER = """Plant these first.

## In spring

- Peas
- Radishes

### Tools

| Item | Cost |
|---|---|
| Spade | 25 |
| Rake | 18 |

The key is sk-abcdefghijklmnopqrstuvwxyz123456."""


def talk():
	conversation = chat.Conversation()
	conversation.add(chat.YOU, "What grows in shade?")
	conversation.add(chat.VISIONCLAW, "Ferns and hostas do.")
	conversation.add(chat.VISIONCLAW, "Attached Plan.docx, a Word file of 2 pages.")
	conversation.add(chat.YOU, LONG)
	conversation.add(chat.VISIONCLAW, ANSWER, added="From page 1.")
	conversation.add(chat.YOU, "and then?")
	conversation.add(chat.VISIONCLAW, "Then you wa", state=chat.STOPPED)
	conversation.modelName = "Qwen3.5 9B"
	return conversation


conversation = talk()
made = chatexport.blocks(conversation.turns, chatexport.titleOf(conversation), "December 21, 2026", "Qwen3.5 9B")
headings = [(block.level, block.text) for block in made if block.kind == model.HEADING]
check("headings", headings[0][0] == 1 and headings[1] == (2, "You: What grows in shade?") and headings[2][0] == 2
	and headings[2][1].startswith("You: I have a long story") and headings[2][1].endswith(" ...")
	and headings[3:5] == [(3, "In spring"), (4, "Tools")] and headings[5] == (2, "You: and then?"), headings)
texts = [block.text for block in made]
check("the long message whole", all(line in texts for line in LONG.splitlines()), texts)
check("who says what", "VisionClaw: Ferns and hostas do." in texts and "VisionClaw: Plant these first." in texts
	and "VisionClaw: Attached Plan.docx, a Word file of 2 pages." in texts, texts)
check("what plain code added", "From page 1." in texts, texts)
check("the stopped answer", any("stopped before it was complete" in text for text in texts), texts)
check("the lists and the table", [block.kind for block in made].count(model.TABLE) == 1
	and sum(1 for block in made if block.kind == model.ITEM) == 2, [block.kind for block in made])
check("a secret of an answer's", not any("sk-abcdef" in text for text in texts), texts)
check("the first lines", "December 21, 2026" in texts[1] and "Qwen3.5 9B" in texts[1], texts[1])
check("an answer that begins with a list", chatexport._answer("- one\n- two")[0].text == "VisionClaw:")
check("nothing said", chatexport.blocks([], "Chat") == [])
check("how much", chatexport.whatText(conversation.turns) == "the whole chat, 7 messages,", chatexport.whatText(conversation.turns))

# "Save that" and "put that in my email" right after "are you sure?" mean the answer, not the check.
after = chat.Conversation()
after.add(chat.YOU, "write a note")
wanted = after.add(chat.VISIONCLAW, "Dear Ann, the plan is ready.")
after.add(chat.YOU, "are you sure?")
after.add(chat.VISIONCLAW, "Yes. Looked up again.", forModel="(VisionClaw looked its last answer up again: Yes.)")
after.add(chat.YOU, "what can I ask?")
after.add(chat.VISIONCLAW, "You can ask ...", forModel="(VisionClaw said, about what can be asked: You can ask ...)")
check("save that means the answer", chatsave.source(after) is wanted, chatsave.source(after).text)
check("so does sending it", all(chatsend.isSendTurn(turn) for turn in after.turns[3::2]) and not chatsend.isSendTurn(wanted))

# --- Whole turns ---


class Runtime:
	"""No model answers a turn of saving: asked holds what was asked."""

	def __init__(self):
		self.asked = []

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
		return "Model talk."


class Speaker:
	def __init__(self, cancel, onFirst):
		self.onFirst = onFirst

	def feed(self, text):
		if text:
			self.onFirst()

	def flush(self):
		pass


root = tempfile.mkdtemp(prefix="vc-chatexport-")
own = {key: os.path.join(root, "own", key.capitalize()) for key in ("desktop", "documents", "downloads", "pictures", "music", "videos")}
for path in own.values():
	os.makedirs(path)


def chatOn(answers=(), confirm=True, conversation=None):
	data = tempfile.mkdtemp(prefix="data-", dir=root)
	record = {"asked": [], "opened": []}
	plugin = types.SimpleNamespace(
		models=types.SimpleNamespace(get=lambda ident: None, isInstalled=lambda entry: True), runtime=Runtime(),
		board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=data, clawTask=None, skills=None,
		_speakingCancel=None, changes=changes.ChangeLog(os.path.join(data, "changes.json")))
	session = chattools.Session(plugin, lambda text: None, lambda cancel, onFirst: Speaker(cancel, onFirst), lambda f, *a: f(*a))
	pending = list(answers)

	def askUser(question, choices, cancel=None):
		record["asked"].append((question, list(choices)))
		return pending.pop(0) if pending else None

	session.askUser = askUser
	session.userFolders = lambda: dict(own)
	session.openFile = lambda path: record["opened"].append(path)
	session.confirmChanges = lambda: confirm
	session.language = lambda: "en_US"
	if conversation is not None:
		session.conversation = conversation
	return session, record


def turn(session, message):
	refused = session.send(message, "auto", None, lambda turn: None)
	check(f"sent {message!r}", not refused, refused)
	session.thread.join(30)
	return session.conversation.turns[-1]


debuglog.start(os.path.join(root, "logs"), debuglog.DETAILED)
try:
	for kind, words, name in ((".docx", "a Word document", "Word"), (".odt", "a Writer document", "Writer"), (".html", "a web page", "web page"),
			(".txt", "a text file", "text"), (".md", "a Markdown file", "Markdown")):
		session, record = chatOn(answers=[0], conversation=talk())
		answer = turn(session, f"save this chat as {words} called Garden talk {kind[1:]}")
		path = os.path.join(own["documents"], f"Garden talk {kind[1:]}{kind}")
		check(f"{kind}: saved", os.path.isfile(path), (answer.text, os.listdir(own["documents"])))
		if not os.path.isfile(path):
			continue
		check(f"{kind}: asked", len(record["asked"]) == 1 and "the whole chat, 7 messages," in record["asked"][0][0]
			and name.lower() in record["asked"][0][0].lower(), record["asked"])
		check(f"{kind}: read back the same", "reads back the same" in answer.text, answer.text)
		check(f"{kind}: open and undo said", '"open it"' in answer.text and '"undo that"' in answer.text, answer.text)
		check(f"{kind}: no model", not session.plugin.runtime.asked, session.plugin.runtime.asked)
		doc = documents.read(path)
		whole = " ".join(block.text for block in doc.blocks) + " ".join(" ".join(row) for block in doc.blocks for row in block.rows or [])
		check(f"{kind}: all of it", all(text in whole for text in ("What grows in shade?", "Ferns and hostas do.", "What should I plant first?",
			"Radishes", "Spade", "From page 1.")), whole)
		check(f"{kind}: not the request itself", "save this chat as" not in whole, whole)
		if kind != ".txt":
			levels = [block.level for block in doc.blocks if block.kind == model.HEADING]
			check(f"{kind}: heading levels", levels[:2] == [1, 2] and 3 in levels, levels)
	# The kind asked for, where the words name none; its name from the first message; "open it".
	session, record = chatOn(answers=[0, 0], conversation=talk())
	answer = turn(session, "export this chat")
	check("which kind", record["asked"][0][0] == chatsave.KIND_QUESTION and len(record["asked"][0][1]) == 3, record["asked"])
	saved = [name for name in os.listdir(own["documents"]) if name.startswith("Grows in shade") and name.endswith(".docx")]
	check("named by the chat", len(saved) == 1, os.listdir(own["documents"]))
	turn(session, "open it")
	check("opened", record["opened"] and record["opened"][0].endswith(saved[0]), record["opened"])
	entries = session.plugin.changes._load()
	check("on the list of changes", entries and entries[-1]["setting"] == "file:write", entries)
	# Never over a file; a no; a kind it cannot make; nothing in the chat.
	session, record = chatOn(answers=[0], conversation=talk())
	before = sorted(os.listdir(own["documents"]))
	turn(session, "save this chat as a Word document called Garden talk docx")
	check("never over a file", len(os.listdir(own["documents"])) == len(before) + 1 and "Garden talk docx (2).docx" in
		os.listdir(own["documents"]), os.listdir(own["documents"]))
	session, record = chatOn(answers=[1], conversation=talk())
	before = sorted(os.listdir(own["desktop"]))
	answer = turn(session, "save this chat as a web page on my desktop")
	check("a no", answer.text == chatsave.NOT_SAVED and sorted(os.listdir(own["desktop"])) == before, answer.text)
	session, record = chatOn(conversation=talk())
	check("a PDF", "PDF" in turn(session, "save this chat as a pdf").text and not record["asked"])
	session, record = chatOn()
	check("an empty chat", turn(session, "export this chat as a Word document").text == chatexport.NOTHING)
	# A chat saved and opened again.
	session, record = chatOn(answers=[0], conversation=talk())
	session.open(session.save())
	answer = turn(session, "save this chat as a Writer document called Again")
	check("an opened chat", os.path.isfile(os.path.join(own["documents"], "Again.odt")) and "7 messages" in answer.text, answer.text)

	written = ""
	for path in glob.glob(os.path.join(root, "logs", "**", "*"), recursive=True):
		if os.path.isfile(path):
			with open(path, encoding="utf-8", errors="replace") as handle:
				written += handle.read()
	for private in ("Ferns", "Garden talk", "shade"):
		check(f"not in the log: {private}", private not in written)
finally:
	debuglog.stop()
	shutil.rmtree(root, ignore_errors=True)

print(f"{len(failures)} failed")
for line in failures:
	print("FAIL", line)
if not failures:
	print("OK")
sys.exit(1 if failures else 0)
