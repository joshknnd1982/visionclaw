# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - answering a question from everything that can be asked on this computer, in this order: NVDA
# (its commands and its user guide), the program in front, its window, and Windows itself. A question like
# "how can I use the keyboard to navigate my desktop" used to be put to NVDA's commands alone, and the command
# that shares the words "keyboard" and "desktop" was given as the answer. Here every source gives what it has
# as small passages, plain code ranks all of them together by what the question is about, and what is not
# about it is left out; when nothing is, plain code says so, because a small model cannot. No NVDA dependencies.

import html
import re

from . import commands, host, match, mmr, ranking, reading
from .llm import clip, uncut
from .memory import _COMMON, _WORD, stem

NVDA, APP, WINDOW, SYSTEM = "nvda", "app", "window", "system"
# Asked after those four, every time: the documents the user put into VisionClaw's library (claw/library.py),
# and what the user asked VisionClaw to remember (claw/memories.py).
LIBRARY, MINE = "library", "mine"
# Then what is written on VisionClaw's scratchpads (claw/scratchpad.py): the open task, what the models learned in this
# program or website, and, where the question points back at one, the descriptions. Each line says which scratchpad.
PAD = "pad"
# Free material that teaches NVDA, downloaded when the user asked for it (claw/training.py). It was written by
# others than NV Access and some of it for an older NVDA, so among equals it comes after what NVDA, the
# program, the window and Windows say themselves.
TRAINING = "training"
# The order in which the sources are asked, and in which equally good answers are given.
ORDER = (NVDA, APP, WINDOW, SYSTEM)
RANK = ORDER + (TRAINING, LIBRARY, MINE, PAD)
ORIGINS = {
	NVDA: "NVDA", APP: "this program", WINDOW: "this window", SYSTEM: "Windows", LIBRARY: "your library",
	MINE: "what you asked VisionClaw to remember", TRAINING: "the training material", PAD: "your scratchpads"}
# Who the keys of the desktop and the file manager are from in the notes for Linux (onlinux/knowledge).
SONA = "Sona"
if host.LINUX:
	ORIGINS[NVDA], ORIGINS[SYSTEM] = "Linda", host.THE_SYSTEM
TOOL = "look_up"
# Questions about the interfaces through which programs tell screen readers what is on the screen. Notes on
# them would answer everyday questions with how a program is made ("button" is an ARIA role), so they are
# only asked when the question names one of them.
_API = re.compile(
	r"\b(ui ?automation|uia|msaa|active accessibility|iaccessible2?|ia2|wai-?aria|aria(-\w+)?|accessibility "
	r"(api|apis|interfaces?|tree|events?|propert(y|ies))|java access bridge|access bridge|jab|jabswitch|java "
	r"(program|app|application)s?|swing|control (types?|patterns?)|automation ?id|automationproperties|"
	r"accessible ?(name|role|description|state)s?|live regions?|landmarks?|winevents?|win events?|"
	r"(invoke|value|range ?value|toggle|expand ?collapse|selection ?item|selection|scroll ?item|scroll|text|grid|"
	r"table|window|legacy ?iaccessible|transform|dock|annotation) patterns?|"
	r"accessibility (of|for) (a|my|the) (program|app|application|control|web ?page|site)|screen reader support)\b",
	re.IGNORECASE)
# Notes about programs that many people use. Asked when the question names the program, or the user is in it.
_BROWSERS = re.compile(
	r"\b(chrome|google chrome|msedge|edge|firefox|browsers?|web ?pages?|web ?sites?|sites?|tabs?|address bar|"
	r"bookmarks?|favou?rites|downloads|browsing history|incognito|inprivate|private window)\b", re.IGNORECASE)
_OFFICE = re.compile(
	r"\b(microsoft word|ms word|in word|word (document|processor|file)s?|winword|excel|spreadsheets?|"
	r"work ?books?|work ?sheets?|cells?|outlook|e-?mails?|inbox|ribbon|office)\b", re.IGNORECASE)
# VisionClaw's own notes on a game controller, fingers, pressure and games that read the mouse directly.
_INPUTS = re.compile(
	r"\b(controllers?|game ?pads?|joy ?pads?|joysticks?|xbox|playstation|triggers?|thumb ?sticks?|bumpers?|d-?pad|"
	r"pinch\w*|fingers?|touch\w*|pressure|stylus|mouse ?look|own (mouse )?(pointer|cursor)|reads? the mouse|"
	r"direct mouse|turns? the view|first[- ]person)\b", re.IGNORECASE)
# What VisionClaw itself does on the computer for the user: asked only when the question names one of these.
_COMPUTER = re.compile(
	r"\b(recycle bin|recycling bin|trash|system volume|computer'?s? volume|mute (my|the) computer|shut ?down|restart (my|the) "
	r"(computer|pc|laptop)|lock (my|the) (computer|pc|laptop)|disk space|free space|free up (some )?(disk )?space|temporary files|my drive|downloads folder|documents folder|"
	r"switch to|minimi[sz]e|maximi[sz]e|close (a|the|this) window|several things|more than one thing|multi-?step|"
	r"if you see|check ?box|slider|option|switch|system ?tray|notification area|task ?bar|hidden icons|desktop icons)\b"
	r"|\b(can|could|will|does) (you|visionclaw)\b.{0,40}\b(open|close|find|empty|start|launch|turn|set|do)\b"
	r"|\bwhat can (you|visionclaw) do\b", re.IGNORECASE)
# Being put on a control, a page or a window, where the user is after a request, and help offered by itself
# (claw/placing.py, claw/landing.py, claw/troubles.py): asked only when the question names one of these.
_PLACING = re.compile(
	r"\b(put|place|take|get|bring|move) (me|the focus|the cursor)\b|\bnvda\+alt\+y\b|\boffers? (of )?help\b"
	r"|\b(most useful|most helpful) (control|item|thing|button|field)\b|\bwhere (am i|i am|i end up|i'?m left)\b.{0,40}\b(after|done)\b"
	r"|\b(left|lost) in the middle of nowhere\b|\b(page|tab) (two|2|three|3) of\b|\b(edit field|check box|tab) (of|in) (a|the|this) dialog\b",
	re.IGNORECASE)
# The notes on native helpers: asked only where the question names a native helper, a C++ helper or VisionClaw's
# last resort. "What is MSAA" and "how do I compile C++" name none of them.
_NATIVE_NOTES = re.compile(
	r"\b(native|c\s?\+\+|cpp) (deep[- ]query )?helpers?\b|\bnative deep[- ]quer(y|ies)\b|\blast resort\b"
	r"|\b(uia[- ]tree|msaa[- ]tree|win[- ]controls|a11y[- ]probe|compare[- ]views) helper\b", re.IGNORECASE)
