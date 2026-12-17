# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - working with files in the VisionClaw chat, like Cowork (Group 8a of docs/PLAN-chatbot.md): the turns of the
# chat that work with many files or make new ones from old ones. The chat's Session (chattools.py) takes these methods
# from Work; each runs on the chat's worker thread, inside its quiet block, so nothing of it reaches VisionClaw's log.
# Only the user's own message starts any of it (claw/chatdo.route reads it); a line of a file is text to read.
# Idea 1, a whole folder at once (claw/chatfolder.py): the files of a folder, or the attached files, are listed by plain
# code and read one at a time; which of them mention something is said by plain code; a summary of each is the model's,
# one file at a time, each held against its own file; a question is answered from the passages of all of them, each
# with its file. How many files and how long it may take are said first, and a long job is asked about first.
# Idea 2, two documents compared (claw/chatcompare.py): what differs is found by plain code, each difference with its place;
# the model is given only those differences and sums them up, its sentences held against them.

import os

import addonHandler

from .claw import chat as chatModule
from .claw import chatcompare, chatdocs, chatfolder, chatsave, prompts, reading
from .claw import documents as documentsModule
from .claw import task as taskModule
from .claw.catalog import VISION
from .claw.documents import convert as convertModule
from .claw import speed as speedWords

addonHandler.initTranslation()


class FolderRead:
	"""A folder, or the attached files, as read for a folder turn: what they are called in what is said, the folder (or
	""), the files read (chatdocs.Attached), the Listing, and what could not be read."""

	def __init__(self, subject, path, items, listing, problems=()):
		self.subject = subject
		self.path = path
		self.items = list(items)
		self.listing = listing
		self.problems = list(problems)


