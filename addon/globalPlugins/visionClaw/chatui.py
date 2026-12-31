# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the VisionClaw chat window (NVDA+Alt+Q) and the window of saved chats (docs/PLAN-chatbot.md, 4.9 and
# Phase 1). One window only, not modal; NVDA+Alt+Q again brings it to the front. Everything is worked from the keyboard:
# Enter sends, Shift+Enter makes a new line, Escape stops an answer and closes the window when none is being written,
# and the keys of the window are ones every keyboard has. The answer is spoken while it is written and shown in the
# Conversation box, which can be read line by line; the focus is never taken away. Files are attached (Phase 2b of the
# plan) with the Attach files button or Control+O, with Control+V of files copied in File Explorer, and by naming them in
# a message ("attach my budget spreadsheet"); the list of attached files shows them, and Delete takes one away. Nothing
# of a chat is written to VisionClaw's log: what the window does with the chat's words is done inside debuglog.quiet()
# (the plan, 4.7). The turns themselves are chattools.py's. The chat searches the internet in the user's own browser
# (Phase 5, chatweb.py): the window gives the session the browser, which brings this window back to the front when a search
# is done, and "open source 2" opens a page a search read again in the browser.

import functools
import os
import threading

import addonHandler
import wx

from . import chattools, chatweb, projectsui, speedui
from .claw import chat as chatModule
from .claw import chatdocs, chatexport, chatprivate, debuglog, documents, host, mdpage, meaning, policy, websearch
from .claw import speed as speedWords

addonHandler.initTranslation()

# How long after a private chat was closed it is said that nothing of it was kept: NVDA says the window the user is back in first.
CLOSED_MS = 700
# Said once while NVDA runs, where NVDA's own log is set to record speech.
_told = {"speechLogged": False}


def _quietly(method):
	"""A handler of the window that works with the chat's words: nothing it does is written to VisionClaw's log."""
	@functools.wraps(method)
	def run(*args, **kwargs):
		with debuglog.quiet():
			return method(*args, **kwargs)
	return run


def helpText():
	# Translators: Shown in the Conversation box of the VisionClaw chat before anything was said.
	return _(
		"Nothing said yet. Type a message in the Message box and press Enter to send it; Shift+Enter makes a new line. "
		"You can talk about anything. The answer is spoken while it is written and shown here.\n"
		"Escape stops an answer, and closes the window when none is being written.\n"
		"Keys: Control+N new chat, Control+S save, Control+L saved chats, Control+B the last answer as a page, "
		"Control+R say the last answer again, Alt+Up and Alt+Down the previous and next message, Control+Shift+C copy the "
		"last answer.\n"
		"Documents: Control+O attaches files; Control+V in the Message box attaches files copied in File Explorer; or say "
		"\"attach\" and a file's name. Then ask about them, or say \"read page 2\", \"list the headings\", \"where does "
		"it mention\" and a word, or \"summarize it\". Every answer says where in the file it came from, and \"show me "
		"where\" shows those words as a page. Delete in the list of attached files takes one away.\n"
		"The internet: say \"search the web for\" and what to look for, or ask about something that changes, such as "
		"today's weather or the news. The search runs in your own browser; the answer says \"From the web\" and names each "
		"site, and \"open source 2\" opens a page again. VisionClaw's settings say whether the chat searches by itself.\n"
		"Files: say \"save that as a Word document in Documents\", \"save the table as an Excel workbook\" or \"make that "
		"into a PowerPoint presentation\" to save the last answer as a new file; then \"open it\" opens it.\n"
		"Folders: say \"summarize everything in this folder\", \"summarize all the files in my Contracts folder\" or "
		"\"which of these mentions the lease\" to work with every file of a folder, or of the attached files, at once.\n"
		"Two documents: attach both and say \"what changed between these?\", or say \"compare report v1.docx with report "
		"v2.docx\". Every difference is said with its place.\n"
		"Accessibility: say \"is this document accessible?\" to have it checked, then \"fix them\" to have what VisionClaw "
		"can fix made in a copy, each fix asked about. The original is never changed.\n"
		"Studying: say \"quiz me on this document\" or \"make flash cards from it\"; the questions are asked one at a time, "
		"and each answer is checked against the document. Say \"skip\", \"give me a hint\" or \"stop the quiz\". "
		"Nothing is kept unless you say \"save the questions\".\n"
		"Photos: say \"describe the photos in my Holiday folder\" or \"describe these pictures\"; then \"find the one "
		"with the dog\" or \"save the captions as a Word document\". No photo file is ever changed.\n"
		"Sending an answer: open the chat where the text should go, then say \"put that in my email\" or \"type that "
		"where I was\"; you are asked before anything is typed.\n"
		"Projects: say \"start a project called Garden\", \"add this file to the project\" and \"in this project, always "
		"answer briefly\"; \"open my garden project\" brings back its files, its instructions and its chats. Alt+J opens the "
		"window of projects.\n"
		"To find the part of a long file that answers you also where the file uses other words, type \"get search by meaning\": "
		"VisionClaw asks before it downloads a small model.\n"
		"Nothing of a chat is written to VisionClaw's log. When you close the window, you are asked whether to save the "
		"chat.")


def noFilesItem():
	# Translators: The only item of the list of attached files of the VisionClaw chat while none is attached.
	return _("No file is attached.")


def fileItem(item):
	# Translators: An item of the list of attached files of the VisionClaw chat. {number}: its number, {name}: the file's
	# name, {kind}: its kind ("Word"), {size}: "3 pages".
	return _("{number}. {name}, {kind}, {size}").format(
		number=item.number, name=item.name, kind=item.kindWords(), size=chatdocs.sizeText(item.doc))


def wildcard():
	"""The kinds the Attach files window offers: every document VisionClaw reads, the recordings it transcribes (Group 8b,
	idea 9), then all files."""
	from .claw import chatsound
	patterns = ";".join("*" + ending for ending in documents.KINDS)
	sounds = chatsound.wildcardPart()
	# Translators: The kinds of file offered in the window that attaches files to the VisionClaw chat.
	return _("Documents and recordings ({patterns})|{patterns}|Recordings ({sounds})|{sounds}|All files (*.*)|*.*").format(
		patterns=patterns + ";" + sounds, sounds=sounds)


def _documents():
	"""The user's Documents folder where Windows has it, also where it was moved to OneDrive."""
	from . import computertools
	return computertools.userFolders().get("documents") or ""


def _chooseFiles(parent):
	"""The paths chosen in Windows' own window for opening files, or []."""
	start = _documents()
	# Translators: Title of the window that attaches files to the VisionClaw chat.
	dialog = wx.FileDialog(parent, _("Attach files to the chat"), defaultDir=start if os.path.isdir(start) else "",
		wildcard=wildcard(), style=wx.FD_OPEN | wx.FD_MULTIPLE | wx.FD_FILE_MUST_EXIST)
	try:
		return list(dialog.GetPaths()) if dialog.ShowModal() == wx.ID_OK else []
	finally:
		dialog.Destroy()


