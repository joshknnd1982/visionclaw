# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Stand-ins for the NVDA modules a small generated add-on uses, which write down what the add-on did: what it said,
how it beeped, which keys it passed on. A generated add-on is run against them to see whether it does what was asked,
without NVDA. Used by tests/test_codeplan.py and tests/live_codeplan.py.
"""
import ast
import re
import sys
import types

def _roles():
	"""Every kind of control NVDA has: the list tests/test_working.py read from the installed NVDA's controlTypes.Role."""
	import re
	import os
	text = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_working.py"), encoding="utf-8").read()
	block = text[text.index("NVDA_ROLES = ("):]
	block = block[:block.index(").split()")]
	return tuple(re.findall(r"[A-Z][A-Z_0-9]+", block.split("(", 1)[1]))


ROLES = _roles()
STATES = ("CHECKED", "PRESSED", "SELECTED", "EXPANDED", "COLLAPSED", "UNAVAILABLE", "BUSY", "FOCUSED", "READONLY")


def control(name="OK", role="BUTTON", app="notepad", states=(), value=None):
	"""A control as an add-on sees it."""
	# What NVDA's controls have (NVDAObjects), so that an add-on is judged by what it does, not by a stand-in's gaps.
	return types.SimpleNamespace(name=name, role=role, states=set(states), value=value, description="",
		appModule=types.SimpleNamespace(appName=app, productName=app, appModuleName=app), windowClassName="Edit",
		windowControlID=15, windowHandle=1, windowText=name, processID=1, parent=None, children=[], childCount=0,
		next=None, previous=None, firstChild=None, lastChild=None, location=(0, 0, 100, 20), keyboardShortcut="",
		roleText=None, isFocusable=True, hasFocus=True, indexInParent=0, positionInfo={})


class Action:
	"""core.postNvdaStartup as NVDA 2026.3.1 has it (extensionPoints.Action): handlers are registered, unregistered,
	and notified; an error in one is written down and the others still run, as NVDA's notify does."""

	def __init__(self, fake):
		self.fake, self.handlers = fake, []

	def register(self, handler):
		self.handlers.append(handler)

	def unregister(self, handler):
		self.handlers = [known for known in self.handlers if known != handler]

	def notify(self, **kwargs):
		for handler in list(self.handlers):
			try:
				handler()
			except Exception as e:
				self.fake.errors.append(f"{type(e).__name__}: {e}")


class Timer:
	"""wx.PyTimer: started with a number of milliseconds, once or again and again, stopped. Nothing waits: the test
	says when the time has come (fire)."""

	def __init__(self, fake, notify=None):
		self.fake, self.notify, self.ms, self.oneShot, self.running = fake, notify, None, False, False
		fake.timers.append(self)

	def Start(self, milliseconds=-1, oneShot=False):
		self.ms, self.oneShot, self.running = milliseconds, bool(oneShot), True
		return True

	def Stop(self):
		self.running = False

	def IsRunning(self):
		return self.running

	def fire(self):
		"""What wx does when the time has come. Returns False when the timer is not running."""
		if not self.running:
			return False
		if self.oneShot:
			self.running = False
		self.notify()
		return True


class MenuItem:
	def __init__(self, menu, ident, label):
		self.Id, self.label, self.menu, self.destroyed = ident, label, menu, False

	def GetItemLabelText(self):
		return self.label

	def Destroy(self):
		self.destroyed = True


class Menu:
	"""NVDA's Tools menu (gui.mainFrame.sysTrayIcon.toolsMenu, a wx.Menu): items appended and removed by their id."""

	def __init__(self):
		self.items, self._next = [], 1000

	def Append(self, ident, item="", helpString="", kind=0):
		if ident == -1:
			self._next += 1
			ident = self._next
		entry = MenuItem(self, ident, item)
		self.items.append(entry)
		return entry

	def Remove(self, ident):
		for entry in self.items:
			if entry.Id == ident:
				self.items.remove(entry)
				return entry
		raise LookupError(f"No menu item {ident}")

	def labels(self):
		return [entry.label for entry in self.items]


class Control:
	"""A check box or a text field of a settings panel (wx.CheckBox, wx.TextCtrl)."""

	def __init__(self, parent=None, label="", value=None, **keywords):
		self.label, self.value = label, value
		if parent is not None and hasattr(parent, "controls"):
			parent.controls.append(self)

	def SetValue(self, value):
		self.value = value

	def GetValue(self):
		return self.value


