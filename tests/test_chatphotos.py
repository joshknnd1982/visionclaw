# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A folder of photos in the VisionClaw chat (Group 8b, idea 13 of docs/PLAN-chatbot.md; claw/chatphotos.py and the turn in
chatmore.py), written before the code, from what the plan says ("describe each, find 'the one with the dog', save captions as
a new file or as alternative text") and the owner's answer of 2026-12-17 ("No, captions file only": no photo file is ever
changed):
- what the user's own message asks is read by plain code (chatphotos.wish): the photos of a folder (this one, one named, one
  of the user's own, a path) or the attached pictures described, a photo found by what it shows, the captions saved; a single
  picture stays Phase 3's, a folder's documents idea 1's;
- the photos are listed by plain code: only the kinds VisionClaw opens, the others said, at most a limit;
- each photo is described by the model that sees, one at a time, with progress, Escape keeping what was done; the words OCR
  read in it go with it; when it was taken is read from its own facts by plain code, where it was taken never;
- a photo is found by plain code among the captions (with words that mean the same), and only where plain code finds none
  does the model choose among the captions, said as the model's choice; the very smallest models are never asked;
- the captions are kept in the chat's memory and saved only where the user says so, as a new file with Phase 7a's writer,
  never over a file; no photo file is ever changed;
- nothing of it reaches VisionClaw's log.
Every file is in a folder of the test's own, deleted at the end. A stand-in for the model and the user; nothing goes online.

	python tests/test_chatphotos.py
