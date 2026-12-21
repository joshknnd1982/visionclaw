# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - projects in the chat (Group 8c, idea 20 of docs/PLAN-chatbot.md; the logic, the file and every sentence are
# claw/chatprojects.py's): a mixin of chattools.Session, which holds the open project, gives the model the user's
# instructions for it, attaches its files on a worker thread and keeps what was read of them for the next chat of the
# project. The window's side is projectsui.py's. Which project a message means and what it
# asks is plain code's, from the user's own message alone; a project's file is written only at the user's word. Everything
# that works with the chat's words runs inside debuglog.quiet() (the plan, 4.7).

import os
import threading

import addonHandler

from .claw import chatdocs, chatfolder, chatprojects, chatsave, chatstore, prompts
from .claw import task as taskModule

addonHandler.initTranslation()


def keyOf(path):
	return os.path.normcase(os.path.abspath(path))


def _stamp(path):
	"""What tells whether a file is still as it was read: its size and when it was changed."""
	try:
		facts = os.stat(path)
		return facts.st_size, facts.st_mtime_ns
	except OSError:
		return None


class Projects:
	"""The projects of the chat's Session, which gives: files, conversation, store, plugin, findFile, _ownFolders,
	_attachOne, busy, newChat."""

	# The open project (chatprojects.Project), or None; it stays open for the next chat of the window, and is not kept for the
	# next start of NVDA.
	project = None
	# What was said when the project was opened, shown in the Conversation box while nothing was said yet.
	projectSaid = ""
	# The project's files as they were read, for its next chat: {path: (_stamp, chatdocs.Attached)}. In memory only.
	_projectRead = None

	def projectStore(self):
		return chatprojects.Store(os.path.join(self.plugin.dataDir, chatprojects.FOLDER))

	def projectNames(self):
		return self.projectStore().names()

	def projectNow(self):
		"""The open project, read again from its file, which the user may have changed; None where it is gone or none is
		open."""
		if self.project is not None:
			self.project = self.projectStore().load(self.project.folder)
			if self.project is None:
				self._projectLeft()
		return self.project

	def fileLimit(self):
		"""How many files may be attached to the chat: more in a project."""
		return chatprojects.MAX_FILES if self.project is not None else chatdocs.MAX_FILES

	# --- What the model is told ---

	def withProject(self, system):
		"""A system prompt with the user's instructions for the open project after it."""
		more = chatprojects.forPrompt(self.project)
		return f"{system}\n\n{more}" if more else system

	def chatting(self):
		return self.withProject(prompts.chatting())

	def projectWords(self):
		"""What an answer may name because the user's instructions do, as "call me Josh": a source beside the files, for the
		check that an answer names nothing the files do not have."""
		return [chatprojects.given(self.project.instructions), self.project.name] if self.project is not None else []

	# --- Opened and left ---

	def _projectIn(self, project):
		self.project = project
		self.store = chatstore.Store(project.chats)

	def _projectLeft(self):
		self.project, self._projectRead, self.projectSaid = None, None, ""
		self.store = chatstore.Store(os.path.join(self.plugin.dataDir, chatstore.FOLDER))

	def startProject(self, name):
		"""Make a project; the chat that is open belongs to it from now on. ValueError or OSError where it cannot be made."""
		project = self.projectStore().create(name)
		self._projectIn(project)
		self._projectRead, self.projectSaid = None, ""
		if self.conversation.path is not None:
			# The chat was saved outside the project: that file stays, and the chat is saved in the project from now on.
			self.conversation.path = None
			self.conversation.saved = self.conversation.empty()
		return project

	def openProject(self, project):
		"""Open a project: a new chat in it. Its files are attached with attachProject."""
		self.newChat()
		if self.project is None or keyOf(self.project.folder) != keyOf(project.folder):
			self._projectRead = None
		self._projectIn(project)
		self.projectSaid = ""

	def closeProject(self):
		"""Leave the project: a new chat outside it."""
		self.newChat()
		self._projectLeft()

	def projectGone(self):
		"""The open project was deleted: the chat stays as it is, outside it, and is no longer saved."""
		self._projectLeft()
		self.conversation.path = None
		self.conversation.saved = self.conversation.empty()

	def projectRenamed(self, project, before):
		"""The open project was renamed: its chat's file is in the folder's new place."""
		path = self.conversation.path
		self._projectIn(project)
		if path and keyOf(os.path.dirname(os.path.dirname(path))) == keyOf(before):
			self.conversation.path = os.path.join(project.chats, os.path.basename(path))

	def attachProject(self, onDone=None, lead=None, quiet=False):
		"""Attach the open project's files on a worker thread, each read by claw/documents as any attached file; what was read
		before and has not changed is not read again. Then one text is said: lead, or what chatprojects.openText says, with
		each file that could not be read. quiet: only what could not be read is said (a new chat of the same project).
		onDone(said) on the worker thread. Returns "" when it started, else why not."""
		if self.busy():
			from . import chattools
			return chattools.busyChat()
		task = taskModule.Task("project", reasoning="off")
		self.task = task
		project = self.project

		def run():
			with self._quiet():
				said = ""
				board = getattr(self.plugin, "board", None)
				job = board.begin(
					# Translators: What VisionClaw is doing, as a status update says it: "Still opening the project".
					_("opening the project"), task.statusText, cancel=task.cancel, private=True) if board is not None else None
				try:
					said = self._projectAttach(project, task, lead, quiet)
					if said:
						self.speak(said)
					task.setState(taskModule.DONE, "Attached.")
				except Exception as e:
					# Not written to the log: said to the user, who can tell what happened.
					from . import chattools
					task.setState(taskModule.FAILED, str(e))
					said = chattools.failedText(f"{type(e).__name__}: {e}")
					self.speak(said)
				finally:
					if board is not None:
						board.end(job, said=False)
					self.conversation.files = len(self.files)
					self.meaningSoon()
					if onDone is not None:
						onDone(said)

		self.thread = threading.Thread(target=run, name="visionClaw-chat-project", daemon=True)
		self.thread.start()
		return ""

	def _projectAttach(self, project, task, lead, quiet):
		found = chatprojects.listing(project)
		kept = self._projectRead = {} if self._projectRead is None else self._projectRead
		attached, problems = 0, []
		for path in found.files:
			if task.cancel.is_set():
				# Translators: Said when reading the files of a project of the VisionClaw chat was stopped.
				problems.append(_("Stopped reading its files."))
				break
			if any(chatdocs._same(item.path, path) for item in self.files if item.path):
				attached += 1
				continue
			stamp = _stamp(path)
			known = kept.get(keyOf(path))
			if known is not None and known[0] == stamp and stamp is not None and len(self.files) < self.fileLimit():
				self.files.append(known[1])
				attached += 1
				continue
			task.activity = f"reading {os.path.basename(path)}"
			before = len(self.files)
			said = self._attachOne(path, task)
			if len(self.files) > before:
				kept[keyOf(path)] = (stamp, self.files[-1])
				attached += 1
			else:
				problems.append(said)
		chatdocs.numbered(self.files)
		if quiet:
			return " ".join(problems)
		if lead is not None:
			return " ".join(text for text in [lead] + problems if text)
		self.projectSaid = chatprojects.openText(project, found, attached, problems, len(chatstore.Store(project.chats).list()))
		return self.projectSaid

	# --- A file or folder named for a project ---

	def findForProject(self, words, cancel=None):
		"""The files and folders the user's words name, as [(what it is called in a list, path)]: attached to the chat, a whole
		path, a folder of the user's own by its name, or a document in them. On a worker thread: it looks through folders."""
		said = str(words or "").strip().strip("\"'")
		attached = [item for item in self.files if item.path and os.path.isfile(item.path)]
		item = chatdocs.namedFile(said, attached) if attached else None
		if item is not None:
			return [(item.name, item.path)]
		if os.path.isabs(said) and os.path.exists(said):
			return [(os.path.basename(said.rstrip("\\/")) or said, said)]
		folders = self._ownFolders()
		own, named = chatprojects.folderWords(said)
		if own and os.path.isdir(folders.get(own) or ""):
			return [(os.path.basename(folders[own]), folders[own])]
		scope = (chatfolder.NAMED, {"name": named}) if named else None
		if scope is None and ("folder" in said.lower() or "directory" in said.lower() or "\\" in said):
			scope = chatfolder._scope(said, [], None)
		if scope is not None:
			where, fields = scope
			if where == chatfolder.HERE:
				window = self.windowBefore() if callable(self.windowBefore) else None
				path = (window or {}).get("folder") or ""
				return [(os.path.basename(path), path)] if path and os.path.isdir(path) else []
			if where == chatfolder.PATH:
				path = os.path.abspath(os.path.expandvars(fields["path"]))
				return [(os.path.basename(path), path)] if os.path.exists(path) else []
			if where == chatfolder.OWN:
				path = folders.get(fields["own"]) or ""
				return [(os.path.basename(path), path)] if path and os.path.isdir(path) else []
			if where == chatfolder.NAMED:
				hits = chatsave.findFolders(fields["name"], folders, fields.get("own") if fields.get("own") in folders else "")
				return [(chatsave.placeText(hit, folders), hit) for hit in hits]
		finder = self.findFile
		if finder is None:
			return []
		# Translators: One of the documents found by words, in the list to choose from: {name} and the folder it is in.
		return [(_("{name}, in {folder}").format(name=name, folder=folder), path) for name, folder, _changed, path in finder(said, cancel) or []]

	def addToProject(self, project, paths):
		"""Put files and folders on a project's list; the sentence said. OSError or ValueError where it cannot be written."""
		added, there = [], []
		for path in paths:
			(there if project.has(path) or any(keyOf(path) == keyOf(one) for one in added) else added).append(os.path.abspath(path))
		if added:
			project.files += added
			self.projectStore().save(project)
			self._projectChanged(project)
		return self._staying(chatprojects.addedText(project, added, there), bool(added))

	def takeFromProject(self, project, paths):
		"""Take files and folders off a project's list, and those attached to the open project's chat away from it."""
		project.files = [one for one in project.files if not any(keyOf(one) == keyOf(path) for path in paths)]
		self.projectStore().save(project)
		said = chatprojects.removedText(project, paths)
		if self._projectChanged(project):
			gone = {keyOf(path) for path in paths}
			items = [item for item in self.files if item.path and (
				keyOf(item.path) in gone or keyOf(os.path.dirname(item.path)) in gone)]
			if items:
				self.detach(items)
		return self._staying(said)

	def instructProject(self, project, words, added):
		"""The user's instructions for a project, added to or put in place of the ones it has ("" clears them)."""
		words = words.strip()
		project.instructions = "\n".join(text for text in (project.instructions.strip() if added else "", words) if text)
		self.projectStore().save(project)
		self._projectChanged(project)
		return self._staying(chatprojects.instructedText(project, added) if words else chatprojects.clearedText(project))

	def _projectChanged(self, project):
		"""Whether the changed project is the open one, which is then the open one as it is now."""
		mine = self.project is not None and keyOf(self.project.folder) == keyOf(project.folder)
		if mine:
			self.project = project
		return mine

	def _staying(self, text, changed=True):
		return f"{text} {chatprojects.STAYS}" if self.private and changed else text
