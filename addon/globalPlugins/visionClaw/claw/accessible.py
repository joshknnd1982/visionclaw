# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Accessibility comes first in every program that is written, whatever its language, as plain logic.

The owner, 2026-12-22: "no matter what programming language end-user chooses to code in, accessibility apis and accessibility guidelines
must always be a priority for visionclaw code plus goose." So, in every language:

  says        what Goose is told with every task: accessibility before looks, and how the language's own controls reach a screen reader
  problems    what plain code finds in the files afterwards that certainly stands in a screen reader's way; it goes back to Goose
  report      what is said at the end: corrected, still there, or there before

A model is never asked whether something is accessible. Only what is certain from the text of a file is a problem here: a control made
with no label anywhere, a window drawn by a toolkit that tells Windows nothing. That none is found proves nothing, and that is said.

Read on 2026-12-22, and to be read again before a line here is changed:
  the web       Web Content Accessibility Guidelines 2.2 (w3.org/TR/WCAG22): 1.1.1, 1.3.1, 1.4.1, 2.1.1, 2.4.2, 2.4.3, 3.1.1, 3.3.2, 4.1.2,
                4.1.3; W3C's form tutorial (w3.org/WAI/tutorials/forms/labels); the ARIA practices ("No ARIA is better than bad ARIA")
  programs      W3C, "Guidance on Applying WCAG 2.2 to Non-Web ICT" (w3.org/TR/wcag2ict-22), also for programs in a console
  Windows       Microsoft Learn: "Ensuring that UI Elements are Correctly Named" (the label must come right before its control), "Using
                Dialog Boxes" (IsDialogMessage), "Walkthrough: Creating an Accessible Windows-based Application" (Windows Forms),
                "WPF: Setting the accessible name on an edit field"
  Java          Oracle, "Rules for Supporting Accessibility" (setLabelFor, setAccessibleName); java.awt.Toolkit (the property
                javax.accessibility.assistive_technologies); the Access Bridge's name in OpenJDK 21, jdk.accessibility, ProviderImpl.java
  Android       developer.android.com, "Make apps more accessible" (contentDescription, 48dp) and android.view.View
  Tk            the manual of Tk 9.1, "accessible": only from 9.1 on does Tk tell a screen reader anything

