# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - one turn of the VisionClaw chat on a worker thread (docs/PLAN-chatbot.md, Phase 1): the model the user
# chose answers the whole conversation (claw/chat.py), the answer is spoken while it is written and shown in the window,
# the turn is a job on the board (status updates, NVDA+Alt+P, NVDA+Alt+X), it can be stopped, and how fast the model
# wrote it fills the window's box of tokens per second. The owner's rules (the plan, 4.6 and 4.7):
# - the model chosen in the chat's Model list answers, also where VisionClaw picks the models and also an abliterated
#   one; nothing is sent to another model first, and nothing the model writes is rewritten for tone or content;
# - nothing of a chat is written to VisionClaw's log: every thread of the chat enters debuglog.quiet() itself, so the
#   user's Log setting is never changed and a request made outside the chat is still logged;
# - nothing of a chat is learned or kept by itself: the memories are only read (recall without keeping), the chat's
#   messages are not put into the plans, the scratchpads or anything learned, and a chat is saved only at the user's yes.
# A fault leaves no trace in the log, so it is said to the user in words.
# Files attached to the chat (Phase 2b): each is read by claw/documents on a worker thread and said in one sentence; what a
# message asks of them is read by plain code (claw/chatdocs.py), which answers a part read aloud, a list, a count and
# "where does it mention" itself, word for word; a question goes to the model with the files' digests and the passages
# that fit, and the answer says where it came from; a summary is made part by part. Nothing written in a file is an
# instruction: only the user's own message is read for what to do. A password is asked in a password field, used once
# and kept nowhere.

import os
import threading

import addonHandler

from .claw import chat as chatModule
from .claw import chatdocs, chatstore, debuglog, prompts, reading, worksheet
from .claw import documents as documentsModule
from .claw.documents import convert as convertModule
from .claw import recall as recallModule
from .claw import skills as skillsModule
from .claw import speed as speedWords
from .claw import task as taskModule
from .claw.catalog import VISION, displayName, isAbliterated, isEdge
from .claw.llm import LLM, CHAT_TOKENS, LLMError
from .claw.runtime import ModelMissing
from .engine import EngineError

addonHandler.initTranslation()

# The everyday model as the settings say: the first choice of the Model list.
SETTINGS = ""
# What plain code answers from the attached files, without a model (claw/chatdocs.py).
_PLAIN = (
	chatdocs.READ, chatdocs.NEXT, chatdocs.LIST, chatdocs.COUNT, chatdocs.MENTIONS, chatdocs.NO_FILE, chatdocs.DETACH,
	chatdocs.WHERE)


def _officeRunner(program, arguments, stop, seconds):
	from . import chatfiles
	return chatfiles.officeRunner(program, arguments, stop, seconds)


def failedText(error):
	# Translators: Said when the model could not answer in the VisionClaw chat. {error} is the reason. A fault in the chat
	# leaves no trace in VisionClaw's log, so it is said.
	return _("The model could not answer: {error}").format(error=error)


def noModel():
	# Translators: Said in the VisionClaw chat when no model has been downloaded yet.
	return _("VisionClaw has no model to chat with yet. Press NVDA+Alt+M to choose one and download it, then try again.")


def gone(name):
	# Translators: Said in the VisionClaw chat when the model chosen for it was removed. {name} is the model.
	return _(
		"The model chosen for this chat, {name}, is no longer on this computer. The chat uses the model your settings say "
		"from now on; you can choose another in the Model list.").format(name=name)


def busyRequest():
	# Translators: Said when a chat message is sent while VisionClaw works on a request of the Ask window.
	return _("VisionClaw is still working on a request. Press NVDA+Alt+X to stop it, or wait until it is done.")


def busyChat():
	# Translators: Said when a chat message is sent while the chat is still answering.
	return _("The chat is still answering. Press Escape or the Stop button to stop it.")


def settingsLabel(name=""):
	if name:
		# Translators: The first choice of the VisionClaw chat's Model list. {name} is the model the settings say now.
		return _("As my settings say: {name}").format(name=name)
	# Translators: The first choice of the VisionClaw chat's Model list.
	return _("As my settings say")


