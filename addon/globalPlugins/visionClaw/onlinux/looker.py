# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - what VisionClaw's native helpers do on Windows (native/): it looks at one window from outside, deeper
# than a screen reader does, and changes nothing. A program of its own, never a part of Linda:
#
#   python3 looker.py < plan.json        {"helper", "pid", "window", "title", "nodes", "depth", "seconds"}
#   python3 looker.py --selftest
#
# It reads the window through AT-SPI, the one accessibility interface Linux has, and the window's own child windows from the X
# server. It writes JSON lines, as the helpers for Windows do (native/common/vc.h). It never reads what was typed into a field,
# presses nothing, writes no file and goes nowhere online.
import json
import sys
import time

MOST_TEXT, SHOWN_NEAR_TOP = 400, (300, 6)
NO_WINDOW, NO_INTERFACE = 3, 4
# AT-SPI's roles in the plain words the helpers use on Windows (vc::controlTypeName). A role that is not here is "custom control".
KINDS = {
	"push button": "button", "button": "button", "toggle button": "button", "push button menu": "split button", "check box": "check box", "switch": "check box", "radio button": "radio button", "combo box": "combo box",
	"entry": "edit", "text": "edit", "password text": "edit", "editbar": "edit", "terminal": "document", "link": "link", "image": "image", "icon": "image", "canvas": "custom control", "list item": "list item", "list": "list",
	"list box": "list", "menu": "menu", "popup menu": "menu", "menu bar": "menu bar", "menu item": "menu item", "check menu item": "menu item", "radio menu item": "menu item", "tearoff menu item": "menu item",
	"progress bar": "progress bar", "level bar": "progress bar", "scroll bar": "scroll bar", "slider": "slider", "spin button": "spinner", "status bar": "status bar", "page tab list": "tab control", "page tab": "tab",
	"label": "text", "static": "text", "heading": "text", "paragraph": "text", "caption": "text", "tool bar": "toolbar", "tool tip": "tooltip", "tree": "tree", "tree table": "tree", "tree item": "tree item",
	"table": "table", "table cell": "data item", "table row": "data item", "table column header": "header item", "table row header": "header item", "column header": "header item", "row header": "header item", "document web": "document",
	"document frame": "document", "document text": "document", "frame": "window", "window": "window", "dialog": "window", "alert": "window", "file chooser": "window", "panel": "pane", "filler": "pane", "section": "pane",
	"scroll pane": "pane", "split pane": "pane", "viewport": "pane", "layered pane": "pane", "root pane": "pane", "grouping": "group", "calendar": "calendar", "title bar": "title bar", "separator": "separator"}
TEXTS = ("label", "static", "heading", "paragraph", "caption")
AROUND = ("filler", "panel", "section", "redundant object", "viewport", "layered pane", "root pane", "unknown", "invalid")
TYPED = ("entry", "text", "password text", "editbar", "terminal")


def emit(kind, **facts):
	line = {"kind": kind}
	for name, value in facts.items():
		if isinstance(value, str) and len(value) > MOST_TEXT:
			value, line[name + "Cut"] = value[:MOST_TEXT], True
		if value not in ("", None, [], ()):
			line[name] = value
	sys.stdout.write(json.dumps(line, ensure_ascii=False) + "\n")


class Budget:
	def __init__(self, nodes, depth, until):
		self.most, self.depth, self.until, self.nodes, self.reason = nodes, depth, until, 0, ""

	def more(self):
		if not self.reason:
			self.reason = "nodes" if self.nodes >= self.most else "time" if time.monotonic() > self.until else ""
		return not self.reason