class Work:
	"""The Group 8a turns of the chat's Session. They use the Session's own: files, userFolders, windowBefore, askUser
	(through _ask), the runtime, the board's task and speak."""

	# --- Idea 1: a whole folder at once ---

	def lastFolder(self):
		"""The folder read last in this chat, where nothing was attached after it: what "these" then means."""
		folder = getattr(self, "folder", None)
		return folder if folder is not None and getattr(self, "folderNewest", False) else None

	def _ownFolders(self):
		get = self.userFolders
		try:
			return dict(get() or {}) if callable(get) else {}
		except Exception:
			return {}

	def _folderPath(self, found, task, say):
		"""The folder a folder turn means, or "" where there is none (said)."""
		where = found.where
		if where == chatfolder.HERE:
			get = self.windowBefore
			try:
				window = get() if callable(get) else None
			except Exception:
				window = None
			folder = (window or {}).get("folder") or ""
			if not folder or not os.path.isdir(folder):
				say(chatfolder.NO_HERE)
				return ""
			return folder
		if where == chatfolder.OF:
			files = [item for item in self.files if getattr(item, "path", "") and os.path.isfile(item.path)]
			if not files:
				say(chatfolder.NO_FILES)
				return ""
			named = chatdocs.namedFile(found.file, files) if found.file and len(files) > 1 else None
			return os.path.dirname((named or files[-1]).path)
		if where == chatfolder.PATH:
			path = os.path.abspath(os.path.expandvars(found.path))
			if not os.path.isdir(path):
				say(chatfolder.NO_PATH.format(path=found.path))
				return ""
			return path
		folders = self._ownFolders()
		if not folders:
			say(chatfolder.NO_OWN)
			return ""
		if where == chatfolder.OWN:
			folder = folders.get(found.own) or ""
			if not folder or not os.path.isdir(folder):
				say(chatfolder.NO_OWN)
				return ""
			return folder
		hits = chatsave.findFolders(found.name, folders, found.own if found.own in folders else "")
		if not hits:
			say(chatfolder.NO_SUCH_FOLDER.format(name=found.name))
			return ""
		if len(hits) == 1:
			return hits[0]
		shown = [chatsave.placeText(hit, folders) for hit in hits[:12]]
		picked = self._ask(chatfolder.WHICH_FOLDER.format(name=found.name), shown + [chatfolder.NONE_OF_THESE], task)
		if picked is None or not 0 <= picked < len(shown):
			say(chatfolder.NOT_CHOSEN)
			return ""
		return hits[picked]

	def _readFolderFile(self, path, task):
		"""(chatdocs.Attached, None) for a file of the folder, or (None, why) where it cannot be read. A locked file is not
		asked about: it is said and left out."""
		converter = convertModule.Converter(self._workDir(), self.runner or _officeRunner(self), office=self.office)
		try:
			doc = documentsModule.read(path, stop=task.cancel, converter=converter)
		except documentsModule.PasswordNeeded:
			return None, chatfolder.LOCKED
		except documentsModule.Stopped:
			raise taskModule.Cancelled()
		except documentsModule.DocumentError:
			return None, chatfolder.UNREADABLE
		return chatdocs.Attached(path, doc, 0), None

	def _folderFiles(self, found, task, say):
		"""The files a folder turn works on, read: a FolderRead, or None where there are none (said)."""
		if found.where == chatfolder.LAST:
			last = getattr(self, "folder", None)
			if last is None:
				say(chatfolder.NO_LAST)
				return None
			return last
		if found.where == chatfolder.ATTACHED:
			listing = chatfolder.attachedListing(self.files)
			items = [item for item in self.files if item.path in listing.readable]
			if not items:
				say(chatfolder.NO_FILES)
				return None
			return FolderRead(chatfolder.subjectText(chatfolder.ATTACHED), "", items, listing)
		path = self._folderPath(found, task, say)
		if not path:
			return None
		folders = self._ownFolders()
		subject = chatfolder.subjectText(found.where, path, folders)
		task.activity = "listing the files of a folder"
		listing = chatfolder.listFiles(path, found.deep, stop=task.cancel)
		task.check()
		if not listing.readable:
			said = [chatfolder.EMPTY_FOLDER.format(subject=subject)]
			left = chatfolder.skippedText(listing.skipped)
			if left:
				said.append(left)
			say(" ".join(said))
			return None
		items = []
		for number, file in enumerate(listing.readable, 1):
			task.check()
			task.activity = f"reading file {number} of {len(listing.readable)}, {os.path.basename(file)}"
			item, why = self._readFolderFile(file, task)
			name = file[len(path) + 1:] if file.startswith(path + os.sep) else os.path.basename(file)
			if item is None:
				listing.skipped.append((name, why))
				continue
			item.name = name
			item.number = len(items) + 1
			items.append(item)
		listing.readable = [item.path for item in items]
		read = FolderRead(subject, path, items, listing)
		if items:
			self.folder = read
			self.folderNewest = True
		return read

	def _rates(self):
		"""How fast the chat's model read and wrote here, tokens a second, from its last answers kept while NVDA runs:
		(read, write), each None where it is not known."""
		kept = getattr(self.plugin, "speedsKept", None)
		readRate = writeRate = None
		try:
			last = kept.last(kinds=(speedWords.CHAT,)) if kept is not None else None
		except Exception:
			last = None
		if last is not None:
			for one in reversed(getattr(last[1], "speeds", None) or []):
				if readRate is None and one.get("readRate"):
					readRate = float(one["readRate"])
				if writeRate is None and one.get("wroteRate"):
					writeRate = float(one["wroteRate"])
		return readRate, writeRate

	def folderStart(self, found, task, record, message, show, turn):
		"""The plain part of a folder turn, before any model: the files found and read; which mention something said by
		plain code; a summary's start said and, where it is long, asked about. Returns the FolderRead where the model is
		needed next (a summary or a question), else None (all is said)."""

		def say(text):
			show(text, asIs=True)

		task.activity = "reading the files of a folder"
		read = self._folderFiles(found, task, say)
		if read is None:
			return None
		total = len(read.items)
		if not total:
			left = chatfolder.skippedText(read.listing.skipped)
			say(" ".join(part for part in (chatfolder.EMPTY_FOLDER.format(subject=read.subject), left) if part))
			return None
		if found.kind == chatfolder.MENTIONS:
			answers = [(item, chatdocs.mentionsAnswer(item, found.words, True)) for item in read.items]
			text = chatfolder.mentionsText(read.subject, found.words, answers, total, read.listing.skipped)
			if read.listing.more:
				text += "\n" + chatfolder.startText(chatfolder.MENTIONS, read.subject, read.listing, 0).split(". ", 1)[-1]
			say(text)
			turn.forModel = chatfolder.forModelText(read.subject, chatfolder.MENTIONS, total) + "\n" + text
			self.sources = []
			return None
		if found.kind == chatfolder.QUESTION:
			return read
		return read

	def folderWork(self, read, length, chars):
		"""What summarizing each file takes: [chatfolder.FileWork], and the parts of each file, by its path."""
		work, parts = [], {}
		for item in read.items:
			if chatdocs.isWorkbook(item, None):
				work.append(chatfolder.FileWork(item.name, 0, 0))
				continue
			found, _place = chatdocs.summaryParts(item, None, chars)
			parts[item.path] = found
			questions = len(found) + (1 if len(found) > 1 else 0)
			work.append(chatfolder.FileWork(item.name, questions, sum(len(one.text) for one in found) + 400 * len(found)))
		return work, parts

	def folderSummaries(self, read, found, llm, task, chosen, ceiling, show, turn):
		"""The model's part of a folder summary: said first how many and how long, asked where it is long, then one file at
		a time, each with its heading and held against its own file; stopped, what was done stays and is said."""
		chars = max(1500, min(chatModule.filesShare(reading.CHAT_PASSAGES, ceiling, chosen), 6000))
		work, parts = self.folderWork(read, found.length, chars)
		readRate, writeRate = self._rates()
		seconds = chatfolder.estimate(work, readRate, writeRate, found.length)
		start = chatfolder.startText(chatfolder.SUMMARY, read.subject, read.listing, seconds, measured=bool(readRate and writeRate))
		if seconds > chatfolder.ASK_SECONDS:
			if self._ask(chatfolder.askText(start), [chatfolder.YES, chatfolder.NO], task) != 0:
				show(chatfolder.NOT_DONE, asIs=True)
				turn.forModel = "(VisionClaw did not summarize the files: the user said no.)"
				return
		task.check()
		show(f"# {chatfolder.headingText(read.subject)}\n\n")
		show(start + "\n")
		total, done = len(read.items), 0
		try:
			for number, item in enumerate(read.items, 1):
				task.check()
				task.activity = chatfolder.progressText(number, total, item.name)
				show(f"\n## {item.name}\n\n")
				show(self._fileSummary(item, parts.get(item.path), found.length, llm, task) + "\n")
				done += 1
		except taskModule.Cancelled:
			covered = chatfolder.coveredText(done, total)
			show("\n" + covered + "\n", asIs=True)
			self.speak(covered)
			raise
		turn.added = "\n".join(line for line in (turn.added, chatfolder.SAVE_OFFER) if line)
		self.sources = []

	# --- Idea 2: two documents compared ---

	def _namedDocument(self, name, task, say):
		"""A file the message names that is not attached, found by its name in the user's own folders and read; the user
		chooses where several are called so. None where it is not there or cannot be read (said)."""
		finder = self.findFile
		hits = []
		if finder is not None:
			try:
				hits = [hit for hit in finder(name, task.cancel) or () if str(hit[0]).lower() == name.lower()]
			except Exception:
				hits = []
		if not hits:
			say(chatcompare.NOT_FOUND.format(name=name))
			return None
		path = hits[0][3]
		if len(hits) > 1:
			picked = self._ask(chatcompare.SEVERAL.format(name=name),
				[f"{hit[0]}, in {hit[1]}" for hit in hits] + [chatcompare.NONE_OF_THEM], task)
			if picked is None or not 0 <= picked < len(hits):
				say(chatcompare.NOT_CHOSEN)
				return None
			path = hits[picked][3]
		task.activity = f"reading {name}"
		item, why = self._readFolderFile(path, task)
		if item is None:
			say((chatcompare.LOCKED if why == chatfolder.LOCKED else chatcompare.UNREADABLE).format(name=name))
			return None
		item.name = os.path.basename(path)
		return item

	def compareStart(self, found, task, show, turn):
		"""The plain part of a comparison, before any model: the two documents (a named one found and read), what differs
		between them by plain code, and the first line said. Returns Compared where the model is to sum the differences up,
		else None (all is said: one document, the same words, or a few differences said as they are)."""

		def say(text):
			show(text, asIs=True)
			turn.forModel = "(VisionClaw compared nothing.)\n" + text

		if found.kind == chatcompare.NEED_TWO:
			say(chatcompare.NEED_TWO_TEXT)
			return None
		sides = []
		for side in (found.first, found.second):
			if isinstance(side, str):
				side = self._namedDocument(side, task, say)
				if side is None:
					return None
			sides.append(side)
		first, second = sides
		for item in sides:
			if not chatcompare.hasWords(item.doc):
				say(chatcompare.NO_TEXT.format(name=item.name))
				return None
		task.check()
		task.activity = f"comparing {first.name} with {second.name}"
		differences = chatcompare.differences(first.doc, second.doc)
		task.check()
		head = chatcompare.headText(first.name, second.name, differences)
		notes = " ".join(part for part in (chatcompare.scannedText(item.name, chatcompare.scanned(item.doc)) for item in sides)
			if part)
		show(head + (" " + notes if notes else "") + "\n", asIs=True)
		self.sources = []
		if not differences:
			turn.forModel = chatcompare.forModelText(first.name, second.name, differences) + "\n" + head
			return None
		compared = Compared(first.name, second.name, differences)
		if len(differences) < chatcompare.SUM_UP_FROM:
			self.compareList(compared, show, turn)
			return None
		return compared

	def compareList(self, compared, show, turn):
		"""Every difference, numbered, each with its place, said whole after the summary."""
		show("\n" + chatcompare.LIST_HEAD + "\n" + chatcompare.listText(compared.found) + "\n", asIs=True)
		turn.forModel = chatcompare.modelText(compared.first, compared.second, compared.found)
		turn.added = "\n".join(line for line in (turn.added, chatcompare.SAVE_OFFER) if line)

	def compareSummary(self, compared, llm, task, small, show, turn):
		"""The model's part of a comparison: the differences summed up in a few sentences, each held against the
		differences, from them alone; then every difference. The very smallest models are not asked."""
		if not small:
			task.activity = "summing up the differences"
			written = llm.text(VISION, prompts.IDENTITY + "\n" + chatcompare.SUMMARY_SYSTEM.format(
				sentences=chatcompare.SUMMARY_SENTENCES), chatcompare.summaryQuestion(compared.first, compared.second,
				compared.found), maxTokens=chatcompare.SUMMARY_TOKENS, exact=True)
			task.check()
			summary = chatcompare.checkedSummary(written, compared.found, compared.first, compared.second)
			if summary:
				show("\n" + chatcompare.SUMMARY_HEAD + " " + summary + "\n")
		self.compareList(compared, show, turn)

	def _fileSummary(self, item, parts, length, llm, task):
		"""One file's summary: a workbook's counted facts by plain code; else the model's, part by part where the file is
		long, each sentence kept only where every number and name in it stands in the file (chatdocs.checkedSummary)."""
		if chatdocs.isWorkbook(item, None):
			return " ".join(chatdocs.workbookFacts(item.doc)) or "It has no data."
		if not parts:
			return "It has no text VisionClaw could read; a scanned file is read when it is attached alone."
		sentences = chatfolder.SENTENCES.get(length, chatfolder.SENTENCES[chatfolder.NORMAL])
		tokens = chatfolder.TOKENS.get(length, chatfolder.TOKENS[chatfolder.NORMAL])
		if len(parts) == 1:
			written = llm.text(VISION, prompts.IDENTITY + "\n" + chatdocs.PART_SYSTEM.format(sentences=sentences),
				chatdocs.partQuestion(item, parts[0], length), maxTokens=tokens, exact=True)
			return chatdocs.checkedSummary(written, parts[0].text)
		done = []
		for one in parts:
			task.check()
			written = llm.text(VISION, prompts.IDENTITY + "\n" + chatdocs.PART_SYSTEM.format(
				sentences=chatdocs.SENTENCES[chatdocs.SHORT]), chatdocs.partQuestion(item, one, chatdocs.SHORT),
				maxTokens=chatdocs.PART_TOKENS[chatdocs.SHORT], exact=True)
			done.append((one.place, chatdocs.checkedSummary(written, one.text)))
		task.check()
		joined = llm.text(VISION, prompts.IDENTITY + "\n" + chatdocs.JOIN_SYSTEM.format(sentences=sentences),
			chatdocs.joinQuestion(item, done), maxTokens=tokens, exact=True)
		return chatdocs.checkedSummary(joined, "\n\n".join([one.text for one in parts] + [summary for _place, summary in done]))


class Compared:
	"""Two documents compared: their names as said, and the differences plain code found."""

	def __init__(self, first, second, found):
		self.first = first
		self.second = second
		self.found = list(found)


def _officeRunner(session):
	"""LibreOffice run for a file of the folder in an old format, as for an attached one (chattools._officeRunner); read
	where it is used, so that the two files do not import each other when they are loaded."""
	from . import chattools
	return chattools._officeRunner