# PowerShell, commands and VisionClaw's abilities: asked only when the question names one of these.
# The notes on tools: asked only where the question names a command-line tool, tools VisionClaw downloads, winget
# or Coreutils. "Which tools does NVDA have for tables" names none of them.
# The Janas engine, LookAtMyQuant's builds, and which build of Qwen 4 fits a computer (claw/janas.py, bestfit.py).
_ENGINES = re.compile(
	r"\bjanas\b|\blook ?at ?my ?quant\b|\bbest fit for (?:this|my) (?:computer|pc)\b|\bqwen ?-?4\b.{0,40}\b(?:fits?|computer|pc)\b"
	r"|\b(?:tun(?:e|ed|es|ing)|calibrat\w*|optimi[sz]\w*)\b.{0,30}\b(?:the|your|its|visionclaw'?s?) engine\b(?! of)|\bengine\b.{0,30}\b(?:tuned|tuning|usual settings)\b", re.IGNORECASE)
_TOOLS = re.compile(
	r"\b(grep|coreutils|winget|command[- ]line tools?|adb|scrcpy|yt-dlp|pandoc|exiftool|usb debugging)\b|\btools? (you|visionclaw) (can |could |have |has )?(download|install|get|remove)(ed|s)?\b"
	r"|\b(download|install|remove|uninstall)(ed|ing)? (a |the |any |some )?(command[- ]line )?tools?\b|\bclosest (tool|command)\b"
	r"|\b(unix|linux) (tools?|commands?)\b", re.IGNORECASE)
# Goose, the AI agent for programs (claw/goose.py): only where the question names it, and never the bird.
_GOOSE = re.compile(
	r"(?<!mother )(?<!wild )(?<!canada )(?<!roast )(?<!a )(?<!snow )\bgoose\b(?! (?:bumps?|chase|egg|feathers?|fat|down|step)\b)|\bcoding projects?\b"
	r"|\bdecompil\w*|\bdisassembl\w*|\breverse[- ]?engineer\w*|\bghidra\b|\brizin\b|\bilspy\w*|\bdetect it easy\b|\btake (?:a|this|the|that) (?:program|exe|dll)\b.*\bapart\b"
	# How a program of the user's own is made, given to others, installed or made to talk: "how do I make an installer for a program I made".
	r"|\bprograms? (?:that )?(?:i|you|visionclaw)(?: have|'ve)? (?:made|wrote|written|built)\b|\bspeech settings of (?:a|my|the)\b|\b(?:make|write|build|create) (?:me )?(?:an? )?(?:iphone|ipad|ios|android|linux) (?:app|program)s?\b"
	r"|\b(?:make|write|build|create) (?:an? )?(?:program|app)s? for (?:an? |my )?(?:iphone|ipad|android|linux)\b",
	re.IGNORECASE)
_POWERSHELL = re.compile(
	r"\bpower\s?shell\b|\bcmdlets?\b|\b(your|visionclaw'?s?) (abilities|commands|own tools?)\b|\babilit(y|ies)\b"
	r"|\b(run|ran|running) (a |any |my |this )?(scripts?|commands?)\b|\bscripts? (history|you ran)\b|\bcommand line\b",
	re.IGNORECASE)
# What VisionClaw learns by itself (claw/curator.py): asked only when the question is about VisionClaw learning,
# noticing or writing down by itself, its learned skills, or where it never learns. "How do I learn braille" is not.
# Words typed in a hurry, misspelled or heard wrongly (claw/spelling.py): asked only when the question names them.
_TYPING = re.compile(r"\btypos?\b|\bmis-?typ\w*|\bmis-?spel\w*|\bspelling\b|\bspelled\b|\bspellers?\b|\bspell ?check\w*|\bmis-?heard\b|\bmis-?hear\w*|\bheard (me |it |that |my \w+ )?wrong(ly)?\b|\b(typing|spelling) (mistakes?|errors?)\b|\btyp\w* (too )?(fast|quickly|in a hurry)\b", re.IGNORECASE)
_LEARNING = re.compile(
	r"\b(you|visionclaw|it) (learn|learns|learned|learnt|notice|notices|noticed)\b.{0,40}\b(by (yourself|itself)|on (your|its) own|about me|from me)\b"
	r"|\blearn(ing|s|ed)? by (yourself|itself)\b|\b(stop|quit) (you |visionclaw )?(from )?learning\b|\blearned (skills?|chains?|instructions?)\b"
	r"|\bwhat (you|visionclaw) (have |has )?(learn(ed|t)|noticed) (by (yourself|itself)|about me)\b|\bnever[- ]learn\b"
	r"|\b(forbid|stop|prevent)\b.{0,30}\b(learning|remembering|noticing)\b|\blearning inbox\b"
	r"|\b(undo|forget|delete)\b.{0,30}\b(you|visionclaw) (have |has )?(learn(ed|t)|noticed)\b"
	r"|\b(memor(y|ies)|things) (you|visionclaw) (noticed|wrote (down )?by (yourself|itself))\b", re.IGNORECASE)
# Scratchpads, and VisionClaw's own logs, bugs and code: asked only when the question names one of these.
_SCRATCH = re.compile(
	r"\bscratch[ -]?pads?\b|\b(your|visionclaw'?s?) (own )?(logs?|bugs?|errors?|code|corrections?|fix(es)?)\b"
	r"|\b(fix|repair|correct|diagnose|debug)\w* (yourself|itself|your own code|visionclaw)\b|\blearn\w* on the fly\b"
	r"|\bwrite (things )?down\b.{0,30}\b(you|models?|visionclaw)\b|\b(models?|visionclaw) (write|keep|take)s? (notes|things down)\b"
	# 1.18.0: carrying on after a stop, lines that earn trust or are set aside, and what was learned in a program.
	r"|\b(carry on|continue|resume|pick up)\b.{0,30}\b(stopped|left off|stop (it|a request|visionclaw))\b|\bset aside\b"
	r"|\b(lines?|notes?) (earn|gain|lose)s? trust\b|\bwhat (you|visionclaw) (have |has )?learn(ed|t)\b",
	re.IGNORECASE)