def _chooseOne(parent, question, labels):
	"""The number of the choice the user takes in a list, or None."""
	# Translators: Title of the window that asks which of several found files to attach to the VisionClaw chat.
	dialog = wx.SingleChoiceDialog(parent, question, _("VisionClaw chat"), labels)
	if host.LINUX:
		from .onlinux import labels as named
		named.watch(dialog, question)
	try:
		return dialog.GetSelection() if dialog.ShowModal() == wx.ID_OK else None
	finally:
		dialog.Destroy()


def _askPassword(parent, name):
	"""The password of a locked file, typed into a password field, or None. It is used once and kept nowhere."""
	# Translators: The question for the password of a locked file attached to the VisionClaw chat. {name} is the file.
	dialog = wx.PasswordEntryDialog(parent, _("{name} is locked with a password. Type it to read the file:").format(
		name=name), _("VisionClaw chat"))
	try:
		return dialog.GetValue() if dialog.ShowModal() == wx.ID_OK else None
	finally:
		dialog.Destroy()


def _clipFiles():
	from . import chatfiles
	return chatfiles.clipboardFiles()


def _clipPicture():
	from . import chatfiles
	return chatfiles.clipboardPicture()


def _findFiles(words, cancel=None):
	from . import chatfiles
	return chatfiles.findNamed(words, cancel)


def _inBackground(work, then):
	"""work() on a worker thread, inside debuglog.quiet(); then(result) on NVDA's main thread."""
	def run():
		with debuglog.quiet():
			try:
				result = work()
			except Exception as e:
				result = e
		wx.CallAfter(then, result)
	threading.Thread(target=run, name="visionClaw-chat-find", daemon=True).start()


def speechLoggedText():
	# Translators: Said once when the VisionClaw chat opens while NVDA's own log is set to record speech.
	return _(
		"NVDA's own logging level is set to record speech, so NVDA writes what it speaks of this chat into NVDA's log. "
		"VisionClaw writes nothing of the chat into its own log, and does not change NVDA's level: it is in NVDA's "
		"settings, Privacy and Security, Logging level.")


def speechLogged():
	"""Whether NVDA's own log records what is spoken: its level is input/output or debug (logHandler.Logger.IO, read in
	NVDA 2026.3.1's source/logHandler.py)."""
	try:
		from logHandler import log
		return bool(log.isEnabledFor(log.IO))
	except Exception:
		return False


def showPage(html, title):
	"""A page in NVDA's browse mode (ui.browseableMessage), with a Close button where this NVDA has one; NVDA 2024.1's
	takes only the message, the title and isHtml."""
	import ui
	try:
		ui.browseableMessage(html, title, isHtml=True, closeButton=True)
	except TypeError:
		ui.browseableMessage(html, title, isHtml=True)


# The MathML elements and attributes an equation's page keeps (claw/documents/mathml.py keeps no others), so that NVDA's
# math speech reads the equation there. ui.browseableMessage cleans a page with nh3.clean, whose own list keeps no MathML
# (read in NVDA 2026.3.1's source/ui.py: sanitizeHtmlFunc, nh3.clean by default).
MATH_TAGS = frozenset((
	"math", "mrow", "mi", "mn", "mo", "mtext", "ms", "mspace", "msup", "msub", "msubsup", "mfrac", "msqrt", "mroot", "munder",
	"mover", "munderover", "mmultiscripts", "mprescripts", "none", "mtable", "mtr", "mtd", "mlabeledtr", "mfenced", "menclose",
	"mpadded", "mphantom", "mstyle", "merror"))
MATH_ATTRIBUTES = frozenset((
	"xmlns", "display", "mathvariant", "open", "close", "separators", "fence", "stretchy", "form", "linethickness",
	"columnalign", "rowalign", "notation", "accent", "accentunder", "displaystyle", "scriptlevel", "largeop", "movablelimits",
	"separator", "lspace", "rspace", "width", "height", "depth", "symmetric", "columnspan", "rowspan", "bevelled"))


def mathSanitizer():
	"""nh3.clean with MathML kept, for a page that holds an equation; None where this NVDA has no nh3."""
	try:
		import nh3
	except ImportError:
		return None
	tags = set(nh3.ALLOWED_TAGS) | set(MATH_TAGS)
	attributes = {tag: set(names) for tag, names in nh3.ALLOWED_ATTRIBUTES.items()}
	for tag in MATH_TAGS:
		attributes[tag] = set(attributes.get(tag, ())) | set(MATH_ATTRIBUTES)
	return lambda text: nh3.clean(text, tags=tags, attributes=attributes)


def showMathPage(html, title):
	"""A page with an equation's MathML, which NVDA's math speech reads in browse mode."""
	import ui
	sanitize = mathSanitizer()
	if sanitize is None:
		showPage(html, title)
		return
	try:
		ui.browseableMessage(html, title, isHtml=True, closeButton=True, sanitizeHtmlFunc=sanitize)
	except TypeError:
		showPage(html, title)


def _message(text):
	import ui
	ui.message(text)


def _askSave(parent):
	"""Yes, No or Cancel: whether to save the chat before it is left."""
	import gui
	# Translators: The question when the VisionClaw chat is closed, or a new or another chat is opened, with something
	# unsaved.
	answer = gui.messageBox(_("Save this chat?"), _("VisionClaw chat"), wx.YES_NO | wx.CANCEL | wx.ICON_QUESTION, parent)
	return "yes" if answer == wx.YES else "no" if answer == wx.NO else "cancel"


