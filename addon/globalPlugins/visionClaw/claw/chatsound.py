# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - recordings in the VisionClaw chat (Group 8b, idea 9 of docs/PLAN-chatbot.md), as plain logic. A sound file, or
# the sound of a video, attached to the chat is transcribed by the speech model VisionClaw already has (Qwen3-ASR, the model
# of asking by voice; claw/voice.py), a piece of about a minute at a time, cut where it is quiet (pieces), on the processor
# (transcriber.py); the transcript is a document of the chat's own model, each part with the time it begins at (build), and
# is attached like a file, so that every question, summary, part read aloud and "where does it mention" of Phase 2b works on
# it. What is said of it is always that it is a transcript and may be wrong.
#
# Here: which files are recordings; a WAVE file read into what the speech model takes (16 kHz, one channel, 16 bits) by
# plain code, where it is one of those already or FFmpeg is not here (readWav); the pieces; times in words; the document;
# the blocks of the transcript saved as a new file with Phase 7a's writer (saveBlocks); and what the user's own message asks
# (wish): transcribe a recording named or attached, save the transcript, or ask about "the transcript" as Phase 2b's reader
# reads a file. Only the user's own message is read. No NVDA imports.

import array
import math
import os
import re
import wave

from . import voice
from .documents import model

# The sound files and the videos whose sound is transcribed: what FFmpeg reads; a WAVE file of PCM is read without it.
SOUND_KINDS = (".wav", ".mp3", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".flac", ".wma", ".aif", ".aiff", ".amr", ".weba")
VIDEO_KINDS = (".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi", ".wmv", ".3gp")
KINDS = SOUND_KINDS + VIDEO_KINDS
# The document a transcript is.
KIND = "recording"
# What the speech model takes, from claw/voice.py.
RATE = voice.RATE
SAMPLE_BYTES = voice.SAMPLE_BYTES
# A piece is at most this long, cut at a pause after LEAST_SECONDS of it. Measured with Qwen3-ASR
# 0.6B on the owner's computer on 2026-12-17, on the processor: a piece of a minute was written down word for word, about 8
# times faster than it plays; one of three minutes too, but each second took longer; one cut every 30 seconds broke
# sentences.
PIECE_SECONDS = 60.0
LEAST_SECONDS = 40.0
# A recording, or what is left of one, no longer than this is one piece: a minute and a few seconds is not cut in two.
LAST_SECONDS = 75.0
# A tenth of a second is a pause where it is this much quieter than the middle of the speech around it; of the pauses, the
# longest is cut at, in its middle: a sentence's end, not a comma's (found with Windows' own voices on 2026-12-17, where the
# quietest tenth was a comma's pause and the speech model then began a sentence there).
PAUSE_SHARE = 0.15
# A piece whose loudest second is below this is silence and is not given to the model.
SILENT = 200.0
# At most this much of a recording is transcribed: four hours; past it, that is said.
MAX_SECONDS = 4 * 3600


def _ending(path):
	return os.path.splitext(str(path or ""))[1].lower()


def isSound(path):
	"""Whether a file is a recording: a sound file, or a video whose sound is transcribed."""
	return _ending(path) in KINDS


def isVideo(path):
	return _ending(path) in VIDEO_KINDS


def wildcardPart():
	"""The recordings' kinds for the Attach dialog's list of kinds."""
	return ";".join("*" + ending for ending in KINDS)


class SoundError(Exception):
	"""A recording that cannot be read; its message is the sentence for the user."""


class NeedsFfmpeg(SoundError):
	"""A file plain code does not read: FFmpeg turns it into a WAVE file first."""


# --- A WAVE file read by plain code ---

def wavInfo(path):
	"""(channels, bytes a sample, samples a second, frames) of a WAVE file of PCM; raises NeedsFfmpeg where it is no such
	file (compressed, or broken)."""
	try:
		with wave.open(path, "rb") as heard:
			return heard.getnchannels(), heard.getsampwidth(), heard.getframerate(), heard.getnframes()
	except (wave.Error, EOFError) as e:
		raise NeedsFfmpeg(str(e)) from e
	except OSError as e:
		raise SoundError(f"{os.path.basename(path)} could not be read: {e.strerror or e}") from e


