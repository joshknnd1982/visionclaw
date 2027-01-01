# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - doing things from the VisionClaw chat, as plain logic (Phase 6 of docs/PLAN-chatbot.md). Which way a
# message of the chat goes: the attached files, a table or a sum, and the internet first, as the earlier phases read them
# (route); then whether it is talk, something to do, or a question about the computer, which only finds something out
# (act). Something to do and a question about the computer are handed to VisionClaw's own orchestrator as a request, as
# the Ask window hands it over: no second planner and no second tool loop, so that every question, check, read-back and
# undo of a request stays. A question never changes anything: a request made of a question only finds things out
# (task.onlyLooks, which tools.Registry.call holds every tool that changes something to).
#
# Plain code decides wherever it can (the plan, Phase 6, 1): a job the planner is sure of (planner.decided), an
# instruction whose words point at a job (planner.hint), how- and why-questions about the computer, writing and talk.
# Only where something points at doing and plain code is not sure is the model asked, in one small form with three
# answers (FORM_SYSTEM: answer, do, unsure); and where it is not sure either, the user is asked UNSURE_QUESTION.
#
# Only the user's own message is read here: never a line of an attached file, a web page or a model's answer, so nothing
# written in a file can start an action. Whether VisionClaw goes to the window that was in front when the chat opened is
# plain code's too (needsWindow): where the words point at it ("this window", "here") or the job works or reads the window
# in front. No NVDA imports.

import re

from . import chataccess, chatcompare, chatdata, chatdocs, chatedit, chatfolder, chatform, chatfront, chatkinds, chatphotos, chatpics, chatproof, chatsave, chatscan, chatsend, chatsound, chatstudy, chattables, chattranslate, computer, guide, planner, cmdline, goose, intent, takeapart, talk, toolpacks, websearch, uninstall
from .documents.model import HEADING

# Which way a message goes. CALC, PICTURE, FILE and SEARCH are the earlier phases' (claw/chatdata.py, chatpics.py,
# chatdocs.py, websearch.py); DO and LOOK are handed to the orchestrator; FORM asks the model in one small form; TALK is
# answered by the chat's own model. SAVE saves the last answer as a new file and OPENED opens the file just saved (Phase
# 7a, claw/chatsave.py): plain code's alone, no model. EDIT changes an attached document, or one the message names, and
# EDIT_UNCLEAR says what such a request lacks (Phase 7b, claw/chatedit.py). FOLDER is many files at once: a folder's or
# the attached files' summaries, which of them mention something, or a question answered from all of them (Group 8a,
# idea 1, claw/chatfolder.py). COMPARE is two documents compared (Group 8a, idea 2, claw/chatcompare.py). ACCESS is a
# document's accessibility checked, or fixed in a copy (Group 8a, idea 3, claw/chataccess.py). SCAN is a scanned PDF, a PDF
# or a picture of a page made into an accessible document (Group 8a, idea 4, claw/chatscan.py). FILL is a form filled in as a
# new copy (Group 8a, idea 5, claw/chatform.py). TABLES is the tables of a picture, a PDF or a document put into a
# spreadsheet (Group 8a, idea 6, claw/chattables.py). PROOF is an attached document proofread: its suggestions listed, or
# gone through one at a time, each accepted or skipped (Group 8a, idea 7, claw/chatproof.py).
CALC, PICTURE, FILE, SEARCH, DO, LOOK, FORM, TALK, SAVE, OPENED, EDIT, EDIT_UNCLEAR, FOLDER, COMPARE, ACCESS, SCAN, FILL, TABLES = (
	"calc", "picture", "file", "search", "do", "look", "form", "talk", "save", "open saved", "edit", "edit unclear", "folder",
	"compare", "access", "scan", "fill", "tables")
PROOF = "proof"
# FRONT attaches the web page or document that was in front when the chat was opened, read through NVDA, and answers what
# more the message asks of it (Group 8b, idea 8, claw/chatfront.py); its detail is a chatfront.Wish, or the sentence that
# refuses a change of such a page, which has no file (chatfront.refusal).
FRONT = "front"
# A recording transcribed, its transcript saved, or a question about "the transcript" (Group 8b, idea 9,
# claw/chatsound.py); its detail is a chatsound.Wish.
SOUND = "sound"
# A book, an e-mail or a zip (Group 8b, idea 10, claw/chatkinds.py): where the reader was in a book and reading on, the places
# kept, the next chapter, who wrote it; an e-mail's sender, date, subject and attachments; what is in a zip. Its detail is a
# chatkinds.Wish; everything it says is plain code's.
KINDS = "kinds"
# A document translated into a new file (Group 8b, idea 11).
TRANSLATE = "translate"
# Study mode (Group 8b, idea 12, claw/chatstudy.py): questions or flash cards made from a document, one at a time, each answer
# checked against its own words; while a question waits, the user's answer and the study's own words. Its detail is a
# chatstudy.Wish.
STUDY = "study"
# A folder of photos (Group 8b, idea 13, claw/chatphotos.py): the photos of a folder or the attached pictures described, a
# photo found by what it shows, the captions saved. Its detail is a chatphotos.Wish.
PHOTOS = "photos"
# The chat's answer sent to a program (Group 8b, idea 14, claw/chatsend.py): typed into the program that was in front when
# the chat was opened, by VisionClaw's own type_text. Its detail is a chatsend.Wish.
SEND = "send"
# What can be asked about an attached file, and the sentence after attaching turned off or on (Group 8b, idea 16).
HINT = "hint"
# The last answer looked up again in what it was taken from (Group 8b, idea 17, claw/chatsure.py): "are you sure?".
SURE = "sure"
# The whole chat saved as a document (Group 8b, idea 18, claw/chatexport.py). Its detail is a chatsave.Save.
EXPORT = "export"
HANDED = (DO, LOOK)


class Way:
	"""Which way a message goes. kind: one of the kinds above. detail: what the earlier phases read of it (their wish),
	or None. recipe: the job plain code reads the words as, or "". window: whether VisionClaw first goes to the window that
	was in front when the chat opened. question: whether the message asks something rather than says what to do. why:
	how plain code decided, in a few words (for the tests and the evaluation script; never said to the user)."""

	__slots__ = ("kind", "detail", "recipe", "window", "question", "why", "sure")

	def __init__(self, kind, detail=None, recipe="", window=False, question=False, why="", sure=False):
		self.kind = kind
		# Whether plain code is sure of the job: the planner is (planner.decided), or the words are an instruction that
		# points to one job. Then the internet and the attached files do not take the message.
		self.sure = bool(sure)
		self.detail = detail
		self.recipe = recipe or ""
		self.window = bool(window)
		self.question = bool(question)
		self.why = why

	def __repr__(self):
		return f"Way({self.kind!r}, recipe={self.recipe!r}, window={self.window}, why={self.why!r})"