# A setting for one program, a request that follows another, a date in a calendar, and asking by voice: asked only
# when the question names one of these.
_ASKING_NOTES = re.compile(
	r"\b(focused (control|object|item|button)|control (i'?m|i am) on|navigator object|not sure what i mean|"
	r"(does|did|do) (not|n't) ask|without asking|only in (this|one|that|a) (program|app)|(one|a single|each) (program|app)\b.{0,20}\bsettings?|settings? for (one|a|this|each) "
	r"(program|app)|configuration profiles?|own settings|do that again|say that again|follow[- ]?ups?|calendars?|date ?pickers?|"
	r"pick(ing)? a date|by voice|with my voice|voice input|speech model|speech recognition|dictat\w+|microphone|"
	r"speak (my|a|the) requests?|talk to (you|visionclaw)|stuck|step by step|work(ing)? through|usual way|"
	r"(your|visionclaw'?s?) (own )?voice|voice of (your|its) own|every (application|program|app)|everywhere|"
	r"jaws migrat\w+|migration assistant|jaws\b.{0,30}\b(keys?|keystrokes?|commands?|hot ?keys?|shortcuts?)|"
	r"classic ?speech|verbosity|(speech|sound) schemes?|voice profiles?|"
	r"(which|what|best|smaller|larger|bigger|faster|different|switch\w*|suggest\w*|recommend\w*) (ai )?models?|quants?|"
	r"understood as|teach (you|visionclaw) (a |my |the )?(own )?(words?|phrases?)|(my|your) own words|words? (i|you) taught|"
	r"taught (you|visionclaw)|work ?sheets?|piece by piece|in pieces|one piece|several parts|one question at a time|"
	# Status updates while VisionClaw takes long (claw/busy.py).
	r"status updates?|how far (along )?(is |are )?(you|visionclaw)|(you|visionclaw) (is |are )?tak\w+ (so |too |this )?long|"
	r"still working|"
	# Who picks the model for each job, a correction kept as the user's own words, and votes (claw/modelpick.py,
	# claw/corrections.py, llm.LLM._vote).
	r"picks? (the |a |my )?models?|which model does each job|models? for each (job|request)|no,? i meant|"
	r"not what i (meant|asked)|correct(ing)? (you|visionclaw)|got (it|my request) wrong|asked more than once|votes?)\b"
	# JAWS with a written-out key, as in "JAWS's Insert+F7". JAWS alone is not enough: "what is the JAWS cursor
	# called in NVDA" was answered with the note on the JAWS Migration Assistant (measured on 2026-11-18).
	r"|\bjaws\b.{0,20}\w\+\w", re.IGNORECASE)
# NVDA's own list of what is new in its newest versions. Every line of it names something NVDA does, so it is
# asked only when the question is about what is new, what changed or was fixed, or a version.
_NEWS = re.compile(
	r"\bwhat('s| is| was) (new|changed|fixed|different)\b|\bnew (in|features?|versions?|things?)\b|\brelease notes?\b"
	r"|\b(latest|newest|this|last|new|current) (version|release|update)\b|\bchange ?log\b|\b20\d\d\.\d\b"
	r"|\bnvda\b.*\b(changed|changes|fixed|fixes)\b|\b(changed|changes|fixed|fixes)\b.*\bnvda\b", re.IGNORECASE)
# Questions about stubborn programs, controls and web pages, the access notes and the model for hard cases.
_STUBBORN = re.compile(
	r"\b(stubborn|inaccessible|not accessible|unlabel+ed|without a name|no name|custom (controls?|drop-?downs?|menus?)|"
	r"plain parts|reads? (it |this )?as (a )?(pane|unknown|group|text|clickable)|says (pane|unknown|clickable)|"
	r"(checked|pressed|expanded|collapsed|selected|on or off)\b.{0,30}\b(state|say|says|announce\w*)|states? (is |are )?missing|"
	r"access notes|hard cases?|larger model|bigger model|14 ?b|model for hard|window (is )?(hidden|behind)|behind another window|"
	r"focus (is )?(lost|stuck)|takes? no focus|does not take the focus|toolkit|window class)", re.IGNORECASE)
# What a sighted helper was needed for (docs/PLAN-ten-scenarios.md): asked only when the question names one of them.
_SIGHTED_HELP = re.compile(
	r"\b(scanned|flattened|untagged|fill and sign|blank lines?|dotted lines?|line to sign|sign(ing)? a (pdf|form|document)|"
	r"installers?|setup wizards?|install wizards?|next until|bundled|toolbars?|"
	r"(latest|last|newest) (picture|image|photo)|memes?|product (photo|picture|image)|gallery|pictures? in (a|this|the) chat|"
	r"apa|mla|double[- ]?spac\w+|line spacing|hanging indent|margins?|fits? on (one|a single) page|page count|how many pages|"
	r"text ?box(es)?|captchas?|recaptcha|hcaptcha|not a robot|verify (you are|i am|i'm) human|audio challenge|"
	r"swatch(es)?|(colou?r|size|storage) options?|seat ?maps?|(window|aisle) seats?|exit row|"
	r"red (border|outline|text)|outlined in red|card numbers?|security codes?|cvv)\b"
	r"|\b(knob|dial|fader)\b.{0,40}\b(percent|number|\d+)\b|\btype\b.{0,20}\b(password|pin)\b", re.IGNORECASE)
# NVDA's own log as VisionClaw reads it (claw/nvdalog.py): asked only when the question names NVDA's log, its logging level,
# or NVDA freezing or crashing.
_NVDA_LOG = re.compile(
	r"\bnvda'?s? (own )?(log|logs|log files?|logging)\b|\blogging level\b|\blog level\b|\blog viewer\b|\bnvda-old\b"
	r"|\bnvda (froze|freez\w*|frozen|hangs?|hung|crash\w*)\b|\badd-?ons? (causing|breaking|crashing|freezing)\b"
	r"|\bdev(eloper)? ?info\b|\bnvda remote\b.{0,30}\bconnect\w*", re.IGNORECASE)
# A whole program made accessible window after window (claw/appaccess.py): asked only when the question names the windows
# of a program, the plan, or a whole program made accessible.
_PROGRAM_MAP = re.compile(
	r"\b(every|each|all|other|new|its|program'?s?|app'?s?)\s+(windows?|dialogs?|screens?)\b|\b(windows?|dialogs?) of (this|the|a|my) "
	r"(program|app|application|game)\b|\b(whole|entire) (program|app|application|game)\b|\b(accessibility )?plan\b"
	r"|\blearn\w* (this|the|a|each|every|new|other) (window|dialog|screen)s?\b|\bplanned fix(es)?\b", re.IGNORECASE)
# How a window is laid out, learned quick or deep (claw/windowlearn.py): asked only when the question names learning a
# window's layout, a quick or a deep look, a tour of a window, or the file of layouts.
_LAYOUT_NOTES = re.compile(
	r"\b(quick|deep) (look|learn\w*|mode)\b|\b(learn\w*|learning) (a|this|the|how a) (window|dialog|screen|program'?s? window)\b.{0,40}"
	r"\b(laid out|layout|quick|deep)\b|\b(window|dialog|screen|program|app)\b.{0,30}\b(laid out|layout)\b"
	r"|\b(layout|laid out)\b.{0,30}\b(window|dialog|screen|program|app)\b|\btour of (a|this|the) (window|dialog|program|app|screen)\b"
	r"|\b(file|folder) of layouts\b|\blayouts? (file|folder)\b|\blens(es)?\b|\bhow visionclaw learns a window\b"
	r"|\b(sheet|list) of (its |the |a window'?s? )?(shortcuts|keys)\b|\bwhat (holds|is next to) what\b", re.IGNORECASE)
