# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Every program and every change is tested before the user gets it (docs/PLAN-tests.md).

The owner, 2026-12-24: "I also want visionclaw, plus visionclaw code, plus my fork of goose, to run tests on programs and on changed code, just like how premium frontier models do when they write code,
to ensure programs are as crash-free and bug-free as possible, no matter what the coding task may be."

A large model writes tests as code. A small one gets those wrong as often as the program, so here it only fills in a form: what is typed or chosen, what is pressed, and what the program must then say.
Everything else is plain code's: what people do wrong with a program (nothing typed, letters where a number belongs, zero, a number below zero, a very large one) is tried without a model; the program is
worked on a desktop nobody sees (claw/drive.cs.txt) or in a browser without a window (claw/drivepage.js.txt); what came is compared with what should have come; and the checks are kept, so that every
later change is held against them. What is wrong goes to Goose's model in the words a person would use, and the user hears what was tried and what came of it.

This module is only the logic: what is in a window, what is tried, the forms, the comparing, the sentences. prover.py runs it. No NVDA imports."""
import datetime
import json
import re

from . import host

PRESS, FILL = "press", "fill"
# Before what Goose is asked next, where builder.py hands it on in place of a compiler's error.
MARK = "VisionClaw tested: "
# Who says what must come: the user's model, or what the program did before a change.
MODEL, BEFORE = "model", "before"
MAX_CHECKS, MAX_FIELDS, MAX_BUTTONS, MAX_KEPT = 4, 6, 4, 8
# How many steps one start of a program is given: each takes between a third and one and a half seconds.
MAX_STEPS = 48
_FIELDS = {"Edit": "typed into", "Document": "typed into", "Spinner": "typed into", "Slider": "set in", "ComboBox": "chosen in", "CheckBox": "for", "RadioButton": "for"}
# Windows tells a field with several lines as a Document.
_TYPED = ("Edit", "Document", "Spinner")
# Parts of a list, a number field and a window that are no buttons of the program's own.
_PARTS = frozenset(("drop down button", "forward", "backward", "minimize", "maximize", "restore", "close", "system", "line up", "line down", "page up", "page down", "up", "down", "input indicator overlay window"))
# Buttons that end the program, or do something with files, other people or the outside, are not pressed.
NOT_PRESSED = re.compile(
	r"\b(?:close|exit|quit|delete|remove|erase|save|open|browse|load|import|export|print|send|e-?mail|share|upload|download|install|buy|pay|order|shut|restart|log ?(?:in|out|off)|sign ?(?:in|up|out)|speech settings|link|web|copy|paste)\b",
	re.IGNORECASE)
# What plain code tries by itself: (what is typed, how that is said). Letters are not tried in a field that only takes numbers.
WRONG = (("", "nothing typed"), ("abc", "letters typed"), ("0", "0 typed"), ("-5", "-5 typed"), ("123456789", "a very large number typed"))
NOTHING_THERE = "it has nothing to type in and no button that may be pressed"


class Field:
	"""Something of a window that takes a value. label: how it is named here, once only; options: the choices of a list."""

	__slots__ = ("kind", "name", "nth", "label", "options", "value")

	def __init__(self, kind, name, nth, options=(), value=""):
		self.kind, self.name, self.nth, self.options, self.value = kind, name, nth, tuple(options), value
		self.label = _plain(name) + (f" ({nth + 1})" if nth else "")

	def step(self, value):
		return {"do": FILL, "kind": self.kind, "name": self.name, "nth": self.nth, "value": str(value)}


class Button(Field):
	def step(self, value=""):
		return {"do": PRESS, "kind": self.kind, "name": self.name, "nth": self.nth}


class Window:
	"""What a person can do in a window: fields and buttons, as a screen reader names them."""

	def __init__(self, fields=(), buttons=()):
		self.fields, self.buttons = list(fields), list(buttons)

	def __bool__(self):
		return bool(self.fields or self.buttons)


class Result:
	"""What came of one check. came: the texts the program then showed that were not there before. fault: the error it stopped with, in one line, or "". where: the line of the source. reached: whether it was
	got to at all. held: whether its fields took what was typed; where one did not, nothing is said of the check."""

	__slots__ = ("check", "came", "fault", "reached", "all", "held")

	def __init__(self, check, came=(), fault="", reached=True, all=(), held=True):
		self.check, self.came, self.fault, self.reached, self.all, self.held = check, list(came), fault, reached, list(all), held

	@property
	def right(self):
		if not self.reached:
			return False
		if self.fault:
			return False
		if "said" in self.check:
			return self.check["said"] == self.came
		return not self.check.get("shows") or fits(self.check["shows"], self.came or self.all)


def _plain(name):
	return re.sub(r"\s+", " ", str(name or "").replace("&", "")).strip().rstrip(":").strip()


# --- What is in a window ---

def window(things):
	"""What the driver read of a program's window, as what a person can do there."""
	fields, buttons, seen, inList = [], [], {}, None
	for thing in things or ():
		kind, name = str(thing.get("kind") or ""), str(thing.get("name") or "")
		if inList is not None and kind in ("List", "ListItem"):
			if kind == "ListItem" and name:
				inList.options += (name,)
				inList.value = name if thing.get("chosen") else inList.value
			continue
		if kind != "Button" or _plain(name).lower() not in _PARTS:
			inList = None
		if kind not in _FIELDS and kind != "Button":
			continue
		nth = seen.get((kind, name), 0)
		seen[(kind, name)] = nth + 1
		if thing.get("off") or thing.get("fixed") or thing.get("secret") or kind == "Document" and "value" not in thing:
			continue
		if kind == "Button":
			if _plain(name) and _plain(name).lower() not in _PARTS and not NOT_PRESSED.search(name):
				buttons.append(Button(kind, name, nth))
			continue
		value = "on" if thing.get("checked") else "off" if "checked" in thing else str(thing.get("value") if thing.get("value") is not None else thing.get("number") if thing.get("number") is not None else "")
		field = Field(kind, name, nth, thing.get("options") or (), value)
		fields.append(field)
		if kind == "ComboBox":
			inList = field
	return Window(fields[:MAX_FIELDS], buttons[:MAX_BUTTONS])