# --- What kind of message it is ---

_POLITE = r"(?:(?:please|ok(?:ay)?|now|so|and|well|hey|hi|hello|um|uh)[,\s]+)*"
# A request said politely as a question is a request: "can you open Notepad?", "would you turn the volume down?".
_POLITE_REQUEST = re.compile(
	rf"^\W*{_POLITE}(?:(?:can|could|would|will)\s+you|would\s+you\s+mind|could\s+i\s+get\s+you\s+to|"
	r"i'?d\s+like\s+you\s+to|i\s+want\s+you\s+to|i\s+need\s+you\s+to)\b", re.IGNORECASE)
# But "can you tell me whether ...", "could you say if ..." asks something.
_POLITE_ASKS = re.compile(
	rf"^\W*{_POLITE}(?:can|could|would|will)\s+you\s+(?:please\s+)?(?:tell|say|explain\s+to)\s+me\s+(?:if|whether|why|how|what|which|who|when|where)\b",
	re.IGNORECASE)
# A question, by its first words.
_ASKS = re.compile(
	rf"^\W*{_POLITE}(?:what|what's|whats|which|who|who's|whose|whom|when|where|where's|why|how(?!\s+about\b)|"
	r"(?:is|are|was|were|am|do|does|did|has|have|had|should|shall|may|might|must|isn'?t|aren'?t|doesn'?t|don'?t|didn'?t|"
	r"wasn'?t|weren'?t|hasn'?t|haven'?t|won'?t|can'?t|couldn'?t|shouldn'?t)\s+(?:i|you|it|this|that|these|those|there|the|"
	r"my|we|they|he|she|any|a|an|nvda|windows|visionclaw|anything|something|everything)|can\s+i|could\s+i|will\s+(?:it|the|my|this))\b",
	re.IGNORECASE)
# A question said as a wish to know: "I want to know which synthesizer I'm using", "I wonder whether my braille display is
# connected". It asks, and only looks; answered from what a model knows, it would be made up (found on 2026-12-16 with
# tests/eval/chat-do-form.json and the real Qwen4 35B A3B, which took the first for talk).
_WANTS_TO_KNOW = re.compile(
	rf"^\W*{_POLITE}(?:i(?:\s+(?:want|need|would\s+like)|'d\s+like|’d\s+like|\s+wanna)\s+to\s+(?:know|find\s+out|check)|"
	r"i(?:'m|’m|\s+am)?\s+wonder(?:ing)?|i'?d\s+love\s+to\s+know)\b", re.IGNORECASE)

# Writing, a story, a game or talk: never something to do on the computer, whatever it names ("write a story where I turn
# up the volume").
_WRITING = re.compile(
	r"\b(?:story|stories|poem|poems|haiku|limerick|essay|song|lyrics|joke|jokes|riddle|role[- ]?play|pretend|imagine|"
	r"fairy\s+tale|novel|fiction|let'?s\s+(?:play|talk|chat)|game\s+where|a\s+letter\s+to|write\s+(?:me\s+)?a\s+letter|"
	r"help\s+me\s+write)\b", re.IGNORECASE)
# A text the chat is asked to write: "write a short packing list", "draft an email to my landlord", "write me a recipe". Not where
# the words say a place on the computer to put it, and not what VisionClaw makes itself (an add-on, a script, a skill). Found on
# 2026-12-21 in the dry run of the walk through the chat: "Write a short packing list for a weekend at the coast, with a
# heading." was typed into Notepad, the window in front before the chat.
_WRITE_A_TEXT = re.compile(
	r"^\W*(?:(?:please|ok(?:ay)?|now|so|and|hey|hi|hello)[,\s]+)*(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?|please\s+)?"
	r"(?:write|draft|compose)\s+(?:out\s+|down\s+|up\s+)?(?:(?:for\s+)?(?:me|us)\s+)?(?:a|an|some|another|one|two|three|four|five|\d+)\s+"
	r"(?!(?:[\w-]+\s+){0,3}(?:add-?on|addon|script|skill|macro|chain|hot\s*key|shortcut|text\s+file|file|folder)s?\b)", re.IGNORECASE)
_WRITE_WHERE = re.compile(
	r"\b(?:in|into|to|on)\s+(?:notepad|word|writer|wordpad|excel|outlook|google\s+docs|the\s+(?:document|window|field|box|edit\s+\w+|"
	r"program|message|browser|page|cell|form|editor|clipboard|screen|desktop)|(?:this|that|my)\s+(?:document|window|field|box|program|"
	r"page|cell|form|editor|desktop|clipboard|message)|here|there)\b", re.IGNORECASE)
# What may be done in the user's own words to start writing on the computer: then it is no writing for the chat.
_TYPED = re.compile(r"^\W*(?:please\s+)?(?:type|paste|enter|fill\s+in|put)\b", re.IGNORECASE)

