# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - one PowerShell script from being handed over to having run, with the user's final say
# (docs/skillschain.md, Part 02, sections 5 to 7). In this order, and never another:
#
#   1. checked    PowerShell's own parser says what is in it (claw/pscheck.py). Not checked: not run.
#   2. sorted     plain code says what it looks at, changes and opens. Refused or unknown: not run, and said why.
#   3. asked      the user hears that in plain words (claw/psdescribe.py) and chooses: run it, say first what it
#                 would do, read me the exact script, or no. The yes is for this exact text.
#   4. backed up  every file that is there now and would be changed is copied first; a registry value's old
#                 state is read first. Where a copy cannot be made, the script does not run.
#   5. run        by the runner it was given, in a job that can be stopped, for a limited time.
#   6. read back  what it was to make or change is looked at again, and only what really changed is recorded.
#   7. recorded   what can be put back goes into the list of changes ("undo that"); the run goes into the history.
#
# The owner (2026-11-20): "letting it run windows powershell commands of all kinds. user always has final say
# when doing this though." "when manipulating files using powershell, user has final say." So nothing here runs
# without a yes except, where the user chose that themselves, a script proven to only look.
#
# Everything this needs from outside is handed in: the runner, the asking, the list of changes. So it has no
# NVDA dependencies and starts no process itself; tests drive it with stand-ins.

import hashlib
import os
import shutil

from . import busy, debuglog, pscheck, psdescribe, pserrors, pskeep

# How the question about a script is asked (the setting; decision D4): before every script, which is what
# VisionClaw does unless the user chooses otherwise, or only before one that changes or opens something.
EVERY, CHANGES = "every", "changes"
# How an attempt ended.
RAN, REFUSED, DECLINED, UNCHECKED, UNPARSED = "ran", "refused", "declined", "unchecked", "unparsed"

_HIVES = {"HKCU": "HKEY_CURRENT_USER"}


class Outcome:
	"""What became of a script. kind: one of the names above. text: what the user is told, whole. report: what the
	checker found, or None. done: how the run went (the runner's result), or None where nothing ran. run: the
	run's name in the history. changed: what really changed, a sentence each. made: files it made. data: plain
	facts for plain code. category: what kind of failure it was (claw/pserrors.py), or ""."""

	def __init__(self, kind, text, report=None, done=None, run="", changed=(), made=(), data=None, category="",
			records=(), cannot=()):
		self.kind, self.text, self.report, self.done, self.run = kind, text, report, done, run
		self.changed, self.made, self.data, self.category = list(changed), list(made), dict(data or {}), category
		# records: what was written to the list of changes for this run, so that whoever ran it can put it back at
		# the user's word (claw/psloop.py). cannot: what it may have changed that VisionClaw cannot put back.
		self.records, self.cannot = list(records), list(cannot)

	@property
	def ran(self):
		return self.kind == RAN

	@property
	def worked(self):
		return self.kind == RAN and self.done is not None and self.done.worked


def _same(first, second):
	"""Whether two files hold the same bytes: to look again after a file was put back from its copy."""
	try:
		with open(first, "rb") as a, open(second, "rb") as b:
			return a.read() == b.read()
	except OSError:
		return False


class Registry:
	"""Single values of the user's own part of the registry, read and written with Python's own winreg: no script
	is needed to read what a value was, or to put it back."""

	@staticmethod
	def _open(hive, key, write=False):
		import winreg
		root = getattr(winreg, _HIVES[hive])
		return winreg.OpenKey(root, key, 0, winreg.KEY_READ | (winreg.KEY_SET_VALUE if write else 0))

	def read(self, hive, key, name):
		"""{"existed": whether the value is there, "value", "type"}; a value of bytes is given as a list of
		numbers, so that it can be kept as plain data."""
		import winreg
		try:
			with self._open(hive, key) as opened:
				value, kind = winreg.QueryValueEx(opened, name)
		except OSError:
			return {"existed": False, "value": None, "type": 0}
		if isinstance(value, bytes):
			value = {"bytes": list(value)}
		return {"existed": True, "value": value, "type": int(kind)}

	def restore(self, hive, key, name, old):
		"""Put a value back as it was: written again, or taken away where it was not there."""
		import winreg
		with self._open(hive, key, write=True) as opened:
			if not old.get("existed"):
				try:
					winreg.DeleteValue(opened, name)
				except FileNotFoundError:
					pass
				return
			value = old.get("value")
			if isinstance(value, dict) and "bytes" in value:
				value = bytes(value["bytes"])
			winreg.SetValueEx(opened, name, 0, int(old.get("type") or winreg.REG_SZ), value)