# Where each knowledge file belongs, and what it is called when an answer is taken from it, and, for some,
# what a question or the program in front must name for the file to be asked. A file that is not listed is
# NVDA's.
NOTES = {
	"windows-keyboard": (SYSTEM, "Windows"),
	"windows-accessibility": (SYSTEM, "Windows"),
	"app-explorer": (SYSTEM, "Windows"),
	"userGuide": (NVDA, "NVDA's user guide"),
	"addons": (NVDA, "an add-on's help"),
	"making-apps-accessible": (NVDA, "VisionClaw's notes"),
	"making-websites-accessible": (NVDA, "VisionClaw's notes"),
	"guides": (NVDA, "NVDA's developer guides"),
	"changes": (NVDA, "NVDA's list of what is new", _NEWS),
	"api-uia": (SYSTEM, "VisionClaw's notes on UI Automation", _API),
	"api-msaa-ia2": (SYSTEM, "VisionClaw's notes on MSAA and IAccessible2", _API),
	"api-aria": (SYSTEM, "VisionClaw's notes on ARIA for web pages", _API),
	"api-java-access-bridge": (SYSTEM, "VisionClaw's notes on the Java Access Bridge", _API),
	"app-browsers": (APP, "VisionClaw's notes on web browsers", _BROWSERS),
	"app-office": (APP, "VisionClaw's notes on Word, Excel and Outlook", _OFFICE),
	"visionclaw-inputs": (NVDA, "VisionClaw's notes on game controllers, touch, pressure and games", _INPUTS),
	"visionclaw-computer": (NVDA, "VisionClaw's notes on what it does on the computer for you", _COMPUTER),
	"visionclaw-scratchpad": (NVDA, "VisionClaw's notes on its scratchpads and its own logs and code", _SCRATCH),
	"visionclaw-powershell": (NVDA, "VisionClaw's notes on PowerShell, commands and its abilities", _POWERSHELL),
	"visionclaw-tools": (NVDA, "VisionClaw's notes on command-line tools it can find, download and remove", _TOOLS),
	"visionclaw-engines": (NVDA, "VisionClaw's notes on the Janas engine, on tuning the engine, and on which Qwen 4 fits a computer", _ENGINES),
	"visionclaw-goose": (NVDA, "VisionClaw's notes on Goose, which writes programs, and on coding projects", _GOOSE),
	"visionclaw-native": (NVDA, "VisionClaw's notes on native helpers, its last resort for a window that tells NVDA little", _NATIVE_NOTES),
	"visionclaw-learning": (NVDA, "VisionClaw's notes on what it learns by itself, and how to see, undo and forbid it", _LEARNING),
	"visionclaw-placing": (NVDA, "VisionClaw's notes on putting you on a control, page or window, and on help it offers", _PLACING),
	"visionclaw-asking": (
		NVDA, "VisionClaw's notes on settings for one program, follow-up requests, calendars, asking by voice and models",
		_ASKING_NOTES),
	"visionclaw-stubborn": (
		NVDA, "VisionClaw's notes on stubborn programs, controls and web pages, and the model for hard cases", _STUBBORN),
	"visionclaw-sighted-help": (
		NVDA, "VisionClaw's notes on scanned forms, installers, pictures in a chat, documents, checks, shopping and seats",
		_SIGHTED_HELP),
	"visionclaw-nvdalog": (NVDA, "VisionClaw's notes on reading NVDA's own log", _NVDA_LOG),
	"visionclaw-program-access": (
		NVDA, "VisionClaw's notes on making a whole program accessible, window after window", _PROGRAM_MAP),
	"visionclaw-layout": (
		NVDA, "VisionClaw's notes on learning how a window is laid out, quick or deep", _LAYOUT_NOTES),
	"visionclaw-typing": (
		NVDA, "VisionClaw's notes on words typed in a hurry, misspelled or heard wrongly", _TYPING),
}
# Chains of steps (claw/skillchain.py, chaintools.py): asked only when the question names a chain, with the gate
# claw/knowledge.py keeps for it (2026-11-24).
from . import knowledge as _gates  # noqa: E402

NOTES["visionclaw-chains"] = (NVDA, "VisionClaw's notes on chains of steps", _gates.ONLY_FOR["visionclaw-chains"])
NOTES["visionclaw-chat"] = (NVDA, "VisionClaw's notes on the VisionClaw chat", _gates.ONLY_FOR["visionclaw-chat"])
# The notes of Phase 8 (docs/skillschain.md, Part 08, section 9), each behind the gate claw/knowledge.py keeps for
# it: asked only where the question, or the program in front, names its subject.
from . import knowledge as _knowledge  # noqa: E402

NOTES.update({
	"powershell-basics": (SYSTEM, "VisionClaw's notes on PowerShell itself, from Microsoft's pages", _knowledge.GATED["powershell-basics"]),
	"powershell-files": (
		SYSTEM, "VisionClaw's notes on PowerShell's commands for files, from Microsoft's pages", _knowledge.GATED["powershell-files"]),
	"powershell-processes": (
		SYSTEM, "VisionClaw's notes on PowerShell's commands for running programs, from Microsoft's pages",
		_knowledge.GATED["powershell-processes"]),
	"powershell-registry": (
		SYSTEM, "VisionClaw's notes on PowerShell and the registry, from Microsoft's pages", _knowledge.GATED["powershell-registry"]),
	"powershell-uia": (
		SYSTEM, "VisionClaw's notes on UI Automation from PowerShell, from Microsoft's pages", _knowledge.GATED["powershell-uia"]),
	"coreutils-for-windows": (
		SYSTEM, "VisionClaw's notes on Coreutils for Windows, from Microsoft's pages", _knowledge.GATED["coreutils-for-windows"]),
	"winget": (SYSTEM, "VisionClaw's notes on winget, from Microsoft's pages", _knowledge.GATED["winget"]),
	"powershell-errors": (
		NVDA, "VisionClaw's notes on what went wrong with a PowerShell command", _knowledge.GATED["powershell-errors"]),
	"powershell-nvda": (NVDA, "VisionClaw's notes on NVDA's own folders and files", _knowledge.GATED["powershell-nvda"]),
	"powershell-settings": (
		SYSTEM, "VisionClaw's notes on the settings of Windows it can read and change", _knowledge.GATED["powershell-settings"]),
})
# Written for people who write add-ons. Left out unless the question is about that.
if host.LINUX:
	for _name in ("windows-keyboard", "windows-accessibility", "app-explorer"):
		NOTES[_name] = (SYSTEM, SONA)
	NOTES["powershell-settings"] = (SYSTEM, "VisionClaw's notes on the settings of the desktop it can read and change", _knowledge.GATED["powershell-settings"])
	NOTES["visionclaw-powershell"] = (NVDA, "VisionClaw's notes on commands and its abilities", _POWERSHELL)
DEVELOPER_NOTES = frozenset(("addon-development", "objects-and-events", "nvda-inside", "guides"))
_DEVELOPER = re.compile(
	r"\b(add-?ons?|plug-?ins?|code|coding|script(s|ing)?|python|function|method|class|module|api|develop\w*|"
	r"program(ming|mer)|source|event|nvdaobject)\b", re.IGNORECASE)
