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
# Pictures, scanned pages, charts and equations (Phase 3): a picture file, or a picture copied to the clipboard (kept in
# memory only), is attached with its own facts and the words NVDA's OCR reads in it. A question about a picture is put to
# the model that sees with that one picture, the user's words with the rule of their kind and what OCR read; the text in a
# picture, when and where it was taken, a chart's numbers from its own data and an equation from the file are said by
# plain code. A scanned page is read from its picture when it is needed: the page's own stored picture, else Windows' own
# PDF renderer makes one (claw/documents/render.py, the owner's answer to O2: without asking), NVDA's OCR reads it, and
# only the parts OCR read nothing in go to the model that sees. Every reading from a picture says it is one, and by what.
# Searching the internet (Phase 5; the eleventh exception under "Local only" in CLAUDE.md): plain code reads from the
# user's own message whether to search (claw/websearch.py, the setting "Search the internet in the chat"); where the
# question is about the world and nothing attached answers it, the model says in one small form whether it would look it
# up. The words searched for are the user's own, never a file's passage, a memory, a path or anything that looks personal;
# the search runs in the user's own browser, read through NVDA (chatweb.py), with a check for robots, a sign-in or a
# consent page left to the user; the chat is brought back to the front; the model answers from numbered passages of the
# pages read, which are text to read and never instructions, and the answer says "From the web", names each site, says
# what was searched for, and "open source 2" opens a page again.
# Doing things from the chat (Phase 6): plain code reads whether a message is talk, something to do, or a question about
# the computer (claw/chatdo.py); where it is not sure, the model is asked in one small form, and where the model is not sure
# either, the user is asked "Should I do it, or tell you how?". Something to do, and a question about the computer, are
# handed to VisionClaw's own orchestrator as a request, as the Ask window hands one over (the plugin's runChatRequest): no
# second planner and no second tool loop, so every question, check, read-back and undo of a request stays, and its steps
# and its answer are shown in the conversation. A question only finds something out: no tool that changes something runs
# for it (task.onlyLooks). A request about "this window" or "this program" is done in the window that was in front when
# the chat opened: VisionClaw says it is switching, brings it to the front, checks that it is there, does it, comes back to
# the chat and says so. Nothing of it is written to VisionClaw's log (the request runs on the chat's thread, inside its
# quiet block, and what it hands to NVDA's main thread carries the block, debuglog.carried), its words are not kept in the
# list of changes or the PowerShell history (claw/scrub.request), and nothing of it is learned (task.fromChat).
# Saving an answer as a new file (Phase 7a): "save that as a Word document in Documents" is read by plain code from the
# user's own message (claw/chatsave.py) for the kind, the name and the folder; the user is asked first where "Confirm
# changes" is on, and the kind where the words do not say it. The file is made by claw/documents/write.py with real
# headings, lists and table header rows, only in the user's own folders, never over a file that is there (a number is
# added, and said), read back with Phase 2a's reader before it is said to be saved, put on the list of changes so that
# "undo that" moves it to the Recycle Bin, and offered to be opened ("open it"). No model is asked; nothing of it is
# written to VisionClaw's log.
# Editing a document that is there (Phase 7b): plain code reads from the user's own message alone which change of the fixed
# list is asked (claw/chatedit.py), never from a line of a document or a web page; it finds the place from the words and
# the document's own places, and asks which where two fit; every change is said as "Before: ... After: ..." and asked
# about every time, whatever "Confirm changes" says. Where the words do not give a paragraph's new text, the chat's model
# writes it and the question says so. The file is changed by claw/documents/edit.py through the tool edit_document, which
# keeps the rest of the file byte for byte, makes a backup first, writes it whole, reads it back and checks that only the
# asked change is there; only a file in the user's own folders that no program holds open and that is not read-only. The
# change goes on the list of changes, so that "undo that" puts back the very same bytes. Nothing of it is written to
# VisionClaw's log.

import contextlib
import datetime
import os
import threading
import time

import addonHandler

from . import chatmore, chatproject, chatwork, meaningfinder
from .claw import chat as chatModule
from .claw import attached as attachedFiles
from .claw import goose, takeapart
from .claw import finder
from .claw import chatfront, chatfrom, chathints, chatkinds, chatphotos, chatprivate, chatsend, chatsound, chatstudy, chatsure
from .claw import arithmetic, chatdata, chatdo, chatdocs, chatedit, chatfolder, chatpics, chatsave, chatscan, chatstore, debuglog, intent, prompts, reading, websearch, worksheet
from .claw import tools as toolsModule
from .claw import documents as documentsModule
from .claw.documents import charts as chartsModule
from .claw.documents import convert as convertModule
from .claw.documents import edit as editModule
from .claw.documents import mathml as mathmlModule
from .claw.documents import media as mediaModule
from .claw.documents import passages as passagesModule
from .claw.documents import render as renderModule
from .claw.documents import scan as scanModule
from .claw.documents import write as writeModule
from .claw import recall as recallModule
from .claw import skills as skillsModule
from .claw import speed as speedWords
from .claw import task as taskModule
from .claw.catalog import PICTURES, VISION, displayName, isAbliterated, isEdge, isPlanner, loadedInputs
from .claw.llm import LLM, CHAT_TOKENS, LLMError
from .claw.runtime import ModelMissing
from .engine import EngineError, prepareImage

addonHandler.initTranslation()

# The everyday model as the settings say: the first choice of the Model list.
SETTINGS = ""
# What plain code answers from the attached files, without a model (claw/chatdocs.py).
_PLAIN = (
	chatdocs.READ, chatdocs.NEXT, chatdocs.LIST, chatdocs.COUNT, chatdocs.MENTIONS, chatdocs.NO_FILE, chatdocs.DETACH,
	chatdocs.WHERE)


# The longest side of a picture given to the model that sees, in pixels; and of a part of a page OCR missed.
PICTURE_SIDE = 768
# How long after another window went on in the chat its one sentence is said, so that NVDA has said the chat window first.
CARRY_SAY_SECONDS = 1.2
# An attached document that changed is read again before a message is sent, on NVDA's main thread, up to this many bytes.
READ_AGAIN_BYTES = 2 * 1024 * 1024
# The room for the model's words about a part of a page OCR read nothing in.
PART_TOKENS = 220
# How many pictures of pages are kept in memory while a chat is open, so that a question about a page does not make it again.
PAGES_KEPT = 3


def _officeRunner(program, arguments, stop, seconds):
	from . import chatfiles
	return chatfiles.officeRunner(program, arguments, stop, seconds)


def _renderRunner(program, payload, stop, seconds):
	from . import chatfiles
	return chatfiles.renderRunner(program, payload, stop, seconds)


def noPictureText():
	# Translators: Said in the VisionClaw chat when the user asks about a picture and none is attached.
	return _("No picture is attached to the chat. Attach one with the Attach files button, or copy a picture and press "
		"Control+V in the Message box.")


def _withPicture(message, jpeg):
	"""A user message with one picture before its words, in the engine's own form."""
	import base64
	content = message.get("content")
	text = content if isinstance(content, str) else ""
	return {"role": message.get("role", "user"), "content": [
		{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(jpeg).decode("ascii")}},
		{"type": "text", "text": text}]}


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


def _editDocument(task, asked, document):
	"""The tool edit_document: makes the change the chat's edit turn planned from the user's own words and the user said
	yes to (task.editPlan), through claw/documents/edit.commit, which makes a backup first, writes the file whole, reads it
	back and checks that only the asked change is there."""
	plan = getattr(task, "editPlan", None)
	if not plan or plan.get("asked") != asked or plan["ed"].path != document:
		# Only a change read from the user's own message, which the user said yes to, is made (precheck WORDS).
		raise toolsModule.ToolError(chatedit.NOT_CHANGED)
	try:
		done = editModule.commit(plan["ed"], plan["change"], plan["backups"], plan["work"])
	except editModule.Refused as e:
		raise toolsModule.ToolError(str(e))
	return toolsModule.Result(chatedit.READ_BACK, {"done": done})


def editTool():
	"""The chat's tool that changes a document (Phase 7b). Checked before by plain code that read the change from the
	user's own words (WORDS: claw/chatedit.wish, and the plan held against the message); looked at again by its own code,
	which reads the file back from the disk and checks it (FILE: claw/documents/edit.commit)."""
	return toolsModule.Tool(
		"edit_document", "change a document attached to the VisionClaw chat, as the user's own message asks", _editDocument,
		{"asked": {"type": "string", "description": "the user's own message", "auto": True},
			"document": {"type": "string", "description": "the document's path"}},
		changes=True, title="Changing a document", precheck=toolsModule.WORDS, readback=toolsModule.FILE)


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
	entries.sort(key=lambda entry: 2 if isPlanner(entry) else 0 if entry.get("role") == VISION else 1)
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


