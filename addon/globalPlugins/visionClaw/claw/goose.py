# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the bridge to Goose, an AI agent for coding of its own (docs/PLAN-goose.md), as plain logic: what the
# user's words ask of it, how each thing Goose wants to do is judged and said in plain words, what its settings hold, and
# every sentence. Nothing here starts, installs or changes anything: goosebridge.py and goosetools.py do.
#
# Goose is aaif-goose/goose, "Goose Desktop", Apache 2.0, by the Agentic AI Foundation. The owner's answers to the plan's
# questions, 2026-12-21, decide the rest: installed only through winget and only after a question (the thirteenth
# exception under "Local only"); a model on this computer only; one yes for a task, and a question every time for a
# command that changes something, for anything outside the project folder and for what cannot be undone; a command plain
# code cannot explain is asked about with No as the default.
#
# Goose's own facts (its tools' names and fields, its settings) were read in its source at version 1.64.0 and tried
# against that program on 2026-12-21; read them again for a newer one. No NVDA dependencies.

import ast
import json
import os
import re

from . import attached, finder, goosehints, host, languages, modelrelay, namedpath, proving, psdescribe, pykeys, pyorder, readerscripts
from . import psrules as R

if host.LINUX:
	from ..onlinux import goosehere

# --- The programs, each installed only through winget, only after a question, at the version that was tried ---
# Read on 2026-12-21: `winget show`, and winget's own manifest of Git.Git. Never another source without the owner's yes:
# tests/test_goose.py fails when one of these changes.
GOOSE, GIT, GH = "goose", "git", "gh"
PACKAGES = {
	GOOSE: {
		"id": "goose", "name": "Goose", "source": "AgenticAIFoundation.gooseDesktop", "version": "1.64.0",
		"publisher": "the Agentic AI Foundation", "licence": "the Apache License 2.0", "size": 163337512,
		"url": "https://github.com/aaif-goose/goose/releases/download/v1.64.0/Goose-win32-x64-setup.exe",
		"sha256": "0bda3a2351f9043c9e8799396290cfa4d5e2b19d978b1845ff2881ec91acaf96", "scope": "",
	},
	GIT: {
		"id": "git", "name": "Git for Windows", "source": "Git.Git", "version": "2.56.1.2",
		"publisher": "the Git development community", "licence": "the GNU General Public License, version 2", "size": 0,
		"url": "https://github.com/git-for-windows/git/releases/download/v2.56.1.windows.2/Git-2.56.1.2-64-bit.exe",
		"sha256": "4666c08263a3d9e2b2631cc27a4b4b4fac67ce9815470b8fe10219dc09bd8b1f", "scope": "user",
	},
	GH: {
		"id": "gh", "name": "GitHub's own program, gh", "source": "GitHub.cli", "version": "2.108.0",
		"publisher": "GitHub", "licence": "the MIT License", "size": 0,
		"url": "https://github.com/cli/cli/releases/download/v2.108.0/gh_2.108.0_windows_amd64.msi",
		"sha256": "1b2c948f86d2735862ba60198e206139b8e1ddfe26e88f14d8278da8495dfa5c", "scope": "",
	},
}
# What Goose takes on the disk once it is installed, as measured on 2026-12-21.
INSTALLED_BYTES = 628982504
# The versions the bridge was tried with. Another one may work; that is said, never assumed.
TESTED = ("1.64.0",)


# What was measured with which model, by the catalog's ids (tests/live_goose.py, 2026-12-21; docs/STATUS.md). Add a model
# when it was measured, never from memory.
MEASURED = {
	"qwen4-35b-a3b-udq4kxl": "VisionClaw's makers measured this model with Goose: 8 of 8 small coding tasks came out right.",
}


def measured(entry):
	"""What is known of a model's work in Goose, in a sentence."""
	ident = str((entry or {}).get("id") or "").replace("-coder", "")
	if ident in MEASURED:
		return MEASURED[ident]
	return "VisionClaw's makers have not measured this model with Goose." + (
		" It is a small model, and Goose's work is long, so it may lose its way in it." if (entry or {}).get("small") else "")


def installArguments(package):
	"""winget's arguments for one of PACKAGES, as a list: nothing is quoted, so nothing can be quoted wrongly."""
	return (
		["install", "--id", package["source"], "--exact", "--source", "winget", "--version", package["version"]]
		+ (["--scope", package["scope"]] if package["scope"] else [])
		+ ["--silent", "--accept-package-agreements", "--accept-source-agreements", "--disable-interactivity"])


def removeArguments(package):
	return ["uninstall", "--id", package["source"], "--exact", "--silent", "--accept-source-agreements", "--disable-interactivity"]


def folder(environ=None):
	"""Where Goose's installer puts it for this user."""
	if host.LINUX:
		return os.path.dirname(goosehere.program())
	return os.path.join((environ or os.environ).get("LOCALAPPDATA", ""), "Programs", "Goose")


def program(environ=None):
	"""Goose's command-line program, which comes inside the desktop app and is what speaks the protocol."""
	if host.LINUX:
		return goosehere.program()
	return os.path.join(folder(environ), "resources", "bin", "goose.exe")


def desktop(environ=None):
	if host.LINUX:
		return goosehere.desktop()
	return os.path.join(folder(environ), "Goose.exe")


# --- What the user's words ask ---

SETUP, INFO, UPDATE, REMOVE, OPEN, TASK, PROJECT, CHANGES, UNDO, KEEP, PUBLISH, RUN, HINTS, HINT, TEST = (
	"goose_setup", "goose_info", "goose_update", "goose_remove", "goose_open", "goose_task", "goose_project",
	"goose_changes", "goose_undo", "goose_keep", "goose_publish", "goose_run", "goose_hints", "goose_hint", "goose_test")
JOBS = (TEST, HINTS, HINT, SETUP, INFO, UPDATE, REMOVE, OPEN, TASK, PROJECT, CHANGES, UNDO, KEEP, PUBLISH, RUN)
LOOKING = (INFO, CHANGES, HINTS)
# After one of these, "it" in the next request is the program they were about (claw/finder.py).
ABOUT_PROGRAMS = (TASK, RUN, TEST, CHANGES, UNDO, KEEP, PUBLISH)

_G = r"goose(?:\s+(?:desktop|app|agent|ai|program))?"
_LEAD = re.compile(
	r"^\s*(?:(?:hey|hi|ok|okay|so|now|then|well|please|kindly|just)\b[\s,]*|visionclaw\b[\s,]*|"
	r"(?:can|could|would|will) (?:you|visionclaw)(?: please)?\s+|i(?:'d| would) like (?:you )?to\s+|i want (?:you )?to\s+|"
	r"i need (?:you )?to\s+|let'?s\s+|go ahead and\s+|help me (?:to )?)+", re.IGNORECASE)
_BIRD = re.compile(
	r"\bmother goose\b|\bgoose\s*bumps?\b|\bwild goose\b|\bgoose (?:chase|down|egg|feather|fat|liver|neck|step)|\b(?:a|the|canada|grey|snow|"
	r"roast|cooked) goose\b(?! (?:app|agent|desktop|program|session|project|task|window|settings|hints?\b))|\bgeese\b|\bduck,? duck\b", re.IGNORECASE)
_ASKS = re.compile(r"^\s*(?:how|why|what(?:'s| is| does| are| kind)|who|when|where|is it|should|does|do i|may i|can i)\b", re.IGNORECASE)
_DOES = (
	r"write|make|build|create|code|program|develop|fix|repair|debug|correct|add|change|improve|refactor|rewrite|finish|"
	r"continue|test|convert|port|rename|update|remove|delete|clean|document|explain|look|check|find|read|generate|design|"
	r"set up|turn|try|run|start|implement|work")
_TO_GOOSE = re.compile(
	rf"^(?:please\s+)?(?:ask|tell|have|let|get|make|instruct|use)\s+{_G}\s*(?:to\s+|,\s*|:\s*|for\s+)?(?P<what>\S.*)$", re.IGNORECASE | re.DOTALL)
_GOOSE_FIRST = re.compile(rf"^(?:with\s+|using\s+)?{_G}\s*[,:]\s*(?P<what>\S.*)$", re.IGNORECASE | re.DOTALL)
_WITH_GOOSE = re.compile(rf"^(?P<what>(?:{_DOES})\b.*?)[\s,]+(?:with|using|in|through|by)\s+{_G}\s*[.!?]*$", re.IGNORECASE | re.DOTALL)
_NAME = r"(?:[\"\u201c'](?P<quoted>[^\"\u201d']{1,60})[\"\u201d']|(?P<name>[A-Za-z0-9][\w .+-]{0,59}?))"
_NEW = re.compile(
	rf"^(?:(?:start|make|create|begin|set up|open)\s+(?:me\s+)?(?:(?:a|an|the|my)\s+)?(?:new\s+)?|(?:a\s+)?new\s+)"
	rf"(?:(?:goose|coding|programming|code|software)\s+project|project(?=.*\b(?:for|with|in) goose$))"
	rf"(?:\s*,?\s*(?:called|named|with the name|by the name(?: of)?)\s+{_NAME})?(?:\s+(?:for|with|in) goose)?\s*[.!?]*$", re.IGNORECASE)
_IN_PROJECT = re.compile(
	r"\b(?:in|on|for|inside|to|of)\s+(?:my|the|our)?\s*(?:project|program project|coding project)\s+(?:called\s+|named\s+)?[\"\u201c']?(?P<after>[A-Za-z0-9][\w+-]*(?: [A-Z0-9][\w+-]*)*)[\"\u201d']?"
	r"|\b(?:in|on|for|inside|to|of)\s+(?:my|the|our)\s+(?P<before>[A-Za-z0-9][\w+-]*(?: [\w+-]+){0,3}?)\s+(?:coding |goose )?project\b", re.IGNORECASE)
_SIMPLE = (
	(REMOVE, rf"^(?:remove|uninstall|delete|get rid of|take off)\s+(?:the\s+)?{_G}(?:\s+(?:from|off)\b.*)?$|^i (?:do not|don'?t) (?:want|need|use) {_G}\b.*\b(?:remove|uninstall|delete) it$"),
	# Also with where the newer one comes from: "update Goose from the fork", "get the latest Goose from the original project" (goosefork.sourceSaid reads which).
	(UPDATE, rf"^(?:update|upgrade)\s+(?:the\s+)?{_G}(?:\s+(?:from|to|with)\s+.+)?$|^(?:look|check|is there|see if there is|see if there'?s)\b.*\b(?:newer|new|latest|later|update)\b.*\b{_G}\b.*$"
		rf"|^(?:get|install|download|fetch)\s+(?:me\s+)?the\s+(?:latest|newest|newer)\s+(?:version\s+of\s+)?{_G}(?:\s+(?:from|of)\s+.+)?$"),
	(SETUP, rf"^(?:set\s?up|install|download|get|configure|prepare)\s+(?:the\s+)?{_G}(?:\s+(?:for|on|so|up|with|and)\b.*)?$|^set\s+{_G}\s+up\b.*$|^(?:i (?:want|would like|'d like) )?(?:to )?(?:use |have )?{_G}\b.*\b(?:set it up|install it|get it|download it)$|^(?:set\s?up|connect)\s+(?:visionclaw|you|yourself)\s+(?:with|to|and)\s+{_G}$"),
	(OPEN, rf"^(?:open|start|launch|run|show(?: me)?|bring up)\s+(?:the\s+|up\s+)?{_G}(?:'s)?(?:\s+(?:own|window|for me|now))*$"),
	(INFO, rf"^(?:is|do i have|do we have|have i got|tell me (?:if|whether|about)|say (?:if|whether))\b.*\b{_G}\b.*$|^(?:what|which)\b.*\b(?:version|model|shell|mode|settings?)\b.*\b{_G}\b.*$"
		rf"|^{_G}\s+(?:status|info|information|version|settings?)$|^what (?:is|can|does|are) {_G}\b.*$|^(?:test|check)\s+(?:the\s+)?{_G}$"),
	(CHANGES, rf"^(?:tell me |say |show me )?(?:what|which)\b(?!\s+add-?ons?\b).*\b(?:(?:did|has|have)\s+)?{_G}\s+(?:do|did|done|did|change[ds]?|make|made|write|written|add(?:ed)?|touch(?:ed)?)\b.*$|^what (?:changed|is new|is different)\b.*\bproject\b.*$"),
	(UNDO, rf"^(?:undo|reverse|revert|take back|put back|roll back)\s+(?:all\s+|everything\s+)?(?:that\s+|what\s+)?{_G}(?:'?s)?\b.*$|^put\b.*\bback\b.*\bbefore {_G}\b.*$|^bring back (?:what|everything|all) (?:i|you|we) (?:undid|took back|put back)\b.*$"),
	(KEEP, rf"^(?:keep|save|accept)\s+(?:all\s+|everything\s+)?(?:that\s+|what\s+)?{_G}(?:'?s)?\s+(?:did|has done|made|changed|wrote|work|changes?)\b.*$"),
	(PUBLISH, r"^(?:publish|put|upload|push|share|send)\b.*\bproject\b.*\b(?:to|on|onto)\s+(?:my\s+)?git\s?hub\b.*$|^(?:publish|put|upload|push)\s+(?:it|this)\s+(?:to|on|onto)\s+(?:my\s+)?git\s?hub\b.*$"
		r"|^(?:publish|put|upload|push)\b.*\bmy\b.*\b(?:program|app|application|game|quiz|website|script|tool)\s+(?:to|on|onto)\s+(?:my\s+)?git\s?hub\b.*$"),
)
_SIMPLE = tuple((job, re.compile(pattern, re.IGNORECASE)) for job, pattern in _SIMPLE)
_AGAIN = re.compile(r"^bring back\b", re.IGNORECASE)
_PUBLIC = re.compile(r"\bpublic(?:ly)?\b|\beveryone can\b", re.IGNORECASE)
# A program, an app, a game or a website to be written, with no tool named (the setting gooseOffer).
_UNNAMED = re.compile(
	r"^(?:write|make|build|create|code|program|develop)\s+(?:me\s+)?(?:a|an|another)\s+"
	r"(?:(?!(?:for|the|in|on|of|to|that|this|with|my|from|and|or|as|by|at|hot\s?key|shortcut|note|list|file|folder|copy|backup|picture|"
	r"description|summary|memory|scratchpad|name|label|profile|setting|voice)\b)[\w#+'-]+\s+){0,4}"
	r"(?:program|app|application|game|website|web ?site|calculator|web app|utility|script|text adventure)\b(?!.*\b(?:nvda|add-?on|powershell|skill|chain|hotkey)\b)",
	re.IGNORECASE)
