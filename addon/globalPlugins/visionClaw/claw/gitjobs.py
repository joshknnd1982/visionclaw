# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a way back for a project folder, with git (docs/PLAN-goose.md, B5): the state of the folder kept before
# each task of Goose's, what changed since, everything put back, kept under a name, and published. A person who cannot
# read code cannot take a wrong part out by hand; this is what they have instead.
#
# How a restore point is kept, so that it is exact and is in nobody's way:
# - git's own plumbing, read in git's manual pages of 2.56 on the owner's computer (hash-object, update-index, write-tree,
#   commit-tree, update-ref, ls-tree, cat-file, ls-files), with an index file of VisionClaw's own (GIT_INDEX_FILE): the
#   user's branch, their index and their commits are not touched.
# - the bytes of every file as they are ("hash-object --no-filters"), so that no line ending is changed and no filter
#   program that a project names is run. The points are under refs/visionclaw, which git does not push or show by itself.
# - hooks of a project are never run (core.hooksPath names an empty place), nothing asks on a terminal, no shell.
# What git is told to leave out (.gitignore) is left out here too: it is neither kept nor put back.
#
# run(path, arguments, cwd=, env=, text=, cancel=, timeout=): runs a program by its full path with a list of arguments
# and no shell and gives back out, err, exit and ended (psrun.native). No NVDA dependencies.

import os
import re
import stat
import tempfile
import time

from . import debuglog, host

REFS = "refs/visionclaw/points/"
SECONDS = 120
# A folder with more than this is not kept as a point: it is no small project, and keeping it would take minutes.
MAX_FILES = 20000
MAX_BYTES = 2 * 1024 * 1024 * 1024
_SHA = re.compile(r"^[0-9a-f]{40}(?:[0-9a-f]{24})?$")
# Names of files that often hold a secret: named to the user before anything is published.
_SECRET = re.compile(
	r"(?:^|/)(?:\.env(?:\.[\w-]+)?|id_[a-z0-9]+|.*\.(?:pem|pfx|p12|key|kdbx|keystore|jks|ppk)|(?:credentials|secrets?|tokens?)(?:\.\w+)?|\.netrc|\.npmrc)$",
	re.IGNORECASE)


class GitError(Exception):
	"""What git could not do, in a sentence for the user."""


_KEPT_BY_PROGRAMS = re.compile(r"(?:^|/)(?:__pycache__|\.pytest_cache|\.mypy_cache|\.ruff_cache)/|\.pyc$")


class Changed:
	"""What differs between two states: new, changed and gone, each a list of (path, lines in, lines out); lines are
	None for a file that is no text."""

	def __init__(self, new=(), changed=(), gone=()):
		self.new, self.changed, self.gone = list(new), list(changed), list(gone)

	def told(self, items):
		"""The files the user is told of: not what Python and its test programs keep for themselves."""
		return [item for item in items if not _KEPT_BY_PROGRAMS.search(item[0])]

	def __bool__(self):
		return bool(self.files())

	def files(self):
		return sum(len(self.told(items)) for items in (self.new, self.changed, self.gone))

	def text(self, none="Nothing in the project folder changed."):
		"""The whole list in sentences."""
		if not self:
			return none
		parts = []
		if self.told(self.new):
			parts.append(_group("new file", self.told(self.new), lambda i, o: "" if i is None else f", {_lines(i)}"))
		if self.told(self.changed):
			parts.append(_group("changed file", self.told(self.changed), lambda i, o: "" if i is None else f", {_lines(i)} in and {o} out"))
		if self.told(self.gone):
			parts.append(_group("file gone", self.told(self.gone), lambda i, o: "", "files gone"))
		return " ".join(parts)


def _lines(number):
	return f"{number} line" + ("" if number == 1 else "s")


def _group(one, items, more, many=""):
	names = "; ".join(path + more(put, out) for path, put, out in items)
	return f"{len(items)} {one if len(items) == 1 else many or one + 's'}: {names}."


