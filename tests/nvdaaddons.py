# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A stand-in for NVDA's own handling of add-ons, written from addonHandler/__init__.py and addonStore/models/status.py of
release-2026.3.1: installing unpacks into <name>.pendingInstall, the next start removes what is to go, puts what waits in its place
and starts the global plugins. Nothing of the real NVDA is touched: the folder is the test's own."""
import collections
import importlib.util
import os
import re
import shutil
import sys
import zipfile

PENDING = ".pendingInstall"


class AddonStateCategory:
	PENDING_INSTALL, PENDING_REMOVE, PENDING_DISABLE, PENDING_ENABLE, DISABLED = "install", "remove", "disable", "enable", "disabled"


class State(collections.defaultdict):
	def __init__(self):
		super().__init__(set)

	def save(self):
		pass


def manifest(text):
	"""What ConfigObj makes of the few kinds of line an add-on of VisionClaw's has, refused where a line is none of them."""
	found, rest = {}, text
	while rest.strip():
		got = re.match(r'\s*(\w+) = (?:"""(.*?)"""|"([^"\n]*)"|([^"\n]+))\n', rest, re.DOTALL)
		assert got, f"NVDA could not read this manifest from here on: {rest[:80]!r}"
		found[got.group(1)] = next(part for part in got.groups()[1:] if part is not None)
		rest = rest[got.end():]
	assert {"name", "summary", "version", "author", "minimumNVDAVersion", "lastTestedNVDAVersion"} <= set(found), found
	return found


class Handler:
	"""NVDA's module addonHandler, for one configuration folder."""

	AddonStateCategory = AddonStateCategory

	def __init__(self, folder, running, others=()):
		self.folder, self.running, self.others = folder, running, list(others)
		self.state, self.available = State(), {}
		os.makedirs(folder, exist_ok=True)
		handler = self

		class Addon:
			def __init__(self, path):
				self.path = path
				with open(os.path.join(path, "manifest.ini"), encoding="utf-8") as f:
					self.manifest = manifest(f.read())
				self.name = self.manifest["name"]

			installPath = property(lambda self: os.path.join(handler.folder, self.name))
			isInstalled = property(lambda self: os.path.exists(self.installPath))
			isPendingInstall = property(lambda self: os.path.exists(self.installPath + PENDING))
			isPendingRemove = property(lambda self: not self.isPendingInstall and self.name in handler.state["remove"])
			isDisabled = property(lambda self: self.name in handler.state["disabled"])
			isPendingDisable = property(lambda self: self.name in handler.state["disable"])

			def requestRemove(self):
				if self.isPendingInstall and not self.isInstalled:
					self.completeRemove()
					handler.state["install"].discard(self.name)
				else:
					handler.state["remove"].add(self.name)
					handler.state["disable"].discard(self.name)

			def completeRemove(self):
				handler.available.pop(self.path, None)
				shutil.rmtree(self.path)
				handler.state["disabled"].discard(self.name)
				handler.state["remove"].discard(self.name)

			def enable(self, should):
				if should:
					handler.state["disable"].discard(self.name) if self.name in handler.state["disable"] else handler.state["enable"].add(self.name)
				elif self.name in handler.state["enable"]:
					handler.state["enable"].discard(self.name)
				elif self.name not in handler.state["disabled"]:
					handler.state["disable"].add(self.name)
		self.Addon = Addon

		class AddonBundle:
			def __init__(self, path):
				self.path, self._installExceptions = path, []
				with zipfile.ZipFile(path) as z:
					self.manifest = manifest(z.read("manifest.ini").decode("utf-8"))
		self.AddonBundle = AddonBundle

	def initTranslation(self):
		pass

	def getAvailableAddons(self, refresh=False, filterFunc=None):
		return iter([*self.others, *self.available.values()])

	def installAddonBundle(self, bundle):
		target = os.path.join(self.folder, bundle.manifest["name"] + PENDING)
		with zipfile.ZipFile(bundle.path) as z:
			z.extractall(target)
		addon = self.available[target] = self.Addon(target)
		self.state["install"].add(addon.name)
		return addon

	def names(self):
		"""What NVDA's list of installed add-ons would hold: {name: version}."""
		return {addon.name: addon.manifest["version"] for addon in self.available.values()}

	def restart(self, plugin=object):
		"""NVDA's next start: the add-ons first, then their global plugins."""
		self.running.clear()
		for name in [name for name in sys.modules if name.startswith("globalPlugins.")]:
			del sys.modules[name]
		self.state["disabled"] |= self.state["disable"]
		self.state["disabled"] -= self.state["enable"]
		self.state["disable"].clear()
		self.state["enable"].clear()
		self.available = {}
		for entry in sorted(os.listdir(self.folder)):
			path = os.path.join(self.folder, entry)
			addon = self.Addon(path)
			if addon.name in self.state["remove"] and not path.endswith(PENDING):
				addon.completeRemove()
				continue
			if path.endswith(PENDING):
				os.replace(path, addon.installPath)
				self.state["install"].discard(addon.name)
				addon = self.Addon(addon.installPath)
			self.available[addon.path] = addon
		for addon in self.available.values():
			if addon.isDisabled:
				continue
			for file in sorted(os.listdir(os.path.join(addon.path, "globalPlugins"))):
				if not file.endswith(".py"):
					continue
				where = "globalPlugins." + file[:-3]
				spec = importlib.util.spec_from_file_location(where, os.path.join(addon.path, "globalPlugins", file))
				module = sys.modules[where] = importlib.util.module_from_spec(spec)
				spec.loader.exec_module(module)
				self.running.add(module.GlobalPlugin())