# The same said in other ways: "i want a little program that ...", "code me a timer", "make a morse code trainer in python", "write
# some code that ...", "can you program something that ..." (the owner, 2026-12-22: "smart enough to know that I want to code").
_NOT_CODE = re.compile(r"\b(?:nvda|add-?ons?|powershell|skills?|chains?|hot ?keys?|visionclaw|commands?(?![- ]?line)|excel|formula|macro|helper)\b", re.IGNORECASE)
# "A script that chimes when a check box is reached" is an add-on for NVDA, unless a language is named that no add-on is written in.
_FOR_NVDA = re.compile(r"\bwhen(?:ever)?\b.*\b(?:check ?box\w*|button|link|dialog|window|control|combo ?box|heading|focus|field)\b", re.IGNORECASE)
_PROGRAMS = r"(?:program|app|application|game|website|web ?site|web ?page|calculator|utility|script|tool|quiz)"
_CODES = re.compile(
	r"^(?:(?:code|program)\s+(?:me\s+)?(?:up\s+)?(?:a|an|another|some|something)\b(?!\s+(?:is|was|that is|has|and)\b)"
	r"|(?:build|code|program|make|create)\s+(?:me\s+|us\s+)?something\s+(?:that|which)\s+(?!i can (?:eat|cook|read|wear))"
	r"|(?:write|make|create|build)\s+(?:me\s+)?(?:some\s+|the\s+)?code\s+(?:that|to|for|which|in)\b"
	r"|(?:write|make|create|build|develop)\s+(?:me\s+)?(?:an?|another)\s+(?:[\w-]+\s+){0,3}?(?:command[- ]?line|console|terminal|cli|text[- ]mode|linux|windows|desktop)\s+(?:[\w-]+\s+){0,2}?(?:program|app|application|game|tool|utility|script)\b"
	r"|(?:write|make|create|build|design)\s+(?:me\s+)?(?:an?|another)\s+(?:[\w-]+\s+){0,3}?web ?(?:page|site)\s+(?:for|about|that|which|where)\b(?!.*\b(?:chat|conversation|answers?|talk|this|above)\b)"
	r"|(?:write|make|build|create|develop)\s+(?:me\s+)?(?:a|an|another|some|something)\b[^.?!]{0,80}\bin\s+(?:python|java ?script|html|typescript|java|c\+\+|c#|c|rust|go|ruby|kotlin|swift|visual basic|lua)\b"
	rf"|i(?:'d like| want| need| would like)\s+(?:to have |you to (?:write|make|build|code) )?(?:a|an)\s+(?:[\w-]+\s+){{0,3}}{_PROGRAMS}\s+(?:that|to|for|which|where|with)\b)", re.IGNORECASE)
_MAKES = re.compile(r"^(?:write|make|build|create|code|program|develop|design|put together|whip up|knock up|throw together|come up with|port|translate|convert|rewrite)\s+(?:me\s+|up\s+)?(?:a|an|another|some|something|my|the|this)\b", re.IGNORECASE)
# "I want to be able to type a word and get it back in morse, build that."
_BUILD_THAT = re.compile(r"^i(?:'d| would)?\s+(?:want|like|love|need|wish)\b.*\b(?:build|make|code|program|write|create) (?:that|it|this|one)(?: for me| please)*$", re.IGNORECASE)
# A change to the program of one of the user's own projects: "fix the bug in my garden program", "add sound to my dice game".
_CHANGES_PROGRAM = r"^(?:fix|correct|debug|improve|extend|finish|rewrite|update|change|add)\b.*\bmy\s+(?P<name>{names})\s+(?:program|app|game|script|website|quiz)\b"

# The same said as a wish or a complaint about a program of the user's own: "give my Garden program a window", "make my dice game talk with SAPI 5", "my Garden program closes too fast"
# (the owner, 2026-12-23: "always understand user intent"). {noun} may be missing only where the project's own name says what it is, such as "Dice game": "make my garden look nice" is no program.
_NOUN = r"(?:program|app|application|game|script|web ?site|web ?page|quiz|tool|utility|calculator|project)"
_WISHES_PROGRAM = (
	r"^(?:(?:let me|help me|i (?:want|need|would like|'d like) (?:you )?to)\s+)?(?:give|make|let|have|get|put|teach|allow|keep|add|set|change|fix|remove|take|turn|stop|speed|slow|translate|adapt|port|improve|rewrite)\b.*\b(?:my|the|our)\s+(?P<name>{names})(?P<noun>\s+NOUN)?\b"
	r"|^(?:my|the|our)\s+(?P<name2>{names})(?P<noun2>\s+NOUN)?\s+(?:always |still |just |often |sometimes )?(?:closes|vanishes|disappears|crashes|freezes|hangs|stops|fails|needs|should|must|does ?n[o']t|won'?t|can'?t|cannot|never|"
	r"says (?:nothing|the wrong)|shows (?:nothing|the wrong)|is (?:too|not|wrong|broken|silent|inaccessible|missing))\b").replace("NOUN", _NOUN)

_OF_A_PROGRAM = re.compile(
	r"\b(?:windows?|buttons?|menus?|speech|speaks?|talks?|voices?|sapi ?5?|sounds?|scores?|bugs?|errors?|crash\w*|features?|options?|settings?|accessib\w+|screen reader|nvda|orca|faster|slower|louder|quieter|keys?|keyboard|installer|closes?|"
	r"exe|languages?|levels?|timer|closed|starts?|works?)\b", re.IGNORECASE)


def makesNew(what):
	"""Whether the words are of a program that is not there yet: "write a dice game", never "add a score to it" or "rewrite my game"."""
	what = _spelled(what)
	return re.match(r"^(?!port|translate|convert|rewrite)", what, re.IGNORECASE) is not None and re.match(
		_MAKES.pattern.replace("|my|the|this", ""), what, re.IGNORECASE) is not None or bool(_CODES.match(what)) or bool(_BUILD_THAT.match(what))


def begins(where, model, expect="", slow="", private=False, cloud=""):
	"""Said in place of the question where the user lets Goose work by itself (the setting gooseAsk, "free") and everything it does can be
	put back. The owner, 2026-12-22: "visionclaw is for agentic vibe coders, it must be easy for the end-user and mostly automated"."""
	return " ".join(part for part in (
		f"Goose writes it now, in {where}, with the model {model}. VisionClaw then builds the finished program by itself.", cloud,
		"This chat is private, but Goose keeps a record of its own of what it was asked and did." if private else "", expect, slow, "NVDA+Alt+X stops it.") if part)


# --- A model that only talks about the program ---

_FENCE = re.compile(r"^[ \t]*(```+|~~~+)[ \t]*([\w+#.-]*)[^\n]*\n(.*?)^[ \t]*\1[ \t]*$", re.MULTILINE | re.DOTALL)
# More lines than this between two fences are code and no command to type.
CODE_LINES = 2
_ENDINGS = {
	languages.PYTHON: (("python", "py", "python3"), "main.py"), languages.NODE: (("javascript", "js", "node"), "main.js"), languages.C: (("c",), "main.c"), languages.CPP: (("cpp", "c++", "cc"), "main.cpp"),
	languages.CSHARP: (("csharp", "cs", "c#"), "Program.cs"), languages.GO: (("go", "golang"), "main.go"), languages.WEB: (("html",), "index.html"),
	# No file name: what is shown is noticed, and where it goes is the model's.
	languages.JAVA: (("java",), ""), languages.KOTLIN: (("kotlin", "kt"), ""), languages.RUST: (("rust", "rs"), ""), languages.ANDROID: (("java", "kotlin", "xml"), ""), languages.SHELL: (("powershell", "ps1"), "")}
# "# ... the rest is as before": a piece, whatever else is in it.
_LEFT_OUT = re.compile(r"^\s*(?:#|//).*(?:\.\.\.|\u2026|\brest of\b|\bunchanged\b|\bas before\b|\bexisting (?:code|methods?|functions?)\b|\bsame as\b)", re.IGNORECASE | re.MULTILINE)
_ASKS_ONLY = re.compile(r"^(?:how|what|why|which|where|who|when|explain|tell|show|describe|look|read|list|check|find|count|compare|does|do|is|are|can|could|would|should)\b", re.IGNORECASE)
WRITE_IT = (
	"Write the program now, whole, into a file in this folder with the tool write: the person hears nothing of code in an answer, and a program that is not in a file is not there. "
	"Then stop where it has a window, because VisionClaw starts that itself; else run it, and correct what fails.")


def codeIn(answer):
	"""The code a model shows in its answer: [(the language it names, the text)], without what is only a command or two."""
	return [(match.group(2).lower(), match.group(3)) for match in _FENCE.finditer(str(answer or "")) if sum(1 for line in match.group(3).splitlines() if line.strip()) > CODE_LINES]


def spoken(answer):
	"""A model's answer without the code in it, and without the words that only lead to it ("Here's the corrected code:"): the user never has to
	hear or read code, and what counts is in the files."""
	text = _FENCE.sub(lambda match: "\0" if sum(1 for line in match.group(3).splitlines() if line.strip()) > CODE_LINES else match.group(0), str(answer or "").replace("\0", ""))
	text = re.sub(r"[^\n.!?]*:[ \t*_]*\s*\0", "", text).replace("\0", "")
	return re.sub(r"\n{3,}", "\n\n", text).strip()


# How a program is started from a command line, and what may be wrong there.
_BY_COMMAND = re.compile(
	r"\b(?:terminal|command (?:prompt|line)|console window|powershell window|navigate to|change (?:to|into) the (?:project )?(?:folder|directory)|execut(?:e|ion) permissions?|(?:python3?|py|node)\s+[\w./\\-]+\.\w+|pip install)\b|"
	r"\b(?:python|node(?:\.js)?|wxpython) (?:is|are) (?:properly |correctly )?installed\b|"
	# Where it is to be saved: it is in its folder already.
	r"\b(?:save|copy|paste|put) (?:it|this|the (?:code|file|script|program|following)|this (?:code|file|script|program)) (?:as|to|in|into)\b|\bcurrent working directory\b|\bsame directory as the script\b", re.IGNORECASE)
_ITEM = re.compile(r"^\s*(?:[-*+\u2022]|\d+[.)])\s+")


# What a model says of the checks that come after it, which are over when the user hears it: "The window is ready for VisionClaw to open, and I'll fix anything the accessibility check finds" (inside NVDA, 2026-12-24).
_AFTERWARDS = re.compile(
	r"\bready for VisionClaw\b|\bVisionClaw (?:will|can(?: now)?|is going to) (?:now )?(?:open|start|launch|run|check|test|build)\w*\b|"
	r"\bI(?:'ll|\u2019ll| will| can) (?:then )?(?:fix|correct|address|adjust) (?:anything|whatever|any \w+|what)\b[^.!?]*\b(?:finds?|found|reports?|comes? (?:up|back)|turns? up)\b", re.IGNORECASE)


def withoutCommands(answer):
	"""A model's answer without how its program is started from a command line: VisionClaw has built the finished program and says itself how it is opened, and nobody is
	sent to a terminal. Found inside NVDA on 2026-12-23. The rest stays word for word."""
	sentences = re.compile(r"(?<=[.!?:])\s+(?=[A-Z])")
	out = lambda text: _BY_COMMAND.search(text) or _AFTERWARDS.search(text)
	lines = [(line, line if _ITEM.match(line) and not out(line) or not line.strip() else "" if _ITEM.match(line) else " ".join(
		one for one in sentences.split(line) if not out(one))) for line in str(answer or "").split("\n")]
	kept, after, lost = [], "", False  # from the end on: the next line that is left, and whether something between was taken out
	for was, line in reversed(lines):
		if not was.strip():
			kept.append("")
			continue
		if line.rstrip().endswith(":") and lost and not _ITEM.match(after):
			# It only led to what is gone: "To use it:".
			line = " ".join(sentences.split(line)[:-1])
		lost = not line.strip()
		if line.strip():
			after = line
			kept.append(line)
	return re.sub(r"\n{3,}", "\n\n", "\n".join(reversed(kept))).strip()


def changes(what):
	"""Whether a task asks for something to be written or changed, and not only for something to be told."""
	return not _ASKS_ONLY.match(str(what or "").strip())


# What asks for something to be done with a program and not to it: unless a word for a change is in it too ("run it and fix what fails").
_WITH_IT = re.compile(r"^(?:please\s+)?(?:re-?run|run|start|test|try|open|play|launch|build|compile|install|publish|commit|push|undo|review|explain|read|say what|see)\b", re.IGNORECASE)
_TO_IT = re.compile(r"\b(?:fix|correct|repair|chang\w+|add|mak(?:e|ing)|improv\w+|updat\w+|replac\w+|remov\w+|writ(?:e|ing)|let it|have it)\b", re.IGNORECASE)


def toBeChanged(what):
	"""Whether a task asks for a program that is there to be another one afterwards."""
	what = str(what or "").strip()
	return changes(what) and (not _WITH_IT.match(what) or _TO_IT.search(what) is not None)


def _isOf(word, text, words):
	"""Whether a piece of code in an answer is of the language: it says so, or it says nothing and is Python that makes something. The real Qwen3 14B showed its
	whole program without a language beside it (2026-12-23)."""
	if word or "python" not in words:
		return word in words
	try:
		return any(isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.ClassDef)) for node in ast.parse(text).body)
	except (SyntaxError, ValueError, RecursionError):
		return False


def shownFile(answer, ident):
	"""(a file's name, its text) where the answer shows the whole program as one piece of code in the language asked for, else None."""
	words, name = _ENDINGS.get(ident or languages.PYTHON, ((), ""))
	found = codeIn(answer)
	if not name or len(found) != 1 or not _isOf(*found[0], words):
		return None
	text = found[0][1]
	if name.endswith(".py"):
		try:
			compile(text, name, "exec", dont_inherit=True)
		except (SyntaxError, ValueError):
			return None
	return name, text


def newCode(answer, ident, texts):
	"""The pieces of the project's language in an answer that are in none of its files: what a model shows and did not write. texts: {a file: its
	text}. Pieces of another kind, such as what a program prints, are none."""
	words = _ENDINGS.get(ident or languages.PYTHON, ((), ""))[0]
	bare = lambda text: "\n".join(line.strip() for line in str(text).splitlines() if line.strip())
	there = [bare(text) for text in texts.values()]
	return [text for word, text in codeIn(answer) if _isOf(word, text, words) and not any(bare(text) in one for one in there)]


def replacing(answer, ident, texts):
	"""(a file of the project, its new text) where the answer shows a whole new version of the one Python file there is, else None: it is valid, has
	every class and function the file has at its top, starts itself where the file does, and is no mere piece of it. Found inside NVDA on
	2026-12-22: Qwen3 14B told of four improvements to a dice game and wrote none of them."""
	found, files = newCode(answer, ident, texts), [name for name in texts if name.lower().endswith((".py", ".pyw"))]
	if (ident or languages.PYTHON) != languages.PYTHON or len(files) != 1:
		return None
	# The same version shown several times is one version; a piece beside it, such as a use of the tool written out as text, is none.
	whole = {text.strip(): text for text in found if wholeVersion(files[0], texts[files[0]], text)}
	return (files[0], next(iter(whole.values()))) if len(whole) == 1 else None


def _top(text):
	"""(the classes and functions at the top of a Python file, whether it starts itself)."""
	names, starts = set(), False
	for node in ast.parse(text).body:
		if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
			names.add(node.name)
		elif isinstance(node, (ast.If, ast.While, ast.For, ast.With, ast.Try)) or isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
			starts = True
	return names, starts


FEW_LINES = 10


