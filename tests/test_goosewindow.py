# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Goose's own window: the plain code of claw/goosewindow.py on the windows of the real Goose 1.64.0 as they were read
through IAccessible2 (tests/goosewindow.json, written by tests/live_goosewindow.py --write), and the app module
addon/appModules/goose.py against stand-ins for NVDA. Goose is not started and nothing is pressed."""
import importlib.util
import os
import sys
import time
import types
from enum import IntEnum

import goosewindowstandin as S
import harness

W = S.W
windows = S.windows()


def named(window, was):
	"""What plain code gives the controls of a window that are called `was`."""
	return [W.nameOf(part) for part in S.every(windows[window]) if part.role in W.ENTRIES + W.TOGGLES + (W.BUTTON, W.MENUBUTTON) and part.name == was]


def look(window):
	return W.Look(windows[window])


def testNames():
	count = 0
	for name, root in windows.items():
		for part in S.every(root):
			if part.role in W.ENTRIES + W.TOGGLES + (W.BUTTON, W.MENUBUTTON) and not part.name:
				count += 1
				assert W.nameOf(part)[0], (name, part.klass)
	assert count > 60, count
	assert named("home", "") == [("Attach a file", "")] and named("answer", "") == [("Diagnostics", ""), ("Attach a file", "")]
	assert [n for n, _more in named("settingsApp", "")] == ["Task completion notifications", "Menu bar icon", "Prevent Sleep", "Cost Tracking", "Anonymous usage data"]
	assert [n for n, _more in named("settingsChat", "")][:5] == ["Autonomous", "Permission rules for Manual", "Manual", "Permission rules for Smart", "Smart"]
	assert [n for n, _more in named("switchModels", "")] == ["Provider", "Model"]
	assert [n for n, _more in named("schedulesNew", "")] == ["Schedule, Every", "Schedule, hour", "Schedule, minute", "Schedule, AM or PM"], named("schedulesNew", "")
	assert named("settingsPrompts", "Edit")[0] == ("", "system.md") and ("", "New Chat") in named("settingsKeyboard", "Change")
	assert named("permission", "Tool status: success Shell command: echo hello") == [("", "not run yet, waiting for your permission")]
	assert named("recipesNew", "") == [("Close", "")] and named("apps", "") == [("Download Clock", "")]
	assert named("extensionNew", "Enter extension name...") == [("Extension Name", "")]
	# What Goose names itself is left as it is.
	for window, name in (("home", "New Chat"), ("sessions", "Import Session"), ("permission", "Allow Once"), ("permission", "Deny"),
			("recipesNew", "Title *"), ("diagnostics", "Cancel"), ("settingsModels", "Switch models"), ("sessions", "Include ACP sessions")):
		found = named(window, name)
		assert found and all(pair == ("", "") for pair in found), (window, name, found)
	boxes = [part for part in S.every(windows["switchModels"]) if part.role == W.COMBO]
	assert [W.valueOf(box) for box in boxes] == ["VisionClaw's model on this computer", "made-up"]


def testLooks():
	first = look("first")
	assert sum(W.clickRole(part.klass) for part in S.every(windows["first"])) == 2 and first.box is None
	assert "Welcome to goose" in W.stateText(first)
	assert look("home").box is not None and W.stateText(look("home")).startswith("Goose is ready.")
	assert not look("answer").busy and look("running").busy and look("running").stop is not None and not look("stopped").busy
	tool, answers = look("permission").question()
	assert [a.name for a in answers] == ["Allow Once", "Always Allow", "Deny"] and "echo hello" in W._toolWords(tool)
	assert look("denied").question() is None
	assert W.overlayTitle(look("diagnostics").overlay) == "Report a Problem" and W.firstControl(look("diagnostics").overlay).name == "Cancel"
	assert W.firstControl(look("rename").overlay).role == W.FIELD and look("home").overlay is None
	assert W.suggestion(look("list").suggestions).startswith("clear") and W.suggestion(look("list2").suggestions).startswith("compact")
	assert W.chatName(look("sessions").chats[0]).startswith("New Chat") and look("extensionNew").dialog is not None


def testQuickLook():
	"""A quick look sees the same news as a whole one."""
	for name, root in windows.items():
		whole, quick = W.Look(root), W.Look(root, whole=False)
		for fact in ("box", "status", "overlay", "suggestions", "stop", "dialog"):
			assert (getattr(whole, fact) is None) == (getattr(quick, fact) is None), (name, fact)
		assert whole.title == quick.title and [m.id for m in whole.messages[-W.LAST:]] == [m.id for m in quick.messages], name
		assert (whole.question() is None) == (quick.question() is None)


def testReading():
	answer = "Goose: A heading\nHere is the answer.\none\ntwo\nCode: print('hi')\nThat is all."
	assert W.readBack(look("answer"), 0) == answer
	assert W.readBack(look("answer"), 1) == "You: Tell me something" and W.readBack(look("answer"), 2) == "That was the first message shown."
	assert W.readBack(look("home"), 0) == "This chat has no messages yet."
	assert W.attributes(r"tag:div;class:a\:b\;c;x:;") == {"tag": "div", "class": "a:b;c", "x": ""}


def testWatch():
	# An old conversation is not read out, and nothing is said twice.
	watch = W.Watch()
	assert watch.news(look("answer")) == [] and watch.news(look("answer")) == []
	watch = W.Watch()
	watch.news(look("home"))
	said = watch.news(look("answer"))
	assert [text for _kind, text in said][:2] == ["A heading", "Here is the answer."] and watch.news(look("answer")) == []
	said = watch.news(look("permission"))
	assert [kind for kind, _text in said] == ["answer", "question"] and "echo hello" in said[1][1] and "Alt+2" in said[1][1], said
	assert watch.news(look("permission")) == []
	said = watch.news(look("denied"))
	assert said[-1] == ("done", "Goose has finished.")
	# The answers left out where the user turned them off; questions never.
	quiet = W.Watch()
	quiet.news(look("home"), answers=False)
	assert [kind for kind, _text in quiet.news(look("permission"), answers=False)] == ["question"]
	watch.news(look("answer"))
	assert ("window", "Dialog: Report a Problem") in watch.news(look("diagnostics"))
	assert any(kind == "item" and text.startswith("clear") for kind, text in watch.news(look("list")))
	assert any(kind == "item" and text.startswith("compact") for kind, text in watch.news(look("list2")))
	assert ("page", "Chat history") in watch.news(look("sessions"))
	# While Goose still writes, a piece that may be half a sentence waits.
	class Part:
		def __init__(self, texts):
			self.id, self.klass, self.texts = "m", "relative mt-4 assistant", texts
	kept, W.blocks = W.blocks, lambda message: [("p", text) for text in message.texts]
	try:
		class Now:
			overlay = suggestions = None
			title = ""

			def __init__(self, busy, texts):
				self.busy, self.messages = busy, [Part(texts)] if texts else []

			def question(self):
				return None
		watch = W.Watch()
		watch.news(Now(False, []))
		assert watch.news(Now(True, ["One."])) == [] and watch.news(Now(True, ["One.", "Tw"])) == [("answer", "One.")]
		assert watch.news(Now(False, ["One.", "Two."])) == [("answer", "Two."), ("done", "Goose has finished.")]
	finally:
		W.blocks = kept


def testNothingWrong():
	class Bad(W.Node):
		def _fact(self, which):
			raise OSError("gone")
	bad = Bad()
	assert bad.name == "" and bad.role == 0 and bad.children == [] and W.nameOf(bad) == ("", "")
	W.Watch().news(W.Look(bad))


def testQuickNavigation():
	"""The class names NVDA is given for quick navigation find what they should, and only that."""
	for name, root in windows.items():
		for part in S.every(root):
			if any(words in part.klass for words in W.CLICK_WORDS):
				assert part.role == W.SECTION, (name, part.role, part.klass)
			assert bool(W.whose(part.klass)) == any(words in part.klass for words in W.MESSAGE_WORDS), part.klass


# --- The app module against stand-ins for NVDA ---

def module(name, **facts):
	made = sys.modules.get(name) or types.ModuleType(name)
	made.__dict__.update(facts)
	sys.modules[name] = made
	if "." in name:
		setattr(module(name.rsplit(".", 1)[0]), name.rsplit(".", 1)[1], made)
	return made


class Auto(type):
	"""NVDA's automatic properties: _get_name gives name."""

	def __new__(kind, name, bases, facts):
		made = super().__new__(kind, name, bases, facts)
		for key in facts:
			if key.startswith("_get_"):
				setattr(made, key[5:], property(facts[key]))
		return made