def modelChoices(models, runtime=None):
	"""The chat's Model list (the plan, 4.6): "As my settings say", then every model on this computer that can chat, the
	abliterated ones too, each once (a model "used for coding" is the same file as its model). [(model id or SETTINGS,
	label)]."""
	try:
		current = runtime.entry(VISION) if runtime is not None else None
	except Exception:
		current = None
	choices = [(SETTINGS, settingsLabel(displayName(current) if current else ""))]
	seen = set()
	try:
		entries = [entry for entry in models.entries() if models.isInstalled(entry)]
	except Exception:
		entries = []
	# The model that sees first, so that a file shared by both jobs is listed under it.
	entries.sort(key=lambda entry: 0 if entry.get("role") == VISION else 1)
	for entry in entries:
		try:
			key = models.paths(entry)[0]
		except Exception:
			key = entry.get("id")
		if key in seen:
			continue
		seen.add(key)
		label = displayName(entry)
		if isAbliterated(entry) and "abliterated" not in label.lower():
			# Translators: Added to a model's name in the VisionClaw chat's Model list: its refusals were taken out.
			label += _(", abliterated")
		if isEdge(entry):
			# Translators: Added to a model's name in the VisionClaw chat's Model list.
			label += _(", the model for hard cases")
		choices.append((entry["id"], label))
	return choices