def wholeVersion(name, old, new):
	"""Whether a new text of a file is a whole version of the old one and no piece of it: nothing in it is said to be left out, it is at least half
	as long, and of Python it is valid, has every class and function the old one has at its top, and starts itself where that does. How long it is says
	nothing of a valid Python program of a few lines: one that asks for a number is shorter than one that reads it from its command line."""
	lines = lambda text: sum(1 for line in text.splitlines() if line.strip())
	few = name.lower().endswith((".py", ".pyw")) and lines(old) <= FEW_LINES and lines(new)
	if _LEFT_OUT.search(new) and not _LEFT_OUT.search(old) or lines(new) * 2 < lines(old) and not few:
		return False
	if not name.lower().endswith((".py", ".pyw")):
		return True
	try:
		made, itself = _top(new)
	except (SyntaxError, ValueError, RecursionError):
		return False
	try:
		had, starts = _top(old)
	except (SyntaxError, ValueError, RecursionError):
		return True  # the old one was none
	return had <= made and (itself or not starts)


def withStart(name, old, new):
	"""A new version of a Python file that lacks only the lines at the end with which the old one starts itself, with those lines put back; else None. Inside NVDA on 2026-12-24 a version was
	thrown away for that, and the next round took more than two minutes."""
	if not name.lower().endswith((".py", ".pyw")) or wholeVersion(name, old, new):
		return None
	try:
		tree = ast.parse(old)
		names, itself = _top(new)
	except (SyntaxError, ValueError, RecursionError):
		return None
	at = len(tree.body)
	while at and not isinstance(tree.body[at - 1], (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef, ast.Import, ast.ImportFrom)):
		at -= 1
	last = tree.body[at:]
	if itself or not last or not any(isinstance(node, ast.If) and "__name__" in ast.unparse(node.test) or isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) for node in last):
		return None
	made = new.rstrip() + "\n\n\n" + "\n".join(old.split("\n")[last[0].lineno - 1:]).strip("\n") + "\n"
	used = {node.id for one in last for node in ast.walk(one) if isinstance(node, ast.Name)} & _top(old)[0]
	# A class that lost one of its methods too is a piece of the program, whatever its end looks like.
	methods = lambda text: {(node.name, one.name) for node in ast.parse(text).body if isinstance(node, ast.ClassDef) for one in node.body if isinstance(one, (ast.FunctionDef, ast.AsyncFunctionDef))}
	return made if used <= names and methods(old) <= methods(made) and wholeVersion(name, old, made) else None


# How long a file may be that a model is handed whole and writes again whole, in characters.
WHOLE_CHARS = 12000


def writeAgain(name, text):
	"""Added to a correction of one short file: the model is handed the file and has one thing to do. Asked to find its own way, the real
	Qwen3 14B looked around twice and corrected nothing (2026-12-22, tests/live_goosewrites.py)."""
	return (
		f"This is the file {name} as it is now:\n\n```\n{text.rstrip()}\n```\n\nWrite all of it again with the tool write, to the path {name}: change what is asked for above, keep everything else, "
		"and leave nothing out.")


# Added to a change of a program that is there, where the round before changed nothing.
CHANGE_IT = "Nothing in the program was changed yet. Make the change now, in its file: the person cannot look for files, run commands or read code, and hears only what the finished program does."


def isNow(texts):
	"""The one short file of a program, put beside a change of it, so that no model has to look for it or guess what is in it; "" for a longer one or several files. texts: {name: text}."""
	name, text = next(iter(texts.items())) if len(texts) == 1 else ("", "")
	return f"The program is in the file {name.replace(chr(92), '/')}. This is it as it is now:\n\n```\n{text.rstrip()}\n```\n\nChange it there; everything that is not asked for stays as it is." if (
		text.strip() and len(text) <= WHOLE_CHARS) else ""


def theFiles(texts):
	"""The names of a program's files, for a model that is to change one of them. texts: {name: text}."""
	return f"The program's files are: {', '.join(str(name).replace(chr(92), '/') for name in list(texts)[:20])}. Read the one it is about, and change it with the tool edit."


# What is made beside a program and not in it.
_BESIDE = re.compile(
	r"\b(?:tests?|read ?me|manual|user guide|help (?:file|page)|documentation|licen[cs]e|change ?log|(?:another|a new|a separate|an? (?:text|csv|json|sound|settings|config\w*|word|help)) file|files|folders?|"
	r"modules?|librar(?:y|ies)|web ?(?:page|site)|icon|picture|translat\w+ (?:it )?(?:in)?to|(?:re)?write (?:it|this|the program|my program) in)\b", re.IGNORECASE)


def inItsFile(what):
	"""Whether a change is one of the program itself, so that its one file is all that has to be written."""
	return _BESIDE.search(str(what or "")) is None


def likely(what, texts):
	"""The file of a program a change is most likely about: the only one, or the one that has most of the words that tell something of it, and of those the last changed. texts: {name: text}, the last
	changed first."""
	telling = {word for word in re.findall(r"[a-z]{4,}", str(what or "").lower()) if word not in ("make", "that", "this", "with", "have", "when", "also", "program", "please", "should", "after", "every", "from", "instead")}
	names = list(texts)
	return max(names, key=lambda name: (sum(1 for word in telling if word.rstrip("s") in (name + " " + texts[name]).lower()), -names.index(name)), default="")


def lostParts(name, old, new):
	"""What is said to a model of a version that lacks a part of the program: which classes and functions, where that can be read."""
	names = []
	if name.lower().endswith((".py", ".pyw")):
		try:
			names = sorted(_top(old)[0] - _top(new)[0])
		except (SyntaxError, ValueError, RecursionError):
			names = []
	return "What you wrote last was not the whole program, so it was put back" + (f": {', '.join(names)} was missing from it." if len(names) == 1 else f": {', '.join(names)} were missing from it." if names else ".")


# An answer in which a model puts the work back into the user's hands, or speaks of files the user is to look for.
_HANDS_BACK = re.compile(
	r"\blet me know\b|\bwould you like\b|\bdo you want me\b|\bshall I\b|\b(?:please|you can|you should|you need to|you may want to) (?:check|verify|confirm|provide|share|run|open|make sure|locate|navigate|list)\b|"
	r"\b(?:file|path|folder|directory)\b(?:[^.\n]|\.(?=\S)){0,120}\b(?:cannot be found|can't be found|could not be found|not found|does not exist|doesn't exist|is missing|was moved)\b|\bif the file\b", re.IGNORECASE)


def handsBack(answer):
	"""Whether an answer asks the user to do or to look for something instead of having done it."""
	return _HANDS_BACK.search(str(answer or "")) is not None


def nothingWritten(rounds, declined=False, outside=()):
	"""Said where a new program was asked for and its project is still empty, as it really was."""
	again = "To try once more, say: tell Goose to continue."
	if outside:
		return f"Nothing was written into the project: with your yes, Goose's model wrote {outside[-1]}, outside it, where VisionClaw builds nothing. {again}"
	if declined:
		return f"Nothing was written: you said no to what Goose's model wanted to do, and it wrote no program. {again}"
	return f"Nothing was written: Goose's model wrote no program{f', also when it was asked again' if rounds > 1 else ''}. {again}"


def unchanged(times):
	"""What is said where a change was asked for and the program is as it was, after every try."""
	return (
		f"Nothing was changed: your program is as it was. Goose's model was asked {'once' if times == 1 else 'twice' if times == 2 else f'{times} times'} and did not make the change. "
		"Say what you want in other words, or choose a larger model with NVDA+Alt+M and ask again.")


def claims(answer):
	"""Whether a model's answer says that it changed something."""
	return re.search(
		r"\bI(?:'ve|\u2019ve| have| just)?\s+(?:now\s+|also\s+|successfully\s+)?(?:\w+ed\b[^.\n]{0,60}\band\s+)?(?:added|changed|fixed|corrected|improved|updated|made|replaced|removed|rewrote|rewritten|modified|implemented|enhanced|adjusted)\b"
		r"|\b(?:has|have) (?:now )?been (?:added|changed|fixed|corrected|improved|updated|replaced|removed|rewritten|modified|implemented|enhanced|adjusted)\b", str(answer or ""), re.IGNORECASE) is not None


def mended(text):
	"""A Python file in which a line break stands where the model meant the sign for one: print("\\n1: Roll") arrives with a real new line after the
	quote, because the model wrote one backslash too few for its tool. Python says for certain where that is; the lines are joined with the sign, and
	the result counts only where all of it is valid then. A single quote left over at the end of the file goes too, and so does a closing bracket at the
	end of a line that closes nothing. None where nothing was to be mended. Found with the real Qwen3 14B on 2026-12-22 and 23."""
	lines = str(text or "").replace("\r\n", "\n").split("\n")
	joined = 0
	while True:
		try:
			compile("\n".join(lines), "file", "exec", dont_inherit=True)
			return "\n".join(lines) if joined else None
		except (SyntaxError, ValueError) as e:
			at, place = getattr(e, "lineno", 0) or 0, (getattr(e, "offset", 0) or 0) - 1
			if re.match(r"unmatched '[)\]}]'", str(getattr(e, "msg", ""))) and 0 < at <= len(lines) and joined < 400 and place >= 0 and re.fullmatch(r"[)\]}]\s*", lines[at - 1][place:]):
				lines[at - 1] = lines[at - 1][:place]
				joined += 1
				continue
			if not re.match(r"unterminated (?:f-|t-)?string literal", str(getattr(e, "msg", ""))) or joined >= 400:
				return None
			if at == len(lines) and lines[-1][-1:] in ("\"", "'"):
				# A quote too many at the very end: the one that closed the tool's text.
				lines[-1] = lines[-1][:-1]
				joined += 1
				continue
			if not 0 < at < len(lines):
				return None
		lines[at - 1:at + 1] = [lines[at - 1] + "\\n" + lines[at]]
		joined += 1


def mend(folder, given):
	"""A file Goose wrote or changed in the project, mended where it is Python and broken that way. Returns whether it was."""
	path = _withoutPrefix(str((given or {}).get("path") or "")) if isinstance(given, dict) else ""
	full = os.path.realpath(os.path.join(folder, path))
	if not path.lower().endswith((".py", ".pyw")) or not os.path.normcase(full).startswith(os.path.normcase(os.path.realpath(folder)) + os.sep):
		return False
	try:
		if os.path.getsize(full) > 500000:
			return False
		with open(full, encoding="utf-8", newline="") as f:
			text = f.read()
		made = mended(text)
		# Valid, and it would stop as soon as it is started, or do nothing, all the same (claw/pyorder.py, pykeys.py).
		for better in (pyorder.ordered, pyorder.parented, pyorder.timed, pyorder.typable, pykeys.created, pykeys.panelled, pykeys.bordered, pykeys.valued, pykeys.styled, pykeys.emptied, pykeys.passing, pykeys.resumed, pykeys.selected):
			made = better(made if made is not None else text) or made
		if made is None:
			return False
		with open(full, "w", encoding="utf-8", newline="") as f:
			f.write(made)
	except (OSError, UnicodeError):
		return False
	return True


def tryIt(name):
	return f"The file {name} in this folder is a first version of it, which nobody has run yet. Read it, run it, and correct in the file what fails or is missing."


# A game played by ear is written in one word by many who play them: read as the two words the patterns know. Only for reading; what is handed on stays as it was said.
_ONE_WORD = re.compile(r"\baudio[\s-]?game(s?)\b", re.IGNORECASE)


def _spelled(text):
	return _ONE_WORD.sub(lambda found: "audio game" + found.group(1), str(text or ""))


def plain(text):
	"""The request without its greeting and polite beginning, its spaces and its last full stop."""
	text = " ".join(str(text or "").split())
	text = _LEAD.sub("", text).strip().rstrip(".!?").strip()
	return re.sub(r"(?:[\s,]+(?:please|thanks|thank you|right now|now))+$", "", text, flags=re.IGNORECASE).strip()


def projectIn(text):
	"""The name of the project the words point at ("in my Garden project"), or ""."""
	text = " ".join(str(text or "").split())
	found = _IN_PROJECT.search(text)
	name = (found.group("after") or found.group("before") or "").strip() if found else ""
	if not name:
		# "Make my Garden project accessible": without a word like "in", only a project the user has.
		# "Add a sound to my Garden program" says it as well, but not where a new one is to be written: "write a game like my Garden program".
		noun = r"(?:coding\s+)?project" if makesNew(plain(text)) else rf"(?:(?:coding\s+)?project|{_THING})"
		name = next((name for name in sorted(_state["projects"], key=len, reverse=True) if name.strip() and re.search(rf"\b(?:my|the|our)\s+{re.escape(name)}\s+{noun}\b", text, re.IGNORECASE)), "")
	return "" if name.lower() in ("new", "current", "last", "same", "whole", "coding", "goose", "this", "that", "") else name


# A finished program of a project to be run (claw/gooserun.py). A project counts only where it is one of the user's own, or the
# words say "project": "run my backup program" and "start my mail program" are about other programs.
_STARTS = r"(?:run|execute|start(?: up)?|launch|play|try(?: out)?|fire up|(?:let me |let us )(?:play|run|try|hear))"
_SHOWS = r"(?:open|show me|let me see)"
_THING = r"(?:program|app|application|game|script|website|web ?site|web ?page|page|tool|utility)"
_FILE = r"[\"\u201c']?(?P<file>[\w-][\w./\\-]*\.(?:pyw?|html?|ps1|js))[\"\u201d']?"
_BY_GOOSE = re.compile(rf"^(?:{_STARTS}|{_SHOWS})\s+(?:the|that|my|this)?\s*(?:{_THING}\s+)?(?:that\s+|which\s+|what\s+)?{_G}\s+(?:has\s+|just\s+)*(?:made|wrote|written|built|created)$", re.IGNORECASE)
_ENDING = r"(?:\s+(?:again|for me|once|once more|in (?:its|a|the)(?: own)?(?: small| little)? window|and (?:tell me|say|read(?: me)?|let me hear) what it (?:says|said|writes|prints)))*$"
_ANY_PROJECT = r"[A-Za-z0-9][\w+-]*(?: [\w+-]+){0,3}?"


_RUNS_FILE = re.compile(
	rf"^\W*(?:{_STARTS}\s*(?:the |my |this )?(?:{_THING}|file)?\s*(?:called|at|in|named)?|(?:run\s+)?(?:python3?|py|node|powershell|pwsh)(?:\s+-file)?)?\W*$", re.IGNORECASE)
# Options for a program, as they are typed after its name.
_GIVEN = re.compile(r"^\W*?(?:with (?:the options? )?)?(?P<given>--?[A-Za-z][^\r\n]*)$")


def _wholeName(said):
	"""A request with the whole name of a project in place of a part of it, where it is one project's alone: "run my countdown timer program" means Talking countdown timer, and "my
	dice program" the Dice game. Found inside NVDA on 2026-12-23: a project was opened as a file, after both models had been asked and in 42 seconds."""
	split = lambda text: re.findall(r"\w+", text.lower())  # noqa: E731
	names = [name for name in _state["projects"] if name.strip()]

	def whole(match):
		part, noun, rest = split(match.group("part")), match.group("noun"), split(said[match.start("part"):])
		found = []
		for name in names:
			own = split(name)
			if rest[:len(own)] == own:
				return match.group(0)
			if noun and part == [word for word in own if not re.fullmatch(_THING, word)] or len(part) > 1 and any(own[at:at + len(part)] == part for at in range(len(own))):
				found.append(name)
		if len(found) > 1 and len({re.sub(r"\s+\d+$", "", name).lower() for name in found}) == 1:
			# The same program written anew, each in a project with the next number: the newest is meant.
			found = [max(found, key=lambda name: int((re.search(r"\s(\d+)$", name) or [0, 1])[1]))]
		return match.group("lead") + found[0] + (noun or "") if len(found) == 1 else match.group(0)
	return re.sub(rf"(?P<lead>\b(?:my|our)\s+)(?P<part>[\w+'-]+(?:\s+[\w+'-]+){{0,4}}?)(?:(?P<noun>\s+{_THING})\b|(?=\s*$))", whole, said, count=1, flags=re.IGNORECASE)