Measured the same day through MSAA, which NVDA uses for such windows, on a desktop of their own: Tk 9.0.4 of Python 3.15 gives no name for
any control, not for a button with a text on it, and calls a check box a button; wxPython 4.3.2 gives them all, a field by the wx.StaticText
right before it and a picture button by SetLabel or SetToolTip, and SetName or name= gives nothing; Windows Forms gives a field the text of
the Label before it. No NVDA imports.
"""
import ast
import html.parser
import os
import re

from . import languages as L

FIRST = (
	"Accessibility comes first, before looks and before extra features: the person who uses this program is blind and works it with a screen reader and the keyboard alone. "
	"Every control has a name a screen reader says, everything works from the keyboard in an order that makes sense, nothing is told by colour, place or a picture alone, and what "
	"changes by itself is told where a screen reader says it.")
CONSOLE = (
	"In a console, write plain lines from top to bottom, one thing to a line: never clear the screen, move the cursor, draw boxes or pictures of letters, or redraw a progress bar.")
PAGE = (
	"In a web page, use HTML's own elements for what they are: button, a, label, h1 to h6 in order, ul, table with th. Give html a lang and the page a title, every field a label tied to it with "
	"for and id, every picture an alt text. Never make a div or span do a button's work. Tell what changes in an element with role=\"status\". Use ARIA only where HTML has nothing for it.")
_NO_TOOLKIT = "{name} has no windows of its own, so make a console program, or where a window is wanted one web page that opens in the browser. "
_FORMS = (
	"Make a window with the standard controls of Windows Forms, which tell a screen reader what they are: put a Label right before each field, list and combo box in the tab order, with an & before its "
	"key letter, and set AccessibleName on what shows no text. Never draw a control yourself in Paint.")

_BY_LANGUAGE = {
	L.JAVA: "Make a window with Swing's standard components, which speak through the Java Accessibility API: tie each label to its field with setLabelFor, give buttons a setMnemonic, and call "
		"getAccessibleContext().setAccessibleName on what shows no text. Never paint a component yourself.",
	L.CSHARP: _FORMS, L.SHELL: _FORMS,
	L.C: "Make a window with the standard controls of Windows, which tell a screen reader what they are: a STATIC with the label is made right before each EDIT, COMBOBOX and LISTBOX, every control that is worked "
		"has WS_TABSTOP, and the message loop calls IsDialogMessage so that Tab moves between them. Never draw a control yourself.",
	L.NODE: _NO_TOOLKIT.format(name="Node.js") + PAGE, L.GO: _NO_TOOLKIT.format(name="Go") + PAGE, L.RUST: _NO_TOOLKIT.format(name="Rust") + PAGE, L.WEB: PAGE,
	L.ANDROID: "Use the platform's own widgets, which speak through Android's accessibility API to TalkBack: a TextView before each EditText with android:labelFor naming it, android:contentDescription on every "
		"ImageButton and on every picture that says something, android:accessibilityLiveRegion=\"polite\" on what changes by itself, and at least 48dp by 48dp for what is touched. Never draw a control yourself in onDraw.",
	L.OTHER: "Where it has a window, use only a toolkit whose controls are Windows' own and give each a name; else make a console program or a web page.",
}
_BY_LANGUAGE[L.CPP] = _BY_LANGUAGE[L.C]
_BY_LANGUAGE[L.KOTLIN] = _BY_LANGUAGE[L.JAVA]
_WX = (
	"Make a window with wxPython, which is on this computer and whose controls are Windows' own: a wx.StaticText is made right before each field, list and choice, which gives it its name, and SetLabel names a "
	"picture button (SetName does not reach a screen reader). Never use tkinter, pygame or turtle for a window: a screen reader finds nothing in it.")
_NO_WX = (
	"wxPython is not on this computer, so make a console program, or where a window is wanted one web page that opens in the browser. Never use tkinter, pygame or turtle for a window: a screen reader finds "
	"nothing in it. ")


def says(ident="", wx=False):
	"""What Goose is told about accessibility with a task. ident: the language (claw/languages.py), "" where none is named: Goose mostly takes
	Python then. wx: whether wxPython is on this computer."""
	own = _WX if wx else _NO_WX + PAGE
	if ident == L.WEB:
		return f"{FIRST} {PAGE}"
	if ident == L.ANDROID:
		return f"{FIRST} {_BY_LANGUAGE[ident]}"
	return f"{FIRST} {CONSOLE} " + (own if ident in (L.PYTHON, "") else _BY_LANGUAGE.get(ident, _BY_LANGUAGE[L.OTHER]))


# --- What plain code finds in the files ---

class Problem:
	"""One thing that stands in a screen reader's way. file: as it is named in the project; line: 0 where it is the whole file. text: for Goose,
	exact; plain: for the user, a few words that name no code; kind: what is one and the same."""

	__slots__ = ("file", "line", "text", "plain", "kind")

	def __init__(self, file, line, kind, text, plain):
		self.file, self.line, self.kind, self.text, self.plain = file, line, kind, text, plain

	@property
	def key(self):
		# Without the line: a line above it does not make it another one.
		return (self.file.lower(), self.kind, self.text)

	def __repr__(self):
		return f"Problem({self.file}:{self.line}, {self.kind})"


MAX_FILES, MAX_BYTES, MAX_TOLD = 300, 1024 * 1024, 12
_SKIPPED = frozenset(("node_modules", "__pycache__", "venv", ".venv", "env", "build", "dist", "target", "obj", "bin", "site-packages"))
# Toolkits that draw their controls themselves and tell Windows nothing of them. Tk is measured; the others draw into one surface.
_DRAWN = {"tkinter": "Tkinter", "customtkinter": "CustomTkinter", "turtle": "turtle graphics", "pygame": "pygame", "pyglet": "pyglet", "arcade": "Arcade", "kivy": "Kivy", "dearpygui": "Dear PyGui"}
# A game drawn as a picture can still be played by ear, where it speaks.
_SPEAKS = re.compile(r"\b(?:accessible_output[23]?|cytolk|pyttsx3|SAPI\.SpVoice|nvdaControllerClient|SpeechSynthesizer|win32com)\b", re.IGNORECASE)
_GAMES = ("pygame", "pyglet", "arcade")
_NO_TEXT_INPUTS = frozenset(("hidden", "submit", "reset", "button", "image"))
_NATIVE = frozenset(("a", "button", "input", "select", "textarea", "summary", "option", "label", "area", "video", "audio", "body", "html", "form", "details", "dialog"))


class _Page(html.parser.HTMLParser):
	"""What of a web page's own text certainly stands in the way."""

	def __init__(self, source):
		super().__init__(convert_charrefs=True)
		self.found, self.labelled, self.fields, self.open = [], set(), [], []
		self.title, self.inTitle, self.whole = "", False, re.search(r"<html\b", source, re.IGNORECASE) is not None
		self.source, self.inLabel = source, 0
		self.feed(source)
		self.close()

	def add(self, kind, text, plain, line=None):
		self.found.append((self.getpos()[0] if line is None else line, kind, text, plain))

	def handle_starttag(self, tag, attrs):
		has = {name: (value or "").strip() for name, value in attrs}
		named = has.get("aria-label") or has.get("aria-labelledby") or has.get("title")
		hidden = has.get("aria-hidden") == "true" or "hidden" in has
		if tag == "html" and not has.get("lang"):
			self.add("lang", "the html element has no lang attribute", "the page does not say which language it is in")
		if tag == "title":
			self.inTitle = True
		if tag == "label":
			self.inLabel += 1
			if has.get("for"):
				self.labelled.add(has["for"])
		if tag == "img" and "alt" not in has and not named and not hidden and has.get("role") not in ("presentation", "none"):
			self.add("alt", f"the img {has.get('src', '')[:80]} has no alt attribute", "a picture has no description")
		if tag == "iframe" and not named and not hidden:
			self.add("frame", "an iframe has no title attribute", "a frame has no name")
		if (tag in ("select", "textarea") or tag == "input" and has.get("type", "text").lower() not in _NO_TEXT_INPUTS) and not named and not hidden and not self.inLabel:
			self.fields.append((self.getpos()[0], tag, has.get("id", ""), has.get("name") or has.get("id") or has.get("placeholder", "")))
		if tag == "input" and has.get("type", "").lower() == "image" and not has.get("alt") and not named:
			self.add("alt", "an input of the type image has no alt attribute", "a picture button has no name")
		if "onclick" in has and tag not in _NATIVE and not hidden and not (has.get("role") and "tabindex" in has):
			self.add("click", f"a {tag} is clicked (onclick) but is no control: make it a button", "something that is clicked cannot be reached with the keyboard")
		if re.fullmatch(r"\+?0*[1-9]\d*", has.get("tabindex", "")):
			self.add("tabindex", f"tabindex={has['tabindex']} changes the order of Tab: use 0 or none", "Tab goes through the page in a changed order")
		if tag in ("button", "a") and (tag == "button" or "href" in has):
			self.open.append([tag, self.getpos()[0], bool(named) or hidden, has.get("id", "")])
		elif self.open and (tag == "img" and has.get("alt") or named):
			self.open[-1][2] = True

	def handle_startendtag(self, tag, attrs):
		self.handle_starttag(tag, attrs)

	def handle_data(self, data):
		if self.inTitle:
			self.title += data
		# A sign of an icon or a cross is no name.
		if self.open and re.search(r"\w", data):
			self.open[-1][2] = True

	def handle_endtag(self, tag):
		if tag == "title":
			self.inTitle = False
		if tag == "label":
			self.inLabel = max(0, self.inLabel - 1)
		if self.open and self.open[-1][0] == tag:
			_tag, line, named, ident = self.open.pop()
			# One whose text a script writes has an id the script names.
			if not named and not (ident and len(re.findall(rf"\b{re.escape(ident)}\b", self.source)) > 1):
				self.add("empty", f"a {tag} has no text and no aria-label", "a button has no name" if tag == "button" else "a link has no name", line)

	def finish(self):
		for line, tag, ident, called in self.fields:
			if ident not in self.labelled or not ident:
				self.add("label", f"the {tag} {called[:60]}".rstrip() + " has no label tied to it with for and id", "a field has no label", line)
		if self.whole and not self.title.strip():
			self.add("title", "the page has no title", "the page has no title", 1)
		return sorted(self.found, key=lambda item: item[0])


