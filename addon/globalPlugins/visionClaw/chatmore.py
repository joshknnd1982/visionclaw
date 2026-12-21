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
#
# Idea 11: a document translated into a new file (claw/chattranslate.py), a part at a time by the chat's model, every part
# held against the original by plain code, written with Phase 7a's writer beside the original and never over a file.

import contextlib
import datetime
import os
import re
import threading

from .claw import bookplaces, chatdata, chatdocs, chatfolder, chatfront, chatkinds, chatphotos, chatpics, chatsave, chatscan, chatsound
from .claw import chat as chatModule
from .claw import chatdo, chatexport, chatprivate, chatsend, chatstudy, chatsure, chattranslate, paper, prompts, reading, websearch
from .claw import debuglog
from .claw import task as taskModule
from .claw import documents as documentsModule
from .claw.catalog import PICTURES, VISION, displayName, loadedInputs
from .claw.documents import chapters as chaptersModule
from .claw.documents import model as modelModule
from .claw.documents import onscreen
from .claw.documents import write as writeModule
from .claw.llm import LLMError


class _PhotosTurn:
	"""Group 8b, idea 13: a folder of photos. A mixin of the chat's Session, beside More (see photosTurn)."""

	def photosTurn(self, found, task, record, message, show, turn):
		"""A folder of photos, as the user's own message asked (claw/chatphotos.wish): the photos of a folder, or the attached
		pictures, described by the model that sees one at a time; a photo found among the captions by plain code first, and
		only where plain code finds none by the model choosing among the captions, said as its choice; the captions saved only
		where the user says so, as a new file with Phase 7a's writer. No photo file is ever changed (the owner's answer of
		2026-12-17)."""

		def say(text):
			show(text, asIs=True)

		task.activity = "photos"
		if found.kind == chatphotos.SAVE:
			if self.photos is None:
				say(chatphotos.NOT_DESCRIBED)
				return
			if found.alt:
				say(chatphotos.NEVER_IN_PHOTOS + "\n")
			self._photosSave(found.save, self.photos, task, message, show, turn)
			return
		read = None
		if found.where == chatphotos.LAST or (found.kind == chatphotos.FIND and not found.where):
			if self.photos is None:
				say(chatphotos.NO_FOLDER if found.kind == chatphotos.FIND else chatphotos.NOT_DESCRIBED)
				return
			read = self.photos
			if found.kind == chatphotos.DESCRIBE:
				entries = [(photo.name, photo.path, None) for photo in read.photos]
				read = self._photosDescribe(read.subject, read.path, entries, read.listing, task, record, show, True)
				if read is None:
					return
		else:
			listed = self._photosListed(found, task, say)
			if listed is None:
				return
			subject, path, entries, listing = listed
			read = self._photosDescribe(subject, path, entries, listing, task, record, show,
				found.kind == chatphotos.DESCRIBE)
			if read is None:
				return
		if found.kind == chatphotos.FIND:
			self._photosFind(found, read, task, record, show)
		elif found.save is not None:
			if found.alt:
				say("\n" + chatphotos.NEVER_IN_PHOTOS)
			show("\n")
			self._photosSave(found.save, read, task, message, show, turn)

	def _photosListed(self, found, task, say):
		"""(what they are called, the folder or "", [(name, path, the attached item or None)], the Listing) of the photos a
		message means, or None where there are none (said)."""
		if found.where == chatphotos.ATTACHED:
			pictures = [item for item in self.files if getattr(item.doc, "kind", "") == chatpics.PICTURE]
			if not pictures:
				say(chatphotos.NO_PICTURES)
				return None
			listing = chatphotos.Listing()
			listing.photos = [item.path for item in pictures]
			return chatphotos.ATTACHED_SUBJECT, "", [(item.name, item.path, item) for item in pictures], listing
		path = self._folderPath(found.folderWish(), task, say)
		if not path:
			return None
		subject = chatfolder.subjectText(found.where, path, self._ownFolders())
		subject = subject[:1].lower() + subject[1:]
		task.activity = "listing the photos of a folder"
		listing = chatphotos.listPhotos(path, found.deep, stop=task.cancel)
		task.check()
		if not listing.photos:
			said = [chatphotos.NO_PHOTOS.format(subject=subject[:1].upper() + subject[1:])]
			if listing.skipped:
				said.append("Left out, a kind of picture VisionClaw cannot open: " + chatfolder._joined(
					[name for name, _why in listing.skipped[:chatfolder.NAMED_SKIPS]]) + ".")
			say(" ".join(said))
			return None
		entries = [(file[len(path) + 1:] if file.startswith(path + os.sep) else os.path.basename(file), file, None)
			for file in listing.photos]
		return subject, path, entries, listing

	def _photosDescribe(self, subject, path, entries, listing, task, record, show, showEach):
		"""Each photo described by the chat's model, one at a time, with progress; the user asked first where it is long.
		Kept in the chat's memory (self.photos) and returned as a chatphotos.PhotoRead; None where nothing was described
		(said). Escape keeps what was described and says how many."""
		from .chattools import noModel
		with contextlib.ExitStack() as stack:
			llm, chosen = self._accessModel(stack, task, record)
			if llm is None:
				show(noModel(), asIs=True)
				return None
			if PICTURES not in loadedInputs(chosen):
				show(chatpics.cannotSee(chosen, self._seeing()), asIs=True)
				return None
			readRate, writeRate = self._rates()
			seconds = chatphotos.estimate(len(entries), readRate, writeRate)
			start = chatphotos.startText(subject, listing, seconds, measured=bool(readRate and writeRate), count=len(entries))
			if seconds > chatphotos.ASK_SECONDS:
				if self._ask(chatphotos.askText(start), [chatphotos.YES, chatphotos.NO], task) != 0:
					show(chatphotos.NOT_DONE, asIs=True)
					return None
			task.check()
			if showEach:
				show(f"# {chatphotos.headingText(subject)}\n\n")
			show(start + "\n", asIs=True)
			photos, total = [], len(entries)
			try:
				for number, (name, file, item) in enumerate(entries, 1):
					task.check()
					task.activity = chatphotos.progressText(number, total, name)
					photo = self._describePhoto(name, file, item, llm, task)
					photos.append(photo)
					if showEach:
						show(f"\n## {name}\n\n")
						show(chatphotos.photoText(photo) + "\n", asIs=True)
			except taskModule.Cancelled:
				if photos:
					self.photos = chatphotos.PhotoRead(subject, path, photos, listing, whole=False)
				said = chatphotos.doneText(self.photos, len(photos), total)
				show("\n" + said + "\n", asIs=True)
				self.speak(said)
				raise
		read = chatphotos.PhotoRead(subject, path, photos, listing)
		self.photos = read
		if showEach:
			show("\n" + chatphotos.doneText(read, total, total) + "\n", asIs=True)
		return read

	def _describePhoto(self, name, path, item, llm, task):
		"""One photo described: its caption by the model that sees, with the words OCR read in it; when it was taken from its
		own facts."""
		from .engine import EngineError, prepareImage
		try:
			doc = item.doc if item is not None else chatpics.readPicture(path, name=name)
			image = chatpics.imageOf(chatdocs.Attached(path, doc, 0))
		except documentsModule.DocumentError as e:
			return chatphotos.Photo(name, path, problem=chatphotos.UNREADABLE_PHOTO.format(why=str(e)))
		taken = doc.info.get("taken", "") if isinstance(doc.info, dict) else ""
		lines = self._ocrLines(image, task)
		read = chatpics.ocrText(lines).strip() if lines else ""
		jpeg = prepareImage(image, self.pictureSide)
		task.check()
		try:
			answer = llm.text(VISION, prompts.seeing() + "\n" + chatphotos.CAPTION_SYSTEM, chatphotos.captionQuestion(read),
				maxTokens=chatphotos.CAPTION_TOKENS, image=jpeg, exact=bool(read))
		except (LLMError, EngineError):
			answer = ""
		return chatphotos.Photo(name, path, chatphotos.checkedCaption(answer), taken, read)

	def _photosFind(self, found, read, task, record, show):
		"""A photo found among the captions: by plain code first; where it finds none, the chat's model chooses among the
		captions in one small form, said as its choice; never the very smallest models, and never who a person is."""
		indices = chatphotos.matches(read.photos, found.words)
		byModel = False
		if not indices and not chatphotos.aboutWho(found.words) and read.photos:
			with contextlib.ExitStack() as stack:
				llm, chosen = self._accessModel(stack, task, record)
				if llm is not None and reading.tierOf(chosen) != reading.TINY:
					task.check()
					try:
						answer = llm.json(VISION, prompts.IDENTITY + "\n" + chatphotos.CHOOSE_SYSTEM, chatphotos.chooseQuestion(
							read.photos, found.words), chatphotos.chooseSchema(len(read.photos)), maxTokens=chatphotos.CHOOSE_TOKENS)
					except LLMError:
						answer = {}
					indices = [index for index in chatphotos.chosen(answer, len(read.photos)) if not read.photos[index].problem]
					byModel = bool(indices)
		show(chatphotos.findText(read, found.words, indices, byModel), asIs=True)

	def _photosSave(self, save, read, task, message, show, turn):
		"""The captions saved with Phase 7a's turn as a new file: a table with its header row, asked first, never over a file,
		read back, on the list of changes. No photo is changed."""
		try:
			day = self.today() if callable(self.today) else self.today
			today = f"{day:%B} {day.day}, {day.year}" if day else ""
		except Exception:
			today = ""
		self._saveTurn(save, task, message, show, turn, source=(chatphotos.saveBlocks(read, today), chatphotos.saveWhat(read),
			chatphotos.saveName(read)))