def _runs(said):
	"""A finished program of a project the user wants run: {"job": RUN, "project", "file"}, or None."""
	if _BY_GOOSE.match(said):
		return {"job": RUN, "project": "", "file": "", "last": True}
	# A program's file written out by its whole path, or named alone: exactly that one, in a project or not (found inside NVDA on 2026-12-22).
	named = namedpath.find(said)
	if named is not None:
		if named.ending not in namedpath.WRITTEN or not _RUNS_FILE.match(named.before) or re.search(r"\.html?$", named.path) and not named.before:
			return None
		given = _GIVEN.match(named.after)
		if not given and not re.match(rf"^\W*(?:{_ENDING[3:-3]})*\W*$", " " + named.after, re.IGNORECASE):
			return None
		return {"job": RUN, "project": "", "file": "", "path": named.path, "given": given.group("given").strip() if given else ""}
	alone = re.match(rf"^{_STARTS}\s+(?:the\s+|my\s+)?(?:(?:program|script|file)\s+)?{_FILE}{_ENDING}", said, re.IGNORECASE)
	if alone:
		return {"job": RUN, "project": "", "file": alone.group("file")}
	known = "|".join(re.escape(name).replace("\\ ", r"\s+") for name in sorted(_state["projects"], key=len, reverse=True) if name.strip())
	name = rf"(?P<name>{known or '(?!)'})"
	own = r"(?:(?:my|the|our)\s+)?"
	for pattern in (
			rf"^(?:{_STARTS}|{_SHOWS})\s+(?:the\s+|my\s+)?(?:{_FILE}|{_THING})\s+(?:in|from|of|inside)\s+{own}(?:(?:coding\s+)?project\s+(?:called\s+)?(?P<after>{_ANY_PROJECT})|(?P<before>{_ANY_PROJECT})\s+(?:coding\s+)?project|{name}){_ENDING}",
			rf"^{_STARTS}\s+{own}{name}(?:\s+(?:{_THING}|project))?{_ENDING}",
			rf"^{_SHOWS}\s+{own}{name}(?:\s+{_THING})?{_ENDING}",
			rf"^(?:what does|(?:hear|tell me|say|let me hear) what)\s+{own}{name}(?:\s+{_THING})?\s+says?$"):
		found = re.match(pattern, said, re.IGNORECASE)
		if found:
			got = found.groupdict()
			# "Open my Garden program" and "in its window" want the program's own window; "run" and "what does it say" want its words said.
			return {"job": RUN, "project": " ".join((got.get("after") or got.get("before") or got.get("name") or "").split()), "file": got.get("file") or "",
				"window": re.search(r"^(?:open|launch|start)\b|\bwindow\b", said, re.IGNORECASE) is not None}
	return None


# "Compile my Garden program", "make this an exe", "compile C:\\code\\hello.c" (the owner, 2026-12-22: "able to compile all kinds of programs
# for the end-user, too, with minimal prompting").
_SOURCE = r"[\"\u201c']?(?P<file>[\w-][\w./\\-]*\.(?:c|cc|cpp|cxx|cs|rs|go|java|kt|py|pyw|js|ts|zig|pas))[\"\u201d']?"
_FINISHED = r"(?:an?\s+|one\s+)?(?:(?:single|real|proper|standalone|stand-?alone|finished|windows|windows'|normal)\s+)*(?:\.?exe(?:\s+file)?|executable(?:\s+file)?|(?<=finished )program|stand-?alone\s+(?:program|app)|windows\s+(?:program|app)|apk|(?:windows\s+)?" + languages.INSTALLER + ")"


def _tests(said):
	"""The program of a project the user wants tested, or what the last test found corrected (claw/proving.py), or None. It is read as "run my ... program" is, so only a program of their own is meant."""
	found = proving.wish(said)
	if not found:
		return None
	does, what = found
	if does == "fix" and not what:
		return {"job": TEST, "project": "", "file": "", "last": True, "fix": True}
	program = _runs("run " + what)
	if program is None or program.get("path") or program.get("given") or program.get("file"):
		return None
	return dict(program, job=TEST, fix=does == "fix")


def _compiles(said):
	"""A program the user wants built into a finished one: {"job": TASK, "compile": True, "project", "file" or "path", "last"}, or None."""
	named = namedpath.find(said)
	if named is not None:
		if named.ending in languages.COMPILED and re.match(rf"^\W*(?:(?:re-?)?compile|build|make|turn|convert)(?:\s+(?:the |my |this )?(?:file|program|code|{_FINISHED}\s+(?:of|from|out of)))?\W*$", named.before, re.IGNORECASE) and re.match(
				rf"^\W*(?:(?:into|as|to)?\s*{_FINISHED})?(?:\s*(?:for me|please|and run it))?\W*$", named.after, re.IGNORECASE):
			return {"job": TASK, "what": said, "project": "", "path": named.path, "compile": True, "run": bool(re.search(r"\brun it\b", named.after, re.IGNORECASE))}
		return None
	known = "|".join(re.escape(name).replace("\\ ", r"\s+") for name in sorted(_state["projects"], key=len, reverse=True) if name.strip())
	target = (rf"(?:(?:(?:my|the|our)\s+)?(?P<name>{known or '(?!)'})(?:\s+(?:{_THING}|project|code))?|(?P<last>it|this|that|(?:(?:my|the|this|that)\s+)(?:last\s+)?(?:{_THING}|project|code))|(?:the\s+|my\s+)?(?:file\s+)?{_SOURCE})")
	tail = r"(?:\s+(?:and (?:then )?run it|then run it|for me|please|now|again|so (?:that )?.*|for (?:my|a|older|old|windows|win ?\d+|xp|vista)\b.*|(?:to|that|which|so (?:that )?it) (?:can )?(?:give|send|share|runs?|works?)\b.*|with an? " + languages.INSTALLER + r"))*$"
	for pattern in (
			# "Give my Garden program a window": VisionClaw's own, around the program as it is (claw/building.py). A window with buttons for this and that is Goose's work.
			rf"^(?:give|put|show|open|run)\s+{target}\s+(?:in(?:to|side)?\s+)?(?:an?|its|the)\s+(?:(?:own|small|little|accessible|simple|proper|real|reading)\s+)*window{tail}",
			rf"^(?:make|let|have)\s+{target}\s+(?:open|run|show|stay)\s+(?:up\s+)?in\s+(?:an?|its)\s+(?:(?:own|small|little|accessible)\s+)*window{tail}",
			# "Install my Garden program": its installer is built, then opened, and asks its own question.
			rf"^install\s+{target}(?:\s+(?:on|onto) (?:this|my) (?:computer|pc|laptop|machine))?{tail}",
			rf"^(?:re-?)?compile\s+{target}(?:\s+(?:into|to|as)\s+{_FINISHED})?{tail}", rf"^re-?build\s+{target}{tail}",
			rf"^(?:build|make|turn|convert|package|bundle|pack)\s+{target}\s+(?:(?:into|to|as)\s+)?{_FINISHED}{tail}",
			rf"^(?:build|make|create|give me|get me|i (?:want|need))\s+(?:me\s+)?{_FINISHED}\s+(?:of|from|out of|for)\s+{target}{tail}"):
		found = re.match(pattern, said, re.IGNORECASE)
		if found:
			got = found.groupdict()
			return {"job": TASK, "what": said, "project": " ".join((got.get("name") or "").split()), "file": got.get("file") or "", "last": bool(got.get("last")), "compile": True,
				"run": bool(re.search(r"\brun it\b", said, re.IGNORECASE)), "install": said.lower().startswith("install")}
	return None


def _meant(said):
	"""A request with the whole name of the project it means, however it speaks of it: by a part of its name, by what the program is for, or as "it" right after it was written (claw/finder.py)."""
	return finder.whole(_wholeName(said))


def wish(text):
	"""What a request asks of Goose (_wish), and "among": the names of the projects its words fit equally well, where that is more than one."""
	found = _wish(text)
	return found and _which(found, text)


def _which(found, text):
	names = finder.several(_wholeName(plain(" ".join(str(text or "").split()))))
	return dict(found, among=names) if names and found.get("project") else found


def _wish(text):
	"""What a request asks of Goose, as {"job", ...}, or None: kept narrow, so that the bird, a question of how something
	is done, and everything that is not about this program are left alone. "what": what Goose is to do, the user's own
	words. "project": the project the words name. "name": a new project's name. "again": what was undone is brought
	back. "public": the words ask for a public place."""
	whole = " ".join(str(text or "").split())
	said = _meant(plain(whole))
	low = said.lower()
	named = re.search(r"\bgoose\b", low) is not None
	if named and _BIRD.search(said):
		return None
	new = _NEW.match(said)
	if new:
		return {"job": PROJECT, "name": (new.group("quoted") or new.group("name") or "").strip()}
	# What Goose is always to know (claw/goosehints.py): "tell Goose to always use metric units in my Garden project".
	hint = goosehints.wish(said, projectIn(said), _state["projects"])
	if hint:
		return dict(hint, job=HINTS if hint["do"] == goosehints.READ else HINT)
	runs = _tests(said) or _runs(said) or _compiles(said)
	if runs:
		return runs
	if not named and not re.search(r"\bproject\b|\bgit\s?hub\b|\bundid\b|\btook back\b", low):
		return None
	for job, pattern in _SIMPLE:
		if pattern.match(said):
			if job not in LOOKING and _ASKS.match(said):
				return None
			found = {"job": job, "project": projectIn(said)}
			if job == UNDO and _AGAIN.match(said):
				found["again"] = True
			if job == PUBLISH:
				found["public"] = bool(_PUBLIC.search(said))
			return found
	if not named or _ASKS.match(said):
		return None
	for pattern in (_TO_GOOSE, _GOOSE_FIRST, _WITH_GOOSE):
		found = pattern.match(said)
		if found:
			what = found.group("what").strip(" ,:")
			if len(what.split()) >= 2 or re.match(rf"^(?:{_DOES})\b", what, re.IGNORECASE):
				return {"job": TASK, "what": what, "project": projectIn(what)}
	return None


# What the add-on knows, for a coding request that names no tool: whether Goose is set up, and the user's choice.
ASK_ME, ALWAYS, NAMED = "ask", "always", "named"
OFFERS = (ASK_ME, ALWAYS, NAMED)
_state = {"ready": False, "can": False, "offer": ASK_ME, "projects": ()}


def setState(ready, offer=ASK_ME, projects=(), can=False):
	"""projects: the names of the user's coding projects. can: Goose is not set up, and VisionClaw can do that here: then a request for a program goes to Goose too, and Goose is set up first (the owner,
	2026-12-24: "if not, visionclaw sets up goose for user from my github fork")."""
	_state["can"] = bool(can)
	_state["projects"] = tuple(str(name) for name in projects)
	_state["ready"], _state["offer"] = bool(ready), offer if offer in OFFERS else ASK_ME


def ready():
	return _state["ready"]


def takes():
	"""Whether a program to be written goes to Goose where the request does not name it."""
	return (_state["ready"] or _state["can"]) and _state["offer"] != NAMED


def codes(text):
	"""Whether the words ask for a program to be written, with no tool named, wherever Goose stands."""
	said = _spelled(plain(text))
	if re.search(r"\bgoose\b", said, re.IGNORECASE) or _NOT_CODE.search(said) or _FOR_NVDA.search(said) and languages.named(said)[0] in ("", languages.PYTHON, languages.SHELL):
		return False
	# "Put together something in Rust that ...": a language is named, and something is to be made.
	return (_UNNAMED.match(said) or _CODES.match(said) or _BUILD_THAT.search(said)) is not None or (
		_MAKES.match(said) is not None and languages.named(said)[0] not in ("", languages.SHELL, languages.WEB)
		and not re.search(r"\.(?:exe|dll|com|jar)\b", said, re.IGNORECASE))


def buildsThat(text):
	"""Whether the words tell what is wanted and end with "build that": what they tell is the program, and nothing to be done now."""
	return unnamed(text) is not None and _BUILD_THAT.search(plain(text)) is not None


def _ofProject(said):
	"""The project whose program the words ask to change, or ""."""
	names = sorted((name for name in _state["projects"] if name.strip()), key=len, reverse=True)
	if not names:
		return ""
	known = "|".join(re.escape(name) for name in names)
	found, got = re.match(_CHANGES_PROGRAM.replace("{names}", known), said, re.IGNORECASE), ""
	if found:
		got = found.group("name")
	else:
		found = re.match(_WISHES_PROGRAM.replace("{names}", known), said, re.IGNORECASE)
		if found:
			got = found.group("name") or found.group("name2")
			noun = (found.group("noun") or found.group("noun2") or "").strip().lower()
			# "Add the seed list to my Garden project" is about the project and not about its program.
			if (not noun or noun == "project" and not _OF_A_PROGRAM.search(said)) and not re.search(rf"\b{_NOUN}\b", got, re.IGNORECASE):
				return ""
	return next((name for name in names if got and name.lower() == got.lower()), "")


def unnamed(text):
	"""A request to write a program that names no tool, as a wish of the job TASK with "unnamed": True, or None: only
	where Goose is set up, or can be, and the user has not chosen that only naming it counts."""
	if not takes():
		return None
	said = plain(text)
	meant = _meant(said)
	if _tests(meant):
		return None  # "correct what the test found in my dice game": the job TEST hands Goose what was found
	own = "" if re.search(r"\bgoose\b", said, re.IGNORECASE) else _ofProject(meant)
	# Words that tell what to do with code the user attached are a coding task too, though they name no program (claw/attached.py).
	# So is a script for another screen reader than NVDA (claw/readerscripts.py): "write a JAWS script for Notepad that says the time".
	if not own and not codes(said) and not attached.codesWith(said) and not readerscripts.wanted(said):
		return None
	return _which({"job": TASK, "what": said, "project": own or projectIn(said), "unnamed": True}, said)


def jobOf(text):
	found = wish(text) or unnamed(text)
	return found["job"] if found else None


def handsOver(text):
	"""Whether a request hands Goose something to do: then what follows is the user's own text, and none of its words is
	read as another word (claw/understand.py)."""
	found = wish(text)
	return found is not None and found["job"] in (TASK, PROJECT, RUN, HINT)


# --- What Goose wants to do, judged by plain code ---

ALLOW, ASK, REFUSE = "allow", "ask", "refuse"
WRITE, EDIT, SHELL, TREE, IMAGE, SKILL = "write", "edit", "shell", "tree", "read_image", "load_skill"
OWN_SERVER = "visionclaw"
# A model also asks the tool for pictures to open a text; then no picture is spoken of.
PICTURES = frozenset((".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tif", ".tiff", ".svg", ".ico"))
# What keeps a command from being explained, and is no reason to refuse it outright: the user decides, with No first.
_UNEXPLAINED = frozenset((R.UNKNOWN, R.DYNAMIC))


