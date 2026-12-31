# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - works a finished program's window where nobody sees it, to test it (claw/proving.py, prover.py), as
# claw/drive.cs.txt does on Windows. A program of its own, never a part of Linda:
#
#   python3 drive.py plan.json report.json
#
# It starts a display nobody sees (Xvfb) and a message bus of its own, starts the program there, and reads its window
# through AT-SPI, as a screen reader does. Nothing of the user's desktop is on that bus or that display, and there is no sound
# server to be reached. What is written into the report is what drive.cs.txt writes.
import json
import os
import re
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time

MOST, SETTLED = 300, 0.2
BUS = """<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN" "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">
<busconfig><type>session</type><listen>unix:dir={place}</listen><auth>EXTERNAL</auth>
<policy context="default"><allow send_destination="*" eavesdrop="true"/><allow eavesdrop="true"/><allow own="*"/></policy></busconfig>
"""
# AT-SPI's roles by the names Windows has for them, which claw/proving.py reads. What is in none of these is Custom.
KINDS = {
	"push button": "Button", "button": "Button", "toggle button": "Button", "check box": "CheckBox", "switch": "CheckBox", "radio button": "RadioButton", "spin button": "Spinner", "slider": "Slider",
	"combo box": "ComboBox", "list": "List", "list box": "List", "list item": "ListItem", "label": "Text", "static": "Text", "heading": "Text", "paragraph": "Text", "caption": "Text", "status bar": "StatusBar",
	"frame": "Window", "window": "Window", "dialog": "Window", "alert": "Window", "file chooser": "Window", "menu bar": "MenuBar", "menu": "Menu", "menu item": "MenuItem", "page tab": "TabItem", "page tab list": "Tab",
	"table cell": "DataItem", "image": "Image", "icon": "Image", "title bar": "TitleBar", "scroll bar": "ScrollBar", "progress bar": "ProgressBar", "separator": "Separator", "panel": "Pane", "filler": "Pane", "grouping": "Group",
	"link": "Hyperlink", "document web": "Document", "document frame": "Document", "tool bar": "ToolBar"}
FIELDS = ("entry", "text", "password text", "terminal", "editbar")
WHOLE = ("Edit", "Document", "Spinner", "Slider", "TitleBar", "ScrollBar", "Button")  # nothing inside them is a part of its own


