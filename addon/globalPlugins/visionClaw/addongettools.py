# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""An NVDA add-on VisionClaw did not write, got from NVDA's Add-on Store or from a GitHub releases page after a question (claw/addonget.py): the tool get_addon.

What was read in NVDA's source (nvda-source, release-2026.3.1) and is used here, each guarded so that a name that is gone ends in a sentence:
- addonStore/dataManager.py: addonDataManager.getLatestCompatibleAddons() gives {Channel: {addonId: model}} of the add-ons that fit this NVDA; NVDA's own code
  asks its own server for it (addonStore.nvaccess.org). A model has addonId, displayName, description, publisher, addonVersionName, license, URL, sha256.
- gui/addonGui.py: installAddon(parentWindow, addonPath) "Installs the addon bundle at path. Only used for installing external add-on bundles", asks NVDA's own
  question, shows its own messages, and returns whether it was installed; handleRemoteAddonInstall, which NVDA runs for an add-on file opened in Windows, calls it
  between gui.mainFrame.prePopup() and postPopup() and then promptUserForRestart, NVDA's own question about a restart. The same is done here, so that what NVDA
  answered can be said.
- config.isAppX and NVDAState.shouldWriteToDisk(): where NVDA installs no add-ons.

VisionClaw never restarts NVDA and never removes, turns on or turns off an add-on it did not write. The downloaded file lives in a folder of its own in the work
folder and is deleted once NVDA took it or refused it; what NVDA closing in the middle left is swept with the work folder at the next start."""
import os
import shutil
import tempfile

import wx

from . import net
from .claw import addonget, debuglog, gittool
from .claw.task import TALK
from .claw.tools import STATE, VERBATIM, ToolError

PREFIX = "vc-addon-"
# How long NVDA's own questions may stay open before VisionClaw stops waiting: the user reads them at their own pace.
ASK_SECONDS = 1800


def storeAddons():
	"""Every add-on of NVDA's Add-on Store that fits this NVDA, as plain facts, the stable channel first; None where the Store cannot be read."""
	try:
		from addonStore import dataManager
		found = dataManager.addonDataManager.getLatestCompatibleAddons()
	except Exception as e:
		debuglog.error("addons", "NVDA's Add-on Store could not be read", e)
		return None
	addons, seen = [], set()
	order = {"stable": 0, "beta": 1, "dev": 2}
	try:
		for channel in sorted(found, key=lambda one: order.get(str(getattr(one, "value", one)), 9)):
			for model in found[channel].values():
				ident = str(model.addonId)
				if ident in seen:
					continue
				seen.add(ident)
				addons.append({
					"id": ident, "name": str(model.displayName), "description": str(model.description or ""), "publisher": str(getattr(model, "publisher", "") or ""),
					"version": str(model.addonVersionName), "licence": str(getattr(model, "license", "") or ""), "url": str(getattr(model, "URL", "") or ""),
					"sha256": str(getattr(model, "sha256", "") or ""), "channel": str(getattr(channel, "value", channel))})
	except Exception as e:
		debuglog.error("addons", "What NVDA's Add-on Store gave could not be read", e)
		return None
	return addons


def installedVersion(ident):
	"""The version of an installed add-on by its id, or ""."""
	try:
		import addonHandler
		for addon in addonHandler.getAvailableAddons():
			if addon.name == ident and not addon.isPendingRemove:
				return str(addon.version)
	except Exception as e:
		debuglog.error("addons", "The installed add-ons could not be read", e)
	return ""


def mayInstall():
	"""Whether this NVDA installs add-ons at all."""
	try:
		import config
		import NVDAState
		return not config.isAppX and bool(NVDAState.shouldWriteToDisk())
	except Exception:
		return True


def bundleFacts(path):
	"""(the add-on's own id, its version) as its file says them, read with NVDA's own reader; None where the file is no add-on."""
	try:
		import addonHandler
		manifest = addonHandler.AddonBundle(path).manifest
		return str(manifest["name"]), str(manifest.get("version") or "")
	except Exception as e:
		debuglog.error("addons", "The downloaded file is no add-on NVDA can read", e)
		return None


def handToNvda(path):
	"""NVDA's main thread: NVDA installs the add-on file, asking its own question; then NVDA asks about the restart, as it does for an add-on file opened in Windows.
	Returns whether NVDA installed it."""
	import gui
	from gui import addonGui
	gui.mainFrame.prePopup()
	try:
		worked = bool(addonGui.installAddon(gui.mainFrame, path))
	finally:
		gui.mainFrame.postPopup()
	if worked:
		wx.CallAfter(addonGui.promptUserForRestart)
	return worked


def _job(plugin, task, doing, activity, work):
	board = getattr(plugin, "board", None)
	job = board.begin(doing, activity, cancel=getattr(task, "cancel", None)) if board is not None else None
	try:
		return work()
	finally:
		if job is not None:
			board.end(job, said=False)