# Things of the computer, NVDA and VisionClaw, for a question or a statement that is about them. Kept narrow: a word that
# is everyday too ("voice", "speech", "window", "braille") counts only with what makes it the computer's.
_COMPUTER = re.compile(
	r"\b(?:nvda|screen\s*reader|visionclaw|jaws|narrator|windows(?:\s+\d+)?|computer|pc|laptop|desktop|taskbar|"
	r"start\s+menu|system\s+tray|notification\s+area|quick\s+settings|recycle\s+bin|clipboard|file\s+explorer|"
	r"files?|folders?|drives?|downloads?|documents?\s+folder|program|programs|app|apps|application|applications|"
	r"(?:this|that|the|a|my)\s+(?:window|dialog|dialogue|button|field|edit\s+box|check\s*box|combo\s*box|tab|"
	r"control|screen|keyboard)|(?:this|that|the\s+current)\s+(?:list|link|page|document|site|website|game|menu)|windows\s+of|"
	r"(?:nvda|start|context|file|edit|view|tools|help|system)\s+menu|menu\s+bar|"
	r"(?:the|my)\s+sound|sound\s+(?:up|down|off|on|louder|quieter)|"
	r"(?:which|what)\s+(?:window|program|app|application|page|tab|field|control)\b|where\s+am\s+i|"
	r"my\s+speech|the\s+speech\s+(?:is|was|keeps|sounds|goes|says)|speech\s+is\s+too|"
	r"browser|chrome|firefox|edge|word|excel|outlook|notepad|powerpoint|libreoffice|teams|zoom|"
	r"keys?|keyboard|shortcuts?|keystrokes?|hot\s*keys?|insert\s+key|caps\s*lock|control\+|ctrl\+|alt\+|shift\+|"
	r"nvda\s*(?:\+|plus)|focus(?:ed)?|cursor|caret|browse\s+mode|focus\s+mode|object\s+navigation|"
	r"braille\s+(?:display|table|input|output|cursor|settings?)|synthesi[sz]ers?|speech\s+(?:rate|settings?|viewer|"
	r"dictionary|mode|volume)|(?:nvda'?s|the\s+screen\s+reader'?s)\s+(?:voice|speech)|typing\s+echo|punctuation|"
	r"screen\s+curtain|dark\s+mode|light\s+mode|high\s+contrast|night\s+light|volume|speakers?|headphones|sound\s+card|microphone|wi-?fi|bluetooth|printers?|battery|"
	r"settings?|add-?ons?|updates?|install(?:ed|ing)?|uninstall\w*|log|logging|powershell|command\s+prompt|"
	r"mouse|touch\s*pad|track\s*pad|monitor|display\s+settings|resolution|e-?mail\s+program|"
	r"you\s+(?:change|changed|do|did|just\s+do|learn|learned|remember)|what\s+can\s+you\s+do|your\s+(?:version|model|models|settings?))\b",
	re.IGNORECASE)
# Words that can hardly mean anything but the computer, also beside an attached file that has them.
_ONLY_COMPUTER = re.compile(
	r"\b(?:nvda|screen\s*reader|visionclaw|jaws|narrator|windows|my\s+(?:computer|pc|laptop|desktop|screen|keyboard|speech|clipboard)|"
	r"taskbar|start\s+menu|system\s+tray|notification\s+area|recycle\s+bin|clipboard|file\s+explorer|browse\s+mode|focus\s+mode|"
	r"screen\s+curtain|object\s+navigation|powershell|where\s+am\s+i|control\+|ctrl\+|alt\+|shift\+)", re.IGNORECASE)
# A question that asks the chat itself for an opinion or a taste is talk, whatever it names.
_OPINION = re.compile(
	r"\b(?:what\s+do\s+you\s+think|do\s+you\s+(?:like|prefer|love|enjoy)|your\s+(?:opinion|favou?rite|view)|"
	r"which\s+(?:do\s+you|would\s+you)|would\s+you\s+rather)\b", re.IGNORECASE)
# A statement of what the user wants to do: plain code cannot tell whether it is talk or something to do.
_WANTING = re.compile(
	rf"^\W*{_POLITE}i(?:\s+want|\s+need|\s+would\s+like|'d\s+like|’d\s+like|\s+wanna|\s+wish)\s+to\s+\w", re.IGNORECASE)
# Leading words that say how or where something is to be done, before what is to be done.
_LEADING = re.compile(r"^\W*(?:please\s+)?(?:with|using|in|on|inside|from|via|through)\s+[^,.?!]{1,40},\s*", re.IGNORECASE)
# Words that point at a file or a document, left out where the message points at an attached one (route).
_FILE_WORDS = re.compile(
	r"\b(?:(?:the|this|that|my|your|these|those|the\s+attached|this\s+attached|my\s+attached)\s+)?"
	r"(?:files?|documents?|docs?|pdfs?|attachments?)\b", re.IGNORECASE)
# The jobs that answer a question in general words: a question that hints only these is no question about the computer
# by that alone.
_GENERAL = (planner.OTHER, "nvda_question", "explain_keys")

# Words that point at where the user was: the window, program, page or control that was in front when the chat opened.
_HERE = re.compile(
	r"\b(?:this|the\s+current|the\s+open|that|the\s+front)\s+(?:window|program|app|application|dialog|dialogue|document|"
	r"doc|page|tab|field|edit\s+box|box|list|menu|control|button|link|game|site|website|screen|text|item|file|email|"
	r"message|spreadsheet|sheet|cell|slide)\b|\bhere\b|\bin\s+front\b|\bi'?m\s+(?:on|in|at)\b|\bwhere\s+i\s+am\b|"
	r"\bthe\s+(?:focused|current|selected)\s+(?:control|item|object|window|text|field|button)\b|\bthe\s+window\s+in\s+front\b",
	re.IGNORECASE)
# Jobs that read or work where the user is, besides those whose tools work the window in front (guide.OFF_LIMITS).
_WINDOW_JOBS = frozenset((
	"about_focus", "where_am_i", "describe", "read_text", "explore_page", "web_page", "page_navigate", "page_outline",
	"form_trouble", "check_access", "fix_access", "program_access", "fix_program", "learn_layout", "object_facts",
	"set_control", "go_to_control", "work_through", "work_out", "look_picture", "name_button", "make_hotkey", "add_fix",
	"program_settings", "go_to", "scroll", "click", "fill_field", "type_text", "press_keys", "drag", "gesture",
	"timed_click", "touch", "pressure", "turn_view", "work_control", "pick_date", "pick_option", "pick_seat", "fill_blank",
	"step_through", "human_check", "format_document", "check_layout", "mouse_way", "learn_app", "app_notes", "note_page"))
# Jobs that name what they work on in the user's words and need no window in front for it: a program to open or switch
# to by its name, a window by its name, NVDA's settings, the computer's own things, PowerShell.
_NO_WINDOW_JOBS = frozenset((
	"open_thing", "open_website", "change_setting", "system_volume", "power", "windows_part", "read_place", "empty_bin",
	"disk_space", "disk_clean", "recycle_bin", "file_task", "files", "version_info", "undo_change", "list_changes", "remember", "forget_memory",
	"memories", "scratchpad", "ask_scratchpad", "switch_driver", "nvda_info", "computer_info", "do_command",
	"command_line", "command_help", "just_talk") + goose.JOBS)


def _clean(text):
	return " ".join(str(text or "").split())


