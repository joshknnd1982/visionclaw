# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Scripts and add-ons for other screen readers than NVDA, as plain logic: which screen reader the user's words ask a script for, what Goose's model is told, what plain
code reads in what it wrote, and what the user is told about putting it in place.

The owner on 2026-12-24: "visionclaw plus visionclaw code plus goose must be smart enough to know if and when the user wants addons and or scripts made for various
screen readers, nvda, jaws for windows, sandfly and sReader android screen readers, and how to make and implement them."

How each is made was read on that day and never written from memory (docs/PLAN-attach-and-get.md has the facts with their sources):
- JAWS: the Script Manager's own help and the shipped scripts of the JAWS 2027 on the owner's computer. JAWS's help is Freedom Scientific's: its facts are said
  here in VisionClaw's own words, and nothing of it is copied.
- SandFly: its own scripting guide (github.com/aaron-gh/SandFly, docs/scripting.md; Apache 2.0).
- SReader: its maker says its scripts are Backtalk's, so Backtalk's scripting guide (github.com/trypsynth/backtalk, docs/scripting.md). SReader's own guide could
  not be read, and that is said to the user.

What is not done, and said: nothing is compiled, and no script was tried in its screen reader. JAWS's compiler is on a computer that has JAWS, but where it writes
its result could not be read, and it is not run for a user before it was tried once with the owner's yes. An NVDA add-on stays what it was (claw/codeplan.py,
languagetools.addon). No NVDA imports."""
import glob
import os
import re

JAWS, SANDFLY, SREADER, NVDA = "jaws-script", "sandfly-script", "sreader-script", "nvda"
# JAWS is JAWS for Windows, the screen reader by Freedom Scientific, which is part of Vispero (the owner, 2026-12-24: "when I mentioned Jaws, I meant freedom scientific
# vispero Jaws for windows"). It is named in full the first time the user hears of it.
NAMES = {JAWS: "a script for JAWS for Windows", SANDFLY: "a SandFly script", SREADER: "an SReader script"}
NOTES = {JAWS: "jaws-scripts", SANDFLY: "sandfly-scripts", SREADER: "sreader-scripts"}
# How often what plain code found in a script goes back to Goose's model.
ROUNDS = 1

_THING = r"(?:scripts?|add-?ons?|plug-?ins?|extensions?)"
_READER = {
	JAWS: r"(?:jaws|jfw|job access with speech)", SANDFLY: r"sand\s?fly", SREADER: r"s[\s-]?reader", NVDA: r"nvda"}
_NOT_THAT = r"(?!\s+(?:settings?|movie|film|review|video|folder|licen[cs]e))"
_LEAD = re.compile(r"^(?:(?:please|hey|ok|okay|now)[ ,]+)*(?:(?:can|could|would|will) you (?:please )?|i(?: would|'d) like you to |i (?:want|need) you to )?", re.IGNORECASE)
_ASKS = re.compile(r"^(?:what(?:'s|s)?|which|who|where|when|why|how|is|are|was|were|does|do|did|has|have|tell me|show me|open|start|close|quit|install|update|download|remove|explain)\b", re.IGNORECASE)


def named(text):
	"""Which screen reader the words ask a script or an add-on for: JAWS, SANDFLY, SREADER, NVDA or "". The reader's name stands right before the word for the
	script, or right after "for": "a JAWS script", "a script for SandFly"."""
	said = " ".join(str(text or "").split())
	for ident, name in _READER.items():
		if re.search(rf"\b{name}(?:\s+(?:screen\s?reader|for windows|for android))*\s+(?:lua\s+|javascript\s+|js\s+)?{_THING}\b", said, re.IGNORECASE) or re.search(
				rf"\b{_THING}\s+for\s+(?:the\s+|my\s+)?(?:(?:freedom scientific|vispero)(?:'s)?\s+)*{name}\b{_NOT_THAT}", said, re.IGNORECASE):
			return ident
	return ""


def wanted(text):
	"""The screen reader a script is to be written for where it is not NVDA, or "": a request to make one, never a question about one."""
	said = " ".join(str(text or "").split()).rstrip(" .!")
	rest = said[len(_LEAD.match(said).group(0)):]
	if not rest or said.endswith("?") or _ASKS.match(rest):
		return ""
	found = named(said)
	return found if found in NAMES else ""


# Accessibility comes first in a script too (the owner, 2026-12-24: "accessibility guidelines must be followed at all times").
_BLIND = (
	"The person who uses it is blind and works the screen reader with the keyboard or with touch, by speech and braille: everything a script does is said in words, nothing depends on sight, on a "
	"colour or on a place on the screen, and no key or gesture that the screen reader itself uses is taken away.")


def says(reader):
	"""What Goose's model is told with the task, in place of a language's kit."""
	if reader == JAWS:
		return (
			"Write it as a script for JAWS for Windows, the screen reader by Freedom Scientific, in JAWS's own script language. " + _BLIND + " Write these files into this folder and nothing else: the script's source, named after the program's "
			"executable with the ending .jss (default.jss only where the person asks for something that holds in every program); a key map of the same name with the ending .jkm where a key starts a "
			"script; and a file of the same name with the ending .jsd that gives each script's synopsis and description, which JAWS says in its keyboard help. Every script says what it did, so that "
			"nothing happens in silence. You cannot compile or run it here: look for no compiler and run nothing. The note jaws-scripts says how the language and the files are written.")
	if reader == SANDFLY:
		return (
			"Write it as a script for the SandFly screen reader for Android. " + _BLIND + " It is one Lua file in this folder, whose first statement is local manifest = { ... } with the fields id, name, author, "
			"minApiVersion and testedApiVersion, and which asks only for the permissions it uses. Every command says what it did. You cannot run it here: run nothing. The note sandfly-scripts "
			"says what a script may call.")
	return (
		"Write it as a script for the SReader screen reader for Android, whose scripts are those of Backtalk. " + _BLIND + " It is one JavaScript file in this folder that holds export const manifest = { ... } with "
		"the fields id, name and author, and which asks only for the permissions it uses. Every command says what it did. You cannot run it here: run nothing. The note sreader-scripts says what "
		"a script may call.")


def _texts(folder, endings):
	found = {}
	for at, folders, names in os.walk(folder):
		folders[:] = [name for name in folders if not name.startswith(".") and name not in ("attached", "dist")]
		for name in sorted(names):
			if name.lower().endswith(endings):
				try:
					with open(os.path.join(at, name), encoding="utf-8-sig", errors="replace") as f:
						found[os.path.relpath(os.path.join(at, name), folder).replace(os.sep, "/")] = f.read()
				except OSError:
					continue
	return found


def _lacks(block, fields, assign):
	return [field for field in fields if not re.search(rf"\b{field}\s*{assign}", block)]


def problems(reader, folder):
	"""What plain code can read as wrong in a script that was written: sentences, or []. Only what is certain from the screen reader's own guide: the files that have
	to be there, the manifest and its required fields, a script that is begun and not ended. Whether it does what was asked is not read."""
	found = []
	if reader == JAWS:
		sources = _texts(folder, (".jss",))
		if not sources:
			return ["There is no file with the ending .jss, which is the script's source."]
		for name, text in sources.items():
			code = re.sub(r";[^\n]*", "", text)
			scripts, ends = len(re.findall(r"(?im)^\s*script\s+\w+", code)), len(re.findall(r"(?i)\bendscript\b", code))
			functions, done = len(re.findall(r"(?im)^\s*(?:\w+\s+)?function\s+\w+\s*\(", code)), len(re.findall(r"(?i)\bendfunction\b", code))
			if scripts != ends:
				found.append(f"In {name}, {scripts} script{'' if scripts == 1 else 's'} begin and {ends} end: each begins with Script and its name and ends with EndScript.")
			if functions != done:
				found.append(f"In {name}, {functions} function{'' if functions == 1 else 's'} begin and {done} end: each ends with EndFunction.")
			if not scripts and not functions:
				found.append(f"{name} has no script and no function in it.")
		keys, known = _texts(folder, (".jkm",)), {one.lower() for text in sources.values() for one in re.findall(r"(?im)^\s*script\s+(\w+)", text)}
		for name, text in keys.items():
			if not re.search(r"(?m)^\s*\[[^\]\n]+\]\s*$", text):
				found.append(f"{name} has no section: its keys stand under a line such as [Common Keys].")
			for script in re.findall(r"(?m)^[^;\[\n=]+=\s*([A-Za-z_]\w*)", text):
				if script.lower() not in known:
					found.append(f"{name} gives a key to the script {script}, which no .jss file here has.")
		if known and not _texts(folder, (".jsd",)):
			found.append("There is no file with the ending .jsd, so JAWS's keyboard help has nothing to say about the scripts.")
		return found
	ending, opens, fields, assign = ((".lua",), r"^\s*(?:--[^\n]*\n\s*)*local\s+manifest\s*=\s*\{", ("id", "name", "author", "minApiVersion", "testedApiVersion"), "=") if reader == SANDFLY else (
		(".js",), r"\bexport\s+const\s+manifest\s*=\s*\{", ("id", "name", "author"), ":")
	sources = _texts(folder, ending)
	if not sources:
		return [f"There is no file with the ending {ending[0]}, which is the script."]
	main = sources.get("main" + ending[0]) or (next(iter(sources.values())) if len(sources) == 1 else None)
	if main is None:
		return [f"There are {len(sources)} files with the ending {ending[0]} and none is called main{ending[0]}: a script of several files has its start in that one."]
	begun = re.search(opens, main)
	if begun is None:
		return ["The script does not begin with its manifest: " + ("the first statement is local manifest = { ... }." if reader == SANDFLY else "it holds export const manifest = { ... }.")]
	lacking = _lacks(main[begun.end():begun.end() + 4000].split("\n}")[0], fields, assign)
	if lacking:
		found.append("The manifest lacks " + ", ".join(lacking) + ".")
	return found


def task(found):
	"""What goes back to Goose's model where plain code read something wrong."""
	return "VisionClaw read the script and found this, which keeps the screen reader from taking it. Correct it and change nothing else:\n" + "\n".join("- " + one for one in found)