def texts(things):
	"""What a window tells whoever reads it: its texts, the fields that are only read, and the boxes that came up."""
	found = []
	for thing in things or ():
		kind, name, value = str(thing.get("kind") or ""), str(thing.get("name") or ""), str(thing.get("value") or "")
		if kind in ("Text", "Window", "StatusBar", "ListItem", "DataItem", "Group", "Custom") and name.strip() and _plain(name).lower() not in _PARTS:
			found.append(name.strip())
		# A result with several lines is a Document to Windows. Left out until 2026-12-24, when the test told Goose twice inside NVDA that a list of holidays "says nothing new". The value of a page in a window is only
		# its address.
		if thing.get("fixed") and value.strip() and kind != "Image" and not (kind == "Document" and re.match(r"[a-z][\w+.-]*:(?://|blank\b)", value.strip())) and value.strip() != name.strip():
			found.append(value.strip())
	return found


def came(before, after):
	"""The texts that are there now and were not there before, each once, in their order."""
	was, found = list(before), []
	for text in after:
		if text in was:
			was.remove(text)
		elif text not in found:
			found.append(text)
	return found


# --- What plain code tries by itself ---

def tries(there):
	"""What people do wrong with a program, as checks that only want it to go on without an error: every button with each of WRONG in all fields that are typed into."""
	typed = [field for field in there.fields if field.kind in _TYPED]
	found = []
	for button in there.buttons:
		if not typed:
			found.append({"steps": [button.step()], "said_as": "", "shows": ""})
			continue
		for value, said in WRONG:
			steps = [field.step(value) for field in typed if not (field.kind == "Spinner" and not re.fullmatch(r"-?\d+", value))]
			if steps or not value:
				found.append({"steps": steps + [button.step()], "said_as": said, "shows": ""})
	return found


def lines(values=WRONG, many=12):
	"""The same for a program that asks for its words on a command line: each value typed again and again until the program is done with asking."""
	return [{"types": [value] * many, "said_as": said, "shows": ""} for value, said in values]


def baseline(there):
	"""What a program does before it is changed, tried without a model: everything as it is, and with small numbers typed."""
	typed = [field for field in there.fields if field.kind in _TYPED]
	found = []
	for button in there.buttons:
		for values in (("10",), ("3",)) if typed else ((),):
			found.append({"steps": [field.step(values[0]) for field in typed] + [button.step()], "by": BEFORE})
	return found


def plan(checks, there, most=MAX_STEPS):
	"""([the steps of all checks one after the other], [the number of the last step of each]): each check begins with every field as it was when the program came up, but for those it fills itself. What does
	not fit in one start of the program is left for the next: then the second list is shorter."""
	steps, ends, touched = [], [], {}
	for check in checks:
		own = {(step["kind"], step["name"], step.get("nth", 0)) for step in check["steps"] if step["do"] == FILL}
		back = [field.step(field.value) for key, field in touched.items() if key not in own]
		if steps and len(steps) + len(back) + len(check["steps"]) > most:
			break
		steps += back + check["steps"]
		touched = {(field.kind, field.name, field.nth): field for field in there.fields if (field.kind, field.name, field.nth) in own}
		ends.append(len(steps))
	return steps, ends