# How a result begins when nothing that was found is about the question. It is then said as it is.
NOTHING = "Nothing was found about"
# What is said when a model read what was found and says that none of it answers the question.
NO_ANSWER = "Nothing that was found answers that. The nearest thing found, which may not be what you want:"
# A passage is about this long, so that every source is weighed in pieces of the same size.
PASSAGE_CHARS = 340
MAX_FOUND = 3
# How many are looked at before the few that are given are chosen.
WIDE = 40
# All that is given back fits in what the model that answers is shown.
BUDGET = reading.MEASURED[reading.LOOKUP]
# What is kept must cover at least this share of what the question names, by the weight of its words, and
# score at least this share of the best.
COVER = 0.45
SHARE = 0.75
# A word that only asks breaks a tie here and no more: "shortcut" must not outweigh what the shortcut is for.
LIGHT = 0.05
# Words of a question that say how something is to be done or asked, and not what: every answer is a way to
# do something with the keyboard.
_MEANS_WORDS = (
	"keyboard shortcut shortcuts hotkey hotkeys way ways computer explain help work works working able "
	"possible easy easily quick quickly best find know learn check see mean means called much many")
# The few words that say nothing in any question. Used when a question has no other words: "what is the NVDA
# key" is about the NVDA key.
_EMPTY = frozenset((
	"the and for with that this from have has was were are not but you your can will what how why which into "
	"out does did please want need just some any all now here there its it's about tell").split())
# Words that point at where the user is. Then the program, the window and the focused control are part of
# the answer, whatever else is found.
_HERE = re.compile(
	r"\bhere\b|\bfocused\b|\bin front\b|\bwhere am i\b|\bam i (in|on)\b|\bwhat can i do\b"
	r"|\bth(is|e current) (program|app|application|window|dialog|control|button|field|list|menu|screen|game|page"
	r"|site|website|thing|one|box|item|tab)\b", re.IGNORECASE)
# A question that asks what something is, and not which key does it.
_WHAT_IS = re.compile(
	r"^\s*(what('s| is| are| does| do)|explain|tell me about|describe|who is|why)\b"
	r"|^\s*how (do|can|would|should) (i|you|we) use (?!(the|my|a) (keyboard|keys)\b)|^\s*how do(es)? .*\bwork\b",
	re.IGNORECASE)
_ASKS_KEY = re.compile(
	r"\b(what|which) (key|shortcut|command|hot ?key|gesture)s?\b|\bpress\b"
	r"|\b(key|shortcut|command|hot ?key|gesture)s? (for|to|that|do i|does|is used|are used)\b", re.IGNORECASE)
# A key written out, like NVDA+T or control+alt+n.
_MODIFIER = r"(?:nvda|control|ctrl|alt|shift|windows|win|insert|caps ?lock" + ("|super|linda)" if host.LINUX else ")")
_KEY = re.compile(rf"\b(?:{_MODIFIER}\s*\+\s*)+[a-z0-9]+\b", re.IGNORECASE)
_SENTENCE = re.compile(r"(?<=[.!?;])\s+")


# Different words people use for one thing. Kept short: only what real questions were seen to miss.
_SAME = {
	"talk": "speak", "speech": "speak", "spoken": "speak", "app": "program", "applic": "program", "exit": "quit",
	# "focus" loses its s as if it were many of something, and "focused" does not.
	"focu": "focus",
	"pc": "comput", "laptop": "comput", "tray": "notific", "erase": "delet", "remov": "delet",
}
if host.LINUX:
	_SAME["linda"] = "nvda"  # the screen reader, by the name it has there


def root(word):
	"""A word cut down further than memory.stem does, so that navigate, navigating, navigation and navigator
	are one word, as are close and closing, move and moving, stop and stopping. Used on both sides of every
	comparison here, so it only has to be the same for both."""
	cut = word
	for suffix in ("ation", "ator", "ate", "at"):
		if word.endswith(suffix) and len(word) - len(suffix) >= 5:
			cut = word[:-len(suffix)]
			break
	else:
		if len(word) >= 4 and word.endswith("e"):
			cut = word[:-1]
		elif len(word) >= 4 and word[-1] == word[-2] and word[-1] not in "aeioulsf":
			cut = word[:-1]
	return _SAME.get(cut, cut)


def roots(found):
	return {root(word) for word in found}


# Names of two short words, joined into one, because a word of two letters is not a word here: "UI" of
# "UI Automation" would be lost, and every section that says "automation" would look alike.
_JOINED = ((re.compile(r"\bui[ -]?automation\b|\buia\b", re.IGNORECASE), "uiautomation"),)
# The name of a model whose first part, before a dot, is a single letter, like the Eurobraille displays b.book and b.note in
# NVDA's user guide: written as one word, on both sides of every comparison, so that the "book" of "b.book" is no word of
# its own (a word here has three letters or more, so the "b" was dropped and "book" was left). Found inside NVDA on
# 2026-11-25: "How do I read this book" was given the b.book's key table. Kept to one letter: in ui.message, wx.CallLater
# and ls.exe the part after the dot is what the text is about, and nvda.ini and www.nvaccess.org keep their words. A dot
# followed by a space, as at the end of a sentence, joins nothing.
_DOTTED = re.compile(r"(?<![\w.])([a-z])\.([a-z][a-z0-9]{2,})\b", re.IGNORECASE)


def joined(text):
	for pattern, name in _JOINED:
		text = pattern.sub(name, text or "")
	return _DOTTED.sub(r"\1\2", text)


def textWords(text):
	"""The telling words of a text, as they are compared here. "NVDA" is kept, which it is not elsewhere: in
	"what is the NVDA key" it is what is asked about."""
	return roots(
		stem(word) for word in _WORD.findall(joined(text).lower()) if word not in _COMMON or word == "nvda")


_MEANS = roots(stem(word) for word in _MEANS_WORDS.split())
_ASKING = roots(commands._ASKING)


class Passage:
	"""One small piece of what a source knows. source: one of ORDER. title: what it is about, in a few words.
	text: what it says. origin: what the source is called when the user is told where an answer is from.
	here: it says where the user is, so it belongs to any question about "this" or "here".
	command: it is a command with its keys. developer: it is written for people who write add-ons."""

	__slots__ = (
		"source", "title", "text", "origin", "here", "command", "developer", "lead", "gate", "_named", "_other")

	def __init__(self, source, title, text, origin="", here=False, command=False, developer=False, lead=False,
			named=None, other=None, gate=None):
		self.source = source
		self.title = " ".join(str(title or "").split())
		self.text = " ".join(str(text or "").split())
		self.origin = origin or ORIGINS[source]
		self.here = here
		self.command = command
		self.developer = developer
		# The first piece under a heading: where a thing is said to be what it is.
		self.lead = lead
		# What a question, or the name of the program in front, must say for this passage to be asked; or None.
		self.gate = gate
		self._named = None if named is None else roots(named)
		self._other = None if other is None else roots(other)

	def words(self):
		"""(the words of its title, the words of its text), worked out once."""
		if self._named is None:
			self._named = textWords(self.title)
		if self._other is None:
			self._other = textWords(self.text)
		return self._named, self._other

	def line(self, chars=PASSAGE_CHARS):
		"""The passage as one line that says where it is from."""
		text = self.text
		if self.title and not match.plain(text).startswith(match.plain(self.title)):
			text = f"{self.title.rstrip('.:')}. {text}"
		return f"From {self.origin}: {shorten(text, chars)}"


