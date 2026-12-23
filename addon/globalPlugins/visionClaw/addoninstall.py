# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the add-ons it wrote, installed in NVDA as add-ons of their own. The owner, 2026-12-22: "when visionclaw writes
# addons, it must compile each addon into a working nvda-addon file and install it, like every other addon."
#
# An add-on VisionClaw wrote works at once, because helpers.py runs it. Here it is also packed as an .nvda-addon file and handed to
# NVDA, which unpacks it now, finishes at its next start, and lists it in its Add-on Store from then on. Only add-ons VisionClaw
# wrote, never another one, and only after the user's yes.
#
# Read in NVDA's source, release-2026.3.1: addonHandler/__init__.py (installAddonBundle unpacks into <name>.pendingInstall and adds
# the name to PENDING_INSTALL; at the start a name in PENDING_REMOVE loses its older folder and the .pendingInstall takes its place,
# so an update is an install and then requestRemove of the one before; enable; completeRemove), addonStore/models/status.py
# (isPendingInstall, isPendingRemove, isDisabled) and gui/addonGui.py (_performExternalAddonBundleInstall, the same order). Every
# function here runs on NVDA's main thread, and none lets an error reach NVDA.
import os

import addonHandler
import globalVars

from .claw import microaddons
from .vclog import log

# Where an add-on is: NVDA has it; NVDA has unpacked it and finishes at its next start; only VisionClaw runs it.
INSTALLED, WAITING, OWN = "installed", "waiting", "own"
_WAITS = ".pendingInstall"


def _safe(ask, otherwise=None):
	try:
		return ask()
	except Exception:
		log.debugWarning("VisionClaw: NVDA could not be asked about an add-on", exc_info=True)
		return otherwise


def _here():
	return os.path.normcase(os.path.abspath(str(getattr(globalVars.appArgs, "configPath", "") or ".")))


def _waits(copy):
	return str(copy.path).endswith(_WAITS)


class Installer:
	"""The add-ons of a microaddons.Store as NVDA has them."""

	def __init__(self, store):
		self.store = store

	def copies(self, ident):
		"""What NVDA has of an add-on: the one installed, and one that waits for NVDA's next start."""
		name = microaddons.packageName(ident)
		return [copy for copy in _safe(lambda: list(addonHandler.getAvailableAddons()), []) or [] if _safe(lambda copy=copy: copy.name) == name]

	def installed(self, ident):
		return next((copy for copy in self.copies(ident) if not _waits(copy)), None)

	def where(self, ident):
		copies = [copy for copy in self.copies(ident) if not _safe(lambda copy=copy: copy.isPendingRemove, False)]
		return WAITING if any(_waits(copy) for copy in copies) else INSTALLED if copies else OWN

	def takenOut(self, ident):
		"""Whether this NVDA had the add-on and has it no more: the user removed it in the Add-on Store."""
		return (self.store.meta(ident) or {}).get("installedIn") == _here() and not self.copies(ident)

	def disabled(self, ident):
		copy = self.installed(ident)
		return copy is not None and bool(_safe(lambda: copy.isDisabled, False))

	def same(self, ident):
		"""Whether what NVDA has installed holds the code VisionClaw keeps."""
		copy = self.installed(ident)
		return copy is not None and self._code(copy, ident) == self.store.source(ident)

	def _code(self, copy, ident):
		try:
			with open(os.path.join(copy.path, "globalPlugins", microaddons.packageName(ident) + ".py"), encoding="utf-8") as f:
				return f.read()
		except OSError:
			return None

	def _cannot(self):
		"""Why nothing can be installed in this NVDA, or ""."""
		if getattr(globalVars.appArgs, "secure", False):
			return "NVDA is on a secure screen"

		def writes():
			import NVDAState
			return NVDAState.shouldWriteToDisk()
		return "" if _safe(writes, True) else "this NVDA keeps nothing on the disk"

	def install(self, ident):
		"""Pack an add-on and hand it to NVDA; one that is there already is replaced at NVDA's next start. Returns "" where NVDA was
		seen to have it, else why not."""
		why = self._cannot()
		if why:
			return why
		number = int((self.store.meta(ident) or {}).get("version") or 0) + 1
		before = self.installed(ident)
		try:
			path = self.store.package(ident, self.store.folderOf(ident), lastTested=_nvda(), version=f"1.{number - 1}")
			if path is None:
				return "its files are not there"
			bundle = addonHandler.AddonBundle(path)
			addonHandler.installAddonBundle(bundle)
			for problem in getattr(bundle, "_installExceptions", None) or ():
				raise problem
			copy = next((copy for copy in self.copies(ident) if _waits(copy)), None)
			if copy is None or self._code(copy, ident) != self.store.source(ident):
				return "NVDA did not have it when VisionClaw looked again"
			if before is not None:
				before.requestRemove()
			if getattr(copy, "isDisabled", False) or getattr(copy, "isPendingDisable", False):
				copy.enable(True)
		except Exception as e:
			log.error(f"VisionClaw: the add-on {ident} could not be installed in NVDA", exc_info=True)
			return f"{type(e).__name__}: {e}"
		self.store.note(ident, version=number, installedIn=_here())
		return ""

	def disable(self, ident):
		"""Keep NVDA from running it at its next start."""
		copy = next(iter(self.copies(ident)), None)
		if copy is not None:
			_safe(lambda: copy.enable(False))

	def remove(self, ident):
		"""Take an add-on out of NVDA. Returns whether NVDA finishes that only at its next start."""
		copies, later = self.copies(ident), False
		kept = [copy for copy in copies if not _waits(copy)]
		for copy in copies:
			if _waits(copy) and kept:
				# An update that waits beside the one installed: NVDA's own requestRemove would leave it to be installed.
				def drop(copy=copy):
					copy.completeRemove()
					addonHandler.state[addonHandler.AddonStateCategory.PENDING_INSTALL].discard(copy.name)
					addonHandler.state.save()
				_safe(drop)
			elif _waits(copy):
				_safe(copy.requestRemove)
		for copy in kept:
			_safe(copy.requestRemove)
			later = True
		return later


def _nvda():
	"""The running NVDA's version as an add-on's manifest writes it: the add-on was made and runs in it."""
	import buildVersion
	year, major = getattr(buildVersion, "version_year", None), getattr(buildVersion, "version_major", None)
	return f"{year}.{major}" if isinstance(year, int) and isinstance(major, int) else microaddons.LAST_TESTED
