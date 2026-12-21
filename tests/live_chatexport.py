# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A whole chat with a real model saved as a document (Group 8b, idea 18 of docs/PLAN-chatbot.md), and opened by this computer's
LibreOffice. The script talks with the model through the chat (chattools.Session): a question, a list, a table, an answer about
an attached document made here. Then it asks, in a user's words, for the whole chat as a Word document, a LibreOffice Writer
document and a web page. Each is read back by VisionClaw's own readers (Phase 7a says so in the chat), then opened by
LibreOffice and written out as the partner format and as PDF, and read again: the title, a heading for every question and the
words of every answer must be there.

Everything is in a folder of the script's own in the temporary folder, deleted at the end. With --keep FOLDER the three
documents are also left in FOLDER, a folder that must not be there yet, for a person to open. Nothing of the user's is opened
or changed, and nothing goes online. The log runs at Detailed in the script's folder and must hold nothing of the chat.

	python -u tests/live_chatexport.py MODELS_FOLDER MODELID [--keep FOLDER]
"""
import builtins
import os
import re
import shutil
import sys
import tempfile
import threading
import types

import harness

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

from live_chatphotos import Speaker, send, soffice  # noqa: E402
from visionClaw import chattools  # noqa: E402
from visionClaw.claw import busy, catalog, changes, debuglog, documents, runtime  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw.documents import convert, model  # noqa: E402

NOTE = "# Cabin rules\n\n## Leaving\n\nPut the key under the blue pot and turn off the heating.\n"
TALK = ["What are three good vegetables for a shady garden? Answer as a list.",
	"Make a table of them with a column for when to plant each.",
	"where does the key go when we leave the cabin?",
	"Thanks. Write two short sentences I can send my sister about the garden plan, under a heading called Garden plan."]
KINDS = [("save this whole chat as a Word document", ".docx", "odt"), ("save this chat as a Writer document", ".odt", "docx"),
	("export this chat as a web page", ".html", "odt")]
failures = []


def check(name, condition, detail=""):
	print(("ok   " if condition else "FAIL ") + name + ("" if condition else f": {str(detail)[:600]}"))
	if not condition:
		failures.append(name)


def flat(text):
	return re.sub(r"[^a-z0-9]+", " ", str(text).lower())


def main():
	args = [arg for arg in sys.argv[1:]]
	keep = ""
	if "--keep" in args:
		at = args.index("--keep")
		keep = os.path.abspath(args[at + 1])
		del args[at:at + 2]
		if os.path.exists(keep):
			print(f"{keep} is there already; give a folder that is not.")
			sys.exit(2)
	if len(args) < 2:
		print(__doc__)
		sys.exit(2)
	office = convert.findOffice()
	root = tempfile.mkdtemp(prefix="vc-live-chatexport-")
	profile, logs = os.path.join(root, "profile"), os.path.join(root, "logs")
	os.makedirs(logs)
	own = {key: os.path.join(root, "own", key.capitalize()) for key in
		("desktop", "documents", "downloads", "pictures", "music", "videos")}
	for path in own.values():
		os.makedirs(path)
	debuglog.start(logs, debuglog.DETAILED)
	chosen = {"backend": os.environ.get("VC_BACKEND", "auto"), "visionModel": args[1], "coderModel": args[1]}
	models = catalog.Catalog(args[0])
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, models, lambda: chosen)
	plugin = types.SimpleNamespace(
		models=models, runtime=rt, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=root,
		workDir=os.path.join(root, "work"), clawTask=None, orchestrator=None, skills=None, _speakingCancel=None,
		changes=changes.ChangeLog(os.path.join(root, "changes.json")))
	try:
		session = chattools.Session(plugin, lambda text: None, Speaker, lambda function, *a: function(*a), model=args[1])
		session.askUser = lambda question, choices, cancel=None: 0
		session.userFolders = lambda: dict(own)
		session.confirmChanges = lambda: True
		session.language = lambda: "en_US"
		note = os.path.join(root, "Cabin rules.md")
		with open(note, "w", encoding="utf-8") as handle:
			handle.write(NOTE)
		ended = threading.Event()
		session.attach([note], lambda turn: ended.set())
		ended.wait(120)
		session.thread.join(60)
		answers = []
		for message in TALK:
			text, took = send(session, message)
			answers.append(text)
			print(f"\n> {message}   ({took:.1f} s)\n" + "\n".join("  " + line for line in text.splitlines()))
		for message, ending, partner in KINDS:
			text, _took = send(session, message)
			print(f"\n> {message}\n  {text}")
			saved = [os.path.join(own["documents"], name) for name in os.listdir(own["documents"]) if name.endswith(ending)]
			check(f"{ending}: saved and read back the same", len(saved) == 1 and "reads back the same" in text, text)
			if not saved:
				continue
			paths = [("VisionClaw", saved[0])]
			if office:
				for target in (partner, "pdf"):
					made, code = soffice(office, profile, root, saved[0], target)
					check(f"{ending}: LibreOffice opened it and wrote {target}", bool(made) and code == 0, code)
					if made:
						paths.append((f"LibreOffice's {target}", made))
			for who, path in paths:
				doc = documents.read(path)
				headings = [flat(block.text) for block in doc.blocks if block.kind == model.HEADING]
				whole = flat(" ".join(block.text for block in doc.blocks) + " " + " ".join(
					" ".join(row) for block in doc.blocks for row in block.rows or []))
				# A PDF has no headings of its own here: its words are looked for.
				among = whole if path.endswith(".pdf") else " | ".join(headings)
				missing = [asked for asked in TALK if flat("You: " + asked)[:60].strip() not in among]
				check(f"{ending}, {who}: a heading for every question", not missing, (missing, headings))
				words = [word for answer in answers for word in flat(answer).split() if len(word) > 6]
				lost = [word for word in dict.fromkeys(words) if word not in whole]
				check(f"{ending}, {who}: the words of every answer", len(lost) <= (3 if path.endswith(".pdf") else 0), lost)
			if keep:
				os.makedirs(keep, exist_ok=True)
				shutil.copy2(saved[0], os.path.join(keep, os.path.basename(saved[0])))
		check("only the asked files were made", len(os.listdir(own["documents"])) == len(KINDS), os.listdir(own["documents"]))
	finally:
		try:
			rt.shutdown() if hasattr(rt, "shutdown") else rt.stop()
		except Exception as e:
			print("stopping the engine:", e)
	debuglog.stop()
	written = ""
	for parent, _folders, names in os.walk(logs):
		for name in names:
			with open(os.path.join(parent, name), encoding="utf-8", errors="replace") as handle:
				written += handle.read()
	check("nothing of the chat in the log", not any(answer[:50] in written for answer in answers if len(answer) > 50))
	shutil.rmtree(root, ignore_errors=True)
	print(f"\n{len(failures)} failed" + (f"; the documents are in {keep}" if keep else ""))
	sys.exit(1 if failures else 0)


if __name__ == "__main__":
	main()