def _page(source, _whole):
	return _Page(source).finish()


# A line of a picture made of signs, as small models draw dice and boards: no word in it, and a bar or a corner of a box. The line under
# the headings of a Markdown table is none.
_SIGNS = re.compile(r"^(?!\s*\|?[\s:|-]*--[\s:|-]*$)(?=.*[|\u2500-\u257f])(?=(?:.*\S){4}|\s*[|\u2502\u2551].{2,}[|\u2502\u2551]\s*$)[\s|+\-_=*#oO./\\\\()@\u2500-\u259f\u25a0-\u25cf\u2022\u00b7]+$")
_DRAWING = (
	"drawing", "a picture is drawn out of signs such as - and |, and a screen reader says every single sign: take the picture out and say in words what it shows", "it draws pictures out of signs")
_CLEARING = (
	"clear", "the program clears the screen or moves the cursor, so a screen reader loses what was said: take that out and write each new line below the one before", "it clears the screen")
_ESCAPES = re.compile(r"\x1b\[(?:[0-3]?J|\d*;?\d*[Hf]|\d*[A-D])")


def _drawn(texts):
	"""The line of the first of three or more such lines. texts: [(line, a text of the source as the program writes it)]."""
	lines = [at for at, text in texts for line in text.split("\n") if _SIGNS.match(line)]
	return [(lines[0], *_DRAWING)] if len(lines) >= 3 else []


