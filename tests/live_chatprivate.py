# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A private chat with a real model (Group 8b, idea 19 of docs/PLAN-chatbot.md), and what it leaves on the disk. The script
talks with the model through the chat (chattools.Session) in a data folder of its own: an attached document made here, a
question about it, talk, a rewrite of the document by the model, a book-like answer saved nowhere. The same talk is held twice,
once as an ordinary chat and once as a private one. After each, the chat is closed and every file of the data folder is read,
the engine's own log and VisionClaw's log at Detailed included: which hold a word of the chat? The ordinary one shows that the
search finds what there is to find; the private one must leave none.

Everything is in a folder of the script's own in the temporary folder, deleted at the end. Nothing of the user's is opened or
changed, and nothing goes online.

	python -u tests/live_chatprivate.py MODELS_FOLDER MODELID
"""
import builtins
import os
import shutil
import sys
import tempfile
import types

import harness

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

from live_chatphotos import Speaker, send  # noqa: E402
from visionClaw import chattools  # noqa: E402
from visionClaw.claw import busy, catalog, changes, chatdocs, debuglog, documents, runtime  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402

NOTE = "# Plan for Marigold Penhaligon\n\nMarigold visits Dr. Ashgrove on Tuesday and brings the turquoise folder.\n\nAsk about the ointment for the elbow, which is itching badly since the holiday in Tavistock.\n"
WORDS = ("marigold", "penhaligon", "ashgrove", "turquoise", "ointment", "tavistock", "elbow", "xylophone")
TALK = ["When does Marigold see the doctor?", "Tell me in two sentences what a xylophone is.",
	"make the last paragraph shorter", "what did I ask you first?"]
failures = []


def check(name, condition, detail=""):
	print(("ok   " if condition else "FAIL ") + name + ("" if condition else f": {str(detail)[:600]}"))
	if not condition:
		failures.append(name)


def holding(root):
	"""The files under root whose name or contents hold a word of the chat."""
	found = {}
	for parent, _folders, names in os.walk(root):
		for name in names:
			path = os.path.join(parent, name)
			with open(path, "rb") as handle:
				held = (os.path.relpath(path, root) + "\n" + handle.read().decode("utf-8", "replace")).lower()
			words = [word for word in WORDS if word in held]
			if words:
				found[os.path.relpath(path, root)] = words
	return found


def main():
	if len(sys.argv) < 3:
		print(__doc__)
		sys.exit(2)
	root = tempfile.mkdtemp(prefix="vc-live-chatprivate-")
	data, logs = os.path.join(root, "data"), os.path.join(root, "data", "logs")
	own = {key: os.path.join(root, "own", key.capitalize()) for key in
		("desktop", "documents", "downloads", "pictures", "music", "videos")}
	for path in [logs] + list(own.values()):
		os.makedirs(path)
	debuglog.start(logs, debuglog.DETAILED)
	chosen = {"backend": os.environ.get("VC_BACKEND", "auto"), "visionModel": sys.argv[2], "coderModel": sys.argv[2]}
	models = catalog.Catalog(sys.argv[1])
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, models, lambda: chosen, logPaths={
		catalog.VISION: os.path.join(logs, "engine-vision.log"), catalog.CODER: os.path.join(logs, "engine-coder.log")})
	plugin = types.SimpleNamespace(
		models=models, runtime=rt, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=data,
		workDir=os.path.join(data, "work"), clawTask=None, orchestrator=None, skills=None, _speakingCancel=None,
		changes=changes.ChangeLog(os.path.join(data, "changes.json")))
	try:
		session = chattools.Session(plugin, lambda text: None, Speaker, lambda function, *a: function(*a), model=sys.argv[2])
		session.askUser = lambda question, choices, cancel=None: 0
		session.userFolders = lambda: dict(own)
		session.confirmChanges = lambda: True
		session.language = lambda: "en_US"
		# The private chat first: after the ordinary one its words would be in the folder already.
		for private in (True, False):
			print(f"\n=== {'A private chat' if private else 'An ordinary chat'} ===")
			note = os.path.join(own["documents"], "note.md")
			with open(note, "w", encoding="utf-8", newline="\n") as handle:
				handle.write(NOTE)
			session.files = [chatdocs.Attached(note, documents.read(note), 1)]
			if private:
				print(session.setPrivate(True))
			for message in TALK:
				text, took = send(session, message)
				print(f"\n> {message}   ({took:.1f} s)\n" + "\n".join("  " + line for line in session.conversation.turns[-1].shown().splitlines()))
			with open(note, encoding="utf-8") as handle:
				check("the document was changed as asked", handle.read() != NOTE)
			print("while it is open:", holding(data))
			if private:
				stood = session.leavePrivate()
				check("one change still stands", stood == 1, stood)
				check("the private chat left nothing", holding(data) == {}, holding(data))
			else:
				session.newChat()
				check("the ordinary chat left what an ordinary one does", holding(data) != {}, holding(data))
			print("after it was closed:", holding(data))
		print("\nfiles in the data folder:", sorted(os.path.relpath(os.path.join(parent, name), data)
			for parent, _f, names in os.walk(data) for name in names))
	finally:
		try:
			rt.shutdown() if hasattr(rt, "shutdown") else rt.stop()
		except Exception as e:
			print("stopping the engine:", e)
	debuglog.stop()
	shutil.rmtree(root, ignore_errors=True)
	print(f"\n{len(failures)} failed")
	sys.exit(1 if failures else 0)


if __name__ == "__main__":
	main()
