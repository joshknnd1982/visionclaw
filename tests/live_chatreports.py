# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The reports of Group 8a saved as files and opened by this computer's LibreOffice. The script runs the chat
(chattools.Session) with a stand-in model on a made-up folder and a made-up pair of documents: a summary of every file of
the folder, and a comparison of the two documents. Each answer is saved as the user would save it ("save that as a Word
document", "... as a Writer document", "... as a Markdown file"), through Phase 7a, which reads it back. Then LibreOffice
opens each file and writes it out as PDF, and the PDF is read again: the headings of the report and the words of the
answer must be there.

Everything is in a folder of the script's own in the temporary folder, deleted at the end. With --keep FOLDER the saved
reports are also left in FOLDER, a folder that must not be there yet, for a person to open. No real model runs, nothing of
the user's is opened or changed, and nothing goes online.

	python -u tests/live_chatreports.py [--keep FOLDER]
"""
import builtins
import contextlib
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types

import harness  # noqa: F401

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

from visionClaw import chattools  # noqa: E402
from visionClaw.claw import busy, changes, chatdocs, documents  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw.documents import convert, write  # noqa: E402

failures = []


def check(name, condition, detail=""):
	print(("ok   " if condition else "FAIL ") + name + ("" if condition else f": {detail}"))
	if not condition:
		failures.append(name)


keep = ""
if "--keep" in sys.argv:
	keep = os.path.abspath(sys.argv[sys.argv.index("--keep") + 1])
	if os.path.exists(keep):
		print(f"{keep} is there already; give a folder that is not.")
		sys.exit(2)
office = convert.findOffice()
if not office:
	print("LibreOffice is not on this computer, so the check was not run.")
	sys.exit(0)
root = tempfile.mkdtemp(prefix="vc-live-chatreports-")
profile = os.path.join(root, "profile")
own = {key: os.path.join(root, "own", key.capitalize()) for key in ("desktop", "documents", "downloads", "pictures", "music", "videos")}
for path in own.values():
	os.makedirs(path)


def soffice(source, target):
	"""The source file opened by LibreOffice and written out as target, in a folder of its own; its path, or ""."""
	out = os.path.join(root, "out-" + os.path.basename(source).replace(".", "-") + "-" + target)
	os.makedirs(out, exist_ok=True)
	started = time.monotonic()
	result = subprocess.run([office, "-env:UserInstallation=" + convert._fileUri(profile), "--headless", "--invisible",
		"--nologo", "--norestore", "--nodefault", "--nolockcheck", "--convert-to", target, "--outdir", out, source],
		stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300,
		creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
	made = [os.path.join(out, name) for name in os.listdir(out)]
	print(f"  LibreOffice: {os.path.basename(source)} to {target}: {time.monotonic() - started:.1f} s, exit {result.returncode}")
	return made[0] if made else ""


class Runtime:
	"""A stand-in model: a summary names the file's first words; a comparison's summary is one plain sentence."""

	@contextlib.contextmanager
	def chatting(self, entry):
		yield

	@contextlib.contextmanager
	def noting(self, speeds):
		yield

	def entry(self, role):
		return {"id": "stand-in", "role": "vision", "name": "A stand-in model", "quant": "Q4_K_M", "file": "a.gguf",
			"thinking": False}

	def contextCeiling(self, role):
		return None

	def gemmaThinking(self):
		return "follow"

	def inChat(self):
		return False

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		question = messages[-1]["content"]
		if "the differences" in question:
			said = "The rent went up and a deposit was added."
		elif "Lease" in question:
			said = "The lease of the flat at 12 Mill Road runs for a year."
		else:
			said = "It is a note about the boiler."
		if onText is not None:
			onText(said)
		return said


class Speaker:
	def __init__(self, cancel, onFirst):
		self.onFirst = onFirst

	def feed(self, text):
		if text:
			self.onFirst()

	def flush(self):
		pass


def session(paths=()):
	data = tempfile.mkdtemp(prefix="data-", dir=root)
	plugin = types.SimpleNamespace(
		models=types.SimpleNamespace(get=lambda ident: None, isInstalled=lambda entry: True), runtime=Runtime(),
		board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=data, clawTask=None, skills=None,
		_speakingCancel=None, workDir=os.path.join(data, "work"))
	plugin.changes = changes.ChangeLog(os.path.join(data, "changes.json"))
	chat = chattools.Session(plugin, lambda text: None, Speaker, lambda function, *args: function(*args))
	chat.askUser = lambda question, choices, cancel=None: 0
	chat.userFolders = lambda: dict(own)
	chat.confirmChanges = lambda: True
	chat.language = lambda: "en_GB"
	chat.windowBefore = lambda: None
	for path in paths:
		chat.files.append(chatdocs.Attached(path, documents.read(path), len(chat.files) + 1))
	return chat


def send(chat, message):
	finished = threading.Event()
	refused = chat.send(message, "auto", None, lambda turn: finished.set())
	check(f"sent: {message!r}", not refused, refused)
	finished.wait(120)
	return chat.conversation.turns[-1]


def made(path, markdown):
	with open(path, "wb") as handle:
		handle.write(write.build(os.path.splitext(path)[1], write.fromMarkdown(markdown), title="Lease").data)


folder = os.path.join(own["documents"], "Lease papers")
os.makedirs(folder)
made(os.path.join(folder, "Lease 2025.docx"), "# Lease\n\nThe lease of the flat at 12 Mill Road runs from May 1 to April 30.\n")
with open(os.path.join(folder, "Boiler notes.txt"), "w", encoding="utf-8") as handle:
	handle.write("Call the landlord about the boiler.\n")
old = os.path.join(own["documents"], "Lease old.docx")
new = os.path.join(own["documents"], "Lease new.docx")
made(old, "# Lease\n\n## Rent\n\nThe rent is 950 pounds a month.\n\nPets are not allowed.\n\n- Keys: two\n")
made(new, "# Lease\n\n## Rent and deposit\n\nThe rent is 975 pounds a month.\n\nThe deposit is 1,950 pounds.\n\n- Keys: three\n")

REPORTS = [
	("summary", None, "summarize all the files in my Lease papers folder",
		["Summaries of the files in", "Lease 2025.docx", "Boiler notes.txt"]),
	("comparison", (old, new), "what changed between the old lease and the new one?",
		["Compared Lease old.docx with Lease new.docx", "975", "1,950"]),
]
KINDS = [("a Word document", ".docx"), ("a Writer document", ".odt"), ("a Markdown file", ".md")]
saved = []
try:
	for name, pair, message, words in REPORTS:
		print(f"\n=== {name}: {message}")
		chat = session(pair or ())
		answer = send(chat, message)
		check(f"{name}: answered", answer.text.strip(), answer.text)
		for said, ending in KINDS:
			report = f"{name} report{ending}"
			turn = send(chat, f"save that as {said} called {name} report in Documents")
			path = os.path.join(own["documents"], report)
			check(f"{name}: saved as {report}", os.path.isfile(path), turn.text)
			if not os.path.isfile(path):
				continue
			saved.append(path)
			read = documents.read(path)
			text = "\n".join(block.text for block in read.blocks)
			for one in words:
				check(f"{name}, {report}: read back with {one!r}", one in text, text[:300])
			if ending == ".md":
				continue
			pdf = soffice(path, "pdf")
			check(f"{name}, {report}: opened by LibreOffice", bool(pdf))
			if pdf:
				again = "\n".join(block.text for block in documents.read(pdf).blocks)
				for one in words:
					check(f"{name}, {report} as PDF: {one!r}", one.replace(",", "") in again.replace(",", ""), again[:300])
	if keep:
		os.makedirs(keep)
		for path in saved:
			shutil.copyfile(path, os.path.join(keep, os.path.basename(path)))
		print(f"\nThe reports are also in {keep}.")
finally:
	shutil.rmtree(root, ignore_errors=True)
print(f"\n{len(failures)} failed")
sys.exit(1 if failures else 0)