def windowsPassage(release, build):
	"""Which Windows this is, as a passage of Windows itself, in the words people ask with: its version and build
	number. Found inside NVDA on 2026-11-24: without "number", "which build number is my windows?" was answered with
	an add-on's help that names "build number"."""
	name = f"{release or 'Windows'}, build number {build}" if build else (release or "Windows")
	return Passage(SYSTEM, "The version and build number of Windows on this computer", f"This computer runs {name}.",
		here=False)


def shorten(text, chars):
	"""A text cut to a length at the end of a sentence, where that keeps most of it; else whole. Never cut in the
	middle of a sentence: what the user is told of it must not end in the middle (llm.uncut)."""
	text = " ".join(str(text or "").split())
	if len(text) <= chars:
		return text
	kept = ""
	for sentence in _SENTENCE.split(text):
		if len(kept) + len(sentence) + 1 > chars:
			break
		kept = f"{kept} {sentence}".strip()
	return kept if len(kept) >= chars // 2 else text


def chunks(body, chars=PASSAGE_CHARS):
	"""A long text as pieces of whole sentences, each about chars long."""
	found, piece = [], ""
	for sentence in _SENTENCE.split(" ".join(str(body or "").split())):
		if not sentence:
			continue
		if piece and len(piece) + len(sentence) + 1 > chars:
			found.append(piece)
			piece = ""
		piece = f"{piece} {sentence}".strip()
		while len(piece) > chars * 2:  # one endless sentence
			found.append(piece[:chars * 2])
			piece = piece[chars * 2:].strip()
	if piece:
		# A last piece of a sentence or two says little on its own; it stays with the piece before it.
		if found and len(piece) < chars // 3 and len(found[-1]) + len(piece) < chars * 2:
			found[-1] = f"{found[-1]} {piece}"
		else:
			found.append(piece)
	return found


def _helpText(part):
	"""What is under one heading of a page of help, as sentences."""
	body = re.sub(r"<th\b[^>]*>.*?</th>", " ", part, flags=re.DOTALL | re.IGNORECASE)
	body = re.sub(r"</td>\s*<td\b[^>]*>", ", ", body, flags=re.IGNORECASE)
	body = re.sub(r"</(tr|li|p|dd|dt)>", "; ", body, flags=re.IGNORECASE)
	body = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", body)).split())
	# Tidy what the joining left behind: "text. ;" and "; ;".
	body = re.sub(r"\s+([;,.])", r"\1", body)
	return re.sub(r"([.!?:;,])[;,]+", r"\1", body).strip(" ;,")


# NVDA's own list of what is new, which comes with NVDA as changes.html: how many of the newest versions are
# read, and how a version's heading looks. The whole list goes back to 2006 and is over a megabyte.
NEWS = "changes"
NEWS_VERSIONS = 3
_VERSION = re.compile(r"^\d{4}\.\d+(\.\d+)*$")


def newsSections(page, versions=NEWS_VERSIONS):
	"""NVDA's list of what is new as (title, text) for its newest versions, every title saying which version
	it is about: "New in NVDA 2026.3: New Features". What is written for developers is left out."""
	page = re.sub(r"<(script|style)\b.*?</\1>", " ", page or "", flags=re.DOTALL | re.IGNORECASE)
	parts = re.split(r"<h[1-4][^>]*>(.*?)</h[1-4]>", page, flags=re.DOTALL | re.IGNORECASE)
	found, version, seen = [], "", 0
	for at in range(1, len(parts) - 1, 2):
		title = " ".join(html.unescape(re.sub(r"<[^>]+>", "", parts[at])).split())
		if _VERSION.match(title):
			seen += 1
			if seen > versions:
				break
			# The first one is the newest: said so, because that is how it is asked for.
			version = title if seen > 1 else f"{title}, the latest version"
			heading = f"What is new in NVDA {version}"
		elif not version or re.search(r"developer", title, re.IGNORECASE):
			continue
		else:
			heading = f"New in NVDA {version}: {title}"
		body = _helpText(parts[at + 1])
		if len(body) > 40:
			found.append((heading, body))
	return found


def htmlSections(page):
	"""A web page of help, such as NVDA's user guide, as (title, text) at its headings. A table's heading row
	is left out, because "Name, Desktop key, Laptop key" says nothing and would make every table look as if it
	were about the desktop; each other row becomes a sentence, so that a command stays with its keys."""
	page = re.sub(r"<(script|style)\b.*?</\1>", " ", page or "", flags=re.DOTALL | re.IGNORECASE)
	found = []
	parts = re.split(r"<h[1-4][^>]*>(.*?)</h[1-4]>", page, flags=re.DOTALL | re.IGNORECASE)
	for at in range(1, len(parts) - 1, 2):
		title = " ".join(html.unescape(re.sub(r"<[^>]+>", "", parts[at])).split())
		body = _helpText(parts[at + 1])
		# The page's own title and its table of contents name everything and say nothing.
		if title and len(body) > 40 and at > 1 and not re.search(r"table of contents", title, re.IGNORECASE):
			found.append((title, body))
	return found


def fromSections(sections):
	"""Passages from the sections of the knowledge files and the user guide: (title, body, source name) each."""
	found = []
	for title, body, name in sections:
		source, origin, *gate = NOTES.get(name, (NVDA, "VisionClaw's notes on NVDA"))
		for at, piece in enumerate(chunks(body)):
			found.append(Passage(
				source, title, piece, origin, developer=name in DEVELOPER_NOTES, lead=at == 0, gate=gate[0] if gate else None))
	return found


def fromMemories(entries):
	"""Passages from what the user asked VisionClaw to remember (claw/memories.py), each one whole."""
	found = []
	for entry in entries:
		text = entry.text()
		if entry.body and entry.body.strip() != entry.title.strip():
			text = f"{text} {entry.body}"
		found.append(Passage(MINE, "", text, ORIGINS[MINE], lead=True))
	return found


def gated(passages, question, program=()):
	"""The passages that may be asked about a question: those with no gate, and those whose gate the question
	or the name of the program in front opens."""
	names = " ".join(program) if isinstance(program, (list, tuple)) else str(program or "")
	return [
		passage for passage in passages
		if passage.gate is None or passage.gate.search(question or "") or (names and passage.gate.search(names))]