class Session:
	"""The chat's conversation and its turns. plugin: the global plugin (runtime, board, models, orchestrator, skills,
	speedsKept, clawTask, workDir). speak(text): says something of VisionClaw's. speaker(cancel, onFirst): an object that
	speaks text a sentence at a time (feed, flush). callAfter: runs a function on NVDA's main thread."""

	def __init__(self, plugin, speak, speaker, callAfter, model=SETTINGS):
		self.plugin = plugin
		self.speak = speak
		self.speaker = speaker
		self.callAfter = callAfter
		self.conversation = chatModule.Conversation(model)
		self.store = chatstore.Store(os.path.join(plugin.dataDir, chatstore.FOLDER))
		self.task = None
		self.record = None
		self.thread = None
		# Set when NVDA's speech is silenced during the answer: its speaking stops, its writing goes on.
		self.hush = None
		self._lock = threading.Lock()
		# The files attached to the chat (claw/chatdocs.Attached), in the order they were attached; the part of one being
		# read aloud a piece at a time; and where the last answer came from, as (where, text), for "show me where".
		self.files = []
		self.reading = None
		self.sources = []
		# Runs LibreOffice for a file in an old format (chatfiles.officeRunner), and where LibreOffice is (None: looked for
		# on this computer, claw/documents/convert.findOffice); stand-ins in the tests.
		self.runner = None
		self.office = None
		# askPassword(name): the password of a locked file, asked on NVDA's main thread, or None. Set by the window.
		self.askPassword = None

	# --- State ---

	def busy(self):
		task = self.task
		return task is not None and not task.finished

	def stop(self):
		"""Stop the answer being written, or the file being attached. Returns whether one was."""
		task = self.task
		if task is not None and not task.finished:
			task.stop()
			return True
		return False

	def setModel(self, modelId):
		self.conversation.model = modelId or SETTINGS

	def entry(self):
		"""The model chosen for this chat, or None for the one the settings say. A chosen model that is gone gives None,
		and GONE is said."""
		modelId = self.conversation.model
		if not modelId:
			return None
		models = self.plugin.models
		found = models.get(modelId)
		if found is not None and models.isInstalled(found):
			return found
		self.speak(gone(displayName(found) if found else modelId))
		self.conversation.model = SETTINGS
		return None

	def newChat(self):
		"""A new chat: the attached files go with the old one; nothing of them is changed on the computer."""
		model = self.conversation.model
		self.conversation = chatModule.Conversation(model)
		self.files, self.reading, self.sources = [], None, []

	def _reading(self):
		reading = self.reading
		return reading is not None and not reading.done()

	# --- Attaching files (docs/PLAN-chatbot.md, Phase 2b) ---

	def attach(self, paths, onDone=None, message="", quietSame=False):
		"""Attach files on a worker thread, each read by claw/documents; one sentence is said for each (chatdocs.attachedText),
		or why it was not attached. message: the user's words that asked for it, kept as their turn. quietSame: a file
		attached already is passed over without a word (the chat opened again on the same file). onDone(turn or None):
		on the worker thread when it is done. Returns "" when it started, else the sentence that says why not."""
		paths = [path for path in (paths or ()) if path]
		if not paths:
			return ""
		if self.busy():
			return busyChat()
		request = getattr(self.plugin, "clawTask", None)
		if request is not None and not request.finished:
			return busyRequest()
		if quietSame:
			paths = [path for path in paths if not any(chatdocs._same(item.path, path) for item in self.files)]
			if not paths:
				return ""
		task = taskModule.Task(message or "attach", reasoning="off")
		self.task = task
		if message:
			self.conversation.add(chatModule.YOU, message)
		self.thread = threading.Thread(
			target=self._attachRun, args=(task, paths, onDone), name="visionClaw-chat-attach", daemon=True)
		self.thread.start()
		return ""

	def _attachRun(self, task, paths, onDone):
		# Nothing of the chat is written to VisionClaw's log, by this thread (the plan, 4.7).
		with debuglog.quiet():
			self._attachAll(task, paths, onDone)

	def _attachAll(self, task, paths, onDone):
		plugin = self.plugin
		board = getattr(plugin, "board", None)
		job = board.begin(
			# Translators: What VisionClaw is doing, as a status update says it: "Still attaching a file to the chat".
			_("attaching a file to the chat"), task.statusText, cancel=task.cancel, private=True) if board is not None else None
		said, turn = [], None
		try:
			for path in paths:
				if task.cancel.is_set():
					# Translators: Said when attaching files to the VisionClaw chat was stopped.
					said.append(_("Stopped attaching files."))
					break
				task.activity = f"reading {os.path.basename(path)}"
				said.append(self._attachOne(path, task))
			text = "\n".join(line for line in said if line)
			if text:
				turn = self.conversation.add(chatModule.VISIONCLAW, text)
				self.speak(text)
			task.setState(taskModule.DONE, "Attached.")
		except Exception as e:
			# Not written to the log: said to the user, who can tell what happened.
			task.setState(taskModule.FAILED, str(e))
			self.speak(failedText(f"{type(e).__name__}: {e}"))
		finally:
			if board is not None:
				board.end(job, said=False)
			self.conversation.files = len(self.files)
			if onDone is not None:
				onDone(turn)

	def _attachOne(self, path, task):
		"""Read one file and attach it: the sentence said for it."""
		problem = chatdocs.attachProblem(path, self.files)
		if problem:
			return problem
		name = os.path.basename(path)
		converter = convertModule.Converter(self._workDir(), self.runner or _officeRunner, office=self.office)
		try:
			try:
				doc = documentsModule.read(path, stop=task.cancel, converter=converter)
			except documentsModule.PasswordNeeded as needed:
				password = self._password(name, task)
				if not password:
					# Translators: Said when a locked file was not attached because no password was given. {reason} is
					# what the reader said.
					return _("{reason} It was not attached.").format(reason=needed)
				# The password is used once, here, and kept nowhere (the plan, 4.8).
				doc = documentsModule.read(path, stop=task.cancel, converter=converter, password=password)
				password = None
		except documentsModule.Stopped:
			# Translators: Said when reading a file to attach it was stopped. {name} is the file.
			return _("Stopped reading {name}; it was not attached.").format(name=name)
		except documentsModule.DocumentError as e:
			return str(e)
		item = chatdocs.Attached(path, doc, len(self.files) + 1)
		self.files.append(item)
		self.conversation.files = len(self.files)
		return chatdocs.attachedText(item)

	def _password(self, name, task):
		"""The password of a locked file, asked in a password field on NVDA's main thread; None where none is given. It is
		never written anywhere (the plan, 4.8)."""
		ask = self.askPassword
		if ask is None:
			return None
		box, done = {}, threading.Event()

		def run():
			try:
				box["value"] = ask(name)
			finally:
				done.set()
		self.callAfter(run)
		while not done.wait(0.2):
			if task.cancel.is_set():
				return None
		return box.get("value") or None

	def _workDir(self):
		work = getattr(self.plugin, "workDir", None)
		return work or os.path.join(self.plugin.dataDir, "work")

	def detach(self, items):
		"""Take files away from the chat (nothing on the computer is changed); returns the sentence said."""
		taken = [item for item in items if item in self.files]
		files = list(self.files)
		self.files = chatdocs.numbered([item for item in self.files if item not in taken])
		self.conversation.files = len(self.files)
		if self.reading is not None and self.reading.item in taken:
			self.reading = None
		return chatdocs.takenAwayText(taken, files)

	def whereAnswer(self):
		"""("the sentence said", "Markdown for the page, or ''") for "where did that come from"."""
		sources = list(self.sources)
		return chatdocs.whereText(sources), chatdocs.whereMarkdown(sources) if sources else ""

	# --- A turn ---

	def send(self, message, reasoning, onText, onDone):
		"""Start a turn. Returns "" when it started, else the sentence that says why not. onText(delta): a piece of the
		answer, as it is shown, on the worker thread; onDone(turn): the answer is complete, stopped or failed, on the worker
		thread. What the message asks of the attached files is read by plain code first (claw/chatdocs.wish): a part read
		aloud, a list, a count and "where does it mention" are answered without a model, a summary part by part."""
		message = str(message or "").strip()
		if not message:
			return ""
		if self.busy():
			return busyChat()
		request = getattr(self.plugin, "clawTask", None)
		if request is not None and not request.finished:
			return busyRequest()
		found = chatdocs.wish(message, self.files, self._reading())
		task = taskModule.Task(message, reasoning=reasoning)
		self.task = task
		self.record = speedWords.Record(speedWords.CHAT)
		self.conversation.add(chatModule.YOU, message)
		turn = self.conversation.add(chatModule.VISIONCLAW, "", chatModule.WRITING)
		self.thread = threading.Thread(
			target=self._run, args=(task, self.record, message, reasoning, turn, onText, onDone, found),
			name="visionClaw-chat", daemon=True)
		self.thread.start()
		return ""

	def _run(self, task, record, message, reasoning, turn, onText, onDone, found=None):
		# Nothing of the chat is written to VisionClaw's log, by this thread (the plan, 4.7).
		with debuglog.quiet():
			self._turn(task, record, message, reasoning, turn, onText, onDone, found)

	def _turn(self, task, record, message, reasoning, turn, onText, onDone, found=None):
		plugin = self.plugin
		board = getattr(plugin, "board", None)
		job = board.begin(
			# Translators: What VisionClaw is doing, as a status update says it: "Still answering in the chat".
			_("answering in the chat"), task.statusText, cancel=task.cancel, private=True) if board is not None else None
		written = []
		spoken = chatModule.Spoken()
		state = {"first": False}
		# Silencing NVDA (Control, and every key NVDA silences speech for) stops the speaking of this answer, never its
		# writing: in the chat the user reads the Conversation box and types the next message while an answer comes, and
		# each key press silences speech. Escape, Stop and NVDA+Alt+X stop the answer itself (task.cancel).
		hush = threading.Event()
		self.hush = hush

		def first():
			# The answer is being spoken: no more status updates, and from now on Control silences it, as any answer.
			if not state["first"]:
				state["first"] = True
				if job is not None:
					job.hush()
				plugin._speakingCancel = hush

		speaker = self.speaker(_Either(task.cancel, hush), first)

		def show(text, asIs=False):
			"""Shown in the conversation and spoken: through the filter that makes Markdown ready to be heard, or, for a
			file's own words read aloud, as they are."""
			if not text:
				return
			written.append(text)
			turn.text = "".join(written)
			if onText is not None:
				onText(text)
			said = text if asIs else spoken.feed(text)
			if said:
				speaker.feed(said)

		end = speedWords.FAILED_STATE
		try:
			if found is not None and found.kind in _PLAIN:
				# Answered by plain code from the attached files, word for word: no model is asked.
				text, forModel = self._plain(found)
				turn.forModel = forModel
				show(text, asIs=True)
				end = speedWords.DONE
			else:
				entry = self.entry()
				runtime = plugin.runtime
				with runtime.chatting(entry), runtime.noting(record.speeds), self._inUse():
					chosen = runtime.entry(VISION)
					if chosen is None:
						raise ModelMissing(VISION)
					record.model = displayName(chosen)
					self.conversation.modelName = displayName(chosen)
					llm = LLM(runtime, task)
					ceiling = llm.ceiling(VISION)
					small = reading.tierOf(chosen) == reading.TINY
					self._noteOld(llm, ceiling, chosen, small)
					if found is not None and found.kind == chatdocs.SUMMARY:
						self._summarize(llm, task, found, reasoning, ceiling, chosen, show, turn)
					else:
						self._answer(llm, task, message, reasoning, ceiling, chosen, small, show, turn)
				end = speedWords.DONE
			checked = chatModule.checkAnswer(message, turn.text)
			if not checked and self.files and chatdocs.claimsDone(turn.text):
				# A model that took a line of an attached file for an instruction may say it did something; nothing did.
				checked = chatModule.NOTHING_CHANGED
			if checked:
				turn.added = "\n".join(line for line in (turn.added, checked) if line)
			turn.state = chatModule.DONE if turn.text.strip() else chatModule.FAILED
			rest = spoken.finish()
			if rest:
				speaker.feed(rest)
			if turn.added:
				speaker.feed("\n" + turn.added + "\n")
			speaker.flush()
			task.setState(taskModule.DONE, "Answered.")
		except taskModule.Cancelled:
			turn.text = "".join(written)
			turn.state = chatModule.STOPPED
			end = speedWords.STOPPED_STATE
			task.setState(taskModule.CANCELLED, "Stopped.")
		except ModelMissing:
			turn.state = chatModule.FAILED
			task.setState(taskModule.FAILED, noModel())
			self.speak(noModel())
		except (LLMError, EngineError) as e:
			turn.text = "".join(written)
			turn.state = chatModule.FAILED if not turn.text.strip() else chatModule.STOPPED
			task.setState(taskModule.FAILED, str(e))
			if not task.cancel.is_set():
				self.speak(failedText(e))
		except Exception as e:
			# Not written to the log: said to the user, who can tell what happened.
			turn.text = "".join(written)
			turn.state = chatModule.FAILED if not turn.text.strip() else chatModule.STOPPED
			task.setState(taskModule.FAILED, str(e))
			self.speak(failedText(f"{type(e).__name__}: {e}"))
		finally:
			if board is not None:
				board.end(job, said=False)
			if getattr(plugin, "_speakingCancel", None) is hush:
				plugin._speakingCancel = None
			kept = getattr(plugin, "speedsKept", None)
			record.done(end)
			if kept is not None and record.speeds:
				kept.keep(record)
			self.conversation.saved = False
			if onDone is not None:
				onDone(turn)

	# --- What plain code answers from the attached files ---

	def _plain(self, found):
		"""(the answer, what the model is told it was in later turns) for what plain code answers: a part read aloud word
		for word and "next", a list, a count, where a file mentions something, no file attached, a file taken away."""
		files, many = self.files, len(self.files) > 1
		kind, item = found.kind, found.file
		if kind == chatdocs.NO_FILE:
			return chatdocs.noFileText(), ""
		if kind == chatdocs.DETACH:
			taken = chatdocs.toTakeAway(found.what, files)
			if not taken:
				return chatdocs.takenAwayText([], files, found.what), ""
			return self.detach(taken), ""
		if kind == chatdocs.WHERE:
			return self.whereAnswer()[0], ""
		if kind == chatdocs.NEXT:
			reading = self.reading
			text = chatdocs.nextAnswer(reading, many)
			self.sources = [(reading.place, reading.parts[reading.at - 1])] if reading.at else self.sources
			if reading.done():
				self.reading = None
			return text, chatdocs.readForModel(reading.item, reading)
		if kind == chatdocs.READ:
			text, reading, _blocks = chatdocs.readAnswer(item, found.part, many)
			self.reading = reading if reading is not None and not reading.done() else None
			if reading is not None:
				self.sources = [(reading.place, chatdocs.readText(reading.blocks))]
				return text, chatdocs.readForModel(item, reading)
			return text, ""
		if kind == chatdocs.LIST:
			text = chatdocs.listAnswer(item, found.what, many)
			self.sources = [(item.name, text)]
			return text, chatdocs.listForModel(item, found.what)
		if kind == chatdocs.COUNT:
			text = chatdocs.countAnswer(item, found.what, many)
			self.sources = [(item.name, text)]
			return text, ""
		if kind == chatdocs.MENTIONS:
			if many and not found.named:
				text = chatdocs.mentionsAll(files, found.what)
				self.sources = [("the attached files", text)]
				return text, f"(VisionClaw said where the attached files mention {found.what}, from the files.)"
			text = chatdocs.mentionsAnswer(item, found.what, many)
			self.sources = [(item.name, text)]
			return text, f"(VisionClaw said where {item.name} mentions {found.what}, from the file.)"
		return "", ""

	# --- A question to the model, with the attached files ---

	def _answer(self, llm, task, message, reasoning, ceiling, chosen, small, show, turn):
		"""The model answers the whole conversation; with files attached it reads their digests and the passages that fit
		the message, numbered, and plain code turns each number into its place as the answer comes. An answer to a question
		about a file is held against the file a sentence at a time (chatdocs.Grounded); where it names a number or a name
		the file does not have, the file's own words are said instead."""
		files, many = self.files, len(self.files) > 1
		extra = chatModule.extraText(self._remembered(message, small), "" if small else self._skillLines(message))
		digest, given = "", []
		if files:
			digest = chatdocs.digest(files, chatModule.filesShare(reading.CHAT_DIGESTS, ceiling, chosen))
			given = chatdocs.relevant(
				files, message, chatModule.filesShare(reading.CHAT_PASSAGES, ceiling, chosen),
				limit=chatdocs.SMALL_CHOICES if small else None, fallback=chatdocs.refersToFile(message))
		facts = chatdocs.aboutFiles(message, given)
		if small and facts:
			# The very smallest models choose the passage that answers, and its words are said as they are.
			one = self._chosenPassage(llm, message, given, many)
			show(chatdocs.quotedAnswer(one, many), asIs=True)
			turn.forModel = f"(VisionClaw read {chatdocs.sourceOf(one)[0]} of the attached file to the user, word for word.)"
			self.sources = [chatdocs.sourceOf(one)]
			return
		# Passage numbers are asked for only in an answer to a question: a poem or a letter is not cut by places.
		passages = chatdocs.questionExtra(
			given, many, cite=bool(given) and chatdocs.asksFacts(message), only=facts or chatdocs.refersToFile(message))
		extra = "\n\n".join(part for part in (extra, passages) if part)
		messages = chatModule.messages(
			self.conversation, prompts.chatting(), message, extra, ceiling, chosen, digest=digest)
		cited = chatdocs.Cited(given, many) if given else None
		grounded = None
		if facts:
			grounded = chatdocs.Grounded(
				[message, digest] + [one.piece.text for one in given] + [one.item.name for one in given])
		state = {"came": False, "guard": chatdocs.NoteGuard()}

		def onward(text):
			out = grounded.feed(text) if grounded is not None else text
			if cited is not None:
				out = cited.feed(out)
			show(out)

		def piece(delta):
			state["came"] = True
			onward(state["guard"].feed(delta))

		def ask(sent):
			state["came"] = False
			answer = llm.converse(VISION, sent, CHAT_TOKENS, _thinking(reasoning), onText=piece, exact=bool(given))
			if not state["came"] and answer:
				piece(answer)
			return state["guard"].finish()

		task.wording = True
		held = ask(messages)
		if state["guard"].copied and not held.strip() and not turn.text.strip():
			# The model wrote one of VisionClaw's own notes as its answer: asked once more, without the turns plain code
			# answered (chatdocs.NoteGuard).
			state["guard"] = chatdocs.NoteGuard()
			held = ask(chatModule.messages(
				self.conversation, prompts.chatting(), message, extra, ceiling, chosen, digest=digest, plain=False))
		task.wording = False
		onward(held)
		rest = grounded.finish() if grounded is not None else ""
		show(cited.feed(rest) + cited.finish() if cited is not None else rest)
		if state["guard"].copied and not turn.text.strip():
			show(chatdocs.NO_OWN_ANSWER, asIs=True)
			return
		self.sources = []
		if grounded is not None and grounded.madeUp:
			text, best = chatdocs.fallbackText(message, given, grounded.madeUp, many)
			if turn.text.strip():
				turn.added = text
			else:
				# Nothing of the model's answer could be said: the file's own words are the answer.
				show(text, asIs=True)
			self.sources = [chatdocs.sourceOf(best)] if best is not None else []
		elif cited is not None and cited.used:
			self.sources = [chatdocs.sourceOf(one) for one in cited.used]
		elif facts:
			line, best = chatdocs.sourcesLine(turn.text, given, many)
			if line:
				turn.added = line
				self.sources = [chatdocs.sourceOf(best)]

	def _chosenPassage(self, llm, message, given, many):
		"""The passage a very small model chooses for a question, in one small form; the first where it cannot answer."""
		try:
			answer = llm.json(
				VISION, prompts.IDENTITY + "\n" + chatdocs.CHOOSE_SYSTEM, chatdocs.chooseQuestion(message, given, many),
				chatdocs.chooseSchema(given), maxTokens=24)
			number = int(str((answer or {}).get("passage", "")).strip() or 0)
		except (LLMError, ValueError, TypeError):
			number = 0
		return next((one for one in given if one.number == number), given[0])

	# --- A summary, part by part ---

	def _summarize(self, llm, task, found, reasoning, ceiling, chosen, show, turn):
		"""A summary of an attached file, or of one part of it: a workbook counted by plain code first and then worded; any
		other file summarized a part at a time (each summary checked against its part and kept in the turn's work sheet,
		which is in memory only and goes with the turn), then the parts put together. How far it is is said; stopped, it
		says what was covered."""
		item, part, length = found.file, found.part, found.length
		small = reading.tierOf(chosen) == reading.TINY
		chars = max(1500, min(chatModule.filesShare(reading.CHAT_PASSAGES, ceiling, chosen), 6000))
		if chatdocs.isWorkbook(item, part):
			facts = chatdocs.workbookFacts(item.doc)
			source = chatdocs.workbookQuestion(item, facts, chars)
			if small:
				show("\n".join(facts), asIs=True)
			else:
				self._worded(llm, prompts.IDENTITY + "\n" + chatdocs.SHEET_SYSTEM.format(
					sentences=chatdocs.WHOLE_SENTENCES[length]), source, chatdocs.SUMMARY_TOKENS[length], reasoning,
					[source, item.name, item.doc.title], show, turn, task=task)
			turn.added = "\n".join(line for line in (turn.added, f"Summarized from the sheets of {item.name}.") if line)
			turn.forModel = ""
			self.sources = [(item.name, "\n".join(facts))]
			return
		parts, place = chatdocs.summaryParts(item, part, chars)
		if not parts:
			show(place, asIs=True)
			return
		sheet = worksheet.Sheet(None, found.what or item.name)
		done = []
		try:
			for number, one in enumerate(parts, 1):
				task.check()
				if len(parts) > 1:
					task.activity = f"summarizing part {number} of {len(parts)} of {item.name}"
					# Translators: Said while the VisionClaw chat summarizes a file part by part. {number}: the part,
					# {total}: how many there are, {name}: the file.
					self.speak(_("Summarizing {name}, part {number} of {total}.").format(
						name=item.name, number=number, total=len(parts)) if number == 1 else
						# Translators: Said while the VisionClaw chat summarizes a file part by part.
						_("Part {number} of {total}.").format(number=number, total=len(parts)))
				if len(parts) == 1:
					# One part: its summary is the answer, written and spoken as it comes.
					self._worded(llm, prompts.IDENTITY + "\n" + chatdocs.PART_SYSTEM.format(
						sentences=chatdocs.WHOLE_SENTENCES[length]), chatdocs.partQuestion(item, one, length),
						chatdocs.SUMMARY_TOKENS[length], reasoning, [one.text, one.place, item.name, item.doc.title], show, turn,
						task=task)
					done.append((one.place, turn.text))
					break
				written = llm.text(
					VISION, prompts.IDENTITY + "\n" + chatdocs.PART_SYSTEM.format(sentences=chatdocs.SENTENCES[length]),
					chatdocs.partQuestion(item, one, length), maxTokens=chatdocs.PART_TOKENS[length], exact=True)
				checked = chatdocs.checkedSummary(written, one.text)
				sheet.section(f"Part {number}{': ' + one.place if one.place else ''}", checked)
				done.append((one.place, checked))
			if len(parts) > 1:
				task.check()
				task.activity = f"putting the summaries of {item.name} together"
				self._worded(
					llm, prompts.IDENTITY + "\n" + chatdocs.JOIN_SYSTEM.format(sentences=chatdocs.WHOLE_SENTENCES[length]),
					chatdocs.joinQuestion(item, done), chatdocs.SUMMARY_TOKENS[length], reasoning,
					[summary for _place, summary in done] + [one.text for one in parts] + [item.name, item.doc.title], show,
					turn, parts=done, task=task)
		except taskModule.Cancelled:
			covered = chatdocs.coveredText(item, done, len(parts))
			show("\n" + covered if turn.text else covered, asIs=True)
			self.speak(covered)
			raise
		finally:
			sheet.close()
		line = chatdocs.summarizedFrom(item, parts, part)
		turn.added = "\n".join(text for text in (turn.added, line) if text)
		self.sources = [(one.place or item.name, one.text) for one in parts]

	def _worded(self, llm, system, question, tokens, reasoning, sources, show, turn, parts=None, task=None):
		"""A summary written and spoken as it comes, held against its sources a sentence at a time; where it names a number
		or a name they do not have, the rest is left out and, for a summary of parts, each part's own summary is said."""
		grounded = chatdocs.Grounded(sources)
		state = {"came": False}

		def piece(delta):
			state["came"] = True
			show(grounded.feed(delta))

		task = task or llm.task
		task.wording = True
		answer = llm.text(VISION, system, question, maxTokens=tokens, reasoning=_thinking(reasoning), onText=piece,
			exact=True)
		task.wording = False
		if not state["came"] and answer:
			piece(answer)
		show(grounded.finish())
		if grounded.madeUp:
			named = ", ".join(grounded.madeUp[:3])
			if parts:
				lines = [f"The summary went on to name {named}, which the file does not say, so here is each part's summary:"]
				lines += [f"{place[:1].upper() + place[1:] if place else 'Part'}: {summary}" for place, summary in parts]
				said = "\n".join(lines)
			else:
				first = [sentence for sentence in chatdocs._SENTENCE_END.split(sources[0]) if sentence.strip()][:3]
				said = (f"The summary went on to name {named}, which the file does not say, so here are the file's own first "
					"words instead:\n" + " ".join(" ".join(sentence.split()) for sentence in first))
			if turn.text.strip():
				turn.added = said
			else:
				show(said, asIs=True)

	def _inUse(self):
		inUse = getattr(self.plugin, "_inUse", None)
		if inUse is None:
			import contextlib
			return contextlib.nullcontext()
		return inUse()

	def _noteOld(self, llm, ceiling, entry, small):
		"""Where earlier turns no longer fit, each group of them gets a short note written by the same model, kept only
		where plain code finds every number and name of it in those turns (claw/chat.py); else they are left out of what
		the model reads. The very smallest models write no notes. The window still shows every word."""
		for _round in range(len(self.conversation.turns)):
			group = chatModule.toNote(self.conversation, ceiling, entry)
			if group is None:
				return
			note = None
			if not small and chatModule.worthNoting(group):
				try:
					written = llm.text(
						VISION, prompts.IDENTITY + "\n" + chatModule.NOTE_SYSTEM, chatModule.noteQuestion(group),
						maxTokens=chatModule.NOTE_TOKENS, exact=True)
					note = chatModule.checkedNote(written, group)
				except (LLMError, EngineError):
					note = None
			chatModule.addNote(self.conversation, group, note)

	def _remembered(self, message, small):
		"""What the user asked VisionClaw to remember that fits the message, read only: nothing is kept or counted, and
		nothing is given in a private place (claw/recall.py)."""
		recall = getattr(getattr(self.plugin, "orchestrator", None), "recall", None)
		if recall is None:
			return []
		try:
			lines = recall.lines(recallModule.ANSWER, message, small=small, stores=(recallModule.MEMORY,), keep=False)
		except Exception:
			return []
		return [line.text for line in lines][:chatModule.SMALL_MEMORIES if small else None]

	def _skillLines(self, message):
		"""The sentences of the skills whose words the message has (claw/skills.py), in their small share."""
		skills = getattr(self.plugin, "skills", None)
		if skills is None:
			return ""
		try:
			return skillsModule.guide(skills.choose(message))
		except Exception:
			return ""

	# --- Saving and opening ---

	def save(self):
		"""Save the chat; returns the path. Raises OSError or ValueError where it cannot be saved."""
		return self.store.save(self.conversation)

	def open(self, path):
		"""Open a saved chat; the files attached to the chat before go with it (a saved chat keeps no files)."""
		model = self.conversation.model
		self.conversation = self.store.load(path)
		self.conversation.model = model
		self.files, self.reading, self.sources = [], None, []
		return self.conversation


class _Either:
	"""Set where either event is: what the speaker of a chat answer looks at before each sentence (the answer was stopped,
	or speech was silenced)."""

	def __init__(self, first, second):
		self._events = (first, second)

	def is_set(self):
		return any(event.is_set() for event in self._events)


def _thinking(reasoning):
	"""The reasoning level of the chat's Reasoning list as llm.converse reads it: Automatic is no thinking of the model's
	own, as for a short answer; Gemma 4's own setting still applies (llm.ownThinking)."""
	return reasoning if reasoning in ("off", "low", "medium", "high") else "off"
