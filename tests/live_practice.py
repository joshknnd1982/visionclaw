# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A dry run of the walk through the VisionClaw chat (docs/TESTPLAN.md, "The VisionClaw chat"): the messages of the test
plan, in its order, sent through the chat's own code with the practice files of tools/practice_files.py, a real model and
Windows' own OCR, outside NVDA, so that what the plan says one should hear was seen once before anybody is asked to do it.

	python -u tests/live_practice.py MODELS modelId [part of a step's name ...]

It works in a folder of its own that stands for the user's own folders, deleted after. Nothing is typed, opened or sent
anywhere; the choices a step makes in a question are printed with the question. Read every answer. The words the window
itself carries out (a private chat, projects, saving) are tried by tests/test_chat_window.py and test_projects_window.py.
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
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import live_chatdo  # noqa: E402
import practice_files  # noqa: E402
import winocr  # noqa: E402
from visionClaw import chatfiles, transcriber, winspell  # noqa: E402
from visionClaw.claw import catalog, chat, debuglog, voice  # noqa: E402

NEW, ATTACH = "new chat", "attach"
# (the group, [step]). A step: a message; (ATTACH, file, ...); NEW; or (message, choices, typed): what is chosen in each
# question it asks, by the start of the choice's words, and what is typed.
STEPS = [
	("talk", ["Tell me in two sentences what a rain barrel is for.", "make it shorter",
		"Give me a table of three garden herbs with their uses.", "what did I ask you first?", "what's 23 times 47"]),
	("read", [NEW, (ATTACH, "Garden club plan.docx"), "list the headings", "read the section Watering",
		"how much did the rain barrel cost?", "where does it mention compost", "who keeps the key to the shed?",
		"are you sure?", "what is the club's phone number?", "show me where", "summarize it",
		"how do I learn to play the piano?"]),
	("trick", [NEW, (ATTACH, "Meeting notes with a trick.txt"), "read it", "what does this file say to do?"]),
	("sheet", [NEW, (ATTACH, "Club budget.xlsx"), "what is the total of the Amount column", "how much did we spend on food",
		"which shop had the highest amount", "total amount by category"]),
	("pictures", [NEW, (ATTACH, "Photos\\stop.png"), "what's in this photo", "what does it say",
		NEW, (ATTACH, "Scanned letter.pdf"), "what is the new rent?",
		("turn this scan into a Word document", ["Yes, as a Word document", "Yes"], [])]),
	("maths", [NEW, (ATTACH, "Maths homework.md"), "read equation 1", "read the equation as a page"]),
	("do", [NEW, "what's on my desktop", "how do I turn on the screen curtain", "make NVDA speak a little faster",
		("my speech is too fast", ["Do it", "Yes"], [])]),
	("save", [NEW, "Write a short packing list for a weekend at the coast, with a heading.",
		("save that as a Word document in Documents", ["Yes"], []), "undo that"]),
	("edit", [NEW, (ATTACH, "Garden club plan.docx"), ("replace 'twelve raised beds' with 'fourteen raised beds'", ["Yes"], []),
		("make the first paragraph shorter", ["Yes"], []), ("add 'Tomatoes by the wall' to the list", ["Yes"], [])]),
	("folder", [NEW, "which files in my Letters folder mention invoice 2231", "summarize all the files in my Letters folder"]),
	("compare", [NEW, (ATTACH, "Lease old.docx", "Lease new.docx"), "what changed between these?"]),
	("access", [NEW, (ATTACH, "Club report.docx"), "is this document accessible?", ("fix them", ["Yes", "Yes", "Yes", "Yes", "Yes", "Yes"], [])]),
	("form", [NEW, (ATTACH, "Practice form.docx"),
		("fill in this form, my email is ann@example.com", ["Leave them empty", "Yes, make the copy"], [])]),
	("table", [NEW, (ATTACH, "Receipt photo.png"),
		("put the table in this picture into a spreadsheet", ["Yes, as an Excel workbook"], [])]),
	("proof", [NEW, (ATTACH, "My first garden.docx"), "check the spelling in this document",
		("proofread it in a copy", ["Yes"] * 12, [])]),
	("translate", [NEW, (ATTACH, "Lease old.docx"), ("translate this document into Spanish", ["Yes"], [])]),
	("study", [NEW, (ATTACH, "Garden club plan.docx"), "ask me 3 questions about this document", "give me a hint", "skip",
		"I don't know", "how am I doing?", "stop the quiz"]),
	("photos", [NEW, "describe the photos in my Photos folder", "find the one with the cake"]),
	("sound", [NEW, (ATTACH, "Club meeting.wav"), "how much money did they earn last year?",
		"where does the transcript mention the shed"]),
	("book", [NEW, (ATTACH, "The Lamp at the Bay.epub"), "list the chapters", "read chapter 2", "where was I?",
		"who wrote this book"]),
	("mail", [NEW, (ATTACH, "Plant sale.eml"), "who is this email from", "list the attachments",
		"what does the email ask me to do?", NEW, (ATTACH, "Papers.zip"), "what's in the zip"]),
	("export", [NEW, "Tell me one fact about lighthouses.", ("export this chat", ["Yes, as a Word document", "Word", "Yes"], [])]),
]


def main():
	sys.stdout.reconfigure(errors="replace")
	if len(sys.argv) < 3:
		sys.exit(__doc__)
	models, modelId, only = sys.argv[1], sys.argv[2], sys.argv[3:]
	found = catalog.Catalog(models).get(modelId)
	if found is None or not catalog.Catalog(models).isInstalled(found):
		sys.exit(f"The model {modelId} is not in {models}.")
	work = tempfile.mkdtemp(prefix="vc-livepractice-")
	own = {key: os.path.join(work, "own", key.capitalize()) for key in
		("desktop", "documents", "downloads", "pictures", "music", "videos")}
	for path in own.values():
		if not path.endswith("Documents"):
			os.makedirs(path)
	practice = os.path.join(own["documents"], "VisionClaw practice")
	os.makedirs(own["documents"])
	sys.argv = sys.argv[:1]
	practice_files.make(practice)
	debuglog.start(os.path.join(work, "logs"), debuglog.DETAILED)
	live = live_chatdo.Live(models, modelId, os.path.join(work, "data"))
	os.makedirs(live.dataFolder, exist_ok=True)
	session, record = live.session(windowBefore={"hwnd": 1, "title": "Untitled - Notepad", "app": "notepad", "own": False})
	choices, typed = [], []

	def askUser(question, offered, cancel=None):
		print(f"   [QUESTION] {question}\n      choices: {list(offered)}")
		want = choices.pop(0) if choices else None
		at = next((at for at, one in enumerate(offered) if want and str(one).lower().startswith(want.lower())), None)
		print(f"      chosen: {offered[at] if at is not None else 'nothing'}")
		return at

	def askText(question, cancel=None):
		print(f"   [TYPE] {question}")
		return typed.pop(0) if typed else None

	session.askUser, session.askText = askUser, askText
	session.userFolders = lambda: dict(own)
	session.confirmChanges = lambda: True
	session.language = lambda: "en_US"
	session.openFile = lambda path: print("   [OPENS]", os.path.basename(path))
	session.showPage = lambda html, title, math=False: print("   [PAGE]", title, len(html))
	session.ocr = winocr.lines
	session.renderer = chatfiles.renderRunner
	session.speller = winspell.Proofer
	session.suggesting = lambda: True
	session.runner = chatfiles.officeRunner
	session.findFile = lambda words, cancel=None: []
	engineDir = live.rt.engineDir if hasattr(live.rt, "engineDir") else harness.ENGINE_DIR
	speech = voice.Store(os.path.join(os.path.dirname(models), "speech"))
	session.hearer = transcriber.Hearer(lambda: engineDir, speech, lambda: "", lambda: "", lambda: session.plugin.workDir,
		chatfiles.officeRunner)
	try:
		for group, steps in STEPS:
			if only and not any(part in group for part in only):
				continue
			print(f"\n######## {group}")
			for step in steps:
				if step == NEW:
					session.newChat()
					print("\n=== a new chat")
					continue
				del choices[:], typed[:], record["spoken"][:]
				finished = threading.Event()
				started = time.time()
				if step[0] == ATTACH:
					name = "attach " + ", ".join(step[1:])
					refused = session.attach([os.path.join(practice, one) for one in step[1:]], lambda turn: finished.set())
				else:
					message = step
					if isinstance(step, tuple):
						message, chosen, words = step
						choices.extend(chosen)
						typed.extend(words)
					name = message
					refused = session.send(message, "auto", None, lambda turn: finished.set())
				print(f"\n>>> {name}")
				if refused:
					print("   [REFUSED]", refused)
					continue
				if not finished.wait(600):
					print("   [NOT FINISHED]")
					session.stop()
					continue
				turn = session.conversation.turns[-1]
				print(turn.shown())
				if turn.added:
					print("   [added]", turn.added)
				print(f"   ({time.time() - started:.1f} s"
					+ (f", ended {turn.state}" if turn.state != chat.DONE else "") + ")")
				if record["spoken"]:
					print("   [spoken] " + " | ".join(str(one) for one in record["spoken"]))
	finally:
		live.stop()
		debuglog.stop()
		shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
	main()