def fromCommand(scriptName, description, category, line, source=NVDA, origin=""):
	"""A passage for one NVDA command, known by the same words by which commands are found."""
	named, other = commands.entryWords(scriptName, description, category)
	return Passage(source, "", line, origin, command=True, named=named, other=other)


def asked(question, extra=""):
	"""(the telling words of a question, those among them that only ask or only say "with the keyboard").
	extra: the name of what the question's "this" or "it" means, where a model said which thing that is. Where
	the question names something itself, the extra words only break ties; where it names nothing, they are
	what is asked about."""
	question = joined(question)
	said = roots(commands.telling(question))
	light = said & (_MEANS | _ASKING)
	if not said - light:
		# Nothing is left to name: then even "NVDA" and "key" tell, as in "what is the NVDA key".
		every = roots(stem(word) for word in _WORD.findall(commands._withoutTimes(question).lower()) if word not in _EMPTY)
		if every - light:
			said, light = every, every & light
	more = textWords(extra) - said if extra else set()
	if more:
		if said - light:
			light = light | more
		said = said | more
	return said, light


def isHere(question):
	"""Whether a question is about where the user is: this program, this window, the focused control."""
	return bool(_HERE.search(question or ""))


def isDeveloper(question):
	return bool(_DEVELOPER.search(question or ""))


def isWhatIs(question):
	"""Whether a question asks what something is. An explanation answers it, not a command."""
	return bool(_WHAT_IS.search(question or "")) and not _ASKS_KEY.search(question or "") and not keysIn(question)


def _key(text):
	text = re.sub(r"\s*\+\s*", "+", text.lower())
	text = text.replace("ctrl+", "control+").replace("win+", "windows+").replace("insert+", "nvda+")
	return text.replace("super+", "windows+").replace("linda+", "nvda+") if host.LINUX else text


def keysIn(question):
	"""The keys a question writes out, like NVDA+T, as NVDA and Windows write them."""
	return [_key(hit.group(0)) for hit in _KEY.finditer(question or "")]


def hasKey(text, key):
	"""Whether a text names a key: "nvda+t" is in "Keys: NVDA+t." and not in "NVDA+tab"."""
	return bool(re.search(rf"(?<![a-z0-9+]){re.escape(key)}(?![a-z0-9+])", _key(text).replace("caps lock+", "nvda+")))


def _ranked(question, passages, limit, cover, share, inOrder=False, extra=""):
	"""The passages a question is about, best first, and not all of one kind where there are others: the best
	from NVDA does not push out the best from Windows, and three commands do not push out the explanation."""
	said, light = asked(question, extra)
	naming = said - light
	found = [passages[index] for index in ranking.rank(
		said, [passage.words() for passage in passages], WIDE, share=share, light=light, cover=cover,
		lightWeight=LIGHT)]
	# Among those, a heading that is exactly what was asked about comes first: "Browse Mode" for browse mode.
	# inOrder: and of two such headings the one that comes first in the guide, where a thing is introduced
	# before its settings are listed.
	place = {id(passage): at for at, passage in enumerate(passages)}
	found.sort(key=lambda passage: (passage.words()[0] != naming, place[id(passage)] if inOrder else 0))
	# Within one source, a heading that names more of the question's own words, those that only ask included,
	# comes first: of the sections that all say "UI Automation", "How NVDA uses UI Automation" answers "how does
	# NVDA use UI Automation". Each source keeps its places, so this never puts one source before another.
	every = textWords(question)
	if len(every) > 1:
		for origin in {passage.origin for passage in found}:
			at = [index for index, passage in enumerate(found) if passage.origin == origin]
			mine = sorted((found[index] for index in at), key=lambda passage: (
				passage.words()[0] != naming, -len(every & passage.words()[0])))
			for index, passage in zip(at, mine):
				found[index] = passage
	chosen = []
	# First the best of each source, then the best under each heading, then whatever is left.
	for kindOf in (lambda p: (p.origin, p.command), lambda p: (p.origin, p.command, p.title)):
		kinds = {kindOf(passage) for passage in chosen}
		for passage in found:
			if passage not in chosen and kindOf(passage) not in kinds:
				kinds.add(kindOf(passage))
				chosen.append(passage)
	chosen += [passage for passage in found if passage not in chosen]
	# A passage that says nearly the same as one chosen before it gives way to the next that says something else
	# (claw/mmr.py): of the few passages a model is given, none repeats another while something else was found.
	chosen = [chosen[place] for place in mmr.spread([passage.text for passage in chosen], limit)]
	return [passage for passage in found if passage in chosen]


def about(question, passages, limit=MAX_FOUND, cover=COVER, share=SHARE, extra="", program=()):
	"""The passages that are about a question, best first; among equals, in the order the sources are asked.
	A key that is written out finds what that key does. A question that asks what something is gets
	explanations before commands. Passages that say where the user is are added when the question is about
	"this" or "here", and are all there is when nothing else is found for such a question."""
	# Among equals: in the order the sources are asked, and a command with a key before one without.
	passages = sorted(gated(passages, question, program), key=lambda passage: (
		RANK.index(passage.source), passage.command and "no key assigned" in passage.text))
	if not isDeveloper(question):
		passages = [passage for passage in passages if not passage.developer]
	# A question that only points, "what does this do", is about where the user is, like one that says "here".
	own, ownLight = asked(_HERE.sub(" ", question))
	pointing = isHere(question) or (pointsAt(question) and not own - ownLight)
	here = [passage for passage in passages if passage.here] if pointing else []
	keys = keysIn(question)
	if here and not keys:
		# "What does this program do" names nothing but the program: then where the user is, is the answer.
		said, light = asked(_HERE.sub(" ", question), extra)
		if not said - light:
			return here
	found = []
	for key in keys:
		# A key of Windows is looked for in what is known about Windows first, any other in NVDA's commands.
		first = SYSTEM if key.startswith("windows+") else NVDA
		found += sorted(
			(passage for passage in passages if hasKey(passage.text, key) and passage not in found),
			key=lambda passage: (passage.source != first, not passage.command))
	found = found[:limit]
	if not found and isWhatIs(question):
		# What a thing is, is said where the section about it begins; then anywhere in an explanation; a
		# command last.
		said, light = asked(question, extra)
		found = _ranked(question, [
			passage for passage in passages if passage.lead and said - light <= passage.words()[0]], limit, cover, share,
			inOrder=True, extra=extra)
		# A heading that says "What ... is" is where a thing is explained, before others that only name it.
		found.sort(key=lambda passage: not re.match(r"what\b", passage.title, re.IGNORECASE))
		found = found or _ranked(
			question, [passage for passage in passages if not passage.command], limit, cover, share, extra=extra)
	if not found:
		found = _ranked(question, passages, limit, cover, share, extra=extra)
	return found + [passage for passage in here if passage not in found]