class Named(IntEnum):
	@property
	def displayString(self):
		return self.name.lower()


Role = Named("Role", "UNKNOWN GROUPING SECTION BUTTON DIALOG REGION EDITABLETEXT COMBOBOX SPINBUTTON SWITCH RADIOBUTTON CHECKBOX TOGGLEBUTTON MENUBUTTON DOCUMENT HEADING")
State = IntEnum("State", "CLICKABLE SELECTED FOCUSABLE")
ROLES = {W.SECTION: Role.SECTION, W.BUTTON: Role.BUTTON, W.FIELD: Role.EDITABLETEXT, W.COMBO: Role.COMBOBOX, W.SWITCH: Role.SWITCH, W.RADIO: Role.RADIOBUTTON}
spoken, later = [], []


class Ia2Web(metaclass=Auto):
	windowHandle = 77

	def __init__(self, node):
		self.IAccessibleObject = node
		self.IA2Attributes = node.attrs
		self.appModule = None

	def _get_role(self):
		return ROLES.get(self.IAccessibleObject.role, Role.UNKNOWN)

	def _get_name(self):
		return self.IAccessibleObject.name

	def _get_value(self):
		return self.IAccessibleObject.value

	def _get_states(self):
		return set()

	def _get_roleText(self):
		return None

	def event_typedCharacter(self, ch):
		pass