# --- What came of it ---

_NET = re.compile(r"Unhandled exception has occurred", re.IGNORECASE)
_FAULTS = (
	(re.compile(r"^error: (?!VisionClaw)(.+)$", re.MULTILINE), 1), (re.compile(r"\bthread '[^']*' (?:\(\d+\) )?panicked at ([^\n]+(?:\n[^\n]+)?)"), 1), (re.compile(r"^panic: ([^\n]+)", re.MULTILINE), 1),
	(re.compile(r"\bException in thread \"[^\"]*\" ([^\n]+)"), 1), (re.compile(r"\bUnhandled [Ee]xception[:.]? ?([^\n]+)"), 1), (re.compile(r"^(?:Uncaught )?(\w*Error: [^\n]+)", re.MULTILINE), 1))


def fault(text, typed=False):
	"""The first error a program reported, in one line with its place, or "". typed: it asked for more than was typed, which is no error of its own."""
	text = str(text or "").replace("\r\n", "\n")
	at = text.find("Traceback (most recent call last)")
	if at >= 0:
		block = text[at:]
		last = next((line for line in block.split("\n")[1:] if line and not line[0].isspace()), "")
		place = [hit for hit in re.finditer(r"File \"([^\"]+)\", line (\d+)", block[:block.find(last)] if last else block) if "vc_quiet" not in hit.group(1) and "<" not in hit.group(1)]
		own = [hit for hit in place if not re.search(r"[\\/](?:Lib|site-packages)[\\/]", hit.group(1), re.IGNORECASE)] or place
		if typed and last.startswith(("EOFError", "KeyboardInterrupt")):
			return ""
		file = re.split(r"[\\/]", own[-1].group(1))[-1] if own else ""
		return last.strip() + (f" ({file}, line {own[-1].group(2)})" if own else "")
	for pattern, group in _FAULTS:
		hit = pattern.search(text)
		if hit and not (typed and re.search(r"\bEOF\b|end of (?:file|input|stream)|NoSuchElement|No line found", hit.group(0), re.IGNORECASE)):
			return re.sub(r"\s+", " ", hit.group(group)).strip()[:300]
	return ""


def _shown(look, step):
	"""What the field of a step shows in a look, or None where that cannot be read."""
	there = [thing for thing in look.get("things") or () if thing.get("kind") == step["kind"] and str(thing.get("name") or "") == step["name"]]
	thing = there[step.get("nth", 0)] if len(there) > step.get("nth", 0) else {}
	return next((thing[name] for name in ("value", "number") if thing.get(name) is not None), None)


def _took(looks, end, check):
	"""Whether the fields of a check took what was put into them: each shows that now, or at least something else than before, as a number field does that only goes up to 25. An example needs all of them; what plain code
	tries by itself was tried where one of them took it."""
	steps, took = check["steps"], []
	for at, step in enumerate(steps, end - len(steps) + 1):
		if step["do"] != FILL:
			continue
		was, now = _shown(looks[at - 1], step), _shown(looks[at], step)
		if looks[at].get("problem"):
			took.append(False)
			continue
		if step["kind"] not in _TYPED or now is None:
			took.append(True)
			continue
		same = str(now).replace("\r\n", "\n").strip() == step["value"].strip() or _numbers(now) and [number for number, _places in _numbers(now)] == [number for number, _places in _numbers(step["value"])]
		took.append(bool(same) or str(now) != str(was))
	return not took or (all(took) if check.get("by") else any(took))


def results(report, checks, ends):
	"""What came of the checks one start of the program was given. report: as the driver wrote it."""
	looks, errors = report.get("looks") or [], str(report.get("errors") or "")
	found, begins = [], 0
	for check, end in zip(checks, ends):
		if len(looks) <= end:
			# The program was over before this one was done: what ended it belongs to the step it never came back from.
			if len(looks) > begins and not any(not item.reached for item in found):
				code = report.get("ended")
				why = fault(errors[_errorsAt(looks, begins):]) or ("it was over and its window was gone" if not code else f"it was over and Windows gave the number {code}")
				found.append(Result(check, [], why))
			else:
				found.append(Result(check, reached=False))
			begins = end
			continue
		before, after = looks[end - 1], looks[end]
		shown = texts(after.get("things"))
		wrong = fault(errors[_errorsAt(looks, begins):_errorsAt(looks, end)])
		if not wrong:
			box = next((text for text in shown if _NET.search(text)), "")
			# .NET's own box: a sentence about the box, and then, after an empty line, the error itself.
			wrong = re.sub(r"\s+", " ", re.split(r"(?:\r?\n){2}", box)[-1]).strip().rstrip(".")[:300] if box else ""
		# New is what was not there before the button was pressed, and what was not there before anything was typed: a program may answer while it is typed into.
		new = came(texts(before.get("things")), shown)
		new += [text for text in came(texts(looks[begins].get("things")), shown) if text not in new]
		found.append(Result(check, [text for text in shown if text in new], wrong, True, shown, _took(looks, end, check)))
		begins = end
	return found


