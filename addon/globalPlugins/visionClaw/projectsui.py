# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - projects in the chat's window (Group 8c, idea 20 of docs/PLAN-chatbot.md): Desk, a mixin of chatui.ChatDialog,
# which carries out what the user's own message asks of projects (claw/chatprojects.wish), with every question before it; and
# the Projects window (Alt+J), where all of it is done with buttons as well. The session's side is chatproject.py's.

import functools
import os

import addonHandler
import wx

from .chatproject import keyOf
from .claw import chatprojects, chatstore, debuglog

addonHandler.initTranslation()


def _quietly(method):
	@functools.wraps(method)
	def run(*args, **kwargs):
		with debuglog.quiet():
			return method(*args, **kwargs)
	return run


class Desk:
	"""What the chat window does with projects: a mixin of chatui.ChatDialog, which gives: session, _say, _background,
	_chooseOne, _mayLeave, _show, _showFiles, message, _projectAsk(parent, question, title), _projectText(parent, question,
	value, lines), _recycle."""

	_projectsDialog = None

	def _title(self):
		project = self.session.project
		# Translators: The title of the VisionClaw chat's window.
		title = _("VisionClaw chat")
		if project is not None:
			# Translators: The title of the VisionClaw chat's window while a project is open. {name} is the project.
			title = _("VisionClaw chat, project {name}").format(name=project.name)
		if self.session.private:
			# Translators: Added to the title of the VisionClaw chat's window while the chat is private.
			title += _(", private")
		return title

	def _projectWish(self, text):
		return chatprojects.wish(text, self.session.projectNames(), getattr(self.session.project, "name", ""))

	def _failed(self, error):
		# Translators: Said when a project of the VisionClaw chat could not be changed. {error} is the reason.
		self._say(str(error) if isinstance(error, ValueError) else _("The project could not be changed: {error}").format(error=error))

	def _target(self, name):
		"""The project a command is about: the one named, else the open one; None where there is none, which is said."""
		if not name:
			project = self.session.projectNow()
			if project is None:
				self._say(chatprojects.NONE_OPEN if self.session.projectNames() else chatprojects.NO_PROJECTS)
			return project
		project = self.session.projectStore().named(name)
		if project is None:
			self._say(chatprojects.noSuch(name, self.session.projectNames()))
		return project

	@_quietly
	def _project(self, found):
		"""What the user's own message asks of projects (chatprojects.wish)."""
		kind = found.kind
		if self.session.busy() and kind not in (chatprojects.LIST, chatprojects.WHICH, chatprojects.ABOUT):
			from . import chattools
			self._say(chattools.busyChat())
			return
		if kind == chatprojects.ABOUT:
			self._say(chatprojects.WHAT)
		elif kind == chatprojects.LIST:
			self._say(chatprojects.listText(self.session.projectStore().list(), self.session.project))
		elif kind == chatprojects.WHICH:
			self._say(chatprojects.whichText(self.session.projectNow()))
		elif kind == chatprojects.NEW:
			self.newProject(found.name)
		elif kind == chatprojects.OPEN and not found.name:
			self.showProjects()
		elif kind == chatprojects.CLOSE:
			self.closeProject(found.name)
		else:
			project = self._target(found.name)
			if project is None:
				return
			if kind == chatprojects.OPEN:
				self.openProject(project)
			elif kind == chatprojects.ADD_INSTRUCTIONS:
				self.instruct(project, found.what, added=True)
			elif kind in (chatprojects.SET_INSTRUCTIONS, chatprojects.CLEAR_INSTRUCTIONS):
				self.instruct(project, found.what, added=False)
			elif kind == chatprojects.READ_INSTRUCTIONS:
				self._say(chatprojects.instructionsText(project))
			elif kind == chatprojects.FILES:
				self._say(chatprojects.filesText(project))
			elif kind == chatprojects.CHATS_OF:
				self._say(chatprojects.chatsText(project, chatstore.Store(project.chats).list()))
			elif kind == chatprojects.ADD_FILES:
				self.addFiles(project, found.what)
			elif kind == chatprojects.REMOVE_FILES:
				self.takeFiles(project, found.what)
			elif kind == chatprojects.RENAME:
				self.renameProject(project, found.what)
			elif kind == chatprojects.DELETE:
				self.deleteProject(project)

	def _entered(self):
		"""The window as the open project, or none, makes it."""
		self._at = None
		self.SetTitle(self._title())
		self._show()
		self._showFiles()
		if self._projectsDialog:
			self._projectsDialog.refresh()

	def _projectDone(self, _said):
		"""Worker thread: a project's files were attached."""
		wx.CallAfter(self._afterProject)

	def _afterProject(self):
		if self and not self._closing:
			with debuglog.quiet():
				self._entered()

	def newProject(self, name=""):
		"""Make a project; the chat that is open belongs to it, or a new one where the open chat is another project's."""
		if not name:
			# Translators: The question for a new project's name in the VisionClaw chat.
			name = self._projectText(self, _("A name for the project:"), "", False) or ""
			if not name.strip():
				return False
		try:
			self.session.projectStore().checkedName(name)
			if self.session.project is not None:
				if not self._mayLeave():
					return False
				self.session.closeProject()
			project = self.session.startProject(name)
		except (OSError, ValueError) as e:
			self._failed(e)
			return False
		self._entered()
		self._say(self.session._staying(chatprojects.madeText(
			project, sum(1 for item in self.session.files if item.path and os.path.isfile(item.path)))))
		return True

	def openProject(self, project):
		"""Open a project: a new chat, after the question about the one that is open, with the project's files attached."""
		current = self.session.projectNow()
		if current is not None and keyOf(current.folder) == keyOf(project.folder):
			self._say(chatprojects.whichText(current))
			return True
		if not self._mayLeave():
			return False
		self.session.openProject(project)
		self._entered()
		refused = self.session.attachProject(self._projectDone)
		if refused:
			self._say(refused)
		self.message.SetFocus()
		return True

	def closeProject(self, name=""):
		current = self.session.projectNow()
		if current is None:
			self._say(chatprojects.NONE_OPEN)
			return False
		if name and name != current.name:
			self._say(chatprojects.whichText(current))
			return False
		if not self._mayLeave():
			return False
		self.session.closeProject()
		self._entered()
		self.message.SetFocus()
		self._say(chatprojects.closedText(current.name))
		return True

	def instruct(self, project, words, added):
		"""The user's instructions added, put in place of older ones, or cleared; what goes is asked about first."""
		if not words and not project.instructions.strip():
			self._say(chatprojects.instructionsText(project))
			return False
		if not added and project.instructions.strip():
			# Translators: The question before a project's instructions are replaced or removed. {name} is the project, {text} the
			# instructions it has.
			question = _("The project {name} has these instructions: {text}\n\nReplace them?") if words else _(
				"The project {name} has these instructions: {text}\n\nRemove them?")
			if not self._projectAsk(self, question.format(name=project.name, text=project.instructions.strip()), _("Project instructions")):
				# Translators: Said when a project's instructions were left as they are.
				self._say(_("All right, the instructions stay as they were."))
				return False
		try:
			self._say(self.session.instructProject(project, words, added))
		except (OSError, ValueError) as e:
			self._failed(e)
			return False
		return True

	def addFiles(self, project, words=""):
		"""Files for a project: the attached ones, or what the user's words name, looked for on a worker thread."""
		if not words:
			self.addPaths(project, [item.path for item in self.session.files if item.path and os.path.isfile(item.path)])
			return
		# Translators: Said while the VisionClaw chat looks for a file named in a message. {words} are the user's words.
		self._say(_("Looking for {words}.").format(words=words))
		self._background(lambda: self.session.findForProject(words), lambda found: self._foundFor(project, words, found))

	def _foundFor(self, project, words, found):
		if not self or self._closing:
			return
		with debuglog.quiet():
			if isinstance(found, Exception) or not found:
				# Translators: Said when nothing the user named was found for a project. {words} are the user's words.
				self._say(_(
					"Nothing called {words} was found in your Desktop, Documents, Downloads, Pictures, Music and Videos folders. Attach the "
					"file with Control+O, then say \"add this file to the project\".").format(words=words))
				return
			at = 0
			if len(found) > 1:
				# Translators: The question when several files or folders fit the user's words for a project. {count}: how many.
				at = self._chooseOne(self, _("{count} fit. Which one should be added to the project?").format(count=len(found)),
					[label for label, _path in found])
			if at is not None and 0 <= at < len(found):
				self.addPaths(project, [found[at][1]])

	@_quietly
	def addPaths(self, project, paths):
		"""Put paths on a project's list; where it is the open project, they are attached to its chat too."""
		if not paths:
			self._say(chatprojects.NO_ATTACHED)
			return
		try:
			said = self.session.addToProject(project, paths)
		except (OSError, ValueError) as e:
			self._failed(e)
			return
		if self.session._projectChanged(project) and not self.session.busy():
			self.session.attachProject(self._projectDone, lead=said)
			return
		self._entered()
		self._say(said)

	def takeFiles(self, project, words=""):
		"""Take off a project's list what the user's words name; "" the one attached file that is on it."""
		if words:
			hits = chatprojects.inProject(project, words)
		else:
			hits = [path for path in project.files if any(item.path and keyOf(item.path) == keyOf(path) for item in self.session.files)]
			hits = hits if len(hits) == 1 else []
		if len(hits) > 1:
			# Translators: The question when several entries of a project fit the user's words.
			at = self._chooseOne(self, _("Which one should be taken out of the project?"), [chatprojects._where(path) for path in hits])
			hits = [hits[at]] if at is not None and 0 <= at < len(hits) else None
		if hits is None:
			return
		if not hits:
			self._say(chatprojects.notInText(project, words))
			return
		try:
			said = self.session.takeFromProject(project, hits)
		except (OSError, ValueError) as e:
			self._failed(e)
			return
		self._entered()
		self._say(said)

	def renameProject(self, project, name=""):
		if not name:
			# Translators: The question for a project's new name.
			name = self._projectText(self, _("A new name for the project:"), project.name, False) or ""
			if not name.strip() or name == project.name:
				return
		old, before = project.name, project.folder
		mine = self.session._projectChanged(project)
		try:
			self.session.projectStore().rename(project, name)
		except (OSError, ValueError) as e:
			self._failed(e)
			return
		if mine:
			self.session.projectRenamed(project, before)
		self._entered()
		self._say(self.session._staying(chatprojects.renamedText(old, project)))

	def deleteProject(self, project):
		"""Move a project's folder to the Recycle Bin, always asked about; the user's own files are not touched."""
		saved = chatstore.Store(project.chats).list()
		# Translators: Title of the question before a project of the VisionClaw chat is deleted.
		if not self._projectAsk(self, chatprojects.deleteQuestion(project, len(saved)), _("Delete a project")):
			self._say(chatprojects.NOT_DELETED)
			return
		mine = self.session._projectChanged(project)
		try:
			if self._recycle is not None:
				self._recycle(project.folder)
			else:
				from . import computertools
				computertools.recycle(project.folder)
		except OSError as e:
			self._failed(e)
			return
		if mine:
			self.session.projectGone()
		self._entered()
		self._say(chatprojects.deletedText(project.name))

	def showProjects(self):
		if self._projectsDialog:
			self._projectsDialog.Raise()
			return
		self._projectsDialog = ProjectsDialog(self)
		self._projectsDialog.Show()


