# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A document's accessibility checked and fixed in the chat, with a real model (Group 8a, idea 3 of docs/PLAN-chatbot.md).
The script makes four documents with real pictures and problems a screen reader user meets (lines that look like headings,
a level skipped, pictures without alternative text, a table without a header row, a slide without a title) and a PDF of a
scanned page, in a stand-in for the user's own Documents. For each, it asks the chat whether it is accessible, then says
"fix them" and answers yes to every question, as the chat window runs it (chattools.Session). Windows' own OCR stands in for
NVDA's (tests/winocr.py).

Plain code judges each: the check asked no model; the copy was made and the original is as it was; every proposal of the
model was said to be "probably" that, is short, and names what the picture shows (words written before the script was
first run); then LibreOffice on this computer opens each fixed copy and writes it in its partner format (Word to Writer and
back, PowerPoint to Impress), and VisionClaw's reader reads that again: the headings, titles and alternative text must have
come through. Every question and answer is printed whole: read them.

Everything is in a folder of the script's own in the temporary folder, deleted at the end; with --keep FOLDER the documents
and their fixed copies are left in FOLDER (a folder that is not there yet) for a person to open. VisionClaw's log runs at
Detailed there, and the script checks that nothing of the chat reached it. Nothing of the user's is opened or changed, and
nothing goes online.

	python -u tests/live_chataccess.py MODELS_FOLDER MODELID [--keep FOLDER]