def _errorsAt(looks, number):
	return int(looks[number].get("errors") or 0)


def _numbers(text):
	"""The numbers in a text, each with how many places after the point it was written with."""
	found = []
	for hit in re.finditer(r"(?<![\w.])-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|(?<![\w.])-?\d+(?:\.\d+)?|(?<![\w.\d])-?\.\d+", str(text)):
		word = hit.group(0).replace(",", "")
		found.append((float(word), len(word.partition(".")[2])))
	return found


def fits(shows, said):
	"""Whether what must come is in what came: a number also where it is rounded otherwise, "1 to 6" as any number from one to the other, words in any case and without their marks."""
	whole = "\n".join(said)
	between = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*(?:to|-|–)\s*(-?\d+(?:\.\d+)?)\s*", str(shows))
	if between:
		low, high = float(between.group(1)), float(between.group(2))
		return any(low <= number <= high for number, _places in _numbers(whole))
	wanted, there = _numbers(shows), _numbers(whole)
	for number, places in wanted:
		if not any(abs(number - other) <= 0.5 * 10 ** -min(places, more) + 1e-9 for other, more in there):
			return False
	left = re.sub(r"[-\d.,]*\d[\d.,]*", " ", str(shows))
	simple = lambda text: " " + re.sub(r"[^\w]+", " ", text.lower()).strip() + " "  # noqa: E731
	# With a number that is right, its unit may be written otherwise: "7.5 km" is "7.50 kilometers".
	return bool(wanted) or not left.strip() or simple(left) in simple(whole)


# --- Days ---

_DAYS = re.compile(
	r"\b(?:today|tomorrow|yesterday|dates?|datetime|date\.today|days? (?:left|until|till|since|between|from now|ago|old)|weeks? (?:left|until|since|ago)|weekdays?|calendar|birthdays?|holidays?|how old|DateTime|new Date|LocalDate|time\.localtime|strftime)\b", re.IGNORECASE)
_WEEK = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")


def aboutDays(words, source=""):
	"""Whether what a program says depends on which day it is."""
	return bool(_DAYS.search(f"{words}\n{source}"))


def _day(day):
	return f"{_WEEK[day.weekday()]}, {_MONTHS[day.month - 1]} {day.day}, {day.year}"


def days(today=None):
	"""What day it is and which days are near, from the computer's clock: no model knows the first, and none has to count the others. Without it Qwen4 35B A3B wanted the next holiday to be Juneteenth, on
	Christmas Eve (inside NVDA, 2026-12-24)."""
	today = today or datetime.date.today()
	after = lambda count: _day(today + datetime.timedelta(days=count))  # noqa: E731
	return f"The program runs today, and today is {_day(today)}. In 1 day it is {after(1)}, in 10 days {after(10)}, in 100 days {after(100)}. 10 days ago it was {after(-10)}. Use no other day as today."


# --- What the user's model is asked ---

SYSTEM = (
	"A person asked for a small program, and it is written. Say how it is tried, so that a mistake in it comes out. Work out what is right from what the person asked for, step by step in how, and not from what the program does. "
	"Each test: what goes into which field, which button is pressed, and in shows only the number or the few words that must then be in what the program says. "
	"Take small, simple numbers whose right answer is certain. Where the answer is another one each time, write the lowest and the highest number with the word to between them. Every test tries something else.")
CONSOLE = (
	"A person asked for a small program, and it is written. It asks its questions in text, and each line that is typed answers one of them. Say how it is tried, so that a mistake in it comes out. Work out what is right from what the person "
	"asked for, step by step in how, and not from what the program does. Each test: the lines that are typed, in the order the program asks for them, and in shows only the number or the few words that must then be in what it says. "
	"Take small, simple numbers whose right answer is certain. Where the answer is another one each time, write the lowest and the highest number with the word to between them. Every test tries something else.")
ROOM = 700
# How long what must come may be: the engine ends a longer one in the middle of a word.
SHOWS_CHARS = 60