class _SendTurn:
	"""Group 8b, idea 14: the chat's answer sent to a program. A mixin of the chat's Session, beside More (see sendTurn)."""

	def sendTurn(self, found, task, record, message, show, turn):
		"""The chat's answer typed into the program that was in front when the chat was opened, as the user's own message
		asked (claw/chatsend.wish): the answer made plain by plain code, the program checked against what the message names,
		gone to, and the text typed by VisionClaw's own type_text, run through the orchestrator's tools, so that its checks
		before the step, its question (asked whatever the settings say, beginning with where the text is from) and its
		read-back apply; then back in the chat, however it ended. Nothing of it is written to VisionClaw's log."""

		def say(text):
			show(text, asIs=True)

		task.activity = "typing the answer into a program"
		# Every turn of this idea is marked as one, so that what it says is never taken for an answer to type.
		turn.forModel = chatsend.nothingText("it was asked to type an answer into a program")
		answer = chatsend.answerOf(self.conversation.turns, found.which, current=turn)
		if not answer:
			earlier = found.which == chatsend.BEFORE and chatsend.answerOf(self.conversation.turns, chatsend.LAST, current=turn)
			say(chatsend.NO_EARLIER if earlier else chatsend.NO_ANSWER)
			return
		text, why = chatsend.partOf(answer, found.part, found.number)
		if not text:
			say(why or chatsend.NO_ANSWER)
			return
		if len(text) > chatsend.MAX_CHARS:
			say(chatsend.tooLongText(text))
			return
		window = self._window()
		if window is None or window.get("own"):
			say(chatdo.NO_WINDOW)
			turn.forModel = chatsend.nothingText("no program was in front when the chat opened")
			return
		mismatch = chatsend.fits(found.target, window)
		if mismatch:
			say(mismatch)
			return
		registry = self._registry()
		if registry is None:
			say(chatsend.CANNOT_TYPE)
			return
		name = chatdo.windowName(window)

		def tell(line):
			# Shown, and spoken by VisionClaw's own voice: going to a window and back is no part of the answer.
			say(line + "\n")
			try:
				self.speak(line)
			except Exception:
				pass

		tell(chatdo.SWITCHING.format(name=name))
		try:
			there = bool(self.switchTo(window, task.cancel)) if self.switchTo is not None else False
		except Exception:
			there = False
		task.check()
		if not there:
			say(chatdo.GONE.format(name=name))
			turn.forModel = chatsend.nothingText(f"the window {name} could not be brought to the front")
			return
		job = taskModule.Task(message)
		# One stop for both: Escape in the chat, NVDA+Alt+X and Stop stop the typing too.
		job.cancel = task.cancel
		job.fromChat = True
		# Where the text is from: type_text's question begins with it, and is asked whatever the settings say.
		job.typedLead = chatsend.leadText(found.which)
		job.statusJob = getattr(self, "_job", None)
		plugin = self.plugin
		was = getattr(plugin, "clawTask", None)
		plugin.clawTask = job
		self.acting = job
		worked, said = False, ""
		try:
			worked, said = registry.call(job, "type_text", {"text": text, "asked": message})
		finally:
			self.acting = None
			plugin.clawTask = was
			try:
				back = bool(self.comeBack()) if self.comeBack is not None else False
			except Exception:
				back = False
			tell(chatdo.BACK if back else chatdo.NOT_BACK)
		task.check()
		if chatsend.saidNo(said):
			say(chatsend.NOT_TYPED)
			turn.forModel = chatsend.nothingText("the user said no to the question before typing")
			return
		if not worked or not str(said or "").startswith("Typed:"):
			say(str(said or "").strip() or "Nothing was typed.")
			turn.forModel = chatsend.nothingText(f"typing into {name} did not work")
			return
		say(chatsend.doneText(name, text, said, found))
		turn.forModel = chatsend.forModelText(name, found.which)