def _console(source, clears=r"\bsystem\s*\(\s*\"(?:cls|clear)\b"):
	"""What a console program in a language with quotes and backslashes writes: the screen cleared, a picture of signs."""
	texts, first = [], re.search(clears, source)
	for match in re.finditer(r"\"((?:\\.|[^\"\\\n])*)\"|`([^`]*)`", source):
		text = match.group(1) if match.group(1) is not None else match.group(2)
		texts.append((source.count("\n", 0, match.start()) + 1, re.sub(r"\\(?:033|x1[bB]|u001[bB]|u\{1[bB]\}|e)(?=\[)", "\x1b", text).replace("\\n", "\n").replace("\\\\", "\\")))
	at = [source.count("\n", 0, first.start()) + 1] if first else [line for line, text in texts if _ESCAPES.search(text)][:1]
	return [(line, *_CLEARING) for line in at] + _drawn(texts)


def _plainConsole(source, _whole):
	return _console(_bare(source))


def _python(source, whole):
	try:
		tree = ast.parse(source)
	except (SyntaxError, ValueError, RecursionError):
		return []
	found, seen, made, labels = [], set(), [], 0
	texts = sorted((node.lineno, node.value) for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, str))
	clears = [node.lineno for node in ast.walk(tree) if isinstance(node, ast.Call) and node.args and re.search(r"(?:^|\.)(?:system|run|call|Popen)$", ast.unparse(node.func)) and re.search(r"['\"](?:cls|clear)\b", ast.unparse(node.args[0]))]
	found += [(line, *_CLEARING) for line in sorted(clears + [line for line, text in texts if _ESCAPES.search(text)])[:1]] + _drawn(texts)
	for node in ast.walk(tree):
		names = [item.name for item in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) and not node.level else []
		for name in names:
			root = name.split(".")[0]
			if root in _DRAWN and root not in seen and not (root in _GAMES and _SPEAKS.search(whole)):
				seen.add(root)
				found.append((node.lineno, "toolkit", f"{_DRAWN[root]} draws its controls itself, and a screen reader finds nothing in its window" + (
					": let the program say aloud what happens, or make it a console program or a web page" if root in _GAMES else ": make the window with wxPython, or make it a console program or a web page"),
					"its window is drawn in a way that tells a screen reader nothing"))
		if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id == "wx":
			if node.func.attr in ("StaticText", "StaticBox", "StaticBoxSizer"):
				labels += 1
			elif node.func.attr in ("TextCtrl", "ListBox", "CheckListBox", "Choice", "ComboBox", "ListCtrl", "TreeCtrl", "SpinCtrl", "Slider", "SearchCtrl"):
				made.append((node.lineno, node.func.attr))
	# "StaticText" anywhere: labels made by a helper, as in NVDA's own gui/guiHelper.py, are labels too.
	if made and not labels and not re.search(r"StaticText|StaticBox|Labell?ed", whole):
		found.append((made[0][0], "label", f"wx.{made[0][1]} and the other fields have no wx.StaticText made right before them, so they have no name", "its fields have no labels"))
	return found


