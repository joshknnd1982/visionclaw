# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - what VisionClaw has made for the user and keeps between sessions:
# app helpers (hotkeys for one program that click or read an item found by name in the window's picture), and
# small add-ons written by the coder model, loaded into NVDA without a restart.

import functools
import importlib.util
import json
import os
import sys
import threading
import traceback

import api
import globalPluginHandler
import inputCore
import ui
import wx
from .vclog import log

import addonHandler

from .claw import dragcontrol, gamepad, host, match, microaddons, pointer
from .claw import safewrite
from .addoninstall import Installer

addonHandler.initTranslation()

CLICK, READ = "click", "read"
# How often an add-on is corrected by itself after failing, before it is turned off and the user is told.
MAX_AUTO_REPAIRS = 3


# The methods of a generated add-on that are guarded (Helpers._guard): what NVDA or a frame of claw/codeplan.py calls.
GUARDED = ("script_", "event_", "timer_", "start_", "menu_")
# What a generated add-on does once when NVDA has started (claw/codeplan.py, a frame registered on core.postNvdaStartup).
STARTING = "start_"


class Helpers:
	def __init__(self, plugin, folder):
		self._plugin = plugin
		self._path = os.path.join(folder, "helpers.json")
		self.store = microaddons.Store(os.path.join(folder, "addons"))
		# The same add-ons as NVDA has them: every one VisionClaw writes is installed in NVDA too.
		self.installer = Installer(self.store)
		self._lock = threading.Lock()
		# {program name: {normalized key: {"key", "action", "item"}}}
		self._bindings = {}
		self._loaded = {}
		# Add-ons that failed while running: what went wrong, and which are paused until they are corrected.
		self.errors = {}
		self._paused = set()
		# Whether NVDA has said that its start is done (core.postNvdaStartup, notified once from NVDA's core loop after
		# the global plugins were made; core.py of NVDA 2026.3.1). The add-ons VisionClaw starts a moment later
		# (loadEnabled) have missed it, so what they do at NVDA's start is run for them then, once.
		self._nvdaStarted = False
		try:
			import core
			core.postNvdaStartup.register(self._onNvdaStarted)
		except Exception:
			log.debugWarning("VisionClaw: NVDA's start could not be followed", exc_info=True)
		try:
			with open(self._path, encoding="utf-8") as f:
				data = json.load(f)
			if isinstance(data, dict):
				self._bindings = data
		except FileNotFoundError:
			pass
		except (OSError, ValueError):
			log.warning("VisionClaw: could not read the app helpers", exc_info=True)

	# --- App helpers ---

	@staticmethod
	def keyId(key):
		"""NVDA's own spelling of a key, like "kb:alt+nvda+1", or None if it is not a key. A button of a game
		controller, named in words, is kept as "pad:" and its name."""
		button = gamepad.buttonOf(key)
		if button is not None:
			return gamepad.identifier(button)
		from keyboardHandler import KeyboardInputGesture
		try:
			KeyboardInputGesture.fromName(key.strip().replace(" ", ""))
			return inputCore.normalizeGestureIdentifier("kb:" + key.strip().replace(" ", ""))
		except Exception:
			return None

	def _save(self):
		try:
			with safewrite.atomic(self._path, encoding="utf-8") as f:
				json.dump(self._bindings, f, indent=1)
		except OSError:
			log.warning("VisionClaw: could not save the app helpers", exc_info=True)

	def add(self, app, key, keyId, action, item):
		with self._lock:
			self._bindings.setdefault(app, {})[keyId] = {"key": key, "action": action, "item": item}
			self._save()
		self._keysChanged()

	def _onDisk(self):
		"""The helpers as the file holds them, read again from the disk; None where it cannot be read."""
		try:
			with open(self._path, encoding="utf-8") as f:
				data = json.load(f)
		except (OSError, ValueError):
			return None
		return data if isinstance(data, dict) else None

	def keptOnDisk(self, app, keyId):
		"""Looked at again after a helper was made: what the file of helpers holds for this key, or None."""
		found = (self._onDisk() or {}).get(app)
		return found.get(keyId) if isinstance(found, dict) else None

	def stillThere(self, name):
		"""Looked at again after a remove: whether the add-on's files, or a helper with this key in the file of helpers,
		are still on the disk."""
		ident = microaddons.slug(name)
		if self.store.meta(ident) is not None or os.path.isfile(self.store.path(ident)) or self.installer.where(ident) != "own":
			return True
		keyId = self.keyId(name)
		for bindings in (self._onDisk() or {}).values():
			for identifier, binding in (bindings.items() if isinstance(bindings, dict) else ()):
				if identifier == keyId or match.plain(str((binding or {}).get("key", ""))) == match.plain(name):
					return True
		return False

	def addBinding(self, app, keyId, binding):
		"""Keep a helper given as data. Used for controls that the arrow keys work."""
		with self._lock:
			self._bindings.setdefault(app, {})[keyId] = dict(binding)
			self._save()
		self._keysChanged()

	def binding(self, app, keyId):
		return self._bindings.get(app, {}).get(keyId) or {}

	def hasKeys(self):
		return bool(self._bindings)

	def keysOf(self, app):
		"""The keys of a program's helpers, as NVDA spells them."""
		return list(self._bindings.get(app) or ())

	def _keysChanged(self):
		if host.LINUX:
			from .onlinux import heldkeys
			wx.CallAfter(heldkeys.changed, self._plugin)

	def patch(self, app, keyId, values):
		"""Change what is kept of a helper, if it is still there."""
		with self._lock:
			kept = self._bindings.get(app, {}).get(keyId)
			if kept is None or all(kept.get(name) == value for name, value in values.items()):
				return
			kept.update(values)
			self._save()

	def scriptFor(self, gesture):
		"""The helper for a pressed key in the program in front, as a script, or None."""
		if not self._bindings:
			return None
		try:
			app = api.getForegroundObject().appModule.appName
		except Exception:
			return None
		bindings = self._bindings.get(app)
		if not bindings:
			return None
		for identifier in gesture.normalizedIdentifiers:
			binding = bindings.get(identifier)
			if binding is not None:
				if binding.get("action") == dragcontrol.ACTION:
					# A control kept for a website works only on that website; elsewhere the key is the program's.
					from . import controlkeys
					if binding.get("site") and controlkeys.siteNow() != binding["site"]:
						return None

					def script_controlHelper(gesture, binding=binding, identifier=identifier, app=app):
						self._plugin.controlKeys.takeSaved(app, identifier, binding)
					return script_controlHelper

				if binding.get("action") in (pointer.HOVER, pointer.HOLD) and binding.get("site"):
					from . import controlkeys
					if controlkeys.siteNow() != binding["site"]:
						return None

				def script_appHelper(gesture, binding=binding, identifier=identifier, app=app):
					if binding.get("action") == pointer.HOLD and self._plugin.pointerMode.letGo():
						return  # the second press of a hotkey that holds the mouse button down lets it go
					threading.Thread(
						target=self._run, args=(binding, app, identifier), name="visionClaw-helper", daemon=True).start()
				return script_appHelper
		return None

	def runPad(self, button):
		"""Run the helper that a button of the game controller has in the program in front. Returns whether it
		has one. Main thread."""
		class Press:
			normalizedIdentifiers = [gamepad.identifier(button)]
		found = self.scriptFor(Press())
		if found is None:
			return False
		found(None)
		return True

	def _place(self, binding, app, keyId):
		"""Where a hotkey's thing is on the screen now, as (point, name), for a hotkey that rests the pointer on
		it or holds it down. Raises LookupError with what to tell the user. Worker thread."""
		if binding.get("share") or binding.get("find"):
			# Found in an inspection: kept as a rule, a name in the picture, or a share of the window.
			from . import controlkeys, mousetools
			control = controlkeys.resolve(self._plugin, app, keyId, binding)
			box = mousetools._onMain(self._plugin.controlKeys._box)
			return dragcontrol.pointOf(control["share"], box), control.get("name") or binding.get("item") or ""
		result = self._plugin.clawScreen.items()
		index = match.best(binding["item"], self._plugin.clawScreen.names(result))
		if index is None:
			# Translators: Reported when an app helper's item is not in the window. {item} is its name.
			raise LookupError(_("{item} is not in this window right now.").format(item=binding["item"]))
		from . import mousetools
		point = mousetools._onMain(lambda: self._plugin.clawScreen.pointOf(result, result.items[index]))
		if point is None:
			raise LookupError(_("{item} is not in this window right now.").format(item=binding["item"]))
		return point, result.items[index]["text"]

	def _pointed(self, binding, app, keyId):
		"""A hotkey that rests the pointer on its thing and says what appears, or holds the mouse button down on
		it until the hotkey or Escape is pressed again."""
		from . import mousetools
		try:
			point, name = self._place(binding, app, keyId)
		except LookupError as e:
			wx.CallAfter(ui.message, str(e))
			return
		except Exception:
			log.error("VisionClaw: app helper failed", exc_info=True)
			wx.CallAfter(ui.message, _("VisionClaw could not read this window."))
			return
		mode = self._plugin.pointerMode
		if binding["action"] == pointer.HOLD:
			wx.CallAfter(mode.keepDown, point, name)
			return
		box = mousetools._onMain(mode._box)
		before, after = mousetools.rest(self._plugin._grab, box, point)
		found, text = mousetools.appearedText(before, after)
		# Translators: Spoken when a hotkey rested the mouse pointer on something and nothing new showed.
		wx.CallAfter(ui.message, text or (
			_("{name}: the window could not be looked at.").format(name=name) if found is None
			else _("{name}: something appeared, but no new text could be read.").format(name=name) if found
			else _("{name}: nothing appeared.").format(name=name)))

	def _run(self, binding, app="", keyId=""):
		"""Find the helper's item in the window as it looks now, and click or read it."""
		if binding.get("action") in (pointer.HOVER, pointer.HOLD):
			self._pointed(binding, app, keyId)
			return
		try:
			result = self._plugin.clawScreen.items()
		except Exception:
			log.error("VisionClaw: app helper failed", exc_info=True)
			# Translators: Reported when an app helper could not read the window.
			wx.CallAfter(ui.message, _("VisionClaw could not read this window."))
			return
		names = self._plugin.clawScreen.names(result)
		index = match.best(binding["item"], names)
		if index is None:
			# Translators: Reported when an app helper's item is not in the window. {item} is its name.
			wx.CallAfter(ui.message, _("{item} is not in this window right now.").format(item=binding["item"]))
			return
		item = result.items[index]
		if binding["action"] != READ:
			# click, double click or right click, as the helper was made
			wx.CallAfter(self._plugin.clawScreen.click, result, item, binding["action"])
			wx.CallAfter(ui.message, item["text"])
		else:
			following = result.items[index + 1]["text"] if index + 1 < len(result.items) else ""
			wx.CallAfter(ui.message, f"{item['text']} {following}".strip())

	# --- Add-ons written by the coder model ---

	def runningNow(self, name, source=None):
		"""Looked at again after an add-on was turned on: (whether it runs in NVDA now, whether its file on the disk holds
		source; True where no source is given). Main thread."""
		ident = microaddons.slug(name)
		instance = self._loaded.get(ident)
		runs = instance is not None and ident not in self._paused and any(
			plugin is instance for plugin in globalPluginHandler.runningPlugins)
		return runs, source is None or self.store.source(ident) == source

	def loadAddon(self, name):
		"""Check and start a stored add-on. Must be called on NVDA's main thread. Raises if it cannot start."""
		ident = microaddons.slug(name)
		source = self.store.source(ident)
		if source is None:
			raise LookupError(f"There is no add-on called {name}.")
		problems = microaddons.check(source)
		if problems:
			raise ValueError(" ".join(problems))
		self.unloadAddon(ident)
		# Under the name NVDA gives it once it is installed, so that a key the user changes in Input Gestures stays theirs.
		where = "globalPlugins." + microaddons.packageName(ident)
		spec = importlib.util.spec_from_file_location(where, self.store.path(ident))
		module = importlib.util.module_from_spec(spec)
		sys.modules[where] = module
		try:
			spec.loader.exec_module(module)
		except BaseException:
			sys.modules.pop(where, None)
			raise
		return self._start(module, ident)

	def _nvdas(self, ident):
		"""The running instance that NVDA itself started of an add-on it has installed, or None."""
		where = "globalPlugins." + microaddons.packageName(ident)
		mine = self._loaded.get(ident)
		return next((plugin for plugin in list(globalPluginHandler.runningPlugins) if type(plugin).__module__ == where and plugin is not mine), None)

	def _stop(self, instance):
		running = globalPluginHandler.runningPlugins
		try:
			running.discard(instance) if hasattr(running, "discard") else running.remove(instance)
		except (KeyError, ValueError):
			pass
		try:
			instance.terminate()
		except Exception:
			log.debugWarning("VisionClaw: an add-on did not stop cleanly", exc_info=True)

	def _takeOver(self, ident):
		"""An add-on NVDA started is started again behind VisionClaw's guard, so that an error in it is still caught and
		corrected. The same module, so that everything NVDA knows of it stays true."""
		instance = self._nvdas(ident)
		module = sys.modules[type(instance).__module__]
		self._stop(instance)
		return self._start(module, ident)

	def install(self, name):
		"""Pack a stored add-on and install it in NVDA. Main thread. Returns "" or why it could not be done."""
		return self.installer.install(microaddons.slug(name))

	def _start(self, module, ident):
		self._guard(module.GlobalPlugin, ident)
		# A class of NVDA's controls the add-on adds (an overlay class, claw/codeplan.py): its own key commands and events
		# are guarded too, and never what it has from NVDA's own classes.
		for value in list(vars(module).values()):
			if isinstance(value, type) and value is not module.GlobalPlugin and value.__module__ == module.__name__:
				self._guard(value, ident, owner=value)
		self._paused.discard(ident)
		instance = module.GlobalPlugin()
		running = globalPluginHandler.runningPlugins
		running.add(instance) if hasattr(running, "add") else running.append(instance)
		self._loaded[ident] = instance
		self.store.setEnabled(ident, True)
		return instance

	def _guard(self, cls, ident, owner=None):
		"""Put a guard around every key command and event of a generated add-on, so that an error in it never
		reaches NVDA: the error is caught and kept, NVDA's own handling still runs, the add-on is paused, and
		VisionClaw is told so the models can debug it. owner: a class of NVDA's controls the add-on adds; only the
		methods it defines itself are guarded."""
		for name in (list(vars(cls)) if owner is not None else dir(cls)):
			original = getattr(cls, name)
			# Key commands, events, and the methods the frames of claw/codeplan.py run by themselves: a timer's, what is
			# done at NVDA's start, an item of the Tools menu.
			if name.startswith(GUARDED) and callable(original):
				setattr(cls, name, self._guarded(original, ident, name, owner))

	def _nvdaOwn(self, owner, instance, name, args, kwargs):
		"""NVDA's own event of a control whose class the add-on added: the same event of the class after it."""
		try:
			own = getattr(super(owner, instance), name, None)
			if own is not None:
				return own(*args, **kwargs)
		except Exception:
			log.debugWarning(f"VisionClaw: NVDA's own {name} failed after an add-on's", exc_info=True)
		return None

	def _guarded(self, original, ident, name, owner=None):
		isEvent = name.startswith("event_")
		if owner is not None and isEvent:
			# An event of a class of NVDA's controls: NVDA calls it last, with no next handler (eventHandler.py of NVDA
			# 2026.3.1). Paused, NVDA's own event of the control runs in its place; failed, it runs after the error, so
			# that NVDA still says what it would have said (once more, where the add-on's code had already called it).
			@functools.wraps(original)
			def guardedOfObject(instance, *args, **kwargs):
				if ident in self._paused:
					return self._nvdaOwn(owner, instance, name, args, kwargs)
				try:
					return original(instance, *args, **kwargs)
				except Exception as e:
					self._failed(ident, name, e, traceback.format_exc())
					self._nvdaOwn(owner, instance, name, args, kwargs)
					return None
			return guardedOfObject

		@functools.wraps(original)
		def guarded(instance, *args, **kwargs):
			nextHandler = args[1] if isEvent and len(args) > 1 and callable(args[1]) else None
			passedOn = []
			if nextHandler is not None:
				def once():
					passedOn.append(True)
					nextHandler()
				args = (args[0], once) + args[2:]
			if ident in self._paused:
				if nextHandler is not None:
					nextHandler()
				return None
			try:
				return original(instance, *args, **kwargs)
			except Exception as e:
				self._failed(ident, name, e, traceback.format_exc())
				# A failed event handler must not swallow the event: NVDA and other add-ons still get it.
				if nextHandler is not None and not passedOn:
					nextHandler()
				return None
		return guarded

	def _failed(self, ident, where, error, trace):
		first = ident not in self._paused
		self._paused.add(ident)
		entries = self.errors.setdefault(ident, [])
		entries.append({"where": where, "error": f"{type(error).__name__}: {error}", "trace": trace[-1500:]})
		del entries[:-5]
		log.error(f"VisionClaw: the add-on {ident} failed in {where}: {error}")
		if first:
			self._plugin.onAddonFailed(ident)

	def turnOff(self, name):
		"""Stop an add-on and keep it off after a restart. Main thread."""
		self.unloadAddon(name)
		self.store.setEnabled(microaddons.slug(name), False)
		self.installer.disable(microaddons.slug(name))

	def unloadAddon(self, name):
		ident = microaddons.slug(name)
		# One that NVDA started itself, before VisionClaw took it over, is the same add-on.
		found = [instance for instance in (self._loaded.pop(ident, None), self._nvdas(ident)) if instance is not None]
		for instance in found:
			self._stop(instance)
		return bool(found)

	def loadEnabled(self):
		"""Start the add-ons that were on when NVDA last ran."""
		for meta in self.store.list():
			ident = meta["name"]
			started = self._nvdas(ident) is not None
			if self.installer.disabled(ident) or self.installer.takenOut(ident):
				# Turned off, or removed, by the user in NVDA's Add-on Store: what they did there counts.
				self.unloadAddon(ident)
				self.store.setEnabled(ident, False)
			elif meta.get("enabled") or started:
				try:
					instance = self._takeOver(ident) if started and self.installer.same(ident) else self.loadAddon(ident)
				except Exception as e:
					# An add-on that no longer starts, for example after an NVDA update, is debugged like one
					# that fails while running.
					self._failed(ident, "starting", e, traceback.format_exc())
					continue
				# One that NVDA started has done what it does at NVDA's start already.
				if self._nvdaStarted and not started:
					self._runStart(instance)

	def _onNvdaStarted(self):
		self._nvdaStarted = True

	def _runStart(self, instance):
		"""Run what a generated add-on does once when NVDA has started, for an add-on started after NVDA said its start
		was done. Each of these methods is guarded like the add-on's other methods (_guard)."""
		for name in dir(type(instance)):
			if name.startswith(STARTING):
				method = getattr(instance, name, None)
				if callable(method):
					method()

	def terminate(self):
		try:
			import core
			core.postNvdaStartup.unregister(self._onNvdaStarted)
		except Exception:
			pass
		for name in list(self._loaded):
			self.unloadAddon(name)

	# --- Both ---

	def appLines(self, app):
		"""The hotkeys VisionClaw made for one program, as sentences."""
		lines = []
		for binding in dict(self._bindings.get(app, {})).values():
			if binding.get("action") == dragcontrol.ACTION:
				lines.append(f"{dragcontrol.describe(binding)}.")
			else:
				lines.append(f"{binding['key']} does {binding['action']} \"{binding['item']}\".")
		return lines

	def listText(self):
		lines = []
		for app, bindings in sorted(self._bindings.items()):
			for binding in bindings.values():
				if binding.get("action") == dragcontrol.ACTION:
					lines.append(f"App helper in {app}: {dragcontrol.describe(binding)}.")
					continue
				lines.append(f"App helper in {app}: {binding['key']} does {binding['action']} \"{binding['item']}\".")
		for meta in self.store.list():
			state = "on" if meta["name"] in self._loaded else "off"
			keys = microaddons.gestures(self.store.source(meta["name"]) or "")
			keyText = " Keys: " + ", ".join(k for k, _d in keys) + "." if keys else ""
			title = meta.get("title") or meta["name"]
			lines.append(f"Add-on {title} ({state}): {str(meta.get('purpose', '')).rstrip('.')}.{keyText} {microaddons.whereText(title, self.installer.where(meta['name']), state == 'on')}")
		return "\n".join(lines)

	def madeNames(self):
		"""What VisionClaw made, as the words a user names it by, each with the name remove takes: an add-on by its name,
		an app helper by its key and by the item it works. For the check before a removal (nvdatools.helperChosen)."""
		made = []
		for bindings in self._bindings.values():
			for binding in bindings.values():
				key = str(binding.get("key", "") or "")
				if not key:
					continue
				made.append((key, key))
				if binding.get("item"):
					made.append((str(binding["item"]), key))
		for meta in self.store.list():
			made.append((meta["name"], meta["name"]))
		return made

	def remove(self, name):
		"""Remove an add-on by name, or an app helper by its key. Main thread. Returns whether one was found."""
		ident = microaddons.slug(name)
		if self.store.meta(ident) is not None:
			self.unloadAddon(ident)
			self.installer.remove(ident)
			return self.store.remove(ident)
		keyId = self.keyId(name)
		with self._lock:
			for app, bindings in list(self._bindings.items()):
				for identifier, binding in list(bindings.items()):
					if identifier == keyId or match.plain(binding["key"]) == match.plain(name):
						del bindings[identifier]
						if not bindings:
							del self._bindings[app]
						self._save()
						self._keysChanged()
						return True
		return False

	def export(self, name, folder):
		return self.store.package(name, folder)
