# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - what VisionClaw keeps about Goose on this computer (docs/PLAN-goose.md): the file goose.json in the folder
# "goose" of its data (the port and the key of its own model for Goose, what stood in Goose's settings before, the coding
# projects), and what changes the computer: Goose from the fork of VisionClaw's owner put on it and taken away
# (goosefork.py), installing and removing one of goose.PACKAGES through winget, and Goose's own settings file. Each is asked about by whoever calls it (goosetools.py), and each is read back here.
#
# Everything outside comes in as functions, so that a test stands in for winget, Goose and git. No NVDA dependencies.

import json
import os
import re
import secrets
import shutil
import time

from . import debuglog, goose, goosefork, goosehints, languages, safewrite

FILE = "goose.json"
INSTALL_SECONDS = 1200
ASK_SECONDS = 60
# What the model is called in Goose's settings: always the same, whichever model the user has VisionClaw use, so that a
# change of model changes nothing in Goose.
MODEL = "visionclaw-local"
MAX_PROJECTS = 200


# How many commands are kept to be run once more.
MOST_COMMANDS = 40


class HomeError(Exception):
	"""Something about Goose could not be done; the message is a sentence for the user."""


def _said(done):
	"""The last lines with words that winget wrote, without its progress bars."""
	text = (str(getattr(done, "out", "") or "") + "\n" + str(getattr(done, "err", "") or "")).replace("\r", "\n")
	lines = [" ".join(line.split()) for line in text.split("\n")]
	return " ".join(line for line in lines if re.search(r"[A-Za-z]{3}", line) and not re.match(r"^[\d.]+ ?[KMG]?B", line))[-300:]