def resultText(found, budget=BUDGET):
	"""What was found, one passage to a line, each saying where it is from, within what a model is shown."""
	if not found:
		return ""
	each = max(200, budget // len(found) - 12)
	lines = []
	for passage in found:
		line = passage.line(each)
		if line not in lines:
			lines.append(line)
	return "\n".join(lines)


def saidWords(question, limit=4):
	"""What a question names, in the user's own words, for saying what was not found."""
	said, light = asked(question)
	found = []
	for word in _WORD.findall(commands._withoutTimes(question).lower()):
		if root(stem(word)) in said - light and word not in found:
			found.append(word)
	return found[:limit]


def nothingText(question, program="", window="", notes=None, library=False, memories=False, guides=None):
	"""The honest answer when none of the sources says anything about what was asked. notes: whether VisionClaw
	has notes on the program, where that is known; without them it says how to get some. guides: whether the
	developer guides are on this computer, where that is known; a question about writing for NVDA that found
	nothing without them says how to get them."""
	named = saidWords(question)
	what = " or ".join(named) if named else "that"
	where = "NVDA's commands and user guide"
	where += f", the program {program}" if program else ", the program in front"
	where += f", its window {window}" if window else ", its window"
	where += ", VisionClaw's notes on the program" if notes else ""
	where += ", what VisionClaw knows about Windows"
	where += ", the documents in your library" if library else ""
	where += ", what you asked VisionClaw to remember" if memories else ""
	head, _comma, last = where.rpartition(", ")
	text = f"{NOTHING} {what}. Asked were: {head}, and {last}."
	if guides is False and isDeveloper(question):
		return text + (
			" The NVDA developer guides are not on this computer. Ask VisionClaw to get the latest NVDA developer "
			"guides, and it downloads them after asking you.")
	if notes is False:
		text += (
			" VisionClaw has no notes on this program yet. Ask it to learn about this program, and it reads up on "
			"it on the internet after asking you.")
	return text


def isNothing(result):
	return str(result or "").startswith(NOTHING)


# How the lines begin that say where the user is.
_HERE_LINES = ("From the program ", f"From {ORIGINS[APP]}:", f"From {ORIGINS[WINDOW]}:")


def numbered(result):
	"""A result with its pieces numbered, when it has several that say where they are from, so that a model
	takes each as a thing of its own. Any other text is left as it is."""
	lines = [line.strip() for line in str(result or "").splitlines() if line.strip()]
	if len(lines) < 2 or not all(line.startswith("From ") for line in lines):
		return result
	return "\n".join(f"{number}. {line}" for number, line in enumerate(lines, 1))


# What a question says when it points at something instead of naming it.
_POINTS = re.compile(r"\b(this|that|it|its|here|these|those)\b", re.IGNORECASE)
_REFERENT_SYSTEM = (
	"A blind person using a screen reader asked a question that points at something with a word like this, it "
	"or here, without naming it. You are told where they are. Choose what the question is about."
)


# What a question says it means, when it says "this program" or "this button" and not only "this".
_SAYS_PROGRAM = re.compile(r"\bth(is|at|e current) (program|app|application|game|utility|tool|software)\b", re.IGNORECASE)
_SAYS_WINDOW = re.compile(r"\bth(is|at|e current) (window|dialog|screen|page|site|website|tab)\b", re.IGNORECASE)
_SAYS_CONTROL = re.compile(
	r"\bth(is|at|e current|e focused) (control|button|field|box|check ?box|list|item|menu|slider|link|option|thing|one)\b"
	r"|\bfocused\b", re.IGNORECASE)
PROGRAM_MEANT, WINDOW_MEANT, CONTROL_MEANT = "the program", "the window", "the control that has the focus"


def saysWhich(question):
	"""What a question says it is about, where it says so itself: PROGRAM_MEANT, WINDOW_MEANT, CONTROL_MEANT,
	or "" when it only points. What the user's own words decide is not asked of a model."""
	for pattern, meant in ((_SAYS_PROGRAM, PROGRAM_MEANT), (_SAYS_WINDOW, WINDOW_MEANT), (_SAYS_CONTROL, CONTROL_MEANT)):
		if pattern.search(question or ""):
			return meant
	return ""


def pointsAt(question):
	"""Whether a question points at something without naming it: "what does this do", "how do I close it"."""
	return bool(_POINTS.search(question or ""))


def referent(llm, role, question, choices):
	"""Which of the things where the user is a question means by "this" or "it". choices: (what it is, its
	name) each, such as ("the program", "notepad"). A model chooses by number; plain code offers the things.
	Returns the index, or None when the model cannot be asked."""
	choices = [choice for choice in choices if choice[1]]
	if len(choices) < 2:
		return 0 if choices else None
	numbered = "\n".join(f"{number}. {what}: {clip(name, 120)}" for number, (what, name) in enumerate(choices, 1))
	schema = {
		"type": "object",
		"properties": {"about": {"type": "integer", "enum": list(range(1, len(choices) + 1))}},
		"required": ["about"],
	}
	try:
		chosen = int(llm.json(
			role, _REFERENT_SYSTEM, f"The question: \"{uncut(question)}\"\nWhere they are:\n{numbered}\n"
			"Which one is the question about? Give its number.", schema, maxTokens=20).get("about") or 0)
	except Exception as e:
		# Knowing what "this" means is a help, not a need: only stopping the request is passed on. Without a
		# model's answer the question is looked up by its own words.
		if type(e).__name__ == "Cancelled":
			raise
		return None
	return chosen - 1 if 1 <= chosen <= len(choices) else None


def pickable(result):
	"""The lines of a result that a model may choose among for the answer, or reject: none when the result says
	where the user is, which is said whole, or that nothing was found."""
	lines = [line.strip() for line in str(result or "").splitlines() if line.strip()]
	if not lines or isNothing(result) or lines[0].startswith(_HERE_LINES):
		return []
	return [line for line in lines if not line.startswith(_HERE_LINES)][:4]


def quoted(result, pick=""):
	"""The answer when a model is not to put anything in its own words: the best line of a result, and with it
	the best that Windows says when the best is from somewhere else, because a question like "how do I copy
	text" has an answer in NVDA and a more usual one in Windows. pick: the line a capable model chose as the
	one that answers the question; then that line is the answer."""
	lines = [line.strip() for line in str(result or "").splitlines() if line.strip()]
	if not lines:
		return ""
	if pick and pick in lines:
		return pick
	if lines[0].startswith(_HERE_LINES):
		# Where the user is: the program, the window and the control with the focus belong together.
		return " ".join(line for line in lines[:4] if line.startswith(_HERE_LINES))
	windows = (f"From {ORIGINS[SYSTEM]}:", f"From {SONA}:")
	second = next((line for line in lines[1:] if line.startswith(windows)), "")
	return lines[0] if lines[0].startswith(windows) or not second else f"{lines[0]} {second}"
