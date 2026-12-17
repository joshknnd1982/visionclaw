# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the chat's turns of Group 8b of docs/PLAN-chatbot.md, "more to talk about": a mixin of chattools.Session, as
# chatwork.Work is for Group 8a. Idea 8: the web page or document already open, attached to the chat through NVDA. What was in
# front when the chat was opened is read only now, at the user's own message (frontreader.read), made a document of the
# chat's own model (claw/documents/onscreen.build) and attached like a file (claw/chatdocs.Attached, with no path), so that
# every question, summary, part read aloud and list of Phase 2b works on it; what more the message asks is then answered in
# the same turn. Everything here runs on the chat's worker thread, inside its quiet block: nothing of it reaches
# VisionClaw's log.

import os

from .claw import chatdata, chatdocs, chatfront, chatsound
from .claw.documents import model as modelModule
from .claw.documents import onscreen


class More:
	"""Group 8b's turns. The session gives: files, conversation, reading, folderNewest, recentPicture; front() gives what was
	in front when the chat was opened, as frontreader.remember made it, or None; frontReader(front, cancel, whole, progress)
	reads it (frontreader.read). Stand-ins in the tests."""

	front = None
	frontReader = None
	# Transcribes a recording (transcriber.Hearer), set by the plugin; a stand-in in the tests; None where it cannot be done.
	hearer = None

	def frontNow(self):
		"""What was in front when the chat was opened, or None."""
		getter = getattr(self, "front", None)
		try:
			return getter() if callable(getter) else None
		except Exception:
			return None

	def frontKind(self):
		"""Its kind (chatfront.PAGE, WORD, WRITER, TEXT), or None."""
		return (self.frontNow() or {}).get("kind")

	def frontStart(self, found, task, message, show, turn):
		"""Attach the page or document in front, read through NVDA, as the user's own message asks (Group 8b, idea 8): the
		sentence that says what was attached is shown. Returns (the attached page, what more the message asks of it as the
		file reader of Phase 2b reads it, or None for a question the model answers from its passages), or None where nothing
		more is to be done (attached only, or nothing attached, with the sentence that says why)."""
		front = self.frontNow()
		if not front:
			show(chatfront.NOTHING_IN_FRONT, asIs=True)
			turn.forModel = "(VisionClaw said that no web page or document was in front when the chat was opened.)"
			return None
		said = chatfront.mismatch(found, front)
		if said:
			show(said, asIs=True)
			return None
		info = {key: front.get(key) for key in ("kind", "title", "app", "address")}
		existing = next((item for item in self.files if chatfront.sameFront(item, info)), None)
		if existing is not None and found.kind == chatfront.ASK and not found.again and not found.whole:
			# Asked about the page already attached: answered from what was read, not read again.
			return existing, chatfront.then(found, existing)
		if existing is None and len(self.files) >= chatdocs.MAX_FILES:
			show(chatdocs.attachProblem(chatfront.frontWords(info), self.files), asIs=True)
			return None
		reader = self.frontReader
		if reader is None:
			show(chatfront.gone(info), asIs=True)
			return None
		task.activity = f"reading {chatfront.frontWords(info)} through NVDA"

		def progress(text):
			task.activity = text

		chunks, problem = reader(front, task.cancel, found.whole, progress)
		if task.cancel.is_set() or problem == chatfront.STOPPED:
			show(chatfront.STOPPED, asIs=True)
			return None
		if problem:
			show(problem, asIs=True)
			return None
		try:
			doc = onscreen.build(chunks, info, whole=found.whole, stop=task.cancel)
		except modelModule.Stopped:
			show(chatfront.STOPPED, asIs=True)
			return None
		if not doc.blocks:
			show(chatfront.nothingRead(info), asIs=True)
			return None
		item = chatdocs.Attached("", doc, len(self.files) + 1)
		chatfront.named(item)
		# Its tables are made here, on this worker thread, as for a file (Phase 4).
		chatdata.tablesOf([item])
		if existing is not None:
			at = self.files.index(existing)
			item.number = existing.number
			self.files[at] = item
			if self.reading is not None and getattr(self.reading, "item", None) is existing:
				self.reading = None
		else:
			self.files.append(item)
		self.conversation.files = len(self.files)
		self.folderNewest = False
		self.recentPicture = None
		show(chatfront.attachedText(item, again=existing is not None) + "\n", asIs=True)
		if found.kind == chatfront.ATTACH:
			return None
		return item, chatfront.then(found, item)

	# --- Idea 9: a recording transcribed ---

	def soundAttach(self, path, task):
		"""A recording attached: transcribed by the speech model on this computer, a piece at a time, and its transcript
		attached like a file. The sentence said for it: what it is and that it may be wrong, or why it was not attached."""
		name = os.path.basename(path)
		hearer = self.hearer
		if hearer is None:
			return chatsound.NO_TRANSCRIBER.format(name=name)
		task.activity = f"transcribing {name}"

		def progress(text):
			task.activity = text

		doc, problem = hearer.transcribe(path, task.cancel, progress)
		if doc is None:
			if problem == "stopped":
				return f"Stopped transcribing {name}; nothing was attached."
			return problem
		item = chatdocs.Attached(path, doc, len(self.files) + 1)
		chatdata.tablesOf([item])
		self.files.append(item)
		self.conversation.files = len(self.files)
		self.folderNewest = False
		self.recentPicture = None
		said = chatsound.attachedText(item)
		if problem == "stopped":
			said = f"Stopped transcribing {name}; the part transcribed is attached. " + said
		return said

	def soundStart(self, found, task, message, show, turn):
		"""What a message asks of a recording (Group 8b, idea 9): a recording named or attached transcribed, its transcript
		saved as a new file, or a question about the transcript. Returns (the attached transcript, what more the message
		asks of it as Phase 2b's reader reads it, or None for a question the model answers), or None where all is said."""

		def say(text, note):
			show(text, asIs=True)
			turn.forModel = f"(VisionClaw said that {note}.)"

		if found.kind == chatsound.SAVE:
			item = found.item
			if item is None or not chatsound.isTranscript(item):
				say(chatsound.NO_RECORDING_TO_SAVE, "no recording is attached")
				return None
			stem = os.path.splitext(item.name)[0]
			self._saveTurn(found.save, task, message, show, turn,
				source=(chatsound.saveBlocks(item), f"the transcript of {item.name}", f"{stem} transcript"))
			return None
		if found.kind == chatsound.ASK:
			item = found.item
			if item is None or not chatsound.isTranscript(item):
				say(chatsound.NO_RECORDING, "no recording is attached")
				return None
			return item, chatsound.then(found, item)
		# Transcribe: one attached is transcribed already, and is read; one named is found and transcribed.
		item = found.item
		if item is not None and chatsound.isTranscript(item):
			return item, chatsound.readWish(item)
		if not found.name:
			say(chatsound.NO_RECORDING, "no recording is attached or named")
			return None
		path = self._namedRecording(found.name, task, say)
		if path is None:
			return None
		if len(self.files) >= chatdocs.MAX_FILES:
			say(chatdocs.attachProblem(path, self.files), "too many files are attached")
			return None
		said = self.soundAttach(path, task)
		show(said + "\n", asIs=True)
		turn.forModel = "(VisionClaw transcribed the recording and attached the transcript.)"
		return None

	def _namedRecording(self, name, task, say):
		"""A recording the message names, found by its name (with or without its ending) in the user's own folders; the user
		chooses where several are called so. Its path, or None (said)."""
		finder = getattr(self, "findFile", None)
		hits = []
		if finder is not None:
			lowered = name.lower()
			try:
				hits = [hit for hit in finder(name, task.cancel) or () if chatsound.isSound(hit[3]) and (str(hit[0]).lower() ==
					lowered or os.path.splitext(str(hit[0]))[0].lower() == os.path.splitext(lowered)[0])]
			except Exception:
				hits = []
		if not hits:
			say(chatsound.NOT_FOUND.format(name=name), "the recording was not found")
			return None
		if len(hits) == 1:
			return hits[0][3]
		picked = self._ask(chatsound.SEVERAL.format(name=name),
			[f"{hit[0]}, in {hit[1]}" for hit in hits] + [chatsound.NONE_OF_THEM], task)
		if picked is None or not 0 <= picked < len(hits):
			say(chatsound.NOT_CHOSEN, "no recording was chosen")
			return None
		return hits[picked][3]