class Servers:
	"""The display and the bus. programs: where Xvfb, dbus-daemon and at-spi2-registryd are."""

	def __init__(self, programs, folder):
		self.programs, self.folder, self.children = programs, folder, []

	def _start(self, command, **options):
		child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=options.pop("stdout", subprocess.DEVNULL), stderr=subprocess.DEVNULL, **options)
		self.children.append(child)
		return child

	def start(self):
		"""The surroundings of whatever is to be on that display and that bus."""
		cookie = os.path.join(self.folder, "display")
		with open(os.open(cookie, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
			# What may come to this display must know the number in it. For any computer and any display (FamilyWild), and for
			# this computer by its name (FamilyLocal), which is the only kind Python's own X library looks for.
			number, computer = os.urandom(16), socket.gethostname().encode()
			for family, name in ((0xFFFF, b""), (0x100, computer)):
				f.write(struct.pack(">HH", family, len(name)) + name + struct.pack(">HH", 0, 18) + b"MIT-MAGIC-COOKIE-1" + struct.pack(">H", 16) + number)
		read, write = os.pipe()
		self._start([self.programs["Xvfb"], "-displayfd", str(write), "-screen", "0", "1280x1024x24", "-nolisten", "tcp", "-noreset", "-auth", cookie], pass_fds=(write,))
		os.close(write)
		with open(read) as f:
			display = f.readline().strip()
		if not display:
			raise OSError("the display did not start")
		made = dict(DISPLAY=":" + display, XAUTHORITY=cookie)
		config = os.path.join(self.folder, "bus.conf")
		with open(config, "w", encoding="utf-8") as f:
			f.write(BUS.format(place=self.folder))
		bus = self._start([self.programs["dbus-daemon"], "--config-file=" + config, "--print-address", "--nofork", "--nopidfile"], stdout=subprocess.PIPE)
		address = bus.stdout.readline().decode("ascii", "replace").strip()
		if not address:
			raise OSError("the message bus did not start")
		# One bus is both the session's and that of the accessibility interface.
		made.update(DBUS_SESSION_BUS_ADDRESS=address, AT_SPI_BUS_ADDRESS=address)
		self._start([self.programs["at-spi2-registryd"]], env=dict(os.environ, **made))
		return made

	def stop(self):
		for child in reversed(self.children):
			child.kill()
			child.wait()


class Window:
	"""The windows of the program, as AT-SPI tells them: only the program is on this bus."""

	def __init__(self):
		import gi
		gi.require_version("Atspi", "2.0")
		from gi.repository import Atspi, GLib
		self.atspi, self.wrong = Atspi, GLib.Error
		Atspi.init()
		Atspi.set_timeout(2500, 5000)

	def tops(self):
		found = []
		try:
			desktop = self.atspi.get_desktop(0)
			desktop.clear_cache()
			for at in range(desktop.get_child_count()):
				program = desktop.get_child_at_index(at)
				if program is None:
					continue
				program.clear_cache()
				found += [top for top in map(program.get_child_at_index, range(program.get_child_count())) if top is not None and self._there(top)]
		except self.wrong:
			pass
		return found

	def _there(self, one):
		states = one.get_state_set()
		return states.contains(self.atspi.StateType.VISIBLE) or states.contains(self.atspi.StateType.SHOWING)

	def look(self):
		"""[(the part, what is said of it)] of every window."""
		things, until = [], time.monotonic() + 6
		for top in self.tops():
			self._walk(top, things, 0, until)
		return things

	def _name(self, one):
		"""Its name, or what the label says that is there for it. A toolkit may give either to the field around the one that is typed into."""
		name = self._named(one)
		if not name and one.get_role_name() in FIELDS:
			around = one.get_parent()
			if around is not None and KINDS.get(around.get_role_name()) not in ("Window", "Pane", "Group") and around.get_child_count() < 4:
				name = self._named(around)
		return name

	def _named(self, one):
		name = one.get_name() or ""
		if not name:
			for relation in one.get_relation_set() or ():
				if relation.get_relation_type() == self.atspi.RelationType.LABELLED_BY and relation.get_n_targets():
					label = relation.get_target(0)
					name = label.get_name() or self._text(label)
		return name.strip()

	def _walk(self, one, things, deep, until):
		if len(things) >= MOST or deep > 25 or time.monotonic() > until:
			return
		try:
			said = self._said(one)
			if said is not None:
				things.append((one, said))
			if said is None or said["kind"] in WHOLE:
				return
			for at in range(min(one.get_child_count(), MOST)):
				child = one.get_child_at_index(at)
				if child is not None:
					self._walk(child, things, deep + 1, until)
		except self.wrong:
			pass  # it was gone while it was read

	def _said(self, one):
		state, role = self.atspi.StateType, one.get_role_name()
		states = one.get_state_set()
		kind = KINDS.get(role, "Custom")
		if kind not in ("Window", "ListItem", "List", "Menu", "MenuItem") and not self._there(one):
			return None
		said = {"kind": kind, "name": self._name(one)}
		if not (states.contains(state.ENABLED) or states.contains(state.SENSITIVE)):
			said["off"] = True
		if states.contains(state.FOCUSED):
			said["focus"] = True
		if role in FIELDS:
			whole = states.contains(state.MULTI_LINE)
			said["kind"] = "Document" if whole or role == "terminal" else "Edit"
			if role == "password text":
				said["secret"] = True
			else:
				said["value"] = self._text(one)
				if not states.contains(state.EDITABLE) or states.contains(state.READ_ONLY):
					said["fixed"] = True
		elif kind == "Text" and not said["name"]:
			said["name"] = self._text(one)
		if kind in ("Spinner", "Slider", "ProgressBar"):
			try:
				number = one.get_value_iface().get_current_value()
				said["number"] = int(number) if number == int(number) else round(number, 6)
			except (self.wrong, AttributeError, ValueError, OverflowError):
				pass
		if kind in ("CheckBox", "RadioButton") or role == "toggle button":
			said["checked"] = states.contains(state.CHECKED) or states.contains(state.PRESSED)
		if kind == "ListItem":
			said["chosen"] = states.contains(state.SELECTED)
		return said

	def _text(self, one):
		try:
			text = one.get_text_iface()
			return self.atspi.Text.get_text(text, 0, min(self.atspi.Text.get_character_count(text), 20000)) if text is not None else ""
		except self.wrong:
			return ""

	# --- What a person does ---

	def _act(self, one, names=("click", "press", "activate", "toggle")):
		"""The action of a button. "" or why there is none. An answer that does not come is none of its own fault: a program may show a box first."""
		try:
			action = one.get_action_iface()
			many = self.atspi.Action.get_n_actions(action) if action is not None else 0
			known = [str(self.atspi.Action.get_action_name(action, at) or "").lower() for at in range(many)]
		except self.wrong:
			return "it cannot be pressed"
		if not known:
			return self._key(one, " ")
		at = next((known.index(name) for name in names if name in known), 0)
		try:
			return "" if self.atspi.Action.do_action(action, at) else "it cannot be pressed"
		except self.wrong as e:
			return "" if re.search(r"time|reply", str(e), re.IGNORECASE) else "it cannot be pressed"

	def _key(self, one, text):
		"""A key pressed in a part that has no action of its own."""
		try:
			if not self.atspi.Component.grab_focus(one.get_component_iface()):
				return "it cannot be pressed"
			time.sleep(0.05)
			return "" if self.atspi.generate_keyboard_event(0, text, self.atspi.KeySynthType.STRING) else "it cannot be pressed"
		except (self.wrong, AttributeError, TypeError):
			return "it cannot be pressed"

	def press(self, one, said):
		return "it is not available" if said.get("off") else self._act(one)

	def fill(self, one, said, value):
		if said.get("off"):
			return "it is not available"
		kind = said["kind"]
		try:
			if kind in ("CheckBox", "RadioButton"):
				return "" if said.get("checked") == (value == "on") else self._act(one)
			if kind in ("Spinner", "Slider"):
				return "" if self.atspi.Value.set_current_value(one.get_value_iface(), float(value)) else "it takes nothing"
			if kind == "ComboBox":
				return self._choose(one, value)
			field = one.get_editable_text_iface()
			return "" if field is not None and self.atspi.EditableText.set_text_contents(field, value) else "it takes nothing"
		except (self.wrong, ValueError, AttributeError, TypeError):
			return "it takes nothing"

	def _choose(self, one, value):
		def items(top, deep=0):
			for at in range(min(top.get_child_count(), MOST)):
				child = top.get_child_at_index(at)
				if child is not None:
					if child.get_role_name() in ("list item", "menu item"):
						yield child
					elif deep < 8:
						yield from items(child, deep + 1)
		self._act(one)
		time.sleep(0.3)
		found = next((item for top in [one, *self.tops()] for item in items(top) if (self._name(item) or "").lower() == value.lower()), None)
		if found is None:
			self._act(one)
			return "it takes nothing"
		return self._act(found)

	def closeBox(self):
		"""Whether a box that only tells something was closed, as a person does it."""
		tops = self.tops()
		for top in tops if len(tops) > 1 else ():
			try:
				if not (top.get_role_name() in ("alert", "dialog") or top.get_state_set().contains(self.atspi.StateType.MODAL)):
					continue
				things = []
				self._walk(top, things, 0, time.monotonic() + 2)
				buttons = {re.sub(r"[_&]", "", said["name"]).strip().lower(): one for one, said in things if said["kind"] == "Button"}
				one = next((buttons[name] for name in ("ok", "close", "cancel", "no") if name in buttons), None)
				if one is not None:
					return self._act(one) == ""
			except self.wrong:
				pass
		return False


def quiet(look, before, most):
	"""What is there once it has changed and stands still again."""
	end, last = time.monotonic() + most, look()
	while time.monotonic() < end:
		time.sleep(SETTLED)
		now = look()
		if _said(now) == _said(last) and _said(now) != before:
			return now
		last = now
	return last


def _said(things):
	return [said for _one, said in things]


def find(things, step):
	same = [(one, said) for one, said in things if said["kind"] == step["kind"] and said["name"] == step["name"]]
	return same[step.get("nth", 0)] if len(same) > step.get("nth", 0) else None


def work(plan, report):
	"""The program started and its window worked step by step. Fills the report as it goes."""
	errors, words, looks = [], [], report.setdefault("looks", [])
	child = subprocess.Popen([plan["program"], *plan["arguments"]], cwd=plan["folder"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

	def read(stream, into, most):
		for line in iter(stream.readline, b""):
			if len(into) < most:
				into.append(line.decode("utf-8", "replace"))
	readers = [threading.Thread(target=read, args=given, daemon=True) for given in ((child.stderr, errors, 5000), (child.stdout, words, 5000))]
	for reader in readers:
		reader.start()

	def soFar():
		return len("".join(errors))
	try:
		window, end = Window(), time.monotonic() + plan["seconds"]
		while not window.tops() and time.monotonic() < end and child.poll() is None:
			time.sleep(0.05)
		report["window"] = bool(window.tops())
		if report["window"]:
			things = quiet(window.look, [], 3)
			looks.append({"problem": "", "errors": soFar(), "things": _said(things)})
			for step in plan["steps"]:
				if child.poll() is not None:
					break
				before, there = _said(things), find(things, step)
				problem = "it is not there" if there is None else window.press(*there) if step["do"] == "press" else window.fill(*there, step["value"])
				things = quiet(window.look, before, 2 if step["do"] == "press" else 0.5)
				if child.poll() is not None and not things:
					break  # that step ended it, and nothing is left to look at
				looks.append({"problem": problem, "errors": soFar(), "things": _said(things)})
				for _box in range(3):
					if not window.closeBox():
						break
					things = quiet(window.look, _said(things), 1)
		time.sleep(0.1)
		report["ended"] = child.poll()
	finally:
		if child.poll() is None:
			child.kill()
		child.wait()
		for reader in readers:
			reader.join(2)
		report["errors"], report["words"] = "".join(errors), "".join(words)


def main(planPath, outPath):
	with open(planPath, encoding="utf-8") as f:
		plan = json.load(f)
	report = {}
	with tempfile.TemporaryDirectory(prefix="vc-drive-") as folder:
		os.chmod(folder, 0o700)
		servers = Servers(plan["programs"], folder)
		signal.signal(signal.SIGTERM, lambda *_given: sys.exit(5))
		try:
			for name in ("WAYLAND_DISPLAY", "WAYLAND_SOCKET", "AT_SPI_BUS_ADDRESS", "GTK_MODULES", "GDK_BACKEND"):
				os.environ.pop(name, None)
			os.environ.update(servers.start())
			os.environ.update(
				XDG_RUNTIME_DIR=folder, XDG_SESSION_TYPE="x11", GDK_BACKEND="x11", QT_QPA_PLATFORM="xcb", QT_LINUX_ACCESSIBILITY_ALWAYS_ON="1", GSK_RENDERER="cairo", LIBGL_ALWAYS_SOFTWARE="1", GSETTINGS_BACKEND="memory",
				DBUS_SYSTEM_BUS_ADDRESS="unix:path=" + os.path.join(folder, "none"))
			work(plan, report)
		except Exception as e:
			report["problem"] = f"{type(e).__name__}: {e}"
		finally:
			servers.stop()
	with open(outPath, "w", encoding="utf-8") as f:
		json.dump(report, f)


if __name__ == "__main__":
	main(*sys.argv[1:3])
