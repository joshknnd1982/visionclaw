# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The libraries a Python program needs that are not on the computer (claw/libraries.py), on this computer's side: the Python that runs the program is asked what it
lacks, pip is asked what it would install, the user is asked once, pip installs exactly that, and the Python is asked again before anything is said to be here.

pip is started by the full path of its Python, with a list of arguments and no shell (psrun.native), in VisionClaw's own work folder, so that nothing of a project is
read as pip's settings. What VisionClaw installed goes again in one step, with everything that came along (claw/uninstall.py), after one question (tooltools.goAway)."""
import json
import os

from . import psrun
from .claw import debuglog, libraries, scrub, uninstall


class Libraries:
	"""plugin: for the question (clawAsk), the list of tools and the work folder. run: psrun.native, or a stand-in. onInstalled(): called once something was installed,
	so that what is remembered about this computer's Python is read again."""

	def __init__(self, plugin, run=None, onInstalled=None):
		self.plugin, self.run, self.onInstalled = plugin, run or psrun.native, onInstalled
		# What the user said no to: not asked again for every round of the same task. A new request begins without it (newTask): said no to in one, asked for again in the next, the question did not come
		# (inside NVDA, 2026-12-24).
		self.declined = set()
		# programs(items): [(the name of a program of the user's, which of these libraries it uses, whether its finished program has them inside)] (goosetools.py).
		self.programs = lambda items: []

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

	def needs(self, python, cancel=None):
		"""{library: [what it needs]} of everything in a Python, asked of itself; {} where that could not be read."""
		if not os.path.isfile(python):
			return {}
		done = self.run(python, ["-c", uninstall.NEEDS], cancel=cancel, timeout=60, cwd=self._work())
		try:
			return json.loads(done.out) if getattr(done, "exit", 1) == 0 else {}
		except (TypeError, ValueError):
			return {}

	def versions(self, python, cancel=None):
		"""{library: its version} of everything in a Python, asked of itself; {} where that could not be read."""
		done = self.run(python, ["-c", uninstall.VERSIONS], cancel=cancel, timeout=60, cwd=self._work())
		try:
			return json.loads(done.out) if getattr(done, "exit", 1) == 0 else {}
		except (TypeError, ValueError):
			return {}

	def came(self, python, before, asked, cancel=None):
		"""Put on the list what an installation of another part of VisionClaw brought (PyInstaller, builder.py): what is in the Python now and was not in before
		(versions). asked: the one that was asked for; where either look could not be read, only that one is written down."""
		now, wanted = self.versions(python, cancel), uninstall.plain(asked)
		new = {name: version for name, version in now.items() if name not in before and (before or uninstall.plain(name) == wanted)} if now else {}
		found = [{"name": name, "version": version, "asked": uninstall.plain(name) == wanted, "sha256": ""} for name, version in new.items()]
		if found:
			libraries.Shelf(self.plugin.tools).record(sorted(found, key=lambda one: not one["asked"]), python)

	def plan(self, wanted, cancel=None, needing=False):
		"""Everything that goes with the wanted libraries (claw/uninstall.py), over every Python they are in. needing: also those of VisionClaw's that need them."""
		made, there = uninstall.Plan([]), uninstall.items(uninstall.LIBRARY)
		for python in dict.fromkeys(item.where for item in wanted):
			mine, needs = [item for item in there if item.where == python], self.needs(python, cancel)
			some = [item for item in wanted if item.where == python]
			one = uninstall.plan(some, mine, needs)
			while needing:
				more = [item for item in mine if item not in one.gone and uninstall.plain(item.name) in {name for name, _item in one.breaks}]
				if not more:
					break
				some += more
				one = uninstall.plan(some, mine, needs)
			made.gone, made.stays, made.breaks = made.gone + one.gone, made.stays + one.stays, made.breaks + one.breaks
		return made

	def uninstall(self, items, cancel=None):
		"""pip removes them, all in one go for each Python, and the Python is asked again. (those that are gone, those that are still there)."""
		shelf, gone, left = libraries.Shelf(self.plugin.tools), [], []
		kept = {str(entry.get("id")): entry for entry in shelf.ours()}
		for python in dict.fromkeys(item.where for item in items):
			mine = [item for item in items if item.where == python]
			there = {}
			if os.path.isfile(python):
				self.run(python, libraries.removeArgs(*[item.name for item in mine]), cancel=cancel, timeout=libraries.REMOVE_SECONDS, cwd=self._work())
				there = self.needs(python, cancel)
				if not there:
					# It could not be read: nothing is said to be gone that nobody saw to be gone.
					left += mine
					continue
			for item in mine:
				if uninstall.plain(item.name) in there:
					left.append(item)
					continue
				entry = kept.get(str((item.data or {}).get("id")))
				if entry is not None:
					shelf.removed(entry)
				gone.append(item)
		if gone and self.onInstalled is not None:
			self.onInstalled()
		return gone, left
