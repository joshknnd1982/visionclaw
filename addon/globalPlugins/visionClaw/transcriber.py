# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a recording transcribed for the VisionClaw chat (Group 8b, idea 9 of docs/PLAN-chatbot.md). The speech model
# VisionClaw already has for asking by voice (Qwen3-ASR, claw/voice.py) is started in an engine of its own on the processor,
# as voiceinput.Ears starts it, once for the whole recording; the recording is given to it a piece of about a minute at a
# time (claw/chatsound.pieces), and the engine is stopped again however it ends. A WAVE file of 16 kHz, one channel and 16
# bits is read as it is; any other recording is turned into one by FFmpeg, the one VisionClaw keeps beside its engine
# (claw/ffmpeg.py), only where it is on the computer already: never downloaded here. FFmpeg is run by its full path with a
# list of arguments and no shell (chatfiles.officeRunner, psrun.native), and writes into a folder of VisionClaw's work folder
# of its own (PREFIX), deleted when the recording is read and swept at start-up (clean). Nothing of a recording or of what
# was heard is written to a log: this runs on the chat's own threads, inside debuglog.quiet(). No NVDA imports.

import base64
import os
import shutil
import tempfile

from .claw import chatsound, host, voice
from .engine import Engine, EngineError

# The folder of the work folder a recording is turned into a WAVE file in.
PREFIX = "vc-sound-"
# How the speech model's engine is started: on the processor alone, as for asking by voice (voiceinput.py).
CPU_ARGS = ("-ngl", "0", "--device", "none", "--no-mmproj-offload")
CONTEXT = 4096
# What the model may write for one piece: a minute of fast speech is about 200 words.
TOKENS = 600
# How long FFmpeg may take to turn a recording into a WAVE file.
FFMPEG_SECONDS = 600

STOPPED = "stopped"
NO_SPEECH_MODEL = ("No speech model is on this computer, so the recording was not transcribed. To get one, say \"get the "
	"speech model\" in the Ask VisionClaw window, NVDA+Alt+C; VisionClaw asks before it downloads anything.")
NO_FFMPEG = ("To read {kind}, VisionClaw uses FFmpeg, which is not on this computer, so {name} was not transcribed. To get it, "
	"say \"get FFmpeg for video\" in the Ask VisionClaw window, NVDA+Alt+C; VisionClaw asks before it downloads anything. A "
	"WAVE file of 16 kHz is read without it.")
FFMPEG_FAILED = "FFmpeg could not read {name}: {reason}. It was not transcribed."
NOT_USED = "The speech model could not be used: {reason}"


class _Problem(Exception):
	pass


def clean(workDir):
	"""Take away what a transcribing left in the work folder, as after NVDA was closed in the middle of one: only folders of
	VisionClaw's own prefix."""
	try:
		names = os.listdir(workDir)
	except OSError:
		return
	for name in names:
		if name.startswith(PREFIX):
			shutil.rmtree(os.path.join(workDir, name), ignore_errors=True)


def _kindWords(path):
	ending = os.path.splitext(path)[1].lower().lstrip(".")
	if chatsound.isVideo(path):
		return f"the sound of a video ({ending.upper()})"
	return f"an {ending.upper()} file" if ending[:1] in "aefhilmnorsx" else f"a {ending.upper()} file"


