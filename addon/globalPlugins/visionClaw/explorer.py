# Copyright (C) 2026 Athiban Vijay
# Modified for VisionClaw, 2026, by Josh Kennedy.
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - image files in File Explorer and on the desktop. Windows says which file has the focus in each
# Explorer window, so the file itself is described without opening or copying it.

import os

from .claw import host
from .vclog import log

from . import viewers

APP_NAME = "explorer"
if host.LINUX:
	from .onlinux import filemanager
	from .onlinux.appnames import DESKTOP, FILE_MANAGERS, SONA, isFiles
_shell = None


def isExplorer(appName):
	if host.LINUX:
		return (appName or "").lower() in FILE_MANAGERS
	return (appName or "").lower() == APP_NAME


def isItem(obj):
	"""Whether an object in File Explorer or on the desktop is one of the files and folders shown there."""
	import controlTypes
	Role = controlTypes.Role
	return obj.role == Role.LISTITEM or host.LINUX and obj.role in (Role.ICON, Role.TREEVIEWITEM, Role.TABLECELL, Role.TABLEROW)


def isDesktop(window):
	"""Whether the window in front is the desktop itself."""
	if host.LINUX:
		return window.appModule.appName == DESKTOP and window.name in ("Desktop", "", None)
	return getattr(window, "windowClassName", "") in ("Progman", "WorkerW")


def _windows():
	global _shell
	if _shell is None:
		import comtypes.client
		_shell = comtypes.client.CreateObject("Shell.Application", dynamic=True)
	return _shell.Windows()


def _sameName(itemName, path):
	"""Explorer may hide file extensions, so "beach" names beach.jpg."""
	base = os.path.basename(path)
	return itemName in (base, os.path.splitext(base)[0])


def focusedFile(hwnd, itemName):
	"""The path of the item with the focus in the Explorer window hwnd, or None. With several tabs in one window,
	the tab whose focused item has this name is used."""
	if host.LINUX:
		import api
		window = api.getForegroundObject()
		app = window.appModule.appName
		if app in SONA:
			# A window of the same program that is neither its Desktop nor a folder, such as Open With, has no files in it.
			path = filemanager.sona(window, itemName)[1] if isFiles(app, window.name) else None
			return path if path and os.path.isfile(path) else None
		path = filemanager.file(window.processID, window.name, itemName)
		if not path:
			# A folder the kernel says nothing of, such as one on another computer: a file by its name, from a folder of that title.
			path = viewers.findImage((itemName or "").split("; ")[0])
			path = path if path and filemanager.titled(os.path.dirname(path), window.name) else None
		return path
	found = []
	try:
		windows = _windows()
		for i in range(windows.Count):
			window = windows.Item(i)
			if window is None:
				continue
			try:
				if int(window.HWND) != hwnd:
					continue
				item = window.Document.FocusedItem
				if item is not None and not item.IsFolder:
					found.append(item.Path)
			except Exception:
				continue  # a tab that is not a folder, like Home, or one that is closing
	except Exception:
		global _shell
		_shell = None
		log.debugWarning("VisionClaw: could not ask Explorer for the focused file", exc_info=True)
		return None
	named = [p for p in found if _sameName(itemName or "", p)]
	if named:
		return named[0]
	return found[0] if len(found) == 1 else None


def folderOf(hwnd):
	"""The folder shown in the Explorer window hwnd, or None (a tab that is no folder of files, such as Home). Read
	through Windows' own Shell objects, as Microsoft Learn names them (read on 2026-12-16): the window's Document is a
	ShellFolderView, whose Folder property is a Folder object, whose Self is its FolderItem, whose Path is its full path."""
	if host.LINUX:
		import api
		window, focus = api.getForegroundObject(), api.getFocusObject()
		if isFiles(window.appModule.appName, window.name):
			return filemanager.sona(window, focus.name if isItem(focus) else "")[0]
		return filemanager.folder(window.processID, window.name, focus.name if isItem(focus) else "")
	try:
		windows = _windows()
		for i in range(windows.Count):
			window = windows.Item(i)
			if window is None:
				continue
			try:
				if int(window.HWND) != hwnd:
					continue
				path = window.Document.Folder.Self.Path
				if path and os.path.isdir(path):
					return path
			except Exception:
				continue  # a tab that is not a folder, or one that is closing
	except Exception:
		global _shell
		_shell = None
		return None
	return None


def _desktopFolders():
	if host.LINUX:
		from .onlinux import programs
		return [folder for folder in (programs.userFolders()["desktop"],) if os.path.isdir(folder)]
	home = os.path.expanduser("~")
	public = os.path.join(os.environ.get("PUBLIC", r"C:\Users\Public"), "Desktop")
	return [f for f in (os.path.join(home, "Desktop"), os.path.join(home, "OneDrive", "Desktop"), public)
		if os.path.isdir(f)]


def desktopFile(itemName):
	"""The path of a desktop item by its name, or None. The extension may be hidden."""
	if not itemName:
		return None
	for folder in _desktopFolders():
		if host.LINUX:
			path = filemanager.inSona(folder, False, itemName)
			if path and os.path.isfile(path):
				return path
		path = os.path.join(folder, itemName)
		if os.path.isfile(path):
			return path
		for name in os.listdir(folder):
			if os.path.splitext(name)[0] == itemName and os.path.isfile(os.path.join(folder, name)):
				return os.path.join(folder, name)
	return None


def imageFile(hwnd, itemName, onDesktop):
	"""The path of the focused item if it is an image file, else None."""
	if host.LINUX and not viewers.IMAGE_FILE.search(itemName or ""):
		return None  # it is asked at every file the user comes to: no search for one that is no picture
	path = desktopFile(itemName) if onDesktop else focusedFile(hwnd, itemName)
	return path if path and viewers.IMAGE_FILE.fullmatch(os.path.basename(path)) else None