class Judged:
	"""What becomes of one thing Goose asked for. answer: ALLOW, ASK or REFUSE. step: what is said as it is done, a
	short sentence. question: what the user is asked, for ASK. why: for REFUSE, a sentence for the user. noFirst: the
	first choice is No, because plain code cannot say what it does. looks: it only looks, so the user may allow
	whatever only looks for the rest of the task. exact: the command word for word, offered to be read out. beyond: it
	is known to change something that is not a file inside the project folder."""

	__slots__ = ("answer", "step", "question", "why", "noFirst", "looks", "exact", "kind", "beyond")

	def __init__(self, answer, step="", question="", why="", noFirst=False, looks=False, exact="", kind="", beyond=False):
		self.answer, self.step, self.question, self.why = answer, step, question, why
		self.noFirst, self.looks, self.exact, self.kind, self.beyond = noFirst, looks, exact, kind, beyond


def toolOf(call):
	"""The tool's own name of a tool call: from what Goose says beside the call, else from its title ("write \u00b7 a.txt")."""
	meta = call.get("_meta") if isinstance(call.get("_meta"), dict) else {}
	name = ((meta.get("goose") or {}).get("toolCall") or {}).get("toolName") if isinstance(meta.get("goose"), dict) else None
	if name:
		return str(name)
	title = str(call.get("title") or "").split("\u00b7")[0].strip()
	return title.replace(": ", "__").replace(" ", "_")


def lines(text):
	"""How many lines a text has."""
	text = str(text or "")
	return 0 if not text else text.count("\n") + (0 if text.endswith("\n") else 1)


def _count(number, one, many=""):
	return f"1 {one}" if number == 1 else f"{number} {many or one + 's'}"


def _withoutPrefix(text):
	"""A path without the prefix Windows has for long paths, which leads to the same place. A Goose built from newer source names every file with it (found on 2026-12-24 with a build of
	the owner's fork: each file of the project was then taken for one outside it, and asked about)."""
	if text[:8].upper() == "\\\\?\\UNC\\":
		return "\\\\" + text[8:]
	return text[4:] if text.startswith("\\\\?\\") and text[5:6] == ":" else text


def placed(path, project):
	"""(the full path as it really leads, whether it is inside the project folder, how it is said)."""
	text = _withoutPrefix(str(path or "").strip().strip("\"'"))
	root = os.path.realpath(project)
	full = os.path.realpath(os.path.join(project, text))
	inside = os.path.normcase(full) == os.path.normcase(root) or os.path.normcase(full).startswith(os.path.normcase(root).rstrip("\\/") + os.sep)
	return full, inside, (os.path.relpath(full, root) if inside and full != root else ("the project folder" if inside else full))


def _inGit(full, project):
	root = os.path.normcase(os.path.realpath(os.path.join(project, ".git")))
	low = os.path.normcase(full)
	return low == root or low.startswith(root + os.sep)


_RUNS = re.compile(r"^\s*(?:&\s*)?(?P<by>python3?|pythonw|py|node|pwsh)(?:\.exe)?\s+(?:-3\s+|-u\s+|-B\s+)*(?P<rest>\S.*)$", re.IGNORECASE)


# One fixed text in a command: in quotes, where PowerShell writes the end of a line as `n and a quote as two of them, and nothing in it is worked out.
_FIXED = r"(?:\"(?:[^\"$`|;&<>\n]|`[nrt]|\"\")*\"|'(?:[^'|;&<>\n]|'')*')"
_TYPED = re.compile(
	rf"^\s*(?:(?:echo|Write-Output)\s+)?(?P<text>@\(\s*{_FIXED}(?:\s*,\s*{_FIXED})*\s*\)|{_FIXED}(?:\s*,\s*{_FIXED})*|[\w.,-]+)\s*\|\s*(?P<rest>(?:[^|;&\n]|(?<=2>)&(?=1))+)$", re.IGNORECASE)


def _typedSaid(text):
	"""What a command types into a program, as a person would type it: its lines one after the other."""
	fixed = re.findall(_FIXED, text)
	if not fixed:
		return text
	typed = []
	for one in fixed:
		inner = one[1:-1]
		inner = inner.replace("''", "'") if one[0] == "'" else inner.replace('""', '"').replace("`r", "").replace("`n", "\n").replace("`t", " ")
		# The end of the last line is no line of its own.
		typed += [line.strip() for line in (inner[:-1] if inner.endswith("\n") else inner).split("\n")]
	return ", then ".join(line or "an empty line" for line in typed)


# What only shortens what a program writes, after it.
_SHORTENED = re.compile(r"\s*\|\s*(?:Select-Object\s+-(?:Last|First)\s+\d+|Out-String)\s*$", re.IGNORECASE)

# Going to a folder, as a step of its own.
_GOES = re.compile(r"^(?:cd|chdir|sl|Set-Location(?:\s+-(?:Literal)?Path)?)\s+(\"[^\"]+\"|'[^']+'|[^\s\"']+)$", re.IGNORECASE)

_MOVES = re.compile(r"^(?:cd|chdir|sl|pushd|popd|(?:Set|Push|Pop)-Location)\b", re.IGNORECASE)


# A file of the project checked with one line of Python that only reads it: python -c "import py_compile; py_compile.compile('main.py', doraise=True); print('ok')". Nothing else may stand in the line.
_CHECKS = re.compile(
	r"^\s*(?:&\s*)?(?:python3?|py)(?:\.exe)?\s+(?:-3\s+|-B\s+)*-c\s+(?P<q>[\"'])\s*import\s+(?:py_compile\s*;\s*py_compile\.compile\(\s*(?P<a>(?!(?P=q))[\"'])(?P<file>[\w .\\/-]+)(?P=a)\s*(?:,\s*doraise\s*=\s*True\s*)?\)"
	r"|ast\s*;\s*ast\.parse\(\s*open\(\s*(?P<b>(?!(?P=q))[\"'])(?P<read>[\w .\\/-]+)(?P=b)\s*(?:,\s*encoding\s*=\s*(?P<c>(?!(?P=q))[\"'])[\w-]+(?P=c)\s*)?\)\.read\(\)\s*\))"
	r"\s*(?:;\s*print\(\s*(?P<d>(?!(?P=q))[\"'])[\w .!,:-]*(?P=d)\s*\)\s*)?;?\s*(?P=q)\s*(?:2>&1)?\s*$", re.IGNORECASE)


# Which version of a library is here: python -c "import wx; print(wx.version())", and nothing else in the line. Of a library that is not in _QUIET it is said that Python loads it,
# which runs what is in it: antigravity opens a browser. "A command that VisionClaw cannot explain" was said of holidays inside NVDA (2026-12-24).
_QUIET = frozenset("wx PIL numpy pandas matplotlib requests serial sqlite3 tkinter sys".split())
_VERSION = re.compile(
	r"(?:&\s*)?\b(?:python3?|py)(?:\.exe)?\s+(?:-3\s+|-B\s+)*-c\s+(?P<q>[\"'])\s*import\s+(?P<lib>[A-Za-z_]\w*)\s*;"
	r"\s*print\(\s*(?P=lib)\.(?:version(?:\(\))?|__version__|VERSION|TkVersion|sqlite_version)\s*\)\s*;?\s*(?P=q)(?:\s*2>&1)?")
_VERSION_SEEN = "VisionClaw-version-of-"


def _versions(command, project):
	"""The command with each such look put as one word, which the loop below knows again; one whose library has the name of a file of the project is left, because Python would run that file."""
	return _VERSION.sub(lambda hit: hit.group(0) if any(os.path.lexists(os.path.join(project, hit.group("lib") + end)) for end in ("", ".py", ".pyw", ".pyd")) else _VERSION_SEEN + hit.group("lib"), command)


def runsSeveral(command, project, check=None):
	"""Programs of the project started one after the other, each said; what stands between them may only look inside the
	project. "" where one of them is something else."""
	checks = _CHECKS.match(str(command or ""))
	if checks and placed(checks.group("file") or checks.group("read"), project)[1]:
		return _CHECKED
	parts = [part.strip() for part in re.split(r"[;\n]", _versions(str(command or ""), project)) if part.strip()]
	found = []
	for part in parts:
		there = _GOES.match(part)
		if not there and _MOVES.match(part):
			return ""
		if there and os.path.normcase(placed(there.group(1).strip("\"' "), project)[0]) == os.path.normcase(os.path.realpath(project)):
			continue
		if there:
			return ""  # What comes after it runs somewhere else.
		seen = re.fullmatch(re.escape(_VERSION_SEEN) + r"(\w+)", part)
		if seen:
			lib = seen.group(1)
			runs = f"have Python say which version of {'itself' if lib == 'sys' else lib} is on this computer" if lib in _QUIET else f"have Python load the library {lib} and say its version"
		else:
			runs = runsProject(_SHORTENED.sub("", part), project)
		if not runs and check is not None:
			report = check(part)
			if report is not None and not report.parseErrors and not report.refusals and report.readOnly and not looksOutside(report, project):
				runs = "run a command that only looks"
		if not runs:
			return ""
		found.append(runs)
	if not any(runs != "run a command that only looks" for runs in found):
		return ""
	return found[0] if len(found) == 1 else f"do {len(found)} things, one after the other: " + "; ".join(found)


_CHECKED = "have Python check whether a file of the project is written correctly, without running it"


def runsProject(command, project):
	"""A command that only starts a program of the project itself, or its tests, said in words; "" where it is not that."""
	# A fixed text handed to a program of the project as if it were typed: echo "30" | python app.py.
	typed = _TYPED.match(str(command or ""))
	if typed:
		runs = runsProject(typed.group("rest"), project)
		return f"{runs}, with this typed into it: {_typedSaid(typed.group('text'))}" if runs else ""
	if re.search(r"[;|&<>`\n$(){}]", re.sub(r"^\s*&\s*", "", str(command or "")).replace("2>&1", "")):
		return ""
	found = _RUNS.match(str(command or "").replace("2>&1", "").strip())
	if not found:
		return "run the project's tests with pytest" if re.match(r"^\s*pytest(?:\.exe)?(?:\s+[\w./\\-]+)*\s*$", str(command or "")) else ""
	by, rest = found.group("by").lower(), found.group("rest").strip()
	language = "Python" if by.startswith("py") else ("Node.js" if by == "node" else "PowerShell 7")
	module = re.match(r"^-m\s+(unittest|pytest|py_compile|compileall)\b(.*)$", rest)
	if module and language == "Python":
		return {
			"unittest": "run the project's tests with Python", "pytest": "run the project's tests with pytest",
			"py_compile": _CHECKED,
			"compileall": "have Python check whether the project's files are written correctly, without running them"}[module.group(1)]
	first = rest.split()[0].strip("\"'")
	if first.startswith("-"):
		return ""
	full, inside, said = placed(first, project)
	given = rest[len(rest.split()[0]):].strip()
	return (f"run {said}, a program in your project, with {language}" + (f", given: {given}" if given else "")) if inside and os.path.isfile(full) else ""


# Hands-off (the setting gooseAsk, "free"): what in a command plain code cannot explain is still a reason to ask, because
# undoing the task would not put it back. Words to look for, not a reading of the command: it prevents accidents.
_LASTING = re.compile(
	r"\b(?:rmtree|unlink(?:Sync)?|os\.(?:remove|rmdir|removedirs)|rmSync|rmdirSync)\b|"
	r"(?<![\w.-])(?:rm|rmdir|rd|ri|del|erase|rimraf|shred|remove-item|diskpart|format\s+[a-z]:|shutdown|schtasks|setx|sc|"
	r"reg\s+(?:add|delete|import)|curl|wget|iwr|irm|iex|invoke-(?:webrequest|restmethod|expression|command|item|cimmethod|wmimethod)|git\s+(?:push|clean|reset|config)|gh|twine|npm\s+publish|msiexec|runas|"
	r"(?:pip3?|npm|pnpm|yarn|winget|choco|scoop|gem|cargo|go|dotnet|conda|uv)\s+(?:pip\s+)?(?:install|uninstall|i|ci|add|remove|upgrade|update|get)|npx|"
	# A phone or another computer: what is done there is in no project folder, so undoing puts none of it back. Only what lists is left out.
	r"(?:adb|fastboot)(?:\.exe)?(?:\s+-(?:s\s+\S+|d|e))*\s+"
	# What only lists or reads on a phone is not asked about: the version of Android, the packages, its log, a file fetched from it.
	r"(?!(?:devices|version|help|get-state|get-serialno|start-server|features|logcat|pull|wait-for-device|"
	r"shell\s+(?:getprop|pm\s+(?:list|path)|dumpsys|ls|cat|ps|df|du|date|id|uptime|whoami|wm\s+(?:size|density)(?=\s*[\"']?\s*$)|settings\s+(?:get|list)|cmd\s+package\s+list|ip\s+(?:addr|route)|netstat|"
	r"find(?![^\n]*\s-(?:delete|exec))|grep|head|tail|wc|stat))\b(?![^\n]*[;&|`$>]))[a-z][\w-]*|"
	r"(?:ssh|scp|sftp|rsync)(?:\.exe)?(?=\s)|(?:un)?install|"
	# What changes disks, Windows' own settings, services, accounts or other programs. Found on 2026-12-22: "Format-Volume" is in no table of
	# the checker, so it counted as a command that cannot be explained, and where the user lets commands run it ran without a question.
	r"(?:format|initialize|reset|resize|install|uninstall|disable|enable|dismount|mount|repair|optimize|unregister|register|restart|stop|suspend|revoke|grant|block|unblock|update|publish|send|"
	r"restore|checkpoint|save|limit|debug|enter|connect|disconnect)-(?!content\b|object\b|table\b|list\b|wide\b|custom\b|hex\b|transcript\b|job\b|help\b|typedata\b|formatdata\b)[a-z]{3,}|"
	r"clear-(?!host\b|variable\b|content\b)[a-z]{3,}|rename-(?!item\b)[a-z]{3,}|remove-(?!variable\b|module\b|typedata\b|job\b)[a-z]{3,}|"
	r"set-(?!location\b|content\b|variable\b|strictmode\b|alias\b|psdebug\b)[a-z]{3,}|new-(?!item\b|object\b|variable\b|guid\b|timespan\b|temporaryfile\b|alias\b|module\b)[a-z]{3,}|"
	r"add-(?!content\b|type\b|member\b)[a-z]{3,}|"
	r"bcdedit|bootsect|cipher|takeown|icacls|cacls|vssadmin|wevtutil\s+(?:cl|clear-log|sl|set-log)|net1?\s+(?:user|localgroup|accounts|stop|start|pause|share|use)|fsutil|mountvol|taskkill|tskill|"
	r"mkfs\S*|dd|dism|sfc|wmic(?=[^\n]*\b(?:delete|call|create|set)\b)|chkdsk(?=[^\n]*\s/[frxb])|netsh(?![^\n]*\b(?:show|dump)\b)|"
	r"powercfg(?=[^\n]*\s[/-](?:h|hibernate|x|change|s|setactive|d|delete|import|setdcvalueindex|setacvalueindex|restoredefaultschemes)\b))(?:\.exe)?(?![\w.-])",
	re.IGNORECASE)