def isQuestion(message):
	"""Whether a message asks something rather than says what to do, by plain code: it begins as a question, or ends with
	a question mark, and is no request said politely ("can you open Notepad?" is a request; "can you tell me whether the
	volume is muted?" asks)."""
	words = _clean(message)
	if not words:
		return False
	if planner.asksKey(words):
		return True  # "does Alt+F4 shut down the computer", also without its question mark
	if _POLITE_ASKS.match(words):
		return True
	if _POLITE_REQUEST.match(words):
		return False
	return bool(_ASKS.match(words) or _WANTS_TO_KNOW.match(words) or words.rstrip().endswith("?"))


def aboutComputer(message, hint=planner.OTHER, registry=None):
	"""Whether a message is about the computer, NVDA or VisionClaw: it names one of their things (_COMPUTER). The words alone
	decide: a job the planner's words point to does not, since a question for an opinion that names braille books pointed
	to NVDA's own facts (found on 2026-12-16 with tests/eval/chat-do.json)."""
	words = _clean(message)
	# On Linux "what does Super+D do" names a key of the desktop, without one of those words.
	return bool(_COMPUTER.search(words)) or planner.asksDeskKey(words)


def needsWindow(message, recipe, registry=None):
	"""Whether VisionClaw first goes to the window that was in front when the chat opened: the words point at it, or the job
	works or reads the window in front. A job that names its own target in the user's words (open a program by its name,
	switch to a window by its name, an NVDA setting) needs none."""
	words = _clean(message)
	if _HERE.search(words):
		return True
	if not recipe or recipe in _NO_WINDOW_JOBS:
		return False
	if recipe in _WINDOW_JOBS:
		return True
	tools = planner.RECIPES.get(recipe, (None, None, ()))[2] or ()
	return any(tool in guide.OFF_LIMITS for tool in tools)


def _available(recipe, registry):
	if not recipe or recipe == planner.OTHER or registry is None:
		return False
	try:
		return recipe in planner.available(registry)
	except Exception:
		return False


def _looks(recipe, registry):
	try:
		return bool(recipe) and planner.onlyLooks(recipe, registry)
	except Exception:
		return False


def act(message, registry, files=()):
	"""Whether a message is talk (TALK), something to do (DO), a question about the computer that only finds something out
	(LOOK), or a message the model is asked about in one small form (FORM), by plain code. registry: the orchestrator's
	tools; None leaves every message talk, as before Phase 6."""
	words = _clean(message)
	if not words or registry is None:
		return Way(TALK, why="empty" if not words else "no tools")
	question = isQuestion(words)
	# A program to be written is Goose's work, also here (the owner, 2026-12-22: "smart enough to know that I want to code"); its
	# question comes first. Without Goose the chat's own model writes it out as text.
	if goose.unnamed(words) is not None and _available(goose.TASK, registry):
		return Way(DO, recipe=goose.TASK, why="a program to be written", sure=True)
	# What is asked of a program of the user's own, however they call it ("run my walking program", and "try it" right after it was written: claw/finder.py), is the same here as in the Ask window.
	own = goose.wish(words)
	if own is not None and _available(own["job"], registry):
		return Way(LOOK if own["job"] in goose.LOOKING else DO, recipe=own["job"], question=question, why="a program of the user's own", sure=True)
	# A command, or work on the command line, is done at once ("just do it. then give user the results", the owner the same day).
	if cmdline.jobOf(words) == cmdline.DO and _available(cmdline.DO, registry) and planner.hint(words) == cmdline.DO:
		return Way(DO, recipe=cmdline.DO, why="work on the command line", sure=True)
	# A tool to be installed, updated or removed, or whether one is here, by its name (claw/anytool.py): asked about before anything is changed.
	tools = toolpacks.wish(words)
	if tools is not None and _available(tools["job"], registry) and planner.hint(words) == tools["job"]:
		return Way(LOOK if tools["job"] == toolpacks.TOOLS_INFO else DO, recipe=tools["job"], question=question, why="a command-line tool", sure=True)
	# An NVDA add-on from the Add-on Store or a GitHub releases page (claw/addonget.py): asked about before anything is downloaded.
	from . import addonget
	wanted = addonget.wish(words)
	if wanted is not None and _available(addonget.JOB, registry) and planner.hint(words) == addonget.JOB:
		return Way(LOOK if wanted["from"] == addonget.SEARCH else DO, recipe=addonget.JOB, question=question, why="an NVDA add-on", sure=True)
	# How something is done on the command line is talk: the chat's own model answers, and nothing is run.
	if cmdline.jobOf(words) == cmdline.HELP:
		return Way(TALK, question=True, why="a question about a command")
	if _WRITING.search(words) and not _TYPED.match(words) or _WRITE_A_TEXT.match(words) and not _WRITE_WHERE.search(words):
		return Way(TALK, question=question, why="writing")
	if _OPINION.search(words):
		return Way(TALK, question=question, why="an opinion")
	if talk.wish(words):
		return Way(TALK, question=question, why="plain talk")
	if uninstall.maybe(words) and _available(toolpacks.REMOVE_TOOL, registry):
		return Way(FORM, recipe=toolpacks.REMOVE_TOOL, why="may want something gone that VisionClaw installed")
	if takeapart.maybe(words) and not planner.asksHowOrWhy(words):
		return Way(FORM, recipe=takeapart.JOB, window=not takeapart.fileIn(words), why="may ask to take a program apart")
	try:
		sure = planner.decided(words, registry)
	except Exception:
		sure = None
	try:
		hint = planner.hint(words)
	except Exception:
		hint = planner.OTHER
	if planner.asksHowOrWhy(words):
		if aboutComputer(words, hint, registry):
			recipe = sure or hint
			return Way(LOOK, recipe=recipe, window=needsWindow(words, recipe, registry), question=True, why="how or why, the computer")
		return Way(TALK, question=True, why="how or why, not the computer")
	# "With PowerShell, turn on dark mode", "in this program, press Control+S": what is done is read after the leading
	# words that say how or where.
	rest = _LEADING.sub("", words)
	instruction = bool(computer.STARTS_ACT.match(rest) or _POLITE_REQUEST.match(rest))
	computerish = aboutComputer(words, hint, registry) or bool(_HERE.search(words))
	if sure and not question and not instruction:
		# A statement that plain code reads as a job ("the recycle bin is full", "I love the new album I bought"): the
		# user did not ask for it to be done. Where it names the computer the model is asked; else it is talk.
		if computerish:
			return Way(FORM, recipe=sure, window=needsWindow(words, sure, registry), why="a statement, a sure job")
		return Way(TALK, why="a statement that names nothing of the computer")
	if sure:
		if _looks(sure, registry) or question:
			return Way(LOOK, recipe=sure, window=needsWindow(words, sure, registry), question=question,
				why="a sure job that only looks" if not question else "a question, a sure job", sure=True)
		return Way(DO, recipe=sure, window=needsWindow(words, sure, registry), why="a sure job", sure=True)
	if question:
		if aboutComputer(words, hint, registry):
			recipe = hint if _available(hint, registry) else ""
			return Way(LOOK, recipe=recipe, window=needsWindow(words, recipe, registry), question=True, why="a question about the computer")
		return Way(TALK, question=True, why="a question, not the computer")
	pointed = hint not in _GENERAL and _available(hint, registry)
	if instruction and _HERE.search(words):
		# An instruction about the window, document or text that was in front ("copy this text", "save this document").
		recipe = hint if pointed else ""
		kind = LOOK if _looks(recipe, registry) else DO
		return Way(kind, recipe=recipe, window=True, why="an instruction about where the user was", sure=True)
	if pointed and instruction:
		if _looks(hint, registry) and not computerish:
			# "Tell me about the history of braille": a request for talk, though a word of it points to NVDA's facts.
			return Way(TALK, why="an instruction to tell, naming nothing of the computer")
		kind = LOOK if _looks(hint, registry) else DO
		return Way(kind, recipe=hint, window=needsWindow(words, hint, registry), why="an instruction the words point to a job for",
			sure=True)
	if (pointed and computerish) or aboutComputer(words, hint, registry) or _WANTING.match(words):
		return Way(FORM, recipe=hint if pointed else "", window=needsWindow(words, hint if pointed else "", registry),
			why="points at the computer, plain code is not sure")
	return Way(TALK, why="talk")