class ProjectsDialog(wx.Dialog):
	"""The projects of the chat: open one, make one, its instructions, its files, rename, delete. desk: the chat window, whose
	own functions do all of it, with their questions and sentences."""

	def __init__(self, desk):
		# Translators: Title of the window of projects of the VisionClaw chat.
		super().__init__(desk, title=_("VisionClaw: projects"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.desk = desk
		self.items = []
		main = wx.BoxSizer(wx.VERTICAL)
		# Translators: Label of the list of projects of the VisionClaw chat.
		main.Add(wx.StaticText(self, label=_("&Projects:")), flag=wx.LEFT | wx.RIGHT | wx.TOP, border=10)
		self.list = wx.ListBox(self, size=(600, 120))
		main.Add(self.list, flag=wx.ALL | wx.EXPAND, border=10)
		# Translators: Label of the read-only box that says what is in the chosen project.
		main.Add(wx.StaticText(self, label=_("What is in &it:")), flag=wx.LEFT | wx.RIGHT, border=10)
		self.detail = wx.TextCtrl(self, size=(600, 200), style=wx.TE_MULTILINE | wx.TE_READONLY)
		main.Add(self.detail, proportion=1, flag=wx.ALL | wx.EXPAND, border=10)
		row = wx.WrapSizer(wx.HORIZONTAL)
		# Translators: Buttons of the window of projects.
		self.openBtn = wx.Button(self, label=_("&Open"))
		self.newBtn = wx.Button(self, label=_("&New..."))
		self.instructBtn = wx.Button(self, label=_("In&structions..."))
		self.addBtn = wx.Button(self, label=_("&Add files..."))
		self.folderBtn = wx.Button(self, label=_("Add a &folder..."))
		self.takeBtn = wx.Button(self, label=_("&Take a file out..."))
		self.renameBtn = wx.Button(self, label=_("&Rename..."))
		self.deleteBtn = wx.Button(self, label=_("&Delete..."))
		self.leaveBtn = wx.Button(self, label=_("Leave the pro&ject"))
		closeBtn = wx.Button(self, wx.ID_CLOSE, label=_("C&lose"))
		self._own = (self.openBtn, self.instructBtn, self.addBtn, self.folderBtn, self.takeBtn, self.renameBtn, self.deleteBtn)
		for button in (self.openBtn, self.newBtn, self.instructBtn, self.addBtn, self.folderBtn, self.takeBtn, self.renameBtn,
				self.deleteBtn, self.leaveBtn, closeBtn):
			row.Add(button, flag=wx.RIGHT | wx.BOTTOM, border=8)
		main.Add(row, flag=wx.ALL | wx.EXPAND, border=10)
		self.SetSizerAndFit(main)
		self.SetEscapeId(wx.ID_CLOSE)
		self.CentreOnScreen()
		self.openBtn.Bind(wx.EVT_BUTTON, lambda e: self.open())
		self.newBtn.Bind(wx.EVT_BUTTON, lambda e: self._do(lambda project: self.desk.newProject(), needs=False))
		self.instructBtn.Bind(wx.EVT_BUTTON, lambda e: self._do(self.instructions))
		self.addBtn.Bind(wx.EVT_BUTTON, lambda e: self._do(self.addFiles))
		self.folderBtn.Bind(wx.EVT_BUTTON, lambda e: self._do(self.addFolder))
		self.takeBtn.Bind(wx.EVT_BUTTON, lambda e: self._do(self.takeOut))
		self.renameBtn.Bind(wx.EVT_BUTTON, lambda e: self._do(self.desk.renameProject))
		self.deleteBtn.Bind(wx.EVT_BUTTON, lambda e: self._do(self.desk.deleteProject))
		self.leaveBtn.Bind(wx.EVT_BUTTON, lambda e: self._do(lambda project: self.desk.closeProject(), needs=False))
		self.list.Bind(wx.EVT_LISTBOX, lambda e: self._show())
		self.list.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: self.open())
		closeBtn.Bind(wx.EVT_BUTTON, lambda e: self.close())
		self.Bind(wx.EVT_CLOSE, lambda e: self.close())
		self.Bind(wx.EVT_CHAR_HOOK, self._onKey)
		self.refresh()
		self.list.SetFocus()

	def _onKey(self, event):
		if self.FindFocus() is self.list and event.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
			self.open()
			return
		if self.FindFocus() is self.list and event.GetKeyCode() == wx.WXK_DELETE and self.items:
			self._do(self.desk.deleteProject)
			return
		event.Skip()

	@_quietly
	def refresh(self):
		"""The list as it is on the disk now, on the project chosen before, else on the open one."""
		session = self.desk.session
		chosen = self._chosen()
		self.items = session.projectStore().list()
		current = session.project
		# Translators: An item of the list of projects: the one that is open. {name} is the project.
		self.list.Set([_("{name}, open now").format(name=one.name) if current is not None and keyOf(one.folder) == keyOf(current.folder)
			# Translators: The only item of the list of projects while there are none.
			else one.name for one in self.items] or [_("No projects yet. New makes one.")])
		wanted = [chosen.folder if chosen is not None else None, current.folder if current is not None else None]
		self.list.SetSelection(next((at for folder in wanted if folder for at, one in enumerate(self.items)
			if keyOf(one.folder) == keyOf(folder)), 0))
		for button in self._own:
			button.Enable(bool(self.items))
		self.leaveBtn.Enable(current is not None)
		self._show()

	def _chosen(self):
		at = self.list.GetSelection()
		return self.items[at] if self.items and 0 <= at < len(self.items) else None

	@_quietly
	def _show(self):
		project = self._chosen()
		self.detail.SetValue(chatprojects.detailText(project, chatstore.Store(project.chats).list()) if project is not None
			else chatprojects.WHAT)

	@_quietly
	def _do(self, action, needs=True):
		"""One of the window's buttons: not while the chat answers; the project as its file is now."""
		if self.desk.session.busy():
			from . import chattools
			self.desk._say(chattools.busyChat())
			return
		project = self._chosen()
		if needs:
			project = self.desk.session.projectStore().load(project.folder) if project is not None else None
			if project is None:
				self.refresh()
				return
		action(project)
		if self:
			self.refresh()

	def open(self):
		def opening(project):
			if self.desk.openProject(project):
				self.close()
		self._do(opening)

	def instructions(self, project):
		# Translators: Label of the box where the user writes what is wanted of every answer in a project.
		text = self.desk._projectText(self, _("What do you want of every answer in this project?"), project.instructions, True)
		if text is None or text.strip() == project.instructions.strip():
			return
		try:
			self.desk._say(self.desk.session.instructProject(project, text, added=False))
		except (OSError, ValueError) as e:
			self.desk._failed(e)

	def addFiles(self, project):
		paths = self.desk._chooseFiles(self)
		if paths:
			self.desk.addPaths(project, paths)

	def addFolder(self, project):
		path = self.desk._chooseFolder(self)
		if path:
			self.desk.addPaths(project, [path])

	def takeOut(self, project):
		if not project.files:
			self.desk._say(chatprojects.filesText(project))
			return
		# Translators: The question which entry of a project is taken out of it.
		at = self.desk._chooseOne(self, _("Which one should be taken out of the project?"), [chatprojects._where(path) for path in project.files])
		if at is not None and 0 <= at < len(project.files):
			self.desk._say(self.desk.session.takeFromProject(project, [project.files[at]]))
			self.desk._entered()

	def close(self):
		self.desk._projectsDialog = None
		self.Destroy()
