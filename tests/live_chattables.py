# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The tables of a picture, a PDF or a document put into a spreadsheet in the chat, with Windows' own OCR, a real model and
LibreOffice (Group 8a, idea 6 of docs/PLAN-chatbot.md). The script makes four files a blind person is given, none of them a
page the rules were written from: a photographed till receipt (a picture file, a little crooked, with a Total row), a bank
statement that LibreOffice on this computer makes into a PDF from a Word document (a PDF of text: its table is read from the
PDF's own text), a price list scanned into a PDF of two pages (pictures: read with OCR), and a timesheet photographed with
no Total row, for which the script makes OCR's reading worse on purpose, in two cells (a letter O for a zero, and a cell
left out), so that plain code must find them and the model must read them again from the picture. Each is put in a
stand-in for the user's own Documents and attached, and the chat is asked to put its tables into a spreadsheet, as the chat
window runs it (chattools.Session), answering the question with an Excel workbook or a LibreOffice Calc spreadsheet. Windows'
own OCR stands in for NVDA's (tests/winocr.py).

Plain code judges each, with the tables the script drew, written before the script was first run: every cell of each table
is held against what was drawn; a cell that is not as drawn must be among the cells the answer says to check (the promise
of idea 6: what may be wrong is said); the original is as it was; the file is made beside it. Then LibreOffice opens each
file and writes it in its partner format (.xlsx as .ods, .ods as .xlsx), and VisionClaw's reader reads that again: the
sheets and their cells must have come through. Every answer is printed whole: read them.

Everything is in a folder of the script's own in the temporary folder, deleted at the end; with --keep FOLDER the files and
the spreadsheets made of them are left in FOLDER (a folder that is not there yet) for a person to open. VisionClaw's log
runs at Detailed there, and the script checks that nothing of the chat reached it. Nothing of the user's is opened or
changed, and nothing goes online.

	python -u tests/live_chattables.py MODELS_FOLDER MODELID [--keep FOLDER]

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
from visionClaw.claw import busy, catalog, chatdocs, chatpics, chattables, debuglog, documents, runtime  # noqa: E402
from visionClaw.claw import changes as changesModule  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw.documents import convert, model, write  # noqa: E402

import winocr  # noqa: E402

PAGE = (1240, 1754)

# The tables drawn, as a person reads them; a sheet named by the heading over each.
RECEIPT = [["Item", "Qty", "Price"], ["Bread", "2", "3.40"], ["Milk", "1", "1.15"], ["Apples", "6", "2.70"],
	["Coffee", "1", "5.99"], ["Eggs", "12", "3.25"], ["Total", "", "16.49"]]
STATEMENT = [["Date", "Description", "Paid out", "Paid in", "Balance"], ["3 March", "Card payment, Corner Shop", "12.40", "",
	"1,187.60"], ["5 March", "Salary", "", "1,650.00", "2,837.60"], ["9 March", "Rent, standing order", "650.00", "", "2,187.60"],
	["14 March", "Electricity, direct debit", "58.20", "", "2,129.40"]]
PRICES_ONE = [["Size", "Width", "Price"], ["Small", "30 cm", "12.00"], ["Medium", "45 cm", "18.50"], ["Large", "60 cm", "24.00"],
	["Extra large", "90 cm", "39.95"]]
PRICES_TWO = [["Service", "Time", "Price"], ["Fitting", "1 hour", "25.00"], ["Delivery", "next day", "8.50"],
	["Removal of old blinds", "30 minutes", "10.00"]]
TIMESHEET = [["Day", "Start", "End", "Hours"], ["Monday", "9:00", "17:00", "8.00"], ["Tuesday", "9:30", "17:00", "7.50"],
	["Wednesday", "8:00", "16:00", "8.00"], ["Thursday", "10:00", "16:30", "6.50"], ["Friday", "9:00", "13:00", "4.00"]]
# What the script does to OCR's reading of the timesheet on purpose: the word "7.50" read as "7.5O", and Wednesday's
# "8.00" left out.
SPOIL = {"7.50": "7.5O"}