class Home:
	"""folder: where goose.json is kept, or "" for memory only. run(path, arguments, cancel=, timeout=): psrun.native.
	winget(): its full path or "". environ: the user's environment. isFile: for tests."""

	def __init__(self, folder, run, winget, environ=None, isFile=os.path.isfile, clock=time.time):
		self.path = os.path.join(folder, FILE) if folder else ""
		self.run, self.winget, self.isFile, self.clock = run, winget, isFile, clock
		self.environ = os.environ if environ is None else environ
		self._data = None

	# --- The record ---

	def data(self):
		if self._data is None:
			found = None
			try:
				if self.path:
					with open(self.path, encoding="utf-8") as f:
						found = json.load(f)
			except (OSError, ValueError):
				found = None
			self._data = found if isinstance(found, dict) else {}
			if not isinstance(self._data.get("projects"), dict):
				self._data["projects"] = {}
		return self._data

	def save(self):
		if not self.path:
			return False
		try:
			os.makedirs(os.path.dirname(self.path), exist_ok=True)
			with safewrite.atomic(self.path, encoding="utf-8", newline="\n") as f:
				json.dump(self.data(), f, indent=1, ensure_ascii=False)
			return True
		except OSError as e:
			debuglog.error("goose", "What VisionClaw keeps about Goose could not be written", e)
			return False

	def key(self):
		"""The key Goose shows when it asks VisionClaw's model: made here, for this computer only."""
		data = self.data()
		if not data.get("key"):
			data["key"] = secrets.token_urlsafe(32)
			self.save()
		return data["key"]

	# --- The programs ---

	def present(self):
		return bool(self.isFile(goose.program(self.environ)))

	def ready(self):
		"""Goose is here and VisionClaw set it up."""
		return self.present() and bool(self.data().get("before")) and bool(self.data().get("tested"))

	def works(self, cancel=None):
		"""Whether Goose is really here: its program starts and says its version. A file of that name alone says nothing."""
		return bool(self.version(cancel))

	def ours(self):
		return bool((self.data().get("installed") or {}).get("goose"))

	def fromFork(self):
		"""What is kept of a Goose VisionClaw put here from the fork, or {}."""
		kept = (self.data().get("installed") or {}).get("goose") or {}
		return kept if kept.get("from") == "fork" else {}

	def unpacked(self):
		"""What is kept of a Goose VisionClaw unpacked into its folder itself, from the fork or from the original project's own zip, or {}: such a one has no installer and no entry in
		Windows' list of programs, and is removed by deleting its folder."""
		kept = (self.data().get("installed") or {}).get("goose") or {}
		return kept if kept.get("from") in goosefork.SOURCES else {}

	def byInstaller(self):
		"""The Goose that is here was put there by its makers' installer, which leaves its uninstaller beside it."""
		return self.isFile(os.path.join(goose.folder(self.environ), goosefork.UNINSTALLER))

	def version(self, cancel=None):
		"""What Goose's own program says its version is, or "". """
		if not self.present():
			return ""
		done = self.run(goose.program(self.environ), ["--version"], cancel=cancel, timeout=ASK_SECONDS)
		found = re.search(r"\d+\.\d+\.\d+", str(getattr(done, "out", "") or ""))
		return found.group(0) if found else ""

	def shortcut(self):
		return os.path.join(self.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs", "Goose.lnk")

	def getFork(self, download, cancel=None, say=None, link=None, release=None, proves=None):
		"""Goose from the fork, put where Goose's own installer puts it. download(url, path, size=, sha256=, onProgress=, cancel=, hosts=): net.download. say(text): how far it is, for a status update.
		link(path, target): makes a Start menu entry, or takes it away where target is "". Returns (worked, what happened in sentences). Whoever calls this has asked.
		release: another release than the pinned one, as goosefork.newest gives it (a newer Goose the user asked to have looked for). proves(): run once the new one is in its place, while the one
		that was there is still kept beside it; a sentence where the new one does not do its work, and then the old one is put back."""
		fork, say = release or goosefork.FORK, say or (lambda text: None)
		keeps = release is not None and not self.byInstaller() and os.path.isdir(goose.folder(self.environ))
		# Only what this very call set aside is ever put back.
		swapped, wasVersion = [], self.version(cancel) if release is not None else ""
		if keeps:
			shutil.rmtree(goose.folder(self.environ) + goosefork.OLD, ignore_errors=True)
		place = goose.folder(self.environ)
		new, there = place + goosefork.NEW, os.path.join(os.path.dirname(self.path), fork["url"].rsplit("/", 1)[1])
		part = lambda doing: lambda done, whole: say(f"{doing} Goose, {done // 2 ** 20} of {(whole or fork['size']) // 2 ** 20} MB.")  # noqa: E731
		debuglog.log("goose", f"Getting Goose {fork['release']} from {fork['url']} after the user's yes.")
		try:
			os.makedirs(os.path.dirname(there), exist_ok=True)
			try:
				download(fork["url"], there, size=fork["size"], sha256=fork["sha256"], onProgress=part("Downloading"), cancel=cancel, hosts=goosefork.HOSTS)
			except Exception as e:
				if cancel is not None and cancel.is_set():
					return False, "You stopped it. What was downloaded until then is kept, so the next time goes on from there."
				if not isinstance(e, (OSError, ValueError)):
					raise
				return False, f"Goose could not be downloaded from github.com/{fork['source']}: {str(e).rstrip('.')}."
			shutil.rmtree(new, ignore_errors=True)
			os.makedirs(os.path.dirname(place), exist_ok=True)
			goosefork.unpack(there, new, cancel, part("Unpacking"))
			# Tried before anything that is there is touched.
			done = self.run(os.path.join(new, goosefork.PROGRAM), ["--version"], cancel=cancel, timeout=ASK_SECONDS)
			if fork["version"] not in str(getattr(done, "out", "") or ""):
				said = _said(done)
				raise goosefork.ForkError("it does not start on this computer" + (f". Windows said: {said}" if said else ". Windows may not let a program run that it does not know"))
			if self.isFile(os.path.join(place, goosefork.UNINSTALLER)) and self.winget():
				# Its makers' Goose, which does not start any more: Windows' own list of programs is not left with an entry that leads nowhere.
				self.run(self.winget(), goose.removeArguments(goose.PACKAGES[goose.GOOSE]), cancel=cancel, timeout=INSTALL_SECONDS)
			goosefork.put(new, place, cancel, keep=keeps)
			swapped.append(keeps)
			why = "" if self.works(cancel) else "it was put into its folder and does not start there"
			if not why and proves is not None:
				was = dict((self.data().get("installed") or {}).get("goose") or {})
				self._wrote(fork)
				try:
					why = proves() or ""
				except BaseException:
					# A stop, or a fault: the Goose that was here is back before anything else happens.
					if keeps and goosefork.back(place):
						self._wroteBack(was)
					del swapped[:]
					raise
				if why:
					self._wroteBack(was)
			if why:
				if keeps:
					del swapped[:]
					return False, goosefork.putBack(fork, wasVersion, why, goosefork.back(place))
				if release is not None and self.works(cancel):
					# The Goose that was here came from its makers' installer and is uninstalled: the new one is what is on the computer, and that is what is written down and said.
					self._wrote(fork)
					return False, goosefork.putBack(fork, wasVersion, why, False)
				raise goosefork.ForkError(why)
			goosefork.dropOld(place)
		except goosefork.Stopped:
			if swapped and swapped[0]:
				goosefork.back(place)
			return False, "You stopped it. Nothing of it is on this computer." + (" The Goose that was here is as it was." if release is not None else "")
		except goosefork.ForkError as e:
			return False, f"Goose could not be set up from github.com/{fork['source']}: {e}."
		except OSError as e:
			return False, f"Goose could not be set up from github.com/{fork['source']}: {e}"
		finally:
			shutil.rmtree(new, ignore_errors=True)
			if os.path.isfile(there):
				os.remove(there)
		self._wrote(fork)
		if link is not None:
			try:
				link(self.shortcut(), goose.desktop(self.environ))
			except Exception as e:
				debuglog.error("goose", "The Start menu entry for Goose could not be made", e)
		return True, f"Goose {fork['version']} is on this computer, from github.com/{fork['source']}."

	def _wrote(self, fork):
		self.data().setdefault("installed", {})["goose"] = {
			"version": fork["version"], "release": fork["release"], "from": fork.get("from") or goosefork.FROM_FORK, "when": time.strftime("%Y-%m-%d", time.localtime(self.clock()))}
		self.save()

	def _wroteBack(self, was):
		if was:
			self.data().setdefault("installed", {})["goose"] = was
		else:
			(self.data().get("installed") or {}).pop("goose", None)
		self.save()

	def install(self, package, there, cancel=None):
		"""Install one of goose.PACKAGES through winget. there(): whether it is on this computer now. Returns (worked, what
		happened in sentences). Whoever calls this has asked."""
		if package not in goose.PACKAGES.values() and package not in languages.PACKAGES.values():
			return False, "That is not something VisionClaw may install. Nothing was downloaded."
		winget = self.winget()
		if not winget:
			return False, (
				"winget, Windows' own package manager, is not on this computer, and it is the only way VisionClaw installs "
				f"{package['name']}. Nothing was downloaded.")
		debuglog.log("goose", f"Installing {package['source']} {package['version']} after the user's yes.")
		done = self.run(winget, goose.installArguments(package), cancel=cancel, timeout=INSTALL_SECONDS)
		ended = getattr(done, "ended", "")
		if not there():
			why = {
				"stopped": "You stopped it. If its installer had already begun, it may still finish.",
				"timeout": f"It did not finish in {INSTALL_SECONDS // 60} minutes and was ended.",
				"no-start": "Windows did not start winget."}.get(ended, "")
			said = _said(done)
			return False, f"{package['name']} was not installed. {why}".strip() + (f" winget said: {said}" if said else "")
		self.data().setdefault("installed", {})[package["id"]] = {
			"version": package["version"], "when": time.strftime("%Y-%m-%d", time.localtime(self.clock()))}
		self.save()
		return True, f"{package['name']} is installed."

	def remove(self, cancel=None, link=None):
		"""Take VisionClaw's lines out of Goose's settings and uninstall it. link: see getFork. Returns sentences; whoever calls this asked."""
		parts = [self.unconfigure()]
		if self.unpacked():
			try:
				goosefork.takeAway(goose.folder(self.environ))
			except goosefork.ForkError as e:
				return " ".join(parts + [f"{e}."])
			if link is not None:
				try:
					link(self.shortcut(), "")
				except Exception as e:
					debuglog.error("goose", "The Start menu entry for Goose could not be taken away", e)
			return self._gone(parts)
		winget = self.winget()
		if not winget:
			return " ".join(parts + ["winget is not on this computer, so Goose was not removed. Windows Settings, Apps, Installed apps removes it."])
		done = self.run(winget, goose.removeArguments(goose.PACKAGES[goose.GOOSE]), cancel=cancel, timeout=INSTALL_SECONDS)
		# Its uninstaller may still be taking its own folder away when winget is back (as with Coreutils, 2026-11-20).
		for _look in range(16):
			if not self.present():
				break
			if cancel is not None and cancel.wait(0.5):
				break
			if cancel is None:
				time.sleep(0.5)
		if self.present():
			said = _said(done)
			return " ".join(parts + ["Goose is still on this computer." + (f" winget said: {said}" if said else "")])
		return self._gone(parts)

	def _gone(self, parts):
		data = self.data()
		data.pop("tested", None)
		(data.get("installed") or {}).pop("goose", None)
		self.save()
		return " ".join(parts + [
			"Goose is removed. What stays: your project folders, and Goose's own record of its sessions and settings, in "
			f"{os.path.dirname(goose.configFolder(self.environ))}."])

	# --- Goose's own settings ---

	def _files(self):
		config = goose.configFolder(self.environ)
		return os.path.join(config, "config.yaml"), goose.providerPath(config)

	def configure(self, port, context):
		"""Write what VisionClaw sets into Goose's settings, and read every line back. HomeError where it does not hold;
		then the settings file is as it was."""
		path, provider = self._files()
		data = self.data()
		data["port"], data["context"] = int(port), int(context)
		wanted = goose.providerText(port, self.key(), MODEL, context)
		if _read(provider) != wanted:
			os.makedirs(os.path.dirname(provider), exist_ok=True)
			safewrite.writeText(provider, wanted, encoding="utf-8", newline="\n")
		text = _read(path) or ""
		try:
			changed, before = goose.withSettings(text, MODEL)
		except goose.NotPlain as e:
			raise HomeError(
				f"Goose's settings file, {path}, is laid out in a way VisionClaw does not change ({e}). Nothing in it was changed.")
		if changed != text:
			os.makedirs(os.path.dirname(path), exist_ok=True)
			safewrite.writeText(path, changed, encoding="utf-8", newline="")
		if "before" not in data:
			data["before"] = before
		self.save()
		if _read(path) != changed or _read(provider) != wanted:
			raise HomeError("Goose's settings were read again and do not hold what VisionClaw wrote.")
		self.hints()

	def point(self, port, context):
		"""Only the address and the size of VisionClaw's model, written again where they changed."""
		_path, provider = self._files()
		wanted = goose.providerText(port, self.key(), MODEL, context)
		self.data()["port"], self.data()["context"] = int(port), int(context)
		if _read(provider) != wanted:
			os.makedirs(os.path.dirname(provider), exist_ok=True)
			safewrite.writeText(provider, wanted, encoding="utf-8", newline="\n")
			self.save()
		self.hints()

	def hints(self):
		"""The hints for every project, in Goose's own settings folder, so that they are read in its own window too. Goose works without them,
		so a file that cannot be written ends nothing."""
		try:
			if not goosehints.writeEverywhere(goose.configFolder(self.environ)):
				debuglog.log("goose", "The hints for every project were read again and do not hold what VisionClaw wrote.")
		except OSError as e:
			debuglog.error("goose", "The hints for every project could not be written", e)

	def hintsFile(self, folder=""):
		"""Where the user's hints stand: those of a project, or those of every project."""
		return goosehints.fileOf(folder) if folder else os.path.join(goose.configFolder(self.environ), goosehints.HINTS)

	def unconfigure(self):
		"""Take VisionClaw's lines out of Goose's settings and put back what stood there. Returns a sentence."""
		path, provider = self._files()
		data = self.data()
		before = data.get("before")
		if before is None:
			return "VisionClaw had set nothing in Goose."
		left = []
		text = _read(path)
		if text is not None:
			try:
				back, left = goose.withoutSettings(text, before, MODEL)
			except goose.NotPlain:
				return f"Goose's settings file, {path}, is laid out in a way VisionClaw does not change, so it was left as it is."
			if back != text:
				safewrite.writeText(path, back, encoding="utf-8", newline="")
		try:
			os.remove(provider)
		except OSError:
			pass
		if os.path.exists(provider):
			return f"VisionClaw's own file in Goose's settings, {provider}, could not be taken away."
		try:
			goosehints.clearEverywhere(goose.configFolder(self.environ))
		except OSError as e:
			debuglog.error("goose", "The hints for every project could not be taken away", e)
		data.pop("before", None)
		data.pop("tested", None)
		self.save()
		return "What VisionClaw had set in Goose is taken out, and what stood there before is back." + (
			f" You had changed {', '.join(left)} since, so that was left as it is." if left else "")

	# --- Projects ---

	def projects(self):
		"""The coding projects that are still there, the last used first: [(folder, facts)]."""
		found = [(folder, facts) for folder, facts in self.data()["projects"].items() if isinstance(facts, dict) and os.path.isdir(folder)]
		return sorted(found, key=lambda pair: -float(pair[1].get("used") or 0))

	def project(self, name):
		"""The project a name means: (folder, facts), or None. A name said differently in case or spaces is the same."""
		wanted = _bare(name)
		if not wanted:
			return None
		found = self.projects()
		return next((pair for pair in found if _bare(pair[1].get("name")) == wanted), None) or next(
			(pair for pair in found if _bare(os.path.basename(pair[0])) == wanted), None)

	def began(self, folder, **facts):
		"""A project whose folder was made just now. What was kept of an earlier one in that place, which the user has deleted since,
		is no part of it: neither its last task, which has no way back any more, nor Goose's talk about it."""
		self.data()["projects"].pop(folder, None)
		return self.remember(folder, **facts)

	def inOneDrive(self, folder):
		"""Whether a folder lies in one of the user's OneDrive folders, as Windows names them."""
		path = os.path.normcase(os.path.abspath(folder))
		return any(path.startswith(os.path.normcase(os.path.abspath(cloud)) + os.sep) for cloud in (
			self.environ.get(name) for name in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial")) if cloud)

	def talked(self, model):
		"""Keep that a model only talked about a new program and wrote nothing, or tell how often it did (goose.holds). model: its id."""
		kept = self.data().setdefault("talked", {})
		kept[model] = int(kept.get(model) or 0) + 1
		self.save()

	def did(self, folder, entry):
		"""Keep one task that was done in a project, for the notes of the next (claw/goosehints.py)."""
		self.remember(folder, done=[*(self.data()["projects"].get(folder) or {}).get("done", []), entry][-goosehints.MAX_DONE:])

	def renamed(self, folder, old, new):
		"""A file of a project got its right name: what is kept of its tasks says it too, or the next model looks for the old one (inside NVDA, 2026-12-24)."""
		entries = (self.data()["projects"].get(folder) or {}).get("done")
		if entries:
			self.remember(folder, done=goosehints.renamed(entries, old, new))

	def undone(self, folder, what, undone=True):
		"""Keep that the user put a task back, or brought it back again. what: the beginning of its words."""
		entries = (self.data()["projects"].get(folder) or {}).get("done") or []
		for entry in reversed(entries):
			if str(entry.get("what") or "").startswith(" ".join(str(what or "").split())[:200]):
				entry["undone"] = undone
				self.save()
				return

	def ran(self, what, commands, day=""):
		"""Keep a command that was worked out for the user's words, or that they typed, so that it can be run once more ("run the ip address command again", claw/finder.py). commands: exactly what ran; the
		newest MOST_COMMANDS are kept."""
		kept = [item for item in self.data().get("commands") or () if isinstance(item, dict) and item.get("what") != what]
		self.data()["commands"] = [{"what": what, "ran": list(commands), "day": day}, *kept][:MOST_COMMANDS]
		self.save()

	def forgetCommands(self, whats=None):
		"""Take kept commands out by the words they were asked for with, or all of them."""
		self.data()["commands"] = [] if whats is None else [item for item in self.data().get("commands") or () if isinstance(item, dict) and item.get("what") not in whats]
		self.save()

	def commands(self):
		return [item for item in self.data().get("commands") or () if isinstance(item, dict) and item.get("what")]

	def mistakes(self, found):
		"""Keep what errors said about a library or this computer (goosehints.mistakes)."""
		if goosehints.keepMistakes(self.data().setdefault("mistakes", {}), found, self.clock()):
			self.save()

	def remember(self, folder, **facts):
		"""Keep facts about a project, and that it was used now."""
		projects = self.data()["projects"]
		kept = projects.setdefault(folder, {"name": os.path.basename(folder)})
		kept.update(facts)
		kept["used"] = self.clock()
		if len(projects) > MAX_PROJECTS:
			for old in sorted(projects, key=lambda path: float(projects[path].get("used") or 0))[: len(projects) - MAX_PROJECTS]:
				del projects[old]
		self.save()
		return kept


def _bare(text):
	return re.sub(r"[^a-z0-9]+", "", str(text or "").lower())


def _read(path):
	try:
		with open(path, encoding="utf-8", newline="") as f:
			return f.read()
	except (OSError, UnicodeDecodeError):
		return None


_FILLER = frozenset((
	"a an the me my please write make build create code program app application small little simple new tiny python that which "
	"and with for to of in on it is can so i want would like using called named "
	# What only says that it has a window and tells something, and the little words of a question: "with a window that says how far I walk with a number of steps".
	"window windows gui says say tells tell shows show gives give how far much many long old when what where number us we our each get gets have has does do be if at by from out you your some any").split())


def named(what):
	"""The name the user's own words give a new program ("called Garden"), or ""."""
	found = re.search(r"\b(?:called|named)\s+[\"\u201c']?([A-Za-z0-9][\w -]{0,40}?)[\"\u201d']?(?=$|[,.;:]|\s+(?:that|which|with|for|and|in)\b)", str(what or ""))
	return goose.projectName(found.group(1)) if found and "." not in found.group(1) else ""


def nameFrom(what, title=""):
	"""A project's name from what is asked, by plain code: the one its words give, else title, what the model calls the program by what it is for (claw/purpose.py), else its first telling words."""
	words = [word for word in re.findall(r"[A-Za-z0-9]+", languages.without(what)) if word.lower() not in _FILLER]
	title = goose.projectName(str(title or ""))
	return named(what) or title[:1].upper() + title[1:] or goose.projectName(" ".join(words[:3]).capitalize()) or "Coding project"