class Page:
	class TextInfo:
		def __init__(self, obj):
			self.obj = obj

		def _normalizeControlField(self, attrs):
			return attrs

	def _searchableAttribsForNodeType(self, nodeType):
		return {"button": {"role": [1]}, "landmark": [{"role": [2]}]}.get(nodeType)


class Document(Ia2Web):
	def _get_treeInterceptorClass(self):
		return Page


class Module:
	sleepMode = False

	def __init__(self, *args, **kwargs):
		pass

	def terminate(self):
		pass


class Timer:
	def __init__(self, wait, call):
		self.wait, self.call = wait, call
		later.append(self)

	def Stop(self):
		later.remove(self)


def load():
	import builtins
	builtins._ = lambda text: text
	settings = {"visionClaw": {"gooseSpeaks": True}}
	module("addonHandler", initTranslation=lambda: None)
	module("appModuleHandler", AppModule=Module)
	module("config", conf=settings)
	module("controlTypes", Role=Role, State=State)
	module("core", callLater=lambda wait, call, *args: later.append((wait, call, args)))
	module("gui")
	module("IAccessibleHandler", accessibleObjectFromEvent=lambda *args: None, normalizeIAccessible=None)
	module("speech.priorities", Spri=types.SimpleNamespace(NEXT="next"))
	module("ui", message=lambda text, **more: spoken.append(text))
	module("wx", CallLater=Timer, CallAfter=lambda *args: None)
	module("logHandler", log=types.SimpleNamespace(debugWarning=lambda *args, **more: (_ for _ in ()).throw(AssertionError(args))))
	module("NVDAObjects.IAccessible.chromium", Document=Document)
	module("NVDAObjects.IAccessible.ia2Web", Ia2Web=Ia2Web)

	def script(**facts):
		def mark(function):
			function.facts = facts
			return function
		return mark
	module("scriptHandler", script=script)
	module("virtualBuffers", VBufStorage_findMatch_notEmpty=object(), VBufStorage_findMatch_word=type("Word", (str,), {}))
	module("globalPlugins.visionClaw.claw", goosewindow=W)
	sys.modules["globalPlugins.visionClaw.claw.goosewindow"] = W
	spec = importlib.util.spec_from_file_location("appModules.goose", os.path.join(harness.ROOT, "addon", "appModules", "goose.py"))
	made = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(made)
	made.nodeOf = lambda obj: obj.IAccessibleObject
	return made, settings