# Keys and clicks sent to whatever window is in front: they go to the user's own work. Found inside NVDA on 2026-12-22, when Goose, let run
# by itself, sent Escape and Control+Shift+F4 to the window in front to try its web page.
_HANDS = re.compile(
	r"\b(?:SendKeys|SendWait|AppActivate|keybd_event|mouse_event|SendInput|SetCursorPos|SetForegroundWindow|PostMessage[AW]?|InvokePattern|pyautogui|pynput|"
	r"pywinauto|keyboard\.(?:press|send|write)|mouse\.(?:click|move)|AutoHotkey|xdotool)\b", re.IGNORECASE)
_HOMES = re.compile(
	r"(?<![\w])(?:~(?=[\\/])|\$HOME\b|\$\{?env:(?:USERPROFILE|HOMEPATH|APPDATA|LOCALAPPDATA|PROGRAMDATA|PROGRAMFILES|SYSTEMROOT|WINDIR|SYSTEMDRIVE|ONEDRIVE|PUBLIC)\b|"
	r"%(?:USERPROFILE|HOMEPATH|APPDATA|LOCALAPPDATA|PROGRAMDATA|PROGRAMFILES|SYSTEMROOT|WINDIR|SYSTEMDRIVE|ONEDRIVE|PUBLIC)%)", re.IGNORECASE)
# A place written out: from a drive on, on another computer, from the folder above on, and a drive as Git Bash writes it.
_START = r"(?:(?<![A-Za-z])[A-Za-z]:[\\/]|\\\\\w|(?<![\w.])\.\.(?![\w.])|(?<![\w/.:])/[A-Za-z]/)"
_PLACE = re.compile(rf"\"(?P<double>{_START}[^\"]*)\"|'(?P<single>{_START}[^']*)'|(?P<bare>{_START}[^\s\"'|;<>&),]*)")


def reaches(command, project):
	"""Why a command that cannot be explained is asked about although the user lets Goose run by itself, as the end of a
	sentence, or "" where nothing in its words points beyond the project folder."""
	text = str(command or "")
	found = _LASTING.search(text) or (host.LINUX and goosehere.LASTING.search(text))
	if found:
		return f"it says {found.group(0)}, which can delete, install, download, publish or change something that undoing does not put back"
	found = _HANDS.search(text) or (host.LINUX and goosehere.HANDS.search(text))
	if found:
		return f"it says {found.group(0)}, which presses keys, clicks or brings another window to the front, and that can land in your own work"
	found = _HOMES.search(text) or (host.LINUX and goosehere.HOMES.search(text))
	if found:
		return f"it names {found.group(0)}, a place outside your project folder"
	if host.LINUX:
		for found in goosehere.PLACE.finditer(text):
			path = (found.group("double") or found.group("single") or found.group("bare")).strip()
			_full, inside, said = placed(path, project)
			if not inside and not goosehere.runsOnly(path):
				return f"it names {said}, which is outside your project folder"
		return ""
	for found in _PLACE.finditer(text):
		path = (found.group("double") or found.group("single") or found.group("bare")).strip()
		if path.lower().endswith(".exe"):
			continue  # The program that is run, such as Python by its full path.
		full, inside, said = placed(re.sub(r"^/([A-Za-z])/", r"\1:/", path), project)
		if not inside:
			return f"it names {said}, which is outside your project folder"
	return ""


_LINES = re.compile(r"^\s*(?:&\s*)?(?:python3?|py)(?:\.exe)?\s+(?:-3\s+|-B\s+)*-c\s+(?P<q>[\"'])(?P<code>.+)(?P=q)\s*(?:2>&1)?\s*$", re.IGNORECASE | re.DOTALL)


_WRITTEN = re.compile(r"^\s*(?:&\s*)?(?:python3?|py)(?:\.exe)?\s+(?:-3\s+|-B\s+)*-m\s+py_compile\s+[\"']?(?P<path>[\w .\\/-]+\.py)[\"']?\s*(?:2>&1)?\s*$", re.IGNORECASE)


def _oneByOne(command):
	"""The commands of one line, cut at each ; and && that stands outside quotes."""
	parts, quote, start, at, text = [], "", 0, 0, str(command or "")
	while at < len(text):
		sign = text[at]
		if quote:
			quote = "" if sign == quote and text[at - 1] not in "`\\" else quote
		elif sign in "\"'":
			quote = sign
		elif sign == ";" or text.startswith("&&", at):
			parts.append(text[start:at])
			at += 1 if sign == ";" else 2
			start = at
			continue
		at += 1
	return [part.strip() for part in parts + [text[start:]] if part.strip()]


def _inWords(command, project):
	"""What is said of a line with several commands of which each is known for certain, "" where one is not."""
	parts = _oneByOne(command)
	if len(parts) < 2:
		return _fewLines(command, project)
	said = []
	for part in parts:
		found = _WRITTEN.match(part)
		one = f"Goose is having Python check whether {os.path.basename(found.group('path').replace(chr(92), '/'))} is written correctly." if found else _fewLines(part, project)
		if not one:
			return ""
		if one not in said:
			said.append(one)
	return said[0][:-1] + "".join(", and then" + one[len("Goose"):-1] for one in said[1:]) + "."


def _fewLines(command, project):
	"""What is said of a few lines of Python that Goose runs to try its program, "" for any other command: only what is certain, that it is that. "A command that VisionClaw cannot explain" was said of
	python -c "import us_holidays; ..." (inside NVDA, 2026-12-24)."""
	found = _LINES.match(str(command or ""))
	if not found:
		return ""
	names = [name for name in re.findall(r"\b(?:import|from)\s+([A-Za-z_]\w*)", found.group("code")) if os.path.isfile(os.path.join(project, name + ".py"))]
	return f"Goose is trying a part of {names[0]}.py with a few lines of Python." if names else "Goose is trying something out with a few lines of Python."


def freed(found, command, project):
	"""A judgement where the user lets Goose run by itself: what would be asked is allowed and said, but for what is known
	or looks to reach beyond the project folder, and for a tool VisionClaw does not know. What is refused stays refused."""
	if found.answer != ASK or found.kind == "unknown" or (found.kind == "outside" and found.noFirst):
		return found
	if found.beyond:
		return found
	if found.kind == "unexplained":
		why = reaches(command, project)
		if why:
			found.question += f" You let Goose run by itself, but this one is asked about, because {why}."
			return found
	found.answer = ALLOW
	if found.kind == "unexplained" and not found.exact:
		found.step = _inWords(command, project) or "Goose is running a command that VisionClaw cannot explain."
	elif found.kind == "command" and not found.looks:
		found.step = "Goose is running a command that works in the project folder."
	return found


def judge(tool, given, project, check=None, psShell=True, looksToo=False, everyChange=False, free=False):
	"""What becomes of one tool call; see _judge. free: the user lets Goose run by itself after the one yes for the task."""
	found = _judge(tool, given, project, check, psShell, looksToo, everyChange and not free)
	return freed(found, given.get("command") if isinstance(given, dict) else "", project) if free else found


def _judge(tool, given, project, check, psShell, looksToo, everyChange):
	"""What becomes of one tool call. tool: its name; given: what the model filled in, a dictionary; project: the folder
	the task works in. check(command): the checker's Report (claw/pscheck.py), or None where it could not be read.
	psShell: Goose's shell is PowerShell, so a command can be read.
	looksToo: a command proven to only look is not asked about, by the user's choice. everyChange: the user wants to be
	asked before every change of a file, also inside the project."""
	given = given if isinstance(given, dict) else {}
	if tool.startswith(OWN_SERVER + "__"):
		return Judged(ALLOW, "", kind="own")
	if tool in (WRITE, EDIT):
		return _file(tool, given, project, everyChange)
	if tool == TREE:
		full, inside, said = placed(given.get("path") or ".", project)
		if inside:
			return Judged(ALLOW, f"Goose is looking at which files are in {said}." if said != "the project folder" else "Goose is looking at the files of the project.", kind="look")
		return Judged(ASK, f"Goose is looking at the folder {full}.", f"Goose wants to look at which files are in {full}. That is outside your project folder. It only looks.", kind="outside")
	if tool == IMAGE:
		path = str(given.get("path") or given.get("source") or given.get("url") or "")
		if re.match(r"^[a-z][a-z0-9+.-]+://", path, re.IGNORECASE) and not path.lower().startswith("file:"):
			return Judged(REFUSE, why=f"Goose wanted to fetch a picture from the internet, {path}. VisionClaw does not let it go online.")
		full, inside, said = placed(path, project)
		if inside:
			picture = os.path.splitext(said)[1].lower() in PICTURES
			return Judged(ALLOW, f"Goose is looking at the {'picture' if picture else 'file'} {said}.", kind="look")
		return Judged(ASK, f"Goose is looking at the picture {full}.", f"Goose wants to look at the picture {full}. It is outside your project folder.", kind="outside")
	if tool == SKILL:
		return Judged(ALLOW, "Goose is reading its own notes for this kind of job.", kind="look")
	if tool == SHELL:
		return _command(str(given.get("command") or ""), project, check, psShell, looksToo)
	return Judged(
		ASK, f"Goose is using its tool {tool}.",
		f"VisionClaw does not know what this does. Goose wants to use a tool called {tool.replace('__', ', ').replace('_', ' ')}"
		+ (", with: " + "; ".join(f"{name}: {value}" for name, value in given.items()) if given else "") + ".", noFirst=True, kind="unknown")


# The copies of what the user attached to a task are read, never written (claw/attached.py).
ATTACHED_KEPT = "Goose's model wanted to change a file you attached. The copies in the project's folder attached are only read, so nothing was changed."


def _file(tool, given, project, everyChange):
	full, inside, said = placed(given.get("path") or "", project)
	if not str(given.get("path") or "").strip():
		return Judged(ALLOW, "", kind="file")  # Goose itself answers the model that a file name is missing.
	if inside and _inGit(full, project):
		return Judged(REFUSE, why="Goose wanted to change the files git itself keeps in the project. That could lose the way back, so VisionClaw does not allow it.")
	if inside and goosehints.isHints(full, os.path.realpath(project)):
		return Judged(REFUSE, why="Goose's model wanted to change its own hints. They are yours, and VisionClaw keeps them, so nothing was changed.")
	if inside and attached.isOurs(full, project):
		return Judged(REFUSE, why=ATTACHED_KEPT)
	there = os.path.isfile(full)
	if tool == WRITE:
		after = lines(given.get("content"))
		if there:
			try:
				with open(full, encoding="utf-8", errors="replace") as f:
					before = lines(f.read())
			except OSError:
				before = None
			what = f"replaces the whole file {said}" + (f", {_count(before, 'line')} now, with {_count(after, 'line')}" if before is not None else f" with {_count(after, 'line')}")
			step = f"Goose is writing the file {said} again, {_count(after, 'line')}."
		else:
			what, step = f"makes the new file {said} with {_count(after, 'line')}", f"Goose is writing the new file {said}, {_count(after, 'line')}."
	else:
		out, into = lines(given.get("before")), lines(given.get("after"))
		what = f"changes the file {said}: {_count(out, 'line')} taken out and {_count(into, 'line')} put in"
		step = f"Goose is changing the file {said}: {_count(out, 'line')} out, {_count(into, 'line')} in."
	if inside and not everyChange:
		return Judged(ALLOW, step, kind="file")
	question = f"Goose wants to change a file. It {what}."
	if not inside:
		question += " That is outside your project folder, so VisionClaw cannot put it back afterwards."
	return Judged(ASK, step, question, noFirst=not inside, kind="file" if inside else "outside")


def _near(text, project):
	"""A sentence with the project's own files named from the project folder on."""
	for start in {os.path.realpath(project).rstrip("\\/") + os.sep, os.path.abspath(project).rstrip("\\/") + os.sep}:
		text = re.sub(re.escape(start), "", text, flags=re.IGNORECASE)
	return text


def looksOutside(report, project):
	"""Whether a command that only looks reads a file or folder outside the project."""
	root = {os.path.normcase(os.path.realpath(project)), os.path.normcase(os.path.abspath(project))}
	for look in report.looks:
		rest = _near(str(look), project)
		for found in re.findall(r"(?:[A-Za-z]:\\|\\\\)[^\n]*", rest):
			if os.path.normcase(found.strip().rstrip(".\\")) not in root:
				return True
	return False


def _beyond(report, project):
	"""What a command changes that is not a file or folder inside the project, from the checker's report."""
	return [change for change in report.changes if not (change.get("path") and placed(change["path"], project)[1])]


def describe(report, project):
	"""What a command Goose wants to run does, in sentences made from the checker's report (claw/psdescribe.py), with the
	project's own files named from the project folder on. What can be put back is said for this case: the restore point
	made before the task holds the project folder, and nothing outside it."""
	parts = [_near(part, project) for part in (psdescribe.changes(report), psdescribe.opens(report), psdescribe.looks(report)) if part]
	if report.readOnly:
		parts.append("It changes nothing.")
	parts.extend(_near(" ".join(str(note).split()).rstrip(".") + ".", project) for note in report.notes)
	if report.changes:
		outside = _beyond(report, project)
		parts.append(
			"Undoing what Goose did puts this back too." if not outside else
			"VisionClaw cannot put this back afterwards." if len(outside) == len(report.changes) else
			"VisionClaw can put back only what is inside your project folder.")
	return " ".join(parts) or "It only works on what it holds itself. It changes nothing on the computer."


def _command(command, project, check, psShell, looksToo):
	exact = command.strip()
	if not exact:
		return Judged(ALLOW, "", kind="command")
	runs = runsSeveral(exact, project, check if psShell else None)
	unclear = Judged(
		ASK, "Goose is running a command." if not runs else f"Goose is about to {runs}.",
		(f"Goose wants to {runs}. VisionClaw cannot say what that program does when it runs." if runs else
			"VisionClaw cannot explain what this command does. Goose wants to run a command, and this is it, word for word: " + exact),
		noFirst=True, exact=exact if runs else "", kind="unexplained")
	if not psShell or check is None:
		return unclear
	report = check(exact)
	if report is None or report.parseErrors:
		return unclear
	hard = [(what, why) for cls, what, why in report.refusals if cls not in _UNEXPLAINED]
	if hard:
		parts, seen = [f"Goose wanted to run a command that {hard[0][0].split(': ')[0]}, and VisionClaw did not allow it."], set()
		for _what, why in hard:
			if why and why not in seen:
				seen.add(why)
				parts.append(why)
		return Judged(REFUSE, why=" ".join(parts), exact=exact, kind="command")
	if any(change.get("path") and attached.isOurs(placed(change["path"], project)[0], project) for change in report.changes):
		return Judged(REFUSE, why=ATTACHED_KEPT, exact=exact, kind="command")
	unclear.beyond = bool(_beyond(report, project))
	if report.refusals:
		return unclear
	said = describe(report, project)
	if report.readOnly:
		step = "Goose is running a command that only looks."
		if looksOutside(report, project):
			# What is outside the project is the user's own, so it is asked about whatever was said before.
			return Judged(ASK, step, f"Goose wants to look at something outside your project folder. {said}", exact=exact, kind="outside")
		if looksToo:
			return Judged(ALLOW, step, looks=True, exact=exact, kind="command")
		return Judged(ASK, step, f"Goose wants to run a command that only looks. {said}", looks=True, exact=exact, kind="command")
	return Judged(
		ASK, "Goose is running the command you allowed.", f"Goose wants to run a command. {said}", exact=exact, kind="command",
		beyond=unclear.beyond)


