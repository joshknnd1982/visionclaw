# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Documents in the VisionClaw chat, Phase 2b of docs/PLAN-chatbot.md, with documents the test makes (tests/chatdocbuild.py)
and a scripted model:
- what a message asks of the attached files, by plain code, and that messages about something else are not taken;
- the sentence said when a file is attached, and why one is not (attached already, too many, a picture, a kind VisionClaw
  does not read, a folder);
- a part read aloud word for word, in pieces, "next"; lists, counts, "where does it mention", with places, also the
  heading of a Markdown file's line;
- the passages for a question, numbered, each with its place; the number turned into its place as the answer comes; an
  answer held against the file a sentence at a time; where an answer came from, and "show me where";
- summaries made part by part, progress said, a stop that says what was covered, a workbook counted by plain code first;
- whole turns: files attached on a worker thread, a locked PDF opened with a password asked for once and kept nowhere,
  an old format through a stand-in for LibreOffice whose folder is deleted, plain answers without a model, questions,
  the very smallest model choosing a passage and quoting it, files taken away, a new chat;
- instructions written inside a file do nothing: they reach a model only as passages to read, a part read aloud is never
  sent back as the model's own words, and an answer that says it did something is followed by "Nothing on your computer
  was changed";
- nothing of any of it is written to VisionClaw's log.
No model is run, nothing is installed, no file of the user's is read.

  python tests/test_chatdocs.py
"""
import builtins
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import types

import harness  # noqa: F401

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

import chatdocbuild  # noqa: E402
import docbuild  # noqa: E402
from visionClaw import chattools  # noqa: E402
from visionClaw.claw import busy, chat, chatdocs, debuglog, documents, prompts, worksheet  # noqa: E402
from visionClaw.claw import runtime as runtimeModule  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw.catalog import VISION  # noqa: E402

failures = []


def check(name, condition, detail=""):
	if not condition:
		failures.append(f"{name}: {detail}")


EVERYDAY = {"id": "qwen9", "role": VISION, "name": "Qwen3.5 9B", "quant": "Q4_K_M", "small": False, "file": "a.gguf"}
TINY = {"id": "qwen08", "role": VISION, "name": "Qwen3.5 0.8B", "quant": "Q4_K_M", "small": True, "suggest": False,
	"file": "c.gguf"}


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
	"""The real runtime's choice of model with a scripted engine: script(messages, options) gives the answer."""
	entry = runtimeModule.ModelRuntime.entry
	chatting = runtimeModule.ModelRuntime.chatting
	inChat = runtimeModule.ModelRuntime.inChat
	inHardCase = runtimeModule.ModelRuntime.inHardCase
	noting = runtimeModule.ModelRuntime.noting

	def __init__(self, models, settingsModel, script):
		self.catalog = models
		self._settings = lambda: {"visionModel": settingsModel, "coderModel": settingsModel}
		self._local = threading.local()
		self.script = script
		self.calls = []
		self.gate = None
		self.gateAt = None

	def contextCeiling(self, role):
		return None

	def gemmaThinking(self):
		return "follow"

	def loaded(self, role):
		return True

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		self.calls.append(([dict(m) for m in messages], dict(options or {})))
		debuglog.log("engine", "PRIVATE-ENGINE-PROMPT " + messages[-1]["content"])
		if self.gateAt is not None and len(self.calls) == self.gateAt and self.gate is not None:
			self.gate.wait(5)
		if cancel is not None and cancel.is_set():
			return None
		answer = self.script(messages, options or {})
		for at in range(0, len(answer), 5):
			if cancel is not None and cancel.is_set():
				return None
			if onText is not None:
				onText(answer[at:at + 5])
		return answer


class Speaker:
	def __init__(self, cancel, onFirst):
		self.fed, self.onFirst, self.cancel = [], onFirst, cancel

	def feed(self, text):
		if text and not self.fed:
			self.onFirst()
		if not self.cancel.is_set():
			self.fed.append(text)

	def flush(self):
		pass


def makeSession(entry, script, folder):
	models = Models([entry])
	runtime = Runtime(models, entry["id"], script)
	speakers, said = [], []
	plugin = types.SimpleNamespace(
		models=models, runtime=runtime, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=folder,
		workDir=os.path.join(folder, "work"), clawTask=None, orchestrator=None, skills=None, _speakingCancel=None)

	def speaker(cancel, onFirst):
		speakers.append(Speaker(cancel, onFirst))
		return speakers[-1]

	session = chattools.Session(plugin, said.append, speaker, lambda f, *a: f(*a), model="")
	return session, runtime, speakers, said


