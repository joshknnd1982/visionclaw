# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A scan made into an accessible document in the chat, with Windows' own OCR, a real model and LibreOffice (Group 8a, idea 4
of docs/PLAN-chatbot.md). The script draws three scans a blind person is given, none of them the page the layout rules were
written from: a two-page letter from a housing office as a scanned PDF (a title, headings, paragraphs that run across lines
and pages, a list, a table of payments, a drawn logo, "Page 1 of 2" at the foot), a one-page flyer photographed a little
crooked (a picture file), and a newsletter page in two columns. Each is put in a stand-in for the user's own Documents and
attached, and the chat is asked to make it accessible, as the chat window runs it (chattools.Session), answering the
question with Word for the first, LibreOffice Writer for the second and Markdown for the third. Windows' own OCR stands in
for NVDA's (tests/winocr.py).

Plain code judges each, with words written before the script was first run: the file is made beside the original and the
original is as it was; the headings, list items and table cells the drawing holds are there, as headings, items and a
table; a paragraph broken across lines (and pages) is one paragraph; the page numbers are gone; a drawing was described by
the model and said to be the model's. Then LibreOffice on this computer opens each Word and Writer file and writes it in its
partner format, and VisionClaw's reader reads that again: the headings and the table must have come through. Every answer
is printed whole: read them.

Everything is in a folder of the script's own in the temporary folder, deleted at the end; with --keep FOLDER the scans and
the documents made of them are left in FOLDER (a folder that is not there yet) for a person to open. VisionClaw's log runs at
Detailed there, and the script checks that nothing of the chat reached it. Nothing of the user's is opened or changed, and
nothing goes online.

	python -u tests/live_chatscan.py MODELS_FOLDER MODELID [--keep FOLDER]

