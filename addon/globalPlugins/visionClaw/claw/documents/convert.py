# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - an old Word, Excel or PowerPoint file (.doc, .xls, .ppt) or a Rich Text file (.rtf) turned into the new
# format by LibreOffice, read, and deleted again. LibreOffice is only used where it is installed; nothing is installed.
# Everything happens in a folder of VisionClaw's own inside its work folder: the file is copied there first, so that
# LibreOffice writes nothing beside the user's own file (it leaves a lock file beside a file it opens), LibreOffice gets a
# profile of its own there, so that it works while the user has LibreOffice open and never runs a macro their own profile
# might allow, and the whole folder is deleted when the reading is done, however it ended, and at the next start where
# NVDA closed in the middle (docs/PLAN-chatbot.md, 4.8). The program is started by its full path with a list of
# arguments and no shell, by a runner the caller hands in (on NVDA's side psrun.native, which ends everything it started
# when the user stops). Word is not used for this: it was not on the owner's computer to try it with. No NVDA imports.

import os
import shutil
import uuid

from .. import host
from . import model

# What each old kind becomes.
OLD = {".doc": "docx", ".dot": "docx", ".xls": "xlsx", ".xlt": "xlsx", ".ppt": "pptx", ".pps": "pptx", ".pot": "pptx",
	".rtf": "docx"}
# A folder of VisionClaw's own in the work folder starts with this.
PREFIX = "vc-convert-"
SECONDS = 120
_PLACES = (
	r"C:\Program Files\LibreOffice\program\soffice.exe",
	r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
)


def findOffice():
	"""LibreOffice's soffice.exe on this computer, from where Windows says it is, else its usual folders; or ""."""
	if host.LINUX:
		return host.program("soffice") or host.program("libreoffice")
	try:
		import winreg
		for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
			try:
				with winreg.OpenKey(root, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\soffice.exe") as key:
					value, _kind = winreg.QueryValueEx(key, "")
					if value and os.path.isfile(value):
						return value
			except OSError:
				continue
	except ImportError:
		pass
	for place in _PLACES:
		if os.path.isfile(place):
			return place
	return ""


def clean(work):
	"""Delete the folders of conversions left behind when NVDA closed in the middle. Only folders that start with PREFIX
	in the work folder: nothing of the user's. Returns how many."""
	gone = 0
	try:
		names = os.listdir(work)
	except OSError:
		return 0
	for name in names:
		path = os.path.join(work, name)
		if name.startswith(PREFIX) and os.path.isdir(path):
			shutil.rmtree(path, ignore_errors=True)
			gone += not os.path.exists(path)
	return gone


class Converter:
	"""Turns an old file into the new format. work: VisionClaw's work folder. runner(program, arguments, stop, seconds)
	runs a program and gives back (its exit number or None, a sentence where it did not run to its end or "")."""

	def __init__(self, work, runner, office=None):
		self.work = work
		self.runner = runner
		self.office = findOffice() if office is None else office

	def available(self):
		return bool(self.office and os.path.isfile(self.office))

	def missing(self, name):
		ending = os.path.splitext(name)[1].lower()
		new = OLD.get(ending, "new")
		return (f"{name} is in an old format that VisionClaw reads only through LibreOffice, which is not on this "
			f"computer. Open it in Word, Excel or PowerPoint and save it as .{new}, or install LibreOffice, and then attach it again.")

	def convert(self, path, name, stop=None):
		"""(the path of the new file, the folder to delete when it has been read). The folder is deleted here where the
		conversion fails or is stopped."""
		ending = os.path.splitext(path)[1].lower()
		target = OLD.get(ending)
		if not target:
			raise model.DocumentError(f"{name} is not of a kind VisionClaw turns into a new format.")
		if not self.available():
			raise model.DocumentError(self.missing(name))
		folder = os.path.join(self.work, PREFIX + uuid.uuid4().hex[:12])
		try:
			source = os.path.join(folder, "in", "document" + ending)
			out = os.path.join(folder, "out")
			profile = os.path.join(folder, "profile")
			for place in (os.path.dirname(source), out, profile):
				os.makedirs(place, exist_ok=True)
			shutil.copyfile(path, source)
			model.check(stop)
			arguments = [
				"-env:UserInstallation=" + _fileUri(profile), "--headless", "--invisible", "--nologo", "--norestore",
				"--nodefault", "--nolockcheck", "--convert-to", target, "--outdir", out, source]
			code, problem = self.runner(self.office, arguments, stop, SECONDS)
			model.check(stop)
			made = os.path.join(out, "document." + target)
			if problem or not os.path.isfile(made) or os.path.getsize(made) == 0:
				raise model.DocumentError(
					f"LibreOffice could not turn {name} into a .{target} file" + (f": {problem}" if problem else ".")
					+ " It may be damaged or locked with a password.")
			return made, folder
		except BaseException:
			done(folder)
			raise

	def read(self, path, name, reader, stop=None):
		"""The document read from its new form, the folder deleted however the reading ended."""
		made, folder = self.convert(path, name, stop)
		try:
			doc = reader(made, name, stop)
		finally:
			done(folder)
		doc.path = path
		doc.info["converted"] = os.path.splitext(made)[1].lstrip(".")
		doc.warn(f"It is in an old format; LibreOffice turned it into a .{doc.info['converted']} file to read it, which "
			"was deleted again.")
		return doc


def done(folder):
	"""Delete a conversion's folder."""
	if folder and os.path.basename(folder).startswith(PREFIX):
		shutil.rmtree(folder, ignore_errors=True)


def _fileUri(path):
	path = os.path.abspath(path).replace("\\", "/")
	return "file:///" + path.replace(" ", "%20") if not path.startswith("/") else "file://" + path.replace(" ", "%20")


def subprocessRunner(program, arguments, stop, seconds):
	"""A runner for tests and live scripts: the program run with no window, ended where it is stopped or takes too long.
	On NVDA's side psrun.native is used, which also ends what the program started."""
	import subprocess
	import time
	flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
	process = subprocess.Popen([program] + list(arguments), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
		stderr=subprocess.DEVNULL, creationflags=flags)
	ended = time.monotonic() + seconds
	while process.poll() is None:
		stopped = stop is not None and (stop.is_set() if hasattr(stop, "is_set") else stop())
		if stopped or time.monotonic() > ended:
			process.kill()
			process.wait(10)
			return None, "it was stopped" if stopped else f"it took more than {seconds} seconds"
		time.sleep(0.1)
	return process.returncode, ""
