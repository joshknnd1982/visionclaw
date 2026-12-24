# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""What a new program is for, in a few words, before a line of it is written: what the person gives it, what it tells them, and how the one comes out of the other.

Found inside NVDA on 2026-12-24: asked for "a program in Python with a window that says how far I walk with a number of steps", Qwen3 14B wrote a window that adds up steps and never tells a
distance, and everything that looks at a program afterwards (does it start, can it be heard, is it whole) was content with it. So the model is asked one small form first. It is told back to the
user in a sentence, who hears at once whether they were understood; it goes to Goose after the user's own words, which count; and its title names the project.

The user's words always go first and whole. The form only adds to them, and where it does not hold what it must, nothing is added. No NVDA imports.
"""
import ast
import re

SYSTEM = (
	"A person asks for a small program. Before it is written, say what it is for. The words of the person count; add nothing they did not ask for. "
	"title: two to four plain words that name the program by what it is for, never by how it looks or in which language it is written. "
	"gives: what the person types or chooses in it, each in a few words that make sense alone; leave it empty where they give nothing. "
	"tells: what the program tells the person afterwards, each in a few words that make sense alone, with its unit: the very thing they want to know comes first. Name what it is, never a made-up amount. "
	"how: one sentence that says how what it tells is worked out from what the person gives, with every number that is needed and that they do not give. No made-up case.")
MAX_ITEMS, ITEM_CHARS, TITLE_CHARS, HOW_CHARS = 5, 90, 40, 300
SCHEMA = {
	"type": "object", "additionalProperties": False, "required": ["title", "gives", "tells", "how"], "properties": {
		"title": {"type": "string", "minLength": 3, "maxLength": TITLE_CHARS},
		"gives": {"type": "array", "maxItems": MAX_ITEMS, "items": {"type": "string", "minLength": 2, "maxLength": ITEM_CHARS}},
		"tells": {"type": "array", "minItems": 1, "maxItems": MAX_ITEMS, "items": {"type": "string", "minLength": 2, "maxLength": ITEM_CHARS}},
		"how": {"type": "string", "maxLength": HOW_CHARS}}}
ROOM = 260
# A request of more words than this says itself what the program has to do.
LONG = 80
# Words that say nothing of what a program is for: a title of these alone names nothing.
_EMPTY = frozenset("a an the my new small little simple program app application window gui tool script python java rust go c project untitled test code thing for of with and in on".split())


class Purpose:
	"""title: the program's name; gives, tells: lists of a few words each; how: a sentence, or ""."""

	__slots__ = ("title", "gives", "tells", "how")

	def __init__(self, title, gives, tells, how):
		self.title, self.gives, self.tells, self.how = title, gives, tells, how

	def said(self):
		"""How the request was understood, for the user, before anything is written."""
		return (
			"As your model understands it, " + (f"you give the program: {_listed(self.gives)}. And it tells you: " if self.gives else "the program tells you: ") + _listed(self.tells)
			+ ". If you mean something else, stop it with NVDA+Alt+X and say it in other words.")

	def forModel(self):
		"""The same for Goose, after the user's own words."""
		lines = ["What the program is for, in short. The words above count where they say something else:"]
		if self.gives:
			lines.append("- The person gives it: " + "; ".join(self.gives) + ".")
		lines.append("- It tells the person: " + "; ".join(self.tells) + ". That is why they want it, so a program that does not tell this is not finished.")
		if self.how:
			lines.append("- How it comes out: " + self.how)
		return "\n".join(lines)


def _listed(items):
	"""Several things in a sentence for the ear: a comma before the "and" too, because some hold one themselves."""
	return items[0] if len(items) == 1 else ", ".join(items[:-1]) + ", and " + items[-1]


# An amount in what a program is given or tells ("each person pays 12.50 EUR"): only a case the model made up, unless the words have that number.
_AMOUNT = re.compile(r"(?:(?<=\s)|^)[$\u20ac\u00a3]?(?P<number>\d+(?:[.,:]\d+)*)\s*(?:%|[$\u20ac\u00a3]|(?:eur|euros?|usd|dollars?|cents?|pounds?|gbp)\b)?", re.IGNORECASE)


_UNIT = re.compile(
	r"\b(?:in |as )?(?:a |an )?(?P<unit>(?:centi|milli|kilo)?(?:met(?:er|re)|gram|lit(?:er|re))s?|miles?|feet|foot|inch(?:es)?|yards?|steps?|seconds?|minutes?|hours?|days?|weeks?|months?|years?|euros?|dollars?|pounds?|ounces?|percent|degrees|kcal|calories|"
	r"cups?|names?|numbers?|km|cm|mm|kg|m)\b", re.IGNORECASE)


def _clean(text, limit):
	text = " ".join(str(text or "").split()).strip(" .;:,-")
	return text if len(text) <= limit else ""