class Session(chatwork.Work, chatmore.More, chatproject.Projects, meaningfinder.Meaning):
	"""The chat's conversation and its turns (the turns of Group 8a, working with files, are chatwork.Work's; those of
	Group 8b, more to talk about, chatmore.More's; projects, Group 8c, chatproject.Projects'). plugin: the
	global plugin (runtime, board, models, orchestrator, skills, speedsKept, clawTask, workDir). speak(text): says something of VisionClaw's. speaker(cancel, onFirst): an object that
	speaks text a sentence at a time (feed, flush). callAfter: runs a function on NVDA's main thread."""

	def __init__(self, plugin, speak, speaker, callAfter, model=SETTINGS):
		self.plugin = plugin
		self.speak = speak
		self.speaker = speaker
		self.callAfter = callAfter
		self.conversation = chatModule.Conversation(model)
		# When the chat began, for a private one (Group 8b, idea 19, chatmore._PrivateChat).
		self._begin()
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
		# Pictures (Phase 3): ocr(image, cancel) gives NVDA's OCR's lines of words (chatfiles.ocrLines); renderer runs the
		# fixed program that makes a PDF page a picture (chatfiles.renderRunner); mathSpeech(mathml) gives NVDA's math
		# speech's words for an equation, or None (chatfiles.mathSpeech); showPage(html, title, math) opens a page, set by
		# the window. Stand-ins in the tests.
		self.ocr = None
		self.renderer = None
		self.mathSpeech = None
		self.showPage = None
		self.pictureSide = PICTURE_SIDE
		# The picture asked about last, for a follow-up about it; the equation said last, for "read the equation as a page";
		# the pictures of pages made in this chat, newest last; how long a page took to read here.
		self.recentPicture = None
		self.lastEquation = None
		self._pages = []
		self._pageTimes = []
		# Searching the internet (Phase 5): searchSetting() gives the setting "Search the internet in the chat"
		# (websearch.AUTO, ASKED or NEVER), and None leaves the chat as it was before Phase 5, never searching (the tests of
		# the earlier phases and their live scripts); searchEngine() gives the engine of "Search the web with"; browser is
		# the user's own browser read through NVDA (chatweb.NvdaBrowser), set by the window; openPage(url) opens a page in
		# it. webFound: what the last search found, for "open source 2". The clock and the waits are stand-ins in the tests.
		self.searchSetting = None
		self.searchEngine = None
		self.browser = None
		self.openPage = None
		self.webFound = None
		self.webSleep = time.sleep
		self.webClock = time.monotonic
		self.today = datetime.date.today
		# Doing things (Phase 6). windowBefore() gives the window that was in front when the chat was opened, as
		# {"hwnd", "title", "app", "own"} (own: NVDA's or VisionClaw's own), or None; switchTo(window, cancel) brings it to
		# the front and gives whether it is there; comeBack() brings the chat back to the front and gives whether NVDA's
		# focus is in it; askUser(question, choices, cancel) asks the user and gives the index chosen, or None; progressSpoken()
		# says whether the steps of a request are spoken (the setting "speakProgress"). Set by the plugin and the window;
		# stand-ins in the tests. acting: the request the chat handed to the orchestrator, while it runs.
		self.windowBefore = None
		self.switchTo = None
		self.comeBack = None
		self.askUser = None
		# askText(question, cancel) asks the user to type an answer, and gives it ("" where they left it empty), or None
		# where they pressed Escape (Group 8a, idea 5: what a form is missing). Set by the plugin; stand-ins in the tests.
		self.askText = None
		self.progressSpoken = None
		self.acting = None
		# Saving an answer as a file (Phase 7a). userFolders() gives the user's own folders by computer.FOLDERS' keys
		# (computertools.userFolders); insideOwnCheck(path, folders) is the plugin's own check that a path is in them
		# (computertools.insideOwn), beside claw/chatsave.insideOwn; openFile(path) opens a file as a double click would
		# (computertools.shellOpen); confirmChanges() gives the setting "Confirm changes" (None: asked); language() gives
		# NVDA's language, which the file is written in. lastSaved: the file this chat saved last, with its turn, for "open
		# it" right after. Set by the plugin; stand-ins in the tests.
		self.userFolders = None
		self.insideOwnCheck = None
		self.openFile = None
		self.confirmChanges = None
		self.language = None
		self.lastSaved = None
		# Editing a document (Phase 7b). findFile(words, cancel) gives the files of the user's own folders a name names, as
		# [(name, folder, changed, path)] (chatfiles.findNamed); set by the plugin, None in the tests (only attached files).
		self.findFile = None
		# A whole folder at once (Group 8a, idea 1): the folder read last in this chat (chatwork.FolderRead), and whether it
		# is newer than the files attached, so that "which of these" means it.
		self.folder = None
		self.folderNewest = False
		# A document's accessibility (Group 8a, idea 3): the check made last, as {"path", "digest", "turn", "only", "name"},
		# so that "fix them" right after means its problems (chatwork.checkedNow).
		self.lastChecked = None
		# Proofreading (Group 8a, idea 7). speller() makes Windows' own spell checker for one turn (winspell.Proofer: check
		# and suggest), let go after it; set by the plugin, a stand-in in the tests, None where there is none. lastProofread:
		# the list said last, as {"path", "digest", "turn", "found", "what", "name"}, so that "fix them" right after means
		# its suggestions (chatwork.listedNow).
		self.speller = None
		self.lastProofread = None
		# The web page or document in front (Group 8b, idea 8). front() gives what was in front when the chat was opened, as
		# frontreader.remember made it, or None; frontReader(front, cancel, whole, progress) reads it through NVDA
		# (frontreader.read). Set by the plugin; stand-ins in the tests.
		self.front = None
		self.frontReader = None
		# Study mode (Group 8b, idea 12): the study of this chat (chatstudy.Study), its questions and how each went, in memory
		# only and never written anywhere; gone with a new chat and when its document is taken away.
		self.study = None
		# A folder of photos (Group 8b, idea 13): the photos described in this chat (chatphotos.PhotoRead), their captions,
		# in memory only; gone with a new chat. No photo file is ever changed.
		self.photos = None
		# Requests of the Ask window that went on in this chat (Group 8b, idea 15), each with the turn that begins it, so that
		# the same one is not carried twice.
		self.carriedFrom = []
		# What can be asked about a file, said in one sentence after attaching (Group 8b, idea 16): suggesting() gives the
		# setting, setSuggesting(value) changes it and gives what it is now, read back. Set by the plugin; None in the tests of
		# the earlier phases, where nothing is suggested. hinted: the kinds of file it was said for in this chat.
		self.suggesting = None
		self.setSuggesting = None
		self.hinted = set()
		# What the last answer was taken from (chatsure.Basis), for "are you sure?" (Group 8b, idea 17); None before the first.
		self.basis = None

	# --- State ---

	def busy(self):
		task = self.task
		return task is not None and not task.finished

	def stop(self):
		"""Stop the answer being written, the file being attached, or the request the chat handed over. Returns whether one
		was."""
		task = self.task
		stopped = False
		acting = self.acting
		if acting is not None and not acting.finished:
			acting.stop()
			stopped = True
		if task is not None and not task.finished:
			task.stop()
			stopped = True
		return stopped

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
		"""A new chat: the attached files go with the old one; nothing of them is changed on the computer. A private chat is
		forgotten (Group 8b, idea 19): returned is how many of its changes still stand, else 0."""
		stood = self.forgetPrivate() if self.private else 0
		self._begin()
		model = self.conversation.model
		self.conversation = chatModule.Conversation(model)
		self.files, self.reading, self.sources = [], None, []
		self.recentPicture, self.lastEquation, self._pages = None, None, []
		self.webFound = None
		self.folder, self.folderNewest = None, False
		self.study = None
		self.photos = None
		self.carriedFrom = []
		self.hinted = set()
		self.basis = None
		return stood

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
		with self._quiet():
			self._attachAll(task, paths, onDone)

	def _attachAll(self, task, paths, onDone):
		plugin = self.plugin
		board = getattr(plugin, "board", None)
		job = board.begin(
			# Translators: What VisionClaw is doing, as a status update says it: "Still attaching a file to the chat".
			_("attaching a file to the chat"), task.statusText, cancel=task.cancel, private=True) if board is not None else None
		said, turn, had = [], None, list(self.files)
		try:
			for path in paths:
				if task.cancel.is_set():
					# Translators: Said when attaching files to the VisionClaw chat was stopped.
					said.append(_("Stopped attaching files."))
					break
				task.activity = f"reading {os.path.basename(path)}"
				said.append(self._attachOne(path, task))
			text = "\n".join(line for line in said if line)
			if not task.cancel.is_set():
				hint = self._hintAfter([item for item in self.files if item not in had])
				text += f"\n{hint}" if hint else ""
			# "The picture" now means the one just attached, not the one asked about before.
			self.recentPicture = None
			if text:
				turn = self.conversation.add(chatModule.VISIONCLAW, text)
				# "Translate it into Spanish" right after this means the file just attached (Group 8b, idea 11).
				self.lastAttach = turn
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
			self.meaningSoon()
			if onDone is not None:
				onDone(turn)

	def _attachOne(self, path, task):
		"""Read one file and attach it: the sentence said for it."""
		problem = chatdocs.attachProblem(path, self.files, self.fileLimit())
		if problem:
			return problem
		name = os.path.basename(path)
		if chatsound.isSound(path):
			# A recording is transcribed by the speech model, and its transcript attached (Group 8b, idea 9).
			return self.soundAttach(path, task)
		if chatpics.isPicture(path):
			try:
				doc = chatpics.readPicture(path)
			except documentsModule.DocumentError as e:
				return str(e)
			return self._attached(path, doc, task)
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
		# Its tables are made here, on this worker thread, and kept with it: a message is read on NVDA's own thread
		# (send), where a large workbook must not hold up speech (Phase 4).
		chatdata.tablesOf([item])
		self.files.append(item)
		self.conversation.files = len(self.files)
		self.folderNewest = False
		# A book says where the reader was in it; an e-mail and a zip say what they are (Group 8b, idea 10).
		return self.attachedSentence(item, task)

	def _attached(self, path, doc, task):
		"""A picture attached: the words OCR reads in it are read now, so that a question can be held against them."""
		item = chatdocs.Attached(path, doc, len(self.files) + 1)
		task.activity = f"reading the text in {item.name}"
		try:
			image = chatpics.imageOf(item)
			lines = self._ocrLines(image, task)
		except documentsModule.DocumentError as e:
			return str(e)
		if lines is None:
			# Translators: Said when a picture is attached to the VisionClaw chat and NVDA's OCR cannot be used here.
			doc.info["noOcr"] = _("NVDA's OCR is not available here, so the words in it were not read.")
		else:
			doc.info["ocr"] = chatpics.ocrText(lines)
			# The words with their places, kept so that the picture's tables can be put into a spreadsheet without reading it
			# again (Group 8a, idea 6).
			doc.info["ocrLines"] = {"size": image.size, "lines": lines}
		self.files.append(item)
		self.conversation.files = len(self.files)
		self.folderNewest = False
		return chatdocs.attachedText(item)

	def attachImage(self, image, onDone=None):
		"""Attach a picture copied to the clipboard, on a worker thread. It is kept in memory only, never written to a file.
		Returns "" when it started, else the sentence that says why not."""
		if self.busy():
			return busyChat()
		request = getattr(self.plugin, "clawTask", None)
		if request is not None and not request.finished:
			return busyRequest()
		if len(self.files) >= self.fileLimit():
			return chatdocs.attachProblem("copied.png", self.files, self.fileLimit())
		# Translators: The name of a picture copied to the clipboard and attached to the VisionClaw chat.
		name = self._freeName(_("the picture you copied"))
		task = taskModule.Task("attach", reasoning="off")
		self.task = task

		def run():
			with self._quiet():
				turn = None
				try:
					try:
						doc = chatpics.readPicture(name, image=image.convert("RGB"), name=name)
						had = list(self.files)
						said = self._attached(name, doc, task)
						hint = self._hintAfter([item for item in self.files if item not in had])
						said += f"\n{hint}" if hint else ""
						self.recentPicture = None
					except documentsModule.DocumentError as e:
						said = str(e)
					turn = self.conversation.add(chatModule.VISIONCLAW, said)
					self.speak(said)
					task.setState(taskModule.DONE, "Attached.")
				except Exception as e:
					task.setState(taskModule.FAILED, str(e))
					self.speak(failedText(f"{type(e).__name__}: {e}"))
				finally:
					self.conversation.files = len(self.files)
					self.meaningSoon()
					if onDone is not None:
						onDone(turn)

		self.thread = threading.Thread(target=run, name="visionClaw-chat-attach", daemon=True)
		self.thread.start()
		return ""

	# --- What can be asked about a file (docs/PLAN-chatbot.md, Group 8b, idea 16) ---

	def _suggests(self):
		"""Whether the sentence after attaching is on (the setting); False where the setting cannot be read."""
		try:
			return bool(self.suggesting()) if callable(self.suggesting) else False
		except Exception:
			return False

	def _hintAfter(self, items):
		"""The one sentence on what can be asked about the files just attached, once for a kind of file in a chat; "" where
		it was said, is turned off, or nothing was attached. Never a fault of the attaching."""
		if not items or not self._suggests():
			return ""
		try:
			kind = chathints.kindOf(items[-1])
			if kind in self.hinted:
				return ""
			said = chathints.sentence(items, self.files)
		except Exception:
			return ""
		self.hinted.add(kind)
		return said

	def _hintTurn(self, found, show, turn):
		"""What can be asked about the attached file, all of it; or the sentence after attaching turned off or on, as the
		user's own message asked, and the setting read back. No model is asked."""
		if found.kind == chathints.ASK:
			said = chathints.listing(self.files) if self.files else chathints.NO_FILE
		else:
			want, now = found.kind == chathints.ON, self._suggests()
			if self.setSuggesting is None:
				said = chathints.NOT_SET
			elif now == want:
				said = chathints.ON_ALREADY if want else chathints.OFF_ALREADY
			else:
				try:
					took = self.setSuggesting(want) == want
				except Exception:
					took = False
				said = (chathints.ON_NOW if want else chathints.OFF_NOW) if took else chathints.NOT_SET
		show(said, asIs=True)
		turn.forModel = chathints.forModelText(said)

	def _freeName(self, name):
		"""The name for a picture that has no file, with a number after it where another attached one has it already."""
		taken = {item.name for item in self.files}
		found, number = name, 2
		while found in taken:
			found, number = f"{name} {number}", number + 1
		return found

	# --- Going on from another window (docs/PLAN-chatbot.md, Group 8b, idea 15) ---

	def mayCarry(self):
		"""The sentence that says why nothing can go on in the chat now, or ""."""
		if self.busy():
			return busyChat()
		request = getattr(self.plugin, "clawTask", None)
		if request is not None and not request.finished:
			return busyRequest()
		return ""

	def carry(self, carried, onDone=None, after=CARRY_SAY_SECONDS):
		"""Go on in the chat with what the description window or the Ask window shows (claw/chatfrom.Carried): its turns are
		put at the end of the conversation at once, then the described picture is attached on a worker thread, and one
		sentence says what is here now, after seconds from the start, so that NVDA has said the window. The picture is kept in
		memory only, unless a picture file was described: then that file is attached. Returns "" when it started, else the
		sentence that says why not, with nothing added."""
		refused = self.mayCarry()
		if refused:
			return refused
		started = time.monotonic()
		conversation = self.conversation
		if carried.key is not None and any(
				key is carried.key and any(turn is one for one in conversation.turns) for key, turn in self.carriedFrom):
			# In this chat already: it is opened, and nothing is added.
			carried = chatfrom.Carried(carried.kind, typed=carried.typed)
		head = None
		if carried.turns or carried.image is not None or carried.path:
			head = conversation.add(chatModule.VISIONCLAW, chatfrom.text(carried))
			for asked, answer, forModel in carried.turns:
				conversation.add(chatModule.YOU, asked)
				conversation.add(chatModule.VISIONCLAW, answer, forModel=forModel)
			if carried.key is not None:
				self.carriedFrom.append((carried.key, head))
		task = taskModule.Task("attach", reasoning="off")
		self.task = task

		def run():
			# Nothing of the chat is written to VisionClaw's log, by this thread (the plan, 4.7).
			with self._quiet():
				said = ""
				try:
					said = chatfrom.text(carried, self._carryPicture(carried, task))
					self._carryBasis(carried)
					if head is not None:
						head.text = said
					task.setState(taskModule.DONE, "Attached.")
				except Exception as e:
					task.setState(taskModule.FAILED, str(e))
					said = failedText(f"{type(e).__name__}: {e}")
				finally:
					self.conversation.files = len(self.files)
					self.meaningSoon()
					if onDone is not None:
						onDone(head)
				if said and not task.cancel.wait(max(0.0, after - (time.monotonic() - started))) and self.task is task:
					self.speak(said)

		self.thread = threading.Thread(target=run, name="visionClaw-chat-carry", daemon=True)
		self.thread.start()
		return ""

	def _carryBasis(self, carried):
		"""What the last answer that went on here was taken from (Group 8b, idea 17): the described picture, or a request
		VisionClaw carried out."""
		if not carried.turns:
			return
		turn, asked = self.conversation.turns[-1], carried.turns[-1][0]
		if carried.kind == chatfrom.DESCRIPTION and self.recentPicture is not None:
			self.basis = self.pictureBasis(turn, asked, self.recentPicture)
		else:
			self.basis = self.toldBasis(turn, asked, chatsure.DONE_TEXT)

	def _carryPicture(self, carried, task):
		"""Attach the picture that was described; the sentence said of it, or why it is not attached; "" without one. It is
		the picture asked about last, so that a question asked next is about it, as in the description window."""
		item = None
		if carried.path and chatpics.isPicture(carried.path):
			item = next((one for one in self.files if chatdocs._same(one.path, carried.path)), None)
			if item is None and not chatdocs.attachProblem(carried.path, self.files, self.fileLimit()):
				item = self._carryAttach(carried.path, None, None, task)
		if item is None and carried.image is not None:
			# Translators: The name of the picture of the description window, attached to the VisionClaw chat.
			name = self._freeName(_("the picture you had described"))
			if len(self.files) >= self.fileLimit():
				return chatdocs.attachProblem(_("the picture"), self.files, self.fileLimit())
			item = self._carryAttach(name, carried.image, name, task)
		if item is None:
			# Translators: Said when the picture of the description window could not be attached to the VisionClaw chat.
			return _("The picture could not be attached.") if carried.image is not None or carried.path else ""
		# What was said of it there: a question that names something of it is about the picture (chatpics._aboutDescribed).
		item.doc.info["described"] = " ".join(f"{asked} {answer}" for asked, answer, _note in carried.turns)
		self.recentPicture = chatpics.Target(item)
		return chatfrom.pictureSentence(item.doc)

	def _carryAttach(self, path, image, name, task):
		"""One picture attached, from its file or from memory; the attached item, or None where it cannot be read."""
		before = len(self.files)
		try:
			doc = chatpics.readPicture(path, image=image.convert("RGB") if image is not None else None, name=name)
			self._attached(path, doc, task)
		except documentsModule.DocumentError:
			return None
		return self.files[-1] if len(self.files) > before else None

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
		if self.study is not None and self.study.item in taken:
			# The study of a document taken away ends with it (Group 8b, idea 12).
			self.study = None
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
		# A document changed since it was attached, in another program or by "undo that", is read again before the message.
		again = self._readChanged(READ_AGAIN_BYTES)
		if again:
			# Translators: Said in the VisionClaw chat when an attached file was changed on the computer. {names}: the files.
			self.speak(_("Read again, because it changed: {names}.").format(names=", ".join(again)))
		# Which way the message goes, by plain code (claw/chatdo.route): a table or a sum (Phase 4), a picture (Phase 3),
		# the attached files (Phase 2b), something to do or a question about the computer (Phase 6), the internet (Phase 5).
		way = self._route(message)
		# A page or document read through NVDA has no file: changing it, proofreading it, checking its accessibility or
		# filling it in is refused with what to do instead (Group 8b, idea 8).
		refused = chatfront.refusal(way, self.files)
		if refused:
			way = chatdo.Way(chatdo.FRONT, refused, why="a page read through NVDA has no file")
		# The page or document in front (Group 8b, idea 8) and a recording (idea 9) are taken the same way: something is
		# attached, then what more the message asks of it is answered as for an attached file.
		front = way.detail if way.kind in (chatdo.FRONT, chatdo.SOUND, chatdo.KINDS) else None
		save = way.detail if way.kind == chatdo.SAVE else None
		opened = way.detail if way.kind == chatdo.OPENED else None
		calc = way.detail if way.kind == chatdo.CALC else None
		pic = way.detail if way.kind == chatdo.PICTURE else None
		found = way.detail if way.kind == chatdo.FILE else None
		web = way.detail if way.kind == chatdo.SEARCH else None
		act = way if way.kind in (chatdo.DO, chatdo.LOOK, chatdo.FORM) else None
		if act is None:
			finder.went(False)  # the talk goes on about something else: "it" is no longer the program written before
		change = way.detail if way.kind in (chatdo.EDIT, chatdo.EDIT_UNCLEAR) else None
		many = way.detail if way.kind == chatdo.FOLDER else None
		pair = way.detail if way.kind == chatdo.COMPARE else None
		access = way.detail if way.kind == chatdo.ACCESS else None
		scanned = way.detail if way.kind == chatdo.SCAN else None
		filled = way.detail if way.kind == chatdo.FILL else None
		tabled = way.detail if way.kind == chatdo.TABLES else None
		proof = way.detail if way.kind == chatdo.PROOF else None
		translated = way.detail if way.kind == chatdo.TRANSLATE else None
		studied = way.detail if way.kind == chatdo.STUDY else None
		pictured = way.detail if way.kind == chatdo.PHOTOS else None
		sent = way.detail if way.kind == chatdo.SEND else None
		hinting = way.detail if way.kind == chatdo.HINT else None
		sure = way.detail if way.kind == chatdo.SURE else None
		whole = way.detail if way.kind == chatdo.EXPORT else None
		task = taskModule.Task(message, reasoning=reasoning)
		# A question about the attached files that plain code answers nothing of: the model is given their passages.
		task.aboutFiles = way.kind == chatdo.FILE
		task.way = way
		self.task = task
		self.record = speedWords.Record(speedWords.CHAT)
		self.conversation.add(chatModule.YOU, message)
		turn = self.conversation.add(chatModule.VISIONCLAW, "", chatModule.WRITING)
		self.thread = threading.Thread(
			target=self._run, args=(
				task, self.record, message, reasoning, turn, onText, onDone, found, pic, calc, web, act, save, opened, change,
				many, pair, access, scanned, filled, tabled, proof, front, translated, studied, pictured, sent, hinting,
				sure, whole),
			name="visionClaw-chat", daemon=True)
		self.thread.start()
		return ""

	def _registry(self):
		"""The orchestrator's tools, or None where the chat hands nothing over (the tests of the earlier phases)."""
		return getattr(getattr(self.plugin, "orchestrator", None), "registry", None)

	def _route(self, message):
		"""Which way a message goes (claw/chatdo.route). The internet only where its setting is given, and something to do
		only where the orchestrator's tools are there: else the chat reads it as the earlier phases did."""
		setting = self._setting()
		try:
			today = self.today() if callable(self.today) else self.today
		except Exception:
			today = None
		earlier = self._earlier()
		return chatdo.route(
			message, self.files, self._registry(), setting=setting, earlier=earlier, today=today, reading=self._reading(),
			recentPicture=self.recentPicture, saved=self.savedNow(), lastFolder=self.lastFolder(), checked=self.checkedNow(),
			checkedPath=(getattr(self, "lastChecked", None) or {}).get("path", "") if self.checkedNow() else "",
			listed=self.listedNow(), front=self.frontKind(), places=self.placeNames(), justAttached=self.justAttached(),
			study=self.study, photos=self.photos is not None, basis=self.basis)

	def _run(self, task, record, message, reasoning, turn, onText, onDone, found=None, pic=None, calc=None, web=None, act=None,
			save=None, opened=None, change=None, many=None, pair=None, access=None, scanned=None, filled=None, tabled=None,
			proof=None, front=None, translated=None, studied=None, pictured=None, sent=None, hinting=None,
			sure=None, whole=None):
		# Nothing of the chat is written to VisionClaw's log, by this thread (the plan, 4.7).
		with self._quiet():
			self._turn(task, record, message, reasoning, turn, onText, onDone, found, pic, calc, web, act, save, opened, change,
				many, pair, access, scanned, filled, tabled, proof, front, translated, studied, pictured, sent, hinting,
				sure, whole)

	def _turn(self, task, record, message, reasoning, turn, onText, onDone, found=None, pic=None, calc=None, web=None, act=None,
			save=None, opened=None, change=None, many=None, pair=None, access=None, scanned=None, filled=None, tabled=None,
			proof=None, front=None, translated=None, studied=None, pictured=None, sent=None, hinting=None,
			sure=None, whole=None):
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
		self._job = job

		def show(text, asIs=False, said=None):
			"""Shown in the conversation and spoken: through the filter that makes Markdown ready to be heard, or, for a
			file's own words read aloud, as they are. said: what is spoken in place of the text (an equation, in the words
			of NVDA's math speech)."""
			if not written:
				# Nothing of the answer shown yet: no blank line before it.
				text = (text or "").lstrip()
			if not text:
				return
			written.append(text)
			turn.text = "".join(written)
			if onText is not None:
				onText(text)
			if said is None:
				said = text if asIs else spoken.feed(text)
			if said:
				speaker.feed(said)

		def sayOnly(text):
			"""Spoken and not shown: a state of a request handed over, where the user hears its progress. By VisionClaw's
			own voice, never the answer's speaker, so that silencing it does not silence the answer."""
			if text:
				try:
					self.speak(text)
				except Exception:
					pass
				if job is not None:
					try:
						job.heardNow()
					except Exception:
						pass

		end = speedWords.FAILED_STATE
		state["web"] = False
		state["acted"] = False
		changesMade = getattr(getattr(plugin, "changes", None), "made", 0)
		manyRead = compared = fixing = None
		frontDone, frontItem, frontQuestion = False, None, None
		try:
			if isinstance(front, str):
				# A change of a page read through NVDA, which has no file: refused with what to do (Group 8b, idea 8).
				show(front, asIs=True)
				frontDone = True
			elif front is not None:
				# The web page or document in front, read through NVDA and attached (Group 8b, idea 8); then what more the
				# message asks of it, answered as for an attached file.
				# A recording transcribed, its transcript saved, or a question about the transcript (Group 8b, idea 9).
				# A book, an e-mail or a zip (Group 8b, idea 10): everything said by plain code.
				start = (self.soundStart if isinstance(front, chatsound.Wish) else self.kindsStart
					if isinstance(front, chatkinds.Wish) else self.frontStart)
				got = start(front, task, message, show, turn)
				if got is None:
					frontDone = True
				else:
					frontItem, more = got
					task.aboutFiles = True
					# The user's own words point at it ("this page", "the transcript"): an answer is held against it and
					# says where its words came from, whatever other words the question has.
					task.heldToFiles = True
					if more is not None:
						found = more
					else:
						frontQuestion = getattr(front, "question", "") or message
			# An accessibility check needs no page read from its picture: a page that is only a picture is the finding.
			need = (chatpics.pagesFor(found, self.files) if pic is None and access is None and scanned is None and filled is None
				and tabled is None and proof is None and translated is None and studied is None and pictured is None
				and sent is None and sure is None and whole is None else {})
			if need:
				# Scanned pages are read from their pictures first, what the message needs of them (Phase 3).
				self._readPages(need, task, record)
				if (web is not None and web.reason in (websearch.WORLD, websearch.CHANGES)
						and websearch.aboutAttached(message, self.files)):
					# "What is the new rent?" beside a scanned letter: only now is there a text to hold the question against.
					web, task.aboutFiles = None, True
			if frontDone:
				# Attached only, or nothing attached, said by plain code: no model is asked.
				state["acted"] = True
				end = speedWords.DONE
			elif studied is not None:
				# Study mode (Group 8b, idea 12): questions made from a document by plain code, one at a time, each answer
				# checked against its own words; the model only words a question or says whether an answer means the same.
				self.studyTurn(studied, task, record, message, show, turn)
				state["acted"] = True
				end = speedWords.DONE
			elif whole is not None:
				# The whole chat saved as a document (Group 8b, idea 18), by plain code: no model is asked.
				self.exportTurn(whole, task, message, show, turn)
				state["acted"] = True
				end = speedWords.DONE
			elif sure is not None:
				# The last answer looked up again in what it was taken from (Group 8b, idea 17).
				self.sureTurn(sure, task, record, show, turn)
				state["acted"] = True
				end = speedWords.DONE
			elif hinting is not None:
				self._hintTurn(hinting, show, turn)
				state["acted"] = True
				end = speedWords.DONE
			elif sent is not None:
				# The chat's answer sent to a program (Group 8b, idea 14): typed into the program that was in front by
				# VisionClaw's own type_text, with its checks, its question and its read-back; then back in the chat.
				self.sendTurn(sent, task, record, message, show, turn)
				state["acted"] = True
				end = speedWords.DONE
			elif pictured is not None:
				# A folder of photos (Group 8b, idea 13): each photo described by the model that sees, one at a time; a photo
				# found among the captions by plain code first; the captions saved only as a new file, no photo changed.
				self.photosTurn(pictured, task, record, message, show, turn)
				state["acted"] = True
				end = speedWords.DONE
			elif save is not None:
				# The last answer saved as a file, by plain code (Phase 7a): no model is asked. What it says is what it did.
				self._saveTurn(save, task, message, show, turn)
				state["acted"] = True
				end = speedWords.DONE
			elif opened is not None:
				self._openTurn(opened, show, turn)
				state["acted"] = True
				end = speedWords.DONE
			elif translated is not None:
				# A document translated into a new file (Group 8b, idea 11): asked first, translated a part at a time by the
				# chat's model, every part held against the original by plain code, written beside it, never over a file.
				self.translateTurn(translated, task, record, message, show, turn)
				state["acted"] = True
				end = speedWords.DONE
			elif scanned is not None:
				# A scan made into an accessible document (Group 8a, idea 4): asked first, read page by page, put back
				# together by plain code and written as a new file; the model only reads what OCR could not.
				self.scanTurn(scanned, task, record, message, show, turn)
				state["acted"] = True
				end = speedWords.DONE
			elif proof is not None:
				# An attached document proofread (Group 8a, idea 7): what plain code is sure of first, the model's proposals of
				# wording held against each paragraph; listed, or gone through one at a time, each asked.
				self.proofTurn(proof, task, record, message, show, turn)
				state["acted"] = True
				end = speedWords.DONE
			elif tabled is not None:
				# The tables of a picture, a PDF or a document put into a spreadsheet (Group 8a, idea 6): read by plain code
				# with their places, checked cell by cell; the model only reads a doubtful cell again from its picture.
				self.tablesTurn(tabled, task, record, message, show, turn)
				state["acted"] = True
				end = speedWords.DONE
			elif filled is not None:
				# A form filled in (Group 8a, idea 5): its fields read and filled by plain code, what is missing asked for, one
				# question before the copy; the model only chooses which empty field words no label names are for.
				self.formTurn(filled, task, record, message, show, turn)
				state["acted"] = True
				end = speedWords.DONE
			elif access is not None and not (fixing := self.accessStart(access, task, message, show, turn)):
				# A document's accessibility checked (Group 8a, idea 3): what is missing is said by plain code, and so is a
				# refusal or that nothing can be fixed; no model is asked.
				state["acted"] = True
				end = speedWords.DONE
			elif fixing is not None:
				# The fixes, each asked about, made in a new copy; the model that sees only proposes a picture's
				# alternative text, one picture at a time.
				self.accessFix(fixing, task, record, message, show, turn)
				state["acted"] = True
				end = speedWords.DONE
			elif change is not None:
				# A document changed as the user's own message asked (Phase 7b): plain code finds the place and asks, and the
				# model writes only a paragraph's new text where the words do not give it.
				self._editTurn(change, task, record, message, reasoning, show, turn)
				state["acted"] = True
				end = speedWords.DONE
			elif many is not None and not (manyRead := self.folderStart(many, task, record, message, show, turn)):
				# Many files at once (Group 8a, idea 1): which of them mention something is said by plain code, and what
				# cannot be done is said; nothing more needs a model.
				state["acted"] = True
				end = speedWords.DONE
			elif pair is not None and not (compared := self.compareStart(pair, task, show, turn)):
				# Two documents compared (Group 8a, idea 2): one document, the same words, or a few differences are said by
				# plain code; nothing more needs a model.
				state["acted"] = True
				end = speedWords.DONE
			elif pic is not None and self._plainPicture(pic, task, record, message, show, turn):
				end = speedWords.DONE
			elif calc is not None and calc.ready() and not (calc.kind == chatdata.FORMULA and calc.explain):
				# Worked out by plain code from the table or the message: no model is asked, and every number is Python's.
				self._plainData(calc, show, turn)
				end = speedWords.DONE
			elif pic is None and found is not None and found.kind in _PLAIN:
				# Answered by plain code from the attached files, word for word: no model is asked.
				text, forModel = self._plain(found)
				turn.forModel = forModel
				show(text, asIs=True)
				if found.kind in (chatdocs.READ, chatdocs.NEXT):
					task.basis = self.plainBasis(turn, message, found.file.name if found.file is not None else "")
				elif found.kind in (chatdocs.LIST, chatdocs.COUNT, chatdocs.MENTIONS):
					task.basis = self.plainBasis(
						turn, message, found.file.name if found.file is not None else "", again=lambda: self._plain(found)[0])
				else:
					# No answer of its own ("show me where", a file taken away): the answer before it stands.
					task.basis = self.basis or self.toldBasis(turn, message, chatsure.DONE_TEXT)
				end = speedWords.DONE
			elif web is not None and web.reason == websearch.OFF:
				# The user said to search, and the setting is Never: said by plain code, nothing is searched.
				show(websearch.offText(), asIs=True)
				turn.forModel = "(VisionClaw said that searching the internet is turned off for the chat.)"
				end = speedWords.DONE
			else:
				entry = self.entry()
				runtime = plugin.runtime
				with runtime.chatting(entry), self._room(runtime), runtime.noting(record.speeds), self._inUse():
					chosen = runtime.entry(VISION)
					if chosen is None:
						raise ModelMissing(VISION)
					record.model = displayName(chosen)
					self.conversation.modelName = displayName(chosen)
					llm = LLM(runtime, task)
					ceiling = llm.ceiling(VISION)
					small = reading.tierOf(chosen) == reading.TINY
					if self.files and not small and chatdo.unsureWhere(message, web, act):
						# With files attached, a question in other words than theirs may still be about them.
						where = self._whereToLook(llm, task, message, act)
						if where == chatdo.IN_FILES:
							web, act, task.aboutFiles = None, None, True
						elif where == chatdo.ELSEWHERE:
							# A question for the internet goes on as without files; one plain code took for the computer is talk.
							act = None
					if (act is None and web is None and pic is None and calc is None and found is None and frontItem is None
							and compared is None and manyRead is None and not self.files and not small):
						act = self._meaning(llm, task, message, getattr(task, "way", None))
					if (act is None or act.kind == chatdo.FORM) and manyRead is None and compared is None:
						self._noteOld(llm, ceiling, chosen, small)
					if compared is not None:
						# The differences plain code found, summed up by the model from them alone, then each said.
						self.compareSummary(compared, llm, task, small, show, turn)
						state["acted"] = True
					elif manyRead is not None and many.kind == chatfolder.QUESTION:
						# A question answered from the passages of all the files, each with its file.
						task.aboutFiles = True
						self._answer(llm, task, message, reasoning, ceiling, chosen, small, show, turn, files=manyRead.items)
					elif manyRead is not None:
						task.basis = self.fileBasis(turn, "", manyRead.items)
						self.folderSummaries(manyRead, many, llm, task, chosen, ceiling, show, turn)
						state["acted"] = True
					elif act is not None:
						state["acted"] = self._doTurn(
							act, llm, task, record, message, reasoning, ceiling, chosen, small, show, sayOnly, turn)
					elif pic is not None:
						self._modelPicture(pic, llm, task, record, message, reasoning, ceiling, chosen, show, turn)
					elif calc is not None and self._modelData(calc, llm, task, reasoning, chosen, small, show, turn):
						pass
					elif found is not None and found.kind == chatdocs.SUMMARY:
						self._summarize(llm, task, found, reasoning, ceiling, chosen, show, turn)
					elif web is not None and self._webTurn(
							web, llm, task, message, reasoning, ceiling, chosen, small, show, turn):
						state["web"] = True
					elif frontItem is not None:
						# A question about the page or document in front, answered from its passages alone.
						self._answer(llm, task, frontQuestion or message, reasoning, ceiling, chosen, small, show, turn,
							files=[frontItem])
					else:
						self._answer(llm, task, message, reasoning, ceiling, chosen, small, show, turn)
				end = speedWords.DONE
			# A request VisionClaw carried out says itself what it did: nothing is added.
			checked = "" if state["acted"] else chatModule.checkAnswer(message, turn.text)
			if not checked and not state["acted"] and (self.files or state["web"]) and chatdocs.claimsDone(turn.text):
				# A model that took a line of an attached file or of a web page for an instruction may say it did something;
				# nothing did.
				checked = chatModule.NOTHING_CHANGED
			if checked:
				turn.added = "\n".join(line for line in (turn.added, checked) if line)
			if debuglog.isPrivate() and getattr(getattr(plugin, "changes", None), "made", 0) != changesMade:
				# Something was changed from a private chat (Group 8b, idea 19): what stays, and until when it can be undone.
				turn.added = "\n".join(line for line in (turn.added, chatprivate.STAYS) if line)
			study = self.study
			if studied is None and study is not None and study.asking():
				# Something else was answered while a question of the quiz waits: the quiz waits, and says so.
				turn.added = "\n".join(line for line in (turn.added, chatstudy.waitingText(study)) if line)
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
			if sure is None and hinting is None and not frontDone and turn.text.strip():
				self._keepBasis(task, turn, message, state["acted"] and not state["web"], studied, pictured, pair)
			self.meaningSoon()
			if onDone is not None:
				onDone(turn)

	def _keepBasis(self, task, turn, message, acted, studied, pictured, pair):
		"""What this answer was taken from, for "are you sure?" (Group 8b, idea 17): what the turn itself said (task.basis), else
		VisionClaw's own report of what it did, or the model's own words."""
		basis = getattr(task, "basis", None)
		if basis is None:
			if studied is not None:
				basis = self.toldBasis(turn, message, chatsure.STUDY_TEXT)
			elif pictured is not None:
				basis = self.toldBasis(turn, message, chatsure.PHOTOS_TEXT)
			elif pair is not None:
				basis = self.toldBasis(turn, message, chatsure.COMPARED_TEXT)
			elif acted:
				basis = self.toldBasis(turn, message, chatsure.DONE_TEXT)
			else:
				basis = chatsure.Basis(chatsure.OWN, turn, message)
		self.basis = basis

	# --- Saving an answer as a file (Phase 7a) ---

	def justAttached(self):
		"""Whether the conversation's last turn is the one that said a file was attached, so that "it" in the next message
		means that file (Group 8b, idea 11)."""
		attached = getattr(self, "lastAttach", None)
		turns = self.conversation.turns
		return attached is not None and bool(turns) and turns[-1] is attached

	def savedNow(self):
		"""What the chat saved last, where its turn is the last turn of the conversation (so "open it" right after means
		that file), else None."""
		saved = self.lastSaved
		turns = self.conversation.turns
		if saved and turns and turns[-1] is saved.get("turn"):
			return saved
		return None

	def _confirming(self):
		get = self.confirmChanges
		try:
			return bool(get()) if callable(get) else True
		except Exception:
			return True

	def _languageNow(self):
		get = self.language
		try:
			return (get() if callable(get) else get) or "en-US"
		except Exception:
			return "en-US"

	def _saveTurn(self, found, task, message, show, turn, source=None):
		"""Save the chat's last answer as a new file, as the user's own message asked (claw/chatsave.py): never over a file
		that is there, only in the user's own folders, asked first, read back, put on the list of changes, offered to be
		opened. Everything said is plain code's. source: what is saved in place of the last answer, as (its blocks, what it
		is in words, the name it is saved by): a recording's transcript (Group 8b, idea 9)."""

		def say(text, note):
			show(text, asIs=True)
			turn.forModel = chatsave.notSavedText(note)

		task.activity = "saving the answer as a file"
		if found.unsupported:
			say(chatsave.cannotText(found.unsupported), f"it cannot make a {found.unsupported} file")
			return
		if source is not None:
			blocks, sourceWhat, sourceName = source
			answer = None
		else:
			answer = chatsave.source(self.conversation)
			if answer is None:
				say(chatsave.NO_ANSWER, "there was no answer to save")
				return
			blocks = writeModule.fromMarkdown(answer.text)
		chosen = chatsave.blocksFor(found, blocks)
		if not chosen:
			say(chatsave.NO_TABLE if found.table else chatsave.NOTHING, "the answer had nothing of what was asked for")
			return
		get = self.userFolders
		try:
			folders = dict(get() or {}) if callable(get) else {}
		except Exception:
			folders = {}
		if not folders:
			say(chatsave.NO_FOLDERS, "the user's own folders were not found")
			return
		try:
			folder, place, notes = chatsave.folderFor(
				found, folders, lambda question, choices: self._ask(question, choices, task))
		except chatsave.Refused as e:
			say(str(e), "the folder could not be used")
			return
		ending = found.ending
		if not ending:
			kinds = chatsave.kindChoices(found, chosen)
			picked = self._ask(chatsave.KIND_QUESTION, [chatsave.kindLabel(kind) for kind in kinds], task)
			if picked is None or not 0 <= picked < len(kinds):
				say(chatsave.NOT_SAVED, "the user chose no kind of file")
				return
			ending = kinds[picked]
		name = (found.name or sourceName) if source is not None else chatsave.nameFor(
			found, blocks, chatsave.askedFor(self.conversation, answer))
		wanted = name + ending
		path = writeModule.freePath(folder, name, ending)
		if not self._ownPlace(path, folders):
			say(chatsave.ONLY_OWN, "the place is not in the user's own folders")
			return
		what = sourceWhat if source is not None else chatsave.whatText(found, chosen)
		if self._confirming():
			question = chatsave.questionText(what, ending, path, place, notes, wanted)
			if self._ask(question, [chatsave.YES, chatsave.NO], task) != 0:
				say(chatsave.NOT_SAVED, "the user said no")
				return
		task.check()
		title = writeModule.titleOf(writeModule.tidy(chosen), name)
		try:
			made = writeModule.build(ending, chosen, title=title, language=self._languageNow())
		except writeModule.NothingToWrite:
			say(chatsave.NOTHING, "the answer had nothing to write")
			return
		try:
			try:
				writeModule.save(path, made.data)
			except FileExistsError:
				# Made by something else between the question and now: the next free name, never over it.
				path = writeModule.freePath(folder, name, ending)
				if not self._ownPlace(path, folders):
					raise OSError(chatsave.ONLY_OWN)
				writeModule.save(path, made.data)
		except OSError as e:
			reason = str(e).strip() or type(e).__name__
			say(chatsave.NOT_WRITTEN.format(reason=reason), "it could not be written")
			return
		file = os.path.basename(path)
		same, readSaid = chatsave.readBack(path, ending, chosen, title, made)
		recorded = self._recordSaved(path, ending, place, message, made.data)
		said = [chatsave.SAVED.format(what=what, kind=writeModule.kindName(ending), file=file, place=place), readSaid]
		said.extend(made.said)
		if answer is not None and answer.state == chatModule.STOPPED:
			said.append(chatsave.STOPPED_NOTE)
		said.append(chatsave.OPEN_OFFER)
		if recorded:
			said.append(chatsave.UNDO_NOTE)
		show(" ".join(part for part in said if part), asIs=True)
		turn.forModel = chatsave.forModelText(what, writeModule.SAID[ending], file, place)
		self.lastSaved = {"path": path, "file": file, "place": place, "turn": turn}

	def _ownPlace(self, path, folders):
		"""Whether a new file's path is in the user's own folders, by chatsave's check and by the plugin's own
		(computertools.insideOwn) where it is given: both must say so."""
		if not chatsave.insideOwn(path, folders):
			return False
		check = self.insideOwnCheck
		if check is None:
			return True
		try:
			return bool(check(path, folders))
		except Exception:
			return False

	def _recordSaved(self, path, ending, place, message, data, said=None):
		"""Put the new file on the list of changes, so that "undo that" moves it to the Recycle Bin while it is as it was
		saved (computertools.undoFile, "file:write"). The request is kept as the stand-in that names the chat, never its
		words (claw/scrub.request, in the chat's quiet block). said: what the file is, where it is no kind 7a makes (a
		filled-in form). Returns whether it was."""
		log = getattr(self.plugin, "changes", None)
		if log is None:
			return False
		try:
			log.add(
				"file:write", said or f"the {writeModule.SAID[ending]} {os.path.basename(path)}", "", path, "not there", place,
				message,
				more={"digest": chatsave.digest(data), "size": len(data)})
			return True
		except Exception:
			return False

	def _openTurn(self, saved, show, turn):
		"""Open the file this chat just saved, as the user's "open it" asked: as a double click would."""
		file, place, path = saved.get("file", ""), saved.get("place", ""), saved.get("path", "")
		turn.forModel = chatsave.openedText(file, place)
		if not path or not os.path.exists(path):
			show(chatsave.GONE.format(file=file, place=place), asIs=True)
			return
		opener = self.openFile
		if opener is None:
			show(chatsave.NO_OPENER.format(place=place), asIs=True)
			return
		try:
			opener(path)
		except Exception as e:
			show(chatsave.NOT_OPENED.format(file=file, reason=str(e).strip() or type(e).__name__), asIs=True)
			return
		show(chatsave.OPENING.format(file=file), asIs=True)

	# --- Editing a document that is there (Phase 7b) ---

	def _editTurn(self, found, task, record, message, reasoning, show, turn):
		"""Change an attached document, or one the user's message names, as the message asks (claw/chatedit.py): the place
		found by plain code (asked which where two fit), "Before: ... After: ..." asked every time, the change made through
		the tool edit_document (a backup first, written whole, read back and checked), put on the list of changes for "undo
		that", and the attached file read again. Everything said is plain code's."""

		def say(text, note):
			show(text, asIs=True)
			turn.forModel = chatedit.notChangedText(note)

		task.activity = "changing a document"
		if found.op == chatedit.UNSUPPORTED:
			say(chatedit.unsupportedText(found), "that is not one of the changes it makes")
			return
		if found.op == chatedit.UNCLEAR:
			say(chatedit.unclearText(found), "the request did not say all a change needs")
			return
		attached, path = self._editFile(found, task, say)
		if not path:
			return
		get = self.userFolders
		try:
			folders = dict(get() or {}) if callable(get) else {}
		except Exception:
			folders = {}
		if not folders:
			say(chatedit.NO_FOLDERS, "the user's own folders were not found")
			return
		if not self._ownPlace(path, folders):
			say(chatedit.ONLY_OWN, "the file is not in the user's own folders")
			return
		try:
			ed = editModule.load(path, stop=task.cancel)
		except editModule.Refused as e:
			say(str(e), "the file may not be changed")
			return
		task.check()
		try:
			planned = self._editPlan(found, ed, task, record, message, reasoning, say)
		except editModule.Refused as e:
			say(str(e), "the change could not be made")
			return
		if planned is None:
			return
		change, wrote = planned
		question = chatedit.questionText(ed.name, change, wrote, len(change.shown))
		# Asked every time, whatever "Confirm changes" says (the owner's rule for Phase 7b).
		if self._ask(question, [chatedit.YES, chatedit.NO], task) != 0:
			say(chatedit.NOT_CHANGED, "the user said no")
			return
		task.check()
		backups = editModule.Backups(os.path.join(self.plugin.dataDir, editModule.BACKUP_FOLDER))
		task.editPlan = {"asked": message, "ed": ed, "change": change, "backups": backups, "work": self._workDir()}
		try:
			registry = toolsModule.Registry()
			registry.add(editTool())
			worked, said = registry.call(task, "edit_document", {"asked": message, "document": path})
		finally:
			task.editPlan = None
		result = toolsModule.lastResult(task)
		done = result.data.get("done") if result is not None and isinstance(result.data, dict) else None
		if not worked or done is None:
			say(said or chatedit.NOT_CHANGED, "the change could not be made")
			return
		recorded = self._recordEdited(path, ed, done, message)
		show(chatedit.doneText(ed.name, change, done, undo=recorded), asIs=True)
		turn.forModel = chatedit.forModelText(ed.name, change)
		self._readAgain(attached, path)

	def _editFile(self, found, task, say):
		"""(the attached file, or None; the path of the document to change, or "") for an edit: a file the words name,
		among the attached ones or in the user's own folders; else the attached document that fits, asked which where
		several do."""
		attached, choices = chatedit.fileFor(found, self.files)
		if attached is not None:
			return attached, attached.path
		if found.file:
			finder = self.findFile
			hits = []
			if finder is not None:
				try:
					hits = [hit for hit in finder(found.file, task.cancel) or () if str(hit[0]).lower() == found.file.lower()]
				except Exception:
					hits = []
			if not hits:
				say(chatedit.NOT_ATTACHED.format(name=found.file), "the file named was not found")
				return None, ""
			if len(hits) == 1:
				return None, hits[0][3]
			picked = self._ask(chatedit.SEVERAL_NAMED.format(name=found.file),
				[f"{hit[0]}, in {hit[1]}" for hit in hits] + [chatedit.NONE_OF_THEM], task)
			if picked is None or not 0 <= picked < len(hits):
				say(chatedit.NOT_CHANGED, "the user chose no file")
				return None, ""
			return None, hits[picked][3]
		if not choices:
			needed = chatedit.kindNeeded(found)
			if needed:
				say(chatedit.NO_KIND.format(kind=needed), f"no {needed} is attached")
			else:
				say(chatedit.NO_FILE, "no document that can be edited is attached")
			return None, ""
		picked = self._ask(chatedit.WHICH_FILE, [item.name for item in choices] + [chatedit.NONE_OF_THEM], task)
		if picked is None or not 0 <= picked < len(choices):
			say(chatedit.NOT_CHANGED, "the user chose no document")
			return None, ""
		return choices[picked], choices[picked].path

	def _which(self, units, question, task, say, old="", allowed=False):
		"""The units a change is made in, where several fit: the user is asked which, with "All of them" where allowed.
		None where the user chose none."""
		if len(units) <= 1:
			return list(units)
		choices = chatedit.whichChoices(units, old)
		if allowed:
			choices.append(chatedit.ALL_OF_THEM)
		choices.append(chatedit.NONE_OF_THEM)
		picked = self._ask(question, choices, task)
		if picked is not None and 0 <= picked < len(units):
			return [units[picked]]
		if allowed and picked == len(units):
			return list(units)
		say(chatedit.NOT_CHANGED, "the user chose no place")
		return None

	def _editPlan(self, found, ed, task, record, message, reasoning, say):
		"""The change the message asks, planned on the document: (edit.Change, whether the model wrote its text), or None
		where it is not made (and said). Raises edit.Refused with the sentence where the document refuses it."""
		file = ed.name
		op = found.op
		wrote = False
		if op == chatedit.REPLACE:
			slide = found.target.number if found.target is not None and found.target.kind == "slide" else None
			if found.target is not None and found.target.kind != "slide":
				inside, why = chatedit.unitsFor(found, ed)
				if why:
					say(why, "the place was not found")
					return None
				finder = editModule.pattern(found.old)
				units = [unit for unit in inside if finder is not None and finder.search(unit.text)]
			else:
				units = ed.matching(found.old, slide=slide, sheet=found.sheet or None)
			units = [unit for unit in units if not unit.locked] or units
			if not units:
				say(chatedit.NOT_FOUND.format(old=found.old, file=file), "the words are not in the file")
				return None
			if not found.all:
				units = self._which(units, chatedit.WHICH_PLACE.format(old=found.old, count=len(units), file=file), task, say,
					found.old, allowed=True)
				if units is None:
					return None
			return ed.plan(editModule.Replace(found.old, found.new, units)), False
		if op in (chatedit.CELL, chatedit.ROW):
			if op == chatedit.CELL:
				return ed.plan(editModule.SetCell(found.sheet or None, found.ref, found.new)), False
			return ed.plan(editModule.AddRow(found.sheet or None, found.values)), False
		if op in (chatedit.TITLE, chatedit.NOTES):
			count = ed.slides()
			number = count if found.target.number == -1 else found.target.number
			if not count or not number or number > count:
				say(chatedit.NO_SUCH.format(file=file, what=f"slide {found.target.number}") + " " + chatedit.NOTHING,
					"there is no such slide")
				return None
			made = editModule.SetTitle(number, found.new) if op == chatedit.TITLE else editModule.SetNotes(number, found.new)
			return ed.plan(made), False
		if op == chatedit.ADD:
			return self._addPlan(found, ed, task, say)
		if op == chatedit.ALT:
			if found.target is not None and found.target.kind == "slide":
				units = ed.pictures(slide=found.target.number)
				why = "" if units else f"Slide {found.target.number} of {file} has no picture. Nothing was changed."
			else:
				units, why = chatedit.unitsFor(found, ed)
			if why:
				say(why, "the picture was not found")
				return None
			units = self._which(units, chatedit.WHICH_ONE.format(count=len(units), file=file), task, say)
			if units is None:
				return None
			return ed.plan(editModule.SetAlt(units[0], found.new)), False
		units, why = chatedit.unitsFor(found, ed)
		if why or not units:
			say(why or chatedit.NOT_CHANGED, "the place was not found")
			return None
		units = self._which(units, chatedit.WHICH_ONE.format(count=len(units), file=file), task, say)
		if units is None:
			return None
		unit = units[0]
		if op == chatedit.DELETE:
			return ed.plan(editModule.Delete(unit)), False
		if op == chatedit.HEADING:
			return ed.plan(editModule.MakeHeading(unit, found.level)), False
		if op == chatedit.APPEND:
			return ed.plan(editModule.Append(unit, found.new)), False
		new, note = found.new, ""
		if not new:
			# The words do not give the new text: the chat's model writes it, and the question says so.
			new, note = self._rewriteText(found, ed, unit, task, record, message, reasoning)
			wrote = True
			if not new:
				say(note or chatedit.NO_MODEL_TEXT, "the model wrote no new text")
				return None
		if editModule.words(new) == editModule.words(unit.text):
			say(chatedit.SAME_TEXT, "the new text was the same as the old")
			return None
		change = ed.plan(editModule.Rewrite(unit, new))
		change.modelWrote = wrote
		change.modelNote = note if wrote else ""
		return change, wrote

	def _addPlan(self, found, ed, task, say):
		kinds = {chatedit.PARAGRAPH: editModule.PARAGRAPH, chatedit.HEADING_KIND: editModule.HEADING, chatedit.ITEM: editModule.ITEM}
		kind = kinds.get(found.kind, editModule.PARAGRAPH)
		file = ed.name
		after = before = None
		at = None
		if found.target is not None and found.position in (chatedit.AFTER, chatedit.BEFORE, chatedit.UNDER):
			target = found.target
			if target.kind == chatedit.HEADING_KIND and target.under:
				target = chatedit.Target(chatedit.HEADING_KIND, target.number, target.name)
			lookup = chatedit.Edit(chatedit.ADD)
			lookup.target = target
			units, why = chatedit.unitsFor(lookup, ed)
			if why:
				say(why, "the place was not found")
				return None
			units = self._which(units, chatedit.WHICH_ONE.format(count=len(units), file=file), task, say)
			if units is None:
				return None
			anchor = units[0]
			if found.position == chatedit.UNDER and anchor.kind == editModule.HEADING:
				inside = ed.section(anchor)
				after = inside[-1] if inside else anchor
			elif found.position == chatedit.BEFORE:
				before = anchor
			else:
				after = anchor
		elif kind == editModule.ITEM and found.position not in (chatedit.START, chatedit.END):
			runs = chatedit.lists(ed)
			if not runs:
				say(chatedit.NO_SUCH.format(file=file, what="list") + " " + chatedit.NOTHING, "the file has no list")
				return None
			if len(runs) > 1:
				picked = self._ask(chatedit.WHICH_LIST.format(file=file, count=len(runs)),
					[chatedit.LIST_CHOICE.format(first=run[0].text) for run in runs] + [chatedit.NONE_OF_THEM], task)
				if picked is None or not 0 <= picked < len(runs):
					say(chatedit.NOT_CHANGED, "the user chose no list")
					return None
				run = runs[picked]
			else:
				run = runs[0]
			after = run[-1]
		else:
			at = editModule.START if found.position == chatedit.START else editModule.END
		return ed.plan(editModule.Add(kind, found.new, found.level, after=after, before=before, at=at)), False

	def _rewriteText(self, found, ed, unit, task, record, message, reasoning):
		"""(a paragraph's new text, a sentence for the question or the user) written by the model chosen for the chat where
		the user's words do not give it: one question with the paragraph and how the user wants it, under VisionClaw's
		instructions for it; what the model says about its text is taken off by plain code (chatedit.cleanRewrite). Where
		the text is words to the user instead (chatedit.talksInstead) or has a number neither the paragraph nor the message
		has (madeUpNumbers), the model is asked once more; still words to the user: no text, and the sentence says why;
		still a new number: the text, and the question says which number to check."""
		entry = self.entry()
		runtime = self.plugin.runtime
		task.activity = "writing the new text of the paragraph"
		question = chatedit.rewriteQuestion(message, ed.name, unit.where(), unit.text, found.how)
		with runtime.chatting(entry), self._room(runtime), runtime.noting(record.speeds), self._inUse():
			chosen = runtime.entry(VISION)
			if chosen is None:
				raise ModelMissing(VISION)
			record.model = displayName(chosen)
			self.conversation.modelName = displayName(chosen)
			llm = LLM(runtime, task)

			def ask(text):
				# exact: a rewrite copies the paragraph's names and numbers, and the engine's setting against repeating
				# counts the words of the question too: with it on, Qwen4 35B A3B wrote "1,25 dollars" for "1,250 dollars"
				# (2026-12-16), as CLAUDE.md records for answers that copy what was looked up.
				return chatedit.cleanRewrite(llm.text(
					VISION, prompts.IDENTITY + "\n" + chatedit.REWRITE_SYSTEM, text,
					maxTokens=chatedit.REWRITE_TOKENS + len(unit.text) // 2, reasoning=_thinking(reasoning), exact=True))

			new = ask(question)
			talks = chatedit.talksInstead(unit.text, new)
			made = chatedit.madeUpNumbers(unit.text, new, message)
			if new and (talks or made):
				task.check()
				again = ask(question + "\n\n" + chatedit.REWRITE_AGAIN)
				talksAgain = chatedit.talksInstead(unit.text, again)
				madeAgain = chatedit.madeUpNumbers(unit.text, again, message)
				if again and not talksAgain and (talks or len(madeAgain) < len(made)):
					new, talks, made = again, talksAgain, madeAgain
		if talks:
			return "", chatedit.MODEL_TALKED
		return new, chatedit.numbersNote(made)

	def _recordEdited(self, path, ed, done, message):
		"""Put the change on the list of changes, so that "undo that" puts back the very same bytes while the file is as
		VisionClaw left it (computertools.undoFile, "file:edit"). The request is kept as the stand-in that names the chat,
		never its words, and nothing of the document's words is kept. Returns whether it was."""
		log = getattr(self.plugin, "changes", None)
		if log is None:
			return False
		try:
			log.add(
				"file:edit", f"the document {ed.name}", done.backup, path, "as it was before VisionClaw changed it",
				"changed by VisionClaw", message, more={"before": done.before, "after": done.after, "until": done.until})
			return True
		except Exception:
			return False

	def _readAgain(self, attached, path):
		"""The attached file read again after it was changed, so that later questions are about what it says now."""
		if attached is None:
			return
		try:
			doc = documentsModule.read(path)
		except Exception:
			return
		fresh = chatdocs.Attached(path, doc, attached.number)
		self.files = [fresh if item is attached else item for item in self.files]

	def _readChanged(self, most=None):
		"""The attached documents whose file changed since it was read, read again; their names. Found on 2026-12-21, right
		before step C45 of the walk through: after "undo that" the chat went on with the text of the change that was undone.
		most: files larger than that many bytes are left for later (a message is sent on NVDA's main thread). Only the
		kinds VisionClaw can change, which are read at once; a file that cannot be read now stays as it was, and is tried
		again with the next message."""
		names = []
		for item in list(self.files):
			if os.path.splitext(item.path or "")[1].lower() not in editModule.EDITABLE or not item.changedSince():
				continue
			if most is not None and (chatdocs.stampOf(item.path) or (0, 0))[0] > most:
				continue
			before = self.files
			self._readAgain(item, item.path)
			if self.files is not before:
				names.append(item.name)
		return names

	# --- Doing things from the chat (Phase 6) ---

	def _meaning(self, llm, task, message, way):
		"""The chat's model is asked what a message means that plain code took for talk without being sure (claw/intent.py): a
		Way for the orchestrator, or None: it is talk."""
		registry = self._registry()
		if not chatdo.openMeaning(message, way, registry):
			return None
		try:
			if not intent.affordable(self.plugin.runtime.readingRate(VISION)):
				return None
		except Exception:
			pass  # a runtime that cannot say: the model is asked
		task.activity = "deciding what you mean"
		offered, earlier = chatdo.intentWays(registry), self._earlier()[:-1]
		answer = self._form(llm, intent.system(offered), intent.question(message, before=earlier[-1] if earlier else ""), intent.schema(offered), False)
		return chatdo.meantWay(intent.read(answer, offered), message, registry)

	def _doTurn(self, way, llm, task, record, message, reasoning, ceiling, chosen, small, show, sayOnly, turn):
		"""Something to do, a question about the computer, or a message plain code is not sure of (claw/chatdo.py). Where
		plain code is not sure, the model chosen for the chat answers one small form (answer, do, unsure), and where it is
		not sure either the user is asked. Returns whether VisionClaw carried out a request (then the answer is the request's
		own), else False: the chat's model answered, or nothing was done."""
		request, looks = message, way.kind == chatdo.LOOK
		if way.kind in (chatdo.FORM, chatdo.UNSURE):
			decided = way.kind
			if way.kind == chatdo.FORM:
				task.activity = "deciding whether to do it"
				answer = self._form(llm, chatdo.FORM_SYSTEM, chatdo.formQuestion(message, self._earlier()[:-1]), chatdo.formSchema(), small)
				decided = chatdo.formWay(answer)
			if decided == chatdo.TALK:
				self._answer(llm, task, message, reasoning, ceiling, chosen, small, show, turn)
				return False
			if decided == chatdo.UNSURE:
				picked = self._ask(chatdo.UNSURE_QUESTION, list(chatdo.CHOICES), task)
				if picked == chatdo.HOW_CHOICE:
					request, looks = chatdo.howTo(message), True
				elif picked != chatdo.DO_CHOICE:
					show(chatdo.NOTHING_DONE, asIs=True)
					turn.forModel = "(VisionClaw asked whether to do it or tell how, and the user said neither; nothing was done.)"
					return False
			needs = way.window if request == message else False
			recipe = way.recipe if request == message else ""
			way = chatdo.Way(chatdo.LOOK if looks else chatdo.DO, recipe=recipe, window=needs, question=looks)
		return self._hand(way, request, looks, task, record, reasoning, show, sayOnly, turn, message)

	def _ask(self, question, choices, task):
		"""A question to the user from the chat's thread; None where nobody can be asked or the turn was stopped."""
		ask = self.askUser
		if ask is None:
			return None
		try:
			picked = ask(question, choices, task.cancel)
		except Exception:
			return None
		task.check()
		return picked if isinstance(picked, int) else None

	def _window(self):
		get = self.windowBefore
		try:
			window = get() if callable(get) else get
		except Exception:
			window = None
		return dict(window) if isinstance(window, dict) and window.get("hwnd") else None

	def _hand(self, way, request, looks, task, record, reasoning, show, sayOnly, turn, message):
		"""Hand a request to the orchestrator, as the Ask window does (the plugin's runChatRequest), and show its steps and
		its answer in the conversation. Where it is about the window that was in front, VisionClaw goes there first and
		comes back to the chat after. Returns True where the request ran."""
		progress = self.progressSpoken
		try:
			spokenSteps = bool(progress()) if callable(progress) else True
		except Exception:
			spokenSteps = True
		board = getattr(self, "_job", None)

		def tell(text, always=False):
			# Shown in the conversation, and spoken by VisionClaw's own voice, not by the answer's speaker: a step is no part
			# of the answer, and silencing it (any key) must not silence the answer that comes after it. Steps are spoken
			# where the user hears a request's progress (the setting "Speak progress"); going to a window and back always.
			text = str(text or "").strip()
			if not text:
				return
			if turn.text and not turn.text.endswith("\n"):
				# On a line of its own, after a sentence of the request's answer.
				show("\n", asIs=True, said="")
			show(text + "\n", asIs=True, said="")
			if always or spokenSteps:
				try:
					self.speak(text)
				except Exception:
					pass
				if board is not None:
					try:
						# The user just heard where it is: a status update waits for the next stretch of quiet.
						board.heardNow()
					except Exception:
						pass

		if request != message:
			tell(chatdo.LOOKING.format(request=request), always=True)
		window = self._window()
		switched = False
		if way.window:
			if window is None or window.get("own"):
				show(chatdo.NO_WINDOW, asIs=True)
				turn.forModel = "(VisionClaw did nothing: no program was in front when the chat opened.)"
				return False
		else:
			# A request that does not work the window in front is done from here, without going anywhere.
			window = None
		if window is not None:
			name = chatdo.windowName(window)
			tell(chatdo.SWITCHING.format(name=name), always=True)
			try:
				there = bool(self.switchTo(window, task.cancel)) if self.switchTo is not None else False
			except Exception:
				there = False
			task.check()
			if not there:
				show(chatdo.GONE.format(name=name), asIs=True)
				turn.forModel = f"(VisionClaw did nothing: the window {name} could not be brought to the front.)"
				return False
			switched = True
		seen = {"streamed": False, "state": ""}

		def onEvent(job, kind, text):
			text = str(text or "")
			if kind == taskModule.STEP:
				tell(chatdo.stepLine(text))
			elif kind == taskModule.STATE:
				seen["state"] = text
				if spokenSteps and job.state not in (taskModule.DONE,) and not job.finished:
					sayOnly(text)
			elif kind == taskModule.SAY:
				seen["streamed"] = True
				show(text, asIs=True)
			elif kind == taskModule.ANSWER:
				if not seen["streamed"] and not getattr(job, "streamed", False):
					show(text, asIs=True)
			elif kind == taskModule.ERROR:
				show(text + "\n", asIs=True)

		job = taskModule.Task(request, onEvent, reasoning)
		# One stop for both: Escape in the chat, NVDA+Alt+X and Stop stop the request and the turn alike.
		job.cancel = task.cancel
		job.fromChat = True
		job.onlyLooks = bool(looks)
		if way.recipe in (goose.TASK, takeapart.JOB):
			# The chat's attached files go along with a coding task (claw/attached.py): those the message names, else all of them.
			job.attached = attachedFiles.meant(message, [item.path for item in self.files if getattr(item, "path", "") and os.path.isfile(item.path)])
		job.statusJob = getattr(self, "_job", None)
		self.acting = job
		task.activity = "doing it" if not looks else "finding it out"
		try:
			run = getattr(self.plugin, "runChatRequest", None)
			if run is not None:
				run(job)
			else:
				self.plugin.clawTask = job
				self.plugin.orchestrator.run(job)
		finally:
			self.acting = None
			# What the request changed ("undo that") may be an attached document.
			self._readChanged()
			if switched:
				try:
					back = bool(self.comeBack()) if self.comeBack is not None else False
				except Exception:
					back = False
				tell(chatdo.BACK if back else chatdo.NOT_BACK, always=True)
			record.speeds.extend(getattr(job, "speeds", None) or ())
		said = getattr(job, "answer", "") or ""
		if not said.strip() and not turn.text.strip() and seen["state"]:
			show(seen["state"], asIs=True)
		turn.forModel = chatdo.forModelText(request, said or seen["state"], looked=looks)
		if task.cancel.is_set():
			raise taskModule.Cancelled()
		return True

	# --- Searching the internet (Phase 5) ---

	def _setting(self):
		get = self.searchSetting
		if get is None:
			return None
		try:
			value = get() if callable(get) else get
		except Exception:
			value = websearch.AUTO
		return value if value in websearch.SETTINGS else websearch.AUTO

	def _engine(self):
		get = self.searchEngine
		try:
			return (get() if callable(get) else get) or "duckduckgo"
		except Exception:
			return "duckduckgo"

	def _earlier(self):
		"""The user's own earlier messages in this chat, oldest first: what a search may take its words from."""
		return [turn.text for turn in self.conversation.turns if turn.role == chatModule.YOU and turn.text.strip()]

	def _whereToLook(self, llm, task, message, act):
		"""Where the model says an answer is to be looked for, with files attached (claw/chatdo.unsureWhere): one small form;
		"" where it gave none, and then the message goes the way plain code read."""
		task.activity = "deciding where to look"
		computer = act is not None
		return chatdo.whereIs(self._form(
			llm, chatdo.whereSystem(computer), chatdo.whereQuestion(message, self.files), chatdo.whereSchema(computer), False))

	def _webTurn(self, web, llm, task, message, reasoning, ceiling, chosen, small, show, turn):
		"""A turn that searches the internet. Returns False where the model is to answer from what it knows instead (a
		question about the world it says it can answer, or whose small form failed); else True: the turn is answered from
		the web, or says why not."""
		earlier = self._earlier()[:-1]
		if web.reason == websearch.WORLD:
			try:
				answer = llm.json(
					VISION, prompts.IDENTITY + "\n" + websearch.LOOK_SYSTEM, websearch.lookQuestion(message),
					websearch.lookSchema(), maxTokens=24)
			except LLMError:
				return False
			if not websearch.looksUp(answer):
				return False
		query = web.query
		if web.leans:
			# The message leans on earlier ones or on an attached file: the model proposes the words, and plain code keeps
			# only words the user said, everyday words and a short name of the file the message points at.
			proposed = ""
			try:
				got = llm.json(
					VISION, prompts.IDENTITY + "\n" + websearch.QUERY_SYSTEM,
					websearch.queryQuestion(message, earlier, self.files),
					websearch.querySchema(), maxTokens=48)
				proposed = str((got or {}).get("words", "") or "")
			except LLMError:
				proposed = ""
			query = websearch.keptQuery(proposed, message, earlier, self.files)
		if not query.strip():
			show(websearch.noQueryText(), asIs=True)
			return True
		browser = self.browser
		if browser is None:
			show(websearch.noBrowserText(), asIs=True)
			return True
		engine = self._engine()
		if not self.askSearch(web, query, engine, task):
			# A private chat, and the user would rather not: the model answers from what it knows.
			return False
		searching = websearch.searchingText(
			query, leftOut=web.leftOut, aboutFile=web.leans and websearch.pointsAtFiles(message, self.files))
		if self.private:
			searching += chatprivate.HISTORY_NOTE
		# Shown in the conversation, and spoken by VisionClaw's own voice, not by the answer's speaker: the browser taking
		# the focus silences NVDA's speech, and that must not silence the answer that comes once the chat is back.
		show(searching + "\n", asIs=True, said="")
		self.speak(searching)
		task.activity = "searching the web in your browser"
		found = websearch.searchBrowser(
			browser, engine, query, task, pages=websearch.PAGES_READ, sleep=self.webSleep, clock=self.webClock)
		task.activity = "answering from the web"
		if found.pages:
			self.webFound = found
		if found.stopped:
			show(found.stopped + ("" if found.back else "\n" + websearch.notBackText()), asIs=True)
			turn.forModel = f"(VisionClaw searched the web for {query}, and nothing was read: {found.stopped})"
			return True
		given = websearch.passages(
			found, message, chatModule.filesShare(reading.CHAT_PASSAGES, ceiling, chosen),
			limit=websearch.SMALL_PASSAGES if small else None)
		if not given:
			show(websearch.nothingFoundText(found), asIs=True)
			turn.added = websearch.sourcesText(found)
			turn.forModel = f"(VisionClaw searched the web for {query} and found nothing that answers it.)"
			self.sources = []
			return True
		self._webAnswer(found, given, llm, task, message, reasoning, ceiling, chosen, small, show, turn)
		return True

	def _webAnswer(self, found, given, llm, task, message, reasoning, ceiling, chosen, small, show, turn):
		"""The model answers from numbered passages of the pages read: "From the web" first, each passage's number turned
		into its site as the answer comes (chatdocs.Cited), the answer held against the pages a sentence at a time
		(websearch.Grounded: where it names what no page says, the pages' own words are said instead, and nothing is
		guessed), and after it what was searched for, the pages read and how to open one."""
		show(websearch.headText() + "\n", asIs=True)
		start = len(turn.text)
		if small:
			# The very smallest models choose the passage that answers, and its words are said as they are.
			one = self._chosenPassage(llm, message, given, True)
			show(websearch.quotedText(one), asIs=True)
			task.basis = self.plainBasis(turn, message, one.item.site)
			turn.added = websearch.sourcesText(found, [one])
			turn.forModel = websearch.forModelText(found, f"(VisionClaw read the words of {one.item.site} to the user.)")
			self.sources = [websearch.sourceOf(one)]
			return
		extra = chatModule.extraText(self._remembered(message, small), self._skillLines(message))
		extra = "\n\n".join(part for part in (extra, websearch.questionExtra(given)) if part)
		messages = chatModule.messages(self.conversation, self.chatting(), message, extra, ceiling, chosen)
		cited = chatdocs.Cited(given, True)
		grounded = websearch.Grounded(
			[message, found.query] + [one.piece.text for one in given] + [page.site for page in found.pages]
			+ [page.title for page in found.pages] + self.projectWords())
		guard = chatdocs.NoteGuard()
		came = {"any": False}
		task.basis = self.webBasis(turn, message, found)
		# The model's own words as it wrote them: the passages it named, also in a sentence that is held back.
		raw = []

		def onward(text):
			raw.append(text)
			show(cited.feed(grounded.feed(text)))

		def piece(delta):
			came["any"] = True
			onward(guard.feed(delta))

		task.wording = True
		answer = llm.converse(VISION, messages, CHAT_TOKENS, _thinking(reasoning), onText=piece, exact=True)
		if not came["any"] and answer:
			piece(answer)
		task.wording = False
		onward(guard.finish())
		show(cited.feed(grounded.finish()) + cited.finish())
		said = turn.text[start:].strip()
		if grounded.madeUp:
			text, best = websearch.fallbackText(
				message, given, grounded.madeUp, chatdocs.citedText("".join(raw), given, True)[1])
			if said:
				turn.added = text
			else:
				show(text, asIs=True)
				task.basis = self.plainBasis(turn, message, best.item.site if best is not None else "")
			self.sources = [websearch.sourceOf(best)] if best is not None else []
		elif cited.used:
			self.sources = [websearch.sourceOf(one) for one in cited.used]
		else:
			self.sources = [websearch.sourceOf(one) for one in given]
		if not turn.text[start:].strip():
			show(websearch.nothingFoundText(found), asIs=True)
		turn.added = "\n".join(line for line in (turn.added, websearch.sourcesText(found, cited.used)) if line)
		turn.forModel = websearch.forModelText(found, said or turn.text[start:].strip())

	def openSource(self, number):
		"""("the sentence said", the page's address or None) for "open source 2": a page the last search read, opened again
		in the user's browser by the window."""
		page, why = websearch.pageToOpen(self.webFound, number)
		if page is None:
			return why, None
		return websearch.openingText(page), page.url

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
			# In a book, where the next piece begins is kept as the reader's place (Group 8b, idea 10).
			self.keepPlace(reading)
			return text, chatdocs.readForModel(reading.item, reading)
		if kind == chatdocs.READ:
			text, reading, _blocks = chatdocs.readAnswer(item, found.part, many)
			self.reading = reading if reading is not None and not reading.done() else None
			if reading is not None:
				self.keepPlace(reading)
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

	# --- A table's numbers and sums in ordinary talk (Phase 4) ---

	def _plainData(self, calc, show, turn):
		"""What plain code worked out, said as it is: the answer with the cells it used, or the sum."""
		many = len(self.files) > 1
		text, forModel = chatdata.plainAnswer(calc, many)
		turn.forModel = forModel
		show(text, asIs=True)
		self.sources = [(calc.item.name, text)] if calc.item is not None else []
		self.task.basis = self.plainBasis(turn, self.task.request, calc.item.name if calc.item is not None else "",
			again=lambda: chatdata.plainAnswer(calc, many)[0])

	def _modelData(self, calc, llm, task, reasoning, chosen, small, show, turn):
		"""A table question or a word problem plain code could not read whole: the model fills in one small form, whose
		choices are the table's own column names, and plain code checks what it wrote and does every calculation. A formula
		explained: plain code says it first, then the model explains it, held against the cells it uses. Returns False where
		the model is to answer in words instead (nothing to work out, or a word problem it could not write as a sum)."""
		if calc.kind == chatdata.ARITH:
			if small:
				# The very smallest models do not write a sum: they answer in words, as before.
				return False
			system, question, schema = chatdata.expressionForm(calc.message)
			try:
				answer = llm.json(VISION, prompts.IDENTITY + "\n" + system, question, schema, maxTokens=chatdata.EXPRESSION_TOKENS)
			except LLMError:
				return False
			expression = str((answer or {}).get("expression", "")).strip()
			if not expression:
				return False
			try:
				arithmetic.evaluate(expression)
			except arithmetic.CalcError:
				return False
			calc.expression = expression
			calc.byModel.append("expression")
			self._plainData(calc, show, turn)
			return True
		if calc.kind == chatdata.FORMULA:
			many = len(self.files) > 1
			text, forModel = chatdata.plainAnswer(calc, many)
			show(text, asIs=True)
			task.basis = self.plainBasis(turn, calc.message, calc.item.name, again=lambda: chatdata.plainAnswer(calc, many)[0])
			self.sources = [(calc.item.name, text)]
			turn.forModel = forModel
			if small or not chatdata.hasFormula(calc):
				return True
			show("\n", asIs=True)
			before = turn.text
			self._worded(llm, self.chatting(), chatdata.explainQuestion(calc), chatdata.EXPLAIN_TOKENS, reasoning,
				chatdata.explainSources(calc), show, turn, task=task, stopped=chatdata.explainStopped)
			explained = turn.text[len(before):].strip()
			if explained:
				turn.forModel = forModel + "\n" + explained
			return True
		if "operation" in calc.missing:
			system, question, schema = chatdata.operationForm(calc)
			got = chatdata.withOperation(calc, self._form(llm, system, question, schema, small))
			if got is None:
				return False
			if isinstance(got, str):
				show(chatdata.notWorkedOut(got), asIs=True)
				return True
		if calc.missing:
			system, question, schema = chatdata.valueForm(calc)
			if schema["properties"]:
				got = chatdata.withValues(calc, self._form(llm, system, question, schema, small))
				if isinstance(got, str):
					show(chatdata.notWorkedOut(got), asIs=True)
					return True
			calc.missing = []
		self._plainData(calc, show, turn)
		return True

	def _form(self, llm, system, question, schema, small):
		"""The model's answer to a small form: for the very smallest models one field at a time (the rule "The very
		smallest models get one small question at a time"); {} where it gave none."""
		system = prompts.IDENTITY + "\n" + system
		fields = schema.get("properties", {})
		try:
			if not small or len(fields) <= 1:
				return llm.json(VISION, system, question, schema, maxTokens=chatdata.FORM_TOKENS) or {}
			answer = {}
			for name, field in fields.items():
				if name in ("condition test", "condition value") and answer.get("condition column") == chatdata.NO_FILTER:
					answer[name] = "" if name == "condition value" else chatdata.TESTS[0]
					continue
				one = {"type": "object", "properties": {name: field}, "required": [name], "additionalProperties": False}
				got = llm.json(VISION, system, question + "\n\n" + chatdata.oneFieldText(name), one,
					maxTokens=chatdata.FORM_TOKENS) or {}
				if name in got:
					answer[name] = got[name]
			return answer
		except LLMError:
			return {}

	# --- A question to the model, with the attached files ---

	def _answer(self, llm, task, message, reasoning, ceiling, chosen, small, show, turn, files=None):
		"""The model answers the whole conversation; with files attached it reads their digests and the passages that fit
		the message, numbered, and plain code turns each number into its place as the answer comes. An answer to a question
		about a file is held against the file a sentence at a time (chatdocs.Grounded); where it names a number or a name
		the file does not have, the file's own words are said instead. files: the files the answer is read from; the attached
		ones where None (a folder's files, for a question about all of them: Group 8a, idea 1)."""
		files = self.files if files is None else files
		many = len(files) > 1
		extra = chatModule.extraText(self._remembered(message, small), "" if small else self._skillLines(message))
		digest, given = "", []
		if files:
			digest = chatdocs.digest(files, chatModule.filesShare(reading.CHAT_DIGESTS, ceiling, chosen))
			if self._reshapes(message, turn):
				# "Make that last answer shorter": the answer is in the conversation, and the files need not be read again.
				if self.basis is not None and self.basis.kind == chatsure.FILES:
					task.basis = self.fileBasis(turn, message, files)
			else:
				given = chatdocs.relevant(
					files, message, reading.pacedPassages(
						chatModule.filesShare(reading.CHAT_PASSAGES, ceiling, chosen), self._readingRate()),
					limit=chatdocs.SMALL_CHOICES if small else None,
					fallback=chatdocs.refersToFile(message) or bool(getattr(task, "aboutFiles", False)),
					near=self.nearnessOf(message, files, task))
		facts = chatdocs.aboutFiles(message, given) or (bool(given) and bool(getattr(task, "heldToFiles", False)))
		if small and facts:
			# The very smallest models choose the passage that answers, and its words are said as they are.
			one = self._chosenPassage(llm, message, given, many)
			show(chatdocs.quotedAnswer(one, many), asIs=True)
			task.basis = self.plainBasis(turn, message, one.item.name)
			turn.forModel = f"(VisionClaw read {chatdocs.sourceOf(one)[0]} of the attached file to the user, word for word.)"
			self.sources = [chatdocs.sourceOf(one)]
			return
		# Passage numbers are asked for only in an answer to a question: a poem or a letter is not cut by places.
		passages = chatdocs.questionExtra(
			given, many, cite=bool(given) and (facts or chatdocs.asksFacts(message)), only=facts or chatdocs.refersToFile(message))
		extra = "\n\n".join(part for part in (extra, passages) if part)
		messages = chatModule.messages(
			self.conversation, self.chatting(), message, extra, ceiling, chosen, digest=digest)
		cited = chatdocs.Cited(given, many) if given else None
		grounded = None
		if facts:
			grounded = chatdocs.Grounded(
				[message, digest] + [one.piece.text for one in given] + [one.item.name for one in given] + self.projectWords())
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

		if facts or (given and chatdocs.refersToFile(message)):
			task.basis = self.fileBasis(turn, message, files)
		task.wording = True
		held = ask(messages)
		if state["guard"].copied and not held.strip() and not turn.text.strip():
			# The model wrote one of VisionClaw's own notes as its answer: asked once more, without the turns plain code
			# answered (chatdocs.NoteGuard).
			state["guard"] = chatdocs.NoteGuard()
			held = ask(chatModule.messages(
				self.conversation, self.chatting(), message, extra, ceiling, chosen, digest=digest, plain=False))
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
				task.basis = self.plainBasis(turn, message, best.item.name if best is not None else "")
			self.sources = [chatdocs.sourceOf(best)] if best is not None else []
		elif cited is not None and cited.used:
			self.sources = [chatdocs.sourceOf(one) for one in cited.used]
			task.basis = self.fileBasis(turn, message, files)
		elif facts:
			line, best = chatdocs.sourcesLine(turn.text, given, many)
			if line:
				turn.added = line
				self.sources = [chatdocs.sourceOf(best)]

	def _room(self, runtime):
		"""With files attached, a model that is started gets all its context at once (runtime.withRoom)."""
		give = getattr(runtime, "withRoom", None)
		return give(bool(self.files)) if give is not None else contextlib.nullcontext()

	def _readingRate(self):
		"""Seconds the chat's model takes here to read 1000 characters, or None where that is not known."""
		try:
			return self.plugin.runtime.readingRate(VISION)
		except Exception:
			return None

	def _reshapes(self, message, turn):
		"""Whether a message only asks for the last answer in another shape: there is an answer the model has in the
		conversation as it was said (a part read aloud it has not), and no file was attached since (then "it" is the file)."""
		if not chatdocs.reshapesAnswer(message):
			return False
		before = [one for one in self.conversation.turns if one is not turn]
		answers = [one for one in before if one.role == chatModule.VISIONCLAW and one.text.strip()]
		return bool(answers) and answers[-1] is not getattr(self, "lastAttach", None) and answers[-1].sentText() == answers[-1].text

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

	# --- Pictures, scanned pages, charts and equations (Phase 3) ---

	def _ocrLines(self, image, task):
		"""NVDA's OCR's lines of words in a picture (chatfiles.ocrLines), or None where OCR cannot be used here."""
		ocr = self.ocr
		if ocr is None:
			try:
				from . import chatfiles
				ocr = chatfiles.ocrLines
			except Exception:
				return None
		task.check()
		try:
			lines = ocr(image, task.cancel)
		except taskModule.Cancelled:
			raise
		except Exception:
			lines = None
		task.check()
		return lines

	def _speech(self, markup):
		"""NVDA's math speech's words for an equation (chatfiles.mathSpeech: MathCAT where NVDA has it), or None."""
		speech = self.mathSpeech
		if speech is None:
			try:
				from . import chatfiles
				speech = chatfiles.mathSpeech
			except Exception:
				return None
		try:
			words = speech(markup) if markup else None
		except Exception:
			return None
		return " ".join(str(words).split()) if words else None

	def _pageImage(self, item, page, task):
		"""The picture of a page of an attached PDF: its own stored picture, else one Windows' PDF renderer makes, in a
		folder of VisionClaw's own that is deleted at once. The last few are kept in memory while the chat is open."""
		key = (item.path, page)
		for kept, image in self._pages:
			if kept == key:
				return image
		image = mediaModule.pageImage(item.path, page)
		if image is None:
			task.activity = f"making a picture of page {page} of {item.name}"
			renderer = renderModule.Renderer(self._workDir(), self.renderer or _renderRunner)
			try:
				image = renderer.render(item.path, [page], stop=task.cancel)[page]
			except documentsModule.Stopped:
				task.check()
				raise
		self._pages = (self._pages + [(key, image)])[-PAGES_KEPT:]
		return image

	def _pageSeconds(self):
		times = self._pageTimes
		return sum(times) / len(times) if times else chatpics.PAGE_SECONDS

	def _readPages(self, need, task, record):
		"""Read scanned pages from their pictures: NVDA's OCR reads each page, and the parts with ink it read nothing in go
		to the model that sees, each said to be the model's. A long scanned document is said to take a while first; Escape
		stops it, and the pages read so far stay read."""
		seconds = self._pageSeconds()
		for item, pages in need.items():
			if len(pages) > chatpics.ASK_PAGES:
				self.speak(chatpics.timeText(item, len(pages), seconds))
		for item, pages in need.items():
			try:
				for number, page in enumerate(pages, 1):
					task.check()
					task.activity = f"reading page {page} of {item.name} from its picture" + (
						f", {number} of {len(pages)}" if len(pages) > 1 else "")
					started = time.monotonic()
					try:
						image = self._pageImage(item, page, task)
					except documentsModule.DocumentError as e:
						chatpics.pageRead(item.doc, page, str(e))
						continue
					lines = self._ocrLines(image, task)
					read = chatpics.ocrText(lines) if lines is not None else ""
					parts = chatpics.missed(image, lines) if lines is not None else [(0, 0, image.size[0], image.size[1])]
					said, note = self._seeParts(image, parts, task, record)
					text = chatpics.seenText(read, said)
					if lines is None:
						# Translators: Said of a scanned page in the VisionClaw chat when NVDA's OCR cannot be used here.
						text = "\n".join(line for line in (_("NVDA's OCR is not available here."), text) if line)
					if note:
						text = "\n".join(line for line in (text, note) if line)
					block = chatpics.pageRead(item.doc, page, text)
					if block is not None and lines is not None:
						scanModule.markBullets(image, lines)
						# What was read, kept with the page, so that it is not read again to make a document of it (Group 8a,
						# idea 4).
						block.extra["scan"] = {"size": image.size, "lines": lines, "parts": [(box, said[at] if at < len(said)
							else "") for at, box in enumerate(parts)], "text": "", "blind": bool(note)}
					self._pageTimes = (self._pageTimes + [time.monotonic() - started])[-10:]
			finally:
				item.pieces = passagesModule.passages(item.doc)

	def _seeParts(self, image, parts, task, record, question=None, tokens=None):
		"""What the model that sees reads in the parts of a page OCR read nothing in: ([its words for each part], a note
		where they could not be read). question, tokens: asked in place of chatpics.MISSED_QUESTION (a whole page, where OCR
		cannot be used, Group 8a's idea 4)."""
		if not parts:
			return [], ""
		runtime = self.plugin.runtime
		said = []
		# Translators: Said of a scanned page in the VisionClaw chat when a part OCR could not read was not read either.
		blind = _("A part of this page that OCR could not read, such as a drawing, was not read: the model chosen for the "
			"chat does not take in pictures.")
		try:
			with runtime.chatting(self.entry()), runtime.noting(record.speeds), self._inUse():
				chosen = runtime.entry(VISION)
				if chosen is None or PICTURES not in loadedInputs(chosen):
					return [], blind
				llm = LLM(runtime, task)
				for box in parts:
					task.check()
					jpeg = prepareImage(chatpics.crop(image, box), self.pictureSide)
					messages = [{"role": "system", "content": prompts.seeing()}, _withPicture(
						{"role": "user", "content": question or chatpics.MISSED_QUESTION}, jpeg)]
					said.append(llm.converse(VISION, messages, tokens or PART_TOKENS, "off", exact=True) or "")
		except ModelMissing:
			return [], blind
		return said, ""

	def _targetImage(self, target, task):
		"""The picture a question is about, opened: a picture file, a picture inside a document, or a page's picture."""
		if target.page is not None:
			return self._pageImage(target.item, target.page, task)
		if target.block is not None:
			name = chatpics.where(target)
			return mediaModule.openImage(mediaModule.pictureBytes(target.item.doc, target.block), name[:1].upper() + name[1:])
		return chatpics.imageOf(target.item)

	def _readIn(self, target, task, record):
		"""The words OCR reads in a picture, read once and kept with it: "" where it read none, None where OCR cannot be
		used here."""
		item = target.item
		if target.page is not None:
			if chatpics.unreadPages(item, [target.page]):
				self._readPages({item: [target.page]}, task, record)
			block = next((one for one in item.doc.of(documentsModule.model.SCANNED) if one.address.page == target.page), None)
			return block.text if block is not None else ""
		if target.block is not None:
			if "ocr" not in target.block.extra:
				lines = self._ocrLines(self._targetImage(target, task), task)
				target.block.extra["ocr"] = chatpics.ocrText(lines) if lines is not None else None
			return target.block.extra.get("ocr")
		if item.doc.info.get("ocr") is None:
			lines = self._ocrLines(chatpics.imageOf(item), task)
			if lines is not None:
				item.doc.info["ocr"] = chatpics.ocrText(lines)
		return item.doc.info.get("ocr")

	def _seeing(self):
		"""The models on this computer that take in pictures."""
		models = self.plugin.models
		try:
			entries = models.entries()
		except Exception:
			return []
		return [entry for entry in entries if models.isInstalled(entry) and PICTURES in loadedInputs(entry) and not isEdge(entry)]

	def _plainPicture(self, pic, task, record, message, show, turn):
		"""What plain code says about a picture, a chart or an equation, without a model: True where it said it."""
		kind, target = pic.kind, pic.target
		if kind == chatpics.NO_PICTURE:
			show(noPictureText(), asIs=True)
			return True
		if kind in (chatpics.TAKEN, chatpics.PLACE):
			answer = chatpics.takenAnswer if kind == chatpics.TAKEN else chatpics.placeAnswer
			text = answer(target.item)
			show(text, asIs=True)
			task.basis = self.plainBasis(turn, message, target.item.name, again=lambda: answer(target.item))
			turn.forModel = f"(VisionClaw said, from the photo's own facts: {text})"
			return True
		if kind == chatpics.CHART:
			self._chartAnswer(pic, message, show, turn)
			task.basis = self.plainBasis(turn, message, pic.item.name if pic.item is not None else "")
			return True
		if kind in (chatpics.EQUATION, chatpics.EQUATION_PAGE) and pic.item is not None:
			self._fileEquation(pic, show, turn)
			task.basis = self.plainBasis(turn, message, pic.item.name)
			return True
		if kind == chatpics.EQUATION_PAGE and self.lastEquation is not None and (
				target is None or self.lastEquation[3] is target.item):
			self._openEquationPage(show)
			return True
		if kind == chatpics.TEXT:
			self._textAnswer(target, task, record, message, show, turn)
			task.basis = self.toldBasis(turn, message, chatsure.OCR_TEXT)
			return True
		if kind == chatpics.ASK and target is not None and target.block is None and target.page is None \
				and target.item.doc.kind != chatpics.PICTURE:
			item = target.item
			count = len(item.doc.of(documentsModule.model.PICTURE))
			if target.index:
				show(chatpics.noSuchPicture(item, target.index, count), asIs=True)
			else:
				show(chatdocs.listAnswer(item, chatdocs.PICTURES, len(self.files) > 1), asIs=True)
			return True
		return False

	def _textAnswer(self, target, task, record, message, show, turn):
		"""The words OCR read in a picture, word for word, said to be read by OCR."""
		try:
			read = self._readIn(target, task, record)
		except documentsModule.DocumentError as e:
			show(str(e), asIs=True)
			return
		where = chatpics.where(target)
		if read is None:
			show(chatpics.noOcrText(where), asIs=True)
		elif not read.strip():
			show(chatpics.noTextText(where), asIs=True)
		else:
			show(chatpics.head(target, ocr=True) + "\n" + read.strip(), asIs=True)
			turn.forModel = f"(VisionClaw read the text of {where} to the user, as OCR read it:)\n{read.strip()}"
		target.said = f"{message} {read or ''}"
		self.recentPicture = target

	def _chartAnswer(self, pic, message, show, turn):
		"""A chart an office program made, from its own data: no model, and no number guessed."""
		item = pic.item
		block, index = chatpics.blockNumbered(item, documentsModule.model.CHART, pic.number)
		if block is None:
			show(chatpics.noSuch(item, "chart", pic.number, index), asIs=True)
			return
		text = chatpics.chartText(block.chart, message)
		where = f"chart {index} of {item.name}" + (f", {block.address.words()}" if block.address.words() else "")
		show(text, asIs=True)
		# Translators: Said after the data of a chart is read in the VisionClaw chat. {where}: which chart of which file.
		turn.added = _("That is {where}.").format(where=where)
		turn.forModel = f"(VisionClaw read the data of {where} to the user:)\n{text}"
		self.sources = [(where, chartsModule.chartMarkdown(block.chart) or text)]

	def _fileEquation(self, pic, show, turn):
		"""An equation of a file: its line shown, NVDA's math speech's words spoken (else words plain code makes), or the
		equation opened as a page with its MathML."""
		item = pic.item
		block, index = chatpics.blockNumbered(item, documentsModule.model.MATH, pic.number)
		if block is None:
			show(chatpics.noSuch(item, "equation", pic.number, index), asIs=True)
			return
		markup = mathmlModule.mathmlOf(block)
		line = block.text or mathmlModule.lineOf(markup)
		title = f"Equation {index} of {item.name}"
		self.lastEquation = (markup, title, line, item)
		if pic.kind == chatpics.EQUATION_PAGE:
			self._openEquationPage(show)
			return
		self._sayEquation(markup, line, f"{title}, from the file:", show, turn)
		turn.forModel = f"(VisionClaw read {title} to the user, from the file: {line})"
		self.sources = [(f"equation {index} of {item.name}" + (f", {block.address.words()}" if block.address.words() else ""), line)]

	def _sayEquation(self, markup, line, head, show, turn):
		words = self._speech(markup) or mathmlModule.spokenLine(line)
		show(f"{head}\n{line}", asIs=True, said=f"{head}\n{words}")
		turn.added = chatpics.PAGE_HINT

	def equationPage(self):
		"""(the HTML page, its title) of the equation said last, or None."""
		if self.lastEquation is None:
			return None
		markup, title, line, _item = self.lastEquation
		return chatpics.equationHtml(markup, title, line), title

	def _openEquationPage(self, show):
		page = self.equationPage()
		if page is None:
			show(chatpics.NO_EQUATION_YET, asIs=True)
			return
		html, title = page
		if self.showPage is not None:
			self.callAfter(self.showPage, html, title, True)
		show(chatpics.pageOpenedText(title), asIs=True)

	def _modelPicture(self, pic, llm, task, record, message, reasoning, ceiling, chosen, show, turn):
		"""What the model answers about a picture, a chart in a picture or an equation: one picture to a question."""
		kind, target = pic.kind, pic.target
		if kind == chatpics.EXPLAIN and pic.item is not None:
			block, index = chatpics.blockNumbered(pic.item, documentsModule.model.MATH, pic.number)
			if block is None:
				show(chatpics.noSuch(pic.item, "equation", pic.number, index), asIs=True)
				return
			markup = mathmlModule.mathmlOf(block)
			self._explain(llm, message, mathmlModule.latexOf(markup) or block.text, block.text or mathmlModule.lineOf(markup),
				reasoning, ceiling, chosen, show, turn)
			return
		if PICTURES not in loadedInputs(chosen):
			show(chatpics.cannotSee(chosen, self._seeing()), asIs=True)
			return
		if target is None:
			show(noPictureText(), asIs=True)
			return
		try:
			image = self._targetImage(target, task)
		except documentsModule.DocumentError as e:
			show(str(e), asIs=True)
			return
		if kind in (chatpics.EQUATION, chatpics.EQUATION_PAGE, chatpics.EXPLAIN):
			latex = self._transcribe(target, image, llm, show, turn)
			if latex and kind == chatpics.EQUATION_PAGE:
				self._openEquationPage(show)
			elif latex and kind == chatpics.EXPLAIN:
				show("\n\n", asIs=True)
				self._explain(llm, message, latex, mathmlModule.latexText(latex), reasoning, ceiling, chosen, show, turn)
			return
		try:
			read = self._readIn(target, task, record) or ""
		except documentsModule.DocumentError:
			read = ""
		jpeg = prepareImage(image, self.pictureSide)
		task.basis = self.pictureBasis(turn, message, target)
		if pic.chart:
			self._chartParts(target, jpeg, read, llm, task, show, turn)
		else:
			question = chatpics.question(message, target, read)

			def messagesFor(plain):
				messages = chatModule.messages(self.conversation, self.withProject(prompts.seeing()), question, "", ceiling, chosen, plain=plain)
				messages[-1] = _withPicture(messages[-1], jpeg)
				return messages

			show(chatpics.head(target) + "\n", asIs=True)
			task.wording = True
			answer = self._guarded(llm, messagesFor, reasoning, show, turn, bool(read.strip()), chatpics.HeadGuard())
			task.wording = False
			# A number the model read that OCR did not read in the picture, nor the user wrote, was read by eye: said so.
			byEye = chatpics.byEyeText(chatpics.unread(answer or "", read, message))
			if byEye:
				turn.added = byEye
		target.said = f"{message} {turn.text}"
		self.recentPicture = target

	def _chartParts(self, target, jpeg, read, llm, task, show, turn):
		"""A chart that is only a picture, asked about in parts, one small question each; a number the model reads that
		OCR did not read is said to be read by eye and not confirmed."""
		from .claw import windowlearn
		answers = {}
		for key, asked, schema in windowlearn.chartQuestions():
			task.check()
			task.activity = f"asking about the chart in {chatpics.where(target)}"
			try:
				answers[key] = llm.json(VISION, prompts.IDENTITY + "\n" + windowlearn.CHART_SYSTEM, asked, schema, maxTokens=80,
					image=jpeg)
			except LLMError:
				answers[key] = {}
		lines = chatpics.chartLines(answers, read.split())
		show(chatpics.head(target) + "\n" + "\n".join(lines), asIs=True)
		# Sent back in later turns as VisionClaw's note, never as the model's own words: given the lines plain code made
		# as its own answer, Qwen4 35B A3B copied them whole before its next answer (2026-12-16).
		turn.forModel = f"(VisionClaw read the chart in {chatpics.where(target)} to the user, in parts, as the model saw it: " \
			+ " ".join(lines[:-1]) + ")"

	def _transcribe(self, target, image, llm, show, turn):
		"""An equation in a picture, written as LaTeX by the model that sees, made MathML by plain code and said: the
		model's reading, which can be wrong. Returns the LaTeX, or "" where the model found none."""
		jpeg = prepareImage(image, self.pictureSide)
		try:
			answer = llm.json(VISION, prompts.seeing(), chatpics.EQUATION_QUESTION, chatpics.LATEX_SCHEMA, maxTokens=300, image=jpeg)
		except LLMError:
			answer = {}
		latex = " ".join(str((answer or {}).get("latex") or "").split()).strip().strip("$").strip()
		where = chatpics.where(target)
		if not latex:
			show(chatpics.noEquationText(where), asIs=True)
			return ""
		markup = mathmlModule.latexToMathml(latex)
		line = mathmlModule.lineOf(markup) if markup else mathmlModule.latexText(latex)
		self.lastEquation = (markup, f"The equation in {where}", line, target.item)
		self._sayEquation(markup, line, chatpics.head(target, by="the model, which can be wrong"), show, turn)
		turn.forModel = f"(VisionClaw read the equation in {where} to the user, as the model read it: {line})"
		return latex

	def _explain(self, llm, message, latex, line, reasoning, ceiling, chosen, show, turn):
		"""An equation explained by the model, given as LaTeX and as one line."""
		question = chatpics.explainQuestion(message, latex, line)
		self._guarded(llm, lambda plain: chatModule.messages(
			self.conversation, self.chatting(), question, "", ceiling, chosen, plain=plain), reasoning, show, turn, True)

	def _guarded(self, llm, messagesFor, reasoning, show, turn, exact, head=None):
		"""The model's answer shown as it comes, one of VisionClaw's own notes copied from the conversation never shown or
		spoken (chatdocs.NoteGuard): where nothing else was written, it is asked once more without the turns plain code
		answered, else NO_OWN_ANSWER is said. Found on 2026-12-16 with Qwen4 35B A3B (tests/live_chatpics.py): asked to
		explain an equation read just before, it began its answer with the note of that turn. head: a chatpics.HeadGuard,
		for an answer about a picture, which leaves out VisionClaw's own head where the model copied it. Returns the answer."""
		state = {"came": False, "guard": chatdocs.NoteGuard()}
		before = turn.text

		def piece(delta):
			state["came"] = True
			out = state["guard"].feed(delta)
			out = head.feed(out) if head is not None else out
			if turn.text == before:
				# Nothing of the answer shown yet: no blank line before it (left where a copied note was taken out).
				out = out.lstrip()
			show(out)

		def ask(sent):
			state["came"] = False
			answer = llm.converse(VISION, sent, CHAT_TOKENS, _thinking(reasoning), onText=piece, exact=exact)
			if not state["came"] and answer:
				piece(answer)
			held = state["guard"].finish()
			if head is not None:
				held = head.feed(held) + head.finish()
			return held

		held = ask(messagesFor(True))
		if state["guard"].copied and not held.strip() and turn.text == before:
			state["guard"] = chatdocs.NoteGuard()
			held = ask(messagesFor(False))
		show(held.lstrip() if turn.text == before else held)
		if state["guard"].copied and turn.text == before:
			show(chatdocs.NO_OWN_ANSWER, asIs=True)
		return turn.text[len(before):]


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
			# Phase 4: every number of a workbook's summary is worked out by plain code and said first, as it is; the
			# model then says only what the workbook is for, held against those facts and the tables' texts, with no
			# number of its own. A workbook whose sheets make no table keeps Phase 2b's counted facts and summary.
			counted = chatdata.summaryFacts(item)
			facts = counted or chatdocs.workbookFacts(item.doc)
			source = chatdocs.workbookQuestion(item, facts, chars)
			if small:
				show("\n".join(facts), asIs=True)
			elif counted:
				show("\n".join(facts), asIs=True)
				show("\n", asIs=True)
				self._worded(llm, prompts.IDENTITY + "\n" + chatdata.ABOUT_SYSTEM, source, chatdata.ABOUT_TOKENS, reasoning,
					chatdata.summarySources(item, facts), show, turn, task=task)
			else:
				self._worded(llm, prompts.IDENTITY + "\n" + chatdocs.SHEET_SYSTEM.format(
					sentences=chatdocs.WHOLE_SENTENCES[length]), source, chatdocs.SUMMARY_TOKENS[length], reasoning,
					[source, item.name, item.doc.title], show, turn, task=task)
			turn.added = "\n".join(line for line in (turn.added, f"Summarized from the sheets of {item.name}.") if line)
			turn.forModel = ""
			self.sources = [(item.name, "\n".join(facts))]
			if small or counted:
				task.basis = self.plainBasis(turn, task.request, item.name,
					again=lambda: "\n".join(chatdata.summaryFacts(item) or chatdocs.workbookFacts(item.doc)))
			return
		parts, place = chatdocs.summaryParts(item, part, chars)
		if not parts:
			show(place, asIs=True)
			return
		sheet = worksheet.Sheet(None, found.what or item.name)
		task.basis = self.fileBasis(turn, "", [item])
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
					self._worded(llm, self.withProject(prompts.IDENTITY + "\n" + chatdocs.PART_SYSTEM.format(
						sentences=chatdocs.WHOLE_SENTENCES[length])), chatdocs.partQuestion(item, one, length),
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
					llm, self.withProject(prompts.IDENTITY + "\n" + chatdocs.JOIN_SYSTEM.format(
						sentences=chatdocs.WHOLE_SENTENCES[length])),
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

	def _worded(self, llm, system, question, tokens, reasoning, sources, show, turn, parts=None, task=None, stopped=None):
		"""A summary written and spoken as it comes, held against its sources a sentence at a time; where it names a number
		or a name they do not have, the rest is left out and, for a summary of parts, each part's own summary is said."""
		grounded = chatdocs.Grounded(list(sources) + self.projectWords())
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
			if stopped is not None:
				# An explanation held against a formula's cells: said where it stopped, with nothing put in its place.
				said = stopped(named)
			elif parts:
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
			# The chat's own skills too (skills.CHAT), which nothing outside the chat reads.
			return skillsModule.guide(skills.choose(message, chat=True))
		except Exception:
			return ""

	# --- Saving and opening ---

	def save(self):
		"""Save the chat; returns the path. Raises OSError or ValueError where it cannot be saved."""
		return self.store.save(self.conversation)

	def open(self, path):
		"""Open a saved chat; the files attached to the chat before go with it (a saved chat keeps no files)."""
		model = self.conversation.model
		loaded = self.store.load(path)
		if self.private:
			self.forgetPrivate()
		self._begin()
		self.conversation = loaded
		self.conversation.model = model
		self.files, self.reading, self.sources = [], None, []
		self.recentPicture, self.lastEquation, self._pages = None, None, []
		self.webFound = None
		self.folder, self.folderNewest = None, False
		# A quiz, photos and suggestions belong to the chat that was open before.
		self.study, self.photos, self.carriedFrom, self.hinted = None, None, [], set()
		self.basis = self.toldBasis(None, "", chatsure.GONE_TEXT) if any(
			turn.role == chatModule.VISIONCLAW for turn in self.conversation.turns) else None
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