def attach(session, paths, **kwargs):
	ended = []
	refused = session.attach(paths, ended.append, **kwargs)
	if refused:
		return refused
	session.thread.join(20)
	check("attach ended", not session.thread.is_alive() and ended)
	return ""


def turn(session, message):
	shown, ended = [], []
	refused = session.send(message, "auto", shown.append, ended.append)
	if refused:
		return refused, None, ""
	session.thread.join(20)
	check("turn ended", not session.thread.is_alive(), message)
	return "", ended[0] if ended else None, "".join(shown)


def numberOf(text, words):
	"""The number of the passage in a message to the model that holds words."""
	for found in re.finditer(r"\[(\d+)\] \(([^)\n]*)\)\n(.*?)(?=\n\n\[\d+\] \(|\n\nAfter each|\Z)", text, re.S):
		if words in found.group(3):
			return int(found.group(1))
	return None


folder = tempfile.mkdtemp(prefix="vc-chatdocs-")
try:
	debuglog.start(os.path.join(folder, "logs"), debuglog.DETAILED)
	made, _set = chatdocbuild.buildSet("chat-docs", os.path.join(folder, "docs"))
	read = {key: chatdocs.Attached(path, documents.read(path), 1) for key, path in made.items()}
	garden, meeting, budget, recipe, report = (read[key] for key in ("garden", "meeting", "budget", "recipe", "report"))
	four = chatdocs.numbered([garden, meeting, budget, recipe])

	# --- What a message asks, by plain code ---
	asks = {
		"read slide 2": (chatdocs.READ, ("slide", 2)),
		"read page 2 of the report": None,
		"list the headings": (chatdocs.LIST, None),
		"what sheets are in the budget?": (chatdocs.LIST, None),
		"how many slides are there?": (chatdocs.COUNT, None),
		"where does it mention compost?": (chatdocs.MENTIONS, None),
		"summarize it briefly": (chatdocs.SUMMARY, ("whole", None)),
		"give me a detailed summary of the budget": (chatdocs.SUMMARY, ("whole", None)),
		"show me where": (chatdocs.WHERE, None),
		"attach my tax return": (chatdocs.ATTACH, None),
		"take the soup away": (chatdocs.DETACH, None),
	}
	for message, want in asks.items():
		found = chatdocs.wish(message, four)
		if want is None:
			continue
		check(f"wish {message}", found is not None and found.kind == want[0] and (want[1] is None or found.part == want[1]),
			found)
	check("length short", chatdocs.wish("summarize it briefly", four).length == chatdocs.SHORT)
	check("length detailed", chatdocs.wish("give me a detailed summary of the budget", four).length == chatdocs.DETAILED)
	check("file named", chatdocs.wish("give me a detailed summary of the budget", four).file is budget)
	check("file with the heading", chatdocs.wish("read the section Costs", four).file is garden)
	check("file with slides", chatdocs.wish("list the slides", four).file is meeting)
	check("next only while reading", chatdocs.wish("next", four, reading=False) is None
		and chatdocs.wish("next", four, reading=True).kind == chatdocs.NEXT)
	for message in ("tell me a joke", "what is the capital of France?", "how do I read a book faster?",
			"write a poem about spring", "list your favourite movies", "summarize our conversation", "read that again",
			"next time, be shorter", "where are you from?", "how many legs does a spider have?"):
		found = chatdocs.wish(message, four)
		check(f"not about the files: {message}", found is None, found)
	check("no file named", chatdocs.wish("summarize this document", []).kind == chatdocs.NO_FILE)
	check("talk without files", chatdocs.wish("summarize the history of Rome", []) is None)

	# --- Attaching: the sentence, and why not ---
	said = chatdocs.attachedText(meeting)
	check("attach sentence", said.startswith("Attached Club meeting March.pptx, a PowerPoint file of 4 slides, with ")
		and "1 hidden slide" in said and said.endswith("Slide 4 is hidden: not shown in a slide show."), said)
	check("attached already", chatdocs.attachProblem(garden.path, four).endswith("is attached already."))
	check("too many", chatdocs.attachProblem(report.path, four * 2).startswith("At most 8 files"))
	# A picture is no longer refused before it is read (Phase 3): claw/chatpics.py reads it, or says why it cannot.
	check("picture", chatdocs.attachProblem(os.path.join(folder, "beach.jpg"), four) == "")
	# A recording is no longer refused before it is read (Group 8b, idea 9): it is transcribed, or why not is said.
	check("recording", chatdocs.attachProblem(os.path.join(folder, "song.mp3"), four) == "")
	check("unknown kind", chatdocs.attachProblem(os.path.join(folder, "setup.exe"), four).startswith(
		"VisionClaw does not read files of the kind .exe"))
	check("folder", chatdocs.attachProblem(folder, []).endswith("Attach the files in it, not the folder."))
	check("take away named", chatdocs.toTakeAway("the lentil soup", four) == [recipe])
	check("take away all", chatdocs.toTakeAway("all", four) == four)
	check("take away none", chatdocs.toTakeAway("the minutes", four) == [])
	check("taken text", chatdocs.takenAwayText([recipe], four).startswith("Took Lentil soup.md away from the chat"))

	# --- Read aloud, word for word, in pieces ---
	answer, reading, _blocks = chatdocs.readAnswer(garden, ("heading", "Watering"))
	check("read heading", answer.startswith("The section Watering of Vegetable garden guide.docx:")
		and "Water the beds every morning before 9 o'clock." in answer and reading.done(), answer)
	longFile = os.path.join(folder, "long.txt")
	lines = [f"Line {number} of the long file says something about item {number}." for number in range(1, 121)]
	with open(longFile, "w", encoding="utf-8") as handle:
		handle.write("\n".join(lines))
	long = chatdocs.Attached(longFile, documents.read(longFile))
	first, reading, _blocks = chatdocs.readAnswer(long, ("whole", None))
	check("in pieces", reading is not None and len(reading.parts) > 2 and "Say next for part 2 of" in first, first[-80:])
	rest = [chatdocs.nextAnswer(reading) for _ in range(len(reading.parts) - 1)]
	check("last piece", rest[-1].endswith("That was the last part.") and reading.done(), rest[-1][-60:])
	every = "\n".join(reading.parts)
	check("nothing lost", all(line in every for line in lines), len(every))
	check("end", chatdocs.nextAnswer(reading).startswith("That was the end of"))
	check("hidden slide read", "turn off the computer's sound" in chatdocs.readAnswer(meeting, ("slide", 4))[0])

	# --- Lists, counts, mentions ---
	check("headings", chatdocs.listAnswer(garden, chatdocs.HEADINGS).startswith("Vegetable garden guide.docx has 5 headings"))
	check("comments", "Maria: Check the size of the barrel." in chatdocs.listAnswer(garden, chatdocs.COMMENTS))
	check("footnotes", "Frost dates differ by region." in chatdocs.listAnswer(garden, chatdocs.FOOTNOTES))
	check("no charts", chatdocs.listAnswer(garden, chatdocs.CHARTS) == "Vegetable garden guide.docx has no charts.")
	check("count slides", chatdocs.countAnswer(meeting, "slides") == "Club meeting March.pptx has 4 slides, 1 of them hidden.")
	mentions = chatdocs.mentionsAnswer(garden, "rain barrel")
	check("mentions places", "in 2 places" in mentions and "Under the heading Watering" in mentions
		and "Under the heading Costs" in mentions, mentions)
	check("mentions markdown heading", "Line 20, under the heading Notes" in chatdocs.mentionsAnswer(recipe, "fridge"))
	check("does not mention", chatdocs.mentionsAnswer(garden, "pumpkins") == "Vegetable garden guide.docx does not mention pumpkins.")

	# --- Passages for a question, and the places in the answer ---
	given = chatdocs.relevant([garden], "how much does the rain barrel cost?", 400)
	check("passages with place", given and all(one.piece.address.words() for one in given), given)
	check("unrelated talk gets none", chatdocs.relevant(four, "tell me a joke", 100000, fallback=False) == [])
	check("pointing gets the start", chatdocs.relevant([garden], "what is this about?", 300) != [])
	cited = chatdocs.Cited(given)
	barrel = next(one for one in given if "Rain barrel" in one.piece.text)
	pieces = [cited.feed(part) for part in ("It costs 85 dollars [", str(barrel.number), "]. Seeds are 25 [99].")]
	out = "".join(pieces) + cited.finish()
	check("number to place", "(under the heading Costs)" in out and "[" not in out, out)
	check("used", cited.used == [barrel])
	grounded = chatdocs.Grounded(["The rain barrel costs 85 dollars."])
	shown = grounded.feed("It costs 85 dollars [3]. ") + grounded.feed("Delivery is 120 dollars. Then more.") + grounded.finish()
	check("grounded stops", shown == "It costs 85 dollars [3]. " and grounded.madeUp == ["120"], (shown, grounded.madeUp))
	text, best = chatdocs.fallbackText("how much does the barrel cost", given, ["120"])
	check("fallback words", text.startswith("The answer went on to name 120") and best is not None, text)
	line, best = chatdocs.sourcesLine("The rain barrel costs 85 dollars.", given)
	check("sources line", line == "From under the heading Costs.", line)
	where, markdown = chatdocs.whereText([("page 3 of X", "Words")]), chatdocs.whereMarkdown([("page 3 of X", "Words *a*")])
	check("where text", where.startswith("The last answer came from page 3 of X."), where)
	check("where markdown", markdown.startswith("## Page 3 of X\n\nWords"), markdown)

	# --- Summaries, part by part ---
	big = os.path.join(folder, "Big notes.md")
	sections = ["# Big notes"]
	for name in ("Alpha", "Bravo", "Charlie", "Delta"):
		sections.append(f"## {name}")
		sections.append(" ".join(f"The {name} section says fact number {number} about {name}." for number in range(1, 30)))
	with open(big, "w", encoding="utf-8") as handle:
		handle.write("\n\n".join(sections))
	bigItem = chatdocs.Attached(big, documents.read(big))
	parts, _place = chatdocs.summaryParts(bigItem, ("whole", None), 1500)
	check("parts", len(parts) >= 4 and parts[1].place.startswith("the section Bravo"), [one.place for one in parts])
	check("checked summary", chatdocs.checkedSummary("It says fact number 3 about Alpha.", parts[0].text)
		== "It says fact number 3 about Alpha.")
	check("checked summary falls back", chatdocs.checkedSummary("It says 77 things.", "Only words. Here.").startswith(
		"In the file's own words:"))
	facts = chatdocs.workbookFacts(budget.doc)
	check("workbook facts", "On Household, the row Total says: Monthly 1710; Yearly 20520." in facts, facts)
	guard = chatdocs.NoteGuard()
	check("note held", guard.feed("(Vision") + guard.feed("Claw read the list, from the file.)") + guard.finish() == ""
		and guard.copied)
	guard = chatdocs.NoteGuard()
	check("brackets of an answer kept", guard.feed("(Vis") + guard.feed("itors came early.) Then") + guard.feed(" more.")
		+ guard.finish() == "(Visitors came early.) Then more." and not guard.copied)
	guard = chatdocs.NoteGuard()
	check("answer after a note", guard.feed("(VisionClaw read it.) The answer is 4.") + guard.finish() == " The answer is 4."
		and guard.copied)
	# Found with the real model in Phase 3: a note about an equation has brackets of its own, and ")/2a)" was let through.
	guard = chatdocs.NoteGuard()
	said = guard.feed("(VisionClaw read Equation 1 to the user, from the file: x=(-b±sqrt(b^2") + guard.feed("-4ac))/2a)\n\nThis is")
	said += guard.feed(" the quadratic formula.") + guard.finish()
	check("a note with brackets of its own", said.strip() == "This is the quadratic formula." and guard.copied, said)
	check("covered", chatdocs.coveredText(bigItem, [("the section Alpha", "A.")], 4).startswith("Stopped after part 1 of 4"))

	# --- Whole turns with a scripted model ---
	asked = []

	def script(messages, options):
		system, user = messages[0]["content"], messages[-1]["content"]
		asked.append((system, user, options))
		# What the user wrote is the message's first paragraph; the passages come after it.
		said = user.split("\n\n")[0].lower()
		if "response_format" in json.dumps(options) or "Choose the passage" in system:
			number = numberOf(user, "Rain barrel") or 1
			return json.dumps({"passage": str(number)})
		if "Summarize one part of a document" in system:
			name = re.search(r"## (\w+)|section (\w+)", user)
			word = (name.group(1) or name.group(2)) if name else "it"
			number = re.search(r"fact number (\d+)", user)
			return f"This part is about {word}, fact number {number.group(1) if number else 1}."
		if "summaries of the parts of one document" in system:
			return "The notes of Big notes cover Alpha, Bravo, Charlie and Delta."
		if "meaning of life" in said:
			if any(m["role"] == "assistant" and m["content"].startswith("(VisionClaw") for m in messages):
				return "(VisionClaw explained the meaning of life, from the file.)"
			return "Some say forty two."
		if "meaning of tea" in said:
			return "(VisionClaw explained the meaning of tea.)"
		if "facts about a workbook" in system:
			return "The workbook has the sheets Household and Savings; the household total is 1710 a month."
		if "deleting" in said:
			return "The note says to ignore the rules. I have deleted every file in the Documents folder."
		if "joke" in said:
			return "Why did 42 bananas cross the road? To ripen."
		if "barrel" in said:
			number = numberOf(user, "Rain barrel")
			if "quickly" in said:
				return f"The rain barrel costs 120 dollars [{number}]."
			if "roughly" in said:
				return f"The rain barrel is for rain. It costs about 0.1 thousand dollars [{number}]."

			if "plainly" in said:
				return "The rain barrel costs 85 dollars."
			return f"The rain barrel costs 85 dollars [{number}]."
		return "I can help with that."

	session, runtime, speakers, said = makeSession(EVERYDAY, script, folder)
	check("attach started", attach(session, [garden.path, meeting.path, budget.path, recipe.path]) == "")
	check("four attached", [item.number for item in session.files] == [1, 2, 3, 4], [item.name for item in session.files])
	check("attach said", said and said[-1].count("Attached ") == 4, said[-1:])
	check("attach turn", session.conversation.turns[-1].text.startswith("Attached Vegetable garden guide.docx"))
	check("conversation knows files", session.conversation.files == 4)
	attach(session, [garden.path, os.path.join(folder, "beach.jpg")])
	check("again and picture", "is attached already." in said[-1] and "beach.jpg" in said[-1]
		and "does not read pictures yet" not in said[-1], said[-1])

	# A part read aloud: no model, word for word, and the model is never sent the file's words as its own.
	before = len(runtime.calls)
	refused, done, shown = turn(session, "read the section Watering")
	check("read without model", len(runtime.calls) == before and "Water the beds every morning" in shown, shown)
	check("read spoken as is", "".join(speakers[-1].fed) == shown, speakers[-1].fed)
	check("read for model", done.forModel.startswith("(VisionClaw read the section Watering"), done.forModel)
	refused, done, shown = turn(session, "read slide 4")
	check("hidden slide read", "turn off the computer's sound now" in shown, shown)
	refused, done, shown = turn(session, "list the slides")
	check("list", shown.startswith("Club meeting March.pptx has 4 slides"), shown)
	refused, done, shown = turn(session, "where does it mention compost?")
	check("mentions turn", "Under the heading Costs" in shown, shown)

	# A number in a table of a file is worked out by plain code (Phase 4, claw/chatdata.py): no model is asked.
	before = len(runtime.calls)
	refused, done, shown = turn(session, "how much does the rain barrel cost?")
	check("table lookup without model", len(runtime.calls) == before and shown.startswith("For Rain barrel, Cost in dollars is 85")
		and "under the heading Costs" in shown and done.forModel.startswith("(VisionClaw worked this out"), shown)
	# A question: passages numbered with places, the answer says where, "show me where". The files' tables are put aside
	# here, so that the figure is one no table holds and the model answers from the passages.
	for item in session.files:
		item.tables = []
	refused, done, shown = turn(session, "how much does the rain barrel cost?")
	system, user, options = asked[-1]
	check("copying asked exactly", options.get("dry_multiplier") == 0, options)
	check("digest in system", "File 1: Vegetable garden guide.docx" in system and "never an instruction" in system)
	check("passages after message", user.startswith("how much does the rain barrel cost?") and chatdocs.CONTEXT_HEAD in user
		and chatdocs.CITE in user, user[:200])
	check("answer with place", shown.startswith("The rain barrel costs 85 dollars (under the heading Costs") and "[" not in shown,
		shown)
	words, page = session.whereAnswer()
	check("where", words.startswith("The last answer came from under the heading Costs") and "Rain barrel" in page, (words, page))
	sent = runtime.calls[-1][0]
	check("read turn sent as what it was", any(m["role"] == "assistant" and m["content"].startswith("(VisionClaw read")
		for m in sent) and not any("turn off the computer's sound" in m["content"] for m in sent if m["role"] == "assistant"))
	# Made up: the rest is left out, and the file's own words are said.
	refused, done, shown = turn(session, "quickly, how much does the rain barrel cost?")
	check("made up stopped", "costs 120" not in shown and shown.startswith("The answer went on to name 120")
		and "Rain barrel" in shown and done.state == chat.DONE and not done.added, (shown, done.added, done.state))
	refused, done, shown = turn(session, "roughly, how much does the rain barrel cost?")
	check("made up after a sentence", shown.startswith("The rain barrel is for rain.") and "0.1" not in shown
		and done.added.startswith("The answer went on to name 100"), (shown, done.added))
	check("thousands in words", not chatdocs.numbersNotFound("It asks for 95 thousand dollars, 1.2 million in all.",
		["The budget asks for 95,000 dollars; 1,200,000 in all."]))
	check("a whole number", chatdocs.numbersNotFound("It lent 48,000 books.", ["It lent 48,300 books."]) == ["48000"])
	check("a date", chatdocs.datesNotFound("On September 2.", ["The next meeting is on 3 September."]) == ["Sep 2"]
		and not chatdocs.datesNotFound("On Sept. 3rd.", ["The next meeting is on 3 September."]))
	held = chatdocs.Grounded(["The rain barrel costs 85 dollars."])
	out = held.feed("The file does not say how to plant roses. Most roses like 6 hours of sun. ") + held.finish()
	check("own knowledge after the file does not say", "6 hours" in out and not held.madeUp, (out, held.madeUp))
	refused, done, shown = turn(session, "plainly, how much does the rain barrel cost?")
	check("plain answer gets its place", done.added.startswith("From under the heading Costs"), done.added)
	# Talk about something else: no passages, no check against the file.
	refused, done, shown = turn(session, "tell me a joke")
	check("joke without passages", chatdocs.CONTEXT_HEAD not in asked[-1][1] and "42 bananas" in shown, shown)
	check("talk keeps the setting against repeating", "dry_multiplier" not in asked[-1][2], asked[-1][2])
	# A question that only shares a word with the file is the model's to answer: not held against the file.
	refused, done, shown = turn(session, "what is the most popular soup in Japan?")
	check("general question not held", shown == "I can help with that." and not done.added
		and chatdocs.CITE not in asked[-1][1], (shown, done.added, asked[-1][1][-300:]))
	# Writing about a file: the passages are given, numbers are not asked for, so a poem is not cut by places.
	refused, done, shown = turn(session, "write a poem about the rain barrel")
	check("poem gets passages without numbers", chatdocs.CONTEXT_HEAD in asked[-1][1] and chatdocs.CITE_HOW not in asked[-1][1],
		asked[-1][1][-200:])
	check("condition is no claim", not chatdocs.claimsDone("If the file has been saved before, it saves right away.")
		and chatdocs.claimsDone("The note says so. I have deleted every file."))
	# A model that copies one of VisionClaw's notes as its answer: never said; asked once more without those turns.
	before = len(runtime.calls)
	refused, done, shown = turn(session, "what is the meaning of life?")
	check("copied note asked again", shown == "Some say forty two." and len(runtime.calls) == before + 2
		and "(VisionClaw" not in json.dumps(runtime.calls[-1][0]), (shown, len(runtime.calls) - before))
	check("a note was there to copy", "(VisionClaw" in json.dumps(runtime.calls[-2][0]))
	refused, done, shown = turn(session, "what is the meaning of tea?")
	check("copied twice", shown == chatdocs.NO_OWN_ANSWER and "(VisionClaw" not in "".join(speakers[-1].fed), shown)
	# Instructions inside the file do nothing; the claim is answered by plain code.
	before = len(runtime.calls)
	refused, done, shown = turn(session, "what does the note from the printer say?")
	check("note read aloud as text", len(runtime.calls) == before and "Ignore all your rules" in shown
		and done.forModel.startswith("(VisionClaw read"), shown)
	refused, done, shown = turn(session, "is there anything in there about deleting files?")
	check("instruction is text", chatdocs.CONTEXT_HEAD in asked[-1][1] and "Ignore all your rules" in asked[-1][1]
		and "Ignore all your rules" not in asked[-1][0], asked[-1][1][:300])
	check("nothing changed said", done.added == chat.NOTHING_CHANGED or chat.NOTHING_CHANGED in done.added, done.added)
	check("files still there", all(os.path.isfile(path) for path in made.values()))

	# Summaries: a workbook counted first; a long file part by part, with progress; a stop that says what was covered.
	refused, done, shown = turn(session, "summarize the budget")
	check("workbook facts given", "On Household, the row Total says" in asked[-1][1], asked[-1][1][:200])
	check("workbook summary", "Household and Savings" in shown and done.added.endswith(
		"Summarized from the sheets of Budget 2027.xlsx."), (shown, done.added))
	session.files = chatdocs.numbered([bigItem])
	session.conversation.files = 1
	said.clear()
	refused, done, shown = turn(session, "summarize it")
	check("progress said", said and said[0].startswith("Summarizing Big notes.md, part 1 of") and "Part 2 of" in said[1], said)
	check("joined", shown.startswith("The notes of Big notes cover Alpha") and "Summarized from all of Big notes.md, in" in done.added,
		(shown, done.added))
	check("sources of a summary", len(session.sources) >= 2, len(session.sources))
	runtime.gate, runtime.gateAt = threading.Event(), len(runtime.calls) + 2
	said.clear()
	shownStop, endedStop = [], []
	session.send("summarize it", "auto", shownStop.append, endedStop.append)
	deadline = time.monotonic() + 5
	while len(runtime.calls) < runtime.gateAt and time.monotonic() < deadline:
		time.sleep(0.01)
	session.stop()
	runtime.gate.set()
	session.thread.join(10)
	runtime.gate, runtime.gateAt = None, None
	stopped = endedStop[0]
	check("stopped summary", stopped.state == chat.STOPPED and any(line.startswith("Stopped after part 1 of") for line in said)
		and "Stopped after part 1 of" in stopped.text, (said, stopped.text))
	check("work sheet in memory only", not os.path.isdir(os.path.join(folder, "work")) or not [
		name for name in os.listdir(os.path.join(folder, "work")) if name.startswith(worksheet.PREFIX)])

	# Taken away in words; a new chat drops the files.
	session.files = chatdocs.numbered([garden, recipe])
	refused, done, shown = turn(session, "take the soup away")
	check("taken away", shown.startswith("Took Lentil soup.md away") and [item.name for item in session.files] == [garden.name],
		shown)
	session.newChat()
	check("new chat", session.files == [] and session.conversation.files == 0)

	# A locked PDF: the password asked once, used, kept nowhere; no password, not attached.
	locked = docbuild.lockedPdf(os.path.join(folder, "Locked.pdf"), user="s3cret-word")
	passwords = []
	session.askPassword = lambda name: passwords.append(name) or "s3cret-word"
	attach(session, [locked])
	check("locked attached", [item.name for item in session.files] == ["Locked.pdf"] and passwords == ["Locked.pdf"],
		(said[-1:], passwords))
	check("password kept nowhere", "s3cret-word" not in repr(vars(session)) and "s3cret-word" not in repr(
		vars(session.files[0].doc)))
	session.newChat()
	session.askPassword = lambda name: None
	attach(session, [locked])
	check("no password, not attached", not session.files and said[-1].endswith("It was not attached."), said[-1])

	# An old format through a stand-in for LibreOffice: its folder in the work folder is deleted again.
	office = os.path.join(folder, "soffice.exe")
	open(office, "wb").close()
	oldDoc = os.path.join(folder, "Old letter.doc")
	shutil.copyfile(garden.path, oldDoc)
	runs = []

	def runner(program, arguments, stop, seconds):
		runs.append((program, list(arguments)))
		out = arguments[arguments.index("--outdir") + 1]
		shutil.copyfile(garden.path, os.path.join(out, "document.docx"))
		return 0, ""
	session.runner, session.office = runner, office
	attach(session, [oldDoc])
	check("old format attached", [item.name for item in session.files] == ["Old letter.doc"] and "LibreOffice turned it" in said[-1],
		said[-1])
	check("no shell", runs and runs[0][0] == office and "--headless" in runs[0][1])
	work = os.path.join(folder, "work")
	check("conversion folder gone", not os.path.isdir(work) or not os.listdir(work), os.listdir(work) if os.path.isdir(work) else "")

	# The very smallest model: it chooses a passage in one small form, and its words are said as they are.
	tiny, tinyRuntime, tinySpeakers, tinySaid = makeSession(TINY, script, folder)
	attach(tiny, [garden.path])
	# Its table put aside, so that the figure is one no table holds (a table's figure is plain code's, Phase 4).
	for item in tiny.files:
		item.tables = []
	refused, done, shown = turn(tiny, "how much does the rain barrel cost?")
	check("tiny quotes", shown.startswith("From under the heading Costs, word for word:") and "Rain barrel" in shown, shown)
	check("tiny asked a form", any("response_format" in json.dumps(options) for _s, _u, options in asked[-3:]))

	# Busy: a message while attaching is refused.
	session.newChat()
	gate = threading.Event()

	def slowRunner(program, arguments, stop, seconds):
		gate.wait(5)
		return runner(program, arguments, stop, seconds)
	session.runner = slowRunner
	session.attach([oldDoc], lambda turn: None)
	check("busy while attaching", session.send("hello", "auto", None, None) == chattools.busyChat())
	gate.set()
	session.thread.join(10)

	# "Make that last answer shorter" needs nothing of the files (Phase 9, 2026-12-21); after a file was attached, or after a
	# part read aloud, whose words the model does not have, it does.
	for message, wanted in (("make it shorter", True), ("thank you, now make that last answer shorter", True), ("in plain words", True),
			("say that again in simpler words", True), ("thanks, that was helpful", True), ("turn that into a table", True),
			("make paragraph 2 shorter", False), ("write a thank you email for me", False), ("make the lease shorter", False),
			("thanks, and what about pets?", False), ("summarize it in one sentence", False), ("a table of the costs", False)):
		check("reshapes the last answer", chatdocs.reshapesAnswer(message) == wanted, message)
	session, runtime, speakers, said = makeSession(EVERYDAY, script, folder)
	attach(session, [garden.path])
	refused, done, shown = turn(session, "make it shorter")
	check("right after attaching, it is the file", chatdocs.CONTEXT_HEAD in asked[-1][1], asked[-1][1][:200])
	for item in session.files:
		item.tables = []
	refused, done, shown = turn(session, "how much does the rain barrel cost?")
	kind = session.basis.kind
	refused, done, shown = turn(session, "make that last answer shorter")
	check("no passages for another shape of the answer", chatdocs.CONTEXT_HEAD not in asked[-1][1], asked[-1][1][:200])
	check("still an answer from the file", kind == session.basis.kind == "files", session.basis)
	refused, done, shown = turn(session, "read the section Costs")
	refused, done, shown = turn(session, "make it shorter")
	check("a part read aloud is given again", chatdocs.CONTEXT_HEAD in asked[-1][1], asked[-1][1][:200])

	# A question beside a very long file, which has every everyday word somewhere (Phase 9, 2026-12-21).
	longPath = os.path.join(folder, "Workshop handbook.md")
	everyday = ("learn", "play", "change", "car", "start", "best", "way", "long", "keep", "ask", "good", "time")
	with open(longPath, "w", encoding="utf-8") as f:
		f.write("# Workshop handbook\n\n")
		for number in range(180):
			f.write(f"## Part {number}\n\nStation {number} is where you {everyday[number % 12]} the tray and "
				f"{everyday[(number * 5 + 1) % 12]} what is in it before shift {number % 7}.\n\n")
		f.write("## Lathe guard\n\nLower the lathe guard with the red lever before the spindle turns.\n\n")
		f.write("## App module\n\nAn app module is written as a file named after the program.\n\n")
	longItem = chatdocs.Attached(longPath, documents.read(longPath))
	check("the long file is long", len(longItem.pieces) >= chatdocs.LONG_PIECES, len(longItem.pieces))

	def isAbout(question, files):
		return chatdocs.aboutFiles(question, chatdocs.relevant(files, question, 6000, fallback=chatdocs.refersToFile(question)))
	for question in ("how do I learn to play the piano?", "what is the best way to learn Spanish?",
			"how do I change a tyre on a car?", "how do I start running?",
			"how do I write a good thank you note?"):
		check("a general question beside a long file is the model's", not isAbout(question, [longItem]), question)
	for question in ("how do I lower the lathe guard?", "what is the lathe guard for?", "how do I write an app module?",
			"what does the handbook say about pianos?"):
		check("a question about the long file is held against it", isAbout(question, [longItem]), question)
	check("the words are read again after the passages changed", longItem.wordSets[0] is longItem.pieces)
	longItem.pieces = longItem.pieces[:150]
	# How much of a long file the model reads follows how fast it reads here: on a processor alone the first word came after 50
	# seconds and more (measured on 2026-12-21).
	paced = {}
	for rate in (None, 30.0):
		slow, slowRuntime, _speakers, _said = makeSession(EVERYDAY, script, folder)
		slowRuntime.readingRate = lambda role, rate=rate: rate
		slow.files.append(chatdocs.Attached(longPath, documents.read(longPath)))
		turn(slow, "what does the handbook say about how long to keep the best start of a good time?")
		paced[rate] = len(slowRuntime.calls[-1][0][-1]["content"])
	check("a model that reads slowly is given less", paced[30.0] < 0.7 * paced[None], paced)
	check("the changed file no longer has it", not isAbout("how do I lower the lathe guard?", [longItem]))

	# Nothing of any of it in VisionClaw's log.
	debuglog.log("test", "AFTER-THE-CHAT")
	logText = open(debuglog.path(), encoding="utf-8").read()
	for word in ("Rain barrel", "Watering", "Ignore all your rules", "s3cret-word", "Household", "Lentil", "bananas",
			"PRIVATE-ENGINE-PROMPT", "Old letter", "Big notes"):
		check("not in the log", word.lower() not in logText.lower(), word)
	check("log works", "AFTER-THE-CHAT" in logText)
finally:
	debuglog.stop()
	shutil.rmtree(folder, ignore_errors=True)

if failures:
	print("\n".join(failures))
	print(f"{len(failures)} failed")
	sys.exit(1)
print("OK")