def route(message, files=(), registry=None, setting=None, earlier=(), today=None, reading=False, recentPicture=None,
		saved=None, lastFolder=None, checked=False, checkedPath="", listed=False, front=chatfront.PAGE, places=(), justAttached=False,
		study=None, photos=False, basis=None):
	"""Which way a message of the chat goes. In this order: the last answer saved as a file, or the file just saved opened
	(Phase 7a; saved: what the chat saved last, where its turn is the last one); a change to a document (Phase 7b); a table or a sum (Phase 4), a picture (Phase 3), what the
	attached files answer by plain code (Phase 2b); then talk or do (act), where plain code is sure of the job; then a
	question about the attached files, which the model answers from their passages; then the internet (Phase 5, only where
	setting is given), which a question about the computer never goes to by itself; then talk or do.
	- An instruction plain code is sure of is done also beside attached files: "open the lease in Word" opens it.
	- With files attached, a message that names nothing of the computer and that plain code is not sure of is about them:
	  "read the first line" reads the file, not the screen.
	- The user's words that say to search the internet always search; a question that needs what changes searches, also
	  where it names the computer ("what is the latest version of NVDA"); a question about the computer the model would
	  otherwise be asked to look up on the internet is found out on the computer instead.
	- Many files at once (Group 8a, idea 1) right after an edit: a folder, or the attached files, summarized, searched or
	  asked about together. lastFolder: the folder read last in this chat, which "these" then means.
	- A document's accessibility checked or fixed (Group 8a, idea 3) right after "open it": before an edit, so that "add the
	  missing alt text" is a fix; a change that gives its own words in quotes stays an edit. checked: the chat's last turn
	  was an accessibility check, so that "fix them" means its problems; checkedPath: the file it checked.
	- A scanned PDF, a PDF or a picture of a page made into an accessible document (Group 8a, idea 4) right before that: also
	  where idea 3's words ask to fix a PDF ("fix them" after its check, "make this PDF accessible"), since a PDF is never
	  changed and its accessible copy is a document made from it.
	- A form filled in as a new copy (Group 8a, idea 5) right after that: a PDF form or a Word form, attached or named.
	- The tables of a picture, a PDF or a document put into a spreadsheet (Group 8a, idea 6) first of all, so that "convert
	  the scan to an Excel spreadsheet" makes a spreadsheet of its tables and "convert the scan to a Word document" a document;
	  the chat's last answer saved as a spreadsheet stays Phase 7a's ("save that as a spreadsheet").
	- An attached document proofread (Group 8a, idea 7) right after that, before saving, so that "proofread it but save the
	  fixed version as a copy" is proofreading; a change of one place ("fix the spelling in paragraph 2") stays Phase 7b's.
	  listed: the chat's last turn listed a document's suggestions, so that "fix them" means those.
	- The web page or document in front attached and discussed (Group 8b, idea 8) first of all: its words point at what is
	  in front ("this page", "the article I'm reading", "the document I have open in Word") with a verb of discussing,
	  attaching, summarizing or asking, and never work the page. front: what was in front when the chat was opened
	  (chatfront.PAGE, WORD, WRITER, TEXT, or None).
	- A book, an e-mail or a zip (Group 8b, idea 10) right after a recording: where the reader was in a book, reading on,
	  the next chapter, an e-mail's facts, what is in a zip. places: the names of the books whose place is kept.
	- A document translated into a new file (Group 8b, idea 11) right after the page in front, before a recording, so that
	  "translate the transcript into Spanish" is a translation and "translate the letter into Spanish and save it as a text
	  file" is too; one place rewritten in another language stays Phase 7b's. justAttached: the message comes right after a
	  file was attached, so that "translate it into Spanish" means that file.
	- The last answer looked up again (Group 8b, idea 17) first of all, also while a quiz waits: "are you sure?" is no answer
	  to a question. basis: what the last answer was taken from (chatsure.Basis), or None where there is no answer yet.
	- Study mode (Group 8b, idea 12): while a question of a quiz waits (study: the chat's study, chatstudy.Study), every message
	  is the user's answer, or one of the study's own words, before any other way; a question to the chat is the chat's, and
	  the quiz waits. A request to study a document comes first too, also one about the page in front, which the study's turn
	  reads through NVDA; after a quiz ended, saving its questions comes before Phase 7a's saving of the last answer.
	- A folder of photos (Group 8b, idea 13) right after a book, an e-mail or a zip: the photos described, a photo found, the
	  captions saved (photos: photos were described in this chat), before a picture of Phase 3 and a folder of idea 1."""
	files = list(files or ())
	words = _clean(message)
	# Study mode (Group 8b, idea 12): while a question waits, the user's answer comes first of all; a request to study a
	# document too, also the page in front, which the study's turn reads through NVDA as idea 8 does. Only the user's own
	# message starts it.
	from . import chatsure
	sure = chatsure.wish(message, basis)
	if sure is not None:
		return Way(SURE, sure, why="the last answer looked up again")
	studied = chatstudy.wish(message, files, study, justAttached)
	if studied is not None:
		return Way(STUDY, studied, why="study mode")
	# The chat's answer typed into the program that was in front (Group 8b, idea 14): only the user's own message starts it.
	sent = chatsend.wish(message)
	if sent is not None:
		return Way(SEND, sent, why="the answer sent to a program")
	# The whole chat saved as a document (Group 8b, idea 18): only the user's own message starts it.
	from . import chatexport
	whole = chatexport.wish(message)
	if whole is not None:
		return Way(EXPORT, whole, why="the whole chat saved as a document")
	# What can be asked about an attached file (Group 8b, idea 16): the whole message asks exactly that.
	from . import chathints
	hint = chathints.wish(message, files)
	if hint is not None:
		return Way(HINT, hint, why="what can be asked about a file")
	# A program taken apart (claw/takeapart.py): Josh, 2026-12-22, "no matter how the user words it or what words user types into
	# visionclaw chat". Before a translation and a document's change, which "translate the machine code in x.exe to Python" also names.
	if registry is not None and takeapart.wish(message) is not None:
		return Way(DO, recipe=takeapart.JOB, window=not takeapart.fileIn(message), why="a program taken apart", sure=True)
	# Words that tell what to do with attached code are a coding task for Goose, with the files (claw/attached.py): "fix the bug in this script". A question about
	# the code stays the chat's own to answer.
	from . import attached
	paths = [item.path for item in files if getattr(item, "path", "")]
	if registry is not None and paths and attached.codesWith(message, paths) and goose.takes() and _available(goose.TASK, registry):
		return Way(DO, recipe=goose.TASK, why="a coding task on attached code", sure=True)
	# The web page or document in front (Group 8b, idea 8): only the user's own message starts it.
	ahead = chatfront.wish(message, files, front)
	if ahead is not None:
		return Way(FRONT, ahead, why="the page or document in front")
	# A document translated into a new file (Group 8b, idea 11): only the user's own message starts it.
	translated = chattranslate.wish(message, files, justAttached)
	if translated is not None:
		return Way(TRANSLATE, translated, why="a document translated into a new file")
	# A recording (Group 8b, idea 9): only the user's own message starts it.
	heard = chatsound.wish(message, files)
	if heard is not None:
		return Way(SOUND, heard, why="a recording or its transcript")
	# A book, an e-mail or a zip (Group 8b, idea 10): only the user's own message starts it.
	kinds = chatkinds.wish(message, files, reading, places)
	if kinds is not None:
		return Way(KINDS, kinds, why="a book, an e-mail or a zip")
	# A folder of photos (Group 8b, idea 13): only the user's own message starts it.
	pictured = chatphotos.wish(message, files, photos)
	if pictured is not None:
		return Way(PHOTOS, pictured, why="a folder of photos")
	# The tables of a picture, a PDF or a document put into a spreadsheet (Group 8a, idea 6): only the user's own message
	# starts it. Before saving, so that "turn the tables in the PDF into a spreadsheet and put it in my Downloads folder" is
	# the PDF's tables; chattables.wish leaves the chat's last answer saved as a spreadsheet to Phase 7a.
	tabled = chattables.wish(message, files)
	if tabled is not None:
		return Way(TABLES, tabled, why="tables put into a spreadsheet")
	# An attached document proofread (Group 8a, idea 7): only the user's own message starts it.
	proof = chatproof.wish(message, files, listed)
	if proof is not None:
		return Way(PROOF, proof, why="a document proofread")
	save = chatsave.wish(message)
	if save is not None:
		return Way(SAVE, save, why="save the last answer as a file")
	if saved and chatsave.openWish(message):
		return Way(OPENED, saved, why="open the file just saved")
	# A scanned PDF, a PDF or a picture of a page made into an accessible document (Group 8a, idea 4): only the user's own
	# message starts it.
	scan = chatscan.wish(message, files, checkedPath if checked else "")
	if scan is not None:
		return Way(SCAN, scan, why="a scan made into a document")
	# A form filled in as a new copy (Group 8a, idea 5): only the user's own message starts it, and only for a form that is a
	# file, attached or named.
	filling = chatform.wish(message, files)
	if filling is not None:
		return Way(FILL, filling, why="a form filled in")
	# A document's accessibility checked, or fixed in a copy (Group 8a, idea 3): only the user's own message starts it.
	access = chataccess.wish(message, files, checked)
	if access is not None:
		scan = chatscan.fromAccess(access, files, checkedPath if checked else "")
		if scan is not None:
			return Way(SCAN, scan, why="a PDF's accessible copy, made as a document")
		return Way(ACCESS, access, why="a document's accessibility")
	# A change to an attached document, or one the message names (Phase 7b): only the user's own message starts one.
	change = chatedit.wish(message, files)
	if change is not None:
		if change.op == chatedit.UNCLEAR:
			return Way(EDIT_UNCLEAR, change, why="an edit that does not say all it needs")
		return Way(EDIT, change, why="edit a document")
	many = chatfolder.wish(message, files, lastFolder)
	if many is not None:
		return Way(FOLDER, many, why="many files at once")
	pair = chatcompare.wish(message, files)
	if pair is not None:
		return Way(COMPARE, pair, why="two documents compared")
	calc = chatdata.wish(message, files, reading)
	if calc is not None:
		return Way(CALC, calc, why="a table or a sum")
	pic = chatpics.wish(message, files, recentPicture, reading)
	if pic is not None:
		return Way(PICTURE, pic, why="a picture")
	found = chatdocs.wish(message, files, reading)
	way = act(message, registry, files) if registry is not None else Way(TALK, why="no tools")
	if found is not None:
		if found.kind == chatdocs.ASK and way.kind == DO and way.sure and not way.question:
			return way
		# "Open file explorer" is no file to attach: where the planner is sure of the job, it is done.
		if found.kind == chatdocs.ATTACH and way.kind == DO and way.why == "a sure job":
			return way
		return Way(FILE, found, why="the attached files")
	# Where the message points at an attached file ("what does my file say to do?"), the words that point at it are no
	# words of the computer: the file is the one attached (found on 2026-12-16 with the real model, which read the screen).
	besides = _FILE_WORDS.sub(" ", words) if files and websearch.pointsAtFiles(message, files) else words
	# A word of everyday life that also names something of the computer ("the key to the shed", "the volume of the tank", "who
	# is on the edge of the photo") is the file's where a passage of it has what the question asks; words that can only mean
	# the computer stay the computer's.
	everyday = (way.kind in (LOOK, FORM) and way.question and not way.sure and not _ONLY_COMPUTER.search(besides)
		and not _HERE.search(besides) and chatdocs.answeredBy(besides, files))
	if files and (everyday or way.kind in (DO, LOOK, FORM) and not way.sure and not (_COMPUTER.search(besides) or _HERE.search(besides))
			or way.kind == TALK and websearch.aboutAttached(words, files)):
		return Way(FILE, why="a question about the attached files")
	if setting is not None:
		web = websearch.wish(message, setting, files, list(earlier or ()), today)
		if web is not None:
			if web.reason in (websearch.SAID, websearch.OFF):
				return Way(SEARCH, web, why="the user said to search")
			if way.kind == DO and way.sure:
				return way
			if way.kind == LOOK and (way.sure or web.reason == websearch.WORLD):
				return way
			# A message about the computer is never looked up on the internet by itself (Phase 5's own rule): where plain
			# code is not sure, the model is asked whether to do it.
			if way.kind == FORM and web.reason == websearch.WORLD:
				return way
			return Way(SEARCH, web, why="the internet")
	return way