class Git:
	"""One git program. path: its full path. hooks: an empty folder that stands in the place of a project's hooks."""

	def __init__(self, path, run, clock=time.time):
		self.path, self.run, self.clock = path, run, clock

	def quiet(self):
		"""Git's own settings for one run, as environment: the project's hooks not run, nothing asked in a window nobody sees."""
		env = {}
		settings = (("core.hooksPath", os.devnull), ("core.fsmonitor", "false"), ("core.quotePath", "false"),
			("gc.auto", "0"), ("commit.gpgSign", "false"), ("core.longPaths", "true"), ("core.untrackedCache", "false"))
		env["GIT_CONFIG_COUNT"] = str(len(settings))
		for number, (name, value) in enumerate(settings):
			env[f"GIT_CONFIG_KEY_{number}"], env[f"GIT_CONFIG_VALUE_{number}"] = name, value
		env.update({"GIT_TERMINAL_PROMPT": "0", "GIT_OPTIONAL_LOCKS": "0", "LC_ALL": "C"})
		return env

	def _env(self, index=""):
		env = {name: value for name, value in os.environ.items() if not name.upper().startswith("GIT_")}
		env.update(self.quiet())
		if index:
			env["GIT_INDEX_FILE"] = index
		return env

	def git(self, folder, arguments, text=None, index="", cancel=None, may=(0,), seconds=SECONDS):
		"""Run git in a folder. Returns what it wrote. GitError where it ended with a number that is none of may."""
		done = self.run(self.path, list(arguments), cwd=folder, env=self._env(index), text=text, cancel=cancel, timeout=seconds)
		if getattr(done, "ended", ""):
			raise GitError("You stopped it." if done.ended == "stopped" else f"Git did not finish ({done.ended}).")
		if done.exit not in may:
			first = next((line.strip() for line in str(done.err or "").splitlines() if line.strip()), "")
			debuglog.log("goose", f"git {arguments[:1]} ended with {done.exit}: {done.err}")
			raise GitError("Git reported a problem" + (f": {first}" if first else f" and ended with the number {done.exit}."))
		return done.out

	# --- The folder ---

	def isProject(self, folder):
		"""Whether this very folder is the top of a git project of its own."""
		return os.path.exists(os.path.join(folder, ".git"))

	def init(self, folder, cancel=None):
		if not self.isProject(folder):
			self.git(folder, ["init", "--quiet", "--initial-branch=main", "--template="], cancel=cancel)
		if not self.isProject(folder):
			raise GitError("Git did not make its record in the folder.")
		# The finished programs VisionClaw builds are made again from the source: they are no part of what is kept, put back or published.
		self.leaveOut(folder, ("/dist/",))

	def leaveOut(self, folder, lines):
		"""Have git leave files of this folder out of its record, in its own list for this computer and not in a file of the project's."""
		path = os.path.join(folder, ".git", "info", "exclude")
		try:
			with open(path, encoding="utf-8") as f:
				there = f.read()
		except OSError:
			there = ""
		new = [line for line in lines if line not in there.splitlines()]
		if os.path.isdir(os.path.join(folder, ".git")) and new:
			os.makedirs(os.path.dirname(path), exist_ok=True)
			with open(path, "a", encoding="utf-8", newline="\n") as f:
				f.write(("" if not there or there.endswith("\n") else "\n") + "\n".join(new) + "\n")

	def _files(self, folder, cancel=None):
		"""Every file git would take, with its size: [(path with /, full path, mode)]."""
		out = self.git(folder, ["ls-files", "-z", "--cached", "--others", "--exclude-standard"], cancel=cancel)
		found, total, seen = [], 0, set()
		for name in out.split("\0"):
			if not name or name in seen or name.endswith("/"):
				continue
			seen.add(name)
			full = os.path.join(folder, name.replace("/", os.sep))
			try:
				facts = os.lstat(full)
			except OSError:
				continue  # it is in git's record and gone from the folder
			if not stat.S_ISREG(facts.st_mode):
				continue
			total += facts.st_size
			found.append((name, full))
			if len(found) > MAX_FILES or total > MAX_BYTES:
				raise GitError("The folder holds too much to keep a restore point of it.")
		return found

	def _tree(self, folder, cancel=None):
		"""The folder as it is now, as a tree in git's record; its SHA."""
		files = self._files(folder, cancel)
		shas = []
		if files:
			names = "".join(name + "\n" for name, _full in files if "\n" not in name)
			files = [item for item in files if "\n" not in item[0]]
			shas = self.git(folder, ["hash-object", "-w", "--no-filters", "--stdin-paths"], text=names, cancel=cancel).split()
			if len(shas) != len(files):
				raise GitError("Git did not take every file of the folder.")
		handle, index = tempfile.mkstemp(prefix="visionclaw-index-")
		os.close(handle)
		os.remove(index)
		try:
			listed = "".join(f"100644 {sha} 0\t{name}\0" for sha, (name, _full) in zip(shas, files))
			self.git(folder, ["update-index", "-z", "--index-info"], text=listed, index=index, cancel=cancel)
			sha = self.git(folder, ["write-tree"], index=index, cancel=cancel).strip()
		finally:
			for leftover in (index, index + ".lock"):
				try:
					os.remove(leftover)
				except OSError:
					pass
		if not _SHA.match(sha):
			raise GitError("Git did not keep the state of the folder.")
		return sha

	# --- Restore points ---

	def point(self, folder, why, cancel=None):
		"""Keep the folder as it is now. Returns the point's id, read back from git."""
		tree = self._tree(folder, cancel)
		name = time.strftime("%Y%m%d-%H%M%S", time.localtime(self.clock()))
		have = self.points(folder)
		number = 1
		while f"{name}-{number}" in have:
			number += 1
		ident = f"{name}-{number}"
		commit = self.git(folder, [
			"-c", "user.name=VisionClaw", "-c", "user.email=visionclaw@localhost", "commit-tree", tree, "-m",
			" ".join(str(why or "a restore point").split())], cancel=cancel).strip()
		self.git(folder, ["update-ref", REFS + ident, commit], cancel=cancel)
		if self.git(folder, ["rev-parse", "--verify", "--quiet", f"{REFS}{ident}^{{tree}}"], cancel=cancel, may=(0, 1)).strip() != tree:
			raise GitError("The restore point could not be read back.")
		return ident

	def points(self, folder):
		"""The points of a folder, oldest first: {id: why}."""
		out = self.git(folder, ["for-each-ref", "--sort=refname", "--format=%(refname)%09%(contents:subject)", REFS])
		found = {}
		for line in out.splitlines():
			name, _tab, why = line.partition("\t")
			if name.startswith(REFS):
				found[name[len(REFS):]] = why
		return found

	def _listed(self, folder, tree, cancel=None):
		"""What a tree holds: {path: sha}."""
		found = {}
		for entry in self.git(folder, ["ls-tree", "-r", "-z", tree], cancel=cancel).split("\0"):
			facts, _tab, name = entry.partition("\t")
			parts = facts.split()
			if len(parts) == 3 and parts[1] == "blob":
				found[name] = parts[2]
		return found

	def _treeOf(self, folder, ident):
		if not re.match(r"^[0-9]{8}-[0-9]{6}-[0-9]+$", str(ident or "")):
			raise GitError("There is no such restore point.")
		sha = self.git(folder, ["rev-parse", "--verify", "--quiet", f"{REFS}{ident}^{{tree}}"], may=(0, 1)).strip()
		if not _SHA.match(sha):
			raise GitError("That restore point is not there any more.")
		return sha

	def changedSince(self, folder, ident, cancel=None):
		"""What is different in the folder now from what it was at a point."""
		return self._compare(folder, self._treeOf(folder, ident), self._tree(folder, cancel), cancel)

	def _compare(self, folder, old, new, cancel=None):
		before, after = self._listed(folder, old, cancel), self._listed(folder, new, cancel)
		counts = {}
		out = self.git(folder, ["diff-tree", "-r", "-z", "--no-renames", "--no-ext-diff", "--no-textconv", "--numstat", old, new], cancel=cancel)
		for entry in out.split("\0"):
			parts = entry.split("\t", 2)
			if len(parts) == 3:
				counts[parts[2]] = (int(parts[0]), int(parts[1])) if parts[0].isdigit() and parts[1].isdigit() else (None, None)
		found = Changed()
		for name in sorted(set(before) | set(after)):
			if before.get(name) == after.get(name):
				continue
			put, taken = counts.get(name, (None, None))
			(found.new if name not in before else found.gone if name not in after else found.changed).append((name, put, taken))
		return found

	def restore(self, folder, ident, why, cancel=None):
		"""Put the folder back as it was at a point, byte for byte. What it is now is kept as a point of its own first, so
		that nothing is lost. Returns (what was put back as a Changed, the id of the point that holds what was there).
		Nothing is touched before that point is there; afterwards the folder is read again and must be the point's."""
		wanted = self._treeOf(folder, ident)
		aside = self.point(folder, why, cancel)
		now = self._treeOf(folder, aside)
		before, after = self._listed(folder, wanted, cancel), self._listed(folder, now, cancel)
		told = self._compare(folder, now, wanted, cancel)
		root = os.path.realpath(folder)
		handle, index = tempfile.mkstemp(prefix="visionclaw-index-")
		os.close(handle)
		os.remove(index)
		out = tempfile.mkdtemp(prefix="visionclaw-restore-")
		try:
			back = [name for name, sha in before.items() if after.get(name) != sha]
			if back:
				# The files are taken out of git's record into a folder of VisionClaw's own first, so that a failure in the
				# middle of it leaves the project as it is. unpack-file writes the bytes as they were kept.
				for name in back:
					if cancel is not None and cancel.is_set():
						raise GitError("You stopped it. Nothing was changed.")
					made = self.git(out, [f"--git-dir={os.path.join(folder, '.git')}", "unpack-file", before[name]], cancel=cancel).strip()
					os.replace(os.path.join(out, made), os.path.join(out, before[name]))
			for name in back:
				full = os.path.join(folder, name.replace("/", os.sep))
				if not _within(os.path.dirname(full), root):
					raise GitError(f"{name} leads outside the project folder.")
				os.makedirs(os.path.dirname(full), exist_ok=True)
				with open(os.path.join(out, before[name]), "rb") as f:
					data = f.read()
				with open(full, "wb") as f:
					f.write(data)
			for name in after:
				if name in before:
					continue
				full = os.path.join(folder, name.replace("/", os.sep))
				if _within(os.path.dirname(full), root):
					os.remove(full)
					_emptyFolders(os.path.dirname(full), root)
		except OSError as e:
			raise GitError(f"Not every file could be put back ({e}). What was there before is kept as the restore point {aside}.")
		finally:
			for leftover in (index,):
				if os.path.exists(leftover):
					os.remove(leftover)
			for name in os.listdir(out):
				try:
					os.chmod(os.path.join(out, name), stat.S_IWRITE)
					os.remove(os.path.join(out, name))
				except OSError:
					pass
			try:
				os.rmdir(out)
			except OSError:
				pass
		if self._tree(folder, cancel) != wanted:
			raise GitError(f"The folder was read again and is not quite as it was. What was there before is kept as the restore point {aside}.")
		return told, aside

	# --- Kept and published ---

	def keep(self, folder, name, who="", cancel=None):
		"""Keep the work on the user's own branch under a name. Returns whether there was anything to keep."""
		self.git(folder, ["add", "--all"], cancel=cancel)
		if not self.git(folder, ["status", "--porcelain", "-z"], cancel=cancel).strip("\0 \n"):
			return False
		identity = []
		if not self.git(folder, ["config", "--get", "user.email"], cancel=cancel, may=(0, 1)).strip():
			identity = ["-c", f"user.name={who or 'VisionClaw user'}", "-c", "user.email=visionclaw@localhost"]
		self.git(folder, identity + ["commit", "--quiet", "--no-verify", "-m", " ".join(str(name or "Work kept").split())], cancel=cancel)
		if self.git(folder, ["status", "--porcelain", "-z"], cancel=cancel).strip("\0 \n"):
			raise GitError("Git kept the work, but some files still differ from what was kept.")
		return True

	def remote(self, folder):
		"""Where the project is published already, or ""."""
		return self.git(folder, ["config", "--get", "remote.origin.url"], may=(0, 1)).strip()

	def secrets(self, folder):
		"""Files whose name says that they often hold a secret, among those git would publish."""
		return [name for name, _full in self._files(folder) if _SECRET.search(name)]

	def push(self, folder, cancel=None):
		"""Send what was kept to where the project is published. Never forced."""
		branch = self.git(folder, ["symbolic-ref", "--short", "HEAD"], cancel=cancel).strip()
		self.git(folder, ["push", "--no-verify", "--set-upstream", "origin", branch], cancel=cancel, seconds=600)