class _SureTurn:
	"""Group 8b, idea 17: "are you sure?". A mixin of the chat's Session, beside More. self.basis is what the last answer was
	taken from (chatsure.Basis), kept in memory with the chat and gone with it."""

	def fileBasis(self, turn, question, files):
		"""An answer taken from attached files: every passage of them, each with its place."""
		files = list(files)
		many = len(files) > 1
		name = files[0].name if len(files) == 1 else chatdocs._joined([item.name for item in files]) if len(files) <= 3 \
			else f"the {len(files)} files"
		def sources():
			found = []
			for item in files:
				# A heading or a title that says something ("Lease for the flat at 12 Mill Lane") is read too.
				found += [chatsure.Source("in a heading" + (f" of {item.name}" if many else ""), text) for text in dict.fromkeys(
					" ".join(block.text.split()) for block in item.doc.of(modelModule.HEADING)) if len(chatsure.telling(text)) >= 3]
				found += [chatsure.Source(chatdocs.placeWords(item, piece.address, many), piece.text) for piece in item.pieces]
			return found

		return chatsure.Basis(chatsure.FILES, turn, question, name, sources=sources)

	def webBasis(self, turn, question, found):
		"""An answer taken from the pages a search read: their text as it was read."""
		return chatsure.Basis(chatsure.WEB, turn, question, "the pages read for it", sources=lambda: [
			chatsure.Source(page.site, piece.text) for page in found.pages for piece in websearch.pieces(page)])

	def plainBasis(self, turn, question, name="", again=None):
		"""An answer plain code gave: worked out again, or read as it stands."""
		return chatsure.Basis(chatsure.PLAIN, turn, question, name, again=again)

	def toldBasis(self, turn, question, text):
		return chatsure.Basis(chatsure.TOLD, turn, question, text)

	def pictureBasis(self, turn, question, target):
		return chatsure.Basis(chatsure.PICTURE, turn, question, chatpics.where(target), target=target)

	def sureTurn(self, found, task, record, show, turn):
		"""The last answer looked up again in what it was taken from (claw/chatsure.py): its parts one at a time, by plain code
		where it can tell, else by the chat's model in one small form for each; then what was found, with the source's own
		words. Nothing is changed, and nothing goes online: pages of the web are looked up as they were read. Escape says what
		was found so far."""
		basis = found.basis
		task.activity = "looking the answer up again"

		def say(text):
			show(text, asIs=True)
			turn.forModel = chatsure.forModelText(text)

		if basis.kind == chatsure.TOLD:
			say(basis.name)
		elif basis.kind == chatsure.OWN:
			say(chatsure.ownText(basis))
		elif basis.kind == chatsure.PLAIN:
			say(chatsure.plainText(basis, basis.again() if basis.again is not None else None))
		elif basis.kind == chatsure.PICTURE:
			self._surePicture(basis, task, record, say)
		else:
			self._sureSources(basis, task, record, say)

	def _sureParts(self, basis, parts, asks, ask, most, task, say):
		"""Each part of parts that asks(part) says is for the model, put to it by ask(number in parts); at most most of them,
		the others taken away and counted; then the report. parts is changed."""
		waiting = [number for number, part in enumerate(parts) if asks(part)]
		left = set(waiting[most:])
		done = set(range(len(parts))) - set(waiting)
		try:
			for at, number in enumerate(waiting[:most], 1):
				task.check()
				task.activity = chatsure.stateText(at, min(len(waiting), most))
				parts[number] = ask(number)
				task.check()
				done.add(number)
		except taskModule.Cancelled:
			kept = [part for number, part in enumerate(parts) if number in done]
			say(chatsure.report(basis, kept, stopped=True))
			raise
		kept = [part for number, part in enumerate(parts) if number not in left]
		say(chatsure.report(basis, kept, left=len(left)))
		return kept

	def _sureSources(self, basis, task, record, say):
		"""An answer taken from files or pages."""
		sources = basis.sources()
		every = chatsure.lines(sources)
		texts = chatsure.claims(basis.text())
		parts = [chatsure.look(text, sources, every) for text in texts]
		kept = parts
		if any(part.verdict == chatsure.NEAR for part in parts):
			with contextlib.ExitStack() as stack:
				llm, chosen = self._accessModel(stack, task, record)
				if llm is None or reading.tierOf(chosen) == reading.TINY:
					# The very smallest models are not asked: the closest words are said, and the user judges.
					say(chatsure.report(basis, parts))
				else:
					chars = chatModule.filesShare(reading.CHAT_PASSAGES, llm.ceiling(VISION), chosen)

					def ask(number):
						shown = chatsure.linesFor(texts[number], every, chars)
						if not shown:
							# No line of a long source shares a word with it.
							return chatsure.Part(texts[number], chatsure.NO)
						try:
							answer = llm.json(VISION, prompts.IDENTITY + "\n" + chatsure.SYSTEM, chatsure.question(
								texts[number], shown, basis.question, texts[number - 1] if number else ""), chatsure.schema(shown),
								maxTokens=chatsure.TOKENS)
						except LLMError:
							answer = None
						return chatsure.withModel(parts[number], answer, shown)

					kept = self._sureParts(
						basis, parts, lambda part: part.verdict == chatsure.NEAR, ask, chatsure.MAX_ASKED, task, say)
		else:
			say(chatsure.report(basis, parts))
		self.sources = chatsure.evidence(kept)

	def _surePicture(self, basis, task, record, say):
		"""An answer about a picture: the picture is looked at again for each part, with the words OCR read in it."""
		from .chattools import noModel
		from .engine import prepareImage
		texts = chatsure.claims(basis.text())
		parts = [chatsure.Part(text) for text in texts]
		if not parts:
			say(chatsure.report(basis, parts))
			return
		with contextlib.ExitStack() as stack:
			llm, chosen = self._accessModel(stack, task, record)
			if llm is None:
				say(noModel())
				return
			if PICTURES not in loadedInputs(chosen):
				say(chatpics.cannotSee(chosen, self._seeing()))
				return
			try:
				jpeg = prepareImage(self._targetImage(basis.target, task), self.pictureSide)
				read = self._readIn(basis.target, task, record) or ""
			except documentsModule.DocumentError as e:
				say(str(e))
				return

			def ask(number):
				try:
					answer = llm.json(VISION, prompts.IDENTITY + "\n" + chatsure.PICTURE_SYSTEM, chatsure.pictureQuestion(
						texts[number], read, texts[number - 1] if number else ""), chatsure.PICTURE_SCHEMA,
						maxTokens=chatsure.TOKENS, image=jpeg)
				except LLMError:
					answer = None
				return chatsure.withPicture(parts[number], answer)

			self._sureParts(basis, parts, lambda part: True, ask, chatsure.MAX_SEEN, task, say)


class _ExportTurn:
	"""Group 8b, idea 18: the whole chat saved as a document. A mixin of the chat's Session, beside More."""

	def exportTurn(self, found, task, message, show, turn):
		"""The whole chat, without this request, as a new document (claw/chatexport.py), through Phase 7a's turn: the user
		asked first, never over a file, read back, on the list of changes. No model is asked."""
		conversation = self.conversation
		turns = [one for one in conversation.turns if one is not turn]
		if turns and turns[-1].role == chatModule.YOU:
			turns = turns[:-1]
		today = datetime.date.today()
		title = chatexport.titleOf(conversation)
		blocks = chatexport.blocks(turns, title, paper.today(today.year, today.month, today.day),
			getattr(conversation, "modelName", "") or "")
		if not blocks:
			show(chatexport.NOTHING, asIs=True)
			turn.forModel = chatsave.notSavedText("there was nothing in the chat to save")
			return
		self._saveTurn(found, task, message, show, turn,
			source=(blocks, chatexport.whatText(turns), writeModule.cleanName(title) or "VisionClaw chat"))


class _PrivateChat:
	"""Group 8b, idea 19: a private chat (claw/chatprivate.py). One switch: the chat is never offered to be saved, and what
	VisionClaw wrote down about it goes when it ends. A mixin of the chat's Session, beside More."""

	# Whether the chat is private; the switch stays on for the next chat of the window, and is off once the window is closed.
	private = False
	# The places a private chat keeps in memory (bookplaces.Private), and, for an ordinary one made private later, each book's
	# place as it was before the chat: {sha256: (the book, its former place or None)}.
	_privatePlaces = None

	def _quiet(self):
		"""What every thread of the chat enters: nothing goes into VisionClaw's log, and a private chat's traces are held back."""
		return debuglog.quiet(private=self.private)

	def _privateStores(self):
		return chatprivate.Stores(self.plugin.dataDir, getattr(self.plugin, "changes", None))

	def _begin(self):
		"""A chat begins: what it writes down from now on is its own."""
		self.began, self._placed, self._privatePlaces = chatprivate.now(), {}, None

	def setPrivate(self, on):
		"""The switch: the sentence to say."""
		saved = self.conversation.path is not None
		if bool(on) == self.private:
			return chatprivate.onText(saved, already=True) if on else chatprivate.ALREADY_OFF
		stores = self._privateStores()
		if on:
			self.private = True
			stores.hold(self.began)
			for book, former in self._placed.values():
				self.bookPlaces(kept=True).putBack(book, former)
			self._placed = {}
			thread = self.thread
			if thread is not None and thread.is_alive():
				# An answer that was begun before: what it writes down until it ends is held back once it has.
				def later(began=self.began):
					thread.join(600)
					if self.private and self.began == began:
						stores.hold(began)
				threading.Thread(target=later, name="visionClaw-chat-private", daemon=True).start()
			return chatprivate.onText(saved)
		places = self._privatePlaces
		self.private, self._privatePlaces = False, None
		stores.release()
		if places is not None:
			kept = self.bookPlaces()
			for one in places.places:
				# As it was before this chat, for the chat made private once more.
				former = kept.of(one.data())
				if former is not one:
					self._placed.setdefault(one.sha256, (one.data(), former))
			kept.places = list(places.places)
			try:
				kept._write()
			except OSError:
				pass
		return chatprivate.OFF_TEXT

	def forgetPrivate(self):
		"""The private chat ends: what was held back goes, now and once more when its last thread has ended. How many of its
		changes still stand on the computer."""
		def request():
			# The last request, kept in memory for NVDA+Alt+P and "Continue in chat", is the chat's own.
			task = getattr(self.plugin, "clawTask", None)
			if task is not None and getattr(task, "fromChat", False) and task.finished:
				self.plugin.clawTask = None
		return chatprivate.forgetAfter(self._privateStores(), self.thread, self.began, more=request)

	def leavePrivate(self):
		"""The window closes on a private chat: it is forgotten, its words in memory too, and the switch is off again. How many
		of its changes still stand."""
		stood = self.newChat()
		if self.project is not None:
			# A project opened in a private chat is left with it; the project itself stays as the user made it.
			self._projectLeft()
		self.private = False
		return stood

	def askSearch(self, web, query, engine, task):
		"""In a private chat, a search the user's own words did not ask for is asked about first: whether to search."""
		if not self.private or web.reason == websearch.SAID:
			return True
		return self._ask(chatprivate.searchQuestion(query, websearch.engineName(engine)), [chatprivate.SEARCH, chatprivate.NO_SEARCH],
			task) == 0