def _any(source, whole, fields, names, text, plain="its fields have no labels", kind="label"):
	"""Fields are made in a file, and no file of the project names any: a label may be made by a helper in another file."""
	first = re.search(fields, source)
	if not first or re.search(names, source) or re.search(names, whole):
		return []
	return [(source.count("\n", 0, first.start()) + 1, kind, text, plain)]


def _bare(source, hashes=False):
	"""Source without its comments, each line kept where it was; texts in quotes stay."""
	keep = lambda found: found.group(0) if found.group(0)[0] in "\"'" else "\n" * found.group(0).count("\n")
	return re.sub(r"\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|/\*.*?\*/|//[^\n]*" + (r"|#[^\n]*" if hashes else ""), keep, source, flags=re.DOTALL)


def _java(source, whole):
	source = _bare(source)
	if "android." in source:
		return _any(source, whole, r"\bnew\s+EditText\s*\(", r"\b(?:setHint|setLabelFor|setContentDescription)\s*\(", "an EditText is made without setHint, and no TextView names it with setLabelFor") + _any(
			source, whole, r"\bnew\s+ImageButton\s*\(", r"\bsetContentDescription\s*\(", "an ImageButton is made without setContentDescription", "a picture button has no name", "alt")
	return _console(source) + _any(source, whole, r"\bnew\s+J(?:TextField|TextArea|PasswordField|FormattedTextField|ComboBox|List|Table|Tree|Spinner|Slider)\b", r"\b(?:setLabelFor|setAccessibleName)\s*\(",
		"the fields have no name: no label is tied to them with setLabelFor, and nothing calls setAccessibleName")


def _csharp(source, whole):
	source = _bare(source)
	return _console(source, r"\bConsole\s*\.\s*(?:Clear|SetCursorPosition)\s*\(") + _any(source, whole, r"\bnew\s+(?:[\w.]+\.)?(?:TextBox|RichTextBox|MaskedTextBox|ComboBox|ListBox|CheckedListBox|ListView|TreeView|NumericUpDown|TrackBar|DataGridView)\s*[({]",
		r"\bnew\s+(?:[\w.]+\.)?(?:Label|GroupBox)\s*[({]|\bAccessibleName\b|\bAutomationProperties\b", "the fields have no name: no Label comes right before them in the tab order, and no AccessibleName is set")


def _powershell(source, whole):
	return _any(source, whole, r"(?i)System\.Windows\.Forms\.(?:TextBox|RichTextBox|ComboBox|ListBox|CheckedListBox|ListView|TreeView|NumericUpDown|TrackBar)\b", r"(?i)System\.Windows\.Forms\.(?:Label|GroupBox)\b|\bAccessibleName\b",
		"the fields have no name: no Label comes right before them in the tab order, and no AccessibleName is set")


def _windows(source, whole):
	source = _bare(source)
	if not re.search(r"\bCreateWindow(?:Ex)?[AW]?\s*\(", source):
		return _console(source)
	found = _any(source, whole, r"(?i)\"(?:EDIT|COMBOBOX|LISTBOX|RICHEDIT\w*|SysListView32|SysTreeView32|msctls_trackbar32)\"|\bWC_(?:EDIT|COMBOBOX|LISTBOX|LISTVIEW|TREEVIEW)[AW]?\b", r"(?i)\"STATIC\"|\bWC_STATIC[AW]?\b",
		"the fields have no name: no STATIC with a label is made right before them")
	if re.search(r"\bIsDialogMessage|\bDialogBox|\bCreateDialog", whole):  # it may be in another file
		return found
	return found + _any(source, whole, r"(?i)\"(?:EDIT|BUTTON|COMBOBOX|LISTBOX)\"|\bWC_(?:EDIT|BUTTON|COMBOBOX|LISTBOX)[AW]?\b", r"\bIsDialogMessage", "the message loop does not call IsDialogMessage, so Tab does not move between the controls", "Tab does not move between its controls", "tab")


