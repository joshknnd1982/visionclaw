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
# Idea 3, a document's accessibility checked and fixed (claw/chataccess.py): what is missing is found by plain code and said,
# with what VisionClaw cannot fix and what to do instead; the fixes are made with Phase 7b's operations in a new copy, each
# asked about every time, the original never changed; the model that sees only proposes a picture's alternative text, one
# picture at a time, said to be "probably" that.
# Idea 4, a scanned PDF made into an accessible document (claw/chatscan.py, claw/documents/scan.py): one question first (the
# kind, the file, where it goes, how many pages and about how long); the pages that are pictures read by NVDA's OCR, the
# parts OCR read nothing in by the model that sees (as Phase 3 reads a scanned page), put back into headings, paragraphs,
# lists and tables by plain code; written with Phase 7a's writer as a new file, never over one, read back, put on the list
# of changes; the original never changed. Stopped, nothing is written, and the pages read stay read.
# Idea 5, a form filled in (claw/chatform.py, claw/documents/forms.py): a PDF form's own fields or a Word form's fields, filled
# from the user's own message, from what they asked VisionClaw to remember (never where the form is for someone else) and
# from the computer's clock where they ask for today's date, by plain code; the model only chooses which empty field words
# that no label names are for; what is missing is asked for; one question before the copy every time, with every value and
# where it came from; a new copy, never over a file, never the original; never a signature, a card number, a password or a
# security code; read back and put on the list of changes.
# Idea 6, the tables of a picture, a PDF or a document put into a spreadsheet (claw/chattables.py, claw/documents/tables.py):
# one question first (the kind, the file, where it goes, how the cells are read and about how long); a PDF's own text read with
# its places, a page or a picture read by OCR with its words' places, a document's own tables as they are; put back into rows
# and columns by idea 4's plain code; every cell read by OCR checked by plain code, and only the doubtful ones read again by the
# model that sees, one small picture each, plain code deciding what is written; written with Phase 7a's writer as a new file
# with a sheet of the cells to check, never over one, read back, put on the list of changes; the original never changed.
# Idea 7, an attached document proofread (claw/chatproof.py): what plain code is sure of found first (Windows' own spell
# checker, a word written twice, a lone "i", a space before a comma), then the model's proposals of wording, one place at a
# time, each held against its place by plain code; the suggestions listed, or gone through one at a time, each asked; each
# accepted one made with Phase 7b's operation in a working copy, checked; at the end the original written once, with one
# backup and one entry on the list of changes for all of them, or a new copy made where the user asked for one.

import contextlib
import datetime
import os
import shutil
import time
import uuid

import addonHandler

