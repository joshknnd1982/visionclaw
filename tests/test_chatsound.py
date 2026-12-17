# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Recordings transcribed in the VisionClaw chat (Group 8b, idea 9 of docs/PLAN-chatbot.md; claw/chatsound.py,
transcriber.py and the turns in chatmore.py), written before the code, from what the plan and the owner asked on
2026-12-17:
- a sound file (or the sound of a video) attached to the chat is transcribed by the speech model VisionClaw already has
  (Qwen3-ASR), a piece of about a minute at a time, cut where it is quiet, on the processor, and attached as a transcript
  with the time of each part; what is said is that it is a transcript and may be wrong;
- a sound file that is not a plain WAVE file of 16 kHz is turned into one by the FFmpeg VisionClaw keeps, only where it is on
  the computer already; without it, or without a speech model, a sentence says what is needed and the words that get it,
  and nothing is downloaded;
- what the user's own message asks is read by plain code (chatsound.wish): transcribe a recording named or attached, save
  the transcript as a new file (Phase 7a's kinds), or ask about "the transcript" as Phase 2b's reader reads a file;
- Escape keeps the part transcribed and says so; the sound made for the speech model is in a folder of the work folder of
  its own and is deleted however it ends; nothing of it reaches VisionClaw's log.
Stand-ins for the speech engine, FFmpeg, the model and the user; nothing goes online; no program opens.

	python tests/test_chatsound.py
"""
import array
import base64
import builtins
import contextlib
import io
import json
import math
import os
import shutil
import sys
import tempfile
import types
import wave

import harness  # noqa: F401

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

from visionClaw import chattools, transcriber  # noqa: E402
from visionClaw.claw import busy, changes, chatdo, chatdocs, chatsound, debuglog  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw.documents import model  # noqa: E402

failures = []


def check(name, condition, detail=""):
	if not condition:
		failures.append(name)
		print(f"FAIL {name}: {detail}")


HERE = os.path.dirname(os.path.abspath(__file__))
root = tempfile.mkdtemp(prefix="vc-chatsound-")


class Named:
	def __init__(self, name, number):
		self.name, self.path, self.number = name, os.path.join("C:\\x", name), number
		kind = "recording" if chatsound.isSound(name) else os.path.splitext(name)[1][1:]
		self.doc = model.Document(self.path, kind, os.path.splitext(name)[0])
		self.pieces = []


def namedFiles(names):
	return [Named(name, at + 1) for at, name in enumerate(names)]


# --- What the words ask (the sets, written before the code) ---

# The held-out set (chat-sound-held.json) is measured by tests/eval_chatsound.py, and no rule is made from its misses.
for setName in ("chat-sound",):
	with open(os.path.join(HERE, "eval", setName + ".json"), encoding="utf-8") as handle:
		items = json.load(handle)["items"]
	for case in items:
		files = namedFiles(case["files"])
		found = chatsound.wish(case["message"], files)
		way = chatdo.route(case["message"], files, None)
		expect = case["expect"]
		label = f"{setName}: {case['message']!r}"
		if expect is None:
			check(label + ": left alone", found is None and way.kind != chatdo.SOUND, found and chatsound.described(found))
			continue
		got = chatsound.described(found) if found else None
		check(label + ": taken", found is not None and way.kind == chatdo.SOUND, (got, way.kind))
		if found is None:
			continue
		check(label + ": kind", got["kind"] == expect["kind"], got)
		if "file" in expect:
			check(label + ": the recording", got.get("file") == expect["file"], got)
		if expect.get("ending"):
			check(label + ": the kind of file", got.get("ending") == expect["ending"], got)
		if expect["kind"] == chatsound.ASK:
			item = next((one for one in files if chatsound.isSound(one.name)), None)
			check(label + ": what the rest asks", chatsound.thenKind(found, item) == expect["then"],
				(chatsound.thenKind(found, item), found.rest))


def _olderMessages():
	found = []
	folder = os.path.join(HERE, "eval")
	for name in sorted(os.listdir(folder)):
		if not name.startswith("chat-") or name.startswith("chat-sound") or not name.endswith(".json"):
			continue
		with open(os.path.join(folder, name), encoding="utf-8") as handle:
			data = json.load(handle)
		items = [*data.get("items", []), *data.get("save", []), *data.get("none", [])] if isinstance(data, dict) else data
		for one in items:
			text = one if isinstance(one, str) else next((one.get(key) for key in ("message", "ask", "save") if
				isinstance(one, dict) and isinstance(one.get(key), str)), None)
			if text:
				found.append((name, text, (one.get("files") or one.get("attached") or []) if isinstance(one, dict) else []))
	return found


older = _olderMessages()
check("older chat sets: read", len(older) > 1000, len(older))
for setName, text, attached in older:
	# A message of the older sets is never idea 9's, with what they attached, and with a recording attached beside it.
	for files in (namedFiles(attached or ["report.docx"]), namedFiles(list(attached) + ["meeting.mp3"])):
		got = chatsound.wish(text, files)
		check(f"older chat sets: not idea 9: {setName}: {text!r} with {[one.name for one in files]}", got is None,
			got and chatsound.described(got))

check("a how-question is no transcription", chatsound.wish("how do I transcribe meeting.mp3?", []) is None)
check("a document is no recording", chatsound.wish("transcribe report.docx", []) is None)
found = chatsound.wish("transcribe meeting.mp3", [])
check("a recording named, not attached: its name", found is not None and found.name == "meeting.mp3" and found.item is None,
	found and chatsound.described(found))
found = chatsound.wish("save the transcript as a Word document called board notes in my Documents folder",
	namedFiles(["meeting.mp3"]))
check("save: the kind, the name and the folder read as Phase 7a reads them", found is not None and found.save is not None
	and found.save.ending == ".docx" and found.save.name.lower() == "board notes" and found.save.folder == "documents",
	found and found.save)
found = chatsound.wish("what does the transcript say about the shed?", namedFiles(["meeting.mp3"]))
check("ask: the transcript named as the document", found is not None and "the document" in found.rest and "transcript" not in
	found.rest, found and found.rest)

# --- Kinds of file ---

for name in ("a.wav", "b.MP3", "c.m4a", "d.ogg", "e.opus", "f.flac", "g.wma", "h.aac", "i.mp4", "j.mkv", "k.webm", "l.mov"):
	check(f"a recording: {name}", chatsound.isSound(name))
for name in ("a.docx", "b.pdf", "c.jpg", "d.txt", "e.zip", "noending"):
	check(f"no recording: {name}", not chatsound.isSound(name))
check("a video: said as one", chatsound.isVideo("call.mp4") and not chatsound.isVideo("call.mp3"))
check("a recording is attachable in the Attach dialog", all(("*" + ending) in chatsound.wildcardPart() for ending in
	(".wav", ".mp3", ".m4a", ".mp4")), chatsound.wildcardPart())

# --- Sound read by plain code ---

RATE = 16000


def tone(seconds, rate=RATE, loud=6000, freq=220):
	return array.array("h", (int(loud * math.sin(2 * math.pi * freq * at / rate)) for at in range(int(seconds * rate))))


def quiet(seconds, rate=RATE):
	return array.array("h", [0] * int(seconds * rate))


def wavFile(path, samples, rate=RATE, channels=1, width=2):
	with wave.open(path, "wb") as out:
		out.setnchannels(channels)
		out.setsampwidth(width)
		out.setframerate(rate)
		out.writeframes(samples.tobytes() if hasattr(samples, "tobytes") else samples)
	return path


plain = wavFile(os.path.join(root, "plain.wav"), tone(3))
pcm, seconds = chatsound.readWav(plain)
check("a WAVE file of 16 kHz is read as it is", len(pcm) == 3 * RATE * 2 and abs(seconds - 3) < 0.01, (len(pcm), seconds))
# 22,050 a second, as Windows' own voices write, and two channels at 44,100: turned into 16 kHz and one channel.
other = wavFile(os.path.join(root, "voice.wav"), tone(2, 22050), rate=22050)
pcm, seconds = chatsound.readWav(other)
check("a WAVE file of 22,050 a second made 16 kHz", abs(len(pcm) / 2 - 2 * RATE) <= 2 and abs(seconds - 2) < 0.01, len(pcm))
both = array.array("h")
for value in tone(1, 44100):
	both.extend((value, value))
stereo = wavFile(os.path.join(root, "stereo.wav"), both, rate=44100, channels=2)
pcm, seconds = chatsound.readWav(stereo)
check("two channels made one", abs(len(pcm) / 2 - RATE) <= 2 and abs(seconds - 1) < 0.01, len(pcm))
samples = array.array("h")
samples.frombytes(pcm)
check("the sound kept, not silenced", max(abs(value) for value in samples) > 3000, max(abs(value) for value in samples))
eight = wavFile(os.path.join(root, "eight.wav"), bytes(128 + int(100 * math.sin(at / 5)) for at in range(8000)), rate=8000,
	width=1)
pcm, seconds = chatsound.readWav(eight)
check("8 bits at 8,000 a second made 16 bits at 16 kHz", abs(len(pcm) / 2 - RATE) <= 2, len(pcm))
broken = os.path.join(root, "broken.wav")
with open(broken, "wb") as handle:
	handle.write(b"RIFF\x00\x00\x00\x00WAVEnot really")
try:
	chatsound.readWav(broken)
	check("a broken WAVE file refused", False)
except chatsound.NeedsFfmpeg:
	check("a broken WAVE file is no plain WAVE file: FFmpeg would read it", True)
except chatsound.SoundError:
	check("a broken WAVE file refused", True)

# --- Cut where it is quiet ---

speech = array.array("h")
speech.extend(tone(50))
speech.extend(quiet(1))
speech.extend(tone(30))
speech.extend(quiet(0.5))
speech.extend(tone(20))
pieces = chatsound.pieces(speech.tobytes())
check("pieces: at most a minute each", all(end - start <= chatsound.PIECE_SECONDS + 0.01 for start, end, _data, _silent
	in pieces), [(start, end) for start, end, _d, _s in pieces])
check("pieces: cut where it is quiet", pieces and 50 <= pieces[0][1] <= 51, [(start, end) for start, end, _d, _s in pieces])
check("pieces: every second kept", abs(sum(len(data) for _s, _e, data, _q in pieces) - len(speech) * 2) == 0)
check("pieces: none silent", not any(silent for *_rest, silent in pieces))
pieces = chatsound.pieces((quiet(5).tobytes()))
check("pieces: silence said to be silent", pieces and all(silent for *_rest, silent in pieces), pieces)
check("time: minutes", chatsound.timeText(65) == "1:05" and chatsound.timeText(0) == "0:00")
check("time: hours", chatsound.timeText(3725) == "1:02:05")
check("length: words", chatsound.lengthText(750) == "12 minutes 30 seconds" and chatsound.lengthText(61) ==
	"1 minute 1 second" and chatsound.lengthText(3600) == "1 hour", (chatsound.lengthText(750), chatsound.lengthText(3600)))

# --- The transcript as a document ---

heard = [(0.0, 50.5, "Good evening, and welcome to the April meeting."), (50.5, 81.0, ""),
	(81.0, 120.0, "The shed door is broken again, and Tom will repair it on Saturday.")]
doc = chatsound.build(os.path.join(root, "meeting.mp3"), heard, 120.0, "Qwen3-ASR 0.6B")
check("transcript: a document of its own kind", doc.kind == chatsound.KIND and doc.title == "meeting", (doc.kind, doc.title))
check("transcript: a paragraph for each piece heard, none for silence", [block.text for block in doc.blocks] == [
	"Good evening, and welcome to the April meeting.", "The shed door is broken again, and Tom will repair it on Saturday."],
	[block.text for block in doc.blocks])
check("transcript: each with its time", doc.blocks[1].address.words() == "at 1:21", doc.blocks[1].address.words())
check("transcript: said to be a transcript that may be wrong", any("may be wrong" in warning for warning in doc.warnings),
	doc.warnings)
check("transcript: what made it kept", doc.info.get("speechModel") == "Qwen3-ASR 0.6B" and doc.info.get("seconds") == 120.0,
	doc.info)
item = chatdocs.Attached(os.path.join(root, "meeting.mp3"), doc, 1)
said = chatsound.attachedText(item)
check("attached: says it is a transcript, how long, by which model, and that it may be wrong", "meeting.mp3" in said and
	"2 minutes" in said and "Qwen3-ASR 0.6B" in said and "transcript" in said and "may be wrong" in said, said)
check("attached: its kind in words", item.kindWords() == "recording", item.kindWords())
check("passages: their places are times", any("at 1:21" in piece.address.words() for piece in item.pieces if piece.address),
	[piece.address.words() for piece in item.pieces if piece.address])
stopped = chatsound.build(os.path.join(root, "meeting.mp3"), heard[:1], 600.0, "Qwen3-ASR 0.6B", transcribed=50.5)
check("stopped: says how much was transcribed", any("first" in warning and "10 minutes" in warning for warning in
	stopped.warnings), stopped.warnings)
check("nothing heard: no blocks", not chatsound.build("x.wav", [(0, 30, "")], 30.0, "Qwen3-ASR 0.6B").blocks)
blocks = chatsound.saveBlocks(item)
check("save: a heading, a note that it is a transcript, and each part with its time", blocks[0].kind == model.HEADING and
	"transcript" in blocks[1].text.lower() and blocks[-1].text.startswith("1:21"), [block.text for block in blocks])

# --- The transcriber: FFmpeg and the speech engine, stood in for ---


class Store:
	def __init__(self, have=True):
		self.have = have

	def chosen(self, ident=None):
		return {"id": "qwen3-asr-0.6b", "name": "Qwen3-ASR 0.6B"} if self.have else None

	def paths(self, entry):
		return "model.gguf", "projector.gguf"


class Engine:
	made = []

	def __init__(self, engineDir, logPath=None):
		self.asked, self.stopped, self.started = [], False, None
		Engine.made.append(self)

	def ensure(self, modelPath, audioPath, args, context):
		self.started = (modelPath, audioPath, tuple(args))

	def chat(self, messages, tokens, cancel=None, raw=False):
		data = base64.b64decode(messages[-1]["content"][0]["input_audio"]["data"])
		with wave.open(io.BytesIO(data)) as heard:
			frames = heard.getnframes()
		self.asked.append(frames)
		Engine.onChat(len(self.asked))
		return f"language English<asr_text>Part {len(self.asked)} of the talk, {frames // RATE} seconds."

	def stop(self):
		self.stopped = True

	@staticmethod
	def onChat(count):
		pass


ran = []


def ffmpegRunner(program, arguments, stop, seconds):
	ran.append((program, list(arguments)))
	out = arguments[-1]
	wavFile(out, tone(70))
	return 0, ""


work = os.path.join(root, "work")
os.makedirs(work)
ffmpegDir = os.path.join(root, "ffmpeg")
os.makedirs(ffmpegDir)
open(os.path.join(ffmpegDir, "ffmpeg.exe"), "wb").close()
cancel = types.SimpleNamespace(is_set=lambda: False)


def hearer(store=None, ffmpeg=ffmpegDir, runner=ffmpegRunner):
	return transcriber.Hearer(lambda: os.path.join(root, "engine"), store or Store(), lambda: "", lambda: ffmpeg,
		lambda: work, runner=runner, engine=Engine)


long = wavFile(os.path.join(root, "talk.wav"), array.array("h", list(tone(55)) + list(quiet(1)) + list(tone(40))))
Engine.made = []
doc, problem = hearer().transcribe(long, cancel)
check("transcribe: a WAVE file of 16 kHz without FFmpeg", not problem and doc is not None and not ran, (problem, ran))
check("transcribe: one engine, on the processor, stopped", len(Engine.made) == 1 and Engine.made[0].stopped and
	"none" in Engine.made[0].started[2], [(engine.started, engine.stopped) for engine in Engine.made])
check("transcribe: two pieces, cut where it is quiet", len(Engine.made[0].asked) == 2 and Engine.made[0].asked[0] // RATE in
	(55, 56), Engine.made[0].asked)
check("transcribe: the words of each piece, without the model's marks", doc is not None and doc.blocks and
	doc.blocks[0].text.startswith("Part 1 of the talk"), doc and [block.text for block in doc.blocks])
mp3 = os.path.join(root, "meeting.mp3")
open(mp3, "wb").close()
doc, problem = hearer().transcribe(mp3, cancel)
check("transcribe: an MP3 through FFmpeg", not problem and doc is not None and ran and ran[-1][0].endswith("ffmpeg.exe"),
	(problem, ran))
arguments = ran[-1][1] if ran else []
check("ffmpeg: one channel at 16 kHz, 16 bits, no picture", all(part in arguments for part in ("-vn", "-ac", "1", "-ar",
	"16000", "pcm_s16le")) and mp3 in arguments, arguments)
check("ffmpeg: its output in a folder of the work folder of its own", arguments and os.path.dirname(arguments[-1]).startswith(
	os.path.join(work, transcriber.PREFIX)), arguments and arguments[-1])
check("ffmpeg: that folder deleted after", not [name for name in os.listdir(work) if name.startswith(transcriber.PREFIX)],
	os.listdir(work))
doc, problem = hearer(ffmpeg="").transcribe(mp3, cancel)
check("no FFmpeg: said, with the words that get it, nothing downloaded", doc is None and "get FFmpeg for video" in problem,
	problem)
doc, problem = hearer(store=Store(have=False)).transcribe(long, cancel)
check("no speech model: said, with the words that get it", doc is None and "get the speech model" in problem, problem)
state = {"stop": False}
stopAfterOne = types.SimpleNamespace(is_set=lambda: state["stop"])
Engine.onChat = staticmethod(lambda count: state.update(stop=True))
Engine.made = []
doc, problem = hearer().transcribe(long, stopAfterOne)
Engine.onChat = staticmethod(lambda count: None)
check("stopped: the part transcribed kept and said", doc is not None and problem == transcriber.STOPPED and len(doc.blocks) == 1
	and any("first" in warning for warning in doc.warnings), (problem, doc and doc.warnings))
check("stopped: the engine stopped", Engine.made and Engine.made[-1].stopped)


def failingRunner(program, arguments, stop, seconds):
	return 1, "it did not run to its end"


doc, problem = hearer(runner=failingRunner).transcribe(mp3, cancel)
check("FFmpeg failed: said", doc is None and problem and "FFmpeg" in problem, problem)
check("FFmpeg failed: nothing left in the work folder", not [name for name in os.listdir(work) if
	name.startswith(transcriber.PREFIX)], os.listdir(work))
transcriber.clean(work)
os.makedirs(os.path.join(work, transcriber.PREFIX + "left"))
transcriber.clean(work)
check("start-up: what a closed NVDA left is swept", not os.path.exists(os.path.join(work, transcriber.PREFIX + "left")))

# --- Whole turns ---

SEES = [{"kind": "model", "name": "a.gguf"}, {"kind": "mmproj", "name": "p.gguf"}]


class Runtime:
	def __init__(self):
		self.asked = []

	@contextlib.contextmanager
	def chatting(self, entry):
		yield

	@contextlib.contextmanager
	def noting(self, speeds):
		yield

	def entry(self, role):
		return {"id": "qwen9", "role": "vision", "name": "Qwen3.5 9B", "quant": "Q4_K_M", "file": "a.gguf", "thinking": False,
			"files": SEES}

	def contextCeiling(self, role):
		return None

	def gemmaThinking(self):
		return "follow"

	def inChat(self):
		return False

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		question = "\n".join(str(part.get("content")) for part in messages)
		self.asked.append(question)
		said = "Tom will repair the shed door on Saturday."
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


class StandInHearer:
	def __init__(self):
		self.heard = []

	def transcribe(self, path, cancel, progress=None):
		self.heard.append(path)
		if progress is not None:
			progress("transcribing, minute 1 of 2")
		return chatsound.build(path, heard, 120.0, "Qwen3-ASR 0.6B"), ""


def chatOn(own):
	data = tempfile.mkdtemp(prefix="data-", dir=root)
	record = {"spoken": []}
	plugin = types.SimpleNamespace(
		models=types.SimpleNamespace(get=lambda ident: None, isInstalled=lambda entry: True, entries=lambda: []),
		runtime=Runtime(), board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=data, clawTask=None,
		skills=None, _speakingCancel=None, workDir=os.path.join(data, "work"))
	plugin.changes = changes.ChangeLog(os.path.join(data, "changes.json"))
	session = chattools.Session(plugin, record["spoken"].append, lambda cancel, onFirst: Speaker(cancel, onFirst),
		lambda f, *a: f(*a))
	session.hearer = StandInHearer()
	session.userFolders = lambda: dict(own)
	session.windowBefore = lambda: None
	session._ask = lambda question, choices, task: record.setdefault("asked", []).append(question) or 0

	def find(name, cancel=None):
		hits = []
		for key, folder in own.items():
			for entry in os.listdir(folder):
				if entry.lower() == str(name).lower() or os.path.splitext(entry)[0].lower() == str(name).lower():
					hits.append((entry, folder, "", os.path.join(folder, entry)))
		return hits

	session.findFile = find
	return session, record


def turn(session, message):
	shown, ended = [], []
	refused = session.send(message, "auto", shown.append, ended.append)
	if refused:
		return refused, None
	session.thread.join(60)
	check(f"ended: {message!r}", not session.thread.is_alive())
	return "", session.conversation.turns[-1]


def attachTurn(session, paths):
	done = []
	session.attach(paths, done.append)
	session.thread.join(60)
	return session.conversation.turns[-1] if session.conversation.turns else None


def textOf(answer):
	return (answer.text + "\n" + (answer.added or "")) if answer is not None else ""


logs = os.path.join(root, "logs")
os.makedirs(logs)
debuglog.start(logs, debuglog.DETAILED)
debuglog.log("test", "OUTSIDE-THE-CHAT line")
own = {"documents": os.path.join(root, "Documents"), "desktop": os.path.join(root, "Desktop")}
for folder in own.values():
	os.makedirs(folder)
recording = os.path.join(own["documents"], "meeting.mp3")
open(recording, "wb").close()
try:
	session, record = chatOn(own)
	answer = attachTurn(session, [recording])
	text = textOf(answer)
	check("attach: transcribed by the speech model", session.hearer.heard == [recording], session.hearer.heard)
	check("attach: attached as a transcript", len(session.files) == 1 and session.files[0].doc.kind == chatsound.KIND,
		[item.doc.kind for item in session.files])
	check("attach: said what it is", "meeting.mp3" in text and "transcript" in text and "may be wrong" in text, text)
	refused, answer = turn(session, "read the transcript")
	text = textOf(answer)
	check("read the transcript: word for word, with its times", "Good evening, and welcome to the April meeting." in text and
		"1:21" in text, text)
	check("read the transcript: no model asked", not session.plugin.runtime.asked, session.plugin.runtime.asked)
	refused, answer = turn(session, "what does the transcript say about the shed?")
	text = textOf(answer)
	check("question: the model given the transcript's passages", session.plugin.runtime.asked and "shed door" in
		session.plugin.runtime.asked[-1], session.plugin.runtime.asked[-1:])
	check("question: answered with its time", "Tom" in text and "1:21" in text, text)
	refused, answer = turn(session, "save the transcript as a text file")
	text = textOf(answer)
	saved = [name for name in os.listdir(own["documents"]) if name.endswith(".txt")]
	check("save: a new text file in Documents", len(saved) == 1, os.listdir(own["documents"]))
	if saved:
		written = open(os.path.join(own["documents"], saved[0]), encoding="utf-8-sig").read()
		check("save: the transcript with its times and the note", "Good evening" in written and "1:21" in written and
			"transcript" in written.lower(), written)
	check("save: asked first", any("transcript" in question.lower() for question in record.get("asked", [])),
		record.get("asked"))
	check("save: said", "Saved" in text or "saved" in text, text)
	check("save: on the list of changes", any(entry.get("setting") == "file:write" for entry in session.plugin.changes.pending()),
		session.plugin.changes.pending())
	refused, answer = turn(session, "transcribe it")
	text = textOf(answer)
	check("transcribe it, attached already: read, not transcribed again", session.hearer.heard == [recording] and
		"Good evening" in text, (session.hearer.heard, text))

	# A recording named, not attached: found in the user's own folders and transcribed.
	session, record = chatOn(own)
	refused, answer = turn(session, "transcribe meeting.mp3")
	text = textOf(answer)
	check("named: found and transcribed", session.hearer.heard == [recording] and session.files, (session.hearer.heard, text))
	check("named: said", "transcript" in text, text)
	session, record = chatOn(own)
	refused, answer = turn(session, "transcribe holiday.mp3")
	text = textOf(answer)
	check("named, not there: said, nothing transcribed", not session.hearer.heard and "holiday.mp3" in text, text)
	refused, answer = turn(session, "save the transcript")
	check("save with no recording attached: said", "recording" in textOf(answer).lower() and not [name for name in
		os.listdir(own["documents"]) if name.endswith(".docx")], textOf(answer))
	refused, answer = turn(session, "transcribe a recording for me")
	check("no recording named or attached: says how to attach one", "Control+O" in textOf(answer), textOf(answer))

	# The transcriber's problem is said, and nothing is attached.
	session, record = chatOn(own)
	session.hearer = types.SimpleNamespace(transcribe=lambda path, cancel, progress=None: (None, transcriber.NO_SPEECH_MODEL))
	answer = attachTurn(session, [recording])
	check("no speech model: said, nothing attached", "get the speech model" in textOf(answer) and not session.files,
		textOf(answer))
	session.hearer = None
	answer = attachTurn(session, [recording])
	check("no transcriber: said, nothing attached", not session.files and textOf(answer), textOf(answer))
finally:
	debuglog.log("test", "AFTER-THE-CHAT line")
	text = open(debuglog.path(), encoding="utf-8").read()
	debuglog.stop()
	check("log: written outside the chat", "OUTSIDE-THE-CHAT" in text and "AFTER-THE-CHAT" in text)
	for word in ("meeting.mp3", "Good evening", "shed door", "Tom will", "transcript"):
		check(f"log: nothing of the chat: {word}", word.lower() not in text.lower(), word)
	shutil.rmtree(root, ignore_errors=True)

print(f"{len(failures)} failed" if failures else "OK")
sys.exit(1 if failures else 0)