class More(_PhotosTurn, _SendTurn, _SureTurn, _ExportTurn, _PrivateChat):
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
		if existing is None and len(self.files) >= self.fileLimit():
			show(chatdocs.attachProblem(chatfront.frontWords(info), self.files, self.fileLimit()), asIs=True)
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
			# What can be asked about it (idea 16), where the message asked nothing more of it.
			hint = self._hintAfter([item])
			if hint:
				show(hint + "\n", asIs=True)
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
		if len(self.files) >= self.fileLimit():
			say(chatdocs.attachProblem(path, self.files, self.fileLimit()), "too many files are attached")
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

	# --- Idea 10: books, e-mails and zips ---

	def bookPlaces(self, kept=False):
		"""Where the reader was in each book (claw/bookplaces.py), a file of its own in VisionClaw's data folder, read once. In a
		private chat (idea 19), its own places are in memory only; kept: the file's, whatever the chat is."""
		places = getattr(self, "_bookPlaces", None)
		if places is None:
			places = bookplaces.Places(os.path.join(self.plugin.dataDir, bookplaces.FILE))
			self._bookPlaces = places
		if not self.private or kept:
			return places
		if self._privatePlaces is None:
			self._privatePlaces = bookplaces.Private(places)
		return self._privatePlaces

	def placeNames(self):
		"""The names of the books whose place is kept, for the router."""
		try:
			return self.bookPlaces().names()
		except Exception:
			return []

	def attachedSentence(self, item, task):
		"""The sentence said when a file is attached; for an EPUB book, what tells it again is worked out (its name, size and
		SHA-256, never its words) and where the reader was in it is said."""
		if not chatkinds.isKind(item):
			return chatdocs.attachedText(item)
		place = how = None
		if bookplaces.isBook(item):
			try:
				item.bookId = bookplaces.identity(item.path, task.cancel)
				place, how = self.bookPlaces().find(item.bookId)
			except Exception:
				item.bookId = None
			if getattr(self, "_placeQuiet", False):
				place = None
		return chatkinds.attachedText(item, place, how)

	def keepPlace(self, reading, asked=False):
		"""After a piece of a book is read aloud: where the next piece begins is kept as the reader's place. asked: the user's
		own message asks for it, so it is kept in a private chat too."""
		item = getattr(reading, "item", None)
		if item is None or not bookplaces.isBook(item) or not getattr(item, "bookId", None):
			return
		position = chatdocs.positionOf(reading)
		if position is None:
			return
		try:
			today = self.today() if callable(self.today) else self.today
			if asked and self.private:
				self.bookPlaces(kept=True).keep(item.bookId, position[0], position[1], len(item.doc.blocks), today)
			places = self.bookPlaces()
			if not self.private and not asked:
				# As it was before this chat, for the chat made private later.
				self._placed.setdefault(item.bookId["sha256"], (item.bookId, places.of(item.bookId)))
			places.keep(item.bookId, position[0], position[1], len(item.doc.blocks), today)
		except Exception:
			# Keeping a place is no fault of the turn.
			pass

	def _heard(self, item):
		"""The index of the stretch of a book heard last (chatkinds.unitHeard), or None where nothing of it was heard."""
		reading = self.reading
		if reading is not None and getattr(reading, "item", None) is item and reading.at and reading.starts:
			block, char = reading.starts[reading.at - 1]
			return chaptersModule.unitAt(item.doc, block)
		place = self._placeOf(item)[0]
		if place is None:
			return None
		return chatkinds.unitHeard(item.doc, place.block, place.char)

	def _placeOf(self, item):
		"""(the place kept for an attached book, how it was found), or (None, None)."""
		book = getattr(item, "bookId", None)
		if not book:
			return None, None
		try:
			return self.bookPlaces().find(book)
		except Exception:
			return None, None

	def _readOn(self, text, reading, item, show, turn):
		"""A book read aloud from a place: its first piece shown, the rest kept for "next", the place kept."""
		show(text, asIs=True)
		if reading is None:
			return
		self.reading = reading if not reading.done() else None
		self.sources = [(reading.place, chatdocs.readText(reading.blocks))]
		self.keepPlace(reading)
		turn.forModel = chatdocs.readForModel(item, reading)

	def kindsStart(self, found, task, message, show, turn):
		"""What a message asks of a book, an e-mail or a zip (Group 8b, idea 10), answered by plain code: where the reader
		was in a book, reading on from there, the places kept, forgetting them, the next or the previous chapter, who wrote
		it; an e-mail's sender, date, subject and attachments; what is in a zip. Nothing is opened or unpacked and no model is
		asked. Returns None: everything is said here."""

		def say(text, note=""):
			# A fact plain code read from the file goes back to the model as it was said; what is about VisionClaw's own
			# doings (a place kept, forgotten) as VisionClaw's note.
			show(text, asIs=True)
			turn.forModel = f"(VisionClaw said {note}.)" if note else ""

		kind, item = found.kind, found.item
		places = self.bookPlaces()
		if kind == chatkinds.WHERE:
			if item is not None:
				place, how = self._placeOf(item)
				say(chatkinds.whereText(item, place, how), f"where you were in {item.name}")
				return None
			kept = places.named(found.name) if found.name else places.all()
			if not kept:
				say(chatkinds.notKeptText(found.name) if found.name else chatkinds.placesText([]), "no place is kept")
				return None
			say(chatkinds.whereText(None, kept[0], others=0 if found.name else len(kept) - 1), f"where you were in {kept[0].name}")
			return None
		if kind == chatkinds.RESUME:
			return self._resume(found, task, show, turn, say)
		if kind == chatkinds.KEEP:
			reading = self.reading
			if reading is not None and getattr(reading, "item", None) is item:
				self.keepPlace(reading, asked=True)
			place = self._placeOf(item)[0]
			say(chatkinds.keepText(item, place, True), f"where your place in {item.name} is kept")
			return None
		if kind == chatkinds.PLACES:
			say(chatkinds.placesText(places.all(), self.files), "which books your place is kept in")
			return None
		if kind == chatkinds.FORGET:
			return self._forget(found, task, say)
		if kind == chatkinds.FORGET_ALL:
			count = len(places.all())
			if not count:
				say(chatkinds.forgotAllText(0), "no place was kept")
				return None
			picked = self._ask(chatkinds.FORGET_ALL_QUESTION.format(count=count), list(chatkinds.FORGET_ALL_CHOICES), task)
			if picked != 0:
				say(chatkinds.NOTHING_FORGOTTEN, "nothing was forgotten")
				return None
			say(chatkinds.forgotAllText(places.forgetAll()), "your places in every book were forgotten")
			return None
		if kind == chatkinds.CHAPTER_STEP:
			text, reading = chatkinds.stepAnswer(item, self._heard(item), found.step)
			self._readOn(text, reading, item, show, turn)
			return None
		if kind == chatkinds.ZIP_LIST:
			text, forModel = self._plain(chatkinds.listWish(item))
			show(text, asIs=True)
			turn.forModel = forModel or f"(VisionClaw read the list of what is in {item.name}.)"
			return None
		answers = {
			chatkinds.BOOK_FACT: lambda: chatkinds.bookFact(item, found.field),
			chatkinds.MAIL_FACT: lambda: chatkinds.mailFact(item, found.field),
			chatkinds.ATTACHMENTS: lambda: chatkinds.attachmentsText(item, found.field),
			chatkinds.INSIDE: lambda: chatkinds.insideText(item),
			chatkinds.ZIP_COUNT: lambda: chatkinds.zipCountText(item),
			chatkinds.ZIP_FIND: lambda: chatkinds.zipFindText(item, found.what),
			chatkinds.ZIP_LARGEST: lambda: chatkinds.zipLargestText(item),
		}
		text = answers[kind]() if kind in answers else ""
		if text:
			self.sources = [(item.name, text)]
			say(text)
		return None

	def _resume(self, found, task, show, turn, say):
		"""Reading on from where the reader left off: in the book attached, in one named and found in the user's own
		folders (attached first), or in the book read last."""
		item = found.item
		if item is None:
			kept = self.bookPlaces().named(found.name) if found.name else self.bookPlaces().all()
			name = found.name or (kept[0].name if kept else "")
			if not name:
				say(chatkinds.NO_BOOK, "no book is attached")
				return None
			item = self._findBook(name, kept[0] if kept else None, task, say)
			if item is None:
				return None
		place, how = self._placeOf(item)
		if how == bookplaces.CHANGED:
			say(chatkinds.placeNote(item, place, how), f"{item.name} changed since it was read")
			return None
		if place is None:
			start = chaptersModule.units(item.doc)
			block = start[chatkinds.firstUnit(item.doc)].start if start else 0
			text, reading = chatkinds.resumeAnswer(item, block, 0)
			text = f"No place is kept for {item.name} yet, so it is read from its first chapter.\n" + text
		else:
			text, reading = chatkinds.resumeAnswer(item, place.block, place.char)
		self._readOn(text, reading, item, show, turn)
		return None

	def _findBook(self, name, place, task, say):
		"""A book the words name, or the one read last, found by its name in the user's own folders and attached. The
		attached item, or None (said)."""
		lowered = os.path.splitext(name.lower())[0]
		finder = getattr(self, "findFile", None)
		hits = []
		if finder is not None:
			try:
				hits = [hit for hit in finder(name, task.cancel) or () if str(hit[3]).lower().endswith(".epub")]
			except Exception:
				hits = []
		if place is not None:
			same = [hit for hit in hits if str(hit[0]).lower() == place.name.lower()]
			hits = same or hits
		exact = [hit for hit in hits if os.path.splitext(str(hit[0]).lower())[0] == lowered]
		hits = exact or hits
		if not hits:
			say(chatkinds.NOT_FOUND.format(name=name), "the book was not found")
			return None
		path = hits[0][3]
		if len(hits) > 1:
			picked = self._ask(chatkinds.SEVERAL.format(name=name),
				[f"{hit[0]}, in {hit[1]}" for hit in hits] + [chatkinds.NONE_OF_THEM], task)
			if picked is None or picked >= len(hits):
				say(chatkinds.NOT_CHOSEN, "no book was chosen")
				return None
			path = hits[picked][3]
		already = next((one for one in self.files if chatdocs._same(one.path, path)), None)
		if already is not None:
			return already
		if len(self.files) >= self.fileLimit():
			say(chatdocs.attachProblem(path, self.files, self.fileLimit()), "too many files are attached")
			return None
		self._placeQuiet = True
		try:
			said = self._attachOne(path, task)
		finally:
			self._placeQuiet = False
		item = next((one for one in self.files if chatdocs._same(one.path, path)), None)
		if item is None:
			say(said, "the book could not be attached")
			return None
		self.conversation.files = len(self.files)
		return item

	def _forget(self, found, task, say):
		"""Forgetting where the reader was in one book."""
		places = self.bookPlaces()
		item = found.item
		if item is not None:
			place = self._placeOf(item)[0]
			if place is None:
				say(chatkinds.notKeptText(item.name), "no place was kept")
				return None
			places.forget(place)
			say(chatkinds.forgotText(place), f"your place in {place.name} was forgotten")
			return None
		kept = places.named(found.name) if found.name else places.all()
		if not kept:
			say(chatkinds.notKeptText(found.name or "a book"), "no place was kept")
			return None
		place = kept[0]
		if len(kept) > 1:
			picked = self._ask(chatkinds.WHICH_PLACE, [one.name for one in kept] + [chatkinds.NONE_OF_THEM], task)
			if picked is None or picked >= len(kept):
				say(chatkinds.NOTHING_FORGOTTEN, "nothing was forgotten")
				return None
			place = kept[picked]
		places.forget(place)
		say(chatkinds.forgotText(place), f"your place in {place.name} was forgotten")
		return None

	# --- Idea 11: a document translated into a new file ---

	def _translateSource(self, found, task, say):
		"""The document a translation means: the attached one the words mean, a file the words name (attached, or found in the
		user's own folders and read), or the only one attached that can be translated; the user chooses where several are.
		None where there is none (said)."""
		if found.item is not None:
			return found.item
		if found.name:
			attached = next((item for item in self.files if item.name.lower() == found.name.lower()), None)
			if attached is not None:
				return attached
			if chatsound.isSound(found.name):
				say(chattranslate.RECORDING_FIRST.format(name=found.name), "the recording is not transcribed yet")
				return None
			finder = getattr(self, "findFile", None)
			hits = []
			if finder is not None:
				try:
					hits = [hit for hit in finder(found.name, task.cancel) or () if str(hit[0]).lower() == found.name.lower()]
				except Exception:
					hits = []
			if not hits:
				say(chattranslate.NOT_FOUND.format(name=found.name), "the file named was not found")
				return None
			path = hits[0][3]
			if len(hits) > 1:
				picked = self._ask(chattranslate.SEVERAL.format(name=found.name),
					[f"{hit[0]}, in {hit[1]}" for hit in hits] + [chattranslate.NONE_OF_THEM], task)
				if picked is None or not 0 <= picked < len(hits):
					say(chattranslate.NOT_CHOSEN, "the user chose no file")
					return None
				path = hits[picked][3]
			name = os.path.basename(path)
			if not chattranslate.translatable(name):
				say(chattranslate.NOT_TRANSLATABLE.format(name=name), "it is no document")
				return None
			task.activity = f"reading {name}"
			item, why = self._readFolderFile(path, task)
			if item is None:
				say((chattranslate.LOCKED if why == chatfolder.LOCKED else chattranslate.UNREADABLE).format(name=name, why=why),
					"the file could not be read")
			return item
		can = [item for item in self.files if chattranslate.translatable(item)]
		if not can:
			if self.files:
				say(chattranslate.NOT_TRANSLATABLE.format(name=self.files[-1].name), "no document is attached")
			else:
				say(chattranslate.NO_SOURCE, "no document is attached")
			return None
		if len(can) == 1:
			return can[0]
		picked = self._ask(chattranslate.WHICH, [item.name for item in can] + [chattranslate.NONE_OF_THEM], task)
		if picked is None or not 0 <= picked < len(can):
			say(chattranslate.NOT_CHOSEN, "the user chose no file")
			return None
		return can[picked]

	def _translateLanguage(self, found, item, task, say):
		"""The language translated into: the one the words name, else typed in answer to a question. None where none (said)."""
		if found.to is not None:
			return found.to
		typed = self._askText(chattranslate.ASK_LANGUAGE.format(name=item.name), task)
		if typed is None or not typed.strip():
			say(chattranslate.NO_LANGUAGE, "no language was given")
			return None
		target = chattranslate.languageOf(typed) or chattranslate.languageIn(typed)
		if target is None:
			say(chattranslate.UNKNOWN_LANGUAGE.format(typed=" ".join(typed.split())), "the language typed is not known")
		return target

	def _translateWhich(self, found, doc, item, notes, say):
		"""(pages, slides, chapter range) of the document translated, as the words ask; None where they ask for what is not
		there (said). What cannot be told (pages of a document that has none) is said among notes and the whole translated."""
		pages = slides = chapter = None
		if found.pages:
			total = int(doc.info.get("pages") or 0) if isinstance(doc.info, dict) else 0
			if not total or not any(block.address.page for block in doc.blocks):
				notes.append(chattranslate.NO_PAGES_KNOWN)
			elif found.pages[0] > total or found.pages[1] > total:
				say(chattranslate.NO_PAGES.format(name=item.name, count=chatscan.pagesWords(total)), "those pages are not there")
				return None
			else:
				pages = found.pages
		if found.slides:
			total = len(doc.info.get("slides") or ()) if isinstance(doc.info, dict) else 0
			if total and (found.slides[0] > total or found.slides[1] > total):
				count = "1 slide" if total == 1 else f"{total} slides"
				say(chattranslate.NO_SLIDES.format(name=item.name, count=count), "those slides are not there")
				return None
			slides = found.slides if total else None
		if found.chapter:
			entry = chaptersModule.byNumber(doc, found.chapter)
			if entry is None:
				say(chattranslate.NO_CHAPTER.format(number=found.chapter, name=item.name), "that chapter is not there")
				return None
			chapter = chaptersModule.rangeOf(doc, entry)
		return pages, slides, chapter

	def _translatePart(self, llm, system, part, target, source, common, task):
		"""One part translated by the model and held against the original by plain code (chattranslate.problems); asked once
		more where it does not hold, naming what was wrong. (the translation, its problems); a part the model did not translate
		keeps the original's words."""

		def ask(question):
			try:
				answer = llm.text(VISION, system, question, maxTokens=chattranslate.tokensFor(part.text), exact=True)
			except LLMError:
				answer = ""
			cleaned = chattranslate.cleanTranslation(answer, part.text, target)
			return cleaned, chattranslate.problems(part.text, cleaned, target, source, common, part.kind)

		translated, found = ask(chattranslate.question(part, target))
		if found:
			task.check()
			again, foundAgain = ask(chattranslate.againQuestion(part, target, found))
			if not chattranslate.unusable(foundAgain) and (chattranslate.unusable(found) or
					chattranslate.better(foundAgain, found)):
				translated, found = again, foundAgain
		if chattranslate.unusable(found):
			return part.text, [(chattranslate.KEPT, [])]
		return translated, found

	def translateTurn(self, found, task, record, message, show, turn):
		"""A document translated into a new file, as the user's own message asked (claw/chattranslate.wish): asked about first,
		translated a part at a time by the chat's model, each part held against the original by plain code, written with Phase
		7a's writer beside the original and never over a file, read back and put on the list of changes. The original is never
		changed. Everything said is plain code's; the model only translates."""

		def say(text, note):
			show(text, asIs=True)
			turn.forModel = chattranslate.notMadeText(note)

		task.activity = "translating a document"
		if found.unsupported:
			say(chattranslate.cannotText(found.unsupported), f"it cannot make a {found.unsupported} file")
			return
		item = self._translateSource(found, task, say)
		if item is None:
			return
		task.check()
		target = self._translateLanguage(found, item, task, say)
		if target is None:
			return
		doc = item.doc
		notes = []
		which = self._translateWhich(found, doc, item, notes, say)
		if which is None:
			return
		pages, slides, chapter = which
		chosenPart = chattranslate.whichText(pages, slides, found.chapter if chapter else None)
		source = found.source or chattranslate.documentLanguage(doc)
		if chattranslate.same(source, target):
			notes.append(chattranslate.SAME_LANGUAGE.format(language=source.name))
		plan = chattranslate.plan(doc, pages, slides, chapter)
		if not plan.count():
			say(chattranslate.NOTHING_IN_IT.format(name=item.name), "it has no words to translate")
			return
		if plan.count() > chattranslate.MAX_PARTS:
			say(chattranslate.TOO_MANY.format(name=item.name, count=plan.count(), most=chattranslate.MAX_PARTS,
				language=target.name), "it has too many parts")
			return
		folders = self._ownFolders()
		if not folders:
			say(chattranslate.NO_FOLDERS, "the user's own folders were not found")
			return
		if found.folder or found.inside:
			wanted = chatsave.Save()
			wanted.folder, wanted.inside = found.folder, found.inside
			try:
				folder, place, _notes = chatsave.folderFor(wanted, folders, lambda question, choices: self._ask(question, choices,
					task))
			except chatsave.Refused as e:
				say(str(e).replace("Nothing was saved.", "Nothing was translated."), "the folder could not be used")
				return
		elif item.path and self._ownPlace(item.path, folders):
			folder = os.path.dirname(item.path)
			place = chatsave.placeText(folder, folders)
		else:
			folder = folders.get("documents") or ""
			place = chatsave.placeText(folder, folders) if folder else ""
			if folder:
				notes.append(chattranslate.NOT_OWN)
		if not folder or not os.path.isdir(folder):
			say(chattranslate.ONLY_OWN, "the new file has no place in the user's own folders")
			return
		stem = writeModule.cleanName(found.newName) if found.newName else ""
		stem = stem or chattranslate.stem(item.name, target)
		ending = found.ending or chattranslate.defaultEnding(item.name)
		if ending:
			path = writeModule.freePath(folder, stem, ending)
			if os.path.basename(path) != stem + ending:
				notes.append(chatsave.NUMBER_NOTE.format(taken=stem + ending, file=os.path.basename(path)))
			shown = os.path.basename(path)
		else:
			path, shown = "", stem
		if chosenPart:
			notes.append(f"Only {chosenPart} {'is' if chosenPart.split()[0] in ('page', 'slide', 'chapter') else 'are'} translated.")
		left = chattranslate.leftText(plan.left)
		if left:
			notes.append(f"Left out: {left}.")
		if plan.formulas:
			notes.append(chattranslate.FORMULAS)
		for other in found.also:
			notes.append(f"You named {other.name} too: VisionClaw translates into one language at a time, so ask again for "
				f"{other.name} once this one is made.")
		cache = getattr(item, "translations", None)
		if not isinstance(cache, dict):
			cache = {}
			try:
				item.translations = cache
			except AttributeError:
				pass
		kept = cache.setdefault((target.tag, source.tag if source is not None else ""), {})
		with contextlib.ExitStack() as stack:
			llm, chosen = self._accessModel(stack, task, record)
			if llm is None:
				say(chattranslate.NO_MODEL, "no model is ready")
				return
			modelName = displayName(chosen)
			if reading.tierOf(chosen) == reading.TINY:
				notes.append(chattranslate.TINY)
			todo = [part for part in plan.parts if part.text not in kept]
			readRate, writeRate = self._rates()
			seconds = chattranslate.estimate(todo, readRate, writeRate)
			if len(todo) < plan.count():
				notes.append(f"{plan.count() - len(todo)} of its parts were translated before, when it stopped, and are not "
					"asked again.")
			question = chattranslate.questionText(item.name, target, source, shown, place, ending, plan.count(), seconds, notes)
			choices = chattranslate.choicesFor(ending)
			picked = self._ask(question, choices, task)
			if picked is None or not 0 <= picked < len(choices) - 1:
				say(chattranslate.NOT_MADE, "the user said no")
				return
			if not ending:
				ending = chattranslate.OFFERED[picked]
				path = writeModule.freePath(folder, stem, ending)
			task.check()
			system = prompts.IDENTITY + "\n" + chattranslate.system(target, source if not chattranslate.same(source, target)
				else None)
			common = chattranslate.commonWords(doc)
			done, total, now = {}, len(plan.parts), [0]
			try:
				for number, part in enumerate(plan.parts, 1):
					if part.text in kept:
						done[part.text] = kept[part.text]
						continue
					task.check()
					task.activity = f"translating part {number} of {total}"
					got = self._translatePart(llm, system, part, target, source, common, task)
					kept[part.text] = done[part.text] = got
					now[0] += 1
			except taskModule.Cancelled:
				stopped = chattranslate.stoppedText(len([one for one in plan.parts if one.text in kept]), total,
					kept=item in self.files)
				show(stopped, asIs=True)
				self.speak(stopped)
				turn.forModel = chattranslate.notMadeText("the user stopped it")
				raise
		checks = []
		for part in plan.parts:
			translated, problems = done.get(part.text, (part.text, []))
			if problems:
				checks.append(chattranslate.Check(part.where, chattranslate.startOf(translated), problems))
		today = datetime.date.today() if not callable(getattr(self, "today", None)) else self.today()
		note = chattranslate.noteText(item.name, target, source, modelName, paper.today(today.year, today.month, today.day),
			chosenPart)
		blocks = chattranslate.blocksFor(doc, plan, done, ending, note, checks, writeModule.language(self._languageNow()))
		title = writeModule.titleOf(writeModule.tidy(chattranslate.bodyBlocks(doc, plan.chosen, done)), stem)
		task.check()
		try:
			made = writeModule.build(ending, blocks, title=title, language=target.tag)
		except writeModule.NothingToWrite:
			say(chattranslate.NOTHING_IN_IT.format(name=item.name), "nothing could be written")
			return
		folders = self._ownFolders()
		try:
			if not self._ownPlace(path, folders):
				raise OSError(chattranslate.ONLY_OWN)
			try:
				writeModule.save(path, made.data)
			except FileExistsError:
				# Made by something else between the question and now: the next free name, never over it.
				path = writeModule.freePath(folder, stem, ending)
				writeModule.save(path, made.data)
		except OSError as e:
			reason = str(e).strip() or type(e).__name__
			say(chattranslate.NOT_WRITTEN.format(reason=reason), "it could not be written")
			return
		file = os.path.basename(path)
		same, readSaid = chatsave.readBack(path, ending, blocks, title, made)
		recorded = self._recordSaved(path, ending, place, message, made.data)
		counts = chatsave.counts(ending, blocks, made)
		after = list(made.said or ())
		if ending == ".csv":
			after.append(chattranslate.CSV_NOTE)
		show(chattranslate.doneText(file, place, ending, item.name, target, counts, readSaid, plan.count(), checks, modelName,
			left=left, notes=after, undo=recorded), asIs=True)
		turn.forModel = chattranslate.forModelText(item.name, target, file, place)
		self.lastSaved = {"path": path, "file": file, "place": place, "turn": turn}

	# --- Study mode (Group 8b, idea 12) ---

	def studyTurn(self, found, task, record, message, show, turn):
		"""Study mode, as the user's own message asked (claw/chatstudy.wish): questions or flash cards made from a document by
		plain code and asked one at a time; each answer checked against the document's own words by plain code where it can,
		and only where it cannot by the chat's model, whose sentence is said as the model's; the model also words a question
		plain code cannot word. Nothing is kept unless the user says to save it, and then as a new file with Phase 7a's writer.
		The words the turn says go back to the model as they were said."""

		def say(text):
			show(text, asIs=True)

		task.activity = "study mode"
		with contextlib.ExitStack() as stack:
			model = _StudyModel(self, stack, task, record)
			kind = found.kind
			if kind in (chatstudy.START, chatstudy.LIST):
				self._studyStart(found, task, model, say, message, show, turn)
				return
			study = self.study
			if study is None:
				say(chatstudy.NO_STUDY)
				return
			if kind == chatstudy.SAVE:
				self._studySave(found, study, task, message, show, turn)
				if study.asking():
					turn.added = chatstudy.waitingText(study)
				return
			if kind == chatstudy.SCORE:
				said = chatstudy.scoreText(study)
				say(said + ("\n\n" + chatstudy.askText(study) if study.asking() else ""))
				return
			if kind in (chatstudy.MISSED, chatstudy.AGAIN):
				which = study.missed() if kind == chatstudy.MISSED else list(range(len(study.cards)))
				if not which:
					say(chatstudy.NOTHING_MISSED)
					return
				study.again(which)
				self._studyWord(study, study.current(), model, task)
				say(chatstudy.roundText(study, study.item.name))
				return
			if kind == chatstudy.COUNT:
				last = study.lastCard()
				if last is None:
					say(chatstudy.NOT_ASKING if not study.asking() else chatstudy.askText(study))
					return
				last.result = chatstudy.RIGHT
				say(chatstudy.countedText(study))
				return
			if kind == chatstudy.WHERE:
				say(chatstudy.whereText(study))
				return
			if not study.asking():
				say(chatstudy.NOT_ASKING)
				return
			card = study.current()
			if kind == chatstudy.STOP:
				study.stop()
				say(chatstudy.endText(study))
				return
			if kind == chatstudy.REPEAT:
				say(chatstudy.askText(study))
				return
			if kind == chatstudy.HINT:
				card.hinted = True
				say(chatstudy.hintText(card, study.mode) + "\n\n" + chatstudy.askText(study))
				return
			if kind in (chatstudy.SKIP, chatstudy.REVEAL):
				skipped = kind == chatstudy.SKIP
				study.answered(chatstudy.SKIPPED if skipped else chatstudy.SHOWN)
				said = chatstudy.revealText(card, study.mode, skipped=skipped)
			else:
				said = self._studyJudge(study, card, found.answer, model, task)
			say(said + "\n\n" + self._studyNext(study, model, task))

	def _studyNext(self, study, model, task):
		"""The next question, worded, or what is said when the round ended."""
		if study.asking():
			self._studyWord(study, study.current(), model, task)
			return chatstudy.askText(study)
		return chatstudy.endText(study)

	def _studyJudge(self, study, card, given, model, task):
		"""The user's answer checked against the document's own words: by plain code where it can tell, else by the chat's
		model in one small form, whose sentence is said as the model's; the very smallest models are never asked. The card is
		then done. Returns what is said."""
		verdict, _how = chatstudy.judge(card, given, study.mode)
		why, byModel = "", False
		if verdict == chatstudy.UNSURE:
			llm, entry = model.get()
			if llm is not None and not model.tiny():
				task.check()
				question = chatstudy.questionOf(card, study.mode)
				try:
					answer = llm.json(VISION, prompts.IDENTITY + "\n" + chatstudy.JUDGE_SYSTEM, chatstudy.judgeQuestion(
						card, given, question, study.mode), chatstudy.judgeSchema(), maxTokens=chatstudy.JUDGE_TOKENS)
				except LLMError:
					answer = {}
				verdict, why = chatstudy.modelVerdict(answer, card, given, question, study.mode)
				byModel = verdict != chatstudy.UNSURE
		study.answered(verdict, given, why, byModel)
		return chatstudy.verdictText(card, verdict, why, byModel, study.mode)

	def _studyWord(self, study, card, model, task):
		"""A card's question, worded once: by plain code where it can (a definition, a table's row), else by the chat's model,
		held against the sentence by plain code and asked once more where it does not hold, else plain code's
		fill-in-the-blank. A flash card with a definition shows its term."""
		if card is None or card.question:
			return
		if study.mode == chatstudy.CARDS and card.kind == chatstudy.DEFINITION:
			card.question, card.worded = card.term, "plain"
			return
		plain = chatstudy.plainQuestion(card)
		if plain:
			card.question, card.worded = plain, "plain"
			return
		llm, entry = model.get()
		if llm is not None and not model.tiny():
			system = prompts.IDENTITY + "\n" + chatstudy.WORD_SYSTEM
			question = chatstudy.wordQuestion(card)
			for attempt in range(2):
				task.check()
				try:
					written = llm.text(VISION, system, question, maxTokens=chatstudy.QUESTION_TOKENS, exact=True)
				except LLMError:
					break
				cleaned = chatstudy.cleanQuestion(written)
				problems = chatstudy.questionProblems(cleaned, card)
				if not problems:
					# "again": worded after the model was asked once more.
					card.question, card.worded = cleaned, "model" if attempt == 0 else "again"
					return
				question = chatstudy.againQuestion(card, problems)
		card.question, card.worded = chatstudy.cloze(card), "blank"

	def _studySource(self, found, task, say):
		"""The document a study is made from: the attached one the words mean, a file the words name (attached, or found in
		the user's own folders and read), or the only one attached that can be studied; the user chooses where several are.
		None where there is none (said)."""
		if found.item is not None:
			return found.item
		if found.name:
			attached = next((item for item in self.files if item.name.lower() == found.name.lower()), None)
			if attached is not None:
				return attached
			if chatsound.isSound(found.name):
				say(chattranslate.RECORDING_FIRST.format(name=found.name).replace("translated", "studied"))
				return None
			finder = getattr(self, "findFile", None)
			hits = []
			if finder is not None:
				try:
					hits = [hit for hit in finder(found.name, task.cancel) or () if str(hit[0]).lower() == found.name.lower()]
				except Exception:
					hits = []
			if not hits:
				say(chatstudy.NOT_FOUND.format(name=found.name))
				return None
			path = hits[0][3]
			if len(hits) > 1:
				picked = self._ask(chatstudy.SEVERAL.format(name=found.name),
					[f"{hit[0]}, in {hit[1]}" for hit in hits] + [chatstudy.NONE_OF_THEM], task)
				if picked is None or not 0 <= picked < len(hits):
					say(chatstudy.NOT_CHOSEN)
					return None
				path = hits[picked][3]
			name = os.path.basename(path)
			if not chatstudy.studyable(name):
				say(chatstudy.NOT_STUDYABLE.format(name=name))
				return None
			task.activity = f"reading {name}"
			item, why = self._readFolderFile(path, task)
			if item is None:
				say((chatstudy.LOCKED if why == chatfolder.LOCKED else chatstudy.UNREADABLE).format(name=name, why=why))
			return item
		can = [item for item in self.files if chatstudy.studyable(item)]
		if not can:
			if self.files:
				say(chatstudy.NOT_STUDYABLE.format(name=self.files[-1].name))
			else:
				say(chatstudy.NO_SOURCE)
			return None
		if len(can) == 1:
			return can[0]
		picked = self._ask(chatstudy.WHICH, [item.name for item in can] + [chatstudy.NONE_OF_THEM], task)
		if picked is None or not 0 <= picked < len(can):
			say(chatstudy.NOT_CHOSEN)
			return None
		return can[picked]

	def _studyStart(self, found, task, model, say, message="", show=None, turn=None):
		"""A study begun: the document found (with nothing attached that can be studied, the page or document in front, read
		through NVDA as idea 8 reads it), its part, the questions made by plain code; the first question asked, or, for others,
		every question listed with its answer and place."""
		if found.many:
			say(chatstudy.ONE_AT_A_TIME)
			return
		attached = any(chatstudy.studyable(one) for one in self.files)
		if found.item is None and not found.name and (found.front or not attached) and self.frontNow() and show is not None:
			item = self._studyFront(message, task, show, turn)
		else:
			item = self._studySource(found, task, say)
		if item is None:
			return
		task.check()
		doc = item.doc
		name = item.name
		part, why = chatstudy.partOf(doc, found.pages, found.slides, found.chapter)
		if why:
			say(f'{why} No questions were made from "{name}".')
			return
		seed = int(datetime.datetime.now().timestamp()) if found.order == chatstudy.MIXED else 0
		cards, notes = chatstudy.make(doc, mode=found.mode or chatstudy.QUIZ, count=found.count, part=part, about=found.about,
			order=found.order, seed=seed)
		partText = chatstudy.partWords(name, found.pages, found.slides, found.chapter, found.about)
		if not cards:
			if found.about:
				say(chatstudy.NOTHING_ABOUT.format(about=found.about, name=name))
			else:
				say(chatstudy.NOTHING_TO_ASK.format(name=name, part=partText))
			return
		listOnly = found.kind == chatstudy.LIST
		llm, entry = model.get()
		if entry is None:
			notes.append(chatstudy.NO_MODEL_NOTE)
		elif model.tiny():
			notes.append(chatstudy.TINY_NOTE)
		study = chatstudy.Study(item, found.mode or chatstudy.QUIZ, cards, notes, partText, listOnly=listOnly)
		self.study = study
		if listOnly:
			for card in cards:
				task.check()
				self._studyWord(study, card, model, task)
			say(chatstudy.listText(study, name))
			return
		self._studyWord(study, study.current(), model, task)
		say(chatstudy.startText(study, name, notes))

	def _studyFront(self, message, task, show, turn):
		"""The page or document that was in front when the chat was opened, read through NVDA and attached by idea 8's own
		turn; None where nothing was read (said by that turn)."""
		low = message.lower()
		names = (chatfront.NAMES_WORD if re.search(r"\bword\b", low) else chatfront.NAMES_WRITER if re.search(r"\bwriter\b", low)
			else chatfront.NAMES_WEB if re.search(r"\b(?:web\s*page|website|site|article)\b", low) else chatfront.NAMES_PAGE)
		before = [id(one) for one in self.files]
		self.frontStart(chatfront.Wish(chatfront.ATTACH, names=names, message=message), task, message, show, turn)
		return next((one for one in reversed(self.files) if chatfront.isFront(one) and id(one) not in before), None)

	def _studySave(self, found, study, task, message, show, turn):
		"""The study's questions saved as a new file with Phase 7a's turn: never over a file, asked first, read back, on the
		list of changes. With the user's answers only where the words say so."""
		for card in study.cards:
			if not card.question and not (study.mode == chatstudy.CARDS and card.kind == chatstudy.DEFINITION):
				card.question = chatstudy.plainQuestion(card) or chatstudy.cloze(card)
		name = study.item.name
		try:
			day = self.today() if callable(self.today) else self.today
			today = f"{day:%B} {day.day}, {day.year}" if day else ""
		except Exception:
			today = ""
		blocks = chatstudy.saveBlocks(study, name, today, found.results)
		self._saveTurn(found.save, task, message, show, turn, source=(blocks, chatstudy.saveWhat(study, name, found.results),
			chatstudy.saveName(study, name)))


class _StudyModel:
	"""The chat's model for a study turn, made ready the first time it is needed and only then: (LLM, its entry), or (None,
	None) where there is none."""

	def __init__(self, session, stack, task, record):
		self.session, self.stack, self.task, self.record = session, stack, task, record
		self.tried = False
		self.llm = self.entry = None

	def get(self):
		if not self.tried:
			self.tried = True
			self.llm, self.entry = self.session._accessModel(self.stack, self.task, self.record)
		return self.llm, self.entry

	def tiny(self):
		_llm, entry = self.get()
		return entry is not None and reading.tierOf(entry) == reading.TINY