def jawsFolders(environ=None):
	"""Where the JAWS on this computer keeps a user's own scripts: its folders, the newest version first. Only looked for, never written to."""
	environ = os.environ if environ is None else environ
	root = environ.get("APPDATA") or ""
	found = [path for path in glob.glob(os.path.join(root, "Freedom Scientific", "JAWS", "*", "Settings", "*")) if os.path.isdir(path)] if root else []
	return sorted(found, key=lambda path: path.split(os.sep)[-3], reverse=True)


def after(reader, folder, found=(), environ=None):
	"""What the user is told when the script is written: where it is, what was not done, and how it is put in place, as each screen reader's own guide has it."""
	files = sorted(_texts(folder, (".jss", ".jkm", ".jsd", ".jsm", ".jsh") if reader == JAWS else (".lua", ".zip") if reader == SANDFLY else (".js", ".zip")))
	named = ", ".join(files) if files else "no script file"
	wrong = (" VisionClaw read it and found: " + " ".join(found)) if found else ""
	if reader == JAWS:
		here = jawsFolders(environ)
		return (
			f"The script for JAWS for Windows, Freedom Scientific's screen reader, is written: {named}, in {folder}.{wrong} VisionClaw has not compiled it and has not tried it in JAWS. To put it into JAWS, copy these files into JAWS's folder for your own "
			"scripts" + (f", which on this computer is {here[0]}" if here else ", which is in your user folder under AppData, Roaming, Freedom Scientific, JAWS, its version, Settings and its language")
			+ ". Then open the file that ends in .jss in JAWS's Script Manager and press Control+S there: that saves and compiles it, and says where an error is. JAWS uses the compiled script, and a "
			"script of your own in place of the one that came with JAWS. Should JAWS behave badly in that program afterwards, take the files out of that folder again.")
	if reader == SANDFLY:
		return (
			f"The SandFly script is written: {named}, in {folder}.{wrong} VisionClaw has not tried it in SandFly. To put it on the phone, copy the file to the phone, for example into Downloads; then in "
			"SandFly's settings choose Scripts, Import script, and the file. SandFly names the permissions the script asks for before it installs it. To take it off again: the script's page in SandFly, Remove.")
	return (
		f"The SReader script is written: {named}, in {folder}.{wrong} VisionClaw has not tried it in SReader. SReader's maker says its scripts are those of Backtalk, and its own guide could not be read, "
		"so these are Backtalk's steps: copy the file to the phone; then under Scripts choose Import script, and the file. The permissions it asks for are named before it is installed. To take it off "
		"again: the script's page, Remove.")