def shown(old):
	"""A registry value's state in words."""
	if not old.get("existed"):
		return "not there"
	value = old.get("value")
	if isinstance(value, dict) and "bytes" in value:
		return f"{len(value['bytes'])} bytes"
	return str(value)


def same(first, second):
	"""Whether two files hold the same bytes."""
	try:
		if os.path.getsize(first) != os.path.getsize(second):
			return False
		with open(first, "rb") as a, open(second, "rb") as b:
			while True:
				one, two = a.read(1 << 16), b.read(1 << 16)
				if one != two:
					return False
				if not one:
					return True
	except OSError:
		return False


class Flow:
	"""keep: a pskeep.Keep. where: a function that gives a pscheck.Where for now. run: the runner of scripts,
	psrun.run. program: the runner of VisionClaw's own fixed programs, psrun.program, for the checker.
	ask(question, labels): the user's choice as an index, or None. agree(question): True for a yes; asked
	whatever the settings say. log: the list of changes (claw/changes.ChangeLog) or None. board: where jobs are
	shown (busy.Board) or None. timeout(): seconds a script may run. mode(): EVERY or CHANGES. recycle(path):
	moves a file to the Recycle Bin, or None where there is none to use. registry: reads and restores registry
	values. plainMost: the longest script that may be written out after -Command for the one more try."""

	def __init__(self, keep, where, run, program, ask, agree, log=None, board=None, timeout=None, mode=None,
			recycle=None, registry=None, plainMost=2000, mostOutput=2 * 1024 * 1024, native=None):
		self.keep, self.where, self.run, self.program = keep, where, run, program
		# native(path, arguments, cancel=, timeout=): a program by its full path with a list of arguments and no
		# shell (psrun.native), for a tool an ability names (attemptTool); None where no tool can be run.
		self.native = native
		self.ask, self.agree, self.log, self.board = ask, agree, log, board
		self.timeout = timeout or (lambda: 60)
		self.mode = mode or (lambda: EVERY)
		self.recycle, self.registry = recycle, registry or Registry()
		self.plainMost, self.mostOutput = plainMost, mostOutput
		# What pruning took away, to be said with the next answer: pruning is never done in silence.
		self.pruned = ""
		self._records = []

	# --- Checking ---

	def check(self, script, cancel=None):
		"""(facts, report) for a script. Raises pscheck.CheckFailed where it could not be checked."""
		facts = pscheck.parse(script, self.program, cancel=cancel)
		report = pscheck.sort(facts, self.where())
		debuglog.log("powershell", (
			f"Checked a script of {len(script)} characters: classes {sorted(report.classes)}, risk {report.risk}, "
			f"{'may run after a yes' if report.runs else 'does not run'}, {len(report.changes)} changes, {len(report.opens)} opens."))
		debuglog.detail("powershell", f"What the checker found:\n{report.facts()}")
		return facts, report

	# --- One script ---

	def attempt(self, task, script, asked="", lookOnly=False, model="", again=False):
		"""Take a script through the seven steps. Returns an Outcome; raises nothing for a no, a refusal or a
		script that could not be checked. task: the request (its `cancel` is the stop). asked: the user's own
		request, whole. lookOnly: run only a script proven to only look. model: a model's own sentence about why.
		again: this very text was run before in this request and is run once more after a short wait, because
		something else had a file open; where it is proven to only look and the user said yes to this exact text,
		it is not asked about a second time. A script that changes something is always asked about again."""
		cancel = getattr(task, "cancel", None)
		script = str(script or "")
		if not script.strip():
			return Outcome(UNPARSED, "There is no script to run.", category=pserrors.UNPARSED)
		try:
			_facts, report = self.check(script, cancel)
		except pscheck.CheckFailed as e:
			return Outcome(UNCHECKED, str(e), category=pserrors.UNCHECKED)
		sha = hashlib.sha256(script.encode("utf-8")).hexdigest()
		data = {"sha256": sha, "classes": sorted(report.classes), "risk": report.risk}
		if report.parseErrors:
			return Outcome(UNPARSED, psdescribe.refusal(report), report, data=data, category=pserrors.UNPARSED)
		if not report.runs:
			return Outcome(REFUSED, psdescribe.refusal(report), report, data=dict(
				data, refusals=[[cls, what] for cls, what, _why in report.refusals]), category=pserrors.REFUSED)
		if lookOnly and not report.readOnly:
			return Outcome(REFUSED, (
				"This script does more than look, so it was not run as one that only looks, and nothing was changed. "
				+ psdescribe.whole(report, self.timeout(), pskeep.BACKUP_DAYS)), report, data=data, category=pserrors.REFUSED)
		seconds = int(self.timeout())
		approved = getattr(task, "psApproved", None)
		if again and report.readOnly and approved and sha in approved:
			debuglog.log("powershell", "Not asked again: the user said yes to this exact text in this request, and it only looks.")
			answer = "not asked again: you said yes to this very script, and it only looks"
		else:
			answer = self._final(task, script, asked, report, seconds, model)
		if answer is None:
			return Outcome(DECLINED, "You said no, so the script was not run and nothing was changed.", report, data=data)
		try:
			if approved is None:
				approved = task.psApproved = set()
			approved.add(sha)
		except Exception:
			pass
		self._records = []
		run = self.keep.newRun()
		# Before anything runs: copies of the files that would be changed, and what the registry values are.
		copies, without = self._backups(run, report)
		if copies is None:
			return Outcome(DECLINED, without, report, data=data)
		before = {entry: self.registry.read(*entry) for entry in report.registry}
		existed = {change.get("path"): os.path.exists(change.get("path", "")) for change in report.changes if change.get("path")}
		done, notes = self._run(task, script, report, seconds)
		changed, made, cannot = self._readBack(report, copies, before, existed, asked, without)
		data.update(done.facts(), run=run, answer=answer)
		text = psdescribe.after(done, report, seconds, self.mostOutput)
		if notes:
			text = " ".join(notes) + " " + text
		if changed:
			text += "\nWhat changed: " + " ".join(sentence if sentence.endswith(".") else sentence + "." for sentence in changed)
			if any(entry for entry in changed) and len(cannot) < len(changed):
				text += " To put it back, say: undo that."
		elif report.changes and not done.ended:
			text += "\nNothing that the script was to change has changed."
		for sentence in cannot:
			text += " " + sentence
		if done.left:
			text += " What it started was left open."
		if self.pruned:
			text, self.pruned = text + " " + self.pruned, ""
		path = self.keep.write(
			run, asked, script, psdescribe.whole(report, seconds, pskeep.BACKUP_DAYS), answer, done.facts(), done.out,
			changed + cannot, notes)
		self.pruned = self.keep.prune()
		debuglog.log("powershell", f"Run {run}: {'worked' if done.worked else 'did not work'}; history {path or 'not written'}.")
		return Outcome(RAN, text, report, done, run, changed, made, data, pserrors.ofRun(done),
			records=[record for record in self._records if record], cannot=cannot)

	# --- One tool, run without a shell (Phase 5 of the plan) ---

	def attemptTool(self, task, path, arguments, asked="", what="", tool="", always=False, quiet=()):
		"""Run a tool for an ability: a program by its full path with a list of arguments that plain code built, and
		no shell. The same order as for a script: said in plain words (what), asked about, run as a job that can be
		stopped, written to the history. Whoever calls this has made sure that the tool and every option are ones
		VisionClaw allows for abilities and that it only looks (claw/toolpacks.NATIVE); nothing here is a model's.
		always: asked about whatever the user's setting says, for a program that did not come from VisionClaw,
		Windows or a pack. quiet: numbers the tool ends with that are no failure. Returns an Outcome."""
		cancel = getattr(task, "cancel", None)
		name = tool or os.path.splitext(os.path.basename(str(path)))[0]
		arguments = [str(argument) for argument in arguments]
		if self.native is None:
			return Outcome(UNCHECKED, "The part of VisionClaw that runs programs is not ready, so nothing was run.", category=pserrors.UNCHECKED)
		line = " ".join(f'"{part}"' if (" " in part or not part) else part for part in [str(path)] + arguments)
		sha = hashlib.sha256(line.encode("utf-8")).hexdigest()
		data = {"sha256": sha, "classes": ["READ"], "risk": "READ", "tool": name, "byTool": True}
		seconds = int(self.timeout())
		if not always and (self.mode() == CHANGES or getattr(task, "psLooking", False)):
			debuglog.log("powershell", f"Not asked: {name} only looks, and that is the user's own choice.")
			answer = "not asked: it only looks"
		else:
			question = (f"You asked: {asked}\n" if asked else "") + f"{what} It is ended after {seconds} seconds at the latest. Run it?"
			lead, read = "", False
			while True:
				labels = ["Run it"] + ([] if always else ["Run it, and whatever only looks for the rest of this request"]) + (
					[] if read else ["Read me the command first"]) + ["No"]
				index = self.ask((lead + "\n\n" if lead else "") + question, labels)
				choice = labels[index] if index is not None and 0 <= index < len(labels) else "No"
				debuglog.log("powershell", f"The user's answer about the tool {name}: {choice}")
				if choice == "No":
					return Outcome(DECLINED, "You said no, so the tool was not run and nothing was changed.", data=data)
				if choice == "Read me the command first":
					read, lead = True, "The command, exactly as it would be run: " + line
					continue
				if choice.startswith("Run it, and"):
					try:
						task.psLooking = True
					except Exception:
						pass
				answer = choice
				break
		run = self.keep.newRun()
		job = None
		if self.board is not None:
			job = self.board.begin(
				busy.TOOL.format(what=name), f"Waiting for {name} to finish; it is ended after {seconds} seconds at the latest", cancel=cancel)
		try:
			done = self.native(str(path), arguments, cancel=cancel, timeout=seconds)
		finally:
			if job is not None:
				self.board.end(job, said=False)
		ended = getattr(done, "ended", "")
		number = getattr(done, "exit", None)
		wrote = " ".join(str(getattr(done, "err", "") or "").split())
		category = ""
		if ended:
			category = pserrors.ofRun(done)
			text = {
				"stopped": f"You stopped it, so {name} was ended. Nothing was changed.",
				"timeout": f"{name} did not finish in {seconds} seconds and was ended. Nothing was changed.",
				"too-much": f"{name} wrote more than VisionClaw takes at once and was ended. Ask for less. Nothing was changed.",
				"security": f"Windows security did not let {name} start. Nothing was run.",
			}.get(ended, f"Windows did not start {name}. {getattr(done, 'problem', '')}".strip() + " Nothing was run.")
		elif number not in (0,) + tuple(quiet):
			category = pserrors.PROGRAM_FAILED
			text = f"{name} reported a problem and ended with the number {number}." + (f" It said: {wrote}" if wrote else "") + " Nothing was changed."
		else:
			text = f"{name} ran and reported no problem."
		facts = dict(done.facts()) if hasattr(done, "facts") else {}
		data.update(facts, run=run, answer=answer, byTool=True)
		if self.pruned:
			text, self.pruned = text + " " + self.pruned, ""
		path_ = self.keep.write(run, asked, line, what, answer, facts, getattr(done, "out", ""), [], [])
		self.pruned = self.keep.prune()
		debuglog.log("powershell", f"Run {run} of the tool {name}: ended {ended!r}, exit {number}; history {path_ or 'not written'}.")
		return Outcome(RAN, text, None, done, run, [], [], data, category)

	def _final(self, task, script, asked, report, seconds, model):
		"""The user's final say. Returns the answer in words, or None for a no. A script proven to only look is
		not asked about where the user chose that, for this request or in the settings; every other script is."""
		if report.readOnly and (self.mode() == CHANGES or getattr(task, "psLooking", False)):
			debuglog.log("powershell", "Not asked: the script was proven to only look, and that is the user's own choice.")
			return "not asked: it only looks"
		question = psdescribe.question(report, asked, seconds, pskeep.BACKUP_DAYS, model)
		previewed = read = False
		lead = ""
		while True:
			options = psdescribe.choices(report, mayGrant=True, previewed=previewed, read=read)
			labels = [psdescribe.LABELS[option] for option in options]
			index = self.ask((lead + "\n\n" if lead else "") + question, labels)
			choice = options[index] if index is not None and 0 <= index < len(options) else psdescribe.NO
			debuglog.log("powershell", f"The user's answer about the script: {psdescribe.LABELS[choice]}")
			if choice == psdescribe.NO:
				return None
			if choice == psdescribe.READ_SCRIPT:
				read, lead = True, psdescribe.scriptText(script)
				continue
			if choice == psdescribe.PREVIEW:
				previewed = True
				shown, _notes = self._run(task, script, report, seconds, whatIf=True)
				lead = psdescribe.previewText(shown)
				continue
			if choice == psdescribe.RUN_LOOKING:
				try:
					task.psLooking = True
				except Exception:
					pass
			return psdescribe.LABELS[choice]

	def _backups(self, run, report):
		"""Copies of the files that would be changed: ({path: copy}, which files have no copy), or (None, why)
		where the user said no or a copy could not be made. Where a file is too large, the user is asked whether
		to go on without a copy of it, by its name."""
		skip = []
		while True:
			try:
				return self.keep.backup(run, report.backups, skip=skip), skip
			except pskeep.TooBig as e:
				if not self.agree(
						f"The file {e.path} is {pskeep.megabytes(e.size)}, too large for VisionClaw to keep a copy of. "
						"Run the script without a copy of it? Then VisionClaw cannot put that file back."):
					return None, "You said no, so the script was not run and nothing was changed."
				skip.append(e.path)
			except OSError as e:
				return None, (
					f"VisionClaw could not keep a copy of a file the script would change ({e}), so the script was not run "
					"and nothing was changed.")

	def _run(self, task, script, report, seconds, whatIf=False):
		"""Run it, as a job that says how far it is and can be stopped. Where Windows security stops it before
		anything ran, it is tried once more in the other plain way and no further (decision D19). Returns
		(the result, what to say about a second try)."""
		cancel = getattr(task, "cancel", None)
		cwd = self.where().cwd
		keep = bool(report.keepStarted) and not whatIf
		job = None
		if self.board is not None:
			job = self.board.begin(
				busy.POWERSHELL, f"Waiting for PowerShell to finish; it is ended after {seconds} seconds at the latest",
				cancel=cancel)
		notes = []
		try:
			done = self.run(script, cancel=cancel, timeout=seconds, cwd=cwd, whatIf=whatIf, keepStarted=keep)
			if pserrors.second(done, script, 1, self.plainMost):
				notes.append(
					"Windows security stopped the first try before anything ran. VisionClaw tried once more with the "
					"same script, unchanged, written out plainly after -Command; it does not try a third time.")
				debuglog.log("powershell", "Windows security stopped the first try; one more try in the other plain way.")
				if whatIf:
					# What it would do cannot be asked in the other way: it would really run.
					return done, notes
				done = self.run(script, cancel=cancel, timeout=seconds, cwd=cwd, keepStarted=keep, way="plain")
				if pserrors.blocked(done):
					notes.append("Windows security stopped that too, so VisionClaw stopped. Nothing was run.")
			elif pserrors.blocked(done):
				notes.append(
					"Windows security stopped it before anything ran. It was not tried again: the script is too long "
					"to be written out plainly, and VisionClaw never changes a script to get past a block.")
			return done, notes
		finally:
			if job is not None:
				self.board.end(job, said=False)

	def _readBack(self, report, copies, before, existed, asked, without):
		"""Look again at everything the script was to make or change, and record what really changed so that it
		can be put back. Returns (what changed, the files it made, what could not be checked or put back)."""
		changed, made, cannot = [], [], []
		for change in report.changes:
			kind, path = change.get("kind"), change.get("path", "")
			if kind == "file-new" and os.path.isfile(path) and not existed.get(path):
				made.append(path)
				changed.append(f"It made the file {path}")
				self._record("file", path, "not there", "made", {"how": "made", "path": path}, asked, f"the file {path}")
			elif kind == "folder-new" and os.path.isdir(path) and not existed.get(path):
				changed.append(f"It made the folder {path}")
				self._record("folder", path, "not there", "made", {"how": "made-folder", "path": path}, asked, f"the folder {path}")
			elif kind == "file-change" and os.path.isfile(path):
				copy = copies.get(path)
				if copy is None:
					if path in without:
						cannot.append(f"The file {path} may have changed; no copy of it was kept, as you chose, so it cannot be put back.")
					continue
				if same(path, copy):
					continue
				changed.append(f"It changed the file {path}")
				self._record("file", path, "as it was", "changed", {"how": "restore", "path": path, "backup": copy}, asked, f"the file {path}")
			elif kind == "file-move":
				target = change.get("to", "")
				if not os.path.exists(path) and os.path.exists(target):
					changed.append(f"It moved {path} to {target}")
					self._record("file", target, path, target, {"how": "move-back", "from": target, "to": path}, asked, f"{os.path.basename(path)}")
			elif kind == "registry":
				entry = (change["hive"], change["key"], change["name"])
				old, new = before.get(entry) or {}, self.registry.read(*entry)
				if old == new:
					continue
				where = f"the value {entry[2]} of {entry[0]}:\\{entry[1]} in the registry"
				changed.append(f"It changed {where} from {shown(old)} to {shown(new)}")
				self._record("registry", f"{entry[0]}:\\{entry[1]}\\{entry[2]}", shown(old), shown(new), {
					"how": "registry", "hive": entry[0], "key": entry[1], "name": entry[2], "old": old}, asked, where)
			elif kind in ("process-stop", "service", "clipboard", "setting"):
				cannot.append(
					f"The script was to do this, which VisionClaw did not check and cannot put back: it {change['say'].rstrip('.')}.")
		return changed, made, cannot

	def _record(self, kind, target, old, new, putBack, asked, label):
		if self.log is None:
			return None
		record = self.log.addPs(kind, target, old, new, old, new, putBack, request=asked, label=label)
		self._records.append(record)
		return record

	# --- Putting back ---

	def undo(self, change, confirm):
		"""Put back one recorded change of a script. confirm(question) raises where the user says no; that is
		passed on. Returns the sentence for the user."""
		how = change.get("putBack") or {}
		label = change.get("label") or "it"
		Label = label[:1].upper() + label[1:]
		kind = how.get("how")

		def gone(sentence):
			if self.log is not None:
				self.log.markUndone(change)
			return sentence

		def stays(what):
			"""Looked at again, and it is not as it was before: said so, and the change stays on the list."""
			return f"VisionClaw tried to put {label} back, but when it was looked at again {what}. It stays on the list of changes."

		if kind == "made":
			path = how["path"]
			if not os.path.isfile(path):
				return gone(f"{Label} is no longer there, so there is nothing to take away.")
			if self.recycle is not None:
				confirm(f"Move {label}, which the script made, to the Recycle Bin? It can be brought back from there.")
				self.recycle(path)
				if os.path.exists(path):
					return stays("it was still there")
				return gone(f"Moved {label} to the Recycle Bin.")
			confirm(f"Take {label}, which the script made, away again? It is kept with VisionClaw's backups for {pskeep.BACKUP_DAYS} days.")
			self.keep.keepAside(self.keep.newRun(), path)
			if os.path.exists(path):
				return stays("it was still there")
			return gone(f"Took {label} away again. It is kept with VisionClaw's backups for {pskeep.BACKUP_DAYS} days.")
		if kind == "made-folder":
			path = how["path"]
			if not os.path.isdir(path):
				return gone(f"{Label} is no longer there, so there is nothing to take away.")
			if os.listdir(path):
				return f"{Label} has something in it now, so it was left. To remove it, ask to delete it."
			confirm(f"Remove {label} again? It is empty.")
			os.rmdir(path)
			if os.path.isdir(path):
				return stays("it was still there")
			return gone(f"Removed {label} again.")
		if kind == "restore":
			path, copy = how["path"], how["backup"]
			if not os.path.isfile(copy):
				return (
					f"The copy of {label} from before the script ran is no longer kept: copies are kept for "
					f"{pskeep.BACKUP_DAYS} days. So it cannot be put back.")
			confirm(
				f"Put {label} back as it was before the script ran? What is in it now is kept with VisionClaw's "
				f"backups for {pskeep.BACKUP_DAYS} days.")
			if os.path.isfile(path):
				self.keep.keepAside(self.keep.newRun(), path)
			shutil.copy2(copy, path)
			if not _same(copy, path):
				return stays("it did not hold what it held before the script ran")
			return gone(f"Put {label} back as it was before the script ran.")
		if kind == "move-back":
			source, target = how["from"], how["to"]
			if not os.path.exists(source):
				return gone(f"{source} is no longer where the script put it, so there is nothing to put back.")
			if os.path.exists(target):
				return f"Something else is at {target} now, so {source} was left where it is."
			confirm(f"Move {source} back to {target}?")
			shutil.move(source, target)
			if not os.path.exists(target) or os.path.exists(source):
				return stays(f"it was not at {target}, or it was still at {source}")
			return gone(f"Moved it back to {target}.")
		if kind == "registry":
			old = how.get("old") or {}
			confirm(f"Put {label} back to what it was before the script ran: {shown(old)}?")
			self.registry.restore(how["hive"], how["key"], how["name"], old)
			again = self.registry.read(how["hive"], how["key"], how["name"])
			if bool(again.get("existed")) != bool(old.get("existed")) or (
					old.get("existed") and (again.get("value"), again.get("type")) != (old.get("value"), old.get("type"))):
				return stays(f"the value read again was {shown(again)}")
			return gone(f"Put {label} back: {shown(old)}.")
		return f"VisionClaw does not know how to put {label} back. Nothing was changed."

	# --- The history, as the user asks about it ---

	def historyText(self, asked=""):
		"""What was run, in words. By the user's words: the list of runs, or the newest run; with the script
		itself where they ask for the script, and with what it wrote where they ask for that."""
		runs = self.keep.runs()
		if not runs:
			return "VisionClaw has not run any PowerShell script, or its history was deleted."
		low = str(asked or "").lower()
		wantsList = bool({"all", "every", "list", "runs", "each"} & set(low.replace("?", " ").replace(".", " ").split()))
		if wantsList and len(runs) > 1:
			lines = [f"VisionClaw has the history of {len(runs)} PowerShell runs, the newest first."]
			for number, (run, _path) in enumerate(runs, 1):
				facts = self.keep.facts(run)
				lines.append(
					f"{number}. On {facts['when']}, you asked: {facts['asked']} Your answer: {facts['answer']}. "
					f"It ended {facts['ended']}.")
			lines.append("To hear one in full, ask what the last PowerShell run was; add the word script to hear the script itself.")
			return "\n".join(lines)
		run = runs[0][0]
		facts = self.keep.facts(run)
		text = self.keep.read(run)
		parts = [
			f"The last PowerShell run was on {facts['when']}. You asked: {facts['asked']} Your answer: {facts['answer']}. "
			f"It ended {facts['ended']}.", _section(text, "What it does, in plain words"),
			"What changed: " + _section(text, "What changed").replace("\n", " ")]
		if any(word in low for word in ("script", "code", "exact", "command")):
			parts.append(psdescribe.scriptText(facts["script"]))
		if any(word in low for word in ("wrote", "write", "output", "print", "said", "say", "result", "came")):
			parts.append("What it wrote: " + (_section(text, "What it wrote").strip("`\n ") or "nothing."))
		if len(runs) > 1:
			parts.append(f"The history of {len(runs)} runs is kept; ask for the list to hear them all.")
		return "\n".join(part for part in parts if part.strip())

	def forget(self, asked, confirm):
		"""Delete history at the user's word: all of it, always asked about through agree(), or the newest run."""
		runs = self.keep.runs()
		if not runs:
			return "There is no PowerShell history to forget."
		low = " " + str(asked or "").lower() + " "
		if any(word in low for word in (" all ", " every ", " everything ", " whole ", " entire ")):
			if not self.agree(
					f"Delete the history of all {len(runs)} PowerShell runs? This cannot be undone. The copies of changed "
					"files are kept until their days are up, so that changes can still be put back."):
				return "You said no, so the history was left as it is."
			gone = self.keep.forget([run for run, _path in runs])
			# The history is read again: what is said is what the disk shows, not what the delete hoped for.
			left = len(self.keep.runs())
			if not left:
				return f"Deleted the history of {gone} PowerShell runs."
			still = f"{left} could not be deleted and {'are' if left > 1 else 'is'} still there" if gone else "the files are still there"
			return ((f"Deleted the history of {gone} of {len(runs)} PowerShell runs; " if gone else "The history of the PowerShell runs could not be deleted: ")
				+ f"{still}. Close any program that has them open, and say it again.")
		facts = self.keep.facts(runs[0][0])
		confirm(f"Delete the history of the last PowerShell run, from {facts['when']}? This cannot be undone.")
		self.keep.forget([runs[0][0]])
		if any(run == runs[0][0] for run, _path in self.keep.runs()):
			return (f"The history of the last PowerShell run, from {facts['when']}, could not be deleted: its file is still there. "
				"Close any program that has it open, and say it again.")
		return f"Deleted the history of the last PowerShell run, from {facts['when']}."

	def nameForLast(self):
		"""A name for the script of the newest run, made by plain code from what that run was asked to do (pskeep.nameFrom),
		free among the kept scripts; "" where no script was run."""
		runs = self.keep.runs()
		if not runs:
			return ""
		return pskeep.nameFrom(self.keep.facts(runs[0][0]).get("asked", ""), self.keep.kept())

	def keepLast(self, name, confirm):
		"""Keep the script of the newest run under a name the user gave."""
		runs = self.keep.runs()
		if not runs:
			return "No PowerShell script was run, so there is none to keep."
		run = runs[0][0]
		facts = self.keep.facts(run)
		if not facts["script"].strip():
			return "The script of the last run could not be read from its history, so it was not kept."
		folder = pskeep.slug(name)
		if not folder:
			return "A kept script needs a name of letters or digits. Say which name to keep it under."
		confirm(f"Keep the script of the last PowerShell run under the name {folder}? It is checked and asked about again every time it is to be run.")
		try:
			self.keep.keepScript(folder, facts["script"], _section(self.keep.read(run), "What it does, in plain words"), facts["asked"])
		except ValueError as e:
			return str(e)
		except OSError as e:
			return f"The script could not be kept: {e}. Nothing was kept."
		# Read again: it is said to be kept only when what is kept is the script that was run.
		back = self.keep.keptScript(folder)
		if back is None or back.strip() != facts["script"].strip():
			return (f"The script was written under the name {folder}, but it could not be read back as it was, so it may not be "
				"kept. Ask for the list of kept scripts to see what is there.")
		return f"Kept the script under the name {folder}, with what it does in plain words beside it."

	def startUp(self):
		"""When VisionClaw starts: what a script left in the work folder goes, and the limits are kept."""
		self.keep.cleanWork()
		self.pruned = self.keep.prune()
		if self.pruned:
			debuglog.log("powershell", self.pruned)


def _section(text, heading):
	"""The body of one section of a history file, without its heading."""
	at = text.find(f"## {heading}\n")
	if at < 0:
		return ""
	body = text[at + len(heading) + 4:]
	end = body.find("\n## ")
	return (body if end < 0 else body[:end]).strip()