# Models that only talked about every new program they were asked for, until they were held to writing it: three of three inside NVDA (2026-12-22 and 23),
# each after two to four minutes of thinking.
TALKS_FIRST = ("qwen3-14b",)
TALKED = 2


def holds(model, talked):
	"""Whether a model is held to the tool write from its first step on in a new program: what it wrote so was as good, and it is there minutes sooner. model: its id;
	talked: {a model's id: how often it only talked about a new program here} (goosehome.Home.talked)."""
	return str(model or "").startswith(TALKS_FIRST) or int((talked or {}).get(model) or 0) >= TALKED


# How a file is asked for: no tool is offered in that question, so its fields are named.
FILE_FORM = "Answer now with the file itself, as a form with two fields: path, the file's name as it stands in this folder, without the folder before it, and content, all of its text. Nothing else is read."

# What the first file of a new program is called, by its language: plain code's, never a model's. Held to a rule for names alone, the real Qwen3 14B wanted to begin with "C:", which the rule does not
# allow, and was led to C.2026.122411190005 (inside NVDA, 2026-12-24): a right program that nothing took for one.
_FIRST = {languages.JAVA: "Main.java", languages.KOTLIN: "Main.kt", languages.RUST: "main.rs", languages.SHELL: "main.ps1"}


def firstFiles(ident):
	"""The names a new program's first file may have. ident: the language the words ask for, or "", and then the model chooses among what always works here."""
	if not ident:
		return ("main.py", "index.html", "Program.cs")
	name = _ENDINGS.get(ident, ((), ""))[1] or _FIRST.get(ident, "")
	return (name,) if name else ()


# A file's name as a model may write it in that form: in the project folder or a folder of it, with / between them, and never a drive. Left free, the real Qwen3 14B made up
# C:\\Users\\josh\\walk_tracker.py inside NVDA on 2026-12-24, a place that is not there: the user was asked about it, and four minutes went into the "error" that came of their yes.
IN_THE_FOLDER = (
	r"^(([a-z][A-Za-z0-9_-]{0,40}|[A-Z][A-Za-z0-9_-]{1,40})/){0,8}[A-Za-z][A-Za-z0-9_-]{1,40}(\.[a-z][a-z0-9_-]{1,20})?"
	r"\.(py|pyw|js|mjs|ts|html|htm|css|json|c|h|cc|cpp|cxx|hpp|cs|csproj|xaml|rs|toml|go|mod|java|kt|kts|swift|ps1|psm1|cmd|bat|sh|xml|txt|md|csv|ini|cfg|yml|yaml|svg|sql|zig|pas|nim)$")
# How freely a model chooses its words where it writes a file and does not think first. Goose names nothing, and then the engine takes 0.8.
FILE_TEMPERATURE = 0.2


def onlyTool(body, tool, path="", budget=None):
	"""A question of Goose's in which the model has to write a file: it is put as a form with the fields of that tool, which the engine holds the model to from
	its first sign on, and which it can end; the relay hands the answer to Goose as a use of the tool (modelrelay.FORM). Nothing is thought first.
	Until 2026-12-23 the tool was offered with "required", which lets a model talk first and never end. path: the one file it is about, or the names it may
	choose from, or "" for the model's own name. budget: what a model gets for its own thinking in a form (llm.NO_FORM_THINKING, for Gemma), or None."""
	name = next((str(item["function"]["name"]) for item in body.get("tools") or () if str((item.get("function") or {}).get("name") or "").split("__")[-1] == tool), "")
	if not name:
		return body
	made = {key: value for key, value in body.items() if key not in ("tools", "tool_choice", "parallel_tool_calls", "thinking_budget_tokens")}
	fields = {"path": {"type": "string", "enum": [path] if isinstance(path, str) else list(path)} if path else {"type": "string", "pattern": IN_THE_FOLDER}, "content": {"type": "string", "minLength": 20}}
	made.update(budget or {}, chat_template_kwargs=dict(body.get("chat_template_kwargs") or {}, enable_thinking=False), response_format={
		"type": "json_schema", "json_schema": {"name": "file", "strict": True, "schema": {"type": "object", "properties": fields, "required": ["path", "content"], "additionalProperties": False}}})
	made.setdefault("temperature", FILE_TEMPERATURE)
	made["messages"] = _with(body.get("messages") or (), FILE_FORM)
	made[modelrelay.FORM] = name
	return made


def _with(messages, more):
	"""The messages of a question with a sentence after the last one of the user's."""
	made = list(messages)
	for at in range(len(made) - 1, -1, -1):
		if isinstance(made[at], dict) and made[at].get("role") == "user":
			content = made[at].get("content")
			made[at] = dict(made[at], content=content + [{"type": "text", "text": more}] if isinstance(content, list) else str(content or "") + "\n\n" + more)
			return made
	return made + [{"role": "user", "content": more}]


def writing(characters):
	"""What a status update says while a long answer is written."""
	return f"Goose's model is writing, about {max(1, round(characters / 600)) * 100} words so far."


# An answer that ends by itself is far shorter; a program of several hundred lines still fits.
LEAST_ANSWER = 4096


