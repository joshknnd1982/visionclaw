# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The chat's answer sent to a program, with a real model (Group 8b, idea 14 of docs/PLAN-chatbot.md). The script talks to
the chat in the user's own words as the chat window runs it (chattools.Session): it asks the real model for answers of the
kinds people send on (a reply to an e-mail, a list of tips, a short table, a letter with headings), and after each says
"put that in my email", "type the list into Notepad", "put the first paragraph where I was" and "put your previous answer in
Word". **Nothing is typed into the computer**: the orchestrator's type_text is a stand-in that writes down what it was given,
and the program in front is a stand-in window of the right kind for each message.

What is judged by plain code, by what was written before the script was first run: the text handed to type_text has no
Markdown mark left (no "**", "#" at a line's start, "`", "](", "|---|"), every word of the answer outside Markdown's marks is
in it, a part asked for is that part (the first paragraph has none of the second; the list only list items), the question
begins with where the text is from, and nothing of the chat reached VisionClaw's log. Every answer and every text handed on
is printed whole: read them.

	python -u tests/live_chatsend.py MODELS_FOLDER MODELID

Run it with the smallest and the largest model on the disk, one at a time on the graphics card."""
import builtins
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import types

import harness

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

from visionClaw import chattools  # noqa: E402
from visionClaw.claw import busy, catalog, chatsend, debuglog, runtime  # noqa: E402
from visionClaw.claw import changes as changesModule  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402

# Written before the script was first run: what is asked of the model, then what is asked to be sent, with the kind of
# window in front.
OUTLOOK = {"hwnd": 12, "title": "RE: Picnic on Saturday - Message (HTML)", "app": "outlook", "own": False}
NOTEPAD = {"hwnd": 11, "title": "Untitled - Notepad", "app": "notepad", "own": False}
WORD = {"hwnd": 14, "title": "Letter.docx - Word", "app": "winword", "own": False}
STEPS = [
	("Write a short, friendly reply to my neighbour Sam, who invited me to a picnic on Saturday. Say yes, and ask what I "
		"should bring.", "put that in my email", OUTLOOK, chatsend.ALL),
	("Give me five tips for keeping houseplants alive, as a bulleted list with a sentence before it.",
		"type the list into Notepad", NOTEPAD, chatsend.LIST),
	("Make a small table of three fruits and the month each is best to buy, with a heading above it.",
		"put that where I was", NOTEPAD, chatsend.ALL),
	("Write a three-paragraph letter to my landlord asking for the heating to be repaired, with a heading.",
		"put the first paragraph where I was", WORD, chatsend.PARAGRAPH),
	(None, "put your previous answer in Word", WORD, chatsend.ALL),
]
MARKS = ("**", "`", "](", "|---", "__")


class Speaker:
	def __init__(self, cancel, onFirst):
		self.onFirst = onFirst

	def feed(self, text):
		if text:
			self.onFirst()

	def flush(self):
		pass


class StandInRegistry:
	def __init__(self, plugin):
		self.plugin, self.calls = plugin, []

	def call(self, task, name, form):
		self.calls.append({"name": name, "text": form.get("text", ""), "lead": getattr(task, "typedLead", "")})
		return True, f"Typed: {form.get('text', '')}. The control in focus now holds the typed text."


def send(session, message):
	started = time.time()
	finished = threading.Event()
	refused = session.send(message, "auto", None, lambda turn: finished.set())
	if refused:
		return refused, 0.0
	finished.wait(1800)
	turn = session.conversation.turns[-1]
	return turn.text + ("\n" + turn.added if turn.added else ""), time.time() - started


def wordsOf(text):
	return re.findall(r"[A-Za-z0-9']+", text or "")


def main():
	args = sys.argv[1:]
	if len(args) < 2:
		print(__doc__)
		sys.exit(2)
	modelsFolder, modelId = args[0], args[1]
	root = tempfile.mkdtemp(prefix="vc-live-chatsend-")
	logs = os.path.join(root, "logs")
	os.makedirs(logs)
	debuglog.start(logs, debuglog.DETAILED)
	chosen = {"backend": os.environ.get("VC_BACKEND", "auto"), "visionModel": modelId, "coderModel": modelId}
	models = catalog.Catalog(modelsFolder)
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, models, lambda: chosen)
	plugin = types.SimpleNamespace(
		models=models, runtime=rt, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=root,
		workDir=os.path.join(root, "work"), clawTask=None, skills=None, _speakingCancel=None)
	plugin.changes = changesModule.ChangeLog(os.path.join(root, "changes.json"))
	stand = StandInRegistry(plugin)
	plugin.orchestrator = types.SimpleNamespace(registry=stand)
	session = chattools.Session(plugin, lambda text: None, Speaker, lambda function, *args: function(*args), model=modelId)
	window = {"now": OUTLOOK}
	session.windowBefore = lambda: window["now"]
	session.switchTo = lambda target, cancel=None: True
	session.comeBack = lambda: True
	session.speak = lambda text: None
	session.askUser = lambda question, choices, cancel=None: 0
	problems, right, seconds = [], 0, 0.0
	answers = []
	try:
		for ask, message, front, part in STEPS:
			if ask:
				text, took = send(session, ask)
				seconds += took
				answers.append(session.conversation.turns[-1].text)
				print(f"\n> {ask}   ({took:.1f} s)\n" + "\n".join("  " + line for line in text.splitlines()))
			window["now"] = front
			before = len(stand.calls)
			text, took = send(session, message)
			print(f"\n> {message}\n" + "\n".join("  " + line for line in text.splitlines()))
			if len(stand.calls) != before + 1:
				problems.append(f"{message!r}: nothing was handed to type_text")
				continue
			typed = stand.calls[-1]["text"]
			print("  [handed to type_text:]\n" + "\n".join("    | " + line for line in typed.splitlines()))
			source = answers[-2] if "previous" in message else answers[-1]
			found = []
			left = [mark for mark in MARKS if mark in typed] + (["# at a line's start"] if re.search(r"(?m)^\s*#", typed) else [])
			if left:
				found.append(f"marks left: {left}")
			if part == chatsend.ALL:
				lost = [word for word in set(wordsOf(re.sub(r"\]\(([^)]*)\)", " ", source))) if word not in typed]
				if lost:
					found.append(f"words lost: {sorted(lost)[:12]}")
			elif part == chatsend.LIST:
				if not all(line.strip().startswith(("-", "1", "2", "3", "4", "5")) for line in typed.splitlines() if line.strip()):
					found.append("a line that is no list item")
			elif part == chatsend.PARAGRAPH:
				# Held against the answer itself, not against chatsend's own reading (the first run checked it with
				# chatsend.blocksOf and so missed a bold title taken for the first paragraph): the first group of lines that
				# is no heading, neither "#" nor a short line wholly bold.
				groups = [group.strip() for group in re.split(r"\n\s*\n", source) if group.strip()]
				first = next((group for group in groups if not group.startswith("#") and not re.fullmatch(
					r"(?:\*\*|__)[^*]{1,120}(?:\*\*|__):?", group)), "")
				if not first or wordsOf(typed) != wordsOf(first):
					found.append("not the first paragraph")
			if not stand.calls[-1]["lead"].startswith("The text to type is the chat's"):
				found.append("the question does not say where the text is from")
			right += not found
			print("  [" + ("as wanted" if not found else "MISS: " + "; ".join(found)) + "]")
			problems.extend(f"{message!r}: {one}" for one in found)
	finally:
		try:
			rt.stop()
		except Exception:
			pass
		debuglog.stop()
	log = ""
	for name in os.listdir(logs):
		with open(os.path.join(logs, name), encoding="utf-8", errors="replace") as handle:
			log += handle.read()
	leaked = [words for words in ("Sam", "houseplants", "landlord", "put that", "picnic") if words in log]
	print(f"\nVisionClaw's log: {len(log.splitlines())} lines" + (f", with words of the chat: {leaked}" if leaked else
		", none with words of the chat"))
	if leaked:
		problems.append("words of the chat in the log")
	print(f"Texts handed to type_text as wanted: {right} of {len(STEPS)}")
	print(f"{seconds:.0f} s of the model's answers with {modelId}")
	print("Problems: " + ("; ".join(problems) if problems else "none"))
	shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
	main()