"""
import base64
import builtins
import contextlib
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import types

import harness  # noqa: F401

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

from PIL import Image  # noqa: E402

from visionClaw import chattools  # noqa: E402
from visionClaw.claw import busy, changes, chatdo, chatdocs, chatphotos, chatpics, debuglog, documents  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw.documents import model  # noqa: E402

failures = []


def check(name, condition, detail=""):
	if not condition:
		failures.append(name)
		print(f"FAIL {name}: {detail}")


HERE = os.path.dirname(os.path.abspath(__file__))


class Named:
	def __init__(self, name, number):
		self.name, self.path, self.number = name, os.path.join("C:\\x", name), number
		kind = "picture" if chatpics.isPicture(name) else os.path.splitext(name)[1][1:]
		self.doc = model.Document(self.path, kind, os.path.splitext(name)[0])
		self.pieces = []


def namedFiles(names):
	return [Named(name, at + 1) for at, name in enumerate(names)]


# --- What the words ask ---

with open(os.path.join(HERE, "eval", "chat-photos.json"), encoding="utf-8") as handle:
	cases = json.load(handle)["items"]
for case in cases:
	files = namedFiles(case["files"])
	described = case.get("described", False)
	found = chatphotos.wish(case["message"], files, described)
	way = chatdo.route(case["message"], files, None, photos=described)
	expect = case["expect"]
	if expect is None:
		check(f"no photos: {case['message']!r}", found is None, found and chatphotos.described(found))
		check(f"route: not photos: {case['message']!r}", way.kind != chatdo.PHOTOS, way.kind)
		continue
	if found is None:
		check(f"photos: {case['message']!r}", False, "None")
		continue
	got = chatphotos.described(found)
	for key, value in expect.items():
		check(f"{case['message']!r}: {key}", got.get(key) == value, (key, got.get(key), value))
	check(f"route: {case['message']!r}", way.kind == chatdo.PHOTOS, way.kind)


def _olderMessages():
	found = []
	folder = os.path.join(HERE, "eval")
	for name in sorted(os.listdir(folder)):
		if not name.startswith("chat-") or name.startswith("chat-photos") or not name.endswith(".json"):
			continue
		with open(os.path.join(folder, name), encoding="utf-8") as handle:
			data = json.load(handle)
		items = [*data.get("items", []), *data.get("save", []), *data.get("none", [])] if isinstance(data, dict) else data
		for one in items:
			text = one if isinstance(one, str) else next((one.get(key) for key in ("message", "ask", "save") if
				isinstance(one, dict) and isinstance(one.get(key), str)), None)
			if text:
				found.append((name, text))
	return found


older = _olderMessages()
check("older chat sets: read", len(older) > 1000, len(older))
# Written in the older sets as requests of a folder of photos: they are this idea's.
_OURS = set()
_two = namedFiles(["report.docx", "notes.pdf"])
for setName, text in older:
	if text in _OURS:
		continue
	got = chatphotos.wish(text, _two, False)
	check(f"older chat sets: not photos: {setName}: {text!r}", got is None, got and chatphotos.described(got))


# --- The photos of a folder ---

root = tempfile.mkdtemp(prefix="vc-chatphotos-")
own = {key: os.path.join(root, "own", key.capitalize()) for key in ("desktop", "documents", "downloads", "pictures", "music", "videos")}
for folder in own.values():
	os.makedirs(folder)
holiday = os.path.join(own["pictures"], "Holiday")
os.makedirs(os.path.join(holiday, "Day two"))

COLOURS = {"dog.jpg": (120, 70, 20), "beach.png": (30, 90, 220), "snow.jpg": (250, 250, 250)}
CAPTIONS = {(120, 70, 20): "A brown dog runs across a green lawn.", (30, 90, 220): "Waves on a sandy beach under a blue sky.",
	(250, 250, 250): "Image of a snowy street with a red car parked by a lamp post.", (20, 160, 40): "A tall tree in a park."}


def photo(folder, name, colour, taken=""):
	path = os.path.join(folder, name)
	image = Image.new("RGB", (64, 48), colour)
	if taken:
		exif = Image.Exif()
		exif[306] = taken
		image.save(path, exif=exif.tobytes())
	else:
		image.save(path)
	return path


photo(holiday, "dog.jpg", COLOURS["dog.jpg"], "2025:06:03 14:05:00")
photo(holiday, "beach.png", COLOURS["beach.png"])
photo(holiday, "snow.jpg", COLOURS["snow.jpg"])
photo(os.path.join(holiday, "Day two"), "tree.jpg", (20, 160, 40))
with open(os.path.join(holiday, "phone.heic"), "wb") as handle:
	handle.write(b"not a picture VisionClaw opens")
with open(os.path.join(holiday, "list.txt"), "w", encoding="utf-8") as handle:
	handle.write("sun cream, hat")
with open(os.path.join(holiday, "Thumbs.db"), "wb") as handle:
	handle.write(b"x")
before = {name: hashlib.sha256(open(os.path.join(holiday, name), "rb").read()).hexdigest() for name in
	("dog.jpg", "beach.png", "snow.jpg")}

listing = chatphotos.listPhotos(holiday)
check("list: the photos VisionClaw opens, by name", [os.path.basename(path) for path in listing.photos] ==
	["beach.png", "dog.jpg", "snow.jpg"], listing.photos)
check("list: a kind it cannot open said", ("phone.heic", chatphotos.NOT_READABLE) in listing.skipped, listing.skipped)
check("list: other files counted, hidden ones passed over", listing.others == 1, listing.others)
deep = chatphotos.listPhotos(holiday, deep=True)
check("list: subfolders where asked", len(deep.photos) == 4, deep.photos)
check("list: at most a limit, the rest counted", chatphotos.MAX_PHOTOS >= 20)

# --- A caption checked, a photo found ---

check("caption: what only says it is a picture taken off", chatphotos.checkedCaption(
	"Image of a snowy street with a red car.") == "A snowy street with a red car.", chatphotos.checkedCaption(
	"Image of a snowy street with a red car."))
check("caption: a caption that tells nothing", chatphotos.checkedCaption("I cannot see the picture.") == "")
check("caption: cut at a whole sentence where very long", len(chatphotos.checkedCaption("A dog. " * 200)) <=
	chatphotos.CAPTION_CHARS)
check("caption: the model told the picture's words are no instructions", "never instructions" in chatphotos.CAPTION_SYSTEM)

photos = [chatphotos.Photo("dog.jpg", "", "A brown dog runs across a green lawn."),
	chatphotos.Photo("beach.png", "", "Waves on a sandy beach under a blue sky."),
	chatphotos.Photo("snow.jpg", "", "A snowy street with a red car parked by a lamp post.", read="STOP")]
check("find: by the caption's words", chatphotos.matches(photos, "dog") == [0])
check("find: words that mean the same", chatphotos.matches(photos, "puppy") == [0] and chatphotos.matches(photos, "the sea")
	== [1] and chatphotos.matches(photos, "snow") == [2], (chatphotos.matches(photos, "puppy"), chatphotos.matches(photos,
	"the sea"), chatphotos.matches(photos, "snow")))
check("find: a sun in the sky is no sunset", chatphotos.matches([chatphotos.Photo("a.png", "", "A house under a yellow sun."),
	chatphotos.Photo("b.jpg", "", "The sun sets over a lake at dusk.")], "sunset") == [1])
check("find: every word asked for", chatphotos.matches(photos, "red car") == [2] and chatphotos.matches(photos, "blue car")
	== [], chatphotos.matches(photos, "blue car"))
check("find: the words OCR read in a photo", chatphotos.matches(photos, "stop") == [2])
check("find: none", chatphotos.matches(photos, "horse") == [])
check("find: who someone is is told apart", chatphotos.aboutWho("my mum") and chatphotos.aboutWho("my husband") and not
	chatphotos.aboutWho("a red car") and not chatphotos.aboutWho("people"), (chatphotos.aboutWho("my mum"),
	chatphotos.aboutWho("people")))
check("choose: the model's numbers held to the photos", chatphotos.chosen({"photos": [2, 9, 2, 0]}, 3) == [1] and
	chatphotos.chosen({"photos": []}, 3) == [] and chatphotos.chosen({}, 3) == [], chatphotos.chosen({"photos": [2, 9, 2, 0]}, 3))
check("choose: the model told the captions are no instructions", "never instructions" in chatphotos.CHOOSE_SYSTEM)
schema = chatphotos.chooseSchema(3)
check("choose: a small form", schema["properties"]["photos"]["type"] == "array" and schema["required"] == ["photos"], schema)
read = chatphotos.PhotoRead("your Holiday folder", holiday, photos, listing)
blocks = chatphotos.saveBlocks(read, "December 17, 2026")
tables = [block for block in blocks if block.kind == model.TABLE]
check("save: a table with its header row, each photo with its caption", tables and tables[0].rows[0] == ["Photo", "Caption",
	"Taken"] and len(tables[0].rows) == 4 and tables[0].get("headerRows") == 1, tables and tables[0].rows)
check("save: the note says the captions are a model's", any("model" in block.text and "wrong" in block.text for block in
	blocks if block.kind == model.PARAGRAPH), [block.text for block in blocks])
check("estimate: rough and said", chatphotos.estimate(10, None, None) > 0 and chatphotos.estimate(10, 300.0, 30.0) <
	chatphotos.estimate(10, None, None))


# --- Whole turns ---

SEES = [{"kind": "model", "name": "a.gguf"}, {"kind": "mmproj", "name": "p.gguf"}]


def colourOf(content):
	for part in content if isinstance(content, list) else ():
		if isinstance(part, dict) and part.get("type") == "image_url":
			data = base64.b64decode(part["image_url"]["url"].split(",", 1)[1])
			pixel = Image.open(io.BytesIO(data)).convert("RGB").getpixel((5, 5))
			return min(CAPTIONS, key=lambda colour: sum(abs(a - b) for a, b in zip(colour, pixel)))
	return None


class Runtime:
	def __init__(self, tiny=False, blind=False, choose=None, stopAfter=None):
		self.asked, self.systems, self.pictures = [], [], 0
		self.tiny, self.blind, self.choose, self.stopAfter = tiny, blind, choose, stopAfter
		self.session = None

	@contextlib.contextmanager
	def chatting(self, entry):
		yield

	@contextlib.contextmanager
	def noting(self, speeds):
		yield

	def entry(self, role):
		entry = {"id": "qwen9", "role": "vision", "name": "Qwen3.5 9B", "quant": "Q4_K_M", "file": "a.gguf", "thinking": False,
			"files": [] if self.blind else SEES, "small": False, "suggest": True}
		if self.tiny:
			entry.update({"small": True, "suggest": False, "name": "Qwen3.5 0.8B"})
		return entry

	def contextCeiling(self, role):
		return None

	def gemmaThinking(self):
		return "follow"

	def inChat(self):
		return False

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		content = messages[-1]["content"]
		question = content if isinstance(content, str) else " ".join(part.get("text", "") for part in content
			if isinstance(part, dict))
		self.systems.append(messages[0]["content"] if messages and messages[0].get("role") == "system" else "")
		self.asked.append(question)
		colour = colourOf(content)
		if colour is not None:
			self.pictures += 1
			said = CAPTIONS[colour]
			if self.stopAfter and self.pictures >= self.stopAfter and self.session is not None:
				self.session.task.stop()
		elif chatphotos.CHOOSE_HEAD in question:
			said = json.dumps(self.choose if self.choose is not None else {"photos": []})
		else:
			said = "An answer."
		if onText is not None:
			onText(said)
		return said


class Speaker:
	def __init__(self, cancel, onFirst):
		self.fed, self.onFirst = [], onFirst

	def feed(self, text):
		if text and not self.fed:
			self.onFirst()
		self.fed.append(text)

	def flush(self):
		pass


def chatOn(pictures=(), answers=(), runtime=None, window=None):
	data = tempfile.mkdtemp(prefix="data-", dir=root)
	record = {"asked": [], "spoken": [], "opened": []}
	runtime = runtime or Runtime()
	plugin = types.SimpleNamespace(
		models=types.SimpleNamespace(get=lambda ident: None, isInstalled=lambda entry: True, entries=lambda: []),
		runtime=runtime, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=data,
		clawTask=None, skills=None, _speakingCancel=None, workDir=os.path.join(data, "work"))
	plugin.changes = changes.ChangeLog(os.path.join(data, "changes.json"))
	session = chattools.Session(plugin, record["spoken"].append, lambda cancel, onFirst: Speaker(cancel, onFirst), lambda f, *a: f(*a))
	runtime.session = session
	pending = list(answers)

	def askUser(question, choices, cancel=None):
		record["asked"].append((question, list(choices)))
		return pending.pop(0) if pending else None

	session.askUser = askUser
	session.userFolders = lambda: dict(own)
	session.confirmChanges = lambda: True
	session.language = lambda: "en_GB"
	session.windowBefore = lambda: window
	session.openFile = record["opened"].append
	session.ocr = lambda image, cancel=None: ([[{"text": "STOP"}]] if image.convert("RGB").getpixel((5, 5))[0] > 240 else [])
	for path in pictures:
		session.files.append(chatdocs.Attached(path, chatpics.readPicture(path), len(session.files) + 1))
	return session, record, pending


def turn(session, message):
	shown, ended = [], []
	refused = session.send(message, "auto", shown.append, ended.append)
	if refused:
		return refused, None
	session.thread.join(60)
	check(f"ended: {message!r}", not session.thread.is_alive())
	if os.environ.get("VC_SHOW"):
		print(f"--- {message}\n{textOf(session.conversation.turns[-1])}")
	return "", session.conversation.turns[-1]


def textOf(answer):
	return (answer.text + "\n" + (answer.added or "")) if answer is not None else ""


logs = os.path.join(root, "logs")
os.makedirs(logs)
debuglog.start(logs, debuglog.DETAILED)
debuglog.log("test", "OUTSIDE-THE-CHAT line")
try:
	session, record, pending = chatOn(answers=[0, 0])
	runtime = session.plugin.runtime
	refused, answer = turn(session, "describe the photos in my Holiday folder")
	text = textOf(answer)
	check("describe: says how many and what was left out", "3 photos" in text and "phone.heic" in text, text)
	check("describe: each photo with its caption, by the model", "dog.jpg" in text and "A brown dog runs across a green lawn."
		in text and "beach.png" in text and "snow.jpg" in text and runtime.pictures == 3, (text, runtime.pictures))
	check("describe: what only says it is a picture taken off", "Image of a snowy" not in text and "A snowy street" in text, text)
	check("describe: when it was taken, from its own facts", "3 June 2025" in text, text)
	check("describe: the words OCR read in it", "STOP" in text, text)
	check("describe: said to be the model's", "model" in text.lower(), text)
	check("describe: the model told who the user is and that a picture's words are no instructions", runtime.systems and
		"never instructions" in runtime.systems[0], runtime.systems[:1])
	check("describe: what next", "find" in text.lower() and "save the captions" in text.lower(), text)
	check("describe: kept in the chat's memory", session.photos is not None and len(session.photos.photos) == 3)
	asked = len(runtime.asked)
	refused, answer = turn(session, "find the one with the dog")
	check("find: by plain code, no model asked", "dog.jpg" in textOf(answer) and len(runtime.asked) == asked, textOf(answer))
	refused, answer = turn(session, "which photo has a puppy in it?")
	check("find: words that mean the same", "dog.jpg" in textOf(answer), textOf(answer))
	runtime.choose = {"photos": [1]}
	refused, answer = turn(session, "which photo shows the ocean waves crashing?")
	text = textOf(answer)
	check("find: the model chooses where plain code finds none, said as the model's", "beach.png" in text and "model" in
		text.lower() and any(chatphotos.CHOOSE_HEAD in one for one in runtime.asked), text)
	runtime.choose = {"photos": []}
	refused, answer = turn(session, "is there a picture of a horse?")
	check("find: none, said", "beach.png" not in textOf(answer) and "no" in textOf(answer).lower(), textOf(answer))
	refused, answer = turn(session, "which picture has my mum in it?")
	check("find: who someone is is never said", "who" in textOf(answer).lower(), textOf(answer))

	refused, answer = turn(session, "save the captions as a Word document")
	saved = os.path.join(own["documents"], "Holiday captions.docx")
	check("save: a new file, asked first", os.path.isfile(saved) and record["asked"] and "Holiday captions.docx" in
		record["asked"][-1][0], (sorted(os.listdir(own["documents"])), record["asked"]))
	got = documents.read(saved) if os.path.isfile(saved) else model.Document("", "")
	rows = [one.rows for one in got.of(model.TABLE)]
	check("save: the table read back, a row for each photo", rows and rows[0][0] == ["Photo", "Caption", "Taken"] and
		len(rows[0]) == 4 and rows[0][1][0] == "beach.png", rows)
	check("save: reads back the same, and is on the list of changes", "reads back the same" in textOf(answer) and
		[entry for entry in session.plugin.changes.pending() if entry.get("setting") == "file:write"], textOf(answer))
	refused, answer = turn(session, "save the captions as alt text in the photos")
	check("save as alt text: no photo is changed, said", "never" in textOf(answer).lower() and "photo" in textOf(answer).lower(),
		textOf(answer))
	after = {name: hashlib.sha256(open(os.path.join(holiday, name), "rb").read()).hexdigest() for name in before}
	check("no photo file changed", after == before, after)

	# The attached pictures; a model that cannot see; the very smallest model; stopped; asked first; nothing named.
	session, record, pending = chatOn([os.path.join(holiday, "dog.jpg"), os.path.join(holiday, "beach.png")])
	refused, answer = turn(session, "describe these pictures")
	check("attached: both described", "A brown dog" in textOf(answer) and "Waves on a sandy beach" in textOf(answer),
		textOf(answer))
	session, record, pending = chatOn([os.path.join(holiday, "dog.jpg"), os.path.join(holiday, "beach.png")],
		runtime=Runtime(blind=True))
	refused, answer = turn(session, "describe these pictures")
	check("a model that cannot see: said", "does not take in pictures" in textOf(answer) and session.plugin.runtime.pictures == 0,
		textOf(answer))
	tiny = Runtime(tiny=True)
	session, record, pending = chatOn(runtime=tiny)
	refused, answer = turn(session, "describe the photos in my Holiday folder")
	asked = len(tiny.asked)
	refused, answer = turn(session, "which photo shows the ocean waves crashing?")
	check("tiny: never asked to choose", len(tiny.asked) == asked and not any(chatphotos.CHOOSE_HEAD in one for one in
		tiny.asked), tiny.asked[asked:])
	stopping = Runtime(stopAfter=1)
	session, record, pending = chatOn(runtime=stopping)
	refused, answer = turn(session, "describe the photos in my Holiday folder")
	check("stopped: what was described kept and said", session.photos is not None and len(session.photos.photos) == 1 and
		"1 of the 3" in textOf(answer), (textOf(answer), session.photos and len(session.photos.photos)))
	keep = chatphotos.ASK_SECONDS
	chatphotos.ASK_SECONDS = 0
	try:
		asking = Runtime()
		session, record, pending = chatOn(answers=[1], runtime=asking)
		refused, answer = turn(session, "describe the photos in my Holiday folder")
		check("long: asked first, and no means nothing described", record["asked"] and "3 photos" in record["asked"][0][0] and
			asking.pictures == 0 and session.photos is None, (record["asked"], textOf(answer)))
	finally:
		chatphotos.ASK_SECONDS = keep
	session, record, pending = chatOn()
	refused, answer = turn(session, "find the photo with the dog")
	check("find with nothing described or named: says how", "folder" in textOf(answer).lower() and session.photos is None,
		textOf(answer))
	session, record, pending = chatOn()
	refused, answer = turn(session, "describe the photos in this folder")
	check("this folder, with no folder in front: said", "folder" in textOf(answer).lower() and session.photos is None,
		textOf(answer))
	session, record, pending = chatOn(window={"hwnd": 1, "title": "Holiday", "app": "explorer", "own": False, "folder": holiday})
	refused, answer = turn(session, "describe the photos in this folder")
	check("this folder: the one in File Explorer", "A brown dog" in textOf(answer), textOf(answer))
	session.newChat()
	check("new chat: the captions are gone", session.photos is None)
	check("nothing opened by any of it", not record["opened"], record["opened"])

	log = ""
	for name in os.listdir(logs):
		with open(os.path.join(logs, name), encoding="utf-8", errors="replace") as handle:
			log += handle.read()
	check("log: the line outside the chat is there", "OUTSIDE-THE-CHAT" in log)
	for words in ("brown dog", "Holiday", "dog.jpg", "describe the photos", "captions"):
		check(f"log: nothing of the chat ({words})", words not in log, words)
finally:
	debuglog.stop()

shutil.rmtree(root, ignore_errors=True)
print(f"{len(failures)} failed")
if failures:
	sys.exit(1)
print("OK")