class Conf(dict):
	"""config.conf: sections made from their spec when first asked for, with the defaults the spec names."""

	def __init__(self):
		super().__init__()
		self.spec = {}

	def __missing__(self, section):
		if section not in self.spec:
			raise KeyError(section)
		values = {}
		for key, rule in self.spec[section].items():
			found = re.search(r"default\s*=\s*(\"[^\"]*\"|'[^']*'|[^,)]+)", rule)
			text = found.group(1).strip() if found else ""
			if rule.startswith("boolean"):
				values[key] = text == "True"
			elif rule.startswith("integer"):
				values[key] = int(text or 0)
			else:
				values[key] = text.strip("\"'")
		self[section] = values
		return values


# NVDA's own event methods of NVDAObjects.NVDAObject in NVDA 2026.3.1 (NVDAObjects/__init__.py): what an overlay
# class's event calls with super(). (event name, its arguments after self)
OWN_EVENTS = (("liveRegionChange", ()), ("typedCharacter", ("ch",)), ("selection", ()), ("stateChange", ()),
	("focusEntered", ()), ("gainFocus", ()), ("loseFocus", ()), ("focusExited", ()), ("foreground", ()),
	("valueChange", ()), ("nameChange", ()), ("descriptionChange", ()), ("caret", ()))


class Fake:
	"""What an add-on did, and the modules it is given."""

	def __init__(self, focus=None, foreground=None):
		self.said, self.beeps, self.sent, self.spoken = [], [], [], []
		self.focus = focus or control()
		self.foreground = foreground or control("Inbox - Mail", "WINDOW", self.focus.appModule.appName)
		# What the frames of VisionClaw's add-ons use: timers, NVDA's start, the Tools menu, NVDA's settings, calls
		# put off for later (core.callLater), NVDA's own event methods run by an overlay class, errors NVDA logged.
		self.timers, self.later, self.own, self.errors, self.bound = [], [], [], [], {}
		self.started = Action(self)
		self.toolsMenu = Menu()
		self.categories = []
		self.conf = Conf()

	def runLater(self):
		"""Run what was put off for later (core.callLater), in the order it was put off."""
		waiting, self.later = self.later, []
		for _ms, function, args, keywords in waiting:
			function(*args, **keywords)
		return len(waiting)

	def choose(self, label):
		"""Choose an item of the Tools menu by its label, as NVDA's menu does: its handler gets a menu event."""
		for entry in self.toolsMenu.items:
			if entry.label == label and entry.Id in self.bound:
				self.bound[entry.Id](types.SimpleNamespace(Id=entry.Id))
				return True
		return False

	def modules(self):
		"""NVDA's modules as the add-on sees them; made once, so that a class the add-on keeps is the one asked about."""
		if getattr(self, "_modules", None) is None:
			self._modules = self._make()
		return self._modules

	def _make(self):
		fake = self
		base = types.ModuleType("globalPluginHandler")
		base.GlobalPlugin = type("GlobalPlugin", (), {"__init__": lambda self: None, "terminate": lambda self: None})
		core = types.ModuleType("core")
		core.postNvdaStartup = fake.started
		core.callLater = lambda delay, function, *args, **keywords: fake.later.append((delay, function, args, keywords))
		wx = types.ModuleType("wx")
		wx.ID_ANY, wx.EVT_MENU = -1, "EVT_MENU"
		wx.PyTimer = lambda notify: Timer(fake, notify)
		wx.CheckBox = lambda parent=None, label="", **keywords: Control(parent, label, False)
		wx.TextCtrl = lambda parent=None, **keywords: Control(parent, keywords.get("label", ""), "")
		wx.CallAfter = lambda function, *args, **keywords: function(*args, **keywords)
		gui = types.ModuleType("gui")

		class SettingsPanel:
			"""gui.settingsDialogs.SettingsPanel: made with its parent, which makes its settings at once."""
			title = ""

			def __init__(self, parent=None):
				self.controls = []
				self.makeSettings(types.SimpleNamespace())

		class BoxSizerHelper:
			def __init__(self, parent, sizer=None, **keywords):
				self.parent = parent

			def addItem(self, item, **keywords):
				return item

			def addLabeledControl(self, labelText, wxCtrlClass, **keywords):
				made = wxCtrlClass(self.parent, **keywords)
				made.label = labelText
				return made

		gui.settingsDialogs = types.SimpleNamespace(SettingsPanel=SettingsPanel,
			NVDASettingsDialog=types.SimpleNamespace(categoryClasses=fake.categories))
		gui.guiHelper = types.SimpleNamespace(BoxSizerHelper=BoxSizerHelper)
		gui.mainFrame = types.SimpleNamespace(sysTrayIcon=types.SimpleNamespace(toolsMenu=fake.toolsMenu,
			Bind=lambda event, handler, source=None, **keywords: fake.bound.__setitem__(source.Id, handler)))
		config = types.ModuleType("config")
		config.conf = fake.conf

		def ownEvent(name):
			def method(self, *args, **keywords):
				fake.own.append(name)
			method.__name__ = f"event_{name}"
			return method

		objects = types.ModuleType("NVDAObjects")
		objects.NVDAObject = type("NVDAObject", (), {f"event_{name}": ownEvent(name) for name, _args in OWN_EVENTS})
		ui = types.ModuleType("ui")
		ui.message = lambda text, *a, **k: fake.said.append(str(text))
		tones = types.ModuleType("tones")
		tones.beep = lambda frequency, length, *a, **k: fake.beeps.append(frequency)
		api = types.ModuleType("api")
		api.getFocusObject = lambda: fake.focus
		api.getNavigatorObject = lambda: fake.focus
		api.getForegroundObject = lambda: fake.foreground
		api.getClipData = lambda: "clipboard text"
		controlTypes = types.ModuleType("controlTypes")
		controlTypes.Role = types.SimpleNamespace(**{name: name for name in ROLES})
		controlTypes.State = types.SimpleNamespace(**{name: name for name in STATES})
		controlTypes.ROLE_BUTTON, controlTypes.ROLE_LINK = "BUTTON", "LINK"
		scriptHandler = types.ModuleType("scriptHandler")
		scriptHandler.script = lambda *a, **keys: (lambda fn: fn)
		speech = types.ModuleType("speech")
		speech.speakMessage = lambda text, *a, **k: fake.said.append(str(text))
		speech.speak = lambda seq, *a, **k: fake.said.append(" ".join(str(x) for x in seq))
		speech.speakText = speech.speakMessage
		speech.cancelSpeech = lambda: None
		braille = types.ModuleType("braille")
		braille.handler = types.SimpleNamespace(message=lambda text: fake.spoken.append(str(text)))
		return {"globalPluginHandler": base, "ui": ui, "tones": tones, "api": api, "controlTypes": controlTypes,
			"scriptHandler": scriptHandler, "speech": speech, "braille": braille, "core": core, "wx": wx, "gui": gui,
			"config": config, "NVDAObjects": objects}