def _within(path, root):
	low, top = os.path.normcase(os.path.realpath(path)), os.path.normcase(root)
	return low == top or low.startswith(top.rstrip("\\/") + os.sep)


def _emptyFolders(folder, root):
	"""Take away the folders a removed file leaves empty, up to the project folder."""
	while _within(folder, root) and os.path.normcase(os.path.realpath(folder)) != os.path.normcase(root):
		try:
			os.rmdir(folder)
		except OSError:
			return
		folder = os.path.dirname(folder)


def find(isFile=os.path.isfile, registry=None, environ=None):
	"""git.exe by its full path: where Git for Windows says it is in the registry, else on the PATH, or ""."""
	if host.LINUX:
		return host.program("git")
	places = []
	if registry is None:
		try:
			import winreg
			for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
				for view in (winreg.KEY_WOW64_64KEY, 0):
					try:
						with winreg.OpenKey(hive, r"SOFTWARE\GitForWindows", 0, winreg.KEY_READ | view) as key:
							places.append(str(winreg.QueryValueEx(key, "InstallPath")[0]))
					except OSError:
						continue
		except ImportError:
			pass
	else:
		places.extend(registry)
	paths = [os.path.join(place, "cmd", "git.exe") for place in places]
	paths += [os.path.join(part, "git.exe") for part in (environ or os.environ).get("PATH", "").split(os.pathsep) if part.strip() and os.path.isabs(part)]
	return next((path for path in paths if isFile(path)), "")