class Hearer:
	"""Transcribes recordings for the chat. engineDir(): the engine's folder; store: the speech models (voice.Store);
	chosenId(): the speech model chosen in the settings; ffmpegDir(): FFmpeg's folder, "" where it is not here; workDir(): the
	work folder; runner(program, arguments, stop, seconds) -> (exit number, "" or why it did not run to its end): runs FFmpeg
	(chatfiles.officeRunner); engine: the engine's class (a stand-in in the tests)."""

	def __init__(self, engineDir, store, chosenId, ffmpegDir, workDir, runner=None, engine=None, logPath=None):
		self.engineDir = engineDir
		self.store = store
		self.chosenId = chosenId
		self.ffmpegDir = ffmpegDir
		self.workDir = workDir
		self.runner = runner
		self.engine = engine or Engine
		self.logPath = logPath

	def model(self):
		try:
			return self.store.chosen(self.chosenId())
		except Exception:
			return None

	def transcribe(self, path, cancel, progress=None):
		"""A recording transcribed: (its transcript, a claw/documents Document of the kind chatsound.KIND, and "" or STOPPED
		where Escape stopped it and the part transcribed is kept), or (None, the sentence that says why not)."""
		name = os.path.basename(path)
		entry = self.model()
		if entry is None:
			return None, NO_SPEECH_MODEL
		try:
			pcm, seconds = self._sound(path, cancel)
		except _Problem as e:
			return None, str(e)
		except chatsound.SoundError as e:
			return None, str(e)
		if cancel is not None and cancel.is_set():
			return None, STOPPED
		pieces = chatsound.pieces(pcm)
		modelPath, audioPath = self.store.paths(entry)
		engine = self.engine(self.engineDir(), self.logPath)
		# The engine's own first question is a picture; a speech model takes none.
		engine._warmUp = lambda hasProjector: None
		heard, stopped = [], False
		try:
			engine.ensure(modelPath, audioPath, CPU_ARGS, CONTEXT)
			for begins, ends, data, silent in pieces:
				if cancel is not None and cancel.is_set():
					stopped = True
					break
				if progress is not None:
					progress(f"transcribing {name}, at {chatsound.timeText(begins)} of {chatsound.timeText(seconds)}")
				if silent:
					heard.append((begins, ends, ""))
					continue
				audio = base64.b64encode(voice.wav(data)).decode("ascii")
				messages = [{"role": "user", "content": [{"type": "input_audio", "input_audio": {"data": audio, "format": "wav"}}]}]
				answer = engine.chat(messages, TOKENS, cancel=cancel, raw=True)
				heard.append((begins, ends, voice.heard(answer)))
				if cancel is not None and cancel.is_set():
					stopped = True
					break
		except EngineError as e:
			if not heard:
				return None, NOT_USED.format(reason=e)
			stopped = True
		finally:
			try:
				engine.stop()
			except Exception:
				pass
		transcribed = heard[-1][1] if heard else 0.0
		cut = seconds > chatsound.MAX_SECONDS
		doc = chatsound.build(path, heard, seconds, entry.get("name") or "", transcribed=transcribed if stopped else None,
			cut=cut, video=chatsound.isVideo(path))
		if stopped:
			return (doc if doc.blocks else None), STOPPED
		if not doc.blocks:
			return None, chatsound.NOTHING_HEARD.format(name=name)
		return doc, ""

	def _sound(self, path, cancel):
		"""The recording as what the speech model takes: (its sound, how long it is). A WAVE file of 16 kHz as it is, else
		through FFmpeg where it is here, else a WAVE file of another kind by plain code."""
		name = os.path.basename(path)
		plainWav = path.lower().endswith(".wav")
		if plainWav and chatsound.isPlain(path):
			return chatsound.readWav(path)
		folder = self.ffmpegDir() if callable(self.ffmpegDir) else self.ffmpegDir
		program = os.path.join(folder, "ffmpeg" if host.LINUX else "ffmpeg.exe") if folder else ""
		if not program or not os.path.isfile(program) or self.runner is None:
			if plainWav:
				try:
					return chatsound.readWav(path)
				except chatsound.NeedsFfmpeg:
					pass
			raise _Problem(NO_FFMPEG.format(kind=_kindWords(path), name=name))
		work = self.workDir()
		os.makedirs(work, exist_ok=True)
		made = tempfile.mkdtemp(prefix=PREFIX, dir=work)
		try:
			out = os.path.join(made, "sound.wav")
			arguments = ["-hide_banner", "-nostdin", "-loglevel", "error", "-y", "-i", path, "-vn", "-ac", "1", "-ar",
				str(chatsound.RATE), "-c:a", "pcm_s16le", "-t", str(chatsound.MAX_SECONDS + 1), "-f", "wav", out]
			exit, problem = self.runner(program, arguments, cancel, FFMPEG_SECONDS)
			if cancel is not None and cancel.is_set():
				raise _Problem(STOPPED)
			if exit != 0 or not os.path.isfile(out):
				raise _Problem(FFMPEG_FAILED.format(name=name, reason=problem or f"it ended with {exit}"))
			try:
				pcm, seconds = chatsound.readWav(out)
			except chatsound.SoundError as e:
				raise _Problem(FFMPEG_FAILED.format(name=name, reason=str(e) or "what it made could not be read"))
			return pcm, seconds
		finally:
			shutil.rmtree(made, ignore_errors=True)