# --- The model's small form, where plain code is not sure ---

ANSWER, DO_IT, UNSURE = "answer", "do", "unsure"
FORM_SYSTEM = (
	"You decide what the user wants from a message they sent in a chat with VisionClaw, which can also work their "
	"computer, NVDA and its own settings for them. Answer with one word: answer, where they want to talk or to be told "
	"something; do, where they want something done on their computer now; unsure, where it could be either.")


# Longer than this a message is a text to talk about, not something to be told apart.
INTENT_CHARS = 400


def openMeaning(message, way, registry):
	"""Whether the user's model is asked what a message means before it is taken for talk (claw/intent.py): plain code found nothing
	in it, and is not sure of that either."""
	words = _clean(message)
	return bool(way is not None and way.kind == TALK and registry is not None and words and len(words) <= INTENT_CHARS and way.why not in ("plain talk", "writing", "an opinion", "a question about a command")
		or way is not None and way.kind == TALK and way.why == "writing" and registry is not None and _HERE.search(words))


def intentWays(registry):
	return intent.ways([way for way, job in ((intent.TALK, talk.JOB), (intent.PROGRAM, goose.TASK), (intent.COMMAND, cmdline.DO))
		if way == intent.TALK or _available(job, registry) and (way != intent.PROGRAM or goose.takes())], unsure=True)