def font(size, bold=False):
	for name in (("arialbd.ttf",) if bold else ()) + ("arial.ttf",):
		try:
			return ImageFont.truetype(name, size)
		except OSError:
			pass
	return ImageFont.load_default()


def drawTable(d, rows, top, columns, size=30, pitch=54):
	for r, row in enumerate(rows):
		for c, cell in enumerate(row):
			if cell:
				d.text((columns[c], top + r * pitch), cell, font=font(size, r == 0), fill="black")
	return top + len(rows) * pitch


def receiptPicture():
	image = Image.new("RGB", PAGE, "white")
	d = ImageDraw.Draw(image)
	d.text((100, 110), "Green Grocer", font=font(60, True), fill="black")
	d.text((100, 200), "12 High Street, receipt 0457", font=font(28), fill="black")
	d.text((100, 300), "Your shopping", font=font(40, True), fill="black")
	drawTable(d, RECEIPT, 380, (100, 520, 820))
	d.text((100, 820), "Thank you for shopping with us.", font=font(28), fill="black")
	return image.rotate(-0.7, expand=False, fillcolor="white")


def pricePages():
	pages = []
	for heading, rows in (("Blinds made to measure", PRICES_ONE), ("Fitting and delivery", PRICES_TWO)):
		image = Image.new("RGB", PAGE, "white")
		d = ImageDraw.Draw(image)
		d.text((100, 110), "Window Blinds Price List", font=font(56, True), fill="black")
		d.text((100, 230), heading, font=font(40, True), fill="black")
		drawTable(d, rows, 320, (100, 560, 900))
		d.text((560, 1660), f"Page {len(pages) + 1} of 2", font=font(24), fill="black")
		pages.append(image)
	return pages


def timesheetPicture():
	image = Image.new("RGB", PAGE, "white")
	d = ImageDraw.Draw(image)
	d.text((100, 110), "Weekly timesheet", font=font(56, True), fill="black")
	d.text((100, 210), "Hours worked", font=font(40, True), fill="black")
	drawTable(d, TIMESHEET, 300, (100, 420, 680, 940))
	d.text((100, 680), "Signed by the manager on Friday.", font=font(28), fill="black")
	return image


def statementDocx(path):
	blocks = [model.Block(model.HEADING, "Current account statement", level=1),
		model.Block(model.PARAGRAPH, "Account 12345678, sort code 01-02-03. Statement for March 2026."),
		model.Block(model.HEADING, "Transactions", level=2),
		model.Block(model.TABLE, "", rows=[list(row) for row in STATEMENT], headerRows=1),
		model.Block(model.PARAGRAPH, "Please tell us within 30 days if anything here looks wrong.")]
	with open(path, "wb") as handle:
		handle.write(write.build(".docx", blocks, title="Current account statement").data)