def read(form, words=""):
	"""A Purpose from what the model filled in, or None where it says nothing that helps. words: the user's own; an amount that is not in them was made up and is left out."""
	if not isinstance(form, dict):
		return None
	lists = []
	for name in ("gives", "tells"):
		found = []
		for item in form.get(name) or () if isinstance(form.get(name), list) else ():
			item = _clean(_AMOUNT.sub(lambda found: found.group(0) if found.group("number") in words else "", _clean(item, ITEM_CHARS)), ITEM_CHARS)
			unit = _UNIT.fullmatch(item)
			if unit and found and name == "tells":
				# "distance walked" and "meters": the unit was given as a thing of its own. Never in what the person gives, and nothing is dropped that is not said already: "year", "month" and
				# "day" are three things to type, and without the last two the real Qwen3 14B wrote a program that asks for the year alone (2026-12-24).
				word = unit.group("unit").lower()
				if not _UNIT.search(found[-1]):
					found[-1] += " in " + word
					continue
				if re.search(rf"\b{re.escape(word.rstrip('s'))}s?\b", found[-1], re.IGNORECASE):
					continue
			if re.search(r"[^\W\d_]{2}", item) and item.lower() not in (one.lower() for one in found):
				found.append(item[:1].lower() + item[1:] if item[1:2].islower() else item)
		lists.append(found[:MAX_ITEMS])
	gives, tells = lists
	if not tells:
		return None
	how = _clean(form.get("how"), HOW_CHARS)
	return Purpose(titleOf(form.get("title")), gives, tells, how + "." if how else "")


def titleOf(text):
	"""A title that can name a project, or ""."""
	text = re.sub(r"[^\w '-]+", " ", str(text or ""))
	words = text.split()
	if not words or len(words) > 5 or all(word.lower() in _EMPTY for word in words):
		return ""
	return " ".join(words)


def of(what, ask, always=()):
	"""What the model understands of a request, or None. ask(system, user, schema, room): one small form. always: the user's own hints for every program, which hold here too."""
	return read(ask(SYSTEM, "The person asks: " + str(what) + ("\n\nWhat the person always wants: " + " ".join(always) if always else ""), SCHEMA, ROOM), " ".join((str(what), *always)))


# --- What is in its window ---

MOST_CONTROLS = 14
_FIELDS = {
	"TextCtrl": "to type in", "SearchCtrl": "to type in", "SpinCtrl": "a number to type or change with the arrow keys", "SpinCtrlDouble": "a number to type or change with the arrow keys", "Choice": "to choose from", "ComboBox": "to choose from or type in",
	"ListBox": "a list", "CheckListBox": "a list with check boxes", "ListCtrl": "a list", "Slider": "a slider"}
_NAMED = {"Button": "a button", "ToggleButton": "a button that stays pressed", "CheckBox": "a check box", "RadioButton": "a radio button", "RadioBox": "a group to choose from"}


def inWindow(source):
	"""What a Python program with a window of wxPython has in it, in the order of the Tab key, for the user; or "" where it cannot be read for certain. What a model says of its own program is about
	files, errors and commands; this is what a person who opens it finds."""
	try:
		tree = ast.parse(source)
	except (SyntaxError, ValueError, RecursionError):
		return ""
	windows = [node for node in tree.body if isinstance(node, ast.ClassDef) and any(ast.unparse(base) in ("wx.Frame", "wx.Dialog") for base in node.bases)]
	if len(windows) != 1:
		return ""
	methods, found, label = {node.name: node for node in windows[0].body if isinstance(node, ast.FunctionDef)}, [], ""

	def text(call, place):
		value = next((word.value for word in call.keywords if word.arg == "label"), call.args[place] if len(call.args) > place else None)
		return " ".join(value.value.replace("&", "").split()).rstrip(" :") if isinstance(value, ast.Constant) and isinstance(value.value, str) else None

	def walk(name, seen):
		"""False once something is made that is not known here."""
		nonlocal label
		calls = [node for node in ast.walk(methods[name]) if isinstance(node, ast.Call)]
		if any(isinstance(node, (ast.For, ast.While)) and any(isinstance(one, ast.Call) and ast.unparse(one.func).startswith("wx.") for one in ast.walk(node)) for node in ast.walk(methods[name])):
			return False
		for call in sorted(calls, key=lambda node: (node.lineno, node.col_offset)):
			made = ast.unparse(call.func)
			if made.startswith("self.") and made[5:] in methods and made[5:] not in seen:
				if not walk(made[5:], (*seen, made[5:])):
					return False
			elif made == "wx.StaticText":
				label = text(call, 2) or ""
			elif made.startswith("wx.") and made[3:] in _FIELDS:
				if not label:
					return False
				found.append((label, "to read" if made == "wx.TextCtrl" and "TE_READONLY" in ast.unparse(call) else _FIELDS[made[3:]]))
				label = ""
			elif made.startswith("wx.") and made[3:] in _NAMED:
				said = text(call, 2)
				if not said:
					return False
				found.append((said, _NAMED[made[3:]]))
				label = ""
			elif made in ("wx.Notebook", "wx.grid.Grid", "wx.TreeCtrl", "wx.MenuBar") or made.startswith("wx.lib."):
				return False
		return True

	if "__init__" not in methods or not walk("__init__", ("__init__",)) or not found:
		return ""
	shown = [f"{name}, {kind}" for name, kind in found[:MOST_CONTROLS]]
	return "In its window, in the order of the Tab key: " + "; ".join(shown) + (f"; and {len(found) - MOST_CONTROLS} more" if len(found) > MOST_CONTROLS else "") + "."