class Tree:
	"""One window as AT-SPI tells it."""

	def __init__(self):
		import gi
		gi.require_version("Atspi", "2.0")
		from gi.repository import Atspi, GLib
		self.atspi, self.wrong = Atspi, GLib.Error
		if Atspi.init() not in (0, 1):
			raise OSError("AT-SPI did not start")
		Atspi.set_timeout(2000, 5000)

	def window(self, pid, title):
		"""(the window, its program's toolkit), or None. By the process; by its title where the process is another one, as in a sandbox."""
		own, titled = [], []
		desktop = self.atspi.get_desktop(0)
		for at in range(desktop.get_child_count()):
			try:
				program = desktop.get_child_at_index(at)
				if program is None:
					continue
				tops = [top for top in map(program.get_child_at_index, range(program.get_child_count())) if top is not None]
				if pid and program.get_process_id() == pid:
					own += [(top, program) for top in tops]
				elif title:
					titled += [(top, program) for top in tops if (top.get_name() or "") == title and self.has(top, "ACTIVE")]
			except self.wrong:
				continue

		def fits(found):
			top = found[0]
			try:
				return bool(title) and " ".join((top.get_name() or "").split()) == title, self.has(top, "ACTIVE"), self.has(top, "SHOWING")
			except self.wrong:
				return False, False, False
		return max(own or titled, key=fits, default=None)

	def has(self, one, state):
		return one.get_state_set().contains(getattr(self.atspi.StateType, state))

	def text(self, one):
		"""What a label says. Never asked of a field that is typed into."""
		try:
			text = one.get_text_iface()
			return self.atspi.Text.get_text(text, 0, min(self.atspi.Text.get_character_count(text), MOST_TEXT + 1)) if text is not None else ""
		except self.wrong:
			return ""

	def labelledBy(self, one):
		for relation in one.get_relation_set() or ():
			if relation.get_relation_type() == self.atspi.RelationType.LABELLED_BY and relation.get_n_targets():
				label = relation.get_target(0)
				return label.get_name() or (self.text(label) if label.get_role_name() not in TYPED else "")
		return ""

	def patterns(self, one, role, states, actions):
		"""What can be done with it, in the words UI Automation has for it."""
		of, state = self.atspi.StateType, states.contains
		editable, value = role != "terminal" and state(of.EDITABLE), one.get_value_iface() is not None
		return [name for name, there in (
			("invoke", bool(actions)), ("value", editable), ("range value", value and not editable or role == "spin button"), ("toggle", state(of.CHECKABLE) or role in ("check box", "switch", "toggle button")),
			("expand collapse", state(of.EXPANDABLE) or role == "combo box"), ("selection item", state(of.SELECTABLE)), ("selection", one.get_selection_iface() is not None), ("scroll", role == "scroll pane"),
			("grid", one.get_table_iface() is not None), ("table", one.get_table_iface() is not None), ("text", one.get_text_iface() is not None), ("window", KINDS.get(role) == "window")) if there]

	def actions(self, one):
		"""[(the action's name, its key)]"""
		action = one.get_action_iface()
		if action is None:
			return []
		of = self.atspi.Action
		return [(of.get_action_name(action, at) or "", of.get_key_binding(action, at) or "") for at in range(min(of.get_n_actions(action), 8))]

	def walk(self, one, toolkit, budget, layer, count, depth=0):
		"""layer: "uia" or "msaa" writes a line for each element, "" only counts."""
		if not budget.more():
			return
		budget.nodes += 1
		try:
			role, states, attributes = one.get_role_name() or "unknown", one.get_state_set(), dict(one.get_attributes() or {})
			state, of = states.contains, self.atspi.StateType
			by = self.labelledBy(one)
			name = one.get_name() or by or (self.text(one) if role in TEXTS else "")
			kind = KINDS.get(role, "custom control")
			focusable, shown = state(of.FOCUSABLE), state(of.SHOWING)
			count["nodes"] += 1
			count["named"] += bool(name)
			count["controls"] += role not in AROUND
			count["focusable"] += focusable
			count["focusableUnnamed"] += focusable and not name
			count["deepest"] = max(count["deepest"], depth)
			children = one.get_child_count()
			if layer:
				actions, box = self.actions(one), None
				if one.get_component_iface() is not None:
					found = one.get_component_iface().get_extents(self.atspi.CoordType.SCREEN)
					box = [found.x, found.y, found.x + found.width, found.y + found.height]
				keys = next((key.split(";")[-1] for _name, key in actions if key), "") or attributes.get("keyshortcuts", "")
				said = dict(depth=depth, name=name, help=one.get_description() or "", focused=state(of.FOCUSED), rect=box)
				if layer == "uia":
					emit("node", layer=layer, typeName=kind, localized=role, id=one.get_accessible_id() or attributes.get("id", ""), framework=toolkit, control=role not in AROUND, focusable=focusable,
						enabled=state(of.ENABLED) or state(of.SENSITIVE), offscreen=not shown, password=role == "password text", accelerator=keys, labelledBy=by, patterns=self.patterns(one, role, states, actions), **said, **{"class": attributes.get("class") or attributes.get("tag") or ""})
				else:
					value = one.get_value_iface() if role not in TYPED else None
					number = value.get_current_value() if value is not None else None
					emit("node", layer=layer, roleText=role, description=said.pop("help"), children=children, action=", ".join(name for name, _key in actions if name), shortcut=keys, value=f"{number:g}" if number is not None else None,
						states=sorted(value.value_nick.replace("-", " ") for value in states.get_states()), **said)
		except (self.wrong, AttributeError, TypeError):
			return  # it was gone while it was read
		if depth >= budget.depth:
			return
		for at in range(children):
			if not budget.more():
				return
			try:
				child = one.get_child_at_index(at)
			except self.wrong:
				continue
			if child is not None:
				self.walk(child, toolkit, budget, layer, count, depth + 1)