def meantWay(wants, message, registry):
	"""The way a message goes after the model said what it means, or None: talk, as plain code had it."""
	words = _clean(message)
	question = isQuestion(words)
	if wants == intent.COMMAND and cmdline.ofScreenReader(words):
		wants = intent.COMPUTER
	if wants == intent.PROGRAM:
		return Way(DO, recipe=goose.TASK, why="the model: a program", sure=True)
	if wants == intent.COMMAND:
		return None if question or planner.asksHowOrWhy(words) else Way(DO, recipe=cmdline.DO, why="the model: a command", sure=True)
	if wants == intent.COMPUTER:
		try:
			hint = planner.hint(words)
		except Exception:
			hint = planner.OTHER
		recipe = hint if _available(hint, registry) else ""
		kind = LOOK if question or _looks(recipe, registry) else DO
		return Way(kind, recipe=recipe, window=needsWindow(words, recipe, registry) or recipe in ("", "nvda_question", "explain_keys"), question=question, why="the model: the computer")
	return Way(UNSURE, why="the model: unsure") if wants == intent.UNSURE else None


def formQuestion(message, earlier=()):
	"""The question to the model: the message, and the user's last earlier message where there is one."""
	before = [text for text in (earlier or ()) if _clean(text)]
	lead = f"Their message before it: \"{_clean(before[-1])}\"\n" if before else ""
	return f"{lead}The user's message: \"{_clean(message)}\"\nWhat do they want?"


def formSchema():
	return {"type": "object", "properties": {"way": {"type": "string", "enum": [ANSWER, DO_IT, UNSURE]}}, "required": ["way"]}


def formWay(answer):
	"""The model's answer as DO, TALK or UNSURE; anything else is UNSURE, so that the user is asked."""
	way = str((answer or {}).get("way", "") if isinstance(answer, dict) else answer or "").strip().lower()
	return {ANSWER: TALK, DO_IT: DO}.get(way, UNSURE)


# --- Where an answer is to be looked for, with files attached ---

# A question in other words than an attached file's ("where do I put my bike?" beside a lease that says where bicycles are
# kept) is no question about the file to plain code: it was a question for the internet or for the computer. Counted on
# 2026-12-21 with the questions of tests/eval/chat-meaning-held.json and chat-meaning-held2.json: 72 of 146 beside their one
# file went to the internet's reading, 5 to the computer's. So where the user did not say where to look, the model is told
# what is attached and says it in one small form.
IN_FILES, ON_COMPUTER, ELSEWHERE = "in the attached files", "on this computer", "somewhere else"
MOST_HEADINGS = 12
WHERE_SYSTEM = (
	"The user has attached files to a chat and asks a question. Decide where its answer is to be looked for. In the attached "
	"files, where the question could be about what they are about, also where it uses other words than they do. Somewhere "
	"else, where it is a question that has nothing to do with the files.")
WHERE_COMPUTER = " On this computer, where it asks about the user's own computer, its programs or its settings."