def load(source, fake):
	"""The add-on made from source, with NVDA's modules stood in for. Raises what the add-on raises when it is made."""
	saved = {name: sys.modules.get(name) for name in fake.modules()}
	sys.modules.update(fake.modules())
	try:
		space = {"__name__": "generated"}
		exec(compile(source, "addon", "exec"), space)
		return space["GlobalPlugin"]()
	finally:
		for name, module in saved.items():
			if module is None:
				sys.modules.pop(name, None)
			else:
				sys.modules[name] = module


def scripts(source):
	"""The key commands of an add-on: {key in lower case, without "kb:": method name}."""
	found = {}
	for node in ast.walk(ast.parse(source)):
		if isinstance(node, ast.FunctionDef):
			for decorator in node.decorator_list:
				if isinstance(decorator, ast.Call):
					for keyword in decorator.keywords:
						if keyword.arg == "gesture" and isinstance(keyword.value, ast.Constant):
							found[str(keyword.value.value).lower().replace("kb:", "")] = node.name
	return found


def press(plugin, source, key, fake):
	"""Press a key of the add-on. Returns False when the add-on has no such key."""
	name = scripts(source).get(key.lower().replace("kb:", ""))
	if name is None:
		return False
	getattr(plugin, name)(types.SimpleNamespace(send=lambda: fake.sent.append(key)))
	return True


def event(plugin, name, obj, fake, **extra):
	"""Send an event to the add-on. Returns how often NVDA was passed the event on, or None when it has no such event."""
	method = getattr(plugin, f"event_{name}", None)
	if method is None:
		return None
	passed = []
	method(obj, lambda: passed.append(1), **extra)
	return len(passed)


def overlaid(plugin, obj, fake):
	"""The control as NVDA makes it with the add-on running: the overlay classes the add-on chooses (its
	chooseNVDAObjectOverlayClasses) put in front of NVDA's own class, as NVDAObjects/__init__.py of NVDA 2026.3.1 does,
	with the control's facts. None when the add-on chose no class for it."""
	base = fake.modules()["NVDAObjects"].NVDAObject
	choose = getattr(type(plugin), "chooseNVDAObjectOverlayClasses", None)
	if choose is None:
		return None
	clsList = [base]
	choose(plugin, obj, clsList)
	if clsList == [base]:
		return None
	cls = type("Overlaid", tuple(dict.fromkeys(clsList)), {})
	made = cls.__new__(cls)
	made.__dict__.update(vars(obj))
	return made


def objectEvent(made, name, fake, **extra):
	"""Send an event to a control made with an overlay class, as NVDA does at its last step (no next handler).
	Returns how often NVDA's own event method ran, or None when the control has no such event."""
	method = getattr(made, f"event_{name}", None)
	if method is None:
		return None
	before = fake.own.count(name)
	method(**extra)
	return fake.own.count(name) - before