def soffice(office, profile, folder, source, target):
	out = os.path.join(folder, "out-" + os.path.basename(source).replace(".", "-") + "-" + target)
	os.makedirs(out, exist_ok=True)
	result = subprocess.run([office, "-env:UserInstallation=" + convert._fileUri(profile), "--headless", "--invisible",
		"--nologo", "--norestore", "--nodefault", "--nolockcheck", "--convert-to", target, "--outdir", out, source],
		stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300,
		creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
	made = [os.path.join(out, name) for name in os.listdir(out)]
	return (made[0] if made else ""), result.returncode


# name, how it is made, the message, the answer to the question (0: the first kind offered, or Yes), the tables drawn by
# sheet name, and whether the script spoils OCR's reading.
ITEMS = [
	("Receipt photo.png", "receipt", "put the table in this picture into a spreadsheet", 0, {"Your shopping": RECEIPT}, False),
	("Bank statement.pdf", "statement", "put the tables in this PDF into a LibreOffice Calc spreadsheet", 0,
		{"Transactions": STATEMENT}, False),
	("Price list scan.pdf", "prices", "convert the scan to an Excel spreadsheet", 0,
		{"Blinds made to measure": PRICES_ONE, "Fitting and delivery": PRICES_TWO}, False),
	("Timesheet.png", "timesheet", "make an Excel workbook of the table in this photo", 0, {"Hours worked": TIMESHEET}, True),
]


def make(kind, name, folder, office, profile, root):
	path = os.path.join(folder, name)
	if kind == "receipt":
		receiptPicture().save(path)
	elif kind == "timesheet":
		timesheetPicture().save(path)
	elif kind == "prices":
		first, second = pricePages()
		first.save(path, "PDF", resolution=150, save_all=True, append_images=[second])
	else:
		source = os.path.join(root, "Bank statement.docx")
		statementDocx(source)
		made, code = soffice(office, profile, root, source, "pdf")
		if not made:
			raise RuntimeError(f"LibreOffice did not make the PDF (exit {code})")
		shutil.copyfile(made, path)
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


def sheetsOf(path):
	doc = documents.read(path)
	return {block.address.sheet: [[" ".join(str(cell).split()) for cell in row] for row in block.rows] for block in
		doc.of(model.TABLE)}


def squeeze(text):
	return " ".join(str(text).split()).lower()


def judgeSheets(got, want, said):
	"""(cells right, cells in all, cells wrong that the answer named to check, cells wrong it did not, sheets missing)."""
	right = total = flagged = missed = 0
	missing = []
	misses = []
	for name, rows in want.items():
		sheet = got.get(name)
		if sheet is None:
			missing.append(name)
			total += sum(1 for row in rows for cell in row if cell)
			continue
		for r, row in enumerate(rows):
			for c, cell in enumerate(row):
				if not cell and not (r < len(sheet) and c < len(sheet[r]) and sheet[r][c]):
					continue
				total += 1
				have = sheet[r][c] if r < len(sheet) and c < len(sheet[r]) else ""
				if squeeze(have) == squeeze(cell):
					right += 1
					continue
				named = chattables.tables.cellName(r, c) if hasattr(chattables, "tables") else ""
				if named and named in said:
					flagged += 1
				else:
					missed += 1
					misses.append(f"{name}!{named}: {have!r}, drawn {cell!r}")
	return right, total, flagged, missed, missing, misses


def spoiling(lines):
	"""OCR's lines with the timesheet's two cells made worse on purpose: a letter O for a zero, and Wednesday's hours left
	out (the second "8.00" from the top)."""
	eights = sorted((word.get("y", 0), at, index) for at, line in enumerate(lines) for index, word in enumerate(line)
		if word.get("text") == "8.00")
	drop = (eights[1][1], eights[1][2]) if len(eights) > 1 else None
	out = []
	for at, line in enumerate(lines):
		words = [dict(word, text=SPOIL.get(word.get("text", ""), word.get("text", ""))) for index, word in enumerate(line)
			if (at, index) != drop]
		if words:
			out.append(words)
	return out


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
	office = convert.findOffice()
	if not office:
		print("LibreOffice is not on this computer: the bank statement's PDF cannot be made, and nothing can be opened.")
		sys.exit(2)
	root = tempfile.mkdtemp(prefix="vc-live-chattables-")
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
	spoil = [False]

	def ocr(image, cancel=None):
		ocrCalls[0] += 1
		lines = winocr.lines(image, cancel)
		return spoiling(lines) if spoil[0] and lines is not None else lines

	session.ocr = ocr
	answer = [0]
	asked = []

	def askUser(question, choices, cancel=None):
		asked.append((question, list(choices)))
		return answer[0]

	session.askUser = askUser
	profile = os.path.join(root, "profile")
	right, madeFiles = 0, []
	cellsRight = cellsAll = cellsFlagged = cellsMissed = 0
	try:
		for number, (name, kind, message, choice, want, spoilIt) in enumerate(ITEMS, 1):
			session.files[:] = []
			session.conversation.turns[:] = []
			session.lastSaved = None
			path = make(kind, name, own["documents"], office, profile, root)
			before = digest(path)
			doc = chatpics.readPicture(path) if chatpics.isPicture(path) else documents.read(path)
			session.files.append(chatdocs.Attached(path, doc, 1))
			problems = []
			print(f"\n=== {number}. {name}: {message}" + (" (OCR's reading of two cells made worse on purpose)" if spoilIt else ""))
			asked.clear()
			answer[0] = choice
			spoil[0] = spoilIt
			calls = ocrCalls[0]
			record = getattr(session, "record", None)
			speedsBefore = len([speed for speed in (record.speeds if record else []) if isinstance(speed, dict)])
			turn, refused, seconds = send(session, message)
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
				problems.append("no spreadsheet was made")
			else:
				madeFiles.append((path, made))
				if os.path.dirname(made) != own["documents"]:
					problems.append("not made beside the original")
				got = sheetsOf(made)
				print(f"  read back: sheets {list(got)}")
				for sheet, rows in got.items():
					print(f"    {sheet}: {rows}")
				good, total, flagged, missed, missing, misses = judgeSheets(got, want, text)
				cellsRight += good
				cellsAll += total
				cellsFlagged += flagged
				cellsMissed += missed
				print(f"  cells as drawn: {good} of {total}; not as drawn and named to check: {flagged}; not as drawn and not "
					f"named: {missed}")
				for line in misses:
					print(f"    not named: {line}")
				if missing:
					problems.append(f"no sheet {missing}")
				if missed:
					problems.append(f"{missed} cell(s) not as drawn and not named to check")
				if "reads back the same" not in text:
					problems.append("it did not read back the same")
				if spoilIt:
					hours = got.get("Hours worked") or []
					if not (len(hours) > 3 and hours[2][3] == "7.50" and hours[3][3] == "8.00"):
						problems.append("the model did not read the two spoiled cells back to what was drawn")
				ending = os.path.splitext(made)[1]
				partner = {".xlsx": "ods", ".ods": "xlsx"}.get(ending)
				if partner:
					converted, code = soffice(office, profile, root, made, partner)
					if not converted:
						problems.append(f"LibreOffice did not write it as {partner} (exit {code})")
					else:
						again = sheetsOf(converted)
						print(f"  LibreOffice wrote it as {os.path.basename(converted)}: sheets {list(again)}")
						if {key: value for key, value in again.items()} != got:
							differ = [key for key in set(again) | set(got) if again.get(key) != got.get(key)]
							problems.append(f"in LibreOffice's {partner} the sheets {differ} differ")
							for key in differ:
								print(f"    LibreOffice's {key}: {again.get(key)}")
			record = getattr(session, "record", None)
			speeds = [speed for speed in (record.speeds if record else []) if isinstance(speed, dict)]
			if speeds:
				print(f"  the model: {len(speeds)} question(s), " + ", ".join(
					f"{speed.get('wrote', '?')} written at {round(speed.get('wroteRate') or 0, 1)}/s" for speed in speeds))
			else:
				print("  the model: not asked")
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
	leaked = [words for words in ("Receipt photo", "Green Grocer", "Bank statement", "Corner Shop", "Price list", "Timesheet",
		"(tables)") if words in log]
	print(f"\nVisionClaw's log: {len(log.splitlines())} lines" + (f", with words of the chat: {leaked}" if leaked else
		", none with words of the chat"))
	print(f"LibreOffice: {office}")
	print(f"cells as drawn: {cellsRight} of {cellsAll}; not as drawn and named to check: {cellsFlagged}; not as drawn and not "
		f"named: {cellsMissed}")
	print(f"{right} of {len(ITEMS)} right with {modelId}")
	if keep:
		os.makedirs(keep)
		for original, made in madeFiles:
			shutil.copy2(original, keep)
			shutil.copy2(made, keep)
		print(f"The files and the spreadsheets made of them are in {keep}.")
	shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
	main()