def windows(ident, budget, write):
	"""The windows inside a window, as the X server knows them. Where a program makes one for each of its controls, it draws them itself."""
	from Xlib import X, display, error
	server = display.Display()
	try:
		count, there = dict(nodes=0, visible=0), [(server.create_resource_object("window", ident), 0)]
		while there and budget.more():
			window, depth = there.pop()
			try:
				if depth:
					budget.nodes += 1
					names, shown, title = window.get_wm_class() or (), window.get_attributes().map_state == X.IsViewable, window.get_wm_name() or ""
					count["nodes"] += 1
					count["visible"] += shown
					if write:
						emit("node", layer="win32", depth=depth, text=title if isinstance(title, str) else title.decode("utf-8", "replace"), id=window.id, visible=shown, enabled=True, **{"class": names[-1] if names else "without a name"})
				if depth < budget.depth:
					there += [(child, depth + 1) for child in reversed(window.query_tree().children)]
			except (error.BadWindow, error.BadDrawable):
				continue
		emit("layer", name="win32", **count)
	finally:
		server.close()


def look(plan):
	begun = time.monotonic()
	helper, nodes, depth, until = plan["helper"], int(plan["nodes"]), int(plan["depth"]), begun + float(plan["seconds"])
	pid, ident, title = int(plan.get("pid") or 0), int(plan.get("window") or 0), " ".join(str(plan.get("title") or "").split())
	probe = helper == "a11y-probe"
	if probe:
		nodes, depth = min(nodes, SHOWN_NEAR_TOP[0]), min(depth, SHOWN_NEAR_TOP[1])
	budgets = []
	layers = {"uia-tree": ("uia",), "msaa-tree": ("msaa",), "win-controls": ("win32",)}.get(helper, ("uia", "win32"))
	tree = found = None
	if "win32" not in layers or len(layers) > 1:
		try:
			tree = Tree()
			found = tree.window(pid, title)
		except (ImportError, ValueError, OSError) as e:
			if "win32" not in layers:
				emit("error", code="no-interface", message=f"The system gave no accessibility interface: {e}")
				return NO_INTERFACE
	if found is None and not ident:
		emit("error", code="no-window", message="There is no such window that AT-SPI knows of. Its program may tell screen readers nothing.")
		return NO_WINDOW
	emit("helper", name=helper, title=(found[0].get_name() if found else "") or title, processId=pid, **{"class": (found[1].get_toolkit_name() or "") if found else ""})
	for layer in layers:
		budgets.append(Budget(nodes, depth, until))
		if layer == "win32":
			if ident:
				windows(ident, budgets[-1], not probe)
			continue
		count = dict(nodes=0, named=0, controls=0, focusable=0, focusableUnnamed=0, deepest=0)
		if found:
			tree.walk(found[0], found[1].get_toolkit_name() or "", budgets[-1], "" if probe else layer, count)
		emit("layer", name=layer, answers=bool(found), **count)
	reason = next((budget.reason for budget in budgets if budget.reason), "")
	emit("end", nodes=sum(budget.nodes for budget in budgets), truncated=bool(reason), reason=reason, ms=int((time.monotonic() - begun) * 1000))
	return 0


def selftest():
	checks = []
	for name, check in (("AT-SPI", Tree), ("the X library", lambda: __import__("Xlib.display"))):
		try:
			check()
			checks.append(name + ": ok")
		except Exception as e:
			checks.append(f"{name}: FAILED ({e})")
	good = not any("FAILED" in said for said in checks)
	emit("selftest", ok=good, checks=checks)
	return 0 if good else NO_INTERFACE


if __name__ == "__main__":
	sys.stdout.reconfigure(encoding="utf-8")
	sys.exit(selftest() if "--selftest" in sys.argv else look(json.loads(sys.stdin.read())))