from .claw import chat as chatModule
from .claw import chataccess, chatcompare, chatdocs, chatfolder, chatform, chatpics, chatproof, chatsave, chatscan, chattables, paper, prompts
from .claw import reading
from .claw import documents as documentsModule
from .claw import task as taskModule
from .claw import tools as toolsModule
from .claw.catalog import PICTURES, VISION, displayName, loadedInputs
from .claw.documents import convert as convertModule
from .claw.documents import passages as passagesModule
from .claw.documents import edit as editModule
from .claw.documents import forms as formsModule
from .claw.documents import media as mediaModule
from .claw.documents import model as modelModule
from .claw.documents import rezip as rezipModule
from .claw.documents import scan as scanModule
from .claw.documents import tables as tablesModule
from .claw.documents import write as writeModule
from .claw.llm import LLM, LLMError
from .claw.runtime import ModelMissing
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


	# --- Idea 3: a document's accessibility checked and fixed ---

	def checkedNow(self):
		"""Whether the chat's last turn was an accessibility check, so that "fix them" means its problems."""
		checked = getattr(self, "lastChecked", None)
		turns = self.conversation.turns
		return bool(checked) and bool(turns) and turns[-1] is checked.get("turn")

	def _accessDocument(self, found, earlier, task, say):
		"""(the attached file, or None; the path of the document a turn about accessibility means), or (None, "") where
		there is none (said): the one checked just before, for "fix them"; the attached file the words mean; a file the words
		name, in the user's own folders; else the one attached, asked which where several are."""
		if earlier and earlier.get("path") and not found.name and (found.item is None or found.item.path == earlier["path"]):
			path = earlier["path"]
			return next((item for item in self.files if item.path == path), None), path
		if found.item is not None:
			return found.item, found.item.path
		if found.name:
			attached = next((item for item in self.files if item.name.lower() == found.name.lower()), None)
			if attached is not None:
				return attached, attached.path
			finder = self.findFile
			hits = []
			if finder is not None:
				try:
					hits = [hit for hit in finder(found.name, task.cancel) or () if str(hit[0]).lower() == found.name.lower()]
				except Exception:
					hits = []
			if not hits:
				say(chataccess.NOT_FOUND.format(name=found.name), "the file named was not found")
				return None, ""
			if len(hits) == 1:
				return None, hits[0][3]
			picked = self._ask(chataccess.SEVERAL.format(name=found.name),
				[f"{hit[0]}, in {hit[1]}" for hit in hits] + [chataccess.NONE_OF_THEM], task)
			if picked is None or not 0 <= picked < len(hits):
				say(chataccess.NOT_CHOSEN, "the user chose no file")
				return None, ""
			return None, hits[picked][3]
		files = [item for item in self.files if getattr(item, "path", "") and os.path.splitext(item.name)[1].lower() in
			chataccess.CHECKS]
		if not files:
			if self.files:
				say(chataccess.NOT_A_DOCUMENT.format(name=self.files[0].name), "no document is attached")
			else:
				say(chataccess.NO_DOCUMENT, "no document is attached")
			return None, ""
		if len(files) == 1:
			return files[0], files[0].path
		picked = self._ask(chataccess.WHICH_DOCUMENT, [item.name for item in files] + [chataccess.NONE_OF_THEM], task)
		if picked is None or not 0 <= picked < len(files):
			say(chataccess.NOT_CHOSEN, "the user chose no document")
			return None, ""
		return files[picked], files[picked].path

	def accessStart(self, found, task, message, show, turn):
		"""A turn about a document's accessibility (claw/chataccess.wish): the check said by plain code, or what the fixes
		need, an AccessFixing, for accessFix. None where everything was said here: a check, a refusal, nothing to fix."""

		def say(text, note):
			show(text, asIs=True)
			turn.forModel = chataccess.notCheckedText(note)

		task.activity = "checking a document's accessibility"
		earlier = getattr(self, "lastChecked", None) if found.after else None
		attached, path = self._accessDocument(found, earlier, task, say)
		if not path:
			return None
		name = os.path.basename(path)
		ending = os.path.splitext(name)[1].lower()
		if ending not in chataccess.CHECKS:
			say(chataccess.NOT_A_DOCUMENT.format(name=name), "it is no document")
			return None
		try:
			with open(path, "rb") as handle:
				data = handle.read()
		except OSError as e:
			say(chataccess.UNREADABLE.format(name=name, why=str(e)), "the file could not be read")
			return None
		digest = chatsave.digest(data)
		if earlier and earlier.get("path") == path and earlier.get("digest") != digest:
			self.lastChecked = None
			say(chataccess.CHANGED_SINCE.format(name=name), "the document changed since it was checked")
			return None
		task.check()
		if attached is not None and ending not in editModule.EDITABLE and attached.doc is not None:
			doc = attached.doc
		else:
			converter = convertModule.Converter(self._workDir(), self.runner or _officeRunner(self), office=self.office)
			try:
				doc = documentsModule.read(path, stop=task.cancel, converter=converter)
			except documentsModule.PasswordNeeded:
				say(chataccess.LOCKED_FILE.format(name=name), "the file is locked")
				return None
			except documentsModule.Stopped:
				raise taskModule.Cancelled()
			except documentsModule.DocumentError as e:
				say(chataccess.UNREADABLE.format(name=name, why=str(e)), "the file could not be read")
				return None
		ed = None
		if ending in editModule.EDITABLE:
			try:
				ed = editModule.readOnly(path, doc, stop=task.cancel)
			except editModule.Refused:
				ed = None
		task.check()
		subjects = found.only or (tuple(earlier.get("only") or ()) if earlier else ())
		problems = chataccess.only(chataccess.findings(doc, ed), subjects)
		if found.kind == chataccess.CHECK:
			report = chataccess.reportText(name, problems, subjects, ending)
			if ending == ".pdf":
				# A PDF is never changed: an accessible document can be made of it instead (Group 8a, idea 4).
				report += "\n" + chatscan.SCAN_OFFER
			show(report, asIs=True)
			turn.forModel = chataccess.forModelText(name, chataccess.CHECK, len(problems))
			self.lastChecked = {"path": path, "digest": digest, "turn": turn, "only": tuple(subjects), "name": name}
			return None
		self.lastChecked = None
		ready = chataccess.fixes(problems)
		if not ready:
			show(chataccess.nothingToFixText(name, problems, ending), asIs=True)
			turn.forModel = chataccess.notCheckedText("there was nothing it can fix")
			return None
		folders = self._ownFolders()
		if not folders:
			say(chataccess.NO_FOLDERS, "the user's own folders were not found")
			return None
		if self._ownPlace(path, folders):
			folder, elsewhere = os.path.dirname(path), False
		else:
			folder, elsewhere = folders.get("documents") or "", True
		if not folder or not os.path.isdir(folder):
			say(chataccess.ONLY_OWN, "the copy has no place in the user's own folders")
			return None
		copy = writeModule.freePath(folder, chataccess.copyStem(name), ending)
		if not self._ownPlace(copy, folders):
			say(chataccess.ONLY_OWN, "the copy has no place in the user's own folders")
			return None
		return AccessFixing(name, path, data, digest, doc, copy, chatsave.placeText(folder, folders), elsewhere, problems, ready,
			subjects, ending)

	def _accessModel(self, stack, task, record):
		"""The chat's model, made ready for the pictures' proposals inside stack: (LLM, its entry), or (None, None) where
		there is none."""
		runtime = self.plugin.runtime
		try:
			stack.enter_context(runtime.chatting(self.entry()))
			stack.enter_context(runtime.noting(record.speeds))
			stack.enter_context(self._inUse())
			chosen = runtime.entry(VISION)
		except ModelMissing:
			return None, None
		if chosen is None:
			return None, None
		record.model = displayName(chosen)
		self.conversation.modelName = displayName(chosen)
		return LLM(runtime, task), chosen

	def _altProposal(self, fixing, finding, llm, task):
		"""The alternative text the model that sees proposes for one picture, with the picture alone and what OCR read in it,
		checked by plain code (chataccess.checkedAlt); "" where it proposed nothing that tells what the picture shows."""
		block = finding.fix.picture
		try:
			image = mediaModule.openImage(mediaModule.pictureBytes(fixing.doc, block), finding.place)
		except documentsModule.DocumentError:
			return ""
		lines = self._ocrLines(image, task)
		read = chatpics.ocrText(lines).strip() if lines else ""
		from .engine import EngineError, prepareImage
		jpeg = prepareImage(image, self.pictureSide)
		question = chataccess.altQuestion(fixing.name, finding.place, block.address.headings, _near(fixing.doc, block), read)
		task.check()
		try:
			answer = llm.text(VISION, prompts.seeing() + "\n" + chataccess.ALT_SYSTEM, question, maxTokens=chataccess.ALT_TOKENS,
				image=jpeg, exact=bool(read))
		except (LLMError, EngineError, ModelMissing):
			return ""
		task.check()
		return chataccess.checkedAlt(answer)

	def _accessCommit(self, fixing, finding, proposal, message, task, backups):
		"""One fix made in the copy with Phase 7b's operation, through the chat's tool edit_document (checked before it is
		written, written whole, read back and checked): (True, "") or (False, the sentence why not)."""
		from .chattools import editTool
		try:
			ed = editModule.load(fixing.copy, stop=task.cancel)
		except editModule.Refused as e:
			return False, str(e)
		op = chataccess.operation(finding.fix, chataccess.locate(ed, finding.fix), proposal)
		if op is None:
			return False, chataccess.NOT_FOUND_AGAIN.format(place=finding.place[:1].upper() + finding.place[1:])
		try:
			change = ed.plan(op)
		except editModule.Refused as e:
			return False, str(e)
		task.check()
		task.editPlan = {"asked": message, "ed": ed, "change": change, "backups": backups, "work": self._workDir()}
		try:
			registry = toolsModule.Registry()
			registry.add(editTool())
			worked, said = registry.call(task, "edit_document", {"asked": message, "document": fixing.copy})
		finally:
			task.editPlan = None
		result = toolsModule.lastResult(task)
		done = result.data.get("done") if result is not None and isinstance(result.data, dict) else None
		if not worked or done is None:
			return False, said or chataccess.NOT_FOUND_AGAIN.format(place=finding.place)
		return True, ""

	def accessFix(self, fixing, task, record, message, show, turn):
		"""The fixes, each asked about every time, made one at a time in a new copy beside the original (in Documents where
		the original is not in the user's own folders); the copy made only at the first yes, put on the list of changes
		for "undo that", and checked again at the end. The original is never changed. Everything said is plain code's but
		a picture's proposed alternative text, which is the model's and said to be "probably" that."""
		task.activity = "fixing a document's accessibility"
		ready = list(fixing.ready)
		pictures = [one for one in ready if one.fix.op == chataccess.GIVE_ALT]
		notes = []
		notProposed = []
		with contextlib.ExitStack() as stack:
			llm = chosen = None
			if pictures:
				llm, chosen = self._accessModel(stack, task, record)
				if llm is None or PICTURES not in loadedInputs(chosen):
					seeing = [displayName(entry) for entry in self._seeing()]
					notes.append(chataccess.cannotSeeText(pictures, fixing.name, seeing, model=chosen is not None))
					ready = [one for one in ready if one.fix.op != chataccess.GIVE_ALT]
			instead = [one for one in fixing.found if one.fix is None]
			copyName = os.path.basename(fixing.copy)
			if not ready:
				show(chataccess.fixedText(copyName, fixing.place, [], [], None, instead, notes=notes), asIs=True)
				turn.forModel = chataccess.notCheckedText("nothing could be fixed")
				return
			question = chataccess.copyQuestion(fixing.name, copyName, fixing.place, len(ready), any(
				one.fix.op == chataccess.GIVE_ALT for one in ready), fixing.elsewhere)
			if self._ask(question, [chataccess.COPY_YES, chataccess.COPY_NO], task) != 0:
				show(chataccess.NOT_CHANGED, asIs=True)
				turn.forModel = chataccess.notCheckedText("the user said no to the copy")
				return
			states = os.path.join(self._workDir(), chataccess.PREFIX + uuid.uuid4().hex[:12])
			backups = editModule.Backups(states)
			done, skipped, failed = [], [], []
			made = stopped = False
			try:
				for number, finding in enumerate(ready, 1):
					task.check()
					fix = finding.fix
					proposal, byModel = fix.new, False
					if fix.op == chataccess.GIVE_ALT:
						task.activity = f"proposing alternative text for {finding.place}"
						proposal, byModel = self._altProposal(fixing, finding, llm, task), True
						if not proposal:
							notProposed.append(finding)
							continue
					task.activity = "fixing a document's accessibility"
					picked = self._ask(chataccess.fixQuestion(number, len(ready), finding, proposal, byModel),
						[chataccess.FIX_YES, chataccess.FIX_SKIP, chataccess.FIX_STOP], task)
					if picked == 1:
						skipped.append(chataccess.skippedLine(finding))
						continue
					if picked != 0:
						stopped = True
						break
					if not made:
						# The copy is made of the original as it was checked, and only while it still is.
						try:
							with open(fixing.path, "rb") as handle:
								now = handle.read()
						except OSError:
							now = b""
						if chatsave.digest(now) != fixing.digest:
							show(chataccess.CHANGED_SINCE.format(name=fixing.name), asIs=True)
							turn.forModel = chataccess.notCheckedText("the document changed while it was being fixed")
							return
						try:
							writeModule.save(fixing.copy, fixing.data)
						except FileExistsError:
							fixing.copy = writeModule.freePath(os.path.dirname(fixing.copy), chataccess.copyStem(fixing.name),
								fixing.ending)
							copyName = os.path.basename(fixing.copy)
							writeModule.save(fixing.copy, fixing.data)
						made = True
					ok, why = self._accessCommit(fixing, finding, proposal, message, task, backups)
					if ok:
						done.append(chataccess.doneLine(finding, proposal))
					else:
						failed.append(why)
			except OSError as e:
				failed.append(f"The copy could not be made: {e}")
			finally:
				import shutil
				shutil.rmtree(states, ignore_errors=True)
			left = recorded = None
			if made:
				try:
					with open(fixing.copy, "rb") as handle:
						final = handle.read()
				except OSError:
					final = b""
				recorded = self._recordSaved(fixing.copy, fixing.ending, fixing.place, message, final)
				try:
					again = documentsModule.read(fixing.copy, stop=task.cancel)
					now = chataccess.only(chataccess.findings(again, editModule.readOnly(fixing.copy, again)), fixing.subjects)
					left = [one for one in now if one.fix is not None]
					# What is still to be done by hand is what the copy has now: "no headings" is gone once a line is one.
					instead = [one for one in now if one.fix is None]
				except (documentsModule.DocumentError, editModule.Refused):
					left = None
			notes.append(chataccess.notProposedText(notProposed, fixing.name))
			notes.extend(failed)
			show(chataccess.fixedText(copyName, fixing.place, done, skipped, left, instead, stopped, notes, made=made,
				undo=bool(recorded)), asIs=True)
			turn.forModel = chataccess.forModelText(fixing.name, chataccess.FIX, len(done))


	# --- Idea 4: a scanned PDF made into an accessible document ---

	def _scanItem(self, path, task, say):
		"""A file the message names or the chat checked, read as an attached one is (not attached): a chatdocs.Attached, or
		None where it cannot be read (said)."""
		name = os.path.basename(path)
		if chatpics.isPicture(path):
			try:
				doc = chatpics.readPicture(path)
			except documentsModule.DocumentError as e:
				say(chatscan.UNREADABLE.format(name=name, why=str(e)), "the file could not be read")
				return None
			return chatdocs.Attached(path, doc, 0)
		item, why = self._readFolderFile(path, task)
		if item is None:
			say((chatscan.LOCKED if why == chatfolder.LOCKED else chatscan.UNREADABLE).format(name=name, why=why),
				"the file could not be read")
			return None
		return item

	def _scanSource(self, found, task, say):
		"""The scan, PDF or picture of a page a turn of idea 4 means: the attached one the words mean, the one the chat
		checked just before, a file the words name (found in the user's own folders), or the only one attached; the user
		chooses where several are. None where there is none (said)."""
		if found.item is not None:
			return found.item
		if found.checkedPath:
			attached = next((item for item in self.files if item.path == found.checkedPath), None)
			return attached if attached is not None else self._scanItem(found.checkedPath, task, say)
		if found.name:
			attached = next((item for item in self.files if item.name.lower() == found.name.lower()), None)
			if attached is not None:
				return attached
			finder = self.findFile
			hits = []
			if finder is not None:
				try:
					hits = [hit for hit in finder(found.name, task.cancel) or () if str(hit[0]).lower() == found.name.lower()]
				except Exception:
					hits = []
			if not hits:
				say(chatscan.NOT_FOUND.format(name=found.name), "the file named was not found")
				return None
			path = hits[0][3]
			if len(hits) > 1:
				picked = self._ask(chatscan.SEVERAL.format(name=found.name),
					[f"{hit[0]}, in {hit[1]}" for hit in hits] + [chatscan.NONE_OF_THEM], task)
				if picked is None or not 0 <= picked < len(hits):
					say(chatscan.NOT_CHOSEN, "the user chose no file")
					return None
				path = hits[picked][3]
			if not chatscan.convertible(path):
				say(chatscan.NOT_CONVERTIBLE.format(name=os.path.basename(path)), "it is no scan")
				return None
			task.activity = f"reading {found.name}"
			return self._scanItem(path, task, say)
		can = [item for item in self.files if chatscan.convertible(item.name)]
		if not can:
			if self.files:
				say(chatscan.NOT_CONVERTIBLE.format(name=self.files[-1].name), "no scan is attached")
			else:
				say(chatscan.NO_SOURCE, "no scan is attached")
			return None
		if len(can) == 1:
			return can[0]
		picked = self._ask(chatscan.WHICH, [item.name for item in can] + [chatscan.NONE_OF_THEM], task)
		if picked is None or not 0 <= picked < len(can):
			say(chatscan.NOT_CHOSEN, "the user chose no file")
			return None
		return can[picked]

	def scanTurn(self, found, task, record, message, show, turn):
		"""A scan, a PDF or a picture of a page made into an accessible document, as the user's own message asked
		(claw/chatscan.wish): asked about first, read page by page, put back together by plain code, written as a new file,
		read back and put on the list of changes. Everything said is plain code's; the model only reads what OCR could not."""

		def say(text, note):
			show(text, asIs=True)
			turn.forModel = chatscan.notMadeText(note)

		task.activity = "making a scan into a document"
		if found.unsupported:
			say(chatscan.cannotText(found.unsupported), f"it cannot make a {found.unsupported} file")
			return
		item = self._scanSource(found, task, say)
		if item is None:
			return
		task.check()
		picture = item.doc.kind == chatpics.PICTURE
		total = 1 if picture else int(item.doc.info.get("pages") or 0)
		if not picture and not total:
			say(chatscan.NOTHING_IN_IT.format(name=item.name), "it has no pages")
			return
		first, last = found.pages or (1, total)
		if not picture and (first > total or last > total):
			say(chatscan.NO_PAGES.format(name=item.name, count=chatscan.pagesWords(total)), "those pages are not there")
			return
		numbers = [1] if picture else list(range(first, last + 1))
		scannedPages = set() if picture else set(item.doc.info.get("scanned") or ())
		scanned = [number for number in numbers if number in scannedPages]
		texts = [number for number in numbers if number not in scannedPages] if not picture else []
		folders = self._ownFolders()
		if not folders:
			say(chatscan.NO_FOLDERS, "the user's own folders were not found")
			return
		notes = []
		if found.folder or found.inside:
			wanted = chatsave.Save()
			wanted.folder, wanted.inside = found.folder, found.inside
			try:
				folder, place, _notes = chatsave.folderFor(wanted, folders, lambda question, choices: self._ask(question, choices,
					task))
			except chatsave.Refused as e:
				say(str(e).replace("Nothing was saved.", "Nothing was made."), "the folder could not be used")
				return
		elif item.path and self._ownPlace(item.path, folders):
			folder = os.path.dirname(item.path)
			place = chatsave.placeText(folder, folders)
		else:
			folder = folders.get("documents") or ""
			place = chatsave.placeText(folder, folders) if folder else ""
			if folder:
				# Translators: Said in the question before a scan is made into a document, where the scan is not in the user's
				# own folders.
				notes.append(_("It is not in your own folders, so the new file goes in Documents."))
		if not folder or not os.path.isdir(folder):
			say(chatscan.ONLY_OWN, "the new file has no place in the user's own folders")
			return
		stem = writeModule.cleanName(found.newName) if found.newName else chatscan.copyStem(item.name)
		stem = stem or chatscan.copyStem(item.name)
		ending = found.ending
		if ending:
			path = writeModule.freePath(folder, stem, ending)
			if os.path.basename(path) != stem + ending:
				notes.append(chatsave.NUMBER_NOTE.format(taken=stem + ending, file=os.path.basename(path)))
			shown = os.path.basename(path)
		else:
			path, shown = "", stem
		unread = [number for number in scanned if not self._keptScan(item, number)]
		seconds = len(unread) * self._pageSeconds() if not picture else self._pageSeconds()
		question = chatscan.questionText(item.name, shown, place, ending, len(scanned), len(texts), seconds, notes,
			picture=picture)
		choices = chatscan.choicesFor(ending)
		picked = self._ask(question, choices, task)
		if picked is None or not 0 <= picked < len(choices) - 1:
			say(chatscan.NOT_MADE, "the user said no")
			return
		if not ending:
			ending = chatscan.OFFERED[picked]
			path = writeModule.freePath(folder, stem, ending)
		task.check()
		done = [0]
		try:
			pages = self._scanPages(item, [1] if picture else scanned, task, record, done, picture)
		except taskModule.Cancelled:
			stopped = chatscan.stoppedText(done[0], len(scanned) or 1, kept=item in self.files)
			show(stopped, asIs=True)
			self.speak(stopped)
			turn.forModel = chatscan.notMadeText("the user stopped it")
			raise
		finally:
			if not picture:
				item.pieces = passagesModule.passages(item.doc)
		textBlocks = {}
		for number in texts:
			textBlocks[number] = [block for block in item.doc.blocks if block.address.page == number and block.kind in
				_TEXT_KINDS and (block.kind != modelModule.PICTURE or block.text.strip())]
		rebuilt = scanModule.rebuild(pages, textBlocks)
		today = datetime.date.today() if not callable(getattr(self, "today", None)) else self.today()
		note = chatscan.noteText(item.name, paper.today(today.year, today.month, today.day), bool(scanned) or picture, picture)
		blocks = [modelModule.Block(modelModule.PARAGRAPH, note)] + rebuilt.blocks
		title = writeModule.titleOf(writeModule.tidy(rebuilt.blocks), os.path.splitext(item.name)[0])
		task.check()
		try:
			made = writeModule.build(ending, blocks, title=title, language=self._languageNow())
		except writeModule.NothingToWrite:
			say(chatscan.NOTHING_IN_IT.format(name=item.name), "nothing could be read in it")
			return
		folders = self._ownFolders()
		try:
			if not self._ownPlace(path, folders):
				raise OSError(chatscan.ONLY_OWN)
			try:
				writeModule.save(path, made.data)
			except FileExistsError:
				# Made by something else between the question and now: the next free name, never over it.
				path = writeModule.freePath(folder, stem, ending)
				writeModule.save(path, made.data)
		except OSError as e:
			reason = str(e).strip() or type(e).__name__
			say(chatscan.NOT_WRITTEN.format(reason=reason), "it could not be written")
			return
		file = os.path.basename(path)
		same, readSaid = chatsave.readBack(path, ending, blocks, title, made)
		recorded = self._recordSaved(path, ending, place, message, made.data)
		counts = chatsave.counts(ending, blocks, made)
		show(chatscan.doneText(file, place, ending, item.name, numbers, counts, readSaid, rebuilt, picture=picture,
			scanned=len(scanned), blind=any(page.blind for page in pages), undo=recorded, notes=made.said, total=total), asIs=True)
		turn.forModel = chatscan.forModelText(item.name, file, place)
		self.lastSaved = {"path": path, "file": file, "place": place, "turn": turn}

	def _keptScan(self, item, number):
		"""What was read of a scanned page before, kept with the attached file: {"size", "lines", "parts", "text", "blind"},
		or None."""
		if item.doc.kind == chatpics.PICTURE:
			return item.doc.info.get("scan")
		block = next((one for one in item.doc.of(modelModule.SCANNED) if one.address.page == number), None)
		return block.extra.get("scan") if block is not None else None

	def _scanPages(self, item, numbers, task, record, done, picture=False):
		"""The pages made pictures and read: OCR's words with their places, and the model's words for what OCR read nothing
		in; kept with the attached file, so that a page is read once. [scan.Page]."""
		pages = []
		for count, number in enumerate(numbers, 1):
			task.check()
			kept = self._keptScan(item, number)
			if kept is None:
				task.activity = (f"reading {item.name} with OCR" if picture else f"reading page {number} of {item.name} from its "
					f"picture, {count} of {len(numbers)}")
				started = time.monotonic()
				try:
					image = chatpics.imageOf(item) if picture else self._pageImage(item, number, task)
				except documentsModule.DocumentError as e:
					if not picture:
						chatpics.pageRead(item.doc, number, str(e))
					pages.append(scanModule.Page(number, (1000, 1414), []))
					done[0] = count
					continue
				kept = self._readScan(image, task, record)
				if picture:
					item.doc.info["scan"] = kept
				else:
					block = chatpics.pageRead(item.doc, number, chatpics.seenText(
						chatpics.ocrText(kept["lines"]) if kept["lines"] is not None else kept["text"],
						[said for _box, said in kept["parts"]]))
					if block is not None:
						block.extra["scan"] = kept
					self._pageTimes = (self._pageTimes + [time.monotonic() - started])[-10:]
			pages.append(scanModule.Page(number, kept["size"], kept["lines"], kept["parts"], kept["text"], kept["blind"]))
			done[0] = count
		return pages

	def _readScan(self, image, task, record):
		"""One page's picture read: NVDA's OCR's words with their places, and the parts with ink it read nothing in read by
		the model that sees, each said to be the model's; where OCR cannot be used, the model reads the whole page."""
		lines = self._ocrLines(image, task)
		if lines is None:
			said, note = self._seeParts(image, [(0, 0, image.size[0], image.size[1])], task, record,
				question=chatscan.WHOLE_QUESTION, tokens=chatscan.WHOLE_TOKENS)
			return {"size": image.size, "lines": None, "parts": [], "text": said[0] if said else "", "blind": bool(note)}
		# Bullets OCR read nothing of are measured in the picture, so that a list stays a list.
		scanModule.markBullets(image, lines)
		boxes = chatpics.missed(image, lines)
		said, note = self._seeParts(image, boxes, task, record)
		parts = [(box, said[at] if at < len(said) else "") for at, box in enumerate(boxes)]
		return {"size": image.size, "lines": lines, "parts": parts, "text": "", "blind": bool(note)}


	# --- Idea 6: the tables of a picture, a PDF or a document put into a spreadsheet ---

	def _tablesSource(self, found, task, say):
		"""The picture, PDF or document whose tables a turn of idea 6 means: the attached one the words mean, a file the words
		name (found in the user's own folders), the only one of the kind the words name; the user chooses where several are.
		None where there is none (said)."""
		if found.item is not None:
			return found.item
		if found.name:
			attached = next((item for item in self.files if item.name.lower() == found.name.lower()), None)
			if attached is not None:
				return attached
			finder = self.findFile
			hits = []
			if finder is not None:
				try:
					hits = [hit for hit in finder(found.name, task.cancel) or () if str(hit[0]).lower() == found.name.lower()]
				except Exception:
					hits = []
			if not hits:
				say(chattables.NOT_FOUND.format(name=found.name), "the file named was not found")
				return None
			path = hits[0][3]
			if len(hits) > 1:
				picked = self._ask(chattables.SEVERAL.format(name=found.name),
					[f"{hit[0]}, in {hit[1]}" for hit in hits] + [chattables.NONE_OF_THEM], task)
				if picked is None or not 0 <= picked < len(hits):
					say(chattables.NOT_CHOSEN, "the user chose no file")
					return None
				path = hits[picked][3]
			if chattables.isSheet(path):
				say(chattables.IS_SHEET.format(name=os.path.basename(path)), "it is a spreadsheet already")
				return None
			if not chattables.source(path):
				say(chattables.NOT_SOURCE.format(name=os.path.basename(path)), "it has no tables to read")
				return None
			task.activity = f"reading {found.name}"
			return self._scanItem(path, task, say)
		can = [item for item in self.files if chattables.ofKind(item.name, found.of)]
		if not can:
			if self.files and not found.of:
				last = self.files[-1].name
				say((chattables.IS_SHEET if chattables.isSheet(last) else chattables.NOT_SOURCE).format(name=last),
					"no file with tables is attached")
			else:
				say(chattables.NO_SOURCE, "no file with tables is attached")
			return None
		if len(can) == 1:
			return can[0]
		picked = self._ask(chattables.WHICH, [item.name for item in can] + [chattables.NONE_OF_THEM], task)
		if picked is None or not 0 <= picked < len(can):
			say(chattables.NOT_CHOSEN, "the user chose no file")
			return None
		return can[picked]

	def _keptLines(self, item, number, picture):
		"""The words OCR read on a page or a picture with their places, kept from an earlier turn: (size, lines), or None."""
		if picture:
			kept = item.doc.info.get("ocrLines")
			if kept:
				return kept["size"], kept["lines"]
		kept = self._keptScan(item, number)
		if kept and kept.get("lines") is not None:
			return kept["size"], kept["lines"]
		if not picture:
			block = next((one for one in item.doc.of(modelModule.SCANNED) if one.address.page == number), None)
			if block is not None and block.extra.get("ocrLines"):
				return block.extra["ocrLines"]["size"], block.extra["ocrLines"]["lines"]
		return None

	def _tablePages(self, item, numbers, task, done, picture=False):
		"""The pages read by OCR with their words' places, for their tables: [scan.Page], or None where OCR cannot be used
		here. Only OCR reads them: the model reads only the doubtful cells, later. What was read is kept with the attached
		file, so that a page is read once."""
		pages = []
		for count, number in enumerate(numbers, 1):
			task.check()
			kept = self._keptLines(item, number, picture)
			if kept is None:
				task.activity = (f"reading {item.name} with OCR" if picture else f"reading page {number} of {item.name} with "
					f"OCR, {count} of {len(numbers)}")
				started = time.monotonic()
				try:
					image = chatpics.imageOf(item) if picture else self._pageImage(item, number, task)
				except documentsModule.DocumentError:
					pages.append(scanModule.Page(number, (1000, 1414), []))
					done[0] = count
					continue
				lines = self._ocrLines(image, task)
				if lines is None:
					return None
				kept = (image.size, lines)
				if picture:
					item.doc.info["ocrLines"] = {"size": image.size, "lines": lines}
				else:
					block = next((one for one in item.doc.of(modelModule.SCANNED) if one.address.page == number), None)
					if block is not None:
						block.extra["ocrLines"] = {"size": image.size, "lines": lines}
					self._pageTimes = (self._pageTimes + [time.monotonic() - started])[-10:]
			pages.append(scanModule.Page(number, kept[0], kept[1]))
			done[0] = count
		return pages

	def _textTables(self, item, numbers, task):
		"""The tables of the PDF's pages that hold their text, read from the text with its places: ([tables.Found], [the
		numbers of the pages whose text's places could not be read, read with OCR instead]). A locked PDF's password is asked
		once, used for these pages and kept nowhere."""
		pages, failed, password = [], [], ""
		for number in numbers:
			task.check()
			task.activity = f"reading page {number} of {item.name}"
			try:
				page = tablesModule.pdfPage(item.path, number, password)
			except documentsModule.PasswordNeeded:
				if password:
					page = None
				else:
					password = self._password(item.name, task) or ""
					try:
						page = tablesModule.pdfPage(item.path, number, password) if password else None
					except documentsModule.PasswordNeeded:
						page = None
			if page is None:
				failed.append(number)
			else:
				pages.append(page)
		password = None
		found = tablesModule.fromRebuilt(scanModule.rebuild(pages), {page.number: tablesModule.TEXT for page in pages}) \
			if pages else []
		return found, failed

	def _cellImage(self, item, table, task, picture):
		"""The picture a table read by OCR is in: the picture file, or its page's picture."""
		if picture:
			return chatpics.imageOf(item)
		return self._pageImage(item, table.page, task)

	def _readCells(self, item, chosen, task, record, picture):
		"""The doubtful cells read again by the model that sees, one small picture each, at most chattables.MAX_READ; what is
		written is plain code's (tables.settle). Returns (blind: the chat's model takes in no pictures, small: it is one of the
		very smallest and is not asked, how many were read, how many were not)."""
		doubtful = [(table, doubt) for table in chosen if table.source == tablesModule.OCR and table.boxes
			for doubt in table.doubts]
		if not doubtful:
			return False, False, 0, 0
		from .chattools import _withPicture
		from .engine import EngineError, prepareImage
		runtime = self.plugin.runtime
		blind = small = False
		read = 0
		try:
			with runtime.chatting(self.entry()), runtime.noting(record.speeds), self._inUse():
				chosenEntry = runtime.entry(VISION)
				if chosenEntry is None or PICTURES not in loadedInputs(chosenEntry):
					blind = True
				elif reading.tierOf(chosenEntry) == reading.TINY:
					small = True
				else:
					record.model = displayName(chosenEntry)
					llm = LLM(runtime, task)
					images = {}
					for table, doubt in doubtful[:chattables.MAX_READ]:
						task.check()
						task.activity = f"reading cell {tablesModule.cellName(doubt.row, doubt.col)} again from the picture"
						try:
							box = table.boxes[doubt.row][doubt.col]
						except (IndexError, TypeError):
							box = None
						if not box:
							continue
						if table.page not in images:
							try:
								images[table.page] = self._cellImage(item, table, task, picture)
							except documentsModule.DocumentError:
								images[table.page] = None
						image = images[table.page]
						if image is None:
							continue
						cell = chatpics.crop(image, box, margin=8)
						if 0 < cell.size[1] < chattables.CELL_HEIGHT:
							scale = min(4, -(-chattables.CELL_HEIGHT // cell.size[1]))
							cell = cell.resize((cell.size[0] * scale, cell.size[1] * scale))
						jpeg = prepareImage(cell, self.pictureSide)
						messages = [{"role": "system", "content": prompts.seeing()}, _withPicture(
							{"role": "user", "content": chattables.cellQuestion(table, doubt.row, doubt.col)}, jpeg)]
						try:
							answer = llm.converse(VISION, messages, chattables.CELL_TOKENS, "off", exact=True) or ""
						except (LLMError, EngineError):
							continue
						read += 1
						left = tablesModule.settle(table, doubt, answer)
						table.doubts = [one for one in table.doubts if one is not doubt] + ([left] if left is not None else [])
						table.doubts.sort(key=lambda one: (one.row, one.col))
		except ModelMissing:
			blind = True
		return blind, small, read, len(doubtful) - read

	def tablesTurn(self, found, task, record, message, show, turn):
		"""The tables of a picture, a PDF or a document put into a spreadsheet, as the user's own message asked
		(claw/chattables.wish): read with their places (a PDF's own text, or OCR), checked cell by cell by plain code, the
		doubtful cells read again by the model that sees, asked about first, written as a new file with a sheet of the cells
		to check, read back and put on the list of changes. Everything said is plain code's."""

		def say(text, note):
			show(text, asIs=True)
			turn.forModel = chattables.notMadeText(note)

		task.activity = "putting tables into a spreadsheet"
		if found.unsupported:
			say(chattables.cannotText(found.unsupported), f"it cannot make a {found.unsupported} file")
			return
		item = self._tablesSource(found, task, say)
		if item is None:
			return
		task.check()
		picture = item.doc.kind == chatpics.PICTURE
		isPdf = item.name.lower().endswith(".pdf")
		exact, ocrPages, textPages = [], [], []
		if picture:
			ocrPages = [1]
		elif isPdf:
			total = int(item.doc.info.get("pages") or 0)
			if not total:
				say(chattables.noTableText(item.name), "it has no pages")
				return
			first, last = found.pages or (1, total)
			if first > total or last > total:
				say(chattables.NO_PAGES.format(name=item.name, count=chattables.pagesWords(total)), "those pages are not there")
				return
			numbers = list(range(first, last + 1))
			scannedPages = set(item.doc.info.get("scanned") or ())
			textPages = [number for number in numbers if number not in scannedPages]
			exact, failed = self._textTables(item, textPages, task)
			textPages = [number for number in textPages if number not in failed]
			ocrPages = sorted([number for number in numbers if number in scannedPages] + failed)
		else:
			exact = tablesModule.fromDocument(item.doc)
		if not ocrPages:
			if not exact:
				say(chattables.noTableText(item.name, found.pages if isPdf else None), "it has no table")
				return
			if found.table is not None and not -1 == found.table and found.table > len(exact):
				say(chattables.noSuchTableText(item.name, len(exact), found.table), "that table is not there")
				return
		folders = self._ownFolders()
		if not folders:
			say(chattables.NO_FOLDERS, "the user's own folders were not found")
			return
		notes = []
		if found.folder or found.inside:
			wanted = chatsave.Save()
			wanted.folder, wanted.inside = found.folder, found.inside
			try:
				folder, place, _notes = chatsave.folderFor(wanted, folders, lambda question, choices: self._ask(question, choices,
					task))
			except chatsave.Refused as e:
				say(str(e).replace("Nothing was saved.", "Nothing was made."), "the folder could not be used")
				return
		elif item.path and self._ownPlace(item.path, folders):
			folder = os.path.dirname(item.path)
			place = chatsave.placeText(folder, folders)
		else:
			folder = folders.get("documents") or ""
			place = chatsave.placeText(folder, folders) if folder else ""
			if folder:
				notes.append(chattables.OUTSIDE_NOTE)
		if not folder or not os.path.isdir(folder):
			say(chattables.ONLY_OWN, "the new file has no place in the user's own folders")
			return
		stem = writeModule.cleanName(found.newName) if found.newName else chattables.copyStem(item.name)
		stem = stem or chattables.copyStem(item.name)
		ending = found.ending
		if ending:
			path = writeModule.freePath(folder, stem, ending)
			if os.path.basename(path) != stem + ending:
				notes.append(chatsave.NUMBER_NOTE.format(taken=stem + ending, file=os.path.basename(path)))
			shown = os.path.basename(path)
		else:
			path, shown = "", stem
		unread = [number for number in ocrPages if self._keptLines(item, number, picture) is None]
		seconds = len(unread) * self._pageSeconds()
		count = len(exact) if not ocrPages or exact else 0
		question = chattables.questionText(item.name, shown, place, ending, count, bool(exact), 0 if picture else len(ocrPages),
			len(textPages), seconds, notes, picture=picture, kind="pdf" if isPdf else "document", which=found.table,
			pages=found.pages if isPdf else None)
		choices = chattables.choicesFor(ending)
		picked = self._ask(question, choices, task)
		if picked is None or not 0 <= picked < len(choices) - 1:
			say(chattables.NOT_MADE, "the user said no")
			return
		if not ending:
			ending = chattables.OFFERED[picked]
			path = writeModule.freePath(folder, stem, ending)
		task.check()
		read = list(exact)
		if ocrPages:
			done = [0]
			try:
				pages = self._tablePages(item, ocrPages, task, done, picture)
			except taskModule.Cancelled:
				stopped = chattables.stoppedText(done[0], len(ocrPages))
				show(stopped, asIs=True)
				self.speak(stopped)
				turn.forModel = chattables.notMadeText("the user stopped it")
				raise
			if pages is None:
				say(chattables.NO_OCR.format(what=chattables.whatText("pdf" if isPdf else "", picture)), "OCR cannot be used")
				return
			read = sorted(read + tablesModule.fromRebuilt(scanModule.rebuild(pages), {number: tablesModule.OCR for number in
				ocrPages}), key=lambda table: table.page)
		if not read:
			say(chattables.noTableText(item.name, found.pages if isPdf else None, ocr=bool(ocrPages)), "no table was found")
			return
		if found.table is not None:
			if found.table == -1:
				read = read[-1:]
			elif found.table > len(read):
				say(chattables.noSuchTableText(item.name, len(read), found.table), "that table is not there")
				return
			else:
				read = [read[found.table - 1]]
		agreed = []
		for table in read:
			doubts, sure = tablesModule.check(table)
			table.doubts = doubts
			agreed.extend(name for name in sure if name not in agreed)
		task.check()
		blind, small, readAgain, notRead = self._readCells(item, read, task, record, picture)
		task.check()
		title = os.path.splitext(item.name)[0]
		blocks = []
		for index, table in enumerate(read, 1):
			heading = table.heading or (f"Table {index}" if len(read) > 1 else title)
			blocks.append(modelModule.Block(modelModule.HEADING, heading, level=1))
			blocks.append(modelModule.Block(modelModule.TABLE, "", rows=[list(row) for row in table.rows], headerRows=1))
		sheets, _said = writeModule.sheetsOf(blocks, title)
		for table, sheet in zip(read, sheets):
			table.sheet = sheet[0]
		offsets = {}
		if ending == ".csv":
			before = 0
			for index, table in enumerate(read):
				offsets[index] = before
				before += len(table.rows) + 1
		cells = chattables.checkedCells(read, offsets if ending == ".csv" else None)
		checkSheet = ""
		if cells and ending != ".csv":
			blocks.append(modelModule.Block(modelModule.HEADING, chattables.CHECK_SHEET, level=1))
			blocks.append(modelModule.Block(modelModule.TABLE, "", rows=chattables.checkRows(cells), headerRows=1))
			checkSheet = writeModule.sheetsOf(blocks, title)[0][-1][0]
		task.check()
		try:
			made = writeModule.build(ending, blocks, title=title, language=self._languageNow())
		except writeModule.NothingToWrite:
			say(chattables.noTableText(item.name), "nothing could be written")
			return
		folders = self._ownFolders()
		try:
			if not self._ownPlace(path, folders):
				raise OSError(chattables.ONLY_OWN)
			try:
				writeModule.save(path, made.data)
			except FileExistsError:
				# Made by something else between the question and now: the next free name, never over it.
				path = writeModule.freePath(folder, stem, ending)
				writeModule.save(path, made.data)
		except OSError as e:
			reason = str(e).strip() or type(e).__name__
			say(chattables.NOT_WRITTEN.format(reason=reason), "it could not be written")
			return
		file = os.path.basename(path)
		same, readSaid = chatsave.readBack(path, ending, blocks, title, made)
		recorded = self._recordSaved(path, ending, place, message, made.data)
		sure = chattables.sureText(read, cells, agreed, ending, blind=blind, small=small, read=readAgain, unread=notRead,
			checkSheet=checkSheet)
		what = chattables.whatText("pdf" if isPdf else "", picture)
		kept = [line for line in made.said if line.startswith("Only the first")]
		show(chattables.doneText(file, place, ending, item.name, what, read, readSaid, sure, notes=kept, undo=recorded),
			asIs=True)
		turn.forModel = chattables.forModelText(item.name, file, place)
		self.lastSaved = {"path": path, "file": file, "place": place, "turn": turn}

	# --- Idea 5: a form filled in ---

	def _formSource(self, found, task, say):
		"""The form a turn of idea 5 means, as (its name, its path): the attached one the words mean, a file the words name
		(attached, or found in the user's own folders), or the only form attached; the user chooses where several are. None
		where there is none (said)."""
		if found.item is not None:
			return found.item.name, found.item.path
		if found.name:
			attached = next((item for item in self.files if item.name.lower() == found.name.lower()), None)
			if attached is not None:
				return attached.name, attached.path
			finder = self.findFile
			hits = []
			if finder is not None:
				try:
					hits = [hit for hit in finder(found.name, task.cancel) or () if str(hit[0]).lower() == found.name.lower()]
				except Exception:
					hits = []
			if not hits:
				say(chatform.NOT_FOUND.format(name=found.name), "the file named was not found")
				return None
			path = hits[0][3]
			if len(hits) > 1:
				picked = self._ask(chatform.SEVERAL.format(name=found.name),
					[f"{hit[0]}, in {hit[1]}" for hit in hits] + [chatform.NONE_OF_THEM], task)
				if picked is None or not 0 <= picked < len(hits):
					say(chatform.NOT_CHOSEN, "the user chose no file")
					return None
				path = hits[picked][3]
			return os.path.basename(path), path
		can = [item for item in self.files if os.path.splitext(item.name)[1].lower() in chatform.FILLED]
		if not can:
			if self.files:
				name = self.files[-1].name
				say(chatform.NOT_FILLED_KIND.format(name=name, kind=chatform.kindOfFile(name)), "it is no form VisionClaw fills")
			else:
				say(chatform.NO_SOURCE, "no form is attached")
			return None
		if len(can) == 1:
			return can[0].name, can[0].path
		picked = self._ask(chatform.WHICH, [item.name for item in can] + [chatform.NONE_OF_THEM], task)
		if picked is None or not 0 <= picked < len(can):
			say(chatform.NOT_CHOSEN, "the user chose no file")
			return None
		return can[picked].name, can[picked].path

	def _formMemories(self):
		"""The texts of what the user asked VisionClaw to remember, the newest last; never what VisionClaw noticed by itself
		(an observed memory is learned, not said by the user). Only read: nothing is kept or counted."""
		store = getattr(self.plugin, "memories", None)
		try:
			entries = list(store.all()) if store is not None else []
		except Exception:
			return []
		entries = [entry for entry in entries if not getattr(entry, "observed", "")]
		entries.sort(key=lambda entry: getattr(entry, "time", 0) or 0)
		return [getattr(entry, "body", "") for entry in entries]

	def _askText(self, question, task):
		"""A typed answer to the chat's own question: the text ("" where the user left it empty), or None where they pressed
		Escape, nobody can be asked or the turn was stopped. Nothing of it is written to the log (the chat's thread is
		quiet)."""
		ask = getattr(self, "askText", None)
		if ask is None:
			return None
		try:
			answer = ask(question, task.cancel)
		except Exception:
			return None
		task.check()
		return answer.strip() if isinstance(answer, str) else None

	def _formModel(self, got, empty, task, record):
		"""Words the message gave that no label names, each put into the empty field the chat's model chooses for it in one
		small form (a field as listed, or none); never asked of the very smallest models. Returns what is left unplaced."""
		left = list(got.loose)
		if not left or not empty():
			return left
		with contextlib.ExitStack() as stack:
			llm, chosen = self._accessModel(stack, task, record)
			if llm is None or reading.tierOf(chosen) == reading.TINY:
				return left
			unplaced = []
			for key, value, words in left:
				task.check()
				fields = [field for field in empty() if field.kind == formsModule.TEXT or (field.kind in (formsModule.RADIO,
					formsModule.CHOICE) and chatform._option(field, value))]
				if not fields:
					unplaced.append((key, value, words))
					continue
				try:
					answer = llm.json(VISION, prompts.IDENTITY + "\n" + chatform.MATCH_SYSTEM, chatform.matchQuestion(
						words or f"{key} {value}", fields), chatform.matchSchema(fields), maxTokens=60)
				except LLMError:
					answer = None
				field = chatform.matched(answer, fields)
				if field is None or chatform.never(field):
					unplaced.append((key, value, words))
					continue
				if field.kind == formsModule.TEXT:
					got.add(field, value, chatform.MODEL, words or f"{key} {value}")
				else:
					got.add(field, chatform._option(field, value), chatform.MODEL, words or f"{key} {value}")
			return unplaced

	def _askMissing(self, missing, got, task, today, notes):
		"""What is missing asked for one field at a time: typed, or chosen among a field's own choices; a card number or a
		value too long is refused and said. Escape stops the questions, and the rest is left empty."""
		total = len(missing)
		for number, field in enumerate(missing, 1):
			task.check()
			if field.kind in (formsModule.CHECK, formsModule.RADIO, formsModule.CHOICE) or (
					chatform.isTodayLabel(field) and today):
				question, choices = chatform.chooseOne(field, number, total, today)
				picked = self._ask(question, choices, task)
				if picked is None or not 0 <= picked < len(choices):
					notes.append(chatform.STOPPED_ASKING)
					return
				if field.kind == formsModule.CHECK:
					if picked == 0:
						got.add(field, True, chatform.CHOSEN)
					else:
						got.unticked.append(field)
					continue
				if field.kind in (formsModule.RADIO, formsModule.CHOICE):
					if picked < len(field.options):
						got.add(field, field.options[picked], chatform.CHOSEN)
					continue
				if picked == 0:
					got.add(field, today, chatform.CLOCK)
					continue
				if picked != 1:
					continue
			typed = self._askText(chatform.askOne(field, number, total), task)
			if typed is None:
				notes.append(chatform.STOPPED_ASKING if getattr(self, "askText", None) is not None else chatform.NO_TYPING)
				return
			if not typed:
				continue
			if chatform.isCardNumber(typed):
				notes.append(chatform.cardTyped(field))
				continue
			if field.maxLength and len(typed) > field.maxLength:
				notes.append(chatform.tooLong(field))
				continue
			got.add(field, typed, chatform.TYPED)

	def formTurn(self, found, task, record, message, show, turn):
		"""A form filled in, as the user's own message asked (claw/chatform.wish): its fields read by plain code, filled from
		the message, what the user asked VisionClaw to remember and the clock; what is missing asked for; one question before
		the copy, every time; a new copy made, checked against the original, read back and put on the list of changes.
		Everything said is plain code's; the model only chooses which empty field words that no label names are for."""

		def say(text, note):
			show(text, asIs=True)
			turn.forModel = chatform.notMadeText(note)

		task.activity = "filling in a form"
		source = self._formSource(found, task, say)
		if source is None:
			return
		name, path = source
		ending = os.path.splitext(name)[1].lower()
		if ending not in chatform.FILLED:
			say(chatform.NOT_FILLED_KIND.format(name=name, kind=chatform.kindOfFile(name)), "it is no form VisionClaw fills")
			return
		try:
			with open(path, "rb") as handle:
				data = handle.read(chatform.MAX_FORM_BYTES + 1)
		except OSError as e:
			say(chatform.UNREADABLE.format(name=name, why=(str(e).strip() or type(e).__name__) + "."), "it could not be read")
			return
		if len(data) > chatform.MAX_FORM_BYTES:
			say(chatform.TOO_LARGE.format(name=name, size=f"{chatform.MAX_FORM_BYTES // (1024 * 1024)} MB"), "it is too large")
			return
		task.check()
		try:
			form = formsModule.read(data, name)
		except formsModule.FormRefused as e:
			say(chatform.UNREADABLE.format(name=name, why=str(e)), "it could not be read as a form")
			return
		if form.kind == "pdf" and formsModule.signed(form):
			say(chatform.SIGNED_PDF.format(name=name), "it is signed")
			return
		chatform.nameFields(form.fields)
		usable = [field for field in form.fields if field.kind not in (formsModule.BUTTON, formsModule.SIGNATURE)
			and not field.readOnly and not chatform.never(field)]
		if not usable:
			say((chatform.NO_FIELDS_PDF if form.kind == "pdf" else chatform.NO_FIELDS_DOCX).format(name=name), "it has no fields")
			return
		now = self.today() if callable(getattr(self, "today", None)) else datetime.date.today()
		today = paper.today(now.year, now.month, now.day)
		got = chatform.given(message, form.fields, today)
		got.facts = [fact for fact in got.facts if fact.field in usable]

		def empty():
			return [field for field in usable if field.kind != formsModule.CHECK and field.empty and not got.has(field)]

		notes = []
		# The message's own words first, also those the model places; what VisionClaw remembers only fills what is left.
		unplaced = self._formModel(got, empty, task, record)
		said = chatform.unplacedText(unplaced)
		if said:
			notes.append(said)
		if found.mine and not found.other:
			chatform.fromMemories(self._formMemories(), usable, got)
		missing = [field for field in usable if field.empty and not got.has(field) and field not in got.unticked]
		if missing:
			choices = [chatform.ASK_EACH, chatform.LEAVE, chatform.STOP]
			picked = self._ask(chatform.missingQuestion(missing), choices, task)
			if picked is None or picked not in (0, 1):
				say(chatform.NOT_MADE, "the user said no")
				return
			if picked == 0:
				self._askMissing(missing, got, task, today, notes)
		order = {field.key: at for at, field in enumerate(form.fields)}
		facts = sorted((fact for fact in got.facts if fact.field in usable), key=lambda fact: order[fact.field.key])
		if not facts:
			say(chatform.NOTHING_GIVEN, "nothing was given for any field")
			return
		neverFields = list(got.never)
		for field in form.fields:
			why = chatform.never(field)
			# A signature field is read-only to VisionClaw by its kind; one not signed yet is said, as any field never filled.
			if why and not any(field is one for one, _why in neverFields) and (field.value != "signed" if field.kind ==
					formsModule.SIGNATURE else not field.readOnly and field.empty):
				neverFields.append((field, why))
		neverFields.sort(key=lambda pair: order[pair[0].key])
		cards = [field for field in got.cards if field not in [one for one, _why in neverFields]]
		folders = self._ownFolders()
		if not folders:
			say(chatform.NO_FOLDERS, "the user's own folders were not found")
			return
		if found.folder or found.inside:
			wanted = chatsave.Save()
			wanted.folder, wanted.inside = found.folder, found.inside
			try:
				folder, place, _notes = chatsave.folderFor(wanted, folders, lambda question, choices: self._ask(question, choices,
					task))
			except chatsave.Refused as e:
				say(str(e).replace("Nothing was saved.", "Nothing was made."), "the folder could not be used")
				return
		elif path and self._ownPlace(path, folders):
			folder = os.path.dirname(path)
			place = chatsave.placeText(folder, folders)
		else:
			folder = folders.get("documents") or ""
			place = chatsave.placeText(folder, folders) if folder else ""
			if folder:
				# Translators: Said in the question before a form is filled in, where the form is not in the user's own
				# folders.
				notes.append(_("It is not in your own folders, so the copy goes in Documents."))
		if not folder or not os.path.isdir(folder):
			say(chatform.ONLY_OWN, "the copy has no place in the user's own folders")
			return
		stem = writeModule.cleanName(found.newName) if found.newName else ""
		stem = stem or chatform.copyStem(name)
		copyPath = writeModule.freePath(folder, stem, ending)
		if os.path.basename(copyPath) != stem + ending:
			notes.append(chatsave.NUMBER_NOTE.format(taken=stem + ending, file=os.path.basename(copyPath)))
		left = [field for field in usable if field.empty and not any(fact.field is field for fact in facts)]
		question = chatform.questionText(name, os.path.basename(copyPath), place, facts, left, neverFields, cards, notes,
			other=found.other, unticked=got.unticked)
		# Asked every time, whatever the settings say: the copy holds the user's own facts.
		if self._ask(question, [chatform.YES, chatform.NO], task) != 0:
			say(chatform.NOT_MADE, "the user said no")
			return
		task.check()
		values = {fact.field.key: fact.value for fact in facts}
		try:
			filled = formsModule.fill(form, data, name, values)
		except formsModule.FormRefused as e:
			say(chatform.NOT_WRITTEN.format(reason=str(e)), "it could not be filled")
			return
		problems = formsModule.verify(form, data, filled, name, values)
		if problems:
			say(chatform.NOT_AS_ASKED.format(problems=" ".join(problems)), "it did not read back as asked")
			return
		try:
			with open(path, "rb") as handle:
				now_ = handle.read(chatform.MAX_FORM_BYTES + 1)
		except OSError:
			now_ = b""
		if now_ != data:
			say(chatform.CHANGED_SINCE.format(name=name), "the form changed meanwhile")
			return
		folders = self._ownFolders()
		try:
			if not self._ownPlace(copyPath, folders):
				raise OSError(chatform.ONLY_OWN)
			try:
				writeModule.save(copyPath, filled)
			except FileExistsError:
				# Made by something else between the question and now: the next free name, never over it.
				copyPath = writeModule.freePath(folder, stem, ending)
				writeModule.save(copyPath, filled)
		except OSError as e:
			say(chatform.NOT_WRITTEN.format(reason=str(e).strip() or type(e).__name__), "it could not be written")
			return
		file = os.path.basename(copyPath)
		readSaid = self._formReadBack(copyPath, form, data, filled, name, values, ending)
		recorded = self._recordSaved(copyPath, ending, place, message, filled, said=(
			f"the filled-in {'PDF form' if ending == '.pdf' else 'Word form'} {file}"))
		after = [note for note in notes if note in (chatform.STOPPED_ASKING, chatform.NO_TYPING) or note.startswith(
			"That looks like") or "takes at most" in note]
		show(chatform.doneText(file, place, len(values), readSaid, neverFields, cards, after, undo=recorded), asIs=True)
		turn.forModel = chatform.forModelText(name, file, place, len(values))
		self.lastSaved = {"path": copyPath, "file": file, "place": place, "turn": turn}

	def _formReadBack(self, path, form, data, filled, name, values, ending):
		"""The copy read again from the disk: the very bytes made, the same check against the original, and Phase 2a's
		reader opening it. The sentence that says so."""
		problems = []
		try:
			with open(path, "rb") as handle:
				disk = handle.read()
		except OSError as e:
			return chatform.NOT_READ_BACK.format(problems=str(e).strip() or type(e).__name__)
		if disk != filled:
			problems.append("The file on the disk is not what was written.")
		else:
			problems.extend(formsModule.verify(form, data, disk, name, values))
		try:
			documentsModule.read(path)
		except documentsModule.DocumentError as e:
			problems.append(f"It could not be read again: {e}")
		if problems:
			return chatform.NOT_READ_BACK.format(problems=" ".join(problems))
		return chatform.readBackText(len(values), ending)


	# --- Idea 7: an attached document proofread ---

	def listedNow(self, turn=None):
		"""Whether the chat's last turn listed a document's suggestions, so that "fix them" means those. turn: the turn being
		answered, whose own message and answer are already in the conversation; then whether the turn before it listed
		them."""
		listed = getattr(self, "lastProofread", None)
		turns = self.conversation.turns
		if not listed or not turns:
			return False
		if turn is None:
			return turns[-1] is listed.get("turn")
		at = next((number for number, one in enumerate(turns) if one is turn), -1)
		return at >= 2 and turns[at - 2] is listed.get("turn")

	def _proofDocument(self, found, earlier, task, say):
		"""(the attached file, or None; the path of the document a proofreading turn means), or (None, "") where there is
		none (said): the one listed just before, for "fix them"; the attached file the words mean; a file the words name, in
		the user's own folders; else the document attached, asked which where several are."""
		if earlier and earlier.get("path") and not found.name and (found.item is None or found.item.path == earlier["path"]):
			path = earlier["path"]
			return next((item for item in self.files if item.path == path), None), path
		if found.item is not None:
			return found.item, found.item.path
		if found.name:
			attached = next((item for item in self.files if item.name.lower() == found.name.lower()), None)
			if attached is not None:
				return attached, attached.path
			finder = self.findFile
			hits = []
			if finder is not None:
				try:
					hits = [hit for hit in finder(found.name, task.cancel) or () if str(hit[0]).lower() == found.name.lower()]
				except Exception:
					hits = []
			if not hits:
				say(chatproof.NOT_FOUND.format(name=found.name), "the file named was not found")
				return None, ""
			if len(hits) == 1:
				return None, hits[0][3]
			picked = self._ask(chatproof.SEVERAL.format(name=found.name),
				[f"{hit[0]}, in {hit[1]}" for hit in hits] + [chatproof.NONE_OF_THEM], task)
			if picked is None or not 0 <= picked < len(hits):
				say(chatproof.NOT_CHOSEN, "the user chose no file")
				return None, ""
			return None, hits[picked][3]
		files = [item for item in self.files if getattr(item, "path", "")]
		if not files:
			say(chatproof.NO_DOCUMENT, "no document is attached")
			return None, ""
		texts = [item for item in files if os.path.splitext(item.name)[1].lower() in chatproof.KINDS]
		if not texts:
			return files[0], files[0].path
		if len(texts) == 1:
			return texts[0], texts[0].path
		picked = self._ask(chatproof.WHICH_DOCUMENT, [item.name for item in texts] + [chatproof.NONE_OF_THEM], task)
		if picked is None or not 0 <= picked < len(texts):
			say(chatproof.NOT_CHOSEN, "the user chose no document")
			return None, ""
		return texts[picked], texts[picked].path

	def proofTurn(self, found, task, record, message, show, turn):
		"""An attached document proofread (claw/chatproof.py): what plain code is sure of found first (Windows' spell checker,
		a word written twice, a lone "i", a space before a comma), then, for the grammar, the model's proposals one place at a
		time, each held against its place; then the list said, or the suggestions gone through one at a time, each asked.
		Everything said is plain code's but a model's proposal, which is said to be the model's."""

		def say(text, note):
			show(text, asIs=True)
			turn.forModel = chatproof.notDoneText(note)

		task.activity = "proofreading a document"
		# Right after a list, its suggestions are used again where the document and what is checked are the same ("fix them",
		# "proofread it in a copy"), so that what was listed is what is asked about.
		earlier = getattr(self, "lastProofread", None) if found.after or self.listedNow(turn) else None
		self.lastProofread = None
		attached, path = self._proofDocument(found, earlier, task, say)
		if not path:
			return
		name = os.path.basename(path)
		ending = os.path.splitext(name)[1].lower()
		if ending not in chatproof.KINDS:
			say(chatproof.notProofreadText(name, ending), "it is no kind of document that is proofread")
			return
		folders = self._ownFolders()
		copyPath = place = ""
		if found.kind == chatproof.FIX:
			if not folders:
				say(chatproof.NO_FOLDERS, "the user's own folders were not found")
				return
			if found.copy:
				if self._ownPlace(path, folders):
					folder = os.path.dirname(path)
				else:
					folder = folders.get("documents") or ""
				if not folder or not os.path.isdir(folder):
					say(chatproof.ONLY_OWN_COPY, "the copy has no place in the user's own folders")
					return
				copyPath = writeModule.freePath(folder, chatproof.copyStem(name), ending)
				if not self._ownPlace(copyPath, folders):
					say(chatproof.ONLY_OWN_COPY, "the copy has no place in the user's own folders")
					return
				place = chatsave.placeText(folder, folders)
			else:
				if not self._ownPlace(path, folders):
					say(chatproof.ONLY_OWN_ORIGINAL.format(name=name), "the document is not in the user's own folders")
					return
				reason = editModule.refusal(path)
				if reason:
					say(reason + chatproof.COPY_OFFER, "the document may not be changed now")
					return
		task.check()
		try:
			original = editModule.readOnly(path, stop=task.cancel)
		except documentsModule.Stopped:
			raise taskModule.Cancelled()
		except editModule.Refused as e:
			say(chatproof.UNREADABLE.format(name=name, why=str(e).replace(" " + editModule.NOTHING, "")), "it could not be read")
			return
		digest = original.digest
		if earlier and earlier.get("path") == path and earlier.get("digest") != digest:
			say(chatproof.CHANGED_SINCE.format(name=name), "the document changed since it was proofread")
			return
		what = found.what or (earlier.get("what") if earlier else "") or chatproof.ALL
		if earlier and earlier.get("path") == path and earlier.get("found") is not None and what == earlier.get("what"):
			result = earlier["found"]
		else:
			result = self._proofFind(original, name, what, task, record)
			if result is None:
				say(chatproof.NOT_DONE, "the user said no")
				return
		if found.kind == chatproof.LIST:
			show(chatproof.listText(name, result, what), asIs=True)
			turn.forModel = chatproof.forModelText(name, chatproof.LIST, len(result.suggestions))
			self.lastProofread = {"path": path, "digest": digest, "turn": turn, "found": result, "what": what, "name": name}
			return
		if not result.suggestions:
			show(chatproof.nothingText(name, result, what), asIs=True)
			turn.forModel = chatproof.notDoneText("it found nothing to suggest")
			return
		self._proofWalk(result, original, path, name, ending, attached, copyPath, place, folders, message, task, show, turn)

	def _proofFind(self, ed, name, what, task, record):
		"""What plain code finds (chatproof.find, with Windows' spell checker made for this turn and let go after it), then,
		for the grammar, the model's proposals, one place at a time, each held against its place (chatproof.held), and its
		choice among Windows' suggestions for a misspelt word. The very smallest models are asked nothing. A long job of the
		model is asked about first, with the choice of the spelling alone. None where the user said no."""
		speller = None
		factory = getattr(self, "speller", None)
		try:
			if callable(factory):
				try:
					speller = factory()
				except Exception:
					speller = None
			task.activity = "checking the spelling"
			found = chatproof.find(ed, speller, what)
			task.check()
			if what not in (chatproof.GRAMMAR, chatproof.ALL):
				return found
			with contextlib.ExitStack() as stack:
				llm, chosen = self._accessModel(stack, task, record)
				if llm is None:
					found.notes.model = chatproof.NO_MODEL
					return found
				if reading.tierOf(chosen) == reading.TINY:
					found.notes.model = chatproof.TOO_SMALL
					return found
				places = chatproof.modelUnits(ed)
				if len(places) > chatproof.MODEL_PLACES:
					found.notes.left = len(places) - chatproof.MODEL_PLACES
					places = places[:chatproof.MODEL_PLACES]
				readRate, writeRate = self._rates()
				seconds = chatproof.estimate(places, readRate, writeRate)
				if places and seconds > chatproof.ASK_SECONDS:
					picked = self._ask(chatproof.longQuestion(name, len(places), seconds, bool(readRate and writeRate)),
						[chatproof.LONG_YES, chatproof.LONG_SPELLING, chatproof.LONG_NO], task)
					if picked == 1:
						found.notes.model = chatproof.SPELLING_CHOSEN
						found.notes.left = 0
						places = []
					elif picked != 0:
						return None
				for number, (index, unit) in enumerate(places, 1):
					task.check()
					task.activity = f"proposing changes of wording, {number} of {len(places)}"
					try:
						answer = llm.json(VISION, prompts.IDENTITY + "\n" + chatproof.PROPOSE_SYSTEM,
							chatproof.proposeQuestion(name, unit.where(), unit.text), chatproof.proposeSchema(),
							maxTokens=chatproof.PROPOSE_TOKENS + len(unit.text) // 3)
					except LLMError:
						found.notes.failed += 1
						continue
					dropped = []
					kept = chatproof.held(index, unit, answer, speller, found.taken.get(index, ()), dropped)
					# A proposal of a stretch plain code found already is the same mistake: not said as dropped.
					found.notes.dropped += dropped.count(chatproof.NOT_HELD)
					found.add(kept)
				chosenCount = 0
				for suggestion in found.suggestions:
					if suggestion.kind != chatproof.MISSPELT or suggestion.sure or len(suggestion.choices) < 2:
						continue
					if chosenCount >= chatproof.MAX_CHOSEN:
						break
					task.check()
					chosenCount += 1
					task.activity = "choosing among Windows' suggestions"
					first = suggestion.places[0]
					unit = ed.units[first.index]
					start, end = chatproof.sentenceAround(unit.text, first.start, first.end)
					try:
						answer = llm.json(VISION, prompts.IDENTITY + "\n" + chatproof.CHOOSE_SYSTEM,
							chatproof.chooseQuestion(unit.text[start:end], suggestion.word, suggestion.choices),
							chatproof.chooseSchema(suggestion.choices), maxTokens=20)
					except LLMError:
						continue
					chatproof.chosenFirst(suggestion, chatproof.chosenIndex(answer, suggestion.choices))
			found.order()
			return found
		finally:
			close = getattr(speller, "close", None)
			if callable(close):
				try:
					close()
				except Exception:
					pass

	def _proofCommit(self, ed, change, message, task, states, working):
		"""One accepted suggestion made in the working copy with Phase 7b's operation, through the chat's tool edit_document
		(checked before it is written, written whole, read back and checked): (True, "") or (False, the sentence why not)."""
		from .chattools import editTool
		task.editPlan = {"asked": message, "ed": ed, "change": change, "backups": states, "work": self._workDir()}
		try:
			registry = toolsModule.Registry()
			registry.add(editTool())
			worked, said = registry.call(task, "edit_document", {"asked": message, "document": working})
		finally:
			task.editPlan = None
		result = toolsModule.lastResult(task)
		done = result.data.get("done") if result is not None and isinstance(result.data, dict) else None
		if not worked or done is None:
			return False, said or "it could not be made"
		return True, ""

	def _proofWalk(self, found, original, path, name, ending, attached, copyPath, place, folders, message, task, show, turn):
		"""The suggestions gone through one at a time, each asked; each accepted one made with Phase 7b's operation in a
		working copy in the work folder, checked; at the end the changes checked together against the document as it was
		read, and written once: into the original, with one backup and one entry on the list of changes, so that "undo that"
		puts all of it back at once; or into a new copy where the user asked for one. Escape writes nothing. The working copy
		is taken away however the turn ends."""
		task.activity = "going through the suggestions"
		suggestions = list(found.suggestions)
		total = len(suggestions)
		data = original.data
		work = os.path.join(self._workDir(), chatproof.PREFIX + uuid.uuid4().hex[:12])
		working = os.path.join(work, name)
		done, skipped, failed, left, applied = [], [], [], [], []
		parts = set()
		stopped = introduced = False
		copyName = os.path.basename(copyPath) if copyPath else ""
		try:
			os.makedirs(work, exist_ok=True)
			with open(working, "wb") as handle:
				handle.write(data)
			states = editModule.Backups(os.path.join(work, "states"))
			try:
				ed = editModule.load(working, stop=task.cancel)
			except documentsModule.Stopped:
				raise taskModule.Cancelled()
			except editModule.Refused as e:
				# The file cannot be edited at all (macros, a signature): said before anything is asked.
				show(chatproof.NOT_WRITTEN.format(name=name, why=str(e).replace(" " + editModule.NOTHING, "").strip()),
					asIs=True)
				turn.forModel = chatproof.notDoneText("the document cannot be edited")
				return
			try:
				for number, suggestion in enumerate(suggestions, 1):
					task.check()
					if ed is None:
						ed = editModule.load(working, stop=task.cancel)
					units = chatproof.located(ed, suggestion)
					if not units:
						left.append(chatproof.skippedLine(suggestion))
						continue
					try:
						change = ed.plan(editModule.Replace(suggestion.old, suggestion.new, units))
					except editModule.Refused as e:
						failed.append(chatproof.failedLine(suggestion, str(e)))
						continue
					before, after = chatproof.beforeAfter(units[0].text, suggestion.old, suggestion.new)
					intro = "" if introduced else chatproof.introText(name, total, copyName, place)
					introduced = True
					question = chatproof.questionText(number, total, suggestion, before, after,
						[unit.where() for unit in units], intro)
					picked = self._ask(question, chatproof.choicesFor(suggestion), task)
					answer, choice = chatproof.pickedOf(suggestion, picked)
					if answer == "skip":
						skipped.append(chatproof.skippedLine(suggestion))
						continue
					if answer == "stop":
						stopped = True
						break
					new = suggestion.choices[choice]
					if choice:
						try:
							change = ed.plan(editModule.Replace(suggestion.old, new, units))
						except editModule.Refused as e:
							failed.append(chatproof.failedLine(suggestion, str(e)))
							continue
					ok, why = self._proofCommit(ed, change, message, task, states, working)
					ed = None
					if ok:
						done.append(chatproof.doneLine(suggestion, new, len(units)))
						applied.append((suggestion.old, new))
						parts.update(change.parts)
					else:
						failed.append(chatproof.failedLine(suggestion, why))
			except taskModule.Cancelled:
				show(chatproof.escapedText(name, len(done), bool(copyPath)), asIs=True)
				turn.forModel = chatproof.notDoneText("the user stopped it, and nothing was changed")
				raise
			except editModule.Refused as e:
				failed.append(str(e))
			written = recorded = False
			until = ""
			if done:
				written, recorded, until, copyPath = self._proofWrite(original, path, name, ending, working, data, applied,
					parts, copyPath, folders, place, attached, message, failed)
				copyName = os.path.basename(copyPath) if copyPath else ""
			notes = chatproof.notesText(found.notes, name)
			show(chatproof.doneText(name, total, done, skipped, failed, left, stopped, notes, written, copyName, place, until,
				undo=recorded), asIs=True)
			turn.forModel = chatproof.forModelText(name, chatproof.FIX, len(done) if written else 0)
		finally:
			shutil.rmtree(work, ignore_errors=True)

	def _proofWrite(self, original, path, name, ending, working, data, applied, parts, copyPath, folders, place, attached,
			message, failed):
		"""The accepted changes, made in the working copy, checked together against the document as it was read (every other
		part of the file byte for byte, every changed block the old one with the accepted changes made) and written once.
		Returns (written, recorded on the list of changes, the day the backup is kept until, the copy's path)."""
		try:
			with open(working, "rb") as handle:
				final = handle.read()
		except OSError as e:
			failed.append(chatproof.NOT_WRITTEN.format(name=name, why=str(e)))
			return False, False, "", copyPath
		problem = ""
		if ending not in (".txt", ".md", ".csv"):
			try:
				differ = rezipModule.sameExcept(data, final, set(parts))
			except rezipModule.ZipRefused as e:
				differ = [str(e)]
			if differ:
				problem = f"other parts of the file changed ({', '.join(differ)})"
		if not problem:
			try:
				problem = chatproof.composite(original.doc, documentsModule.read(working), applied)
			except documentsModule.DocumentError as e:
				problem = f"the changed file cannot be read ({e})"
		if problem:
			failed.append(chatproof.CHECKED_WRONG.format(problem=problem, name=name))
			return False, False, "", copyPath
		if copyPath:
			try:
				try:
					writeModule.save(copyPath, final)
				except FileExistsError:
					copyPath = writeModule.freePath(os.path.dirname(copyPath), chatproof.copyStem(name), ending)
					if not self._ownPlace(copyPath, folders):
						raise OSError(chatproof.ONLY_OWN_COPY)
					writeModule.save(copyPath, final)
				with open(copyPath, "rb") as handle:
					if handle.read() != final:
						raise OSError("it did not read back as written")
			except OSError as e:
				failed.append(chatproof.COPY_NOT_MADE.format(why=str(e).strip() or type(e).__name__))
				return False, False, "", copyPath
			recorded = self._recordSaved(copyPath, ending, place, message, final,
				said=f"the proofread copy {os.path.basename(copyPath)}")
			return True, recorded, "", copyPath
		backups = editModule.Backups(os.path.join(self.plugin.dataDir, editModule.BACKUP_FOLDER))
		try:
			whole = editModule.commitWhole(path, original.digest, final, backups)
		except editModule.Refused as e:
			failed.append(str(e))
			return False, False, "", copyPath
		recorded = self._recordEdited(path, original, whole, message)
		self._readAgain(attached, path)
		return True, recorded, whole.until, copyPath


class AccessFixing:
	"""What the fixes of a document's accessibility need: its name, path, bytes and SHA-256 as checked, the Document read,
	the copy's path and place, whether the original is outside the user's own folders, every problem found, those that
	can be fixed, the kinds asked about, and its ending."""

	def __init__(self, name, path, data, digest, doc, copy, place, elsewhere, found, ready, subjects, ending):
		self.name, self.path, self.data, self.digest, self.doc = name, path, data, digest, doc
		self.copy, self.place, self.elsewhere = copy, place, elsewhere
		self.found, self.ready, self.subjects, self.ending = list(found), list(ready), tuple(subjects or ()), ending


def _near(doc, block, chars=300):
	"""The text of the paragraphs right before and after a picture, for the model that words its alternative text."""
	blocks = doc.blocks
	same = [one for one in blocks if one.address.slide == block.address.slide] if block.address.slide is not None else blocks
	try:
		at = same.index(block)
	except ValueError:
		return ""
	texts = []
	for one in (same[at - 1] if at > 0 else None, same[at + 1] if at + 1 < len(same) else None):
		if one is not None and one.kind in (documentsModule.model.PARAGRAPH, documentsModule.model.HEADING,
				documentsModule.model.ITEM) and one.text.strip():
			texts.append(" ".join(one.text.split()))
	return " ".join(texts)[:chars]


# What of a page whose text the file holds goes into a document made of a partly scanned PDF.
_TEXT_KINDS = (modelModule.HEADING, modelModule.PARAGRAPH, modelModule.ITEM, modelModule.TABLE, modelModule.PICTURE,
	modelModule.MATH, modelModule.CODE)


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