def testModule():
	goose, settings = load()
	assert len(goose.CATEGORY) > 5
	app = goose.AppModule(1, "goose")
	at = ["home"]
	app.look = lambda whole=True: W.Look(windows[at[0]], whole=whole)

	def made(node):
		classes = [Ia2Web]
		app.chooseNVDAObjectOverlayClasses(Ia2Web(node), classes)
		thing = type("Made", tuple(cls for cls in classes if not any(cls is not other and issubclass(other, cls) for other in classes)), {})(node)
		thing.appModule = app
		return thing

	def part(window, test):
		return next(node for node in S.every(windows[window]) if test(node))
	# The focus and the navigator object.
	box = made(part("home", lambda n: n.attrs.get("id") == W.MESSAGE_BOX))
	assert isinstance(box, goose.GooseBox) and box.name == "Message to Goose"
	choice = made(part("first", lambda n: W.clickRole(n.klass)))
	assert choice.role == Role.BUTTON and choice.name.startswith("Use a Local Model")
	switch = made(part("settingsApp", lambda n: n.role == W.SWITCH and not n.name))
	assert switch.name == "Task completion notifications" and switch.role == Role.SWITCH
	edit = made(part("settingsPrompts", lambda n: n.name == "Edit"))
	assert edit.name == "Edit, system.md"
	message = made(part("answer", lambda n: W.whose(n.klass) == "assistant"))
	assert (message.role, message.name, message.roleText) == (Role.REGION, "Goose", "message")
	drawn = made(look("diagnostics").overlay)
	assert (drawn.role, drawn.roleText, drawn.name) == (Role.GROUPING, "dialog", "Report a Problem")
	assert State.SELECTED in made(part("settingsApp", lambda n: n.name == "System")).states and State.SELECTED not in made(part("settingsApp", lambda n: n.name == "Dark")).states
	row = made(look("answer").chats[0])
	assert row.role == Role.BUTTON and row.name.startswith("New Chat") and State.SELECTED in row.states
	# Browse mode.
	classes = [Document, Ia2Web]
	app.chooseNVDAObjectOverlayClasses(Ia2Web(windows["home"]), classes)
	assert classes[0] is goose.GooseDocument
	pageClass = goose.GooseDocument(windows["home"]).treeInterceptorClass
	assert issubclass(pageClass, Page) and pageClass is goose.GooseDocument(windows["home"]).treeInterceptorClass
	page = pageClass()
	assert len(page._searchableAttribsForNodeType("button")) == 2 and len(page._searchableAttribsForNodeType("landmark")) == 2
	assert page._searchableAttribsForNodeType("heading") is None
	at_ = {}

	def getObject(_window, number):
		return types.SimpleNamespace(IAccessibleObject=at_[number])
	page.getNVDAObjectFromIdentifier = getObject

	def field(node, **more):
		at_[len(at_)] = node
		attrs = {"role": ROLES.get(node.role), "states": set(), "IAccessible2::attribute_class": node.klass,
			"controlIdentifier_docHandle": "77", "controlIdentifier_ID": str(len(at_) - 1)}
		attrs.update(more)
		return pageClass.TextInfo(page)._normalizeControlField(attrs)
	found = field(part("settingsApp", lambda n: n.role == W.SWITCH and not n.name))
	assert found["name"] == "Task completion notifications" and found["alwaysReportName"]
	found = field(part("settingsPrompts", lambda n: n.name == "Edit"))
	assert found["name"] == "system.md"
	assert "name" not in field(part("permission", lambda n: n.name == "Allow Once"))
	found = field(part("first", lambda n: W.clickRole(n.klass)), IAccessibleAction_click="1", states={State.CLICKABLE})
	assert found["role"] == Role.BUTTON and not found["states"]
	assert field(part("first", lambda n: W.clickRole(n.klass)))["role"] == Role.SECTION  # an area that takes no click stays one
	found = field(part("answer", lambda n: W.whose(n.klass) == "user"))
	assert (found["role"], found["name"], found["roleText"]) == (Role.REGION, "You", "message")
	assert field(look("diagnostics").overlay)["name"] == "Report a Problem"
	# What is said by itself: nothing for an old chat; the answer; the question; behind another program only what matters.

	def tick():
		later.clear()  # the timer has fired
		app._tick()
	app.window = 77
	app.event_appModule_gainFocus()
	tick()
	assert spoken == [], spoken
	at[0] = "answer"
	tick()
	assert spoken[:2] == ["A heading", "Here is the answer."] and len(later) == 1 and later[0].wait >= goose.FRONT_MS, (spoken, [vars(t) for t in later])
	spoken.clear()
	at[0] = "permission"
	tick()
	assert "It wants to do this: Shell command: echo hello." in spoken[-1]
	spoken.clear()
	app.event_appModule_loseFocus()
	at[0] = "denied"
	tick()
	assert spoken == ["Goose has finished."] and not later, (spoken, later)  # nothing is looked at while Goose rests behind
	spoken.clear()
	app.event_appModule_gainFocus()
	settings["visionClaw"]["gooseSpeaks"] = False
	at[0] = "permission"
	tick()
	assert len(spoken) == 1 and "asks for your permission" in spoken[0], spoken
	# A window drawn over the page gets the focus, unless it has it.
	spoken.clear()
	shown = look("diagnostics")
	first = next(node for node in S.every(shown.overlay) if node.name == "Cancel")
	kept, W.firstControl = W.firstControl, lambda node: first
	try:
		app._enter(shown, "Dialog: Report a Problem")
	finally:
		W.firstControl = kept
	assert first.did == ["focused"] and spoken == ["Dialog: Report a Problem"]
	spoken.clear()
	app._enter(look("rename"), "Dialog")
	assert spoken == []  # Goose put the focus there itself
	# The keys.
	keys = {f.facts["gesture"]: f for f in vars(goose.AppModule).values() if hasattr(f, "facts")}
	assert sorted(keys) == [f"kb:alt+{n}" for n in range(7)] and all(f.facts["description"] for f in keys.values())
	for number in range(1, 7):
		assert f"Alt+{number}" in W.helpText()

	def press(number, window):
		spoken.clear()
		now = look(window)
		app.look = lambda whole=True: now
		keys[f"kb:alt+{number}"](app, None)
		return now
	now = press(1, "answer")
	assert now.box.did == ["focused"] and spoken == []
	press(1, "sessions")
	assert "no message box" in spoken[0]
	now = press(2, "permission")
	assert "echo hello" in spoken[0]
	press(2, "answer")
	assert spoken == ["Goose asks nothing at the moment."]
	press(3, "answer")
	assert spoken[0].startswith("Goose: A heading")
	press(3, "answer")
	assert spoken == ["You: Tell me something"]
	press(4, "running")
	assert "Alt+5" in spoken[0]
	now = press(5, "running")
	assert now.stop.did == ["pressed"] and spoken == ["Stopping Goose"]
	press(5, "answer")
	assert spoken == ["Goose has nothing to stop."]
	press(6, "first")
	assert "no chats" in spoken[0]
	press(0, "home")
	assert spoken == [W.helpText()]
	# The arrow keys in the message box: in the list while it is open, else NVDA's own.
	sent = []
	gesture = types.SimpleNamespace(send=lambda: sent.append(1))
	box.script_caret_moveByLine = lambda gesture: sent.append("line")
	app.hasList = True
	box.script_vcList(gesture)
	app.hasList = False
	box.script_vcList(gesture)
	assert sent == [1, "line"]
	app.terminate()
	app._tick()
	assert not [t for t in later if isinstance(t, Timer)]


def main():
	began = time.time()
	for name, test in list(globals().items()):
		if name.startswith("test"):
			test()
			print("passed:", name)
	print(f"{len(windows)} windows of the real Goose, {time.time() - began:.1f} s")
	print("OK")


if __name__ == "__main__":
	main()