def unsureWhere(message, web=None, act=None):
	"""Whether the model is to say where an answer is looked for, where files are attached: a question the chat would search
	the internet for by itself, or one plain code took for the computer by a word that is everyday too ("what if I lose my
	key?"). Never where the user said to search, where plain code is sure of a job, or for words that can only mean the
	computer."""
	if web is not None:
		return web.reason in (websearch.WORLD, websearch.CHANGES)
	return act is not None and act.kind == LOOK and act.question and not act.sure and not (
		_ONLY_COMPUTER.search(_clean(message)) or _HERE.search(_clean(message)))


def whereSystem(computer=False):
	return WHERE_SYSTEM + (WHERE_COMPUTER if computer else "")


def whereQuestion(message, files):
	"""The question to the model: the names of the attached files with their first headings, and the user's question."""
	lines = []
	for item in files or ():
		headings = [_clean(block.text) for block in item.doc.blocks if block.kind == HEADING and _clean(block.text)]
		lines.append(f"- {item.name}" + (": " + "; ".join(headings[:MOST_HEADINGS]) if headings else ""))
	return ("The attached files:\n" + "\n".join(lines) + f"\n\nThe user's question: {_clean(message)}\n\n"
		"Where is its answer to be looked for?")


def whereSchema(computer=False):
	choices = [IN_FILES] + ([ON_COMPUTER] if computer else []) + [ELSEWHERE]
	return {"type": "object", "properties": {"where": {"type": "string", "enum": choices}}, "required": ["where"],
		"additionalProperties": False}


def whereIs(answer):
	"""The model's choice, or "" where it gave none. Measured with Qwen4 35B A3B on 2026-12-21: offered "from what I know" and
	"on the internet" here too, it chose the internet for each of 53 general questions; so whether a question that is not
	about the files is looked up is asked as it always was (claw/websearch.LOOK_SYSTEM)."""
	found = str((answer or {}).get("where", "") if isinstance(answer, dict) else "").strip()
	return found if found in (IN_FILES, ON_COMPUTER, ELSEWHERE) else ""


# --- Telling the user how to ask, where neither plain code nor the model is sure ---

UNSURE_QUESTION = "Should I do it, or tell you how?"
CHOICES = ("Do it", "Tell me how", "Neither")
DO_CHOICE, HOW_CHOICE, NEITHER_CHOICE = 0, 1, 2
NOTHING_DONE = "All right, nothing was done."

_LEAD = re.compile(
	rf"^\W*{_POLITE}(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?|please\s+|i\s+(?:want|need|would\s+like|'d\s+like)\s+"
	r"(?:you\s+)?to\s+|i\s+wish\s+|it\s+would\s+be\s+nice\s+if\s+|let'?s\s+)", re.IGNORECASE)


# A wish for a thing to be some way, for "Tell me how": "I'd like the typing echo off" is "How do I get the typing echo off?".
_WISH_FOR = re.compile(
	rf"^\W*{_POLITE}i(?:\s+(?:want|need|would\s+like)|'d\s+like|’d\s+like|\s+wanna)\s+(?!to\b)", re.IGNORECASE)


def howTo(message):
	"""A message read as a question of how it is done, for "Tell me how", the user's own words kept after the words that
	ask: an instruction "can you turn on the screen curtain?" is "How do I turn on the screen curtain?"; a wish "I'd like
	the typing echo off" is "How do I get the typing echo off?"; anything else, a complaint or a statement, is "How do I fix
	this: my speech is way too fast?"."""
	words = _clean(message).strip()
	bare = words.rstrip("?.!").strip()

	def first(text):
		# The first letter lowered, unless the first word is a name written in capitals (NVDA, VisionClaw's OCR).
		head = text.split(" ", 1)[0]
		return text if len(head) > 1 and head[1:2].isupper() else text[:1].lower() + text[1:]

	wish = _WISH_FOR.match(bare)
	if wish:
		rest = bare[wish.end():].strip()
		if rest:
			return f"How do I get {first(rest)}?"
	if _HOPE.match(bare):
		return f"How do I make this happen: {first(bare)}?"
	rest = _LEAD.sub("", bare).strip()
	if rest and (rest != bare or computer.STARTS_ACT.match(rest)) and not _STATING.search(rest.partition(" ")[2]):
		return f"How do I {first(rest)}?"
	return f"How do I fix this: {first(bare)}?"


# A hope rather than an instruction: "it would be nice if NVDA said capital letters with a higher pitch".
_HOPE = re.compile(rf"^\W*{_POLITE}(?:i\s+wish\b|it\s+would\s+be\s+(?:nice|great|good|better)\s+if\b)", re.IGNORECASE)
# Words after the first that say how something is, so that a message is a statement, though it begins with a word that
# can be an instruction: "focus mode keeps turning on by itself in Chrome". Only forms that cannot follow an instruction's
# own verb ("stop reading punctuation", "make it say capitals louder" are instructions).
_STATING = re.compile(
	r"\b(?:is|are|was|were|isn'?t|aren'?t|wasn'?t|keeps|kept|seems|sounds|looks|talks|says|said|stops|stopped|"
	r"won'?t|doesn'?t|didn'?t|can'?t|cannot)\b", re.IGNORECASE)


# --- What the chat says around a request it hands over ---

SWITCHING = "Switching to {name}."
BACK = "Back in the VisionClaw chat."
NOT_BACK = "VisionClaw could not bring the chat back to the front. Press NVDA+Alt+Q to go back to it."
GONE = (
	"The window that was in front when the chat opened, {name}, could not be brought to the front, so nothing was done. "
	"Go to the program, then press NVDA+Alt+Q and ask again.")
NO_WINDOW = (
	"No program was in front when the chat opened, so there is no window to do this in, and nothing was done. Go to the "
	"program, then press NVDA+Alt+Q and ask again.")
DOING = "Doing it: {request}"
LOOKING = "Finding it out, without changing anything: {request}"


def windowName(window):
	"""The name a window is said by: its title, else its program."""
	window = window or {}
	return _clean(window.get("title")) or _clean(window.get("app")) or "the window"


def forModelText(request, answer, looked=False):
	"""What the model is told in later turns of the chat about a request VisionClaw carried out: VisionClaw's note, never
	words the model said itself."""
	said = _clean(answer) or "nothing"
	what = "found this out on the computer" if looked else "carried this out on the computer"
	return f"(VisionClaw {what} for the user's message \"{_clean(request)}\", and said: {said})"


def stepLine(text):
	"""A step of the request as the conversation shows it, on a line of its own."""
	return _clean(text)
