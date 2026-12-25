# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The libraries a Python program needs that are not on the computer (claw/libraries.py), on this computer's side: the Python that runs the program is asked what it
lacks, pip is asked what it would install, the user is asked once, pip installs exactly that, and the Python is asked again before anything is said to be here.

pip is started by the full path of its Python, with a list of arguments and no shell (psrun.native), in VisionClaw's own work folder, so that nothing of a project is
read as pip's settings. A tool removes a library VisionClaw installed, after a question."""
import os

from . import psrun
from .claw import debuglog, libraries, scrub


class Libraries:
	"""plugin: for the question (clawAsk), the list of tools and the work folder. run: psrun.native, or a stand-in. onInstalled(): called once something was installed,
	so that what is remembered about this computer's Python is read again."""

	def __init__(self, plugin, run=None, onInstalled=None):
		self.plugin, self.run, self.onInstalled = plugin, run or psrun.native, onInstalled
		# What the user said no to: not asked again for every round of the same task. A new request begins without it (newTask): said no to in one, asked for again in the next, the question did not come
		# (inside NVDA, 2026-12-24).
		self.declined = set()

	def newTask(self):
		self.declined.clear()

	def _work(self):
		folder = os.path.join(self.plugin.dataDir, "work")
		os.makedirs(folder, exist_ok=True)
		return folder

	def lacks(self, python, names, folder="", cancel=None):
		"""Of some imported names, those the Python that runs the program does not have."""
		names = sorted({name for name in names if str(name).isidentifier()})[:60]
		if not names or not python:
			return []
		done = self.run(python, ["-c", libraries.PROBE, *names], cancel=cancel, timeout=60, cwd=folder or self._work())
		return libraries.missing(getattr(done, "out", "")) if getattr(done, "exit", 1) == 0 else []

	def need(self, python, names, folder="", cancel=None, say=lambda text: None, asked=False, why="", request=""):
		"""See to it that what a program imports is here: "" where it is, also after it was installed; else the sentence that says what is lacking. asked: the user
		asked for this very thing, so a no from before is not kept."""
		lacking = self.lacks(python, names, folder, cancel)[:libraries.MAX_LIBRARIES]
		if not lacking:
			return ""
		key = (os.path.normcase(python), tuple(lacking))
		if key in self.declined and not asked:
			return libraries.lacking(lacking)
		say(libraries.LOOKING)
		projects = [libraries.projectOf(name) for name in lacking]
		done = self.run(python, libraries.dryArgs(projects), cancel=cancel, timeout=libraries.LOOK_SECONDS, cwd=self._work())
		try:
			if getattr(done, "exit", 1) != 0:
				raise ValueError(str(getattr(done, "err", "") or getattr(done, "out", "")))
			found = libraries.readReport(done.out)
		except (ValueError, KeyError, TypeError) as e:
			debuglog.log("libraries", f"pip could not say what it would install for {projects}: {str(e)[-600:]}")
			say(libraries.lookFailed(str(getattr(done, "err", "") or "") + str(e), projects))
			self.declined.add(key)
			return libraries.lacking(lacking)
		where = os.path.dirname(python)
		imports = {name: libraries.projectOf(name) for name in lacking}
		if self.plugin.clawAsk(libraries.question(where, found, imports, why), libraries.choices(found)) != 0:
			self.declined.add(key)
			say(libraries.SAID_NO)
			return libraries.lacking(lacking)
		board = getattr(self.plugin, "board", None)
		job = board.begin("installing what the program needs", "Waiting for pip to install the libraries", cancel=cancel) if board is not None else None
		try:
			done = self.run(python, libraries.installArgs(found), cancel=cancel, timeout=libraries.INSTALL_SECONDS, cwd=self._work())
		finally:
			if job is not None:
				board.end(job, said=False)
		# Read back from the Python itself: what was lacking is there now, or it is not.
		still = self.lacks(python, lacking, folder, cancel)
		if still:
			last = next((line.strip() for line in reversed(str(getattr(done, "err", "") or getattr(done, "out", "") or "").splitlines()) if line.strip()), "")
			debuglog.log("libraries", f"pip did not install {still}: {last}")
			say(f"{libraries._listed(libraries.projectOf(name) for name in still)} could not be installed." + (f" pip said: {last}" if last else ""))
			return libraries.lacking(still)
		libraries.Shelf(self.plugin.tools).record(found, python, scrub.request(request))
		say(libraries.installedText(found, where))
		if self.onInstalled is not None:
			self.onInstalled()
		return ""

	def remove(self, name, mustAgree, cancel=None):
		"""A library VisionClaw installed, removed after a question and looked for again; None where it is none of those."""
		shelf = libraries.Shelf(self.plugin.tools)
		entry = shelf.oursOf(name)
		if entry is None:
			return None
		mustAgree(shelf.removeQuestion(entry))
		python = str(entry.get("python") or "")
		done = self.run(python, libraries.removeArgs(entry["name"]), cancel=cancel, timeout=libraries.REMOVE_SECONDS, cwd=self._work()) if os.path.isfile(python) else None
		probe = self.run(python, ["-m", "pip", "show", "--disable-pip-version-check", entry["name"]], cancel=cancel, timeout=60, cwd=self._work()) if done is not None else None
		if probe is not None and getattr(probe, "exit", 1) == 0:
			return f"{entry['name']} is still in the Python at {os.path.dirname(python)}: pip did not remove it."
		shelf.removed(entry)
		if self.onInstalled is not None:
			self.onInstalled()
		return f"The Python library {entry['name']} was removed." if done is not None else f"The Python at {python} is no longer there, so {entry['name']} is gone with it; it was taken off VisionClaw's list."