def _markup(source, whole):
	"""An Android layout, or a window of WPF."""
	found = []
	source = re.sub(r"<!--.*?-->", lambda comment: "\n" * comment.group(0).count("\n"), source, flags=re.DOTALL)
	android = "schemas.android.com" in source
	texts = set(re.findall(r"android:labelFor=\"@\+?id/([^\"]+)\"", source))
	for tag in re.finditer(r"<([\w.:]+)\b([^<>]*?)/?>", source, re.DOTALL):
		name, attrs, line = tag.group(1).split(".")[-1], tag.group(2), source.count("\n", 0, tag.start()) + 1
		if android and name in ("ImageButton", "ImageView", "FloatingActionButton") and "contentDescription" not in attrs and "importantForAccessibility=\"no" not in attrs:
			found.append((line, "alt", f"the {name} has no android:contentDescription", "a picture or picture button has no name"))
		elif android and name in ("EditText", "AutoCompleteTextView"):
			ident = re.search(r"android:id=\"@\+?id/([^\"]+)\"", attrs)
			if "android:hint" not in attrs and "contentDescription" not in attrs and not (ident and ident.group(1) in texts):
				found.append((line, "label", f"the {name} has no TextView that names it with android:labelFor, and no android:hint", "a field has no label"))
		elif not android and name in ("TextBox", "ComboBox", "ListBox", "ListView", "PasswordBox", "Slider", "DataGrid", "TreeView") and "http://schemas.microsoft.com/winfx" in source and "AutomationProperties." not in attrs:
			ident = re.search(r"\bName=\"([^\"]+)\"", attrs)
			if not (ident and re.search(rf"\bTarget=\"{{Binding[^\"]*\b{re.escape(ident.group(1))}\b", source)):
				found.append((line, "label", f"the {name} has no AutomationProperties.LabeledBy or AutomationProperties.Name", "a field has no label"))
	return found


_READERS = {
	".html": _page, ".htm": _page, ".py": _python, ".pyw": _python, ".java": _java, ".cs": _csharp, ".ps1": _powershell, ".c": _windows, ".cc": _windows, ".cpp": _windows, ".cxx": _windows,
	".xaml": _markup, ".xml": _markup, ".go": _plainConsole, ".rs": _plainConsole, ".js": _plainConsole}


def _files(folder):
	for at, folders, names in os.walk(folder):
		folders[:] = sorted(name for name in folders if name.lower() not in _SKIPPED and not name.startswith("."))
		for name in sorted(names):
			if os.path.splitext(name)[1].lower() in _READERS:
				yield os.path.join(at, name)


def _read(path):
	try:
		if os.path.getsize(path) > MAX_BYTES:
			return ""
		with open(path, encoding="utf-8-sig", errors="replace") as f:
			return f.read()
	except OSError:
		return ""


def problems(folder):
	"""What certainly stands in a screen reader's way in a project's files, as Problems. Nothing is run and nothing changed."""
	texts = {}
	for path in _files(folder):
		if len(texts) >= MAX_FILES:
			break
		texts[path] = _read(path)
	whole, found = "\n".join(texts.values()), []
	for path, source in texts.items():
		name = os.path.relpath(path, folder).replace(os.sep, "/")
		for line, kind, text, plain in _READERS[os.path.splitext(path)[1].lower()](source, whole) if source else ():
			found.append(Problem(name, line, kind, text, plain))
	return found


def more(found, before):
	"""The problems that were not there before a task: before is what problems gave then. Two alike count twice."""
	left, new = [item.key for item in before], []
	for item in found:
		if item.key in left:
			left.remove(item.key)
		else:
			new.append(item)
	return new