def form(there, words, source="", how="", today=None):
	"""(system, user, schema, room) for the tests of a program with a window or, where there is none, for one that asks in text."""
	about = f"The person asked: {words}" + (f"\n\nHow it is worked out: {how}" if how else "") + (f"\n\n{days(today)}" if aboutDays(words, source) else "")
	text = {"type": "string", "maxLength": SHOWS_CHARS}
	if there is None:
		item = {"type": "object", "additionalProperties": False, "required": ["types", "how", "shows"], "properties": {
			"types": {"type": "array", "maxItems": 8, "items": text}, "how": {"type": "string", "maxLength": 200}, "shows": text}}
		return CONSOLE, about + (f"\n\nThe program:\n{source}" if source else ""), _list(item), ROOM
	shown = []
	for field in there.fields:
		shown.append(f"- {field.label}: " + (f"one of {', '.join(field.options)}" if field.options else "on or off" if field.kind in ("CheckBox", "RadioButton") else "is typed into"))
	item = {"type": "object", "additionalProperties": False, "required": ["fields", "press", "how", "shows"], "properties": {
		"fields": {"type": "array", "maxItems": len(there.fields), "items": {
			"type": "object", "additionalProperties": False, "required": ["field", "value"], "properties": {"field": {"type": "string", "enum": [field.label for field in there.fields]}, "value": text}}} if there.fields else {
			"type": "array", "maxItems": 0, "items": text},
		"press": {"type": "string", "enum": [button.label for button in there.buttons]}, "how": {"type": "string", "maxLength": 200}, "shows": text}}
	return SYSTEM, (
		about + "\n\nIts fields:\n" + ("\n".join(shown) or "- none") + "\n\nIts buttons: " + ", ".join(button.label for button in there.buttons) + "." + (f"\n\nThe program:\n{source}" if source else "")), _list(item), ROOM


def _list(item):
	return {"type": "object", "additionalProperties": False, "required": ["tests"], "properties": {"tests": {"type": "array", "minItems": 1, "maxItems": MAX_CHECKS, "items": item}}}


def _mustCome(text):
	"""What must come, from what the model wrote there. It tells about the words instead of writing them, and the engine cuts what is too long: The result area starts with the line "Next 1 US public hol. Held word for
	word against the window, that sent Goose back twice for a program that was right (inside NVDA, 2026-12-24). So the words in its quotes count, and a word that was cut in two does not."""
	whole = re.sub(r"\s+", " ", str(text or "")).strip()
	# Counted by the engine as JSON writes it, a quote is two signs.
	cut = len(json.dumps(str(text or ""), ensure_ascii=False)) - 2 >= SHOWS_CHARS - 2
	inner = re.match(r"^[^\"\u201c\u201d]+[\"\u201c]([^\"\u201c\u201d]+)([\"\u201d]?)", whole)
	if inner:
		# A quote that is not closed is one that was cut.
		whole, cut = inner.group(1).strip(), not inner.group(2)
	if cut and " " in whole:
		whole = whole.rsplit(" ", 1)[0]
	return whole.strip().strip("\"'").strip()


def checks(answer, there):
	"""The model's tests as checks; what names nothing of the window, says nothing or comes twice is left out."""
	found = []
	for item in (answer or {}).get("tests") or ():
		shows = _mustCome(item.get("shows"))
		if not shows or len(found) >= MAX_CHECKS:
			continue
		if there is None:
			check = {"types": [str(line) for line in item.get("types") or ()], "shows": shows, "by": MODEL}
		else:
			steps = []
			for one in item.get("fields") or ():
				field = next((field for field in there.fields if field.label == one.get("field")), None)
				value = str(one.get("value") or "")
				if field is None or field.options and value.lower() not in [option.lower() for option in field.options]:
					continue
				if field.kind in ("CheckBox", "RadioButton"):
					value = "on" if value.strip().lower() in ("on", "yes", "true", "checked", "1") else "off"
				steps = [step for step in steps if step != field.step(value) and (step["kind"], step["name"], step["nth"]) != (field.kind, field.name, field.nth)] + [field.step(value)]
			button = next((button for button in there.buttons if button.label == item.get("press")), None)
			if button is None:
				continue
			check = {"steps": steps + [button.step()], "shows": shows, "by": MODEL}
		if not any({**other, "shows": ""} == {**check, "shows": ""} for other in found):
			found.append(check)
	return found


WRONG_ONE, THE_PROGRAM, THE_TEST = "wrong", "the program", "the test"
JUDGE = (
	"A small program was tried, and what it said is not what the test wanted. Say which of the two is wrong. Work the right answer out yourself from what the person asked for, in how, before you decide. "
	"The program is right where it says the same thing in other words or with other rounding, and where the test wants something the person never asked for.")
CHANGED = (
	"A person had a program changed, and it now does something else than before the change. Say whether the person asked for just that. What they did not ask for has to stay as it was.")


