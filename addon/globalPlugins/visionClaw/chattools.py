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

import os
import threading

import addonHandler

from .claw import chat as chatModule
from .claw import chatstore, debuglog, prompts, reading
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
	speedsKept, clawTask). speak(text): says something of VisionClaw's. speaker(cancel, onFirst): an object that speaks
	text a sentence at a time (feed, flush). callAfter: runs a function on NVDA's main thread."""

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

	# --- State ---

	def busy(self):
		task = self.task
		return task is not None and not task.finished

	def stop(self):
		"""Stop the answer being written. Returns whether one was."""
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
		model = self.conversation.model
		self.conversation = chatModule.Conversation(model)

	# --- A turn ---

	def send(self, message, reasoning, onText, onDone):
		"""Start a turn. Returns "" when it started, else the sentence that says why not. onText(delta): a piece of the
		answer, as the model wrote it, on the worker thread; onDone(turn): the answer is complete, stopped or failed, on
		the worker thread."""
		message = str(message or "").strip()
		if not message:
			return ""
		if self.busy():
			return busyChat()
		request = getattr(self.plugin, "clawTask", None)
		if request is not None and not request.finished:
			return busyRequest()
		task = taskModule.Task(message, reasoning=reasoning)
		self.task = task
		self.record = speedWords.Record(speedWords.CHAT)
		self.conversation.add(chatModule.YOU, message)
		turn = self.conversation.add(chatModule.VISIONCLAW, "", chatModule.WRITING)
		self.thread = threading.Thread(
			target=self._run, args=(task, self.record, message, reasoning, turn, onText, onDone),
			name="visionClaw-chat", daemon=True)
		self.thread.start()
		return ""

	def _run(self, task, record, message, reasoning, turn, onText, onDone):
		# Nothing of the chat is written to VisionClaw's log, by this thread (the plan, 4.7).
		with debuglog.quiet():
			self._turn(task, record, message, reasoning, turn, onText, onDone)

	def _turn(self, task, record, message, reasoning, turn, onText, onDone):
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

		def piece(delta):
			written.append(delta)
			turn.text = "".join(written)
			if onText is not None:
				onText(delta)
			said = spoken.feed(delta)
			if said:
				speaker.feed(said)

		end = speedWords.FAILED_STATE
		try:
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
				extra = chatModule.extraText(self._remembered(message, small), "" if small else self._skillLines(message))
				messages = chatModule.messages(self.conversation, prompts.chatting(), message, extra, ceiling, chosen)
				task.wording = True
				answer = llm.converse(VISION, messages, CHAT_TOKENS, _thinking(reasoning), onText=piece)
				task.wording = False
			turn.text = answer or "".join(written)
			turn.added = chatModule.checkAnswer(message, turn.text)
			turn.state = chatModule.DONE if turn.text.strip() else chatModule.FAILED
			end = speedWords.DONE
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
		model = self.conversation.model
		self.conversation = self.store.load(path)
		self.conversation.model = model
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