def _askKeep(parent):
	"""Whether to save a private chat all the same, asked where the user presses Save or says so."""
	import gui
	return gui.messageBox(chatprivate.KEEP_QUESTION, _("VisionClaw chat"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, parent) == wx.YES


class ChatDialog(projectsui.Desk, wx.Dialog):
	"""The VisionClaw chat. session: chattools.Session. voice: asking by voice (voiceui.Voice), or None. names: names of
	where the user is, for the speech model. onModel(modelId): the Model list was changed. onClosed(): the window is gone.
	The rest are stand-ins in the tests: message(text) says something, askSave(parent) gives "yes", "no" or "cancel",
	openPage(html, title), copy(text), recycle(path), chooseFiles(parent) the paths chosen to attach, clipFiles() the
	files copied, clipPicture() whether a picture is copied, findFiles(words, cancel) the documents named in words,
	chooseOne(parent, question, labels) a choice among them, askPassword(parent, name), background(work, then), browser the
	user's browser as a search reads it (chatweb.NvdaBrowser), openAddress(url) a page opened again in it, projectAsk(parent,
	question, title) and projectText(parent, question, value, lines) the questions of projects (projectsui.Desk), chooseFolder(
	parent) a folder chosen for one."""

	def __init__(self, parent, session, voice=None, names=(), reasoning=policy.AUTO, onModel=None, onClosed=None,
			message=None, askSave=None, askKeep=None, openPage=None, copy=None, recycle=None, chooseFiles=None, clipFiles=None,
			clipPicture=None, findFiles=None, chooseOne=None, askPassword=None, background=None, browser=None,
			openAddress=None, projectAsk=None, projectText=None, chooseFolder=None):
		# Translators: Title of the VisionClaw chat window.
		super().__init__(parent, title=_("VisionClaw chat"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.session = session
		self._projectAsk = projectAsk or _yesNo
		self._projectText = projectText or _projectText
		self._chooseFolder = chooseFolder or _chooseFolder
		self._voice, self._names = voice, tuple(names or ())
		self._onModel, self._onClosed = onModel, onClosed
		self._say = message or _message
		self._askSave = askSave or _askSave
		self._askKeep = askKeep or _askKeep
		self._openPage = openPage or showPage
		self._openMathPage = openPage or showMathPage
		session.showPage = lambda html, title, math=False: (self._openMathPage if math else self._openPage)(html, title)
		self._copy = copy or _copyToClip
		self._recycle = recycle
		self._chooseFiles = chooseFiles or _chooseFiles
		self._clipFiles = clipFiles or _clipFiles
		self._clipPicture = clipPicture or _clipPicture
		self._findFiles = findFiles or _findFiles
		self._chooseOne = chooseOne or _chooseOne
		askPassword = askPassword or _askPassword
		session.askPassword = lambda name: askPassword(self, name)
		self._background = background or _inBackground
		# Searching the internet (Phase 5): the user's own browser, read through NVDA, which brings this window back.
		session.browser = browser or chatweb.NvdaBrowser(self)
		# Doing things (Phase 6): after a request done in the window that was in front, this window is brought back to the
		# front the same way, with NVDA's focus seen in it.
		session.comeBack = session.browser.back if hasattr(session.browser, "back") else None
		self._openAddress = openAddress or chatweb.openAddress
		self._at = None
		self._closing = False
		self._savedDialog = None
		main = wx.BoxSizer(wx.VERTICAL)
		# Translators: Label of the read-only box that shows the conversation in the VisionClaw chat.
		main.Add(wx.StaticText(self, label=_("&Conversation:")), flag=wx.LEFT | wx.RIGHT | wx.TOP, border=10)
		self.conversation = wx.TextCtrl(self, value=helpText(), size=(620, 260), style=wx.TE_MULTILINE | wx.TE_READONLY)
		main.Add(self.conversation, proportion=1, flag=wx.ALL | wx.EXPAND, border=10)
		# Translators: Label of the box where the user types a message in the VisionClaw chat.
		main.Add(wx.StaticText(self, label=_("&Message (Enter sends, Shift+Enter makes a new line):")),
			flag=wx.LEFT | wx.RIGHT, border=10)
		self.message = wx.TextCtrl(self, size=(620, 80), style=wx.TE_MULTILINE)
		main.Add(self.message, flag=wx.ALL | wx.EXPAND, border=10)
		# Translators: Label of the list of files attached to the VisionClaw chat. Delete takes the selected one away.
		main.Add(wx.StaticText(self, label=_("Attached &files (Delete takes one away):")), flag=wx.LEFT | wx.RIGHT, border=10)
		filesRow = wx.BoxSizer(wx.HORIZONTAL)
		self.filesList = wx.ListBox(self, size=(480, 60))
		filesRow.Add(self.filesList, proportion=1, flag=wx.RIGHT, border=8)
		# Translators: Button of the VisionClaw chat that attaches files (Control+O does the same).
		self.attachBtn = wx.Button(self, label=_("Attac&h files..."))
		filesRow.Add(self.attachBtn, flag=wx.ALIGN_TOP)
		main.Add(filesRow, flag=wx.LEFT | wx.RIGHT | wx.BOTTOM | wx.EXPAND, border=10)
		row = wx.BoxSizer(wx.HORIZONTAL)
		# Translators: Label of the list of models in the VisionClaw chat: the model that answers this chat.
		row.Add(wx.StaticText(self, label=_("M&odel:")), flag=wx.ALIGN_CENTER_VERTICAL)
		self.choices = chattools.modelChoices(session.plugin.models, getattr(session.plugin, "runtime", None))
		self.model = wx.Choice(self, choices=[label for _ident, label in self.choices])
		ids = [ident for ident, _label in self.choices]
		self.model.SetSelection(ids.index(session.conversation.model) if session.conversation.model in ids else 0)
		if session.conversation.model not in ids:
			session.setModel(chattools.SETTINGS)
		row.Add(self.model, proportion=1, flag=wx.LEFT, border=8)
		# Translators: Label of the choice of how much the model thinks, in the VisionClaw chat.
		row.Add(wx.StaticText(self, label=_("&Reasoning:")), flag=wx.ALIGN_CENTER_VERTICAL | wx.LEFT, border=16)
		from .clawui import reasoningLabels
		self.reasoning = wx.Choice(self, choices=reasoningLabels())
		self.reasoning.SetSelection(policy.REASONING_CHOICES.index(reasoning) if reasoning in policy.REASONING_CHOICES else 0)
		row.Add(self.reasoning, flag=wx.LEFT, border=8)
		main.Add(row, flag=wx.LEFT | wx.RIGHT | wx.BOTTOM | wx.EXPAND, border=10)
		# One switch for a private chat (Group 8b, idea 19, claw/chatprivate.py).
		# Translators: Check box of the VisionClaw chat: the chat is not offered to be saved, and nothing of it is kept.
		self.privateBox = wx.CheckBox(self, label=_("Pr&ivate chat (nothing of it is kept)"))
		self.privateBox.SetValue(session.private)
		main.Add(self.privateBox, flag=wx.LEFT | wx.RIGHT | wx.BOTTOM, border=10)
		# How fast the model wrote and read for the last answer (speedui.py): filled in once it is complete.
		self.speedBox = speedui.SpeedBox(self, main, session.record, size=(620, 100))
		buttons = wx.BoxSizer(wx.HORIZONTAL)
		self.sendBtn = wx.Button(self, label=_("&Send"))
		self.voiceBtn = None
		if voice is not None:
			# Translators: Button of the VisionClaw chat that listens to a message the user speaks.
			self._speakLabel = _("Speak (&V)")
			self.voiceBtn = wx.Button(self, label=self._speakLabel)
		# Translators: Buttons of the VisionClaw chat.
		self.stopBtn = wx.Button(self, label=_("Sto&p"))
		self.newBtn = wx.Button(self, label=_("&New chat"))
		self.savedBtn = wx.Button(self, label=_("Save&d chats"))
		# Translators: Button of the VisionClaw chat that opens the window of projects (Group 8c, idea 20).
		self.projectsBtn = wx.Button(self, label=_("Pro&jects"))
		self.saveBtn = wx.Button(self, label=_("S&ave"))
		# Translators: Button of the VisionClaw chat that saves the whole chat as a Word document, a Writer document or a web page.
		self.exportBtn = wx.Button(self, label=_("E&xport chat"))
		self.pageBtn = wx.Button(self, label=_("Read answer as a pa&ge"))
		self.closeBtn = wx.Button(self, wx.ID_CLOSE, label=_("C&lose"))
		for button in (self.sendBtn, self.voiceBtn, self.stopBtn, self.newBtn, self.savedBtn, self.projectsBtn, self.saveBtn, self.exportBtn,
				self.pageBtn, self.closeBtn):
			if button is not None:
				buttons.Add(button, flag=wx.RIGHT, border=6)
		main.Add(buttons, flag=wx.ALL, border=10)
		self.SetSizerAndFit(main)
		self.CentreOnScreen()
		self.sendBtn.Bind(wx.EVT_BUTTON, lambda e: self.send())
		self.attachBtn.Bind(wx.EVT_BUTTON, lambda e: self.attachFiles())
		if self.voiceBtn is not None:
			self.voiceBtn.Bind(wx.EVT_BUTTON, lambda e: self.speak())
		self.stopBtn.Bind(wx.EVT_BUTTON, lambda e: self.stop())
		self.newBtn.Bind(wx.EVT_BUTTON, lambda e: self.newChat())
		self.savedBtn.Bind(wx.EVT_BUTTON, lambda e: self.showSaved())
		self.projectsBtn.Bind(wx.EVT_BUTTON, lambda e: self.showProjects())
		self.privateBox.Bind(wx.EVT_CHECKBOX, lambda e: self.setPrivate(self.privateBox.GetValue()))
		self.saveBtn.Bind(wx.EVT_BUTTON, lambda e: self.save())
		self.exportBtn.Bind(wx.EVT_BUTTON, lambda e: self.export())
		self.pageBtn.Bind(wx.EVT_BUTTON, lambda e: self.readAsPage())
		self.closeBtn.Bind(wx.EVT_BUTTON, lambda e: self.close())
		self.model.Bind(wx.EVT_CHOICE, lambda e: self._modelChanged())
		self.Bind(wx.EVT_CLOSE, self._onClose)
		self.Bind(wx.EVT_CHAR_HOOK, self._onKey)
		if not session.conversation.empty() or session.project is not None:
			self._show()
		self._showFiles()
		self.SetTitle(self._title())
		self.message.SetFocus()

	# --- Keys ---

	def _onKey(self, event):
		key = event.GetKeyCode()
		control, shift, alt = event.ControlDown(), event.ShiftDown(), event.AltDown()
		plain = not (control or shift or alt)
		if key == wx.WXK_ESCAPE and plain:
			if not self.stop(quiet=True):
				self.close()
			return
		if key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and plain and self.FindFocus() is self.message:
			self.send()
			return
		if key in (wx.WXK_DELETE, wx.WXK_NUMPAD_DELETE) and plain and self.FindFocus() is self.filesList:
			self.takeAwaySelected()
			return
		if control and not shift and not alt and key == ord("V") and self.FindFocus() is self.message:
			if self.pasteFiles():
				return
			event.Skip()
			return
		if control and not shift and not alt:
			action = {
				ord("O"): self.attachFiles, ord("N"): self.newChat, ord("S"): self.save,
				ord("L"): self.showSaved, ord("B"): self.readAsPage, ord("R"): self.sayLast}.get(key)
			if action is not None:
				action()
				return
		if control and shift and not alt and key == ord("C"):
			self.copyLast()
			return
		if alt and not control and not shift and key in (wx.WXK_UP, wx.WXK_DOWN) and not isinstance(self.FindFocus(), wx.Choice):
			# Not in a list: there Alt+Down opens it.
			self.move(-1 if key == wx.WXK_UP else 1)
			return
		event.Skip()

	# --- Sending, and the answer coming ---

	@_quietly
	def send(self):
		text = self.message.GetValue().strip()
		if not text:
			return
		kind, detail = chatModule.wish(text)
		if kind != chatModule.TALK:
			self.message.Clear()
			self._command(kind, detail)
			return
		project = self._projectWish(text)
		if project is not None:
			# A project made, opened, changed or asked about (Group 8c, idea 20): only the user's own message does it.
			self.message.Clear()
			self._project(project)
			return
		sought = meaning.wish(text)
		if sought is not None and self.session.finder is not None:
			# Search by meaning got, deleted or asked about (Group 8c, idea 21).
			self.message.Clear()
			self._meaning(sought)
			return
		number = websearch.openWish(text)
		if number is not None:
			self.message.Clear()
			self.openSource(number)
			return
		found = chatdocs.wish(text, self.session.files, self.session._reading())
		if found is not None and found.kind == chatdocs.ATTACH:
			if self.session.busy():
				self._say(chattools.busyChat())
				return
			self.message.Clear()
			if found.what:
				self.attachNamed(found.what, text)
			else:
				self.attachFiles()
			return
		if found is not None and found.kind == chatdocs.WHERE:
			self.message.Clear()
			self.showWhere()
			return
		if self._start(text):
			self.message.Clear()

	def export(self):
		"""The Export button: the same as typing "export this chat" (claw/chatexport.py). What is typed in the Message box
		stays there."""
		self._start(chatexport.WORDS)

	def _start(self, text):
		"""Send a message to the session; False where it was refused, which is said."""
		reasoning = policy.REASONING_CHOICES[max(0, self.reasoning.GetSelection())]
		refused = self.session.send(text, reasoning, self._piece, self._done)
		if refused:
			self._say(refused)
			return False
		self._at = None
		self.speedBox.watch(self.session.record)
		self._show()
		return True

	def _piece(self, delta):
		"""Worker thread: a piece of the answer, as the model wrote it, added to the Conversation box."""
		wx.CallAfter(self._append, delta)

	def _append(self, delta):
		"""What the model has written so far is added to the end of the box; the reading position stays where it is. What
		is shown is compared with the conversation, so that a piece is never shown twice or lost."""
		if not self or self._closing:
			return
		with debuglog.quiet():
			full = chatModule.conversationText(self.session.conversation)
			now = self.conversation.GetValue()
			if not full.startswith(now):
				self._show()
				return
			if len(full) > len(now):
				at = self.conversation.GetInsertionPoint()
				self.conversation.AppendText(full[len(now):])
				self.conversation.SetInsertionPoint(at)

	def _done(self, turn):
		"""Worker thread: the answer is complete, stopped or failed."""
		wx.CallAfter(self._answered, turn)

	def _answered(self, turn):
		if not self or self._closing:
			return
		with debuglog.quiet():
			self._show()
			self._showFiles()
			self.speedBox.check()
			if turn.state == chatModule.DONE and not self.IsActive():
				# Translators: Said when the VisionClaw chat answered while the user was in another window.
				self._say(_("VisionClaw answered in the chat. NVDA+Alt+Q goes back to it."))

	def _show(self):
		"""The whole conversation in the box, with the reading position kept where it was."""
		at = self.conversation.GetInsertionPoint()
		text = chatModule.conversationText(self.session.conversation) or "\n\n".join(
			part for part in (self.session.projectSaid, helpText()) if part)
		self.conversation.SetValue(text)
		self.conversation.SetInsertionPoint(min(at, self.conversation.GetLastPosition()))

	def stop(self, quiet=False):
		"""Stop the answer being written. Returns whether one was."""
		if self.session.stop():
			# Translators: Said when the user stops an answer in the VisionClaw chat.
			self._say(_("Stopping."))
			return True
		if not quiet:
			# Translators: Said when Stop is pressed in the VisionClaw chat and no answer is being written.
			self._say(_("No answer is being written."))
		return False

	# --- Search by meaning: its model downloaded, deleted, asked about (Group 8c, idea 21) ---

	@_quietly
	def _meaning(self, kind):
		finder = self.session.finder
		store = finder.store
		if finder.downloading():
			if kind == meaning.REMOVE:
				finder.stopDownload()
			else:
				self._say(meaning.DOWNLOADING)
			return
		if kind == meaning.INFO or kind == meaning.GET and finder.ready():
			self._say(meaning.infoText(finder.ready(), store.bytesOnDisk(meaning.MODEL)))
			return
		# Translators: Title of the questions about the model for search by meaning in the VisionClaw chat.
		title = _("Search by meaning")
		if kind == meaning.GET:
			if not self._projectAsk(self, meaning.question(store.missingBytes(meaning.MODEL)), title):
				self._say(meaning.NO)
				return
			# Translators: Said when a download was started from the VisionClaw chat. The chat goes on meanwhile.
			self._say(_("Downloading. You can go on in the chat; type \"delete search by meaning\" to stop it."))

			def percent(number):
				# Translators: Said while the model for search by meaning is downloaded. {percent} is how far it is.
				wx.CallAfter(self._say, _("Search by meaning: {percent} percent").format(percent=number))
			self._background(lambda: finder.download(percent), self._meaningHere)
			return
		if not store.stored():
			self._say(meaning.NOTHING)
			return
		if not self._projectAsk(self, meaning.removeQuestion(store.bytesOnDisk(meaning.MODEL)), title):
			# Translators: Said when the user does not want the model for search by meaning deleted.
			self._say(_("All right, it stays."))
			return
		try:
			store.remove(meaning.MODEL)
		except OSError as e:
			# Translators: Said when the model for search by meaning could not be deleted. {error} is why.
			self._say(_("It could not be deleted: {error}").format(error=e))
			return
		self._say(meaning.NOT_GONE if store.stored() else meaning.DELETED)

	def _meaningHere(self, said):
		"""Main thread: the download ended."""
		self._say(str(said))
		self.session.meaningSoon()

	# --- Attaching files ---

	def _showFiles(self):
		"""The list of attached files, the selection kept where it can be."""
		files = self.session.files
		at = self.filesList.GetSelection()
		self.filesList.Set([fileItem(item) for item in files] or [noFilesItem()])
		if files:
			self.filesList.SetSelection(min(max(at, 0), len(files) - 1))
		else:
			self.filesList.SetSelection(0)

	@_quietly
	def attachFiles(self):
		"""The Attach files button and Control+O: Windows' own window for choosing files, then they are attached."""
		if self.session.busy():
			self._say(chattools.busyChat())
			return
		paths = self._chooseFiles(self)
		if paths:
			self.attach(paths)
		self.message.SetFocus()

	@_quietly
	def attach(self, paths, message="", quietSame=False):
		"""Attach files; each is said in one sentence when it has been read."""
		refused = self.session.attach(paths, self._attached, message=message, quietSame=quietSame)
		if refused:
			self._say(refused)
			return
		if self.session.busy():
			# Translators: Said while files are read to be attached to the VisionClaw chat.
			self._say(_("Reading the file.") if len(paths) == 1 else _("Reading the files."))
		self._show()

	def _attached(self, turn):
		"""Worker thread: the files were read and attached, or why not was said."""
		wx.CallAfter(self._afterAttach)

	def _afterAttach(self):
		if not self or self._closing:
			return
		with debuglog.quiet():
			self._show()
			self._showFiles()
		then, self._thenSend = getattr(self, "_thenSend", ""), ""
		if then:
			self._sendWhenFree(then)

	def _sendWhenFree(self, text, tries=40):
		"""Send a message once the files that came with it are read: the worker that read them may still be ending."""
		if not self or self._closing:
			return
		if self.session.busy() and tries > 0:
			wx.CallLater(250, self._sendWhenFree, text, tries - 1)
			return
		self.message.SetValue(text)
		self.send()

	@_quietly
	def attachAndSend(self, paths, message):
		"""Files that came with a request from the Ask window which the chat is to answer (claw/attached.py): they are attached, each said in one sentence, and the
		request is sent once they are read. Where they cannot be attached now, why is said and the request waits in the Message box, unsent."""
		self._thenSend = str(message or "").strip()
		refused = self.session.attach(paths, self._attached, quietSame=True)
		if refused:
			self._thenSend = ""
			self.message.SetValue(str(message or ""))
			self._say(refused)
			return
		if not self.session.busy():
			# Every file was attached already: nothing is read, so nothing calls back.
			self._afterAttach()
			return
		# Translators: Said while files are read to be attached to the VisionClaw chat.
		self._say(_("Reading the file.") if len(paths) == 1 else _("Reading the files."))
		self._show()

	@_quietly
	def carry(self, carried):
		"""Go on here with what the description window or the Ask window showed (Group 8b, idea 15): its turns at the end of
		the conversation, the reading position at where they begin, the picture attached, and what was typed there in the
		Message box, sent only by the user. Returns whether it went on."""
		before = chatModule.conversationText(self.session.conversation)
		refused = self.session.carry(carried, self._attached)
		if refused:
			self._say(refused)
			return False
		if carried.typed:
			typed = self.message.GetValue().strip()
			self.message.SetValue(f"{typed} {carried.typed}" if typed else carried.typed)
			self.message.SetInsertionPointEnd()
		if not self.session.conversation.empty():
			# Where the new part begins, as the box itself counts its places.
			self.conversation.SetValue(before + "\n\n" if before else "")
			start = self.conversation.GetLastPosition()
			self._show()
			self.conversation.SetInsertionPoint(start)
		self.message.SetFocus()
		return True

	@_quietly
	def pasteFiles(self):
		"""Control+V in the Message box: files copied in File Explorer are attached; a picture copied from a program is
		attached as it is, kept in memory only; anything else is pasted as usual (returns False)."""
		paths = self._clipFiles()
		if paths:
			self.attach(paths)
			return True
		picture = self._clipPicture()
		if picture is not None and picture is not False:
			refused = self.session.attachImage(picture, self._attached)
			if refused:
				self._say(refused)
				return True
			# Translators: Said while a picture copied to the clipboard is attached to the VisionClaw chat.
			self._say(_("Reading the picture."))
			self._show()
			return True
		return False

	@_quietly
	def attachNamed(self, words, message=""):
		"""A file named in a message ("attach my budget spreadsheet"): looked for in the user's own folders on a worker
		thread; one found is attached, several are offered to choose from, none is said."""
		# Translators: Said while the VisionClaw chat looks for a file named in a message. {words} are the user's words.
		self._say(_("Looking for {words}.").format(words=words))
		self._background(lambda: self._findFiles(words), lambda found: self._foundNamed(words, message, found))

	def _foundNamed(self, words, message, found):
		if not self or self._closing:
			return
		with debuglog.quiet():
			if isinstance(found, Exception) or not found:
				# Translators: Said when no document fits the words in the user's own folders. {words} are the user's words.
				self._say(_(
					"No document with {words} in its name was found in your Desktop, Documents, Downloads, Pictures, Music "
					"and Videos folders. Press Control+O to choose it yourself.").format(words=words))
				return
			if len(found) == 1:
				self.attach([found[0][3]], message=message)
				return
			# Translators: One of the documents found by words, in the list to choose from: {name}, the folder it is in,
			# and when it was changed.
			labels = [_("{name}, in {folder}, changed {changed}").format(name=name, folder=folder, changed=changed)
				for name, folder, changed, _path in found]
			# Translators: The question when several documents fit the words of a message. {count}: how many.
			at = self._chooseOne(self, _("{count} documents fit. Which one should be attached?").format(count=len(found)),
				labels)
			if at is not None and 0 <= at < len(found):
				self.attach([found[at][3]], message=message)

	@_quietly
	def takeAwaySelected(self):
		"""Delete in the list of attached files: the selected file is taken away from the chat; nothing on the computer is
		changed."""
		files = self.session.files
		at = self.filesList.GetSelection()
		if not files or not (0 <= at < len(files)):
			self._say(noFilesItem())
			return
		if self.session.busy():
			self._say(chattools.busyChat())
			return
		self._say(self.session.detach([files[at]]))
		self._showFiles()

	@_quietly
	def showWhere(self):
		"""Where the last answer came from: said, and its words shown as a page."""
		said, markdown = self.session.whereAnswer()
		self._say(said)
		if markdown:
			# Translators: Title of the page that shows where in the attached files the last answer came from.
			self._openPage(mdpage.page(markdown), _("VisionClaw chat: where the answer came from"))

	@_quietly
	def openSource(self, number):
		"""A page the last search read, opened again in the user's browser ("open source 2"); said first."""
		said, url = self.session.openSource(number)
		self._say(said)
		if url:
			try:
				self._openAddress(url)
			except Exception:
				# Translators: Said when a page a search of the VisionClaw chat read could not be opened again.
				self._say(_("The page could not be opened."))

	# --- Commands in words, and the buttons ---

	def _command(self, kind, detail):
		if kind == chatModule.NEW_CHAT:
			self.newChat()
		elif kind == chatModule.SAVE:
			self.save()
		elif kind == chatModule.READ_LAST:
			self.sayLast()
		elif kind == chatModule.STOP:
			self.stop()
		elif kind == chatModule.SAVED_LIST:
			self.showSaved()
		elif kind == chatModule.OPEN_SAVED:
			self.openNamed(detail)
		elif kind == chatModule.SPEED:
			self._say(speedWords.lastText(getattr(self.session.plugin, "speedsKept", None)))
		elif kind == chatModule.PRIVATE:
			self._private(detail)

	# --- A private chat (Group 8b, idea 19) ---

	@_quietly
	def _private(self, asked):
		"""What the user's own words ask of a private chat (chatprivate.wish)."""
		if asked == chatprivate.ASK:
			self._say(chatprivate.onText(self.session.conversation.path is not None, already=True) if self.session.private
				else chatprivate.NOT_PRIVATE)
		elif asked == chatprivate.NEW:
			if self.session.private or not self.session.conversation.empty():
				if not self.newChat(quiet=True):
					return
			gone = self.session.private
			self.setPrivate(True, said=chatprivate.GONE_NEW if gone else f"{chatprivate.NEW_TEXT} {chatprivate.WHAT}")
		else:
			self.setPrivate(asked == chatprivate.ON)

	@_quietly
	def setPrivate(self, on, said=None):
		"""The switch, by the check box or in words; what it means is said. said: said in its place."""
		text = self.session.setPrivate(on)
		if self.privateBox.GetValue() != self.session.private:
			self.privateBox.SetValue(self.session.private)
		self.SetTitle(self._title())
		self._say(said or text)

	def _mayLeave(self):
		"""Whether the chat may be left: a private chat, nothing unsaved, or the user said yes or no to saving it. Cancel
		stays."""
		conversation = self.session.conversation
		if self.session.private or conversation.empty() or conversation.saved:
			return True
		answer = self._askSave(self)
		if answer == "cancel":
			return False
		if answer == "yes":
			return self.save()
		return True

	@_quietly
	def newChat(self, quiet=False):
		"""A new chat; whether it was begun. quiet: something else says so."""
		if self.session.busy():
			self.session.stop()
		if not self._mayLeave():
			return False
		stood = self.session.newChat()
		self._at = None
		self._show()
		self._showFiles()
		self._sameProject()
		self.message.SetFocus()
		if not quiet:
			# Translators: Said when a new chat is begun in the VisionClaw chat.
			self._say(_("New chat.") if not self.session.private else chatprivate.goneText(stood))
		return True

	def _sameProject(self):
		"""Another chat of the open project: its files are attached again; only what could not be read is said."""
		if self.session.projectNow() is not None and self.session.project.files:
			self.session.attachProject(self._projectDone, quiet=True)

	@_quietly
	def save(self):
		"""Save the chat at the user's word. Returns whether it was saved."""
		conversation = self.session.conversation
		if conversation.empty():
			# Translators: Said when Save is pressed in the VisionClaw chat with nothing said yet.
			self._say(_("There is nothing to save yet."))
			return False
		if self.session.private and not self._askKeep(self):
			self._say(chatprivate.NOT_KEPT)
			return False
		try:
			path = self.session.save()
		except (OSError, ValueError) as e:
			# Translators: Said when a chat could not be saved. {error} is the reason.
			self._say(_("The chat could not be saved: {error}").format(error=e))
			return False
		if self.session.project is not None:
			# Translators: Said when a chat of a project was saved. {title} is its title, {project} the project.
			self._say(_("Saved as {title}, in the project {project}.").format(title=conversation.title, project=self.session.project.name))
			return True
		# Translators: Said when the VisionClaw chat was saved. {title} is its title, {name} its file's name.
		self._say(_("Saved as {title}, in the file {name} of VisionClaw's chats folder.").format(
			title=conversation.title, name=os.path.basename(path)))
		return True

	def _lastTurn(self):
		turn = self.session.conversation.lastAnswer()
		if turn is None:
			# Translators: Said when the last answer is asked for in the VisionClaw chat and there is none yet.
			self._say(_("There is no answer yet."))
		return turn

	@_quietly
	def sayLast(self):
		turn = self._lastTurn()
		if turn is not None:
			self._say(chatModule.spokenText(turn.shown()))

	@_quietly
	def readAsPage(self):
		turn = self._lastTurn()
		if turn is not None:
			# Translators: Title of the page that shows the VisionClaw chat's last answer in browse mode.
			self._openPage(mdpage.page(turn.shown()), _("VisionClaw chat: the last answer"))

	@_quietly
	def copyLast(self):
		turn = self._lastTurn()
		if turn is not None:
			self._copy(turn.shown())

	@_quietly
	def move(self, step):
		"""Alt+Up and Alt+Down: the previous or next message, said."""
		turns = [turn for turn in self.session.conversation.turns if turn.shown().strip()]
		if not turns:
			# Translators: Said when Alt+Up or Alt+Down is pressed in the VisionClaw chat before anything was said.
			self._say(_("Nothing said yet."))
			return
		if self._at is None:
			self._at = len(turns) if step < 0 else -1
		self._at = max(0, min(len(turns) - 1, self._at + step))
		self._say(chatModule.said(turns[self._at]))

	def _modelChanged(self):
		ident = self.choices[max(0, self.model.GetSelection())][0]
		self.session.setModel(ident)
		if self._onModel is not None:
			self._onModel(ident)

	# --- Saved chats ---

	def showSaved(self, only=None):
		if self._savedDialog:
			self._savedDialog.Raise()
			return
		self._savedDialog = SavedChatsDialog(
			self, self.session.store, self.openSaved, message=self._say, recycle=self._recycle, only=only,
			onClosed=lambda: setattr(self, "_savedDialog", None), onRenamed=self._renamed, onDeleted=self._deleted)
		self._savedDialog.Show()

	def _same(self, path):
		mine = self.session.conversation.path
		return bool(mine and path) and os.path.normcase(os.path.abspath(mine)) == os.path.normcase(os.path.abspath(path))

	def _renamed(self, old, new, title):
		"""The chat open here was renamed in the window of saved chats: it is saved under its new name from now on."""
		if self._same(old):
			self.session.conversation.path = new
			self.session.conversation.title = title

	def _deleted(self, path):
		"""The chat open here was deleted: it is no longer saved, and closing asks again."""
		if self._same(path):
			self.session.conversation.path = None
			self.session.conversation.saved = self.session.conversation.empty()

	@_quietly
	def openSaved(self, path):
		"""Open a saved chat in this window, after the question about the chat in it. Returns whether it was opened."""
		if self.session.busy():
			self.session.stop()
		if not self._mayLeave():
			return False
		try:
			conversation = self.session.open(path)
		except OSError as e:
			# Translators: Said when a saved chat could not be opened. {error} is the reason.
			self._say(_("The chat could not be opened: {error}").format(error=e))
			return False
		self._at = None
		self._show()
		self._showFiles()
		self._sameProject()
		self.message.SetFocus()
		# Translators: Said when a saved chat was opened in the VisionClaw chat. {title} is its title, {count} how many
		# messages it holds.
		self._say(_("Opened the chat {title}, {count} messages. You can go on with it.").format(
			title=conversation.title, count=len(conversation.turns))
			+ (f" {chatprivate.OPENED}" if self.session.private else ""))
		return True

	@_quietly
	def openNamed(self, words):
		"""A saved chat named in words ("open my chat about the garden"): opened where one fits best, else the saved chats
		are shown."""
		found = self.session.store.find(words)
		if len(found) == 1:
			self.openSaved(found[0].path)
			return
		if not found:
			# Translators: Said when no saved chat fits the words. {words} are the user's words.
			self._say(_("No saved chat is about {words}.").format(words=words))
			return
		# Translators: Said when several saved chats fit the words. {titles} are their titles.
		self._say(_("These saved chats fit: {titles}. Choose one in the window of saved chats.").format(
			titles="; ".join(item.title for item in found)))
		self.showSaved(only=[item.path for item in found])

	# --- Asking by voice ---

	def speak(self):
		"""The Speak button and NVDA+Alt+V in the chat: what is heard is put into the Message box and read out; only Enter
		sends it."""
		voice = self._voice
		if voice is None:
			return
		if voice.downloading():
			voice.stopDownload()
			return
		if voice.listening():
			voice.stop()
			return
		if not voice.ready():
			voice.offer(self, then=lambda: self.speak() if self else None)
			return
		if self.voiceBtn is not None and not self.voiceBtn.HasFocus():
			# Translators: The Speak button of the VisionClaw chat while it listens.
			self.voiceBtn.SetLabel(_("Stop listening (&V)"))
		voice.start(self._voiceState, self._voiceDone, self._names, quiet=True)

	def _voiceState(self, state):
		if self and self.voiceBtn is not None and state == "thinking":
			# Translators: The Speak button of the VisionClaw chat while the spoken words are worked out.
			self.voiceBtn.SetLabel(_("Working out what you said"))

	def _voiceDone(self, text, problem):
		if not self:
			return
		if self.voiceBtn is not None:
			self.voiceBtn.SetLabel(self._speakLabel)
		if text:
			before = self.message.GetValue().strip()
			self.message.SetValue(f"{before} {text}" if before else text)
			self.message.SetInsertionPointEnd()
			self.message.SetFocus()
			from .claw import voice as voiceWords
			self._say(voiceWords.saidText(text))
		elif problem:
			self._say(problem)

	# --- Closing ---

	def _onClose(self, event):
		if not self.close() and event.CanVeto():
			event.Veto()

	@_quietly
	def close(self):
		"""Close the window, after the question about saving. Returns whether it closed."""
		if self._closing:
			return True
		if self.session.busy():
			self.session.stop()
		if not self._mayLeave():
			return False
		self._closing = True
		if self.session.private:
			# Said once the window is gone and NVDA has said where the user is again.
			wx.CallLater(CLOSED_MS, self._say, chatprivate.closedText(self.session.leavePrivate()))
		if getattr(self.session.browser, "dialog", None) is self:
			# A search after the window is gone has no chat to bring back: the session asks for a new window.
			self.session.browser = None
			self.session.comeBack = None
		self.speedBox.stop()
		if self._voice is not None:
			try:
				self._voice.stop()
			except Exception:
				pass
		if self._savedDialog:
			self._savedDialog.Destroy()
		if self._projectsDialog:
			self._projectsDialog.Destroy()
			self._projectsDialog = None
		if self._onClosed is not None:
			self._onClosed()
		self.Destroy()
		return True


def _copyToClip(text):
	import api
	api.copyToClip(text, notify=True)


class SavedChatsDialog(wx.Dialog):
	"""The saved chats: open one, rename it, delete it (asked first; to the Recycle Bin where Windows can). store:
	chatstore.Store. onOpen(path) opens one in the chat and returns whether it did. only: the paths to show, or None for
	every saved chat."""

	def __init__(self, parent, store, onOpen, message=None, recycle=None, only=None, onClosed=None, ask=None, askText=None,
			onRenamed=None, onDeleted=None):
		# Translators: Title of the window of saved chats of the VisionClaw chat.
		super().__init__(parent, title=_("VisionClaw: saved chats"))
		self.store = store
		self._onOpen = onOpen
		self._say = message or _message
		self._recycle = recycle
		self._only = set(only) if only else None
		self._onClosed = onClosed
		self._onRenamed, self._onDeleted = onRenamed, onDeleted
		self._ask = ask or _yesNo
		self._askText = askText or _textEntry
		self.items = []
		main = wx.BoxSizer(wx.VERTICAL)
		# Translators: Label of the list of saved chats.
		main.Add(wx.StaticText(self, label=_("&Saved chats, the newest first:")), flag=wx.LEFT | wx.RIGHT | wx.TOP, border=10)
		self.list = wx.ListBox(self, size=(560, 220))
		main.Add(self.list, proportion=1, flag=wx.ALL | wx.EXPAND, border=10)
		buttons = wx.BoxSizer(wx.HORIZONTAL)
		# Translators: Buttons of the window of saved chats.
		self.openBtn = wx.Button(self, label=_("&Open"))
		self.renameBtn = wx.Button(self, label=_("&Rename..."))
		self.deleteBtn = wx.Button(self, label=_("&Delete..."))
		closeBtn = wx.Button(self, wx.ID_CLOSE, label=_("C&lose"))
		for button in (self.openBtn, self.renameBtn, self.deleteBtn, closeBtn):
			buttons.Add(button, flag=wx.RIGHT, border=8)
		main.Add(buttons, flag=wx.ALL, border=10)
		self.SetSizerAndFit(main)
		self.SetEscapeId(wx.ID_CLOSE)
		self.CentreOnScreen()
		self.openBtn.Bind(wx.EVT_BUTTON, lambda e: self.open())
		self.list.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: self.open())
		self.renameBtn.Bind(wx.EVT_BUTTON, lambda e: self.rename())
		self.deleteBtn.Bind(wx.EVT_BUTTON, lambda e: self.delete())
		closeBtn.Bind(wx.EVT_BUTTON, lambda e: self.close())
		self.Bind(wx.EVT_CLOSE, lambda e: self.close())
		self.Bind(wx.EVT_CHAR_HOOK, self._onKey)
		self.refresh()
		self.list.SetFocus()

	def _onKey(self, event):
		if event.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and self.FindFocus() is self.list:
			self.open()
			return
		if event.GetKeyCode() == wx.WXK_DELETE and self.FindFocus() is self.list:
			self.delete()
			return
		event.Skip()

	def refresh(self, select=0):
		with debuglog.quiet():
			self.items = [item for item in self.store.list() if self._only is None or item.path in self._only]
		self.list.Set([item.label() for item in self.items] or [_("No chat has been saved yet.")])
		self.list.SetSelection(min(select, len(self.items) - 1) if self.items else 0)
		for button in (self.openBtn, self.renameBtn, self.deleteBtn):
			button.Enable(bool(self.items))

	def _chosen(self):
		at = self.list.GetSelection()
		return self.items[at] if self.items and 0 <= at < len(self.items) else None

	@_quietly
	def open(self):
		item = self._chosen()
		if item is not None and self._onOpen(item.path):
			self.close()

	@_quietly
	def rename(self):
		item = self._chosen()
		if item is None:
			return
		# Translators: The question for a saved chat's new title.
		title = self._askText(self, _("A new title for the chat:"), item.title)
		if not title or title == item.title:
			return
		try:
			target = self.store.rename(item.path, title)
		except (OSError, ValueError) as e:
			# Translators: Said when a saved chat could not be renamed. {error} is the reason.
			self._say(_("The chat could not be renamed: {error}").format(error=e))
			return
		if self._onRenamed is not None:
			self._onRenamed(item.path, target, title)
		if self._only is not None:
			self._only = None
		self.refresh()
		# Translators: Said when a saved chat was renamed. {title} is its new title.
		self._say(_("Renamed to {title}.").format(title=title))

	@_quietly
	def delete(self):
		item = self._chosen()
		if item is None:
			return
		# Translators: The question before a saved chat is deleted. {title} is its title.
		question = _("Delete the saved chat {title}? It goes to the Recycle Bin, from where it can be brought back.").format(
			title=item.title)
		if not self._ask(self, question, _("Delete a saved chat")):
			return
		try:
			if self._recycle is not None:
				self._recycle(item.path)
			else:
				from . import computertools
				computertools.recycle(item.path)
		except OSError as e:
			# Translators: Said when a saved chat could not be deleted. {error} is the reason.
			self._say(_("The chat could not be deleted: {error}").format(error=e))
			return
		if self._onDeleted is not None:
			self._onDeleted(item.path)
		at = self.list.GetSelection()
		self.refresh(select=at)
		# Translators: Said when a saved chat was moved to the Recycle Bin.
		self._say(_("Deleted. It is in the Recycle Bin."))

	def close(self):
		if self._onClosed is not None:
			self._onClosed()
			self._onClosed = None
		self.Destroy()


def _yesNo(parent, question, title):
	import gui
	return gui.messageBox(question, title, wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, parent) == wx.YES


def _projectText(parent, question, value, lines):
	"""A name or a project's instructions typed by the user, or None where the window was cancelled. lines: a box of several
	lines."""
	style = wx.OK | wx.CANCEL | (wx.TE_MULTILINE if lines else 0)
	# Translators: Title of the windows that ask for a project's name or its instructions.
	dialog = wx.TextEntryDialog(parent, question, _("VisionClaw project"), value, style=style)
	if host.LINUX and lines:
		from .onlinux import labels
		labels.watch(dialog, question)
	try:
		return dialog.GetValue().strip() if dialog.ShowModal() == wx.ID_OK else None
	finally:
		dialog.Destroy()


def _chooseFolder(parent):
	"""A folder chosen in Windows' own window, or ""."""
	start = _documents()
	# Translators: Title of the window that chooses a folder for a project of the VisionClaw chat.
	dialog = wx.DirDialog(parent, _("Choose a folder for the project"), start if os.path.isdir(start) else "", wx.DD_DIR_MUST_EXIST)
	try:
		return dialog.GetPath() if dialog.ShowModal() == wx.ID_OK else ""
	finally:
		dialog.Destroy()


def _textEntry(parent, question, value):
	dialog = wx.TextEntryDialog(parent, question, _("VisionClaw chat"), value)
	try:
		return dialog.GetValue().strip() if dialog.ShowModal() == wx.ID_OK else ""
	finally:
		dialog.Destroy()
