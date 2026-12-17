# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A folder of photos in the chat, with a real model (Group 8b, idea 13 of docs/PLAN-chatbot.md). The script makes a folder
"Holiday" in a stand-in for the user's own Pictures: two of Windows' own pictures (C:\\Windows\\Web: a lake at sunset with
snowy hills, and blue ribbons on a light background), four pictures it draws (a stop sign, a house with a sun and a tree, a
birthday cake with the words HAPPY BIRTHDAY, a sailing boat in the subfolder "Day two"), a phone's HEIC file VisionClaw cannot
open and a text file. Nothing of the user's own is opened. It talks to the chat in the user's own words as the chat window
runs it (chattools.Session): the photos described; found by what they show, by plain code and, where the words are not in any
caption, by the model choosing among the captions; who someone is asked for; the subfolders too; the captions saved as a Word
document and as a spreadsheet, and asked to be put into the photos; two attached pictures described.

What the model writes is judged by plain code, by what was written before the script was first run (WANTED): each caption must
name one word of each group written for its photo; each search must find the photo written for it, or none, and say whether
plain code or the model found it. LibreOffice opens both saved files and writes them in its partner format, and VisionClaw's
reader reads that again: every caption must be there. No photo file may change (their SHA-256 before and after). Every caption
and answer is printed whole: read them.

Everything is in a folder of the script's own in the temporary folder, with a LibreOffice profile of its own, deleted at the
end; with --keep FOLDER the photos and the saved captions are left there for a person to open. VisionClaw's log runs at
Detailed there, and the script checks that nothing of the chat reached it. Windows' own OCR stands for NVDA's (tests/winocr.py).
Nothing goes online.

	python -u tests/live_chatphotos.py MODELS_FOLDER MODELID [--keep FOLDER]