def judgement(result, words, source="", today=None):
	"""(system, user, schema, room): who is wrong where an example did not come out, the program or the example. how is long enough for a reason: with a single word there ("program", "wrong"), Qwen4 35B A3B judged the
	same program one way and the other (inside NVDA, 2026-12-24)."""
	schema = {"type": "object", "additionalProperties": False, "required": ["how", WRONG_ONE], "properties": {"how": {"type": "string", "minLength": 40, "maxLength": 240}, WRONG_ONE: {"type": "string", "enum": [THE_PROGRAM, THE_TEST]}}}
	there = f"\nIts window says now: {_quoted(result.all)}" if not result.came and result.all and not result.fault else ""
	return JUDGE, (
		f"The person asked: {words}" + (f"\n\n{days(today)}" if aboutDays(words, source) else "") + f"\n\nThe test: {asDone(result.check)}\nIt wants: {result.check.get('shows')}\nThe program said: {_said(result)}{there}"
		+ (f"\n\nThe program:\n{source}" if source else "")), schema, 260


def wasAsked(result, words, before):
	"""(system, user, schema, room): whether a difference to the program as it was is what the person asked for. before: what it said then."""
	schema = {"type": "object", "additionalProperties": False, "required": ["how", "asked"], "properties": {"how": {"type": "string", "maxLength": 200}, "asked": {"type": "boolean"}}}
	return CHANGED, f"The person asked: {words}\n\n{asDone(result.check)}\nBefore the change it said: {_quoted(before)}\nNow it says: {_said(result)}", schema, 220


# --- In words ---

def asDone(check):
	"""What is done in a check, as a person would tell it: "10000 typed into Number of steps, then Convert pressed"."""
	if "types" in check:
		typed = check["types"]
		return (f"{check['said_as']} each time it asks" if check.get("said_as") else "Nothing typed" if not typed else "Typed: " + ", then ".join(line or "nothing" for line in typed))
	if check.get("starts"):
		return "started"
	if check.get("said_as"):
		press = [step for step in check["steps"] if step["do"] == PRESS]
		return f"{check['said_as']}, then {_plain(press[-1]['name'])} pressed"
	parts = []
	for step in check["steps"]:
		name = _plain(step["name"]) or "a field without a name"
		if step["do"] == PRESS:
			parts.append(("then " if parts else "") + f"{name} pressed")
		else:
			parts.append(f"{step['value'] or 'nothing'} {_FIELDS.get(step['kind'], 'typed into')} {name}")
	return ", ".join(parts)


def _quoted(said):
	return "nothing" if not said else "\"" + "; ".join(re.sub(r"\s+", " ", text) for text in said) + "\""


def _said(result):
	if result.fault:
		return f"it stopped with the error {result.fault}"
	return _quoted(result.came) if result.came or not result.all else "nothing new"


def _begins(check):
	"""asDone at the start of a sentence: what was typed stays as it was typed, so a word is put before it."""
	text = asDone(check)
	return ("Right at the start" if check.get("starts") else text[:1].upper() + text[1:] if "types" in check else "With " + text)


def wrong(result):
	"""One thing that is not right, in one line, the same for the user and for Goose's model."""
	what = _begins(result.check)
	if result.fault:
		return f"{what}: the program stops with an error, {result.fault}."
	if "said" in result.check:
		return f"{what}: it says {_said(result)}, and before this change it said {_quoted(result.check['said'])}, which nobody asked to change."
	return f"{what}: it says {_said(result)}, and it must say {result.check['shows']}."


def task(bad):
	"""What Goose is asked next. bad: the results that are not right."""
	stops = any(item.fault for item in bad)
	return (
		"VisionClaw tried the program as a person works it, and this is not right yet:\n" + "\n".join("- " + wrong(item) for item in bad[:6])
		+ "\nCorrect that in the program itself and change nothing else."
		+ (" Whatever is typed, the program never stops with an error: it says in plain words what is wrong with what was typed, and goes on." if stops else ""))