def longest(body, room, context):
	"""A question of Goose's with how long its answer may be, where Goose names nothing: a quarter of what the model can keep in mind, and its thinking besides."""
	return body if body.get("max_tokens") else dict(body, max_tokens=max(LEAST_ANSWER, int(context or 0) // 4) + int(room or 0))


# What Goose's shell says of a command that was ended because its time was up, and what Python says where a program asks for something typed.
_TIME_UP = re.compile(r"\bCommand timed out after \d+(?:\.\d+)? seconds?\b")
_NOBODY_TYPES = re.compile(r"^EOFError: EOF when reading a line\s*$", re.MULTILINE)
STILL_RAN = (
	"VisionClaw says: this is no error. The program was still running when the time for the command was up, as every program is that counts, waits or shows a window, and it was ended then. "
	"Nothing is missing on this computer, and the program is not to be written again because of it.")
NO_TYPING = (
	"VisionClaw says: this is no error of the program. Nobody can type into a command here, so every program that asks for something ends this way; the person types when they open the finished "
	"program. Leave the way it asks as it is. To try it, hand it its lines through a pipe.")


# What Goose's tools and PowerShell say where a file a model names is not there.
_NO_FILE = re.compile(
	r"\bFailed to read [^\n]+?: The system cannot find the (?:file|path) specified|\bCannot find path '[^'\n]*' because it does not exist|\bcan't open file '[^'\n]*': \[Errno 2\]")
# How long a file may be that is put beside such a result.
BESIDE_CHARS = 6000


def filesHere(texts, whole=True):
	"""What a model is told that named a file that is not there: the files there are, and the text of the only one where it is short. It then has all it needs, and nobody has to look for
	anything. The owner on 2026-12-24, after a change that was never made: "smart enough to get around this problem and fix it autonomously with little to no user input". texts: {name: text}."""
	names = [str(name).replace("\\", "/") for name in texts]
	if not names:
		return "VisionClaw says: there is no program file in this folder yet. Make it with the tool write."
	if len(names) > 1:
		return f"VisionClaw says: there is no file of that name. The program's files are {', '.join(names[:20])}. Use one of these names, exactly as it stands here."
	text = str(next(iter(texts.values())))
	return f"VisionClaw says: there is no file of that name. The program is in the file {names[0]}: use that name." + (
		f" This is {names[0]} as it is now:\n\n```\n{text.rstrip()}\n```" if whole and text.strip() and len(text) <= BESIDE_CHARS else "")


# How Goose begins what it tells the model after any step that was not allowed, whoever did not allow it (goose.exe 1.64.0). The model then gives up: "The user refused execution", it thought inside
# NVDA on 2026-12-24, where VisionClaw's own rules had refused and nobody had been asked.
DECLINED = "The user has declined to run this tool."


def notAllowed(why):
	"""What the model is told instead where VisionClaw's own rules refused a step: why, and how it goes on."""
	return (
		f"VisionClaw's own rules did not allow this. The person was not asked and did not say no, so go on with the task another way. The reason: {why} "
		"Your commands run in the project's folder already: name a file there by its name alone, without a folder before it, and make nothing outside it.")


def explained(body, lost=None, refused=None):
	"""A question of Goose's with a sentence of plain code after each result a model takes for a fault though it is none, and after each that names a file that is not there. lost(ident): what is said
	of the latter (filesHere), the same each time for the same result. Found inside NVDA on 2026-12-23:
	Qwen3 14B wrote a good timer with a window, tried it with a limit of ten seconds, took "timed out" for a failure, and wrote it again five times, each
	time worse. The same result always gets the same sentence, so that what the engine has read already stays the same. refused: {the step: why VisionClaw's own rules refused it}."""
	def more(text, ident):
		if DECLINED in text and (refused or {}).get(ident):
			return notAllowed(refused[ident])
		said = STILL_RAN if stillRan(text) else NO_TYPING if _NOBODY_TYPES.search(text) else lost(ident or text) if lost is not None and _NO_FILE.search(text) else ""
		return text if not said or said in text else text.rstrip() + "\n\n" + said
	messages = []
	for message in body.get("messages") or ():
		if isinstance(message, dict) and message.get("role") == "tool":
			content, ident = message.get("content"), str(message.get("tool_call_id") or "")
			if isinstance(content, str):
				message = dict(message, content=more(content, ident))
			elif isinstance(content, list):
				message = dict(message, content=[dict(part, text=more(part["text"], ident)) if isinstance(part, dict) and isinstance(part.get("text"), str) else part for part in content])
		messages.append(message)
	return dict(body, messages=messages) if messages else body


def stillRan(said):
	"""Whether a command was ended only because its time was up, and had reported no error until then."""
	return _TIME_UP.search(str(said or "")) is not None and "Traceback (most recent call last)" not in str(said)


def question(body, think=False, room=0, lost=None, refused=None):
	"""A question of Goose's as it goes on to the model: whether the model thinks in words of its own first, and in how many
	tokens at most. Goose asks many questions and keeps what was thought, so thinking without a limit fills the context."""
	made = dict(explained(body, lost, refused), chat_template_kwargs=dict(body.get("chat_template_kwargs") or {}, enable_thinking=bool(think)))
	return dict(made, thinking_budget_tokens=int(room)) if think and room else made


# --- Goose's own settings ---

PROVIDER = "visionclaw"
APPROVE = "approve"
POWERSHELL, BASH, CMD = "powershell", "bash", "cmd"
SHELLS = (POWERSHELL, BASH, CMD)
MAX_TURNS = 40


def configFolder(environ=None):
	"""Goose's usual place for its settings (the owner's answer to Q7)."""
	if host.LINUX:
		return goosehere.configFolder(environ)
	environ = environ or os.environ
	root = environ.get("GOOSE_PATH_ROOT") or ""
	return os.path.join(root, "config") if os.path.isabs(root) else os.path.join(environ.get("APPDATA", ""), "Block", "goose", "config")


def providerPath(config):
	return os.path.join(config, "custom_providers", PROVIDER + ".json")


def providerText(port, key, model, context):
	"""The file that tells Goose about VisionClaw's model: an address on this computer, VisionClaw's own key for it, the
	model's name and how much it holds."""
	return json.dumps({
		"name": PROVIDER, "engine": "openai", "display_name": "VisionClaw's model on this computer",
		"description": "Written by VisionClaw. The model runs on this computer and nothing is sent to the internet.",
		"api_key_env": "", "base_url": f"http://127.0.0.1:{int(port)}/v1/chat/completions",
		"models": [{"name": model, "context_limit": int(context)}], "headers": {"X-VisionClaw-Key": key},
		"timeout_seconds": 3600, "supports_streaming": True, "requires_auth": False, "dynamic_models": False,
	}, indent=1, ensure_ascii=False) + "\n"


def environment(base, model, shell=POWERSHELL, turns=MAX_TURNS):
	"""The environment Goose is started with, on top of base: nothing in it is a secret, and what names a cloud key in the
	user's own environment is left out, because only the model on this computer is used."""
	env = {name: value for name, value in dict(base).items() if not name.upper().startswith(("GOOSE_", "SECURITY_PROMPT"))
		and not re.search(r"(?:_API_KEY|_API_TOKEN|_ACCESS_KEY|_SECRET|_TOKEN)$", name.upper())}
	if base.get("GOOSE_PATH_ROOT"):
		env["GOOSE_PATH_ROOT"] = base["GOOSE_PATH_ROOT"]
	env.update({
		"GOOSE_PROVIDER": PROVIDER, "GOOSE_MODEL": model, "GOOSE_MODE": APPROVE, "GOOSE_TELEMETRY_OFF": "1",
		"GOOSE_TELEMETRY_ENABLED": "false", "GOOSE_DISABLE_SESSION_NAMING": "true", "GOOSE_SHELL": shell,
		"GOOSE_MAX_TURNS": str(int(turns)), "GOOSE_DISABLE_AUTO_DOWNLOAD": "true", "SECURITY_PROMPT_ENABLED": "true",
		"SECURITY_PROMPT_CLASSIFIER_ENABLED": "false", "GOOSE_DISABLE_KEYRING": "1",
		# Python keeps what a program prints into a pipe until the program ends: of one that was still running, the model was shown nothing at all.
		"PYTHONUNBUFFERED": "1"})
	return env


def sessionMeta(server=None, title=""):
	"""What session/new is given beside the folder: only Goose's coding tools and VisionClaw's own, so that a small model
	reads few tools (7,800 characters of request instead of 18,300, 2026-12-21), and a name plain code gives."""
	found = {"enabledExtensions": [{"type": "platform", "name": "developer"}] + ([{"type": "mcp", "server": server}] if server else [])}
	if title:
		found["sessionTitle"] = " ".join(str(title).split())[:80]
	return found


class NotPlain(Exception):
	"""Goose's settings file is not laid out in a way VisionClaw changes safely."""


def _blocks(text):
	"""config.yaml as its top-level entries: [(key or "", the lines whole)]. What stands before the first is under ""."""
	found = [["", []]]
	for line in str(text or "").splitlines(keepends=True):
		head = re.match(r"^([A-Za-z_][\w.-]*):(?=\s|$)", line)
		if head:
			found.append([head.group(1), [line]])
		elif line.strip() and not line[0].isspace() and line[0] not in "#-":
			raise NotPlain("a line that is no plain entry")
		else:
			found[-1][1].append(line)
	return [(key, "".join(part)) for key, part in found]


def settings(model, desktop=True):
	"""The entries VisionClaw's setup writes into Goose's settings file, as {key: the entry's text}."""
	return {
		"active_provider": f"active_provider: {PROVIDER}\n",
		"GOOSE_MODE": f"GOOSE_MODE: {APPROVE}\n",
		"GOOSE_TELEMETRY_ENABLED": "GOOSE_TELEMETRY_ENABLED: false\n",
		"SECURITY_PROMPT_ENABLED": "SECURITY_PROMPT_ENABLED: true\n",
		"GOOSE_DISABLE_SESSION_NAMING": "GOOSE_DISABLE_SESSION_NAMING: true\n",
		"GOOSE_MAX_TURNS": f"GOOSE_MAX_TURNS: {MAX_TURNS}\n",
	}


def _provider(model):
	return f"  {PROVIDER}:\n    enabled: true\n    model: {json.dumps(model)}\n    configured: true\n"


def withSettings(text, model):
	"""(Goose's settings file with VisionClaw's entries, what stood there before for each as {key: text or None}). Only
	those entries change; everything else stays byte for byte. NotPlain where the file cannot be changed safely."""
	blocks = _blocks(text)
	if len({key for key, _part in blocks if key}) != len([key for key, _part in blocks if key]):
		raise NotPlain("an entry that is there twice")
	have = dict(blocks)
	before = {}
	if blocks and blocks[-1][1] and not blocks[-1][1].endswith("\n"):
		blocks[-1] = (blocks[-1][0], blocks[-1][1] + "\n")
	for key, wanted in settings(model).items():
		before[key] = have.get(key)
		blocks = [(name, wanted if name == key else part) for name, part in blocks] if key in have else blocks + [(key, wanted)]
	before["providers"] = have.get("providers")
	if "providers" in have:
		first, _newline, rest = have["providers"].partition("\n")
		if first.split(":", 1)[1].split("#")[0].strip():
			raise NotPlain("providers written on one line")
		rest = re.sub(rf"(?m)^  {PROVIDER}:[^\n]*\n(?:(?:   [^\n]*|\s*)\n)*", "", rest if rest.endswith("\n") or not rest else rest + "\n")
		blocks = [(name, first + "\n" + _provider(model) + rest if name == "providers" else part) for name, part in blocks]
	else:
		blocks.append(("providers", "providers:\n" + _provider(model)))
	return "".join(part for _key, part in blocks), before


def withoutSettings(text, before, model=""):
	"""The settings file with what stood there before put back, for removal: an entry the user has changed since is left
	as it is. Returns (text, the entries that were left)."""
	wanted, left = settings(model), []
	found = []
	for key, part in _blocks(text):
		if key == "providers" and "providers" in before:
			part = re.sub(rf"(?m)^  {PROVIDER}:[^\n]*\n(?:(?:   [^\n]*|\s*)\n)*", "", part)
			if before["providers"] is None and part.strip() == "providers:":
				continue
		elif key in before and key in wanted:
			if part.strip() == wanted[key].strip():
				if before[key] is None:
					continue
				part = before[key] if before[key].endswith("\n") else before[key] + "\n"
			else:
				left.append(key)
		found.append(part)
	return "".join(found), left


# --- Projects ---

AGENTS = "AGENTS.md"
INSTRUCTION_FILES = ("AGENTS.md", ".goosehints", ".goosehints.local", "CLAUDE.md", ".cursorrules")
_BAD_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = re.compile(r"^(?:con|prn|aux|nul|com\d|lpt\d)(?:\..*)?$", re.IGNORECASE)


def projectName(text):
	"""A name as Windows takes it for a folder, or "" where nothing is left of it."""
	name = " ".join(_BAD_NAME.sub(" ", str(text or "")).split()).strip(". ")[:60].strip(". ")
	return "" if not name or _RESERVED.match(name) else name


# How commands are written here, by the user's choice of Goose's shell. Found inside NVDA on 2026-12-22: Qwen3.5 9B tried bash's ways first,
# was told by "python3" that Python is not there, and needed four more commands to find it.
SHELL_WORDS = {
	POWERSHELL: "Commands run in Windows PowerShell, not in bash", BASH: "Commands run in Git Bash on Windows", CMD: "Commands run in the Windows command prompt, cmd, not in bash"}
if host.LINUX:
	SHELL_WORDS[BASH] = "Commands run in bash, on Linux"


def agentsText(name, asked="", shell=""):
	"""AGENTS.md of a new project: what Goose reads at the start of every session in it. shell: which one runs its commands."""
	return (
		f"# {name}\n\n"
		"This file is yours: VisionClaw wrote it when it made this project, and you may change or delete any line. Goose reads\n"
		"it at the start of every session in this folder.\n\n"
		"## Who this program is for\n\n"
		"It is for a blind person who uses the NVDA screen reader, the keyboard, speech and braille, and no mouse. The person\n"
		"who asks for changes does not read or write code, unless they say that they do. So decide everything technical yourself, the\n"
		"usual and simplest way, never ask about code, files, libraries or tools, finish the work so that it can be used at once, and\n"
		"say what you did in short plain sentences without code.\n\n"
		"## Accessibility comes first\n\n"
		"In whatever language this program is written, accessibility goes before looks and before extra features, and a program that\n"
		"a screen reader cannot read is not finished.\n\n"
		"- Every control has a name that a screen reader says, and every field has a label.\n"
		"- Everything can be reached and worked with the keyboard, in an order that makes sense.\n"
		"- Nothing is told by colour, position or a picture alone.\n"
		"- What changes while the program runs is put where a screen reader notices it.\n"
		"- Use the standard controls of the system or of HTML, which tell the accessibility interfaces what they are. Never draw a\n"
		"  control by hand, and use no toolkit that does: tkinter, pygame and turtle tell a screen reader nothing.\n"
		"- A web page follows the Web Content Accessibility Guidelines, WCAG 2.2, level AA.\n"
		"- A window and a program without one are both right. One without a window writes plain lines, one thing to a line, and never\n"
		"  draws, clears or redraws the screen; VisionClaw puts an accessible window around the finished program, which stays open.\n"
		"- A program that talks by itself has settings with a labelled control for engine, voice, variant, rate, pitch and volume,\n"
		"  as far as its system has them, and leaves the talking to a screen reader that is running.\n"
		"- What the program keeps goes into the user's own data folder or a file named without a folder, never beside its own file:\n"
		"  an installed program is in C:\\Program Files, where it may not write.\n"
		"- The tool check_accessibility, where it is offered, looks at a window that is open already. Do not open one for it: a\n"
		"  finished program is started and checked for you afterwards, and what is wrong comes back to you.\n"
		"\n## What always holds\n\n"
		"- Work only inside this folder. Nothing is installed and nothing goes online without the person asking for it.\n"
		"- Never press keys, click or bring windows to the front from a command: the person is using this computer.\n"
		"- Make small changes, run the program or its tests after each, and stop when what was asked works.\n"
		"- Never start a program with a window from a command: VisionClaw starts it itself afterwards and tells what is wrong.\n"
		"- A command that is ended because its time was up is no error: the program was still running.\n"
		+ (f"- {SHELL_WORDS[shell]}. Python is started with the word {'python3, never python' if host.LINUX else 'python, never python3'}.\n" if shell in SHELL_WORDS else "")
		+ (f"\n## What the person asked for\n\n{asked.strip()}\n" if asked.strip() else ""))


def prompt(what):
	"""What Goose is handed: the user's own words, whole."""
	return str(what or "").strip()


# --- Sentences ---

SENT = (
	"Goose itself sends two requests that no setting stops: it asks models.dev for a list of AI models when it starts, and its "
	"desktop window asks GitHub whether there is a newer version. VisionClaw turns off what a setting turns off: its usage "
	"statistics and the automatic download of updates.")
SANDBOX = "VisionClaw's reading of what Goose wants to do prevents accidents. It is no promise that nothing can go wrong."


def megabytes(size):
	return f"{float(size or 0) / (1024 * 1024):.0f} MB"


def setupQuestion(package, uac="", gitHere=True, where=""):
	"""The question before Goose is installed: every fact and every change, by plain code."""
	return "\n".join((
		f"Install Goose, version {package['version']}? Goose is an AI agent that writes and changes programs in a folder on this "
		"computer. VisionClaw hands it tasks, asks you before it does anything that matters, and says what it did.",
		f"Where it comes from: Windows' own package manager, winget, fetches the installer of {package['publisher']} from github.com, "
		f"{megabytes(package['size'])}, and checks it against the checksum in its list. It is free, under {package['licence']}.",
		f"What it changes: it is installed for you only, in {where or folder()}, takes about {megabytes(INSTALLED_BYTES)}, and adds a Start menu entry "
		"and an entry in Windows' list of installed programs. It needs no administrator rights.",
		f"What VisionClaw sets in Goose: it uses VisionClaw's own model on this computer and no other, it asks before every tool "
		"it uses, and its shell is PowerShell, because VisionClaw can say what a PowerShell command does. What stood in Goose's "
		"settings before is kept and put back when you remove it.",
		SENT,
		("" if gitHere else "Git, which gives you the way back from what Goose changes, is not on this computer; VisionClaw asks about it next.")
		+ " To remove Goose later, say: remove Goose. Your project folders and Goose's own record of its sessions stay.",
	)).replace("\n ", "\n")


def packageQuestion(package, why, uac=""):
	return "\n".join(part for part in (
		f"Install {package['name']}, version {package['version']}? {why}",
		f"Windows' own package manager, winget, fetches it from {package['publisher']}'s page on github.com and checks it against the "
		f"checksum in its list. It is free, under {package['licence']}.",
		f"It adds a folder with its programs, an entry in Windows' list of installed programs, and its folder to the PATH. {uac}".strip(),
		"To remove it later: Windows Settings, Apps, Installed apps.") if part)


GIT_WHY = "Git keeps the state of a project folder, so that everything Goose changes can be put back with one sentence."
GH_WHY = "It is what puts a project on GitHub. You sign in to GitHub yourself, in your own browser."


NO_WAY_BACK = "Git is not on this computer, so what Goose changes there cannot be put back."
IN_ONEDRIVE = "That folder lies in your OneDrive: whenever OneDrive runs, it copies what is in it to Microsoft's servers."
SETS = (
	"Goose then uses VisionClaw's own model on this computer and no other, it asks before every tool it uses, and its shell is "
	"PowerShell, because VisionClaw can say what a PowerShell command does. While NVDA runs, VisionClaw waits for Goose on an "
	"address that only this computer can reach. What stood in Goose's settings before is kept and put back when you remove it.")


def connectQuestion(version):
	"""Before a Goose that is here already is set up."""
	return (
		f"Goose {version or ''} is on this computer already. Set it up to work with VisionClaw? ".replace("  ", " ") + SETS + " " + SENT)


def updateQuestion(package, version):
	return (
		f"Goose {version or 'of an unknown version'} is on this computer. Install version {package['version']}, which VisionClaw was tried with, over it? "
		f"Windows' own package manager, winget, fetches it from github.com, {megabytes(package['size'])}, and checks it against the checksum in its list. "
		"Close Goose's window first. Your settings and projects stay.")


def taskQuestion(what, projectSaid, model, expect="", everyChange=False, slow="", wayBack=True, unnamed=False, private=False, free=False, cloud=""):
	"""The one yes for a task. cloud: IN_ONEDRIVE for a new project that will lie there, or ""."""
	return " ".join(part for part in (
		"This can be done by Goose, the AI agent that writes programs." if unnamed else "",
		f"Hand this to Goose: {what.rstrip('.')}? It works in {projectSaid}, with the model {model} on this computer.",
		cloud,
		"You are asked before every change of a file." if everyChange else
		"It may write and change files in that folder without asking again; each change is said, and afterwards \"undo what Goose did\" puts all of it back.",
		"" if wayBack else "What it changes cannot be put back, because the state of this folder is not kept.",
		"It also runs its commands and the programs it writes without asking, as you chose in VisionClaw's settings, and VisionClaw cannot say what "
		"those programs do; undoing puts back only that folder. You are still asked where VisionClaw sees that something reaches outside "
		"that folder, or deletes, installs, downloads or publishes." if free else
		"You are asked every time before a command, and before anything outside that folder.",
		"This chat is private, but Goose keeps a record of its own of what it was asked and did." if private else "",
		expect, slow) if part)


STOP_REASONS = {
	"end_turn": "Goose finished.", "cancelled": "You stopped it.", "max_tokens": "Goose stopped because its answer grew too long for the model.",
	"max_turn_requests": "Goose stopped because it had used up the steps it may take for one task.",
	"refusal": "The model declined to go on.", "turns": "Goose stopped because it had used up the steps it may take for one task. Say \"tell Goose to continue\" to go on.",
	"failed": "Goose stopped because of a problem.", "gone": "Goose's program ended before the task was done.",
	"enough": "Goose finished.", "stuck": "Goose's model was stuck, so VisionClaw stopped it.",
	"drafted": "Your model wrote it one function at a time, and Goose had nothing left to do.",
	"repeats": "Goose asked for the same thing again and again after your no, so VisionClaw stopped it.",
	"mode": "VisionClaw stopped Goose: it used a tool without asking, so it is not in the asking mode VisionClaw set.",
}


def ended(reason, detail=""):
	text = STOP_REASONS.get(reason, "Goose stopped.")
	return text + (f" It said: {detail.strip()}" if detail and reason in ("failed", "gone") else "")


# --- A model that is stuck (goosetask.Run.stuck, modelrelay.Relay.stuck): what is said, what it is told, and what is said where it does not get out of it ---

STUCK = {
	modelrelay.CIRCLES: ("wrote the same text again and again", "Your last answer was ended, because you wrote the same text in it again and again. Do not show or repeat code in an answer. Do the one next step with a tool."),
	modelrelay.LONG: ("wrote one answer without an end", "Your last answer was ended, because it grew far too long. Do not show code in an answer. Do the one next step with a tool, and keep each file short."),
	modelrelay.SILENT: ("gave no sign for minutes", "Your last answer was ended, because nothing came any more. Do the one next step with a tool."),
	"command": ("ran the same command again and again, with the same result", "You ran this command several times, and nothing changed in between, so its result stays the same: {about}\nDo not run it again. Read what it said, change what causes it, or finish where nothing is wrong."),
	"file": ("wrote the same file anew again and again", "You wrote {about} anew several times. Do not write it from the beginning again. Read it once, change only the lines that are wrong with the tool edit, and finish."),
}
# How often a model that is stuck is asked in another way before the user is told that it does not get out of it.
MOST_LOOPS = 3


def stuckNow(why):
	"""Said at once."""
	return f"Goose's model {STUCK.get(why, STUCK[modelrelay.SILENT])[0]}, so VisionClaw stopped it."


ANOTHER_WAY = "VisionClaw tells the model what went wrong and asks it in another way."


def outOfIt(why, about=""):
	"""What the model is told in the next round."""
	return "VisionClaw says: " + STUCK.get(why, STUCK[modelrelay.SILENT])[1].replace("{about}", " ".join(str(about).split())[:400])


def stillStuck(why, times, model, there):
	"""Said at the end, where the last round was stuck too. there: whether there is a program now."""
	return (
		f"Goose's model {STUCK.get(why, STUCK[modelrelay.SILENT])[0]}" + (f". VisionClaw stopped it {times} times and asked it in another way each time" if times > 1 else ", so VisionClaw stopped it") + (
			". What it wrote until then is kept, and VisionClaw did the rest." if there else
			f". It did not get out of it, so this is not finished. The model {model} may be too small for this: another one often does better, and NVDA+Alt+M is where you choose it. Asking for less at once helps too."))


def turnsUsed(message):
	"""Whether an error of session/prompt is Goose's own limit of steps (it is sent as an error, tried on 2026-12-21)."""
	return "maximum number of actions" in str(message or "").lower()