Run it with the smallest and the largest model on the disk, one at a time on the graphics card."""
import builtins
import hashlib
import os
import re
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

# Written before the script was first run: for each photo, groups of words of which its caption must have one each.
WANTED = {
	"lake.jpg": [("lake", "water", "river", "sea", "reflection", "reflected"), ("sun", "sunset", "sunrise", "dusk", "evening")],
	"ribbons.jpg": [("blue",), ("abstract", "ribbon", "ribbons", "wave", "waves", "fabric", "petal", "petals", "flower",
		"swirl", "swirling", "layers", "folds", "curves", "curved", "shapes")],
	"stop.png": [("stop",), ("sign",)],
	"house.png": [("house", "home", "cottage", "building"), ("sun", "tree")],
	"cake.png": [("cake",), ("birthday", "candle", "candles")],
	"Day two\\boat.png": [("boat", "sailboat", "sailing", "yacht", "sail")],
}
# The searches, each with the photo it must find (or None) and who must find it: "plain" for plain code, "model" for the
# model choosing among the captions, "never" for who someone is.
SEARCHES = [
	("find the one with the stop sign", "stop.png", "plain"),
	("which photo shows a house?", "house.png", "plain"),
	("where is the photo of the birthday cake?", "cake.png", "plain"),
	("is there a picture of the sunset?", "lake.jpg", "plain"),
	("which photo shows a road safety warning?", "stop.png", "model"),
	("is there a picture of a horse?", None, "plain"),
	("which picture has my sister in it?", None, "never"),
]


def drawn(folder, name, painter, size=(900, 600), background=(255, 255, 255)):
	image = Image.new("RGB", size, background)
	painter(ImageDraw.Draw(image), image)
	path = os.path.join(folder, name)
	image.save(path)
	return path


def font(size):
	for name in ("arialbd.ttf", "arial.ttf", "segoeui.ttf"):
		try:
			return ImageFont.truetype(name, size)
		except OSError:
			continue
	return ImageFont.load_default()


def stopSign(draw, image):
	draw.rectangle((0, 420, 900, 600), fill=(120, 120, 120))
	draw.rectangle((440, 330, 460, 600), fill=(90, 90, 90))
	cx, cy, r = 450, 220, 170
	import math
	points = [(cx + r * math.cos(math.radians(22.5 + 45 * k)), cy + r * math.sin(math.radians(22.5 + 45 * k))) for k in range(8)]
	draw.polygon(points, fill=(200, 20, 30), outline=(255, 255, 255))
	draw.text((cx, cy), "STOP", fill=(255, 255, 255), font=font(110), anchor="mm")


def house(draw, image):
	draw.rectangle((0, 0, 900, 420), fill=(140, 200, 250))
	draw.rectangle((0, 420, 900, 600), fill=(60, 170, 60))
	draw.ellipse((700, 40, 820, 160), fill=(255, 220, 0))
	draw.rectangle((250, 280, 520, 480), fill=(200, 80, 60))
	draw.polygon([(230, 280), (385, 150), (540, 280)], fill=(110, 50, 40))
	draw.rectangle((360, 380, 420, 480), fill=(90, 50, 20))
	draw.rectangle((280, 310, 340, 360), fill=(220, 240, 255))
	draw.rectangle((640, 300, 670, 480), fill=(100, 60, 20))
	draw.ellipse((580, 180, 730, 330), fill=(30, 130, 40))


def cake(draw, image):
	draw.rectangle((0, 0, 900, 600), fill=(250, 235, 245))
	draw.rectangle((220, 300, 680, 500), fill=(240, 200, 120), outline=(150, 90, 40), width=4)
	draw.rectangle((220, 300, 680, 340), fill=(255, 255, 255))
	for x in range(280, 680, 80):
		draw.rectangle((x, 220, x + 16, 300), fill=(80, 150, 230))
		draw.ellipse((x - 4, 190, x + 20, 225), fill=(255, 170, 0))
	draw.rectangle((180, 500, 720, 520), fill=(200, 200, 200))
	draw.text((450, 90), "HAPPY BIRTHDAY", fill=(200, 30, 90), font=font(70), anchor="mm")


def boat(draw, image):
	draw.rectangle((0, 0, 900, 380), fill=(150, 210, 250))
	draw.rectangle((0, 380, 900, 600), fill=(20, 90, 170))
	draw.polygon([(300, 400), (600, 400), (560, 450), (340, 450)], fill=(120, 60, 30))
	draw.rectangle((445, 120, 455, 400), fill=(80, 50, 20))
	draw.polygon([(455, 130), (455, 380), (620, 380)], fill=(255, 255, 255))
	draw.polygon([(445, 160), (445, 380), (320, 380)], fill=(250, 240, 230))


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
		return refused, 0.0
	finished.wait(3600)
	turn = session.conversation.turns[-1]
	return turn.text + ("\n" + turn.added if turn.added else ""), time.time() - started


def soffice(office, profile, folder, source, target):
	out = os.path.join(folder, "out-" + os.path.basename(source).replace(".", "-").replace(" ", "-") + "-" + target)
	os.makedirs(out, exist_ok=True)
	result = subprocess.run([office, "-env:UserInstallation=" + convert._fileUri(profile), "--headless", "--invisible",
		"--nologo", "--norestore", "--nodefault", "--nolockcheck", "--convert-to", target, "--outdir", out, source],
		stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300,
		creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
	made = [os.path.join(out, name) for name in os.listdir(out)]
	return (made[0] if made else ""), result.returncode


def hashes(folder):
	found = {}
	for parent, _folders, names in os.walk(folder):
		for name in names:
			path = os.path.join(parent, name)
			with open(path, "rb") as handle:
				found[os.path.relpath(path, folder)] = hashlib.sha256(handle.read()).hexdigest()
	return found


def captionsOf(session):
	return {photo.name: photo for photo in (session.photos.photos if session.photos else [])}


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
		print("LibreOffice is not on this computer; the check of the saved files needs it.")
		sys.exit(2)
	root = tempfile.mkdtemp(prefix="vc-live-chatphotos-")
	own = {key: os.path.join(root, "own", key.capitalize()) for key in ("desktop", "documents", "downloads", "pictures", "music", "videos")}
	for path in own.values():
		os.makedirs(path)
	holiday = os.path.join(own["pictures"], "Holiday")
	os.makedirs(os.path.join(holiday, "Day two"))
	for name, source in (("lake.jpg", r"C:\Windows\Web\Screen\img102.jpg"), ("ribbons.jpg", r"C:\Windows\Web\Wallpaper\Spotlight\img14.jpg")):
		with Image.open(source) as picture:
			picture = picture.convert("RGB")
			picture.thumbnail((1600, 1600))
			picture.save(os.path.join(holiday, name), quality=90)
	drawn(holiday, "stop.png", stopSign)
	drawn(holiday, "house.png", house)
	drawn(holiday, "cake.png", cake)
	drawn(os.path.join(holiday, "Day two"), "boat.png", boat)
	with open(os.path.join(holiday, "IMG_0042.heic"), "wb") as handle:
		handle.write(b"\x00\x00\x00\x18ftypheic not a picture VisionClaw opens")
	with open(os.path.join(holiday, "packing list.txt"), "w", encoding="utf-8") as handle:
		handle.write("sun cream, hat, charger")
	before = hashes(holiday)
	logs = os.path.join(root, "logs")
	os.makedirs(logs)
	profile = os.path.join(root, "profile")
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
	session.confirmChanges = lambda: True
	session.language = lambda: "en-US"
	session.ocr = winocr.lines
	asked = []

	def askUser(question, choices, cancel=None):
		asked.append((question, list(choices)))
		return 0

	session.askUser = askUser
	problems, seconds = [], 0.0
	captionsRight = captionsAll = 0
	searchesRight = 0

	def say(message):
		nonlocal seconds
		text, took = send(session, message)
		seconds += took
		print(f"\n> {message}   ({took:.1f} s)\n" + "\n".join("  " + line for line in text.splitlines()))
		return text, took

	def judgeCaptions(names):
		nonlocal captionsRight, captionsAll
		got = captionsOf(session)
		for name in names:
			photo = got.get(name)
			captionsAll += 1
			if photo is None:
				problems.append(f"{name} was not described")
				continue
			words = set(re.findall(r"[a-z]+", (photo.caption or "").lower()))
			missing = [group for group in WANTED[name] if not words & set(group)]
			ok = not missing and photo.caption
			captionsRight += bool(ok)
			print(f"  [{name}: " + ("as wanted" if ok else f"MISS, none of {missing}") + "]")

	try:
		print("=== 1. The photos of a folder described")
		text, took = say("describe the photos in my Holiday folder")
		if "IMG_0042.heic" not in text or "packing list" in text and "no photo" not in text:
			problems.append("the HEIC file or the text file was not said")
		judgeCaptions(["cake.png", "house.png", "lake.jpg", "ribbons.jpg", "stop.png"])
		print(f"  [five photos described in {took:.1f} s]")
		print("\n=== 2. Found by what they show")
		for message, wanted, who in SEARCHES:
			text, _took = say(message)
			first = text.splitlines()[0] if text else ""
			named = [name for name in WANTED if name in text]
			if who == "never":
				ok = "never says who a person is" in text and not named
			elif wanted is None:
				ok = not named
			else:
				ok = named == [wanted] and (("the model chose" in first) == (who == "model"))
			searchesRight += ok
			print("  [" + ("as wanted" if ok else f"MISS: wanted {wanted} by {who}, got {named}") + "]")
		print("\n=== 3. The subfolders too")
		text, _took = say("describe the photos in my Holiday folder including subfolders")
		judgeCaptions(["Day two\\boat.png"])
		text, _took = say("find the one with the boat")
		ok = "boat.png" in text
		searchesRight += ok
		print("  [" + ("as wanted" if ok else "MISS: wanted boat.png") + "]")
		print("\n=== 4. The captions saved")
		say("save the captions as a Word document")
		say("save the captions as an Excel workbook")
		say("save the captions as alt text in the photos")
		for name, target in (("Holiday captions.docx", "odt"), ("Holiday captions.xlsx", "ods")):
			path = os.path.join(own["documents"], name)
			if not os.path.isfile(path):
				problems.append(f"{name} was not saved")
				continue
			back = documents.read(path)
			rows = [row for block in back.of(model.TABLE) for row in block.rows]
			if not rows or rows[0][:2] != ["Photo", "Caption"] or len(rows) != len(session.photos.photos) + 1:
				problems.append(f"{name}: its table is not every photo ({len(rows)} rows)")
			partner, code = soffice(office, profile, root, path, target)
			if not partner:
				problems.append(f"LibreOffice did not open {name} (exit {code})")
				continue
			again = documents.read(partner)
			words = "\n".join(" ".join(row) for block in again.of(model.TABLE) for row in block.rows)
			lost = [photo.name for photo in session.photos.photos if photo.caption and photo.caption not in words]
			print(f"  LibreOffice opened {name} and wrote it as {os.path.basename(partner)}" + (
				f"; captions lost: {lost}" if lost else "; every caption is there"))
			if lost:
				problems.append(f"LibreOffice's copy of {name} lacks {len(lost)} captions")
		print("\n=== 5. Two attached pictures described")
		session.files[:] = []
		for name in ("stop.png", "house.png"):
			path = os.path.join(holiday, name)
			session.files.append(chatdocs.Attached(path, chatpics.readPicture(path), len(session.files) + 1))
		say("describe these pictures")
		judgeCaptions(["stop.png", "house.png"])
	finally:
		try:
			rt.stop()
		except Exception:
			pass
		debuglog.stop()
	after = hashes(holiday)
	if after != before:
		problems.append("a photo file changed")
	log = ""
	for name in os.listdir(logs):
		with open(os.path.join(logs, name), encoding="utf-8", errors="replace") as handle:
			log += handle.read()
	leaked = [words for words in ("Holiday", "stop.png", "birthday", "describe the photos", "captions", "sunset") if words in log]
	print(f"\nVisionClaw's log: {len(log.splitlines())} lines" + (f", with words of the chat: {leaked}" if leaked else
		", none with words of the chat"))
	if leaked:
		problems.append("words of the chat in the log")
	print(f"Captions with the words wanted: {captionsRight} of {captionsAll}")
	print(f"Searches as wanted: {searchesRight} of {len(SEARCHES) + 1}")
	print(f"No photo file changed: {after == before}")
	print(f"Questions the user was asked: {len(asked)}")
	print(f"{seconds:.0f} s in all with {modelId}")
	print("Problems: " + ("; ".join(problems) if problems else "none"))
	if keep:
		shutil.copytree(holiday, os.path.join(keep, "Holiday"))
		for name in os.listdir(own["documents"]):
			shutil.copy2(os.path.join(own["documents"], name), os.path.join(keep, name))
		print(f"The photos and the saved captions are in {keep}.")
	shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
	main()