class Outcome:
	"""What the tests of one program came to. tried: how many of plain code's own tries went through; right, wrong: results of examples; taken: how many examples were wrong themselves; why: why it could not be
	tested; older: faults it had before this task, which the person did not ask to have corrected; own: what the project's own tests came to, (how many, how many failed), or None; kept: how many of the examples are from before this task."""

	def __init__(self):
		self.tried, self.right, self.wrong, self.taken, self.why, self.own, self.kept, self.started = 0, [], [], 0, "", None, 0, False
		self.kinds = []
		self.older = []  # what stopped the program with an error before this change already

	def __bool__(self):
		return bool(self.tried or self.right or self.wrong or self.own or self.why)

	def text(self, project):
		"""What the user hears of it."""
		if self.why:
			return f"VisionClaw did not test what this program does: {self.why}. So try it yourself."
		parts = []
		if self.tried or self.started:
			parts.append("VisionClaw tested it where nobody sees it: it starts" + (
				f", and {self.tried} {'try' if self.tried == 1 else 'tries'} went through without an error" + (f", also with {_listed(self.kinds)}" if self.kinds else "") if self.tried else "") + ".")
		count = len(self.right) + len([item for item in self.wrong if not item.fault or item.check.get("by")])
		if self.right:
			best = next((item for item in self.right if item.came), self.right[0])
			parts.append((f"{len(self.right)} of {count} examples came out right" if count > 1 else "The example came out right") + (f", such as: {asDone(best.check)}, and it says {_quoted(best.came[:3])}" if best.came else "") + ".")
			if self.kept:
				parts.append(f"{self.kept} of them {'is' if self.kept == 1 else 'are'} from before this change.")
		if self.own:
			ran, failed = self.own
			parts.append(f"The program's own {ran} {'test' if ran == 1 else 'tests'} passed." if not failed else f"{failed} of the program's own {ran} tests failed.")
		if self.older:
			parts.append("This was so before the change already: " + " ".join(wrong(item) for item in self.older[:3]) + (f" To have that corrected, say: correct what the test found in my {project} program." if not self.wrong else ""))
		if self.wrong:
			parts.append(("One thing is" if len(self.wrong) == 1 else f"{len(self.wrong)} things are") + " still not right. " + " ".join(wrong(item) for item in self.wrong) + f" To have that corrected, say: correct what the test found in my {project} program.")
		return " ".join(parts)


def _listed(items):
	items = list(dict.fromkeys(items))
	return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


# --- What is not tried this way ---

# A module of Python's counts where it is imported, not where a text or a list has a word like it.
_MODULES = r"(?:subprocess|socket|smtplib|ftplib|urllib|http\.client|requests|httpx|aiohttp|webbrowser|winreg|ctypes|pyautogui|pynput|keyboard|pyperclip|multiprocessing)"
_OUTSIDE = re.compile(
	rf"^[ \t]*(?:import[ \t][^\n#]*?\b{_MODULES}\b|from[ \t]+{_MODULES}\b|from[ \t]+(?:os|shutil)[ \t]+import[^\n#]*\b(?:remove|removedirs|unlink|rmdir|system|popen|startfile|kill|rmtree|move)\b)|"
	r"\bos\.(?:system|popen|startfile|remove|removedirs|unlink|rmdir|kill|exec\w+|spawn\w+)\b|\bshutil\.(?:rmtree|move)\b|\.(?:unlink|rmdir)\s*\(|"
	r"\b(?:Process\.Start|ProcessStartInfo|HttpClient|WebClient|HttpWebRequest|TcpClient|SmtpClient|RegistryKey|Registry\.\w+|File\.(?:Delete|Move)|Directory\.(?:Delete|Move)|Clipboard\.\w+|SendKeys\.\w+|DllImport|"
	r"std::process|std::net|fs::remove\w*|os/exec|net/http|child_process|fs\.(?:rm|unlink|rmdir)\w*|ProcessBuilder|Runtime\.getRuntime|java\.net\.|Files\.delete\w*|"
	r"ShellExecute\w*|CreateProcess\w*|WinHttp\w*|InternetOpen\w*|WSAStartup|RegSetValue\w*|DeleteFile\w*)\b|(?<![\w.])(?:unlink|system|remove)\s*\(\s*[\"\w]", re.MULTILINE)
# Places Windows itself names, which a start with a home of its own (prover.py) does not lead elsewhere, and a whole path in quotes.
_PLACES = re.compile(r"\b(?:GetFolderPath|SpecialFolder|SHGetKnownFolderPath|SHGetFolderPath\w*|StandardPaths|user\.home)\b|[\"'][A-Za-z]:(?:\\|/)")
_SOUND = re.compile(r"\b(?:Beep|MessageBeep|PlaySound\w*|SoundPlayer|SystemSounds|SpeechSynthesizer|SAPI\.SpVoice|mciSendString\w*|AudioContext|new Audio|speechSynthesis|javax\.sound|AudioTrack|pygame\.mixer|sounddevice|playsound)\b")
# The same on Linux: a whole path in quotes, and what reaches other programs over GLib, GTK or the message bus.
_HERE = re.compile(r"[\"'](?:/(?!dev/null\b|usr/bin/env\b)\w[\w.-]*(?:/|[\"'])|~/)|\bget_user_special_dir\b")
_BUS = re.compile(r"\bGio\.(?:Subprocess|AppInfo|DBus|bus_|Socket|Network|Resolver)|\bGLib\.spawn|\b(?:show_uri|UriLauncher|FileLauncher|LaunchContext)\b|\b(?:dbus|pydbus|dasbus|Soup|WebKit|Xlib|evdev)\b|\bos\.(?:exec\w*|spawn\w*|posix_spawn\w*|kill|killpg|fork)\b")
_BLIND = re.compile(r"\b(?:tkinter|customtkinter|javax\.swing|java\.awt|pygame|turtle|pyglet|arcade|kivy)\b")