Run it with the smallest and the largest model on the disk, one at a time on the graphics card."""
import builtins
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types

import harness

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from visionClaw import chattools  # noqa: E402
from visionClaw.claw import busy, catalog, chatdocs, chatpics, debuglog, documents, runtime  # noqa: E402
from visionClaw.claw import changes as changesModule  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw.documents import convert, model  # noqa: E402

import winocr  # noqa: E402

PAGE = (1240, 1754)


def font(size, bold=False):
	for name in (("arialbd.ttf",) if bold else ()) + ("arial.ttf",):
		try:
			return ImageFont.truetype(name, size)
		except OSError:
			pass
	return ImageFont.load_default()


def letterPages():
	"""Two pages of a letter from a housing office."""
	body, bold = font(30), font(30, True)
	first = Image.new("RGB", PAGE, "white")
	d = ImageDraw.Draw(first)
	# A drawn logo no OCR reads: a house in a circle, at the top right.
	d.ellipse((980, 70, 1140, 230), outline="black", width=6)
	d.polygon(((1010, 160), (1060, 110), (1110, 160)), outline="black", width=6)
	d.rectangle((1025, 160, 1095, 205), outline="black", width=6)
	y = 110
	d.text((100, y), "Riverside Housing", font=font(62, True), fill="black")
	y += 130
	for line in ("Dear Ms Patel,", ):
		d.text((100, y), line, font=body, fill="black")
		y += 60
	d.text((100, y), "Your new rent", font=font(44, True), fill="black")
	y += 75
	for line in ("From the first of April your rent will be 650 pounds a month. This is",
			"the first change in two years, and it pays for the new boilers and the",
			"repairs to the roof that tenants asked for at the meeting in January."):
		d.text((100, y), line, font=body, fill="black")
		y += 42
	y += 45
	d.text((100, y), "What changes", font=font(44, True), fill="black")
	y += 75
	for item in ("Rent goes up by 25 pounds a month", "Service charge stays the same", "Water is still paid to the council"):
		d.text((120, y), "•", font=body, fill="black")
		d.text((160, y), item, font=body, fill="black")
		y += 48
	y += 45
	d.text((100, y), "Payments", font=font(44, True), fill="black")
	y += 75
	cols = (100, 500, 860)
	for r, row in enumerate((("Month", "Rent", "Service"), ("March", "625.00", "40.00"), ("April", "650.00", "40.00"),
			("May", "650.00", "40.00"))):
		for c, cell in enumerate(row):
			d.text((cols[c], y), cell, font=bold if r == 0 else body, fill="black")
		y += 52
	y += 50
	for line in ("If you pay by standing order, please change the amount with your bank",
			"before the first of April. If you pay by direct debit, you do not need"):
		d.text((100, y), line, font=body, fill="black")
		y += 42
	d.text((560, 1660), "Page 1 of 2", font=font(24), fill="black")
	second = Image.new("RGB", PAGE, "white")
	d = ImageDraw.Draw(second)
	y = 110
	for line in ("to do anything: we will change it for you and write to you ten days",
			"before the first payment."):
		d.text((100, y), line, font=body, fill="black")
		y += 42
	y += 45
	d.text((100, y), "Help with your rent", font=font(44, True), fill="black")
	y += 75
	for line in ("If the new rent is hard to pay, call our money advice line on Monday to",
			"Friday. We can check whether you can get help with housing costs."):
		d.text((100, y), line, font=body, fill="black")
		y += 42
	y += 60
	d.text((100, y), "Yours sincerely,", font=body, fill="black")
	y += 60
	d.text((100, y), "Tom Reed, Rent Team", font=body, fill="black")
	d.text((560, 1660), "Page 2 of 2", font=font(24), fill="black")
	return first, second


def flyerPage():
	"""A one-page flyer, photographed a little crooked."""
	image = Image.new("RGB", PAGE, "white")
	d = ImageDraw.Draw(image)
	body = font(32)
	y = 140
	d.text((100, y), "Summer Fair", font=font(70, True), fill="black")
	y += 140
	for line in ("Come to the summer fair on the village green on Saturday the twelfth",
			"of July, from ten in the morning until four in the afternoon. There will",
			"be cakes, plants, games for children and a brass band."):
		d.text((100, y), line, font=body, fill="black")
		y += 46
	y += 60
	d.text((100, y), "Stalls", font=font(48, True), fill="black")
	y += 80
	for item in ("Cakes and jam", "Plants and seeds", "Second-hand books"):
		d.text((120, y), "•", font=body, fill="black")
		d.text((165, y), item, font=body, fill="black")
		y += 52
	y += 60
	d.text((100, y), "Entry is free. Dogs on leads are welcome.", font=body, fill="black")
	return image.rotate(1.2, resample=Image.BICUBIC, expand=False, fillcolor="white")


def newsletterPage():
	"""A newsletter page in two columns, under one title."""
	image = Image.new("RGB", PAGE, "white")
	d = ImageDraw.Draw(image)
	body = font(26)
	d.text((100, 110), "Library News", font=font(64, True), fill="black")
	columns = (
		(100, "New audio books", ("The library now lends audio books on", "small players that need no computer.", "Ask at the desk to borrow one for", "three weeks.")),
		(660, "Opening hours", ("From May the library opens at nine", "on weekdays and at ten on Saturday.", "It is closed on Sundays and on", "public holidays.")),
	)
	for x, heading, lines in columns:
		y = 260
		d.text((x, y), heading, font=font(38, True), fill="black")
		y += 65
		for line in lines:
			d.text((x, y), line, font=body, fill="black")
			y += 38
	return image


# (the file, how it is made, the kind chosen in the question (its index), the headings, list items and table cells that must
# be there, words that must be in one paragraph, words that must not be there at all, whether the model must have described
# a drawing).
ITEMS = [
	("Rent letter.pdf", "letter", 0, {
		"headings": ["Riverside Housing", "Your new rent", "What changes", "Payments", "Help with your rent"],
		"items": ["Rent goes up by 25 pounds a month", "Service charge stays the same", "Water is still paid to the council"],
		"cells": ["Month", "Rent", "Service", "March", "625.00", "April", "650.00"],
		"together": [("From the first of April", "at the meeting in January"), ("If you pay by standing order", "before the first payment")],
		"never": ["Page 1 of 2", "Page 2 of 2"], "drawing": True,
		# The judge looks at levels since the first run, in which "Help with your rent" came out a level lower.
		"levels": {"Riverside Housing": 1, "Your new rent": 2, "What changes": 2, "Payments": 2, "Help with your rent": 2}}),
	("Fair flyer.png", "flyer", 1, {
		"headings": ["Summer Fair", "Stalls"], "items": ["Cakes and jam", "Plants and seeds", "Second-hand books"], "cells": [],
		"together": [("Come to the summer fair", "and a brass band")], "never": [], "drawing": False}),
	("Library news.pdf", "news", 2, {
		"headings": ["Library News", "New audio books", "Opening hours"], "items": [], "cells": [],
		"together": [("The library now lends", "for three weeks"), ("From May the library", "public holidays")],
		"never": [], "drawing": False, "order": ["New audio books", "three weeks", "Opening hours"]}),
]


def make(kind, name, folder):
	path = os.path.join(folder, name)
	if kind == "letter":
		first, second = letterPages()
		first.save(path, "PDF", resolution=150, save_all=True, append_images=[second])
	elif kind == "flyer":
		flyerPage().save(path)
	else:
		newsletterPage().save(path, "PDF", resolution=150)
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


def squeeze(text):
	return " ".join(str(text).split()).lower()


def judge(doc, want):
	"""What is wrong with a document read back, against what the drawing holds."""
	problems = []
	heads = [squeeze(block.text) for block in doc.of(model.HEADING)]
	items = [squeeze(block.text) for block in doc.of(model.ITEM)]
	paragraphs = [squeeze(block.text) for block in doc.of(model.PARAGRAPH)]
	cells = [squeeze(cell) for block in doc.of(model.TABLE) for row in (block.rows or []) for cell in row]
	text = squeeze(doc.text())
	for heading in want["headings"]:
		if squeeze(heading) not in heads:
			problems.append(f"no heading {heading!r}")
	for item in want["items"]:
		if squeeze(item) not in items:
			problems.append(f"no list item {item!r}")
	for cell in want["cells"]:
		if squeeze(cell) not in cells:
			problems.append(f"no table cell {cell!r}")
	for start, end in want["together"]:
		if not any(squeeze(start) in one and squeeze(end) in one for one in paragraphs):
			problems.append(f"{start!r} and {end!r} not in one paragraph")
	for words in want["never"]:
		if squeeze(words) in text:
			problems.append(f"{words!r} is still there")
	levels = {squeeze(block.text): block.level for block in doc.of(model.HEADING)}
	for heading, level in (want.get("levels") or {}).items():
		if squeeze(heading) in levels and levels[squeeze(heading)] != level:
			problems.append(f"the heading {heading!r} is level {levels[squeeze(heading)]}, not {level}")
	order = want.get("order")
	if order:
		at = [text.find(squeeze(words)) for words in order]
		if -1 in at or at != sorted(at):
			problems.append(f"not read in the order {order}")
	return problems, heads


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
	root = tempfile.mkdtemp(prefix="vc-live-chatscan-")
	own = {key: os.path.join(root, "own", key.capitalize()) for key in ("desktop", "documents", "downloads", "pictures", "music", "videos")}
	for path in own.values():
		os.makedirs(path)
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
	session.language = lambda: "en-GB"
	ocrCalls = [0]

	def ocr(image, cancel=None):
		ocrCalls[0] += 1
		return winocr.lines(image, cancel)

	session.ocr = ocr
	answer = [0]
	asked = []

	def askUser(question, choices, cancel=None):
		asked.append((question, list(choices)))
		return answer[0]

	session.askUser = askUser
	office = convert.findOffice()
	profile = os.path.join(root, "profile")
	right, madeFiles = 0, []
	try:
		for number, (name, kind, choice, want) in enumerate(ITEMS, 1):
			session.files[:] = []
			session.conversation.turns[:] = []
			session.lastSaved = None
			path = make(kind, name, own["documents"])
			before = digest(path)
			doc = chatpics.readPicture(path) if chatpics.isPicture(path) else documents.read(path)
			session.files.append(chatdocs.Attached(path, doc, 1))
			problems = []
			print(f"\n=== {number}. {name}: make this scan accessible")
			asked.clear()
			answer[0] = choice
			calls = ocrCalls[0]
			turn, refused, seconds = send(session, "make this scan accessible")
			if turn is None:
				print(f"  refused: {refused}")
				continue
			for question, choices in asked:
				print(f"  asked: {question}\n  choices: {choices}")
			text = turn.text + ("\n" + turn.added if turn.added else "")
			print(f"  ({seconds:.1f} s, OCR asked {ocrCalls[0] - calls} times)\n" + "\n".join("  " + line for line in text.splitlines()))
			if digest(path) != before:
				problems.append("the original was changed")
			made = (session.lastSaved or {}).get("path", "")
			if len(asked) != 1:
				problems.append(f"asked {len(asked)} questions, not one")
			if not made or not os.path.isfile(made):
				problems.append("no document was made")
			else:
				madeFiles.append((path, made))
				if os.path.dirname(made) != own["documents"]:
					problems.append("not made beside the original")
				again = documents.read(made)
				found, heads = judge(again, want)
				problems.extend(found)
				print(f"  read back: headings {heads}")
				if want["drawing"]:
					if "described by the model" not in text:
						problems.append("the drawing was not said to be described by the model")
					if "described by the model" not in squeeze(again.text()):
						problems.append("the document does not say the model described the drawing")
				if "mistakes" not in text or "OCR" not in text:
					problems.append("the answer does not say it was read by OCR and may hold mistakes")
				if "may hold mistakes" not in again.text():
					problems.append("the document does not say it may hold mistakes")
				ending = os.path.splitext(made)[1]
				partner = {".docx": "odt", ".odt": "docx"}.get(ending)
				if partner and office:
					converted, code = soffice(office, profile, root, made, partner)
					if not converted:
						problems.append(f"LibreOffice did not write it as {partner} (exit {code})")
					else:
						found, heads = judge(documents.read(converted), want)
						print(f"  LibreOffice wrote it as {os.path.basename(converted)}: headings {heads}")
						problems.extend(f"in LibreOffice's {partner}: {one}" for one in found)
			if session.record.speeds:
				speeds = [speed for speed in session.record.speeds if isinstance(speed, dict)]
				print(f"  the model: {len(speeds)} question(s), " + ", ".join(
					f"{speed.get('wrote', '?')} written at {round(speed.get('wroteRate') or 0, 1)}/s" for speed in speeds))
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
	leaked = [words for words in ("Rent letter", "Riverside", "Summer Fair", "Library News", "accessible", "Patel") if words in log]
	print(f"\nVisionClaw's log: {len(log.splitlines())} lines" + (f", with words of the chat: {leaked}" if leaked else
		", none with words of the chat"))
	print(f"LibreOffice: {office or 'not on this computer, so the documents were not opened'}")
	print(f"{right} of {len(ITEMS)} right with {modelId}")
	if keep:
		os.makedirs(keep)
		for original, made in madeFiles:
			shutil.copy2(original, keep)
			shutil.copy2(made, keep)
		print(f"The scans and the documents made of them are in {keep}.")
	shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
	main()