def wanted(found, words):
	"""The problems Goose is asked to correct: a toolkit the user themself named stays, and is only told of."""
	return [item for item in found if not (item.kind == "toolkit" and any(re.search(rf"\b{re.escape(name)}\b", str(words or ""), re.IGNORECASE) for name in (*_DRAWN, "tk", "turtle")))]


def asks(words):
	"""Whether the user's own words ask for accessibility itself: then what was there before is the task too."""
	return re.search(r"\b(?:in)?accessib|\bscreen ?readers?\b|\bnvda\b|\bjaws\b|\btalk ?back\b|\bnarrator\b|\bunlabel|\bwithout (?:a )?(?:labels?|names?)\b", str(words or ""), re.IGNORECASE) is not None


def _listed(found):
	return "\n".join(f"- {item.file}" + (f", line {item.line}" if item.line else "") + f": {item.text}." for item in found[:MAX_TOLD]) + (
		f"\n- And {len(found) - MAX_TOLD} more like these." if len(found) > MAX_TOLD else "")


def task(found):
	"""What Goose is asked after a round that left something in a screen reader's way."""
	return (
		"VisionClaw read the files of this folder for what stands in the way of a blind person with a screen reader. Correct all of this, keep everything else the program does as it is, and then "
		f"run or read it once more:\n{_listed(found)}")


def there(found):
	"""Added to a task that asks for accessibility: what plain code sees in the files already."""
	return f"What VisionClaw found in the files already:\n{_listed(found)}" if found else ""


def _plain(found):
	"""The problems for the user: each once, with how many, naming the files and no code."""
	kinds = {}
	for item in found:
		kinds.setdefault(item.plain, []).append(item.file)
	return "; ".join(f"{plain}" + (f", {len(files)} times" if len(files) > 1 else "") + " in " + ", ".join(dict.fromkeys(files)) for plain, files in kinds.items())


def report(first, left, old, name, looked=True):
	"""What the user hears of it, or "". first: what a round left and Goose was asked to correct; left: what is there now of the task's own;
	old: what was there before the task; name: the project. looked: whether the project has a window or page at all."""
	parts = []
	fix = f"To have it corrected, say: ask Goose to make my {name} project accessible."
	if left:
		parts.append(f"VisionClaw read the files for what stands in a screen reader's way, and this is still there: {_plain(left)}. {fix}")
	elif first:
		parts.append(f"VisionClaw found this in a screen reader's way, and Goose corrected it: {_plain(first)}.")
	if old:
		parts.append(f"This was there before and was left as it was: {_plain(old)}." + ("" if left else f" {fix}"))
	if not parts and looked:
		parts.append("VisionClaw read its files and found nothing in a screen reader's way; that is no proof that all of it reads well.")
	return " ".join(parts)


def shows(folder):
	"""Whether a project has a window or a page of its own, as far as its files say."""
	return any(path.lower().endswith((".html", ".htm", ".xaml")) or re.search(
		r"^\s*(?:import|from)\s+(?:wx|PyQt\d|PySide\d|tkinter|customtkinter|pygame|kivy)\b|\bjavax\.swing\b|\bSystem\.Windows\b|\bCreateWindow(?:Ex)?[AW]?\s*\(|\bandroid\.app\b", _read(path), re.MULTILINE) for path in _files(folder))


# --- When it runs ---

# The Java Access Bridge is off until somebody turns it on for the whole computer (jabswitch). Given to one program as it starts, it changes no setting.
JAVA_BRIDGE = "-Djavax.accessibility.assistive_technologies=com.sun.java.accessibility.AccessBridge"


def windowText(count, nodes, name):
	"""Said when a program's window came up and NVDA's own facts of it were read. count: controls without a name; nodes: how many controls
	NVDA was told of at all."""
	fix = f" To have it corrected, say: ask Goose to make my {name} project accessible." if name else ""
	if not nodes:
		return "The window tells NVDA nothing of what is in it, so it cannot be read or worked with NVDA as it is." + fix
	if count:
		return ("1 control" if count == 1 else f"{count} controls") + " in it " + ("has" if count == 1 else "have") + " no name for NVDA." + fix
	return ""