def isPlain(path):
	"""Whether a file is already what the speech model takes: a WAVE file of 16 kHz, one channel, 16 bits."""
	try:
		channels, width, rate, _frames = wavInfo(path)
	except SoundError:
		return False
	return (channels, width, rate) == (1, SAMPLE_BYTES, RATE)


def _samples(frames, width):
	"""The samples of a WAVE file's frames as numbers of 16 bits."""
	if width == 2:
		samples = array.array("h")
		samples.frombytes(frames[:len(frames) - len(frames) % 2])
		return samples
	if width == 1:
		return array.array("h", ((value - 128) << 8 for value in frames))
	if width == 3:
		return array.array("h", (int.from_bytes(frames[at + 1:at + 3], "little", signed=True) for at in range(0, len(frames)
			- 2, 3)))
	if width == 4:
		wide = array.array("i")
		wide.frombytes(frames[:len(frames) - len(frames) % 4])
		return array.array("h", (value >> 16 for value in wide))
	raise SoundError(f"VisionClaw does not read sound of {width * 8} bits.")


def toPlain(frames, width, channels, rate):
	"""Frames of a WAVE file of PCM as what the speech model takes: 16 kHz, one channel, 16 bits. Plain Python: the channels
	put together, then a sample taken between the two nearest for each sixteen-thousandth of a second."""
	samples = _samples(frames, width)
	if channels > 1:
		parts = [samples[channel::channels] for channel in range(channels)]
		size = min(len(part) for part in parts)
		samples = array.array("h", (sum(values) // channels for values in zip(*(part[:size] for part in parts))))
	if rate != RATE and samples:
		step = rate / RATE
		count = int(len(samples) / step)
		last = len(samples) - 1
		made = array.array("h", bytes(2 * count))
		for at in range(count):
			where = at * step
			low = int(where)
			high = low + 1 if low < last else last
			made[at] = int(samples[low] + (samples[high] - samples[low]) * (where - low))
		samples = made
	return samples.tobytes()


def readWav(path, limit=MAX_SECONDS):
	"""A WAVE file of PCM as what the speech model takes: (its sound, how long it is in seconds). At most limit seconds of it
	are read. Raises NeedsFfmpeg for a file plain code does not read, SoundError for one that cannot be read."""
	channels, width, rate, frames = wavInfo(path)
	if not rate or not channels:
		raise NeedsFfmpeg("no sound")
	seconds = frames / rate
	wanted = min(frames, int(limit * rate))
	try:
		with wave.open(path, "rb") as heard:
			data = heard.readframes(wanted)
	except (wave.Error, EOFError) as e:
		raise NeedsFfmpeg(str(e)) from e
	if (channels, width, rate) == (1, SAMPLE_BYTES, RATE):
		return data, seconds
	return toPlain(data, width, channels, rate), seconds


# --- Pieces, cut where it is quiet ---

_CHUNK = int(RATE * 0.1) * SAMPLE_BYTES


def _level(chunk):
	"""How loud a tenth of a second is, from every second sample: enough to find where it is quiet."""
	usable = len(chunk) - len(chunk) % SAMPLE_BYTES
	if usable <= 0:
		return 0.0
	samples = array.array("h")
	samples.frombytes(bytes(chunk[:usable]))
	some = samples[::2]
	return math.sqrt(sum(value * value for value in some) / max(len(some), 1))


def _silent(data):
	"""Whether a piece is silence: no second of it, looked at a tenth of a second in each, is louder than SILENT."""
	second = RATE * SAMPLE_BYTES
	for at in range(0, len(data), second):
		if _level(data[at:at + _CHUNK]) >= SILENT:
			return False
	return True


def _cut(pcm, first, last):
	"""Where to cut between two places of a recording: the middle of its longest pause, the latest of the longest; where it
	has none, its quietest tenth of a second."""
	levels = [(where, _level(pcm[where:where + _CHUNK])) for where in range(first, last - _CHUNK + 1, _CHUNK)]
	if not levels:
		return last
	ordered = sorted(level for _where, level in levels)
	bar = max(SILENT, ordered[len(ordered) // 2] * PAUSE_SHARE)
	best, run = None, []
	for where, level in levels + [(None, None)]:
		if where is not None and level < bar:
			run.append(where)
			continue
		if run and (best is None or len(run) >= len(best)):
			best = run
		run = []
	if best:
		middle = best[0] + (best[-1] + _CHUNK - best[0]) // 2
		return middle - middle % SAMPLE_BYTES
	return min(levels, key=lambda pair: pair[1])[0]


def pieces(pcm, start=0.0):
	"""A recording cut into pieces for the speech model: [(the second it begins at, the second it ends at, its sound, whether it
	is silence)]. Each is at most PIECE_SECONDS long, cut in the middle of its longest pause after LEAST_SECONDS of it (_cut);
	the last is what is left, where it is at most LAST_SECONDS long. Every byte is in one piece."""
	pcm = bytes(pcm or b"")
	pcm = pcm[:len(pcm) - len(pcm) % SAMPLE_BYTES]
	perSecond = RATE * SAMPLE_BYTES
	most, least, last = int(PIECE_SECONDS * perSecond), int(LEAST_SECONDS * perSecond), int(LAST_SECONDS * perSecond)
	found, at = [], 0
	while at < len(pcm):
		if len(pcm) - at <= last:
			end = len(pcm)
		else:
			end = _cut(pcm, at + least, at + most)
		data = pcm[at:end]
		found.append((start + at / perSecond, start + end / perSecond, data, _silent(data)))
		at = end
	return found


# --- Times in words ---

def timeText(seconds):
	"""A time in a recording as a clock shows it: 1:05, 1:02:05."""
	seconds = int(max(0, seconds or 0))
	hours, rest = divmod(seconds, 3600)
	minutes, seconds = divmod(rest, 60)
	return f"{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes}:{seconds:02d}"


def _count(number, one):
	return f"{number} {one}" + ("" if number == 1 else "s")


def lengthText(seconds):
	"""How long a recording is, in words: 12 minutes 30 seconds, 1 hour."""
	seconds = int(round(max(0, seconds or 0)))
	hours, rest = divmod(seconds, 3600)
	minutes, seconds = divmod(rest, 60)
	parts = ([_count(hours, "hour")] if hours else []) + ([_count(minutes, "minute")] if minutes else []) + (
		[_count(seconds, "second")] if seconds else [])
	return " ".join(parts) or "0 seconds"


# --- The transcript as a document ---

TRANSCRIPT_NOTE = (
	"It is a transcript made by the speech model on this computer, and it may be wrong, most of all names and numbers.")


def build(path, heard, seconds, modelName, transcribed=None, cut=False, video=False):
	"""The transcript as a document of the chat's own model: a paragraph for each piece the speech model heard words in, each
	with the second it begins at (Address.time). heard: [(begins, ends, words)]; seconds: how long the recording is;
	transcribed: how far it was transcribed where that was stopped; cut: it was longer than MAX_SECONDS."""
	name = os.path.basename(str(path or ""))
	title = os.path.splitext(name)[0] or name
	warnings = [TRANSCRIPT_NOTE]
	if transcribed is not None and transcribed < (seconds or 0):
		warnings.append(
			f"Only the first {lengthText(transcribed)} of its {lengthText(seconds)} were transcribed: the transcribing was "
			"stopped.")
	elif cut:
		warnings.append(f"Only its first {lengthText(MAX_SECONDS)} were transcribed, of {lengthText(seconds)}.")
	doc = model.Document(str(path or ""), KIND, title, warnings=warnings, info={
		"seconds": seconds, "speechModel": modelName, "video": bool(video),
		"transcribed": transcribed if transcribed is not None else min(seconds or 0, MAX_SECONDS)})
	number = 0
	for begins, _ends, words in heard or ():
		words = " ".join(str(words or "").split())
		if not words:
			continue
		number += 1
		doc.add(model.Block(model.PARAGRAPH, words, address=model.Address(paragraph=number, time=begins)))
	return doc


def isTranscript(item):
	return getattr(getattr(item, "doc", None), "kind", "") == KIND


def attachedText(item, stopped=False):
	"""The sentence said when a recording is attached: how long it is, which model transcribed it, how many words, and that
	it is a transcript that may be wrong."""
	from . import chatdocs
	doc = item.doc
	seconds = doc.info.get("seconds") or 0
	what = "the sound of a video" if doc.info.get("video") else "a recording"
	words = chatdocs.wordCount(doc)
	sentence = (f"Attached {item.name}, {what} of {lengthText(seconds)}, transcribed on this computer by the speech model "
		f"{doc.info.get('speechModel') or 'VisionClaw has'}: about {words:,} word" + ("" if words == 1 else "s") + ".")
	sentence += " " + " ".join(doc.warnings)
	sentence += (" Each answer about it says where in the recording its words are, such as at "
		f"{timeText(doc.blocks[-1].address.time if doc.blocks and doc.blocks[-1].address else 0)}.")
	return sentence


def saveBlocks(item):
	"""The transcript as blocks for Phase 7a's writer: a heading, the note that it is a transcript, and each part beginning
	with its time."""
	doc = item.doc
	blocks = [model.Block(model.HEADING, f"Transcript of {item.name}", 1),
		model.Block(model.PARAGRAPH, f"Transcript of {item.name}, {lengthText(doc.info.get('seconds') or 0)}, made on this "
			f"computer by the speech model {doc.info.get('speechModel') or ''}. " + " ".join(doc.warnings[1:] + [
				"It may be wrong, most of all names and numbers."]).strip())]
	for block in doc.blocks:
		begins = block.address.time if block.address is not None else None
		blocks.append(model.Block(model.PARAGRAPH, (f"{timeText(begins)} - " if begins is not None else "") + block.text))
	return blocks


# --- Sentences ---

NOTHING_HEARD = "The speech model heard no words in {name}, so nothing was attached."
NO_RECORDING = ("No recording is attached or named. To transcribe one, attach it with Control+O, or say transcribe and the "
	"file's name, such as transcribe meeting.mp3.")
NO_RECORDING_TO_SAVE = ("No recording is attached, so there is no transcript to save. Attach a recording first; it is "
	"transcribed when it is attached.")
NOT_FOUND = "No recording called {name} was found in your Desktop, Documents, Downloads, Music or Videos folders."
SEVERAL = "More than one recording is called {name}. Which one?"
NONE_OF_THEM = "None of them"
NOT_CHOSEN = "No recording was chosen, so nothing was transcribed."
NO_TRANSCRIBER = "Recordings cannot be transcribed here, so {name} was not attached."


# --- What the user's own words ask ---

TRANSCRIBE, SAVE, ASK = "transcribe", "save", "ask"
AS_DOCUMENT = "the document"


class Wish:
	"""What a message asks of a recording. kind: TRANSCRIBE, SAVE or ASK. item: the attached recording meant, or None. name:
	a recording's name the words give that is not attached. save: what Phase 7a reads of where and as what to save it
	(chatsave.Save) for SAVE. rest: for ASK, the message with the transcript named as "the document", which Phase 2b's reader
	reads. message: the user's own words."""

	__slots__ = ("kind", "item", "name", "save", "rest", "message")

	@property
	def question(self):
		"""For a question the model answers: the user's own words ("what does the transcript say about the shed?"), so that
		the answer speaks of the transcript as the user did. Plain code still holds the answer against the transcript."""
		return self.message

	def __init__(self, kind, item=None, name="", save=None, rest="", message=""):
		self.kind = kind
		self.item = item
		self.name = name
		self.save = save
		self.rest = rest
		self.message = message

	def __repr__(self):
		return f"Wish({self.kind}, item={getattr(self.item, 'name', None)!r}, name={self.name!r})"


def described(found):
	"""What was read, as plain data: for the tests and the evaluation script, never for the user."""
	if found is None:
		return None
	got = {"kind": found.kind, "file": getattr(found.item, "name", None) or found.name or None}
	if found.save is not None:
		got["ending"] = found.save.ending
	return got


_LEAD = (r"^\W*(?:(?:please|ok(?:ay)?|so|now|hey|hi|well|and)[,\s]+)*"
	r"(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?|please\s+|i\s+need\s+(?:you\s+to\s+)?|i'?d\s+like\s+(?:you\s+to\s+)?)*")
_HOW = re.compile(r"\b(?:how\s+(?:do|can|could|would|should|to)|what\s+is\s+(?:a|the)\s+(?:transcript|difference)|"
	r"what'?s\s+(?:a|the)\s+(?:transcript|difference)|what\s+does\s+transcri\w+\s+mean)\b", re.IGNORECASE)
_TRANSLATE = re.compile(r"\btranslat\w*\b", re.IGNORECASE)
_TRANSCRIPT = re.compile(r"\b(?:(?:the|this|that|my|its|their)\s+)?transcript(?:ion)?\b", re.IGNORECASE)
# Saving the transcript as a file: "save the transcript", "export the transcript as markdown", "put the transcript in a Word
# document", "make the transcript into an odt file".
_SAVE_VERB = re.compile(r"\b(?:save|saving|export|exporting|store|keep|download)\b", re.IGNORECASE)
_INTO_FILE = re.compile(r"\b(?:put|make|turn|write|copy|convert|change)\b.{0,40}\btranscript\b.{0,12}\b(?:in|into|to|as)\b"
	r".{0,30}\b(?:file|document|doc|docx|odt|txt|text|markdown|md|word|web\s*page|html|spreadsheet)\b", re.IGNORECASE)
# Transcribing: the verbs, and asking for a transcript.
_TRANSCRIBE = re.compile(
	r"\btranscri(?:be|bing|bed|ption)\b"
	r"|\b(?:make|give\s+me|get\s+me|need|want|like|create|produce|write)\s+(?:me\s+)?(?:a|an|the)\s+(?:\w+\s+)?transcript\b"
	r"|\b(?:write|type)\s+(?:down|out|up)\s+(?:what(?:'s|\s+is|\s+was)?|everything)\s+(?:(?:is|was|they|he|she|we|you|"
	r"people|is\s+being)\s+)?(?:said|say|says|spoken|saying)\b"
	r"|\b(?:turn|convert|make|change)\s+(?:this|that|the|my)\s+(?:\w+\s+)?(?:recording|audio|voicemail|voice\s+memo|"
	r"voice\s+message|podcast|video)\s+(?:in)?to\s+(?:text|words|a\s+transcript)\b",
	re.IGNORECASE)
_RECORDING_WORDS = re.compile(
	r"\b(?:recording|recordings|recorded|audio|sound|voicemail|voice\s+mail|voice\s+memo|voice\s+message|memo|podcast|"
	r"video|interview|lecture|call|meeting|sermon|webinar|it|this|that)\b", re.IGNORECASE)
# A file named with its ending, and a recording named by "called" or "named".
_FILE = re.compile(r"(?:^|[\s\"'(])(?P<name>[\w][\w .,'&()-]{0,80}?\.(?P<ending>[a-z0-9]{2,5}))(?=$|[\s\"'),!?;:]|\.(?:\s|$))",
	re.IGNORECASE)
_CALLED = re.compile(r"\b(?:called|named)\s+(?P<name>\"[^\"]+\"|'[^']+'|[\w][\w .'&()-]{0,60}?)\s*(?:[.!?]|$|\s+(?:please|"
	r"for\s+me|on|in|from)\b)", re.IGNORECASE)
_TEXT_AFTER = re.compile(r":\s*\S")


def _clean(message):
	return " ".join(str(message or "").split())


def _recordings(files):
	return [item for item in (files or ()) if isSound(getattr(item, "name", "")) or isTranscript(item)]


def _fileNamed(words):
	"""A file the words name with its ending: (its name, whether it is a recording), or ("", False)."""
	for match in _FILE.finditer(words):
		name = match.group("name").strip()
		# "transcribe the video zoom call.mp4", "a transcript of the file lesson 4.m4a": the file's name is what comes after the
		# last word that leads to it, without the words that only say what kind of thing it is.
		name = re.sub(r"^.*\b(?:transcri\w*|of|called|named|in|from)\s+", "", name, flags=re.IGNORECASE)
		name = re.sub(r"^(?:(?:the|a|an|my|this|that)\s+)?(?:(?:recording|audio|sound|video|file|voice\s+memo|transcript)\s+)*",
			"", name, flags=re.IGNORECASE).strip()
		if name:
			return name, isSound(name)
	return "", False


def _calledName(words):
	match = _CALLED.search(words)
	if not match:
		return ""
	return match.group("name").strip().strip("\"'").strip()


def _meant(words, recordings):
	"""Which attached recording the words mean: one whose name's words they hold, else the only one, else the last."""
	if not recordings:
		return None
	lowered = words.lower()
	for item in recordings:
		stem = os.path.splitext(item.name)[0].lower()
		if item.name.lower() in lowered or (len(stem) >= 3 and re.search(r"\b" + re.escape(stem) + r"\b", lowered)):
			return item
	for item in recordings:
		telling = [word for word in re.findall(r"[a-z]{3,}", os.path.splitext(item.name)[0].lower())]
		if telling and any(re.search(r"\b" + re.escape(word) + r"\b", lowered) for word in telling):
			return item
	return recordings[-1]


def _asDocument(words):
	"""The words with the transcript named as "the document", which Phase 2b's reader reads as the attached file."""
	return _TRANSCRIPT.sub(AS_DOCUMENT, words)


def wish(message, files=()):
	"""What the user's own message asks of a recording, or None: transcribe one named or attached, save the transcript as a
	new file, or ask about the transcript. Never a how-question, a translation (idea 11), text written after a colon, a file
	that is no recording, or a question about an attached recording that does not say "transcript" (Phase 2b's)."""
	words = _clean(message)
	if not words or _HOW.search(words) or _TRANSLATE.search(words):
		return None
	body = re.sub(_LEAD, "", words, count=1, flags=re.IGNORECASE)
	recordings = _recordings(files)
	named, isRecording = _fileNamed(words)
	if named and not isRecording:
		return None
	transcribing = _TRANSCRIBE.search(words)
	if _TRANSCRIPT.search(words):
		if _SAVE_VERB.search(words) or _INTO_FILE.search(words):
			return Wish(SAVE, item=_named(named, recordings) or _meant(words, recordings), save=_saveFound(words, named),
				message=words)
		if not transcribing:
			# A question about the transcript of an attached recording; with none attached, "the transcript" is a document's.
			if not recordings or not _ASKS.search(words):
				return None
			return Wish(ASK, item=_named(named, recordings) or _meant(words, recordings), rest=_asDocument(words),
				message=words)
	if not transcribing:
		return None
	if named:
		item = _named(named, recordings)
		return Wish(TRANSCRIBE, item=item, name="" if item is not None else named, message=words)
	if _TEXT_AFTER.search(words):
		# "transcribe this: hello there": text written into the message, not a recording.
		return None
	called = _calledName(words)
	if called:
		item = _named(called, recordings)
		return Wish(TRANSCRIBE, item=item, name="" if item is not None else called, message=words)
	if recordings:
		return Wish(TRANSCRIBE, item=_meant(words, recordings), message=words)
	# Nothing attached and nothing named: only where the words speak of a recording, or of nothing ("make a transcript").
	thing = _objectOf(body)
	if thing and not _RECORDING_WORDS.search(thing):
		return None
	return Wish(TRANSCRIBE, message=words)


def _saveFound(words, named):
	"""Where and as what to save the transcript, as Phase 7a reads it (chatsave.wish), from the words with the transcript and
	its recording named as "it"."""
	from . import chatsave
	plain = _TRANSCRIPT.sub("it", words)
	if named:
		plain = re.sub(r"\s+of\s+" + re.escape(named), "", plain, flags=re.IGNORECASE)
	plain = re.sub(r"\bit\s+of\s+(?:the\s+|this\s+|my\s+)?[\w-]+(?:\s+(?:recording|audio|call|interview))?\b", "it", plain,
		flags=re.IGNORECASE)
	plain = re.sub(r"^\W*(?:(?:can|could|would|will)\s+you\s+|please\s+)+", "", plain, flags=re.IGNORECASE)
	plain = re.sub(r"\b(?:put|make|turn|write|copy|convert|change)\s+it\s+(?:in|into|to)\b", "save it as", plain,
		flags=re.IGNORECASE)
	plain = re.sub(r"\bexport(?:ing)?\s+it\s+(?:to|as)\b", "save it as", plain, flags=re.IGNORECASE)
	plain = re.sub(r"\b(?:export|store|keep|download)\b", "save", plain, flags=re.IGNORECASE)
	return chatsave.wish(plain) or chatsave.wish("save it")


# A question about the transcript: the words that ask something of it, which Phase 2b's reader then reads.
_ASKS = re.compile(r"\b(?:read|summari[sz]e|summary|say|says|said|mention|mentions|mentioned|list|tell|what|where|when|who|"
	r"how|which|find|search|give|show|is|are|does|did)\b", re.IGNORECASE)


def _named(name, recordings):
	"""The attached recording of that name (with or without its ending), or None."""
	if not name:
		return None
	lowered = name.lower()
	for item in recordings:
		if item.name.lower() == lowered or os.path.splitext(item.name)[0].lower() == os.path.splitext(lowered)[0]:
			return item
	return None


def _objectOf(body):
	"""What follows the verb that asks for a transcript: "the minutes" of "transcribe the minutes"."""
	match = re.search(r"\btranscri(?:be|bing|bed|ption)\b\s*(?:of\s+)?(?P<rest>.*)$|\btranscript\s+of\s+(?P<of>.*)$", body,
		re.IGNORECASE)
	if not match:
		return ""
	rest = (match.group("rest") if match.group("rest") is not None else match.group("of") or "").strip()
	rest = re.sub(r"\b(?:for\s+me|please|now)\b", "", rest, flags=re.IGNORECASE).strip(" .,!?")
	return rest


def then(found, item):
	"""What a question about the transcript asks of it, as the file reader of Phase 2b reads it (chatdocs.Wish), with the
	recording as its file; None where it is a question the model answers from the transcript's passages."""
	if found is None or found.kind != ASK or item is None:
		return None
	from . import chatdocs
	got = chatdocs.wish(found.rest, [item])
	if got is not None and got.kind not in (chatdocs.ATTACH, chatdocs.DETACH, chatdocs.NO_FILE, chatdocs.ASK):
		got.file = item
		got.named = True
		return got
	return None


def thenKind(found, item):
	"""What a question about the transcript asks, in one word: summary, read, list, count, mentions, question. For the tests
	and the evaluation script."""
	if found is None or found.kind != ASK:
		return None
	got = then(found, item)
	if got is None:
		return "question"
	from . import chatdocs
	return {chatdocs.SUMMARY: "summary", chatdocs.READ: "read", chatdocs.NEXT: "read", chatdocs.LIST: "list",
		chatdocs.COUNT: "count", chatdocs.MENTIONS: "mentions", chatdocs.WHERE: "question"}.get(got.kind, "question")


def readWish(item):
	"""The whole transcript read aloud, as Phase 2b reads a file ("transcribe it" where it was transcribed already)."""
	from . import chatdocs
	got = chatdocs.wish("read the whole document", [item])
	if got is not None:
		got.file = item
		got.named = True
	return got