def register(add, plugin, text, onMain, fetch=None, download=None):
	"""fetch(url, limit) and download(...): what goes online, handed in so that the tests never do."""
	fetch = fetch or (lambda url, limit: net.fetchText(url, limit=limit, hosts=gittool.HOSTS))
	download = download or net.download

	def workFolder():
		folder = plugin.psKeep.workFolder()
		os.makedirs(folder, exist_ok=True)
		return tempfile.mkdtemp(prefix=PREFIX, dir=folder)

	def take(task, url, name, size, sha256, hosts, said):
		"""Download the add-on file, hold it against its checksum, let NVDA install it, read back what NVDA did, and delete the file. Returns the sentences."""
		folder = workFolder()
		path = os.path.join(folder, os.path.basename(name) if name.lower().endswith(addonget.ENDING) else "addon" + addonget.ENDING)
		try:
			try:
				_job(plugin, task, f"downloading the add-on {said}", "Downloading the add-on", lambda: download(url, path, size=size, sha256=sha256, cancel=task.cancel, hosts=hosts))
			except Exception as e:
				if type(e).__name__ in ("Cancelled", "EngineCancelled"):
					raise
				raise ToolError(f"The add-on {said} could not be downloaded, or did not arrive whole: {str(e).splitlines()[0] if str(e) else type(e).__name__}. Nothing was changed.")
			facts = bundleFacts(path)
			if facts is None:
				raise ToolError(f"What was downloaded for {said} is no add-on that NVDA can read, so it was deleted. Nothing was changed.")
			task.emit(TALK, "The add-on arrived whole. NVDA asks its own question now.")
			worked = onMain(handToNvda, path, timeout=ASK_SECONDS)
			# Read back from NVDA itself: the add-on waits to be installed at NVDA's next start, or it does not.
			ident, version = facts
			pending = False
			try:
				import addonHandler
				pending = any(addon.name == ident and (addon.isPendingInstall or addon.isInstalled) and not addon.isPendingRemove for addon in addonHandler.getAvailableAddons())
			except Exception as e:
				debuglog.error("addons", "Whether the add-on was installed could not be read back", e)
				pending = bool(worked)
			if worked and pending:
				return addonget.installedText(said, version)
			raise ToolError(addonget.declinedText(said))
		finally:
			shutil.rmtree(folder, ignore_errors=True)

	def fromStore(task, wish):
		task.emit(TALK, addonget.LOOKING_STORE)
		addons = _job(plugin, task, "reading NVDA's Add-on Store", "Waiting for NVDA's Add-on Store", storeAddons)
		if addons is None:
			raise ToolError(addonget.NO_STORE)
		if wish["from"] == addonget.SEARCH:
			return addonget.foundText(wish["name"], addonget.searched(addons, wish["name"]))
		found, sure = addonget.inStore(addons, wish["name"])
		if not found:
			raise ToolError(addonget.notInStore(wish["name"]))
		addon = found[0]
		if not sure:
			question, choices = addonget.pick(wish["name"], found)
			index = plugin.clawAsk(question, choices)
			if index is None or not 0 <= index < len(found):
				raise ToolError("You chose none, so nothing was downloaded.")
			addon = found[index]
		problem = addonget.storeProblem(addon)
		if problem:
			raise ToolError(problem)
		old = installedVersion(addon["id"])
		if old and old == addon["version"]:
			return addonget.sameVersion(addon["name"], old)
		if plugin.clawAsk(addonget.storeQuestion(addon, old), [addonget.YES, addonget.NO]) != 0:
			raise ToolError(addonget.SAID_NO)
		hosts = tuple(dict.fromkeys((addonget.host(addon["url"]),) + gittool.HOSTS))
		return take(task, addon["url"], addon["id"] + addonget.ENDING, None, addon["sha256"].lower(), hosts, addon["name"])

	def fromGit(task, wish):
		shelf = gittool.Shelf(plugin.tools, fetch=fetch)
		task.emit(TALK, gittool.looking(wish["repo"]))
		try:
			repo, about, release = shelf.releaseOf(wish["repo"])
		except gittool.GitError as e:
			raise ToolError(str(e))
		files, why = addonget.assets(release, repo)
		if not files:
			raise ToolError(f"No add-on was downloaded from {repo}. {why}")
		chosen = files[0]
		if len(files) > 1:
			index = plugin.clawAsk(
				f"The newest release of {repo} has {len(files)} add-on files. Which one?", [f"{one['name']}, {gittool.sizeSaid(one['size'])}" for one in files] + [addonget.NONE])
			if index is None or not 0 <= index < len(files):
				raise ToolError("You chose none, so nothing was downloaded.")
			chosen = files[index]
		found = gittool.facts(repo, about, release, chosen)
		if plugin.clawAsk(addonget.gitQuestion(found), [addonget.YES, addonget.NO]) != 0:
			raise ToolError(addonget.SAID_NO)
		return take(task, found["url"], found["file"], found["size"], found["sha256"], gittool.HOSTS, found["file"][:-len(addonget.ENDING)])

	def get(task, asked):
		request = str(asked or getattr(task, "request", "") or "")
		wish = addonget.wish(request) or addonget.wish(str(getattr(task, "request", "") or ""))
		if wish is None:
			raise ToolError(
				"Which add-on, and from where? Say, for example: install the add-on Clock from the add-on store; or name its repository at github.com. Nothing was downloaded.")
		if wish["from"] != addonget.SEARCH and not mayInstall():
			raise ToolError(addonget.NO_ADDONS_HERE)
		return fromGit(task, wish) if wish["from"] == addonget.GITHUB else fromStore(task, wish)

	asked = text("what the user asked for, in their own words", maxLength=300, auto=True)
	add("get_addon",
		"get an NVDA add-on that VisionClaw did not write, from NVDA's Add-on Store or from a GitHub releases page the user names, after a question; NVDA itself "
		"installs it and asks its own question; or look in the Add-on Store for add-ons about something",
		get, {"asked": asked}, changes=True, title="Looking for the add-on", tell=VERBATIM, readback=STATE)