def notTried(text, quiet=False):
	"""Why a program is not tried by plain code, as the end of a sentence, or "". quiet: VisionClaw's own start keeps its sounds away (Python)."""
	if _OUTSIDE.search(text) or host.LINUX and _BUS.search(text):
		return "it can reach other programs, files or the internet, and a test could do that for real"
	if _PLACES.search(text) or host.LINUX and _HERE.search(text):
		return "it names a folder of yours outside its own, and a test could change your real files there"
	if not quiet and _SOUND.search(text):
		return "it makes sounds of its own, which you would hear in the middle of your work"
	if _BLIND.search(text):
		return "its window tells Windows nothing about its buttons and fields, so nothing can work it but a person"
	return ""


# --- The project's own tests ---

def ownTests(names):
	"""The language whose test tool runs the tests a project brings, or "". names: the project's files, with forward slashes."""
	for ident, pattern in (("python", r"(?:^|/)(?:test_[^/]*|[^/]*_test)\.py$"), ("go", r"_test\.go$"), ("node", r"(?:\.(?:test|spec)\.[cm]?js|(?:^|/)tests?/[^/]+\.[cm]?js)$"), ("rust", r"(?:^|/)tests/[^/]+\.rs$")):
		if any(re.search(pattern, name) for name in names):
			return ident
	return ""


def ownRead(text):
	"""(how many ran, how many failed) as a test tool wrote it, or None where it says neither."""
	text = str(text or "")
	hit = re.search(r"^Ran (\d+) tests?", text, re.MULTILINE)
	if hit:
		bad = re.search(r"^FAILED \(([^)]*)\)", text, re.MULTILINE)
		return int(hit.group(1)), sum(int(number) for number in re.findall(r"(?:failures|errors)=(\d+)", bad.group(1))) if bad else 0
	hit = re.search(r"^# tests (\d+)[\s\S]*?^# fail (\d+)", text, re.MULTILINE) or re.search(r"^ℹ tests (\d+)[\s\S]*?^ℹ fail (\d+)", text, re.MULTILINE)
	if hit:
		return int(hit.group(1)), int(hit.group(2))
	found = re.findall(r"^test result: \w+\. (\d+) passed; (\d+) failed", text, re.MULTILINE)
	if found:
		return sum(int(good) + int(bad) for good, bad in found), sum(int(bad) for _good, bad in found)
	good, bad = len(re.findall(r"^\s*--- PASS:", text, re.MULTILINE)), len(re.findall(r"^\s*--- FAIL:", text, re.MULTILINE))
	return (good + bad, bad) if good or bad else None


def ownTask(said):
	"""What Goose is asked where the project's own tests fail. said: the last of what the test tool wrote."""
	return (
		"VisionClaw ran the project's own tests, and not all of them pass. This is what the test tool wrote last:\n" + said.strip()[-1800:]
		+ "\nFind out for each whether the program or the test is wrong, from what the person asked for, and correct that one. Never delete a test, and never make it want less, only so that it passes.")


# --- What the user's words ask ---

_ASKS = re.compile(
	r"^(?:please |can you |could you |now )*(?:test(?: out)?|check|try out|run (?:the|all|all (?:of )?the) tests? (?:of|for|on|in)|retest)\s+(?:(?:whether|if|that) )?(?P<what>.+?)"
	r"(?:\s+(?:again|for (?:bugs?|errors?|crashes|mistakes|faults)|works?(?: (?:right|properly|correctly))?|still works?|and tell me what (?:is wrong|you find|fails)|is working))*[.!?]*$", re.IGNORECASE)
_FIX = re.compile(r"\b(?:correct|fix|repair)\s+(?:what|everything|the (?:things?|faults?|mistakes?|errors?|bugs?))\s+(?:(?:that )?(?:the|your|visionclaw'?s?)\s+)?tests?\s+found\b(?:\s+(?:in|with)\s+(?P<what>.+?))?[.!?]*$", re.IGNORECASE)


def wish(text):
	"""("test" or "fix", the words that name the program), or None."""
	text = re.sub(r"\s+", " ", str(text or "")).strip()
	hit = _FIX.search(text)
	if hit:
		return "fix", str(hit.group("what") or "").strip()
	hit = _ASKS.match(text)
	return ("test", hit.group("what").strip()) if hit else None