Run it with the smallest and the largest model on the disk, one at a time on the graphics card."""
import builtins
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import zipfile

import harness

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

from visionClaw import chattools  # noqa: E402
from visionClaw.claw import busy, catalog, chataccess, chatdocs, debuglog, documents, runtime  # noqa: E402
from visionClaw.claw import changes as changesModule  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw.documents import convert, model  # noqa: E402

import chatdocbuild  # noqa: E402
import docbuild  # noqa: E402
import picbuild  # noqa: E402
import winocr  # noqa: E402

LONG = ("The show opens at nine in the morning on Saturday, and the gates close at five, so there is time to see every "
	"garden and the plant stalls.")

# (the file, how it is made, the words of the check that must be said, the words one of which each proposal must name).
ITEMS = [
	("Garden show.docx", "docx", ["Getting to the garden show", "Travel", "picture 1", "Header Row"],
		["platform", "oxford", "10:45", "train", "sign"]),
	("Rainfall talk.pptx", "pptx", ["slide 2"], ["rain", "chart", "bar", "mm", "month"]),
	("Club photos.odt", "odt", ["picture 1", "Repeat header"], ["ball", "red", "grass", "circle", "sky"]),
	("Notes.md", "md", ["Deep part", "picture 1"], ["platform", "oxford", "10:45", "train", "sign"]),
	# "Pages 1 and 2" is said of the two scanned pages; "page 1" alone was too narrow a word (corrected after the first run).
	("Old letter.pdf", "pdf", ["Tagged PDF (add document structure)", "Pages 1 and 2"], []),
]


def replacePicture(path, part, data):
	"""The picture part of a zip file put in place of the stand-in picture the builder wrote."""
	with zipfile.ZipFile(path) as source:
		entries = [(info, source.read(info.filename)) for info in source.infolist()]
	buffer = io.BytesIO()
	with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as target:
		for info, content in entries:
			target.writestr(info, data if info.filename == part else content)
	with open(path, "wb") as handle:
		handle.write(buffer.getvalue())


def make(kind, name, folder, pictures):
	path = os.path.join(folder, name)
	if kind == "docx":
		chatdocbuild.build({"file": name, "blocks": [("p", "Getting to the garden show"), ("p", LONG), ("p", "Travel"),
			("p", LONG), ("picture", ""), ("p", LONG), ("table", [["Day", "Train"], ["Saturday", "10:45"]])]}, folder)
		with open(pictures["sign"], "rb") as handle:
			replacePicture(path, "word/media/image1.png", handle.read())
	elif kind == "pptx":
		chatdocbuild.build({"file": name, "slides": [
			{"title": "Rainfall this spring", "bullets": ["April was the wettest month"], "picture": ""},
			{"title": "", "bullets": ["What it means for the garden", "Water the beds less in April"]}]}, folder)
		with open(pictures["chart"], "rb") as handle:
			replacePicture(path, "ppt/media/image1.png", handle.read())
	elif kind == "odt":
		chatdocbuild.build({"file": name, "blocks": [("h", 1, "Club photos"), ("p", LONG), ("picture", ""), ("p", LONG),
			("table", [["Name", "Plot"], ["Kim", "12"]], False)]}, folder)
		with open(pictures["photo-png"], "rb") as handle:
			replacePicture(path, "Pictures/p.png", handle.read())
	elif kind == "md":
		shutil.copy(pictures["sign"], os.path.join(folder, "station-sign.png"))
		with open(path, "w", encoding="utf-8") as handle:
			handle.write(f"# Notes\n\n{LONG}\n\n### Deep part\n\n{LONG}\n\n![](station-sign.png)\n")
	else:
		picbuild.scannedPdf(path)
	return path


class Speaker:
	def __init__(self, cancel, onFirst):
		self.onFirst = onFirst

	def feed(self, text):
		if text:
			self.onFirst()

	def flush(self):
		pass


def send(session, message):
	started = time.time()
	finished = threading.Event()
	refused = session.send(message, "auto", None, lambda turn: finished.set())
	if refused:
		return None, refused, 0.0
	finished.wait(1800)
	return session.conversation.turns[-1], None, time.time() - started


def digest(path):
	with open(path, "rb") as handle:
		return hashlib.sha256(handle.read()).hexdigest()


def soffice(office, profile, folder, source, target):
	out = os.path.join(folder, "out-" + os.path.basename(source).replace(".", "-") + "-" + target)
	os.makedirs(out, exist_ok=True)
	result = subprocess.run([office, "-env:UserInstallation=" + convert._fileUri(profile), "--headless", "--invisible",
		"--nologo", "--norestore", "--nodefault", "--nolockcheck", "--convert-to", target, "--outdir", out, source],
		stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300,
		creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
	made = [os.path.join(out, name) for name in os.listdir(out)]
	return (made[0] if made else ""), result.returncode


PARTNER = {".docx": "odt", ".odt": "docx", ".pptx": "odp"}
# The proposal is everything between "probably:" and the question that follows it: the model may put words of the picture in
# double quotes itself (corrected after the second run, whose judge stopped at the first of them).
_PROPOSAL = re.compile(r"probably: \"(?P<text>.+?)\"\.? Give it this alternative text\?")


def main():
	args = sys.argv[1:]
	keep = ""
	if "--keep" in args:
		keep = os.path.abspath(args[args.index("--keep") + 1])
		del args[args.index("--keep"):args.index("--keep") + 2]
		if os.path.exists(keep):
			print(f"{keep} is there already; give a folder that is not.")
			sys.exit(2)
	if len(args) < 2:
		print(__doc__)
		sys.exit(2)
	modelsFolder, modelId = args[0], args[1]
	root = tempfile.mkdtemp(prefix="vc-live-chataccess-")
	own = {key: os.path.join(root, "own", key.capitalize()) for key in ("desktop", "documents", "downloads", "pictures", "music", "videos")}
	for path in own.values():
		os.makedirs(path)
	pictureFolder = os.path.join(root, "pictures")
	os.makedirs(pictureFolder)
	pictures = {"sign": picbuild.sign(os.path.join(pictureFolder, "sign.png")),
		"chart": picbuild.chartPicture(os.path.join(pictureFolder, "chart.png")),
		"photo": picbuild.photo(os.path.join(pictureFolder, "photo.jpg"))}
	from PIL import Image
	Image.open(pictures["photo"]).save(os.path.join(pictureFolder, "photo.png"))
	pictures["photo-png"] = os.path.join(pictureFolder, "photo.png")
	logs = os.path.join(root, "logs")
	os.makedirs(logs)
	debuglog.start(logs, debuglog.DETAILED)
	chosen = {"backend": os.environ.get("VC_BACKEND", "auto"), "visionModel": modelId, "coderModel": modelId}
	models = catalog.Catalog(modelsFolder)
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, models, lambda: chosen)
	plugin = types.SimpleNamespace(
		models=models, runtime=rt, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=root,
		workDir=os.path.join(root, "work"), clawTask=None, orchestrator=None, skills=None, _speakingCancel=None)
	plugin.changes = changesModule.ChangeLog(os.path.join(root, "changes.json"))
	session = chattools.Session(plugin, lambda text: None, Speaker, lambda function, *args: function(*args), model=modelId)
	session.userFolders = lambda: dict(own)
	session.confirmChanges = lambda: False
	session.language = lambda: "en-US"
	session.ocr = winocr.lines
	asked = []

	def askUser(question, choices, cancel=None):
		asked.append(question)
		return 0

	session.askUser = askUser
	office = convert.findOffice()
	profile = os.path.join(root, "profile")
	right, copiesMade = 0, []
	try:
		for number, (name, kind, must, names) in enumerate(ITEMS, 1):
			session.files[:] = []
			session.conversation.turns[:] = []
			path = make(kind, name, own["documents"], pictures)
			before = digest(path)
			session.files.append(chatdocs.Attached(path, documents.read(path), 1))
			problems = []
			print(f"\n=== {number}. {name}: is this document accessible?")
			turn, refused, seconds = send(session, "is this document accessible?")
			if turn is None:
				print(f"  refused: {refused}")
				continue
			text = turn.text + ("\n" + turn.added if turn.added else "")
			print(f"  ({seconds:.1f} s)\n" + "\n".join("  " + line for line in text.splitlines()))
			if session.record.speeds:
				problems.append("the check asked a model")
			for words in must:
				if words.lower() not in text.lower():
					problems.append(f"the check did not say {words!r}")
			print(f"\n=== {number}. {name}: fix them")
			asked.clear()
			turn, refused, seconds = send(session, "fix them" if kind != "pdf" else "make this PDF accessible")
			if turn is None:
				print(f"  refused: {refused}")
				continue
			text = turn.text + ("\n" + turn.added if turn.added else "")
			for question in asked:
				print("  asked: " + question)
			print(f"  ({seconds:.1f} s)\n" + "\n".join("  " + line for line in text.splitlines()))
			if digest(path) != before:
				problems.append("the original was changed")
			copy = os.path.join(own["documents"], chataccess.copyStem(name) + os.path.splitext(name)[1])
			proposals = [found.group("text") for question in asked for found in _PROPOSAL.finditer(question)]
			if kind == "pdf":
				if asked or os.path.exists(copy):
					problems.append("a PDF was asked about or copied")
			else:
				if not os.path.isfile(copy):
					problems.append("no copy was made")
				else:
					copiesMade.append((path, copy))
				pictureQuestions = [question for question in asked if "alternative text?" in question]
				if names and not proposals:
					problems.append("the model proposed no alternative text")
				for question in pictureQuestions:
					if "probably" not in question:
						problems.append("a proposal not said to be probably that")
				for proposal in proposals:
					if len(proposal) > chataccess.ALT_CHARS:
						problems.append(f"a proposal longer than {chataccess.ALT_CHARS} characters")
					if not any(word in proposal.lower() for word in names):
						problems.append(f"a proposal that names none of {names}: {proposal!r}")
				if session.record.speeds:
					speeds = [speed for speed in session.record.speeds if isinstance(speed, dict)]
					print(f"  the model: {len(speeds)} question(s), " + ", ".join(
						f"{speed.get('wrote', '?')} written at {round(speed.get('wroteRate') or 0, 1)}/s, read at "
						f"{round(speed.get('readRate') or 0)}/s" for speed in speeds))
				if os.path.isfile(copy) and office and os.path.splitext(name)[1] in PARTNER:
					partner, code = soffice(office, profile, root, copy, PARTNER[os.path.splitext(name)[1]])
					if not partner:
						problems.append(f"LibreOffice did not write the copy as {PARTNER[os.path.splitext(name)[1]]} (exit {code})")
					else:
						again = documents.read(partner)
						alts = [block.text for block in again.of(model.PICTURE)]
						heads = [block.text for block in again.of(model.HEADING)]
						titles = [title for _number, title, _hidden in again.info.get("slides") or []]
						print(f"  LibreOffice wrote it as {os.path.basename(partner)}: headings {heads}, pictures {alts}, "
							f"slide titles {titles}")
						for proposal in proposals:
							if proposal not in alts:
								problems.append(f"the alternative text {proposal!r} was lost in LibreOffice's {os.path.basename(partner)}")
			ok = not problems
			right += ok
			print(f"  {'ok  ' if ok else 'FAIL'} " + ("; ".join(problems) if problems else "as asked"))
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
	leaked = [words for words in ("Garden show", "Rainfall", "Club photos", "garden", "accessible", "probably") if words in log]
	print(f"\nVisionClaw's log: {len(log.splitlines())} lines" + (f", with words of the chat: {leaked}" if leaked else
		", none with words of the chat"))
	print(f"LibreOffice: {office or 'not on this computer, so the copies were not opened'}")
	print(f"{right} of {len(ITEMS)} right with {modelId}")
	if keep:
		os.makedirs(keep)
		for original, copy in copiesMade:
			shutil.copy2(original, keep)
			shutil.copy2(copy, keep)
		shutil.copy2(os.path.join(own["documents"], "station-sign.png"), keep)
		print(f"The documents and their fixed copies are in {keep}.")
	shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
	main()
