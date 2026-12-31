# Copyright (C) 2026 Athiban Vijay
# Modified for VisionClaw, 2026, by Josh Kennedy.
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - fast, fully offline image description for NVDA.
# Images never leave the computer: a vision model runs locally through a bundled engine.

import collections
import contextlib
import hashlib
import logging
import os
import re
import threading
import time

import addonHandler

from .claw import host

if host.LINUX:
	# In Linda, on Linux: first of all, so that what is loaded after it says its sentences as they are true there
	# (onlinux/sentences.py, onlinux/wording.py), and finds the Python packages that came with VisionClaw's own package.
	from .onlinux import sentences as _sentencesOnLinux, wording as _wordingOnLinux
	host.addPython()
	_sentencesOnLinux.install()
	try:
		_wordingOnLinux.install(addonHandler.getCodeAddon())
	except addonHandler.AddonError:
		pass  # not run as an add-on, as in a test

import api
import config
import controlTypes
import globalPluginHandler
import globalVars
import gui
import languageHandler
import queueHandler
import scriptHandler
import speech
import textInfos
import ui
import wx
from controlTypes import OutputReason
from .vclog import log
from scriptHandler import script
from speech import extensions as speechExtensions

from . import autodescribe, clawui, controlkeys, curtain, dialogs, explorer, followup, hardware, helpers, imaging, labels, localmedia, mousetools, nvdatools, ocr, sounds, updater, viewers, winzapp
from . import asktools, memorytools, nametools, ownvoice, padtools, scratchtools, touchinput, voiceui
from . import chatfiles, chattools, chatui, frontreader
from . import bestfitui, enginetune, engineupdate, janasupdate
from .claw import attached as attachedFiles
from .claw import busy, catalog, chatfrom, direct, drivers, guides, intent, learn, meaning, offers, planning, policy, portable, prompts, training, understand, worksheet
from .claw import fitcheck, modelpick, naming, scratchpad, sentences, verify, windowlearn
from .claw import speed as speedWords
from .claw.changes import ChangeLog
from .claw import debuglog
from .claw import task as clawTask
from .claw.catalog import CODER, VISION
from .claw.knowledge import Knowledge
from .claw.library import Library
from .claw.memories import Memories
from .claw.memory import Memory
from .claw.orchestrator import Orchestrator
from .claw.runtime import EYES, ModelRuntime
from .claw.planner import RECIPES
from .claw import planner
from .claw.skills import Skills
from .engine import EngineError, imageMessages, prepareImage

addonHandler.initTranslation()

CONF_SECTION = "visionClaw"
PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
ADDON_DIR = os.path.abspath(os.path.join(PLUGIN_DIR, "..", ".."))
ENGINE_DIR = os.path.join(ADDON_DIR, "engine")
# Everything VisionClaw keeps is inside the add-on's own folder, so that it goes wherever the add-on goes: into
# a portable NVDA, and into a portable copy (claw/portable.py, portableui.py). NVDA deletes the add-on's folder
# when it is updated or removed; installTasks.onUninstall first moves the data into the newer version, or back
# to OLD_DATA_DIR when VisionClaw is removed.
# On Linux the add-on's folder comes from a package and is replaced whole, so the data are where a program's data belong
# there: visionclaw in $XDG_DATA_HOME (claw/host.py).
DATA_DIR = host.dataDir() if host.LINUX else os.path.join(ADDON_DIR, portable.DATA)
# Where VisionClaw 1.3.0 and older kept it, and where it waits after VisionClaw was removed: moved in at start.
OLD_DATA_DIR = os.path.join(globalVars.appArgs.configPath, portable.OLD_NAME)
MODELS_DIR = os.path.join(DATA_DIR, "models")
# VisionMate's vision data, if that add-on downloaded it here. It can be used as it is, without a new download.
VISIONMATE_DATA = os.path.join(globalVars.appArgs.configPath, "visionMate", "data")
# The coder model is unloaded after this long unused; it loads again in a few seconds.
CODER_IDLE_SECONDS = 5 * 60
IDLE_CHECK_SECONDS = 30
# Freeing memory: when Windows has less than this left, VisionClaw gives its memory back after a short pause.
LOW_MEMORY_GB = 1.5
LOW_MEMORY_IDLE_SECONDS = 60
# Without "Get ready when NVDA starts", the memory is given back after this long unused.
NO_PRELOAD_IDLE_SECONDS = 10 * 60
# After freeing for low memory, VisionClaw gets ready again once this much is free.
RELOAD_MEMORY_GB = 6

# What is asked for when a picture is described quickly, in detail and in one sentence: claw/prompts.py, where
# the user can rewrite them (prompts.part("quick"), "detailed", "brief").
# What NVDA knows about where the image is. Each part is cut to this length.
CONTEXT_PART_CHARS = 100
ICON_PROMPT = (
	"This is an icon on a button. In 1 to 3 words, what does the button probably do? Answer with the words only."
)
# In the overlay the icon is shown as "<name> icon", so ask what it is rather than what it does.
OVERLAY_ICON_PROMPT = (
	"What is this icon? Answer with 1 to 3 words only, like Settings, Search, Firefox, Folder or Play."
)
# Several icons at once, in one numbered picture (imaging.iconSheet).
ICON_SHEET_PROMPT = (
	"This picture shows {count} numbered icons. For each number, say what the icon is in 1 to 3 words, "
	"like Settings, Search, Back or Play. Answer one per line as: number: name"
)
ICON_SHEET_LINE = re.compile(r"^\s*(\d+)\s*[:.)-]\s*(.+)$", re.MULTILINE)
SHEET_SIZE = 512
# Follow-up questions in the description window are all answered; see followup.py.
# Questions and answers kept in a conversation, so it fits in the engine's memory.
FOLLOWUP_HISTORY = 3
# Screen pictures with less text than this are photos. They are sent a little smaller, which is faster.
PHOTO_MAX_OCR_CHARS = 20
PHOTO_SIZE_FACTOR = 0.875
# A detailed description this soon after a quick one is a second press, and reuses its picture.
REUSE_PICTURE_SECONDS = 2
ICON_SIZE = 64
# Larger buttons are not icon-only buttons.
ICON_MAX_SIDE = 200
ICON_MIN_SIDE = 8
READ_AHEAD_LINES = 40
READ_AHEAD_IMAGES = 3
READ_AHEAD_DELAY_MS = 1000
# Background work waits until the user has not asked for anything for this long. The engine cannot stop
# halfway through reading a picture, so a request made meanwhile would wait 1 to 2 seconds for it.
BACKGROUND_IDLE_SECONDS = 3
# After a click in the overlay, wait this long for the window to react before reading it again.
OVERLAY_REOPEN_MS = 700
OVERLAY_FOLLOW_SECONDS = 3
# NVDA+Alt+N pressed twice within NVDA's own time for a second press opens the window of saved names.
NAME_TWICE_MS = 550
# How long VisionClaw waits, at most, after the user answers one of its questions, for the question's window to be gone
# before the request goes on, and how often it looks (clawAsk, _questionGone; 2026-11-24).
QUESTION_GONE_SECONDS = 2.0
# How far back NVDA+Alt+P says again what VisionClaw said by itself, with nothing running.
TOLD_AGAIN_SECONDS = 600
# How long after the VisionClaw chat opens the one sentence about NVDA's own log is said, so that NVDA has said the window.
CHAT_NOTICE_MS = 1200
QUESTION_LOOK_SECONDS = 0.05
# How long the window that was in front when the chat opened may take to be in front again, with NVDA's focus in it, when
# the chat goes there to do something (docs/PLAN-chatbot.md, Phase 6), and between two looks.
CHAT_SWITCH_SECONDS = 3.0
CHAT_SWITCH_STEP = 0.1


class _ChatQuestion:
	"""What _questionGone needs of a question the chat asks itself: its stop, and that it is the chat's."""

	fromChat = True

	def __init__(self, cancel):
		self.cancel = cancel if cancel is not None else threading.Event()


def foregroundWindow():
	"""The window Windows has in front now, as (its handle, whether it is NVDA's own), read from Windows itself and not
	from NVDA's view of it, which follows a moment later. (0, False) where it cannot be read. GetForegroundWindow and
	GetWindowThreadProcessId ("lpdwProcessId ... receives the process identifier"), Microsoft Learn, read 2026-11-24.
	NVDA's own windows are those of this process, where VisionClaw runs."""
	if host.LINUX:
		from .onlinux import keys
		return keys.foreground()
	try:
		import ctypes
		user32 = ctypes.windll.user32
		user32.GetForegroundWindow.restype = ctypes.c_void_p
		hwnd = user32.GetForegroundWindow() or 0
		pid = ctypes.c_ulong(0)
		user32.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), ctypes.byref(pid))
		return int(hwnd), pid.value == os.getpid()
	except Exception:
		return 0, False


# The beep that says a name for the object the user is on is on its way: high, short and soft.
NAME_BEEP_HZ = 1320
NAME_BEEP_MS = 18
NAME_BEEP_VOLUME = 30
# Modes of a description.
QUICK, DETAILED, AUTO, ICON = "quick", "detailed", "auto", "icon"
_ICON_ROLE_NAMES = (
	"BUTTON", "TOGGLEBUTTON", "MENUBUTTON", "DROPDOWNBUTTON", "SPLITBUTTON", "MENUITEM", "LINK", "TAB", "ICON",
)
ICON_ROLES = {getattr(controlTypes.Role, n) for n in _ICON_ROLE_NAMES if hasattr(controlTypes.Role, n)}
AUTO_CACHE_SIZE = 300
# Elements that can be a chat message holding a photo. Only the photo in them is described.
_PHOTO_HOLDER_NAMES = ("LISTITEM", "GROUPING", "SECTION", "PARAGRAPH", "CELL", "TREEVIEWITEM")
PHOTO_HOLDER_ROLES = {getattr(controlTypes.Role, n) for n in _PHOTO_HOLDER_NAMES if hasattr(controlTypes.Role, n)}
# Some chat apps show a photo as a button that opens it, like Telegram's "Open file".
PHOTO_BUTTON_ROLES = {getattr(controlTypes.Role, n) for n in ("BUTTON", "LINK") if hasattr(controlTypes.Role, n)}
# How far into a message to look for its picture element.
PHOTO_SEARCH_DEPTH = 4
PHOTO_SEARCH_OBJECTS = 60
# WinZapp photos: if the photo is not there after this long, say that it is being fetched.
CHAT_PHOTO_WAIT_MS = 2000
# Focus events of the hidden viewer, and of WinZapp getting the focus back, are ignored until this long after.
CHAT_PHOTO_QUIET_SECONDS = 1.0
CHAT_PHOTO_CONTEXT = [("app", "WinZapp"), ("shown", "a photo someone sent in a WhatsApp chat")]
# Automatic descriptions wait until the user stays on a message this long, so moving through a chat stays quick.
AUTO_FOCUS_DELAY_MS = 500
# A viewer may show its title a moment before the photo is ready.
VIEWER_DELAY_MS = 300

confspec = {
	"autoDescribe": "boolean(default=False)",
	"backend": 'option("auto", "dedicated", "vulkan", "cpu", default="auto")',
	"visionModel": 'string(default="")',
	"coderModel": 'string(default="")',
	# Who picks the model for each job: the user, in the models window, or VisionClaw, from the models on this
	# computer, for each request and without asking (claw/modelpick.py). The user's own choice is the default.
	"modelPick": 'option("mine", "auto", default="mine")',
	"reasoning": 'option("auto", "off", "low", "medium", "high", default="auto")',
	# Gemma 4's own thinking (claw/llm.py, GEMMA_THINKING): as the reasoning setting says, never, or before every written
	# answer, short or long. The owner, 2026-12-12: "let the user choose thinking modes from a combo box".
	"gemmaThinking": 'option("follow", "off", "short", "long", default="follow")',
	# The model of the VisionClaw chat (docs/PLAN-chatbot.md, 4.6): "" for the one the settings say, else a model's id.
	# The chat's own Model list sets it; the model chosen there answers, also where VisionClaw picks the models.
	"chatModel": 'string(default="")',
	# Opening the VisionClaw chat while on a document in File Explorer or on the desktop attaches it (Phase 2b).
	"chatAttachFocused": "boolean(default=True)",
	# After a file is attached to the VisionClaw chat, one sentence says what can be asked about it (Group 8b, idea 16).
	"chatSuggest": "boolean(default=True)",
	# When the VisionClaw chat searches the internet (docs/PLAN-chatbot.md, Phase 5; the eleventh exception under "Local
	# only" in CLAUDE.md): when it needs to (the owner's decision D5: no question before, and what was searched is said),
	# only when the user says to search, never.
	"chatSearch": 'option("auto", "asked", "never", default="auto")',
	"oneAtATime": 'option("auto", "always", "never", default="auto")',
	# The model for hard cases (claw/hardcase.py): "" any on the disk, "none" never, or a catalog id; and whether the user
	# is asked before it is used. Both are chosen in the models window.
	"hardModel": 'string(default="")',
	"hardCases": 'option("ask", "always", default="ask")',
	# When to look for a newer version of VisionClaw: only when asked, or also when NVDA starts.
	"updateCheck": 'option("manual", "auto", default="manual")',
	"updateLastCheck": 'string(default="")',
	# When VisionClaw looks for a newer build of its engine, llama.cpp (engineupdate.py): only when asked, or also once a
	# day when NVDA starts. The owner chose "Only when asked, daily as a choice" on 2026-11-23.
	"engineCheck": 'option("manual", "auto", default="manual")',
	"engineTune": 'option("idle", "asked", default="idle")',
	"engineLastCheck": 'string(default="")',
	# The engine the models run in (claw/enginekinds.py): llama.cpp, or Janas-LLM for a mixture of experts where the user
	# got it and chose it; and which model is asked about pictures while the others run in Janas-LLM ("": VisionClaw's
	# suggestion among those here). The owner, 2026-12-21: "Go on with Janas too".
	"engineKind": 'option("llama", "janas", default="llama")',
	"picturesModel": 'string(default="")',
	# VisionClaw's own log, in its data folder: everything, the main events only, or nothing.
	"debugLog": 'option("detailed", "brief", "off", default="detailed")',
	# When VisionClaw keeps a memory: when asked or when the user says something lasting, only when asked, never.
	"remember": 'option("auto", "asked", "off", default="auto")',
	# A game controller: noticed and announced, noticed without a word, or not looked for at all.
	"controller": 'option("announce", "quiet", "off", default="announce")',
	# The speech model for asking by voice (claw/voice.py); "" is the suggested one.
	"speechModel": 'string(default="")',
	# Whether VisionClaw speaks with the voice of its own that the user set in NVDA's Speech settings (ownvoice.py).
	"ownVoice": "boolean(default=True)",
	"sideBySide": "boolean(default=True)",
	"searchEngine": 'option("duckduckgo", "google", "bing", default="duckduckgo")',
	"autoFixAddons": "boolean(default=True)",
	"confirmChanges": "boolean(default=True)",
	"speakProgress": "boolean(default=True)",
	# Whether answers and descriptions are spoken a sentence at a time while the model writes them, or whole when it has
	# finished (claw/sentences.py): on a slow computer speech can stutter while the model writes.
	"streamAnswers": "boolean(default=True)",
	# Whether the models write down on scratchpads what they find while they work, and learn from it on the fly, and
	# whether descriptions are kept on the descriptions scratchpad (claw/scratchpad.py). A task scratchpad the user
	# starts is kept either way.
	"scratchpads": "boolean(default=True)",
	# Whether VisionClaw reads NVDA's own log while it works: what NVDA logged during a step that failed or changed
	# something, and recent trouble for a question about it (claw/nvdalog.py). Errors, warnings and information only.
	"useNvdaLog": "boolean(default=True)",
	# Whether VisionClaw says by itself, in one sentence, when NVDA logs an error (nvdalogfeed.Watch). Off unless the
	# user turns it on.
	"nvdaLogWatch": "boolean(default=False)",
	# After how many seconds of quiet VisionClaw says how far a long request or description is, or never
	# (claw/busy.py).
	"statusUpdates": 'option("10", "15", "30", "60", "off", default="15")',
	# PowerShell (powershelltools.py): whether every script is asked about, which is what VisionClaw does unless
	# the user chooses otherwise, or only one that changes or opens something; and how long a script may run.
	"psAsk": 'option("every", "changes", default="every")',
	"psTimeout": 'option("30", "60", "120", "300", default="60")',
	# How many tries one PowerShell job may have by itself, each fed what the one before showed (claw/psloop.py); and
	# whether a model that sends nothing for a long time has its question ended (claw/stall.py; the owner's decision
	# D8 of 2026-11-20: built and on, with a setting to turn it off).
	"psRounds": 'option("3", "6", "10", default="6")',
	"psStall": 'boolean(default=True)',
	# How many megabytes VisionClaw's own tools folder may hold (tooltools.py, claw/toolpacks.py; the owner's
	# decision D6 of 2026-11-20: 500).
	"toolsBudget": 'option("250", "500", "1000", default="500")',
	# Whether VisionClaw may have its model for hard cases write a new native helper on this computer (nativetools.py,
	# claw/nativebuild.py; the owner's decision D12 of 2026-11-20: on, with a question every time it would build).
	"nativeBuild": 'boolean(default=True)',
	# Before a chain of steps starts (claw/skillchain.py): its steps are always said first. "long": the user is also
	# asked to go ahead where it has four steps or more; "always": also where a shorter one changes something;
	# "never": only told. Each step that changes something asks for itself whatever this says.
	"chainAsk": 'option("long", "always", "never", default="long")',
	# Goose, an AI agent for programs that VisionClaw drives (goosebridge.py; docs/PLAN-goose.md, the owner's answers of
	# 2026-12-21): its shell; whether a task has one yes for all its files or a question before every change; and whether a
	# request to write a program that names no tool goes to Goose.
	"gooseShell": 'option("powershell", "bash", "cmd", default="powershell")',
	"gooseAsk": 'option("task", "every", "free", default="task")',
	# Whether every program Goose writes or changes is tested where nobody sees it, before the user gets it (programtests.py; the owner, 2026-12-24).
	"gooseTests": "boolean(default=True)",
	"gooseOffer": 'option("ask", "always", "named", default="ask")',
	# Whether Goose's answers are read out as they come in Goose's own window (addon/appModules/goose.py).
	"gooseSpeaks": "boolean(default=True)",
	# How much is asked while VisionClaw works out, one small step at a time, a request no ready-made job fits
	# (claw/universal.py): "task": one yes for the task, then each step is said (the owner's choice of 2026-12-12);
	# "final": only before what cannot be taken back; "step": before every step; "off": planned ahead, as before.
	# What may not be possible to take back, and a thing that changes something and that the user's words do not name,
	# are asked about whatever this says.
	"workAsk": 'option("task", "final", "step", "off", default="task")',
	# How much VisionClaw learns by itself (claw/learnrules.py; docs/skillschain.md, Part 11): off; ask first;
	# automatic and tell me in one sentence (the default, the owner's choice of 2026-11-20); quiet.
	"learnLevel": 'option("off", "ask", "auto", "quiet", default="auto")',
	# What VisionClaw does when the user moves to another window of a program they asked it to make accessible
	# (appaccesstools.Follower, claw/appaccess.py): learn it and say so in one sentence, learn it quietly, or nothing.
	"programFollow": 'option("tell", "quiet", "off", default="tell")',
	# How VisionClaw learns how a window is laid out where the user's words name neither a quick nor a deep look
	# (windowlearntools.py, claw/windowlearn.py): ask each time, a quick look from the picture alone, or a deep look
	# through NVDA's objects. Deep is the owner's choice of 2026-11-23; where NVDA knows almost nothing of a window,
	# the picture is looked at instead, and that is said.
	"learnMode": 'option("ask", "quick", "deep", default="deep")',
	# Whether VisionClaw offers help, in one sentence, where it notices that a window, dialog or control tells NVDA little
	# (helpoffer.py, claw/troubles.py). Nothing is done without NVDA+Alt+Y; the owner asked for it on 2026-11-19.
	"offerHelp": "boolean(default=True)",
	"preload": "boolean(default=True)",
	"answerInNvdaLanguage": "boolean(default=True)",
	# The instructions every answer and description gets (claw/prompts.py). "" is VisionClaw's own wording.
	"ownInstructions": 'string(default="")',
	"promptUser": 'string(default="")',
	"promptSpeaking": 'string(default="")',
	"promptSeeing": 'string(default="")',
	"promptAddon": 'string(default="")',
	"promptCodeKey": 'string(default="")',
	"promptCodeAuto": 'string(default="")',
	"promptCodeProgram": 'string(default="")',
	"promptCodeGuide": 'string(default="")',
	"promptDevGuide": 'string(default="")',
	"promptAddonHelp": 'string(default="")',
	"promptTrainingHelp": 'string(default="")',
	"promptPadHelp": 'string(default="")',
	"promptCodePad": 'string(default="")',
	"promptNvdaLogHelp": 'string(default="")',
	"promptCodeLog": 'string(default="")',
	"promptCodeFocus": 'string(default="")',
	"promptCodeWindow": 'string(default="")',
	"promptCodeVoice": 'string(default="")',
	"promptProgramHelp": 'string(default="")',
	"promptLayoutHelp": 'string(default="")',
	"promptPs": 'string(default="")',
	"promptPsFiles": 'string(default="")',
	"promptPsSettings": 'string(default="")',
	"promptPsProcess": 'string(default="")',
	"promptPsQuery": 'string(default="")',
	"promptPsNvda": 'string(default="")',
	"promptPsAddon": 'string(default="")',
	"promptPsHelp": 'string(default="")',
	"promptToolHelp": 'string(default="")',
	"promptNativeHelp": 'string(default="")',
	"promptNativeCode": 'string(default="")',
	"promptChainHelp": 'string(default="")',
	"promptAbilityHelp": 'string(default="")',
	"promptLearnedHelp": 'string(default="")',
	"promptQuick": 'string(default="")',
	"promptDetailed": 'string(default="")',
	"promptBrief": 'string(default="")',
	"promptChatting": 'string(default="")',
	"progressBeeps": "boolean(default=True)",
	"useOcr": "boolean(default=True)",
	"iconLabeler": "boolean(default=False)",
	# Whether the user was told, the first time object names were turned on, that a small model is best for them.
	"objectNamesTold": "boolean(default=False)",
	"readAhead": "boolean(default=True)",
	"overlayLive": "boolean(default=True)",
	"quickSize": "integer(default=512, min=224, max=2048)",
	"detailSize": "integer(default=768, min=224, max=2048)",
}
config.conf.spec[CONF_SECTION] = confspec


def conf():
	return config.conf[CONF_SECTION]


def _safeText(fn):
	try:
		return str(fn())
	except Exception:
		return "unknown"


def _addonVersion():
	try:
		return addonHandler.getCodeAddon().manifest["version"]
	except Exception:
		return "of an unknown version"


# The models VisionClaw picked, when the user lets it pick the model for each job (claw/modelpick.py): catalog ids by
# role. Set before every request and put back to the everyday pick after it; empty until something was picked.
_PICKED = {}


def _runtimeSettings():
	c = conf()
	found = {key: c[key] for key in ("backend", "visionModel", "coderModel", "sideBySide", "gemmaThinking", "engineKind", "picturesModel")}
	if c["modelPick"] == modelpick.AUTO and _PICKED.get(VISION):
		found["visionModel"] = _PICKED[VISION]
		found["coderModel"] = _PICKED.get(CODER) or found["coderModel"]
	return found


def _engineSettings():
	"""The settings that decide which model runs where, as they are saved."""
	return tuple(conf()[key] for key in ("backend", "visionModel", "coderModel", "sideBySide", "engineKind", "picturesModel"))


def _languageName():
	"""The language answers are to be in, or "" for English or when the user did not ask for NVDA's."""
	if not conf()["answerInNvdaLanguage"]:
		return ""
	lang = languageHandler.getLanguage().split("_")[0]
	if lang == "en":
		return ""
	return languageHandler.getLanguageDescription(lang) or lang


def _languageInstruction():
	name = _languageName()
	return f" Answer in {name}." if name else ""


PROMPT_KEYS = {
	"user": "promptUser", "speaking": "promptSpeaking", "seeing": "promptSeeing", "addon": "promptAddon",
	"codeKey": "promptCodeKey", "codeAuto": "promptCodeAuto", "codeProgram": "promptCodeProgram", "codeFocus": "promptCodeFocus",
	"codeWindow": "promptCodeWindow", "codeVoice": "promptCodeVoice",
	"codeGuide": "promptCodeGuide", "devGuide": "promptDevGuide", "addonHelp": "promptAddonHelp",
	"trainingHelp": "promptTrainingHelp", "padHelp": "promptPadHelp", "codePad": "promptCodePad",
	"nvdaLogHelp": "promptNvdaLogHelp", "codeLog": "promptCodeLog", "programHelp": "promptProgramHelp", "layoutHelp": "promptLayoutHelp",
	"ps": "promptPs", "psFiles": "promptPsFiles", "psSettings": "promptPsSettings", "psProcess": "promptPsProcess",
	"psQuery": "promptPsQuery", "psNvda": "promptPsNvda", "psAddon": "promptPsAddon", "psHelp": "promptPsHelp", "toolHelp": "promptToolHelp",
	"nativeHelp": "promptNativeHelp", "nativeCode": "promptNativeCode",
	"chainHelp": "promptChainHelp", "abilityHelp": "promptAbilityHelp", "learnedHelp": "promptLearnedHelp",
	"quick": "promptQuick", "detailed": "promptDetailed", "brief": "promptBrief",
	"chatting": "promptChatting",
}


def applyPrompts():
	"""Hand the user's instructions and wording to claw/prompts.py, which every answer and description reads."""
	try:
		c = conf()
		prompts.configure({part: c[key] for part, key in PROMPT_KEYS.items()}, c["ownInstructions"], _languageName())
	except Exception:
		# VisionClaw's own wording is used then: the instructions apply, only the user's changes are missing.
		log.error("VisionClaw: the instructions for answers could not be read from the settings", exc_info=True)
		prompts.configure()


def _contextPrompt(parts):
	"""Turn what NVDA knows, like [("app", "chrome")], into a prompt prefix that helps the model understand the image."""
	cleaned = []
	for label, value in parts:
		value = " ".join(str(value or "").split())
		if value:
			if len(value) > CONTEXT_PART_CHARS:
				value = value[:CONTEXT_PART_CHARS].rsplit(" ", 1)[0] + "..."
			cleaned.append(f"{label}: {value}")
	if not cleaned:
		return ""
	return (
		"Context from the screen reader, only to help you understand the image. Do not read it out: "
		+ "; ".join(cleaned) + ".\n"
	)


def _safe(fn):
	try:
		return fn()
	except Exception:  # objects can die or raise COM errors at any time
		return None


def _windowContext():
	fg = _safe(api.getForegroundObject)
	focus = _safe(api.getFocusObject)
	return [
		# A store app is named after itself, not after Windows' frame around it (claw/verify.programOf, 2026-11-25).
		("app", verify.programOf(_safe(lambda: fg.appModule.appName), _safe(lambda: focus.appModule.appName)) or None),
		("window title", _safe(lambda: fg.name)),
	]


def _isPhotoElement(obj, children):
	"""A picture element, or a button or link with nothing written in it, like Telegram's photo, which opens the photo
	when pressed. A file attachment is a button too, but has its name and size in it."""
	if obj.role == controlTypes.Role.GRAPHIC:
		return True
	return obj.role in PHOTO_BUTTON_ROLES and not any(_safe(lambda c=c: (c.name or "").strip()) for c in children)


def _iconName(text):
	"""Clean a guessed icon name: one short line, no quotes or full stop."""
	text = _clean(text.splitlines()[0] if text else "").strip(" .:;\"'")
	if text.lower().endswith(" icon"):
		text = text[:-5]
	words = text.split()[:4]
	text = " ".join(words)
	return text[:1].upper() + text[1:] if text else ""


def _sheetNames(text, count):
	"""{number: name} from an answer like "1: Back" on each line. The first answer for a number counts."""
	names = {}
	for m in ICON_SHEET_LINE.finditer(text or ""):
		number = int(m.group(1))
		if 1 <= number <= count and number not in names:
			names[number] = m.group(2)
	return names


def _bbox(loc):
	return (loc.left, loc.top, loc.left + loc.width, loc.top + loc.height)


_Box = collections.namedtuple("_Box", "left top width height")


def _windowBoxOnLinux(fg):
	"""The same, asked of the X server: (left, top, width, height)."""
	from .onlinux import picture, x11
	screen = picture.screenBox()
	loc = _safe(lambda: fg.location)
	box = _safe(lambda: x11.box(x11.front()))
	if not box and loc and loc.width > 0 and loc.height > 0:
		box = (loc.left, loc.top, loc.left + loc.width, loc.top + loc.height)
	if box:
		left, top, right, bottom = max(box[0], screen[0]), max(box[1], screen[1]), min(box[2], screen[2]), min(box[3], screen[3])
		if right - left >= 16 and bottom - top >= 16:
			return left, top, right - left, bottom - top
	return screen[0], screen[1], screen[2] - screen[0], screen[3] - screen[1]


def _handleOf(fg):
	"""What tells the window of an object from another: Windows' handle, or on Linux the window in front as the X server has
	it, and in a Wayland session its program and title. None where it cannot be found out."""
	if host.LINUX:
		from .onlinux import x11
		return _safe(lambda: x11.front()) or _safe(lambda: (fg.processID, fg.name))
	return _safe(lambda: fg.windowHandle)


def _windowBox(fg):
	"""Where the foreground window is on screen. Some windows, like the desktop, full-screen apps and games, do not
	tell NVDA; then Windows is asked for the window's rectangle, and if that fails too, the whole screen is used.
	The result is kept inside the screen, so a window partly off screen still works."""
	if host.LINUX:
		return _Box(*_windowBoxOnLinux(fg))
	import ctypes
	from ctypes import wintypes
	user32 = ctypes.windll.user32
	# The whole screen, over all monitors.
	sx, sy = user32.GetSystemMetrics(76), user32.GetSystemMetrics(77)
	sw, sh = user32.GetSystemMetrics(78), user32.GetSystemMetrics(79)
	box = None
	loc = _safe(lambda: fg.location)
	if loc and loc.width > 0 and loc.height > 0:
		box = (loc.left, loc.top, loc.left + loc.width, loc.top + loc.height)
	else:
		handle = _safe(lambda: fg.windowHandle) or user32.GetForegroundWindow()
		rect = wintypes.RECT()
		if handle and user32.GetWindowRect(handle, ctypes.byref(rect)) and rect.right > rect.left and rect.bottom > rect.top:
			box = (rect.left, rect.top, rect.right, rect.bottom)
	if box is not None:
		left, top = max(box[0], sx), max(box[1], sy)
		right, bottom = min(box[2], sx + sw), min(box[3], sy + sh)
		if right - left >= 16 and bottom - top >= 16:
			return _Box(left, top, right - left, bottom - top)
	return _Box(sx, sy, sw, sh)


def _speak(text):
	"""Say something of VisionClaw's: with the voice of its own that the user set, where they set one and have
	it on, so that it can be told from what NVDA itself says; else exactly as NVDA speaks."""
	try:
		own = bool(conf()["ownVoice"])
	except Exception:
		own = False
	queueHandler.queueFunction(queueHandler.eventQueue, ownvoice.say, text, own)


def _sound(name):
	queueHandler.queueFunction(queueHandler.eventQueue, sounds.play, name)


def _nameOnTheWay():
	"""One short, soft, high beep: the model has been asked to name the object the user is on, and the name follows.
	With the setting for the soft tick while waiting (progressBeeps), which turns this off too."""
	if conf()["progressBeeps"]:
		import tones
		tones.beep(NAME_BEEP_HZ, NAME_BEEP_MS, NAME_BEEP_VOLUME, NAME_BEEP_VOLUME)


def securitySince(seconds):
	"""What Windows security did in the last seconds to a file VisionClaw's work opened, in plain words, or "".
	Reads Microsoft Defender's own log with Windows' wevtutil.exe, which only reads, by its full path with a list of
	arguments and no shell (claw/defender.py says what was read on Microsoft Learn). Never a fault."""
	if host.LINUX:
		return ""
	try:
		from . import psrun
		from .claw import defender
		program = os.path.join(os.environ.get("SystemRoot") or r"C:\Windows", "System32", "wevtutil.exe")
		done = psrun.native(program, defender.arguments(seconds), timeout=15)
		if done.ended or done.exit not in (0, None):
			# A log that is not there, or cannot be read, says nothing: Windows security is not asked another way.
			debuglog.log("defender", f"Windows security's log could not be read: exit {done.exit}, {done.ended or ''} {done.err or ''}")
			return ""
		return defender.sentence(defender.parse(done.out))
	except Exception as e:
		debuglog.error("defender", "Windows security's log could not be read", e)
		return ""


class _VisionEngine:
	"""The vision model, as the describing and overlay code uses it. The runtime starts it when needed."""

	def __init__(self, runtime):
		self._runtime = runtime

	@property
	def running(self):
		return self._runtime.engines[VISION].running

	@property
	def usingGpu(self):
		return self._runtime.engines[VISION].usingGpu

	def describe(self, jpegBytes, prompt, maxTokens, onText=None, cancel=None, system=None):
		return self._runtime.describe(jpegBytes, prompt, maxTokens, onText, cancel, system=system)

	def chat(self, messages, maxTokens, onText=None, cancel=None):
		return self._runtime.chat(VISION, messages, maxTokens, onText, cancel)

	def stop(self):
		self._runtime.stop(VISION)


_MARKDOWN = re.compile(r"\*\*|__|^#+\s*|`", re.MULTILINE)


def _clean(text):
	return " ".join(_MARKDOWN.sub("", text).split()).strip(" -")


class SentenceSpeaker:
	"""Speaks streamed text one sentence at a time, so speech starts before the model finishes (claw/sentences.py);
	or, with whole, all of it at once when the model has finished: the user's choice for a slow computer, where speech
	can stutter while the model writes (the setting "streamAnswers")."""

	def __init__(self, cancel, prefix="", onFirst=None, whole=False):
		"""onFirst() is called just before the first piece is spoken."""
		self._cancel = cancel
		self._prefix = prefix
		self._onFirst = onFirst
		self.spokeAnything = False
		self._pieces = sentences.Sentences(self._say, whole=whole)
		self.whole = self._pieces.whole

	def feed(self, delta):
		self._pieces.feed(delta)

	def flush(self):
		self._pieces.flush()

	def drop(self):
		"""Forget what was not spoken yet: the model is asked again from the start."""
		self._pieces.drop()

	def _say(self, text):
		text = _clean(text)
		if text and not self._cancel.is_set():
			if not self.spokeAnything:
				text = self._prefix + text
				if self._onFirst is not None:
					self._onFirst()
			self.spokeAnything = True
			_speak(text)
			return True
		return False


def _whole():
	"""Whether answers and descriptions are spoken whole when the model has finished, not a sentence at a time while it
	writes: the user's choice for a slow computer."""
	try:
		return not conf()["streamAnswers"]
	except Exception:
		return False


def _curtainBlockedMessage():
	# Translators: Reported when the screen curtain is on and VisionClaw cannot see through it.
	return _("The screen curtain is on and VisionClaw cannot see this. Please turn the screen curtain off "
		"with NVDA+Control+Escape and try again.")


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	scriptCategory = _("VisionClaw")

	def __init__(self):
		super().__init__()
		self.addonDir, self.dataDir = ADDON_DIR, DATA_DIR
		# What an older VisionClaw, or one that was removed, kept in NVDA's configuration folder comes in first.
		moved, problems = portable.moveIn(OLD_DATA_DIR, DATA_DIR)
		if host.LINUX:
			# What came inside the add-on, from a copy with everything in it. What this computer has already is kept.
			more, trouble = portable.moveIn(os.path.join(ADDON_DIR, portable.DATA), DATA_DIR, mine=False)
			moved, problems = moved + more, problems + trouble
		os.makedirs(DATA_DIR, exist_ok=True)
		# A portable copy carries the settings it was made with; an NVDA whose VisionClaw has no models chosen yet
		# takes them over, once.
		carried = self._takeCarriedSettings()
		# VisionClaw's own log, written whatever NVDA's logging level is. It stays on this computer.
		debuglog.start(os.path.join(DATA_DIR, "logs"), conf()["debugLog"])
		self._logStart()
		if moved:
			debuglog.log("start", f"Moved {moved} things from {OLD_DATA_DIR} into the data folder {DATA_DIR}.")
		for path, error in problems:
			debuglog.error("start", f"{path} could not be moved into the data folder; it is tried again at the next start", error)
		if carried:
			debuglog.log("start", f"Took over the settings that came with this copy: {sorted(carried)}")
		# Who the user is and how to answer them: told to the models with every answer and description. Read again
		# when NVDA switches to another configuration profile or reloads its configuration, so they always apply.
		applyPrompts()
		config.post_configProfileSwitch.register(applyPrompts)
		config.post_configReset.register(applyPrompts)
		# What the engines write about themselves is kept when either log is detailed. Each start begins the
		# file anew, so it stays small.
		debug = log.isEnabledFor(logging.DEBUG) or debuglog.detailed()
		logs = {
			VISION: os.path.join(DATA_DIR, "logs", "engine.log"), CODER: os.path.join(DATA_DIR, "logs", "coder.log"),
		} if debug else None
		self.models = catalog.Catalog(MODELS_DIR, VISIONMATE_DATA)
		# The engine the models run in: the newest build of llama.cpp on this computer, the one that came with VisionClaw
		# or one downloaded later, unless the user went back to an older one (engineupdate.py, claw/engines.py).
		if host.LINUX:
			from .onlinux import enginekeeper
			self.engines = enginekeeper.Keeper(self, ENGINE_DIR, DATA_DIR, conf)
		else:
			self.engines = engineupdate.Keeper(self, ENGINE_DIR, DATA_DIR, conf)
		try:
			engineDir, engineExtra, engineName = self.engines.start()
		except Exception as e:
			debuglog.error("engine", "Which engine to use could not be read; the one that came with VisionClaw is used", e)
			engineDir, engineExtra, engineName = ENGINE_DIR, [], ""
		self.engineDir = engineDir
		# The runtime is given the user's choices as a plain dictionary, so it needs nothing of NVDA's settings object.
		self.runtime = ModelRuntime(engineDir, self.models, _runtimeSettings, hardware.freeMemoryGb, logs)
		self.runtime.useEngine(engineDir, engineExtra, engineName)
		# Where a model starts on no choice, the engine in use is named, and an older one here is offered (S5).
		self.runtime.olderEngine = self.engines.olderName
		# The Janas-LLM engine, where the user got it (janasupdate.py): which is here, and what of it a stopped download left.
		if host.LINUX:
			from .onlinux import janaskeeper
			self.janas = janaskeeper.Keeper(self, DATA_DIR)
		else:
			self.janas = janasupdate.Keeper(self, DATA_DIR)
		try:
			self.janas.start()
		except Exception as e:
			debuglog.error("engine", "What there is of the Janas-LLM engine could not be read; llama.cpp is used", e)
		self._engine = _VisionEngine(self.runtime)
		# How fast the model answered, for the boxes "Tokens per second of the last answer" and for "how fast was the last
		# answer": the last answer of each kind, in memory only (claw/speed.py).
		self.speedsKept = speedWords.Kept()
		# What VisionClaw is busy with for the user, and a status update when it has been quiet too long: a large
		# model, or one that thinks a lot first, can take minutes (claw/busy.py). NVDA+Alt+P asks it at any time.
		self.board = busy.Board(_speak, lambda: busy.seconds(conf()["statusUpdates"]))
		clawui.board = self.board
		# The icons of the overlay being named: their job on the board, and how many are queued and done.
		self._iconStatus = None
		self._iconLock = threading.Lock()
		self._cancel = threading.Event()
		self._speakingCancel = None
		self._dataDialog = None
		self._engineSettings = _engineSettings()
		self._hasData = self.runtime.hasModel(VISION)
		# Asking VisionClaw: the tools the models use, what they have learned, and the task that is running.
		self.clawScreen = nvdatools.Screen(self)
		self.knowledge = Knowledge()
		self.knowledge.addSource("userGuide", nvdatools.userGuideSections)
		# The developer guides, if the user had them downloaded. Read from this computer; nothing goes online here.
		self.guidesDir = os.path.join(DATA_DIR, "guides")
		self.knowledge.addSource(guides.SOURCE, lambda: guides.load(self.guidesDir))
		# The same guides as single facts, for the model that writes an add-on (claw/guides.py).
		self.devGuides = guides.Guides(self.guidesDir)
		# Free material that teaches NVDA, downloaded when the user asked for it (claw/training.py). Its
		# passages are asked through asktools, each only about what its page is about.
		self.trainingDir = os.path.join(DATA_DIR, "training")
		self.knowledge.addSource(training.SOURCE, lambda: training.load(self.trainingDir))
		# NVDA's own help and the help of the add-ons, kept as Markdown files (claw/helpfiles.py).
		self.helpDir = os.path.join(DATA_DIR, "help")
		# What VisionClaw learned about programs from the internet, when asked to: one Markdown file each.
		self.appNotes = learn.Notes(os.path.join(DATA_DIR, "notes"))
		self.memory = Memory(os.path.join(DATA_DIR, "lessons.json"))
		# What the user asked VisionClaw to remember, as Markdown files they can read, change and delete.
		self.memories = Memories(os.path.join(DATA_DIR, "memories"))
		# The user's own documents, looked things up in with NVDA, the program, its window and Windows.
		self.library = Library(os.path.join(DATA_DIR, "library"))
		self.library.prepare()
		self.driverNotes = drivers.DriverNotes(os.path.join(DATA_DIR, "drivers.json"))
		# Every setting VisionClaw changes is written down, so that it can be put back.
		self.changes = ChangeLog(os.path.join(DATA_DIR, "changes.json"))
		# Who puts back a recorded change that is no setting of NVDA and is made by a part of VisionClaw added later,
		# by how the change begins (claw/changes.py: PS, LEARN): {kind: function(plugin, change, confirm)}. Empty
		# until such a part says how; the tool undo_change asks here.
		self.undoers = {}
		# PowerShell runs: their history, the copies of files a script changed, a script's work folder, all in the
		# data folder. Made here and tidied; nothing is run (powershelltools.py).
		from . import powershelltools
		powershelltools.startUp(self)
		# The tools VisionClaw knows about and the list of what it downloaded (data/tools/tools.json). Nothing is
		# run, downloaded or looked for here (tooltools.py).
		from . import tooltools
		tooltools.startUp(self)
		from . import taketools
		taketools.startUp(self)
		# The native helpers that came with VisionClaw and those built here, in the same list (nativetools.py).
		# Nothing is run, built or looked for here.
		from . import nativetools
		nativetools.startUp(self)
		# Goose, where the user had it set up: only what is kept about it is read, and the address of VisionClaw's model
		# that Goose's settings name is opened again, for this computer only. Goose is not started (goosebridge.py).
		from . import goosebridge
		goosebridge.startUp(self)
		# How and when VisionClaw does a kind of job: its own skills, and the user's in a folder of their own.
		self.skills = Skills(os.path.join(DATA_DIR, "skills"), recipes=set(RECIPES))
		# Which program is which kind of program: VisionClaw's own table and the user's additions (claw/scope.py).
		from .claw import scope as scopeModule
		self.appTypes = scopeModule.AppTable(os.path.join(DATA_DIR, scopeModule.TABLE))
		# What a skill needs is looked for with the tools VisionClaw knows about (claw/toolpacks.py): only looking.
		self.skills.tools = lambda: tooltools.toolsFor(self)
		# A skill marked as a last resort is chosen only where the last-resort gate is open: the user's own words ask
		# for a native helper, or every simpler way was tried for the program in front (claw/lastresort.py).
		self.skills.lastResort = self._lastResortOpen
		# Chains of skills: VisionClaw's own and the user's in a folder of their own (claw/skillchain.py). What they
		# may name (the tools, the abilities, the skills) is handed over once the tools are made.
		from .claw import skillchain
		self.chains = skillchain.Chains(os.path.join(DATA_DIR, "chains"), recipes=set(RECIPES))
		self.helpers = helpers.Helpers(self, DATA_DIR)
		# The words VisionClaw understands: its own lines, and the user's own words in understanding.md
		# (claw/understand.py).
		self.understanding = understand.Grammar(DATA_DIR)
		# Words typed in a hurry or heard wrongly are read as the words that were meant (claw/spelling.py): Windows' own
		# spell checker on this computer says which words are real words, so that none is "corrected", and NVDA's own
		# help and the user's skills add words VisionClaw knows (spellingtools.py). Nothing goes online.
		from . import spellingtools
		spellingtools.setUp(self, DATA_DIR)
		# The same grammar for every orchestrator: the add-on writer and the questions about a picture read with it too,
		# with lines of their own (understand.current).
		understand.use(self.understanding)
		# The work sheets of requests, deleted when each request ends; any left over from a request that NVDA closed
		# in the middle of are deleted now (claw/worksheet.py).
		self.workDir = os.path.join(DATA_DIR, worksheet.FOLDER)
		self.meaningDir = os.path.join(DATA_DIR, "meaning")
		try:
			worksheet.clean(self.workDir)
		except Exception as e:
			debuglog.error("worksheet", "Work sheets left over could not be deleted", e)
		# The folders of old documents that LibreOffice was turning into the new format when NVDA closed: only VisionClaw's
		# own, by their prefix (claw/documents/convert.py).
		try:
			from .claw.documents import convert as documentConvert
			documentConvert.clean(self.workDir)
		except Exception as e:
			debuglog.error("documents", "Conversions left over could not be deleted", e)
		# The same for the pictures of PDF pages Windows' renderer was making for the chat (claw/documents/render.py).
		try:
			from .claw.documents import render as documentRender
			documentRender.clean(self.workDir)
		except Exception as e:
			debuglog.error("documents", "Pictures of pages left over could not be deleted", e)
		# And the copies of a document's states while the chat made its accessibility fixes (claw/chataccess.py).
		try:
			from .claw import chataccess
			chataccess.clean(self.workDir)
		except Exception as e:
			debuglog.error("documents", "Accessibility fixes left over could not be deleted", e)
		# And the working copy of a document while the chat proofread it (claw/chatproof.py).
		try:
			from .claw import chatproof
			chatproof.clean(self.workDir)
		except Exception as e:
			debuglog.error("documents", "A proofread left over could not be deleted", e)
		# And the sound a recording was turned into for the speech model (transcriber.py, Group 8b, idea 9).
		try:
			from . import transcriber
			transcriber.clean(self.workDir)
		except Exception as e:
			debuglog.error("documents", "A recording's sound left over could not be deleted", e)
		# And the copies of files kept for "undo that" in a private chat that NVDA closed in the middle of
		# (claw/chatprivate.py, Group 8b, idea 19): only the folders that carry its mark.
		try:
			from .claw import chatprivate
			chatprivate.clean(DATA_DIR)
		except Exception as e:
			debuglog.error("documents", "What a private chat left could not be deleted", e)
		# Scratchpads: Markdown files on which VisionClaw and its models write down what they find and learn, and look
		# it up again: a task the user works on over several requests, what was learned in each program and website, and
		# the last descriptions (claw/scratchpad.py). In the data folder, so they go with the user into a portable copy.
		self.pads = scratchpad.Pads(os.path.join(DATA_DIR, scratchpad.FOLDER))
		# What VisionClaw found out about how one program is worked: how its mouse is moved, and whether it
		# takes touch. Plain data, kept between sessions.
		self.appWays = direct.AppWays(os.path.join(DATA_DIR, "appways.json"))
		self.pointerMode = mousetools.PointerMode(self)
		# A game controller, noticed when it is connected; in controller mode it works the mouse pointer.
		self.controller = padtools.Controller(self, lambda: conf()["controller"])
		# Newer versions of VisionClaw itself. Looks by itself only if the user chose that in the settings.
		self.updater = updater.Updater(self, DATA_DIR, conf)
		self.updater.startLater()
		# A newer engine, likewise only if the user chose the daily look; found by itself, it is only said.
		self.engines.startLater()
		# The engine tuned for this computer: after an update, when asked, and while the user is away (enginetune.py).
		self.tuner = enginetune.Tuner(self, DATA_DIR, conf)
		self.runtime.tuned, self.runtime.untuned, self.runtime.giveWay = self.tuner.settingFor, self.tuner.failed, self.tuner.giveWay
		self.tuner.start()
		self.controlKeys = controlkeys.ControlKeys(self)
		self.controller.start()
		# Asking by voice, with a speech model on this computer (claw/voice.py, voiceinput.py, voiceui.py).
		self.voice = voiceui.Voice(self, self.engineDir, DATA_DIR, lambda: conf()["speechModel"])
		self.clawTask = None
		self._askDialog = None
		# The VisionClaw chat (chatui.py, chattools.py): its window, and the conversation, which stays while NVDA runs.
		self._chatDialog = None
		self.chatSession = None
		# The window that was in front when the chat was last opened or brought to the front with its key, not one of NVDA's
		# or VisionClaw's own: where a request about "this window" made in the chat is done (Phase 6).
		self._chatWindowBefore = None
		# The web page or document the user was in when the chat was opened (Group 8b, idea 8): only its object, kept so that
		# "discuss this page" can read it through NVDA; nothing of it is read before the user asks.
		self._chatFront = None
		# The corrections of VisionClaw's own code the user said yes to, put in place again (diagnosetools.py). Before the
		# tools are made, so that a corrected function is the one they use.
		from . import diagnosetools
		diagnosetools.startUp(self)
		# What VisionClaw learns by itself, in the folder "learned" of the data: nothing is read or written yet
		# (learnedtools.py, claw/curator.py).
		from . import learnedtools
		learnedtools.startUp(self, DATA_DIR)
		registry = nvdatools.build(self)
		# Earlier versions learned from searches that happened to find something; those lessons misled.
		searching = tuple(f"Tool {name}:" for name in registry.names() if registry.get(name).looks)
		self.memory.forget(lambda text: text.startswith(searching))
		self.orchestrator = Orchestrator(self.runtime, registry, self.clawAsk, self._clawSituation, self.memory)
		self.orchestrator.stepwise = lambda: config.conf["visionClaw"]["oneAtATime"]
		self.orchestrator.memories = self.memories
		self.orchestrator.program = lambda: nvdatools.onMain(asktools.programNow)["app"]
		self.orchestrator.remembering = memorytools.when
		self.orchestrator.skills = self.skills
		# Whether a job only looks, from its tools as they are: for what a skill says of its own risk.
		self.skills.looks = lambda recipe: planner.onlyLooks(recipe, registry)
		# Where the user is, for the scope of skills, and what is done where a skill needs a tool that is not here.
		self.orchestrator.here = self._clawWhere
		self.orchestrator.skillSetup = self._skillSetup
		# The chains: a chain file is checked against the tools as they are, the PowerShell abilities and the skills.
		self.chains.registry, self.chains.skills = registry, self.skills
		self.chains.abilities = getattr(self, "psAbilities", None)
		self.chains.recipes = set(planner.available(registry))
		self.orchestrator.chains = self.chains
		self.orchestrator.abilities = self.chains.abilities
		self.orchestrator.chainAsk = lambda: conf()["chainAsk"]
		# A request no ready-made job fits is worked out step by step (claw/universal.py), unless the user turned it off.
		self.orchestrator.workLevel = lambda: conf()["workAsk"]
		# Learning and recalling by itself: the curator and the recall facade are handed the stores, the gate is
		# given where the user is, and the learned instructions become a third layer of the prompts.
		learnedtools.wire(self, nvdatools.onMain)
		# The skills by where they apply, as a file the user can open; written again when the skills change.
		self.skills.onChange = self.skills.writeIndex
		try:
			self.skills.writeIndex()
		except Exception as e:
			debuglog.error("skills", "The file of skills by where they apply could not be written at the start", e)
		# How requests were done well on this computer, as data, for planning the next ones (claw/planning.py).
		self.orchestrator.plans = planning.Plans(os.path.join(DATA_DIR, "plans.json"))
		# How requests went with each model on this computer: the user's own review of a model (claw/advice.py).
		self.orchestrator.outcomes = planning.Outcomes(os.path.join(DATA_DIR, "models-went.json"))
		self.orchestrator.facts = self._clawFacts
		# How many changes were put on the list of changes: another way is tried by itself only where a failed step put
		# nothing there (claw/tries.py).
		self.orchestrator.changesMade = lambda: self.changes.made
		self.orchestrator.understanding = self.understanding
		# The names of where the user is, whose words count as known when a request typed in a hurry is read.
		self.orchestrator.wordsHere = lambda: spellingtools.wordsHere(self)
		# The window in front, read only for a request to go somewhere, open or show something: what it names there
		# comes first (claw/infront.py; the owner, 2026-11-25).
		self.orchestrator.thingsHere = lambda: spellingtools.thingsHere(self)
		self.orchestrator.workFolder = self.workDir
		# Whether a request's answer is spoken a sentence at a time while the model writes it (claw/orchestrator.py).
		self.orchestrator.streaming = lambda: not _whole()
		# The scratchpads, whether the models write down and learn on the fly, and the program or website the user is in.
		self.orchestrator.pads = self.pads
		self.orchestrator.learning = lambda: conf()["scratchpads"]
		self.orchestrator.subject = lambda: nvdatools.onMain(scratchtools.subjectNow)
		# Telling the user, once, what can be downloaded for them (claw/offers.py).
		self.offers = offers.Offers(os.path.join(DATA_DIR, "offered.json"))
		self.orchestrator.offer = lambda request, recipes: (
			self._nativeOffer() or self.offers.next(request, recipes, self.downloadState()) or self._unusedTools(recipes))
		# A fault inside VisionClaw's own code that came back at the same place: one sentence after the answer on how to
		# have it looked at, once for that fault and at most once a day; nothing read or corrected by itself
		# (claw/diagnose.py, Faults; the owner, 2026-12-04).
		from .claw import diagnose as diagnoseModule
		self.orchestrator.faults = diagnoseModule.Faults(os.path.join(DATA_DIR, diagnoseModule.FOLDER),
			os.path.dirname(os.path.abspath(__file__)))
		# When a request has ended: how each simpler way went for the program in front is written into its access
		# notes, and where every one was tried and none helped, a native helper is offered in one sentence, once.
		self.orchestrator.ended = self._requestEnded
		wx.CallLater(2000, self.helpers.loadEnabled)
		# When the user lets VisionClaw pick the model for each job, the everyday pick, made off NVDA's main thread:
		# finding the graphics cards runs the engine once (claw/modelpick.py).
		self.lastPick = None
		wx.CallLater(2500, lambda: threading.Thread(
			target=self._pickModels, args=(None,), name="visionClaw-pick", daemon=True).start())
		self._autoCache = collections.OrderedDict()
		self._autoGeneration = 0
		self._repeats = autodescribe.RepeatTracker()
		# Freeing memory when idle: how many descriptions are running, and when the last one ended.
		self._useLock = threading.Lock()
		self._busy = 0
		self._lastUse = time.monotonic()
		self._stopped = threading.Event()
		# NVDA's own log, read while VisionClaw works on a request, and watched for errors where the user wants that
		# (nvdalogfeed.py, claw/skilllog.py, docs/PLAN-nvda-log.md). The watch ends when NVDA closes (_stopped).
		from . import nvdalogfeed
		self.nvdaLogFeed = nvdalogfeed.Feed(lambda: conf()["useNvdaLog"], lambda: conf()["nvdaLogWatch"], _speak,
			self._stopped, lambda: self.voice.listening())
		self.orchestrator.nvdaLog = self.nvdaLogFeed
		self.nvdaLogFeed.startWatch()
		# Another window of a program the user asked VisionClaw to make accessible is learned when the user moves there
		# and stays a moment (appaccesstools.py): NVDA's facts only, no model, and nothing is made without a yes.
		from . import appaccesstools
		self.programFollower = appaccesstools.Follower(self, _speak, self._stopped)
		# Accessibility trouble noticed where the user stays, and help offered in one sentence; NVDA+Alt+Y takes it.
		from . import helpoffer
		self.helpOffers = helpoffer.HelpOffers(self, DATA_DIR, _speak)
		# The model that chooses is told, in one sentence, when the user is in such a program (orchestrator._context).
		# And when the user is in a program whose windows VisionClaw has learned the layout of (windowlearntools.py).
		from . import windowlearntools
		self.orchestrator.programMap = lambda: " ".join(part for part in (
			appaccesstools.contextText(self), windowlearntools.contextText(self)) if part)
		# The lines of that window's learned layout about the thing a step names (only while worksheet.LAYOUT_ON).
		self.orchestrator.layoutLines = lambda query: windowlearntools.stepLines(self, query)
		# A chain that runs is a job on the board of what VisionClaw is busy with (busy.CHAIN).
		self.orchestrator.board = self.board
		# Where the user is at the start and the end of a request, so that they are told where they ended up
		# (claw/landing.py, gototools.spot).
		from . import gototools
		self.orchestrator.spot = lambda count=True: gototools.settled(lambda: nvdatools.onMain(lambda: gototools.spot(count), timeout=5))
		# What Windows security did to a file VisionClaw's work opened, read at the end of a request (claw/defender.py).
		self.orchestrator.security = securitySince
		# True after the memory was given back because Windows ran low.
		self._freedForMemory = False
		self.labels = labels.LabelStore(os.path.join(DATA_DIR, "labels.json"))
		# Object names: objects without a name, or with a vague one, named by the model that sees wherever the user
		# moves (nametools.py, claw/naming.py).
		self.namer = nametools.Namer(
			# Translators: How a name the model is not sure of is said. {name} is the name, such as "Play".
			self, _speak, lambda: conf()["iconLabeler"], probably=_("probably {name}"), onWay=_nameOnTheWay)
		config.post_configProfileSwitch.register(self.namer.refresh)
		self._focusGeneration = 0
		# Background work: naming icons for the overlay and describing images ahead of the reader.
		self._background = collections.deque()
		self._backgroundWake = threading.Event()
		self._backgroundCancel = threading.Event()
		self._backgroundKeys = set()
		self._backgroundKey = None
		# (app, icon key) of icons waiting to be named, so a live overlay does not ask twice.
		self._iconsQueued = set()
		self._lastRequest = 0
		# (time, picture, screen) of the last quick description, for a second press.
		self._lastQuick = None
		self._overlayRefreshPending = False
		# While the overlay is open for a window, it opens again after clicks and focus changes in that window.
		self._overlayWindow = None
		self._overlayItem = None
		# Until this time, the overlay follows a click into whatever window comes to the front.
		self._overlayFollowUntil = 0
		self._overlayDoc = None
		# WinZapp photos: descriptions kept by message, the photo being fetched, and the last photo for a second press.
		self.chatPhotos = winzapp.DescriptionStore(os.path.join(DATA_DIR, "winzapp.json"))
		self._chatFetch = None
		self._chatPhoto = None
		# While a photo is fetched, the viewer WinZapp opens and WinZapp getting the focus back are not announced.
		self._quietUntil = 0
		self._quietFocus = None
		self._quietTop = None
		# The viewer photo last described automatically, so moving inside the viewer does not repeat it.
		self._viewerShown = None
		# Full-size photo searches; only the newest one is described.
		self._originalRequest = 0
		from .settings import VisionClawPanel
		self._panelClass = VisionClawPanel
		VisionClawPanel.plugin = self
		gui.settingsDialogs.NVDASettingsDialog.categoryClasses.append(VisionClawPanel)
		speechExtensions.pre_speechCanceled.register(self._onSpeechCanceled)
		# NVDA has no event for "browse mode reached an image", so watch what it reads.
		self._origSpeakTextInfo = speech.speakTextInfo
		speech.speakTextInfo = self._speakTextInfo
		if self._dataReady():
			if conf()["preload"]:
				self._startEngineInBackground()
		else:
			wx.CallLater(3000, self.showDataDialog)
		threading.Thread(target=self._unloadWhenIdle, name="visionClaw-idle", daemon=True).start()
		threading.Thread(target=self._backgroundLoop, name="visionClaw-background", daemon=True).start()

	def _logStart(self):
		"""The first entry of a session: what is running, so that a log read later says what it was made with."""
		try:
			import sys
			import buildVersion
			c = conf()
			settings = {key: c[key] for key in confspec}
			debuglog.log("start", (
				f"VisionClaw {_addonVersion()} started in {host.words("NVDA")} {_safeText(lambda: buildVersion.version)} on "
				f"{asktools.systemName()}, Python {sys.version.split()[0]}.\n"
				f"Settings: {settings}\n"
				f"Data folder: {DATA_DIR}\n"
				f"Log level: {debuglog.level()}. This log stays on this computer; VisionClaw sends it nowhere."))
		except Exception:
			log.debugWarning("VisionClaw: the first log entry could not be written", exc_info=True)

	def _takeCarriedSettings(self):
		"""The settings that came with a portable copy, taken over when no model is chosen here yet."""
		try:
			c = conf()
			carried = portable.takeSettings(DATA_DIR, {key: c[key] for key in confspec})
		except Exception:
			log.debugWarning("VisionClaw: the carried settings could not be read", exc_info=True)
			return None
		taken = {}
		for key, value in (carried or {}).items():
			try:
				c[key] = value
				taken[key] = value
			except Exception:
				log.debugWarning(f"VisionClaw: the carried setting {key} could not be taken over", exc_info=True)
		return taken

	def showPortable(self, parent=None):
		"""The window that makes a portable copy of VisionClaw with everything in it (portableui.py)."""
		from . import portableui
		portableui.show(self, parent)

	def portableSettings(self):
		"""The VisionClaw settings that a portable copy carries."""
		c = conf()
		return {key: c[key] for key in confspec}

	def downloadState(self):
		"""What of the things VisionClaw can download is on this computer already (claw/offers.py)."""
		return {
			"devGuide": self.devGuides.has("nvda-developer-guide"),
			"addonGuide": self.devGuides.has("nvda-addon-development-guide"),
			"training": training.here(self.trainingDir),
			"speech": self.voice.ready(),
			"tools": self._toolsHere(),
			"meaning": meaning.Store(self.meaningDir).installed(meaning.MODEL),
			"engine": self.engines.using() if getattr(self, "engines", None) is not None else None,
			"ffmpeg": bool(self.engines.ffmpegs()) if getattr(self, "engines", None) is not None else False,
			"layout": self._layoutKnown(),
		}

	def _layoutKnown(self):
		"""Whether VisionClaw has learned how the window in front is laid out: True, False, or None where that cannot be
		told, and then nothing is offered (claw/offers.py). Never a fault."""
		try:
			from . import windowlearntools
			place = nvdatools.onMain(windowlearntools.Place, self, timeout=5)
			if not (place.program or place.site) or place.program == "nvda":
				return None
			known = windowlearntools.layouts(self).known(place.program, place.site)
			return any(windowlearn.identKey(entry[3]) == windowlearn.identKey(place.ident) for entry in known)
		except Exception:
			return None

	def _lastResortOpen(self, skill, request, where):
		"""Whether a skill marked as a last resort may be chosen (claw/lastresort.py). Plain code; never a fault."""
		try:
			from . import nativetools
			from .claw import lastresort
			if lastresort.asked(request):
				return True
			program = str((where or {}).get("app") or "") if isinstance(where, dict) else ""
			return lastresort.opens(skill, request, nativetools.triedFor(self, program))
		except Exception:
			return False

	def _requestEnded(self, task):
		"""After a request: what was tried for the program in front is kept, and a native helper may be offered."""
		from . import guidetools, nativetools
		program = nvdatools.onMain(lambda: guidetools.inFront()[0], timeout=5)
		if not program or program.lower() in guidetools.OWN_APPS:
			return
		nativetools.keepTried(self, program, getattr(task, "steps", None) or ())
		self._nativeOfferText = nativetools.offerFor(self, task, program)

	def _nativeOffer(self):
		"""The sentence that offers a native helper, said once where every simpler way was tried; else ""."""
		said, self._nativeOfferText = getattr(self, "_nativeOfferText", ""), ""
		return said

	def _unusedTools(self, recipes):
		"""One sentence, said once, that offers tools for removal which VisionClaw installed and which were not used for
		a long time (claw/toolpacks.Tools.unused); "" after a request that was itself about downloads. Never removes."""
		try:
			if set(recipes or ()) & offers.ABOUT_DOWNLOADS:
				return ""
			said = self.tools.unused()
			if not said and getattr(self, "native", None) is not None:
				# A native helper that was built on this computer and not used for a long time (claw/native.py).
				said = self.native.unused()
			return said
		except Exception:
			return ""

	def _toolsHere(self):
		"""Whether the tools VisionClaw can download are on this computer already; False where that cannot be found out."""
		try:
			from .claw import toolpacks
			return all(self.tools.present(entry) for entry in toolpacks.CATALOG)
		except Exception:
			return False

	def useEngine(self, engineDir, extraArgs=(), name=""):
		"""Run the models, and asking by voice, with the engine in this folder from now on (engineupdate.py). Running
		engines are stopped once no answer is being written; they start with the new one when they are next needed."""
		self.engineDir = engineDir
		self.runtime.useEngine(engineDir, extraArgs, name)
		voice = getattr(self, "voice", None)
		if voice is not None and getattr(voice, "ears", None) is not None:
			voice.ears.useDir(engineDir)

	def showDownloads(self):
		"""Show what VisionClaw can download for the user, in a window that is read line by line."""
		# Translators: Title of the window that says what VisionClaw can download for the user.
		ui.browseableMessage(offers.overview(self.downloadState()), _("What VisionClaw can download for you"))

	def showTools(self):
		"""Say which tools VisionClaw downloaded, what is on this computer and how much room it takes, in a window
		whose text is read line by line, with a list of the tools VisionClaw installed and a button that removes the
		chosen one after a question (toolsui.py). Nothing is downloaded here."""
		from . import toolsui
		toolsui.show(self)

	def openLog(self):
		"""Open VisionClaw's log in the program Windows uses for text files."""
		path = debuglog.path()
		if not debuglog.on() or not path or not os.path.isfile(path):
			# Translators: Reported when the log is asked for and there is none.
			ui.message(_("VisionClaw's log is switched off or still empty."))
			return
		try:
			host.startfile(path)
		except OSError as e:
			if not host.LINUX:
				raise
			ui.message(str(e))

	def terminate(self):
		debuglog.log("start", host.words("VisionClaw is closing with NVDA."))
		self.board.close()
		self._stopped.set()
		if getattr(self, "programFollower", None) is not None:
			self.programFollower.terminate()
		self._cancel.set()
		self._backgroundCancel.set()
		self._backgroundWake.set()
		self.labels.save()
		self.namer.terminate()
		config.post_configProfileSwitch.unregister(self.namer.refresh)
		if speech.speakTextInfo == self._speakTextInfo:
			speech.speakTextInfo = self._origSpeakTextInfo
		speechExtensions.pre_speechCanceled.unregister(self._onSpeechCanceled)
		config.post_configProfileSwitch.unregister(applyPrompts)
		config.post_configReset.unregister(applyPrompts)
		if self.clawTask is not None:
			self.clawTask.stop()
		if self.chatSession is not None:
			self.chatSession.stop()
			if self.chatSession.private:
				# NVDA closes with a private chat open: it is forgotten as when its window closes (claw/chatprivate.py).
				self.chatSession.leavePrivate()
		if getattr(self, "_debugTask", None) is not None:
			self._debugTask.stop()
		self.controller.stop()
		self.voice.terminate()
		self.pointerMode.stop(say=False)
		touchinput.close()
		self.updater.stop()
		self.engines.stop()
		self.tuner.close()
		self.goose.close()
		self.controlKeys.stop(say=False)
		self.helpers.terminate()
		self.runtime.stop()
		try:
			gui.settingsDialogs.NVDASettingsDialog.categoryClasses.remove(self._panelClass)
		except ValueError:
			pass
		super().terminate()

	# --- Engine ---

	def _dataReady(self):
		# Cached: this is checked every time NVDA reads a line while automatic descriptions are on.
		return self._hasData

	def _ensureEngine(self):
		# The runtime picks the backend: the dedicated graphics card, then Vulkan, then the processor.
		self.runtime.ensure(VISION)

	def _startEngineInBackground(self):
		def run():
			try:
				self._ensureEngine()
			except EngineError:
				log.error("VisionClaw: could not start the engine", exc_info=True)

		threading.Thread(target=run, name="visionClaw-preload", daemon=True).start()

	def _unloadWhenIdle(self):
		"""Gives the memory back when Windows runs low, or after a while unused if the user did not ask
		VisionClaw to stay ready. Gets ready again once memory is free, if it should stay ready."""
		while not self._stopped.wait(IDLE_CHECK_SECONDS):
			if self.clawTask is None or self.clawTask.finished:
				self.runtime.unloadIdle(CODER, CODER_IDLE_SECONDS)
				self.runtime.unloadIdle(EYES, CODER_IDLE_SECONDS)
				self.runtime.moveBack(IDLE_CHECK_SECONDS)
			try:
				free = hardware.freeMemoryGb()
			except Exception:
				free = None
			with self._useLock:
				if self._busy:
					continue
				idle = time.monotonic() - self._lastUse
				if not self._engine.running:
					if (self._freedForMemory and conf()["preload"] and free is not None and free >= RELOAD_MEMORY_GB
							and self._dataReady()):
						self._freedForMemory = False
						log.debug("VisionClaw: memory is free again, getting ready")
						self._startEngineInBackground()
					continue
				if free is not None and free < LOW_MEMORY_GB and idle >= LOW_MEMORY_IDLE_SECONDS:
					log.debug(f"VisionClaw: freeing memory, only {free:.1f} GB left")
					self._freedForMemory = True
					self._engine.stop()
				elif not conf()["preload"] and idle >= NO_PRELOAD_IDLE_SECONDS:
					log.debug("VisionClaw: freeing memory after 10 idle minutes")
					self._engine.stop()

	def onSettingsSaved(self):
		debuglog.setLevel(conf()["debugLog"])
		applyPrompts()
		self.namer.refresh()
		debuglog.log("start", f"Settings saved: { {key: conf()[key] for key in confspec} }")
		self.runtime.resetFailures()
		self._hasData = self.runtime.hasModel(VISION)
		if not self._dataReady():
			return
		# A different graphics choice or model takes effect by starting the engines again. Any other setting leaves a model that
		# is answering alone (found inside NVDA on 2026-12-22: saving another setting stopped the model in the middle of Goose's work).
		engine = _engineSettings()
		if engine != self._engineSettings:
			self._engineSettings = engine
			self.runtime.stop()
		if conf()["preload"]:
			self._startEngineInBackground()

	def _onDataInstalled(self):
		self._hasData = self.runtime.hasModel(VISION)
		self._autoCache.clear()
		self._engineSettings = _engineSettings()
		self.runtime.stop()  # another model may have been chosen
		if self._dataReady() and conf()["preload"]:
			self._startEngineInBackground()

	def modelsChanged(self):
		"""Other models or another engine were chosen outside the models window (janasupdate.py): they start with the next
		request. Called from a thread of its own."""
		wx.CallAfter(self._onDataInstalled)

	def devicesText(self):
		"""The graphics chips the engine can use, for the settings panel."""
		devices = self.runtime.devices()
		if not devices:
			# Translators: Shown in settings when no graphics chip can be used.
			return _("none; the processor will be used")
		return "; ".join(
			# Translators: A graphics chip in settings. {name} is its name, {kind} dedicated or built-in.
			_("{name} ({kind})").format(name=d.name, kind=_("dedicated") if d.dedicated else _("built-in"))
			for d in devices
		)

	# --- Models window ---

	def showDataDialog(self, *args):
		if self._dataDialog:
			self._dataDialog.Raise()
			return
		devices = self.runtime.devices()
		dedicated = max((d.totalMb for d in devices if d.dedicated), default=0)
		memory = hardware.memoryGb()
		suggested = {role: catalog.recommend(role, memory, dedicated) for role in (VISION, CODER)}
		notes = list(hardware.warnings())
		if any(a.name == "visionMate" and not a.isDisabled for a in addonHandler.getAvailableAddons()):
			# Translators: Shown in the models window when the VisionMate add-on is also installed.
			notes.append(_(
				"The VisionMate add-on is also installed. VisionClaw has the same commands as VisionMate and uses the "
				"same keys for them. Both add-ons can stay enabled if their commands have different keys: change them in "
				"NVDA's Input gestures dialog, as the help explains."
			))
		if conf()["modelPick"] == modelpick.AUTO:
			# So that a choice made here is not wondered about: another setting decides what the chosen models do.
			own = self.ownCoder()
			notes.append(modelpick.settingText(modelpick.AUTO, modelpick.name(own) if own else ""))
		here = None
		try:
			# What VisionClaw found about this computer, for the speed each model would have here and the question before
			# one that is too heavy (claw/fitcheck.py). Only read; a fact that cannot be found out is left unknown.
			free, kind, drive = hardware.diskFacts(self.models.modelsDir)
			here = fitcheck.machine(memory, devices, conf()["backend"], free, kind, drive)
			notes.append(fitcheck.machineText(here))
		except Exception:
			log.debugWarning("VisionClaw: the facts of this computer for the models window could not be read", exc_info=True)
		self._dataDialog = dialogs.ModelsDialog(
			gui.mainFrame, self.models, conf(), suggested, self._onDataInstalled, notes, self._offerCleanup,
			machine=lambda: (dedicated, memory), here=here, bestFit=lambda: bestfitui.ask(self),
			janasHere=lambda: self.janas.using() is not None)
		dialogs.show(self._dataDialog)

	# --- The models on this computer ---

	def modelsOnDisk(self):
		"""(the stored models, which of them is in use for each role as {role: key})."""
		inUse = {}
		for role in (VISION, CODER):
			entry = self.runtime.entry(role)
			if entry is not None:
				inUse[role] = catalog.storeKey(entry)
		return self.models.stored(), inUse

	def modelsSummary(self):
		return dialogs.modelsSummary(*self.modelsOnDisk())

	def removeModels(self, keys):
		"""Remove stored models from the disk. Returns the bytes freed. The engines are stopped first, because
		Windows cannot delete a file an engine has open."""
		if self.clawTask is not None and not self.clawTask.finished:
			# Translators: Reported when models are to be removed while a request is being worked on.
			raise RuntimeError(_("VisionClaw is working on a request. Stop it first with NVDA+Alt+X."))
		self._cancel.set()
		self._backgroundCancel.set()
		self.runtime.stop()
		freed = 0
		try:
			for key in keys:
				freed += self.models.removeStored(key)
		finally:
			c = conf()
			for name in ("visionModel", "coderModel"):
				entry = self.models.get(c[name]) if c[name] else None
				if c[name] and (entry is None or not self.models.isInstalled(entry)):
					c[name] = ""  # the chosen model is gone; another stored one is used, if there is one
			self._hasData = self.runtime.hasModel(VISION)
			self._autoCache.clear()
			debuglog.log("models", f"Stored models removed from the disk at the user's word: {list(keys)}, "
				f"{freed} bytes freed. Chosen now: {c['visionModel'] or 'none'} and {c['coderModel'] or 'none'}.")
			if self._dataReady() and conf()["preload"]:
				self._startEngineInBackground()
		return freed

	def showAnswers(self, parent=None):
		"""The window where the user reads and changes how VisionClaw answers (claw/prompts.py)."""
		if getattr(self, "_answersDialog", None):
			try:
				self._answersDialog.Raise()
				return
			except RuntimeError:
				pass  # it was closed
		c = conf()
		names = [
			# Translators: Names of the instructions in the window "How VisionClaw answers".
			("own", _("Your own instructions, for every answer, description and add-on")),
			("user", _("What VisionClaw is told about you")),
			("speaking", _("How answers are worded")),
			("seeing", _("What matters in a picture")),
			("addon", _("What add-ons written for you must be")),
			("quick", _("Quick description of a picture")),
			("detailed", _("Detailed description of a picture")),
			("brief", _("One-sentence description, for automatic descriptions")),
			("codeKey", _("Add-ons started with a key")),
			("codeAuto", _("Add-ons that work by themselves")),
			("codeProgram", _("Add-ons for one program or game")),
			("codeFocus", _("Add-ons that move the focus")),
			# Translators: One of the instructions the user can change: for add-ons that open a window.
			("codeWindow", _("Add-ons that open a window")),
			# Translators: One of the instructions the user can change: for add-ons that talk with a voice of their own.
			("codeVoice", _("Add-ons with a voice of their own")),
			("codeGuide", _("Add-ons written with lines from the developer guides")),
			("codePad", _("Add-ons written with lines from a program's scratchpad")),
			("codeLog", _("Add-ons written with the developer info NVDA logged about an object")),
			("devGuide", _("Answers taken from the developer guides")),
			("addonHelp", _("Answers about an installed add-on")),
			("trainingHelp", _("Answers taken from downloaded training material")),
			("padHelp", _("Answers taken from VisionClaw's scratchpads")),
			("nvdaLogHelp", _("Answers taken from NVDA's own log")),
			("programHelp", _("Answers about the windows of a program VisionClaw is making accessible")),
			# Translators: A label of a part of the instructions the user can rewrite, in "How VisionClaw answers".
			("layoutHelp", _("Answers about how a window VisionClaw learned is laid out")),
			# Translators: Labels of parts of the instructions the user can rewrite, in "How VisionClaw answers".
			("psHelp", _("Answers taken from what PowerShell says about its commands")),
			# Translators: A label of a part of the instructions the user can rewrite, in "How VisionClaw answers".
			("toolHelp", _("Answers taken from VisionClaw's notes on command-line tools")),
			# Translators: A label of a part of the instructions the user can rewrite, in "How VisionClaw answers".
			("nativeHelp", _("Answers taken from VisionClaw's notes on native helpers")),
			# Translators: Labels of parts of the instructions the user can rewrite, in "How VisionClaw answers".
			("chainHelp", _("Answers about VisionClaw's chains of steps")),
			("abilityHelp", _("Answers about what VisionClaw can do with a command")),
			("learnedHelp", _("Answers about what VisionClaw learned by itself")),
			("ps", _("PowerShell that a model writes: every script")),
			("psFiles", _("PowerShell for files and folders")),
			("psSettings", _("PowerShell for settings")),
			("psProcess", _("PowerShell for programs and services")),
			("psQuery", _("PowerShell that finds something out")),
			("psNvda", _("PowerShell about NVDA")),
			("psAddon", _("PowerShell about an add-on's files")),
			# Translators: A label of a part of the instructions the user can rewrite, in "How VisionClaw answers": what the
			# model for hard cases is told when it writes a native helper's lines.
			("nativeCode", _("The lines of a native helper, written by the model for hard cases")),
			# Translators: A label of a part of the instructions the user can rewrite, in "How VisionClaw answers": what the
			# model is told in the VisionClaw chat (NVDA+Alt+Q).
			("chatting", _("The VisionClaw chat")),
		]
		values = {part: prompts.part(part) if prompts.isCustom(part) else "" for part in prompts.PARTS}
		values["own"] = c["ownInstructions"]
		defaults = dict(prompts.DEFAULTS, own="")

		def onSave(values):
			c = conf()
			c["ownInstructions"] = prompts.oneLine(values.get("own"), prompts.OWN_CHARS)
			for part, key in PROMPT_KEYS.items():
				text = prompts.oneLine(values.get(part), prompts.partChars(part))
				# Empty, or VisionClaw's own wording: kept as "", so a newer VisionClaw's wording is used.
				c[key] = "" if text in ("", prompts.DEFAULTS[part], prompts.oneLine(prompts.DEFAULTS[part], prompts.partChars(part))) else text
			applyPrompts()
			debuglog.log("start", f"How VisionClaw answers was changed: own instructions {c['ownInstructions']!r}, "
				f"rewritten parts {prompts.customized()}")
			# Translators: Said after the user's changes to how VisionClaw answers were kept.
			ui.message(_("Kept. Every answer and description from now on follows these instructions."))

		def learnedLines():
			# The instructions for answers that VisionClaw learned by itself (claw/learned.py), as they are kept.
			curator = getattr(self, "curator", None)
			return [line.text for line in curator.lines.active()] if curator is not None else []

		def forgetLine(text):
			# One learned instruction taken away: through the curator where it wrote the line down, so that its list
			# is brought up to date; a line the user wrote into the file by hand is taken out of the file.
			curator = getattr(self, "curator", None)
			if curator is None:
				return False
			from .claw import learned
			items = [item for item in curator.journal.find(kind=learned.PROMPT) if " ".join(str(item.get("text", "")).split()) == " ".join(text.split())]
			if items:
				curator.forget(items)
			elif curator.lines.remove(text=text) is None:
				return False
			debuglog.log("learn", f"A learned instruction was forgotten in the window How VisionClaw answers: {text!r}")
			return True

		self._answersDialog = dialogs.AnswersDialog(
			parent or gui.mainFrame, names, values, defaults, onSave, learnedLines=learnedLines, forgetLine=forgetLine)
		dialogs.show(self._answersDialog)

	def showManageModels(self):
		if getattr(self, "_manageDialog", None):
			self._manageDialog.Raise()
			return
		self._manageDialog = dialogs.ManageModelsDialog(gui.mainFrame, self)
		dialogs.show(self._manageDialog)

	def showSkills(self, parent=None):
		"""The skills window: every skill, and buttons to make, change, turn off, delete and import them, and to
		open the folder of the user's skills."""
		if getattr(self, "_skillsDialog", None):
			self._skillsDialog.Raise()
			return
		from . import skillsui
		self._skillsDialog = skillsui.SkillsDialog(
			parent or gui.mainFrame, self.skills, where=self._clawWhere, abilities=getattr(self, "psAbilities", None),
			chains=getattr(self, "chains", None))
		dialogs.show(self._skillsDialog)

	def _offerCleanup(self, keep):
		"""After other models were chosen: offer to remove the ones that are no longer used. The user decides."""
		unused = [m for m in self.models.stored() if m["key"] not in keep and m["key"] != catalog.VISIONMATE_ID]
		if not unused:
			return
		# Translators: Asked after other models were chosen. {names} are the models no longer used, {size} gigabytes.
		question = _(
			"You no longer use: {names}. Remove them to free {size} GB of disk space? "
			"A removed model can be downloaded again at any time."
		).format(names=", ".join(m["name"] for m in unused), size=dialogs._gb(self.models.freedBy([m["key"] for m in unused])))
		gui.mainFrame.prePopup()
		try:
			# Translators: Title of the question about removing models that are no longer used.
			answer = gui.messageBox(question, _("Models no longer used"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION)
		finally:
			gui.mainFrame.postPopup()
		if answer != wx.YES:
			return
		try:
			freed = self.removeModels([m["key"] for m in unused])
		except (OSError, RuntimeError) as e:
			log.error("VisionClaw: could not remove unused models", exc_info=True)
			ui.message(_("The models could not be removed: {error}").format(error=e))
			return
		ui.message(_("Removed. {size} GB freed.").format(size=dialogs._gb(freed)))

	# --- Asking VisionClaw ---

	windowBox = staticmethod(_windowBox)

	def getScript(self, gesture):
		# An app helper's hotkey works only in its own program, and only if nothing else uses the key.
		# In pointer mode the arrow keys and a few others work the mouse pointer.
		# While a dial or slider is held, the arrow keys work it.
		script = super().getScript(gesture)
		if script is not None and host.LINUX:
			from .onlinux import heldkeys
			script = None if heldkeys.isMark(script) else script
		return (script or self.controlKeys.scriptFor(gesture) or self.pointerMode.scriptFor(gesture)
			or self.helpers.scriptFor(gesture))

	def clawAsk(self, question, choices):
		"""Ask the user to choose. Called from a task's thread. Returns the index, or None."""
		task = self.clawTask
		_sound("receive")
		debuglog.log("ask", f"Asking the user: {question} Choices: {choices}")
		# The window that was really in front before the question: the request goes on only once it is again.
		front = foregroundWindow()
		chosen = clawui.choose(question, choices, task.cancel if task is not None else None)
		debuglog.log("ask", f"The user chose: {choices[chosen] if chosen is not None and 0 <= chosen < len(choices) else chosen}")
		self._questionGone(task, front)
		# Every question, also one a tool asks, is written down on the request with what was chosen: the evidence of
		# the request (claw/curator.py), from which what the user chooses again and again is noticed. In memory only.
		try:
			if task is not None:
				picked = choices[chosen] if isinstance(chosen, int) and 0 <= chosen < len(choices) else None
				task.asked.append((str(question), None if picked is None else str(picked)))
		except Exception:
			pass
		return chosen

	def chatAsk(self, question, choices, cancel=None):
		"""A question of the VisionClaw chat's own, before a request is handed over ("Should I do it, or tell you how?").
		Like clawAsk, but with the chat's own stop, not the task of an earlier request, and nothing kept on a request: the
		chat's turn is no request. The chat's window is in front again before the turn goes on. Nothing is written to the
		log: the chat's thread is quiet. Returns the index, or None."""
		_sound("receive")
		front = foregroundWindow()
		chosen = clawui.choose(question, choices, cancel)
		self._questionGone(_ChatQuestion(cancel), front)
		return chosen

	def chatAskText(self, question, cancel=None):
		"""A typed answer to a question of the VisionClaw chat's own (what a form is missing, Group 8a, idea 5): the text
		("" where it was left empty), or None for Escape. Like chatAsk: the chat's own stop, the chat's window in front again
		before the turn goes on, and nothing written to the log, neither the question nor what was typed."""
		_sound("receive")
		front = foregroundWindow()
		answer = clawui.askAnswer(question, cancel)
		self._questionGone(_ChatQuestion(cancel), front)
		return answer

	def _questionGone(self, task, front=(0, False)):
		"""Wait until the window that was really in front before the question is in front again, so that what the
		request does next, typing or a key, goes to the program and not elsewhere. front: foregroundWindow() before the
		question. NVDA raises its own hidden main window for a question and gives the foreground back afterwards
		(gui.MainFrame.prePopup and postPopup, NVDA 2026.3.1), and meanwhile keys go to that hidden window. Found inside
		NVDA on 2026-11-24: "type hello there" was typed 0.4 seconds after the yes, and nothing reached Notepad, also when
		NVDA's own view no longer had the question in front. Where the window before was NVDA's own, or unknown, the
		wait is until VisionClaw's question window is no longer in front. At most QUESTION_GONE_SECONDS; a stop ends it.
		Never a fault."""
		from . import guidetools
		hwnd, ours = front if isinstance(front, tuple) and len(front) == 2 else (0, False)
		# A request made in the VisionClaw chat, done from the chat: the chat's own window is the one to be in front again.
		chatting = bool(getattr(task, "fromChat", False))
		end = time.monotonic() + QUESTION_GONE_SECONDS
		while time.monotonic() < end:
			if task is not None and task.cancel.is_set():
				return
			try:
				if hwnd and (not ours or chatting):
					if foregroundWindow()[0] == hwnd:
						return
				elif not nvdatools.onMain(lambda: guidetools.ownWindow(), timeout=2):
					return
			except Exception as e:
				debuglog.error("ask", "Whether the window before the question is in front again could not be read", e)
				return
			time.sleep(QUESTION_LOOK_SECONDS)
		debuglog.log("ask", f"The window that was in front before the question was not in front again after {QUESTION_GONE_SECONDS} seconds.")

	def onAddonFailed(self, ident):
		"""An add-on VisionClaw wrote raised an error. It is already paused, and NVDA is unharmed."""
		threading.Thread(target=self._debugAddon, args=(ident,), name="visionClaw-debug", daemon=True).start()

	def _debugAddon(self, ident):
		"""Have the models debug and correct a failed add-on, without the user having to do anything."""
		meta = self.helpers.store.meta(ident) or {}
		able = self.runtime.hasModel(VISION) and self.runtime.hasModel(CODER)
		if not (conf()["autoFixAddons"] and able and meta.get("repairs", 0) < helpers.MAX_AUTO_REPAIRS):
			wx.CallAfter(self.helpers.turnOff, ident)
			# Translators: Spoken when an add-on VisionClaw wrote failed and is not being corrected by itself.
			_speak(_(
				"The add-on {name} that VisionClaw wrote had a problem and was turned off. NVDA is fine. "
				"To have it corrected, ask VisionClaw: fix the add-on {name}."
			).format(name=ident))
			return
		# Translators: Spoken when an add-on VisionClaw wrote failed and is being corrected.
		_speak(_("The add-on {name} had a problem. NVDA is fine. VisionClaw is correcting the add-on.").format(name=ident))
		# A request the user made comes first.
		while self.clawTask is not None and not self.clawTask.finished and not self._stopped.wait(1):
			pass
		task = self._debugTask = clawTask.Task(f"Correct the add-on {ident}")
		# Translators: What VisionClaw is doing, as a status update says it: "Still correcting the add-on clock".
		job = self.board.begin(_("correcting the add-on {name}").format(name=ident), task.statusText, cancel=task.cancel)
		try:
			try:
				with self._inUse():
					nvdatools.fixAddon(self, task, ident)
			finally:
				self.board.end(job)
		except Exception:
			log.error(f"VisionClaw: the add-on {ident} could not be corrected", exc_info=True)
			if self._stopped.is_set():
				return
			wx.CallAfter(self.helpers.turnOff, ident)
			# Translators: Spoken when an add-on could not be corrected automatically.
			_speak(_(
				"VisionClaw could not correct the add-on {name} by itself, so it was turned off. "
				"Ask VisionClaw to fix the add-on {name}, and say what it should do."
			).format(name=ident))
			return
		_sound("done")
		# Translators: Spoken when an add-on was corrected automatically.
		_speak(_("The add-on {name} was corrected and is on again.").format(name=ident))

	def clawKeep(self, question, seconds):
		"""Ask whether a new synthesizer or braille display works. Not answering in time counts as no."""
		task = self.clawTask
		return clawui.confirmKeep(question, seconds, task.cancel if task is not None else None)

	def clawAskText(self, question):
		task = self.clawTask
		_sound("receive")
		debuglog.log("ask", f"Asking the user: {question}")
		answer = clawui.askText(question, task.cancel if task is not None else None)
		debuglog.log("ask", f"The user answered: {answer!r}")
		return answer

	def _clawSituation(self):
		where = nvdatools.onMain(self.clawScreen.situation)
		made = self.helpers.listText()
		return where + ("\nAlready made by VisionClaw:\n" + made if made else "")

	def _clawFacts(self):
		"""Where the user is, as plain facts for the router (claw/router.py): whether a web page or a browser is
		in front, whether a game controller is connected, and whether the program in front is one whose mouse
		is read directly. A fact that cannot be found out is left out, and then hides nothing."""
		from .claw import router
		facts = {}

		def look():
			from . import webtools
			app = (asktools.programNow().get("app") or "").lower()
			facts[router.WEB] = webtools.page() is not None or app in (
				"chrome", "firefox", "msedge", "brave", "opera", "vivaldi", "iexplore")
			facts[router.DIRECT] = self.appWays.mouse(app) != direct.PLAIN
			foreground = api.getForegroundObject()
			facts[router.SHELL] = planning.isShell(
				app, getattr(foreground, "name", "") or "", getattr(foreground, "windowClassName", "") or "")

		try:
			nvdatools.onMain(look)
		except Exception:
			pass
		try:
			facts[router.CONTROLLER] = self.controller.device is not None
		except Exception:
			pass
		# Which of the add-ons VisionClaw works together with are running now (claw/partners.py).
		try:
			from . import partnertools
			partnertools.refresh()
		except Exception:
			pass
		# Whether Goose is set up, and what the user chose for a request to write a program that names no tool.
		try:
			self.goose.refresh()
		except Exception:
			pass
		# Whether a window's layout was told a moment ago, or a tour of one is open: only then are "more", "only the
		# keys" and "next" taken as being about it (windowlearntools.refresh, claw/windowlearn.py).
		try:
			from . import windowlearntools
			windowlearntools.refresh(self)
		except Exception:
			pass
		return facts

	def _clawWhere(self, facts=None):
		"""Where the user is, for the scope of skills and abilities (claw/scope.py): the program in front and its
		kind, its window (class, the shape of its title, what kind of window it is, the shape of a web page's
		address) and the control that has the focus (NVDA's role, the kind of control a person would call it, its
		class). A fact that cannot be found out is left out, and then hides nothing. In browse mode the control is
		still the one that has the focus, not what the reading position is on."""
		from .claw import appaccess, scope
		if facts is None:
			facts = self._clawFacts()
		known = {}

		def roleName(obj):
			role = getattr(obj, "role", None)
			return str(getattr(role, "name", "") or "")

		def look():
			now = asktools.programNow()
			app = (now.get("app") or "").lower()
			known["app"] = "" if app == "unknown" else app
			foreground = api.getForegroundObject()
			focus = api.getFocusObject()
			title = getattr(foreground, "name", "") or ""
			windowClass = getattr(foreground, "windowClassName", "") or ""
			known["windowClass"] = windowClass
			known["windowShape"] = appaccess.titleShape(title, (app, now.get("product") or "")).lower()
			known["windowKind"] = scope.windowKind(app, windowClass, roleName(foreground), title)
			known["controlRole"] = roleName(focus)
			classes = []
			for found in (getattr(focus, "windowClassName", ""), getattr(getattr(focus, "UIAElement", None), "cachedClassName", "")):
				if found and isinstance(found, str) and found not in classes:
					classes.append(found)
			known["controlClass"] = tuple(classes)
			try:
				from . import webtools
				page = webtools.page()
				address = webtools.address(page) if page is not None else ""
				if address:
					known["pageShape"] = appaccess.pageId(address).get("page", "")
			except Exception:
				pass

		try:
			nvdatools.onMain(look)
		except Exception as e:
			debuglog.error("skills", "Where the user is could not be read for the scope of skills", e)
		app = known.pop("app", "")
		return scope.where(app, facts, table=self.appTypes, **known)

	def _skillSetup(self, task, skill, missing, status, request):
		"""A skill the user's words start needs a tool that is not on this computer (claw/skills.py, requirements):
		the ladder for tools, once. What is closest and already here is said; where VisionClaw can download the
		tool, the user is asked, with every change named (tooltools.offerAndInstall), unless they said before to
		use what is here. Returns (whether the skill is ready now, a sentence for the user)."""
		from . import tooltools
		from .claw import psalike, skills as skillsModule, toolpacks
		tools = tooltools.toolsFor(self)
		wanted = missing[0]
		needs = ", ".join(missing)
		try:
			closest = psalike.said(tools.suggestion(wanted, getattr(self, "psFacts", None)))
		except Exception as e:
			debuglog.error("skills", f"What is closest to {wanted} could not be found", e)
			closest = ""
		unused = f"The skill {skill.name} needs {needs}, which is not on this computer, so the skill was not used and your request was carried out without it."
		entry = toolpacks.packOf(wanted)
		if status == skillsModule.BLOCKED or entry is None:
			return False, " ".join(part for part in (unused, closest) if part)
		if tools.declined(entry):
			return False, " ".join(part for part in (
				unused, f"You said before to use what is already here instead of downloading {entry['name']}.", closest,
				f"To have it downloaded after all, say: download {wanted}.") if part)
		answer, said = tooltools.offerAndInstall(self, task, entry, request, wanted, closest=True)
		tools.forget()
		if answer == "installed" and self.skills.requirements(skill)[0] == skillsModule.READY:
			return True, " ".join(part for part in (said, f"The skill {skill.name} has what it needs now.") if part)
		return False, " ".join(part for part in (said, unused, closest) if part)

	def _onClawEvent(self, task, kind, text):
		if kind in (clawTask.STATE, clawTask.STEP):
			if conf()["speakProgress"] and task.state not in (clawTask.DONE,):
				_speak(text)
				# The user just heard where the request is: a status update waits for the next stretch of quiet.
				job = getattr(task, "statusJob", None)
				if job is not None:
					job.heardNow()
		elif kind == clawTask.SAY:
			self._sayPiece(task, text)
		elif kind == clawTask.ANSWER:
			if getattr(task, "streamed", False):
				return  # said already, a piece at a time while the model wrote it
			_sound("done")
			_speak(text)
		elif kind == clawTask.ERROR:
			_sound("error")
			_speak(text)

	def _sayPiece(self, task, text):
		"""One piece of a request's answer, spoken while the model writes the rest (claw/orchestrator.py). At the first
		piece the answer begins: the sound for a finished request, and no more status updates; from then on whatever
		silences NVDA, such as Control, stops the rest. Not before: NVDA silences itself at every key press, and a key
		pressed while waiting, such as NVDA+Alt+P, must not throw the answer away. The whole answer is kept all the
		same, for NVDA+Alt+P and the Ask window, once the request has finished."""
		quiet = getattr(task, "quiet", None)
		if quiet is None:
			quiet = task.quiet = threading.Event()
			job = getattr(task, "statusJob", None)
			if job is not None:
				job.hush()
			_sound("done")
			self._speakingCancel = quiet
		if not quiet.is_set():
			_speak(text)

	def startClawTask(self, request, reasoning, attached=()):
		"""Start a request. attached: the files that go with it (claw/attached.py): a coding task takes them along, a finished program is taken apart, the one file is run
		or built where the words say only that, and everything else goes on in the VisionClaw chat, which reads attached files."""
		if self.clawTask is not None and not self.clawTask.finished:
			# Translators: Reported when a request is made while another is still being worked on.
			ui.message(_("VisionClaw is still working on the last request. Press NVDA+Alt+X to stop it."))
			return
		if self.chatSession is not None and self.chatSession.busy():
			# One thing at a time: the chat and a request use the same models (docs/PLAN-chatbot.md, 4.9).
			# Translators: Reported when a request is made while the VisionClaw chat is still answering.
			ui.message(_("The VisionClaw chat is still answering. Stop it with NVDA+Alt+X, or wait until it is done."))
			return
		conf()["reasoning"] = reasoning
		files, left = attachedFiles.checked(attached)
		if files:
			try:
				# Whether Goose is set up decides where the words go, as it does for every request.
				self.goose.refresh()
			except Exception as e:
				log.debugWarning(f"VisionClaw: Goose's state could not be read for a request with attached files: {e}")
			route, request = attachedFiles.way(request, files)
			if route == attachedFiles.CHAT:
				ui.message(" ".join([attachedFiles.TO_CHAT] + left))
				fresh = not self._chatDialog
				self.showChat()
				if self._chatDialog:
					# In a window that has just opened: after NVDA has said the window, so that the one does not cut the other off.
					wx.CallLater(CHAT_NOTICE_MS if fresh else 1, lambda: self._chatDialog and self._chatDialog.attachAndSend(files, request))
				return
		if left:
			ui.message(" ".join(left))
		for role in (VISION, CODER):
			if not self.runtime.hasModel(role):
				# Translators: Reported when a request needs a model that has not been downloaded.
				ui.message(_(
					"VisionClaw needs a model for vision and a model for code for this; one model can be chosen for "
					"both. Choose and download first."))
				self.showDataDialog()
				return
		task = self.clawTask = clawTask.Task(request, self._onClawEvent, reasoning)
		task.attached = list(files)
		# Translators: What VisionClaw is doing, as a status update says it: "Still working on your request".
		task.statusJob = self.board.begin(_("working on your request"), task.statusText, cancel=task.cancel)
		sounds.play("send")
		threading.Thread(target=self._runClawTask, args=(task,), name="visionClaw-task", daemon=True).start()

	def _runClawTask(self, task):
		try:
			# The Ask window has just closed; wait for the focus to be back in the program the request is about.
			time.sleep(0.6)
			self._cancel.set()
			self._backgroundCancel.set()
			self._pickModels(task)
			with self._inUse():
				self.orchestrator.run(task)
		except Exception:
			log.error("VisionClaw: the task failed", exc_info=True)
		finally:
			self.board.end(task.statusJob)
			# How fast the models answered for it, for "how fast was the last answer" (claw/speed.py).
			self.speedsKept.keep(task, speedWords.REQUEST)
			if self._speakingCancel is getattr(task, "quiet", None):
				self._speakingCancel = None
			self._lastRequest = time.monotonic()
			# What a PowerShell script left in VisionClaw's work folder goes with the request, as the work sheet does.
			from . import powershelltools
			powershelltools.requestEnded(self)
			# Between requests, descriptions use the everyday pick, not one made for the request that ended.
			self._pickModels(None)

	def _pickModels(self, task):
		"""When the user lets VisionClaw pick (claw/modelpick.py): the models for this request, or with task None the
		everyday pick, without a question and without a word. Said with the progress and written to the log. A fault
		here leaves the models as they were and never stops the request."""
		if conf()["modelPick"] != modelpick.AUTO:
			return
		try:
			understanding = getattr(self, "understanding", None)
			request = "" if task is None else (
				understanding.read(task.request).text if understanding is not None else task.request)
			picked = self._pickFor(request)
		except Exception as e:
			debuglog.error("modelpick", "The models for this request could not be picked; the ones before are used", e)
			return
		if not picked:
			return
		# Both roles are written in one update, never cleared first: a description started on NVDA's main thread at this
		# moment then sees the old pick or the new one, never none.
		_PICKED.update(picked.ids())
		said = modelpick.pickedText(picked)
		if task is not None:
			self.lastPick = picked
			task.emit(clawTask.DETAIL, said)
		debuglog.log("modelpick", ("For the request: " if task is not None else "Everyday pick: ") + said)

	def _pickFor(self, request):
		"""The models VisionClaw picks for a request ("" for the everyday pick), from this computer (claw/modelpick.py).
		Changes nothing by itself. May run the engine once to find the graphics cards: never on NVDA's main thread."""
		runtime = self.runtime
		devices = runtime.devices() or []
		dedicated = max((device.totalMb for device in devices if device.dedicated), default=0)
		entries = list(self.models.entries())
		installed = {entry["id"] for entry in entries if self.models.isInstalled(entry)}
		running = {engine.modelPath for engine in runtime.engines.values() if engine.running}
		loaded = {entry["id"] for entry in entries if entry["id"] in installed and self.models.paths(entry)[0] in running}
		outcomes = self.orchestrator.outcomes.counts() if self.orchestrator.outcomes is not None else {}
		remembered = [entry.text() for entry in self.memories.all()]
		from .claw import planner as clawPlanner
		return modelpick.pick(
			request, entries, installed, dedicated, hardware.memoryGb(), clawPlanner.quickTriage(request) if request else {},
			loaded, (conf()["visionModel"], conf()["coderModel"]), outcomes, remembered)

	def ownCoder(self):
		"""The coding model the user chose that writes code also where VisionClaw picks the models (modelpick.ownCoder), or None."""
		if conf()["modelPick"] != modelpick.AUTO:
			return None
		entries = list(self.models.entries())
		return modelpick.ownCoder(entries, {entry["id"] for entry in entries if self.models.isInstalled(entry)}, conf()["coderModel"])

	def useOwnCoder(self):
		"""Before Goose works: from here to the next pick the user's own coding model does the coding. What Goose does was not known
		when the models for the request were picked, and its own window asks at any time."""
		try:
			own = self.ownCoder()
			if own is not None and _PICKED.get(VISION) and _PICKED.get(CODER) != own["id"]:
				_PICKED[CODER] = own["id"]
				debuglog.log("modelpick", f"For coding: {modelpick.name(own)}, the model you chose yourself.")
		except Exception as e:
			debuglog.error("modelpick", "The coding model you chose could not be used for this", e)

	def modelPickText(self):
		"""For the answer about VisionClaw's models (a tool, so never on NVDA's main thread): when VisionClaw picks, that
		it does and what it picked last time; when the user chose, which models on this computer VisionClaw would pick
		where they differ from the user's choice, or "". Never a fault."""
		try:
			if conf()["modelPick"] == modelpick.AUTO:
				last = modelpick.pickedText(getattr(self, "lastPick", None))
				return " ".join(part for part in (modelpick.settingText(modelpick.AUTO, modelpick.name(self.ownCoder()) if self.ownCoder() else ""), last and f"Last time: {last}") if part)
			chosen = {role: (self.runtime.entry(role) or {}).get("id", "") for role in (VISION, CODER)}
			return modelpick.suggestionText(self._pickFor(""), self._pickFor("write an add-on"), chosen)
		except Exception as e:
			debuglog.error("modelpick", "Which models VisionClaw would pick could not be said", e)
			return ""

	@script(
		# Translators: Description of a command in the Input Gestures dialog.
		description=_("Opens the Ask VisionClaw window, to ask for anything in plain language."),
		gesture="kb:NVDA+alt+c",
	)
	def script_askVisionClaw(self, gesture):
		self._openAsk()

	def _openAsk(self, listenNow=False):
		"""The Ask VisionClaw window. listenNow: begin to listen to a spoken request at once."""
		if self._askDialog:
			self._askDialog.Raise()
			if listenNow:
				self._askDialog.speak()
			return
		# The names of where the user is may be said in the request: the program, the window's title, the focused control,
		# a few controls and the words the user taught VisionClaw. The speech model is told them (voice.namesHere).
		names = voiceui.namesHere(self)
		# Where the user is, for a request the chat may do there after "Continue in chat" (Group 8b, idea 15), and the last
		# request as this window shows it.
		front, last = self._frontNow(), self.clawTask
		self._askDialog = clawui.AskDialog(
			gui.mainFrame, self.startClawTask, last, conf()["reasoning"], voice=self.voice, listenNow=listenNow,
			names=names, onContinue=lambda typed: self.continueInChat(chatfrom.fromTask(last, typed), front))
		dialogs.show(self._askDialog)

	@script(
		# Translators: Description of a command in the Input Gestures dialog.
		description=_(
			"Opens the Ask VisionClaw window and listens to a request you speak. What was heard is put into the box "
			"and read to you; Enter sends it."),
		gesture="kb:NVDA+alt+v",
	)
	def script_askByVoice(self, gesture):
		# In the VisionClaw chat, a spoken message goes into the chat's own Message box.
		chat = self._chatDialog
		if chat and chat.IsActive():
			chat.speak()
			return
		self._openAsk(listenNow=True)

	@script(
		# Translators: Description of a command in the Input Gestures dialog.
		description=_(
			"Opens the VisionClaw chat, to talk about anything with the model you choose, and about documents you attach. "
			"Opened on a document in File Explorer or on the desktop, it attaches it. Nothing of a chat is written to "
			"VisionClaw's log."),
		gesture="kb:NVDA+alt+q",
	)
	def script_chat(self, gesture):
		# The window in front is remembered now, before the chat takes the front (Phase 6): a request about "this window"
		# made in the chat is done there.
		self._rememberChatWindow()
		# The file the user is on is read now, while File Explorer is in front; the window opens after the key press.
		path = None
		if conf()["chatAttachFocused"]:
			with debuglog.quiet():
				path = chatfiles.focusedFile()
			from .claw import documents
			path = path if path and documents.kindOf(path) else None
		# A window is never opened from inside NVDA's handling of a key press.
		wx.CallAfter(self.showChat, path)

	@script(
		# Translators: Description of a command in the Input Gestures dialog. It has no key until the user gives it one.
		description=_(
			"Adds the file you are on in File Explorer or on the desktop to the VisionClaw chat, and opens the chat."),
	)
	def script_chatAttachFile(self, gesture):
		with debuglog.quiet():
			path = chatfiles.focusedFile()
		if not path:
			# Translators: Said when the command that adds a file to the VisionClaw chat is used away from a file.
			ui.message(_("Go to a file in File Explorer or on the desktop first; a folder is no file."))
			return
		wx.CallAfter(self.showChat, path, False)

	def _rememberChatWindow(self):
		"""Remember the window in front, where it is no window of NVDA's or VisionClaw's own: its handle, title and program.
		On NVDA's main thread, at the chat's key. Never a fault, and nothing of it is written to the log: it is the chat's."""
		self._takeFront(self._frontNow())

	def _takeFront(self, front):
		"""From now on the chat's "this window" and "this page" are front (_frontNow); None leaves them as they were."""
		if front:
			self._chatWindowBefore, self._chatFront = front

	def _frontNow(self):
		"""(the window in front, the web page or document the user is in) as the chat remembers them, or None where a window
		of NVDA's or VisionClaw's own is in front. On NVDA's main thread; nothing of a page is read."""
		try:
			hwnd, ours = foregroundWindow()
			if not hwnd or ours:
				return None
			foreground = api.getForegroundObject()
			title = getattr(foreground, "name", "") or ""
			app = inner = ""
			try:
				app = foreground.appModule.appName or ""
				inner = api.getFocusObject().appModule.appName or ""
			except Exception:
				pass
			window = {"hwnd": int(hwnd), "title": title, "app": verify.programOf(app, inner), "own": False}
			# The web page or document the user is in, for "discuss this page" (Group 8b, idea 8): remembered, not read.
			page = None
			with debuglog.quiet():
				try:
					page = frontreader.remember()
				except Exception:
					page = None
			# The folder a File Explorer window shows, for "summarize everything in this folder" (Group 8a, idea 1).
			if explorer.isExplorer(app):
				with debuglog.quiet():
					folder = explorer.folderOf(int(hwnd))
				if folder:
					window["folder"] = folder
			return window, page
		except Exception:
			return None

	def continueInChat(self, carried, front=None):
		"""Go on in the VisionClaw chat with what another window shows (claw/chatfrom.Carried; Group 8b, idea 15): the chat is
		opened, or brought to the front, and given it. front: where the user was when that window opened (_frontNow), so that
		"this page" and "this window" mean that place in the chat too. Returns whether it went on; where not, why is said and
		nothing is opened or added."""
		refused = self.chatSessionNow().mayCarry()
		if refused:
			ui.message(refused)
			return False
		self._takeFront(front)
		self.showChat()
		return bool(self._chatDialog and self._chatDialog.carry(carried))

	def _continueDescription(self, conversation, typed, dialog):
		"""The description window's "Continue in chat": the described picture, the description and every question asked about
		it with its answer go on in the chat, and the window closes."""
		if dialog.asking:
			# Translators: Said when the user goes on in the chat while a question about a picture is still being answered.
			ui.message(_("Please wait until the answer is finished, or stop it with NVDA+Alt+X."))
			return
		if not conversation["ended"]:
			# Translators: Reported when a question is asked before the description has finished.
			ui.message(_("Please wait until the description is finished."))
			return
		carried = chatfrom.fromDescription(
			conversation["what"], conversation["text"], conversation["asked"], conversation["image"], conversation["path"], typed)
		if self.continueInChat(carried, conversation["front"]):
			dialog.Destroy()

	def chatFrontNow(self):
		"""The web page or document the user was in when the chat was opened (frontreader.remember), or None."""
		return self._chatFront

	def chatWindowBefore(self):
		"""The window that was in front when the chat was opened, or None where it is gone."""
		window = self._chatWindowBefore
		if not window:
			return None
		try:
			if host.LINUX:
				from .onlinux import x11
				return dict(window) if x11.exists(window["hwnd"]) else None
			import ctypes
			if not ctypes.windll.user32.IsWindow(ctypes.c_void_p(window["hwnd"])):
				return None
		except Exception:
			return None
		return dict(window)

	def chatSwitchTo(self, window, cancel=None):
		"""Bring the window that was in front when the chat opened to the front, and wait until Windows has it in front and
		NVDA's focus is in it. On the chat's thread. Returns whether it is there."""
		from . import chatweb, computertools
		hwnd = (window or {}).get("hwnd")
		if not hwnd:
			return False
		try:
			computertools.focusWindow(hwnd)
		except Exception:
			return False
		end = time.monotonic() + CHAT_SWITCH_SECONDS
		while time.monotonic() < end:
			if cancel is not None and cancel.is_set():
				return False
			if foregroundWindow()[0] == hwnd and chatweb.onMain(chatweb._inWindow, hwnd):
				return True
			time.sleep(CHAT_SWITCH_STEP)
		return False

	def runChatRequest(self, task):
		"""A request the VisionClaw chat hands over (docs/PLAN-chatbot.md, Phase 6), run as the Ask window runs one: the
		orchestrator, with its every question, check, read-back and undo. On the chat's own thread, inside its quiet block,
		so that nothing of it is written to VisionClaw's log; the chat's task (task.fromChat) is learned from nowhere. The
		model chosen in the chat does it where one is chosen (the chat's thread is in runtime.chatting); else the models
		are picked as for any request, where the user lets VisionClaw pick. The chat's own job on the board stands for it."""
		self.clawTask = task
		picks = not self.runtime.inChat()
		try:
			self._cancel.set()
			self._backgroundCancel.set()
			if picks:
				self._pickModels(task)
			with self._inUse():
				self.orchestrator.run(task)
		finally:
			self._lastRequest = time.monotonic()
			# What a PowerShell script left in VisionClaw's work folder goes with the request, as the work sheet does.
			from . import powershelltools
			powershelltools.requestEnded(self)
			if picks:
				self._pickModels(None)

	def chatSessionNow(self):
		"""The chat's conversation, made the first time it is needed; it stays while NVDA runs."""
		if self.chatSession is None:
			self.chatSession = chattools.Session(
				self, _speak, lambda cancel, onFirst: SentenceSpeaker(cancel, onFirst=onFirst, whole=_whole()), wx.CallAfter,
				model=conf()["chatModel"])
			# Searching the internet (Phase 5): the settings are read at every message, so a change takes effect at once.
			self.chatSession.searchSetting = lambda: conf()["chatSearch"]
			self.chatSession.searchEngine = lambda: conf()["searchEngine"]
			# What can be asked about a file, after attaching it (Group 8b, idea 16): the setting, and how the user's own words
			# in the chat change it, read back.
			self.chatSession.suggesting = lambda: conf()["chatSuggest"]
			self.chatSession.setSuggesting = self._setChatSuggest
			# Doing things from the chat (Phase 6): the window to do them in, the question to the user, whether the steps
			# are spoken. The window brings the chat back to the front (chatui).
			self.chatSession.windowBefore = self.chatWindowBefore
			self.chatSession.switchTo = self.chatSwitchTo
			self.chatSession.askUser = self.chatAsk
			# Filling in a form (Group 8a, idea 5): what it is missing, typed.
			self.chatSession.askText = self.chatAskText
			# The web page or document in front (Group 8b, idea 8): what was in front when the chat was opened, read through
			# NVDA only when the user's own message asks for it.
			self.chatSession.front = self.chatFrontNow
			self.chatSession.frontReader = frontreader.read
			# A recording transcribed (Group 8b, idea 9): the speech model VisionClaw has for asking by voice, in an engine of
			# its own on the processor, and FFmpeg only where it is here already; nothing is downloaded for it.
			from . import chatfiles, transcriber
			self.chatSession.hearer = transcriber.Hearer(
				lambda: self.engineDir, self.voice.store, lambda: conf()["speechModel"], self.engines.ffmpegDir,
				lambda: self.workDir, runner=chatfiles.officeRunner)
			self.chatSession.progressSpoken = lambda: conf()["speakProgress"]
			# Search by meaning in the attached files (Group 8c, idea 21): its small model, only where the user had it downloaded.
			from . import meaningfinder
			self.chatSession.finder = meaningfinder.Finder(lambda: self.engineDir, meaning.Store(self.meaningDir))
			# Saving an answer as a file (Phase 7a): the user's own folders, the check that a file is in them, opening
			# the file as a double click would, the setting "Confirm changes", and NVDA's language for the file.
			from . import computertools
			self.chatSession.userFolders = computertools.userFolders
			self.chatSession.insideOwnCheck = computertools.insideOwn
			self.chatSession.openFile = computertools.shellOpen
			self.chatSession.confirmChanges = lambda: conf()["confirmChanges"]
			self.chatSession.language = languageHandler.getLanguage
			# Editing a document (Phase 7b): a file the message names is looked for in the user's own folders.
			from . import chatfiles
			self.chatSession.findFile = chatfiles.findNamed
			# Proofreading a document (Group 8a, idea 7): Windows' own spell checker, made for one turn in the chat's own
			# thread and let go after it (winspell.Proofer); it only reads.
			from . import winspell
			self.chatSession.speller = winspell.Proofer
		return self.chatSession

	def _setChatSuggest(self, value):
		"""The setting "After a file is attached to the VisionClaw chat, say what you can ask about it", changed at the user's
		own words in the chat, on NVDA's main thread; what it is now."""
		from . import chatweb
		chatweb.onMain(lambda: conf().__setitem__("chatSuggest", bool(value)))
		return bool(conf()["chatSuggest"])

	def showChat(self, attach=None, quietSame=True):
		"""The VisionClaw chat window: one only; opened again, it comes to the front. attach: a file to attach to it, said
		in one sentence once it is read; quietSame: a file attached already is passed over without a word (the chat opened
		again on the same file)."""
		if self._chatDialog:
			self._chatDialog.Raise()
			self._chatDialog.message.SetFocus()
			if attach:
				self._chatDialog.attach([attach], quietSame=quietSame)
			return
		session = self.chatSessionNow()

		def modelChosen(ident):
			conf()["chatModel"] = ident

		def closed():
			self._chatDialog = None

		with debuglog.quiet():
			names = voiceui.namesHere(self)
		self._chatDialog = chatui.ChatDialog(
			gui.mainFrame, session, voice=self.voice, names=names, reasoning=conf()["reasoning"], onModel=modelChosen,
			onClosed=closed)
		dialogs.show(self._chatDialog)
		if attach:
			# After NVDA has said the window, so that the one does not cut the other off.
			wx.CallLater(CHAT_NOTICE_MS, lambda: self._chatDialog and self._chatDialog.attach([attach], quietSame=quietSame))
		if chatui.speechLogged() and not chatui._told["speechLogged"]:
			chatui._told["speechLogged"] = True
			# After NVDA has said the window, so that the one does not cut the other off.
			wx.CallLater(CHAT_NOTICE_MS, ui.message, chatui.speechLoggedText())

	@script(
		# Translators: Description of a command in the Input Gestures dialog. It has no key until the user gives it one.
		description=_(
			"Opens NVDA's Speech settings for VisionClaw's own voice: the synthesizer, voice, rate, pitch and volume "
			"you choose there are used only for what VisionClaw says."),
	)
	def script_customiseVoice(self, gesture):
		def ask():
			problem = ownvoice.check()
			if problem:
				ui.message(problem)
				return
			question = ownvoice.QUESTION.format(name=ownvoice.profileName() or ownvoice.PROFILE)
			# Translators: Title of the question before NVDA's Speech settings are opened for VisionClaw's own voice.
			if gui.messageBox(question, _("VisionClaw's own voice"), wx.YES_NO | wx.ICON_QUESTION) == wx.YES:
				conf()["ownVoice"] = True
				ui.message(ownvoice.customise())
		# A question is never opened from inside NVDA's handling of a key press.
		wx.CallAfter(ask)

	@script(
		# Translators: Description of a command in the Input Gestures dialog.
		description=_(
			"Turns pointer mode on or off: the arrow keys move the mouse pointer in the current window, Enter clicks, "
			"A right-clicks, and G holds and lets go for dragging."
		),
		gesture="kb:NVDA+alt+k",
	)
	def script_pointerMode(self, gesture):
		self.pointerMode.toggle()

	@script(
		# Translators: Description of a command in the Input Gestures dialog.
		description=_(
			"Turns controller mode on or off: a connected game controller works the mouse pointer in the current "
			"window, with its sticks, buttons and triggers."
		),
		gesture="kb:NVDA+alt+j",
	)
	def script_controllerMode(self, gesture):
		self.controller.toggle()

	@script(
		# Translators: Description of a command in the Input Gestures dialog.
		description=_("Looks for a newer version of VisionClaw, and offers to get it"),
		gesture="kb:NVDA+alt+u",
	)
	def script_checkUpdate(self, gesture):
		self.updater.check()

	@script(
		# Translators: Description of a command in the Input Gestures dialog.
		description=_(
			"Says how far VisionClaw is with what it is working on: a request, a description, an answer about a picture, "
			"the words you spoke, or the icons of the overlay. With nothing running, also says again what VisionClaw said "
			"by itself in the last few minutes."),
		gesture="kb:NVDA+alt+p",
	)
	def script_clawProgress(self, gesture):
		# Everything VisionClaw is busy with now; the next status update waits for another stretch of quiet.
		busyText = self.board.progressText()
		if busyText:
			ui.message(busyText)
			return
		# What VisionClaw said by itself in the last few minutes, whole, so that a sentence cut off by a focus change can be
		# heard again (found inside NVDA on 2026-11-24: the watch's sentence about an error was lost).
		told = self._toldByItself()
		if self.clawTask is None:
			# Translators: Reported when progress is asked for and nothing was requested yet.
			said = _("VisionClaw is not working on anything. Press NVDA+Alt+C to ask for something.")
			ui.message(f"{said}\n{told}" if told else said)
			return
		progress = clawui.progressText(self.clawTask)
		ui.message(f"{progress}\n{told}" if told and self.clawTask.finished else progress)

	def _toldByItself(self):
		"""What the watch of NVDA's log and the follower of a program said by itself in the last TOLD_AGAIN_SECONDS, whole,
		or "". Never a fault."""
		since = time.time() - TOLD_AGAIN_SECONDS
		lines = []
		for name in ("nvdaLogFeed", "programFollower"):
			try:
				part = getattr(self, name).toldText(since=since)
			except Exception:
				part = ""
			if part:
				lines.append(part)
		return "\n".join(lines)

	@script(
		# Translators: Description of a command in the Input Gestures dialog.
		description=_(
			"Stops the request VisionClaw is working on, or a description or answer about a picture it is still "
			"waiting for."),
		gesture="kb:NVDA+alt+x",
	)
	def script_clawStop(self, gesture):
		if self.clawTask is not None and not self.clawTask.finished:
			self.clawTask.stop()
		elif not self.board.stop():
			# Translators: Reported when stop is pressed and no request is running.
			ui.message(_("VisionClaw is not working on anything."))
			return
		# Translators: Reported when the user stops a request.
		ui.message(_("Stopping."))

	@script(
		# Translators: Description of a command in the Input Gestures dialog.
		description=_(
			"Takes the help VisionClaw offered for a window, dialog or control that tells NVDA little. With nothing "
			"offered, looks where you are and helps at once. Pressed twice, no more offers in this program; pressed "
			"there again once, they are back."),
		gesture="kb:NVDA+alt+y",
	)
	def script_takeHelp(self, gesture):
		helpOffers = getattr(self, "helpOffers", None)
		if helpOffers is not None:
			helpOffers.press()

	@script(
		# Translators: Description of a command in the Input Gestures dialog.
		description=_(
			"Opens the window that shows VisionClaw's models on this computer, to remove them or choose others."
		),
		gesture="kb:NVDA+alt+m",
	)
	def script_clawModels(self, gesture):
		# With no model yet there is nothing to manage: go straight to choosing.
		if self.models.stored():
			self.showManageModels()
		else:
			self.showDataDialog()

	@script(
		# Translators: Description of a command in the Input Gestures dialog.
		description=_(
			"Opens the window of VisionClaw's skills, to read, make, change, turn off, delete or import skills, "
			"and to open the skills folder."
		),
		gesture="kb:NVDA+alt+i",
	)
	def script_clawSkills(self, gesture):
		self.showSkills()

	@script(
		# Translators: Description of a command in the Input Gestures dialog. It has no key until the user gives it one.
		description=_("Shows what VisionClaw remembers, to forget some or all of it"),
	)
	def script_clawMemories(self, gesture):
		from . import memoriesui
		memoriesui.show(self)

	# --- Describing ---

	def _onSpeechCanceled(self):
		# Control (or anything else that silences NVDA) also stops a spoken description.
		if self._speakingCancel is not None:
			self._speakingCancel.set()

	def _describe(self, image, mode, cacheKey=None, context=(), screen=False, onDone=None, what="", path=""):
		"""Describe a picture in the background. screen means it shows part of the screen, so OCR helps.
		onDone(text) is called with the result of an icon description, and onDone(text, mode) with any other.
		what: what is described, as a status update names it ("the screen"); "" for a picture. path: the picture's own file,
		where a picture file is described, for going on about it in the chat."""
		self._cancel.set()
		# Background work gives way at once.
		self._backgroundCancel.set()
		if not self._dataReady():
			if mode not in (AUTO, ICON):
				self.showDataDialog()
			return
		cancel = self._cancel = threading.Event()
		now = self._lastRequest = time.monotonic()
		# Pressing twice: use the first press's picture, so the engine's work on it is reused even if the screen
		# changed a little, like a blinking cursor.
		if mode == QUICK:
			self._lastQuick = (now, image, screen, path)
		elif mode == DETAILED and self._lastQuick and now - self._lastQuick[0] < REUSE_PICTURE_SECONDS:
			image, screen, path = self._lastQuick[1:]
		if mode != QUICK:
			self._lastQuick = None
		if mode not in (AUTO, ICON):
			sounds.play("detailed" if mode == DETAILED else "quick")
		# Where the user is, for "Continue in chat" in the description window; NVDA is asked only on its own thread.
		front = self._frontNow() if mode == DETAILED and wx.IsMainThread() else None
		threading.Thread(
			target=self._worker, args=(image, mode, cancel, cacheKey, context, screen, onDone, what, path, front),
			name="visionClaw-describe", daemon=True,
		).start()

	@contextlib.contextmanager
	def _inUse(self):
		"""Marks the engine as in use, so it is not unloaded meanwhile."""
		with self._useLock:
			self._busy += 1
		try:
			yield
		finally:
			with self._useLock:
				self._busy -= 1
				self._lastUse = time.monotonic()

	def _worker(self, image, mode, cancel, cacheKey=None, context=(), screen=False, onDone=None, what="", path="", front=None):
		# A description the user asked for is on the board: a status update says how far it is when it takes long,
		# and NVDA+Alt+X stops it. Automatic descriptions and icon names stay quiet.
		job = None
		if mode not in (AUTO, ICON):
			job = self.board.begin(
				# Translators: What VisionClaw is doing, as a status update says it: "Still describing the screen".
				_("describing {what}").format(what=what or _("the picture")),
				# Translators: What the model is doing while a picture is described. {model} is "vision model" or "model".
				self._seeing(_("The {model} is looking at the picture.")), cancel=cancel)
		try:
			with self._inUse():
				self._describeNow(image, mode, cancel, cacheKey, context, screen, onDone, job, what, path, front)
		finally:
			self.board.end(job)
			self._lastRequest = time.monotonic()

	def _seeing(self, doing):
		"""What the model that sees is doing, as it is when a status update asks: starting, which a large model takes
		a while to do, or doing. doing has {model} for the model's name."""
		def now():
			name = policy.roleName(VISION, policy.isOneModel(self.runtime))
			# Where it cannot be told whether the model has started, it is not said to be starting.
			if _safe(lambda: self._engine.running) is False:
				# Translators: What the model is doing while it is loaded. {model} is "vision model" or "model".
				return _("Starting the {model}.").format(model=name)
			return doing.format(model=name)
		return now

	def _describeNow(self, image, mode, cancel, cacheKey, context, screen=False, onDone=None, job=None, what="", path="",
			front=None):
		c = conf()
		detailed = mode == DETAILED
		quiet = mode in (AUTO, ICON)
		# Detailed uses the same picture as quick, so pressing twice reuses the engine's work on it and starts at once.
		# OCR gives the exact screen text, so only screens without OCR need a bigger picture for small text.
		size = c["detailSize"] if detailed and screen and not c["useOcr"] else c["quickSize"]
		textPart = ""
		if mode in (QUICK, DETAILED):
			image = imaging.smartCrop(image)
			if screen and c["useOcr"]:
				lines = ocr.recognize(image)
				if cancel.is_set():
					return
				textPart = ocr.promptPart(lines)
				if len(ocr.linesText(lines).strip()) < PHOTO_MAX_OCR_CHARS:
					size = int(size * PHOTO_SIZE_FACTOR)
		if mode == ICON:
			size = ICON_SIZE
			prompt = _contextPrompt(context) + ICON_PROMPT + _languageInstruction()
		else:
			prompt = (
				_contextPrompt(context) + textPart
				+ prompts.part({QUICK: "quick", DETAILED: "detailed", AUTO: "brief"}[mode])
				+ _languageInstruction()
			)
		# Who the user is and what matters to them in a picture. An icon's name in a few words needs none of it.
		system = None if mode == ICON else prompts.seeing()
		maxTokens = {QUICK: 200, DETAILED: 600, AUTO: 80, ICON: 8}[mode]
		# Beep until speech starts, or until the detailed description window opens.
		# Automatic descriptions stay quiet so reading is not cluttered.
		stopBeeps = threading.Event()
		if c["progressBeeps"] and not quiet:
			threading.Thread(target=self._progressBeeps, args=(cancel, stopBeeps), daemon=True).start()
		def started():
			"""The description is being spoken or shown: no more status updates. From now on whatever silences NVDA,
			such as Control, stops a spoken one. Not before: NVDA silences itself at every key press, and a key
			pressed while waiting, such as NVDA+Alt+P, must not throw the description away."""
			stopBeeps.set()
			if job is not None:
				job.hush()
			if speaker is not None:
				self._speakingCancel = cancel

		# Translators: Spoken before an automatic description of an image without a label.
		speaker = None if detailed or mode == ICON else SentenceSpeaker(
			cancel, prefix=_("Image: ") if mode == AUTO else "", onFirst=started, whole=_whole())
		# start and history are what the model is given with a question; the rest is for going on in the chat: whether the
		# description has ended, its text, every question with its answer, the picture and where the user was.
		conversation = {
			"start": None, "history": [], "ended": False, "text": "", "asked": [], "image": image, "path": path,
			"what": what or _("the picture"), "front": front}
		# How fast the model wrote it: in the description window's box of tokens per second, and for "how fast was the
		# last answer" (claw/speed.py). A description the user asked for, or one VisionClaw made by itself.
		record = speedWords.Record(
			speedWords.ICON if mode == ICON else speedWords.AUTOMATIC if mode == AUTO else speedWords.DESCRIPTION)
		window = dialogs.StreamingResult(
			onOpened=started, onAsk=lambda question, dialog: self._askFollowUp(conversation, question, dialog),
			record=record, onContinue=lambda typed, dialog: self._continueDescription(conversation, typed, dialog),
			onDo=self._handOn) if detailed else None

		def onText(delta):
			if speaker is not None:
				# Said whole, the description is still being written: the ticks go on until it is spoken.
				if not speaker.whole:
					stopBeeps.set()
				speaker.feed(delta)
			elif window is not None:
				window.feed(delta)

		if mode == AUTO:
			# An automatic description is given up as soon as the user goes on reading, even before it is spoken.
			self._speakingCancel = cancel
		state, text = speedWords.FAILED_STATE, None
		try:
			jpeg = prepareImage(image, size)
			for attempt in range(2):
				try:
					self._ensureEngine()
					with self.runtime.noting(record.speeds):
						text = self._engine.describe(jpeg, prompt, maxTokens, onText, cancel, system=system)
					state = speedWords.STOPPED_STATE if text is None or cancel.is_set() else speedWords.DONE
					break
				except EngineError:
					# The GPU can fail mid-request (e.g. driver reset). Retry once on the processor.
					if attempt or (speaker and speaker.spokeAnything) or not self._engine.usingGpu:
						raise
					if speaker is not None:
						speaker.drop()  # the processor writes the description again from the start
					log.warning("VisionClaw: the graphics backend failed, trying the next one", exc_info=True)
					self.runtime.markFailed(VISION)
		except EngineError as e:
			log.error("VisionClaw: description failed", exc_info=True)
			if not cancel.is_set() and not quiet:
				_sound("error")
				# Translators: Reported when an image could not be described. {error} is the reason.
				_speak(_("Could not describe the image: {error}").format(error=e))
			return
		finally:
			stopBeeps.set()
			if self._speakingCancel is cancel:
				self._speakingCancel = None
			self.speedsKept.keep(record.done(speedWords.STOPPED_STATE if cancel.is_set() else state))
			# Finished, stopped or failed: from now on the picture can go on in the chat, with its description where there is one.
			conversation["text"] = _clean_paragraphs(text or "") if not cancel.is_set() else ""
			conversation["ended"] = True
		if text is None or cancel.is_set():
			return
		if cacheKey and text:
			self._remember(cacheKey, text)
		if mode == ICON:
			if text and onDone is not None:
				onDone(text)
		elif not text:
			if not quiet:
				# Translators: Reported when no description was produced.
				_speak(_("No description was produced."))
		elif detailed:
			conversation["start"] = imageMessages(jpeg, prompt, system) + [{"role": "assistant", "content": text}]
			window.finish(_clean_paragraphs(text))
		else:
			speaker.flush()
		if text and mode in (QUICK, DETAILED):
			# Kept on the descriptions scratchpad, so that a later question about it can be answered (claw/scratchpad.py).
			scratchtools.describeOn(self, what or _("the picture"), _clean(text))
		if onDone is not None and text and mode != ICON:
			onDone(text, mode)

	# --- Follow-up questions in the detailed window ---

	def _handOn(self, typed):
		"""What was typed in the description window is something to be done, and no question about the picture (claw/intent.py): it is
		carried out like a request of the Ask window, once that window has closed. Whether it was."""
		if self.clawTask is not None and not self.clawTask.finished or not intent.handsOn(typed):
			return False
		self._cancel.set()
		wx.CallLater(400, self.startClawTask, typed, conf()["reasoning"])
		return True

	def _askFollowUp(self, conversation, question, dialog):
		sounds.play("send")
		if conversation["start"] is None:
			wx.CallAfter(dialog.addAnswer, question, None)
			# Translators: Reported when a question is asked before the description has finished.
			ui.message(_("Please wait until the description is finished."))
			return
		self._cancel.set()
		self._backgroundCancel.set()
		cancel = self._cancel = threading.Event()
		threading.Thread(
			target=self._answer, args=(conversation, question, dialog, cancel), name="visionClaw-describe", daemon=True,
		).start()

	def _answer(self, conversation, question, dialog, cancel):
		"""Answer a question about the described picture. Every question is answered: none is turned away for
		not being about the picture. What the picture does not show, the model is told to say so."""
		messages = list(conversation["start"])
		for q, a in conversation["history"]:
			messages += [{"role": "user", "content": q}, {"role": "assistant", "content": a}]
		job = self.board.begin(
			# Translators: What VisionClaw is doing, as a status update says it: "Still answering your question about
			# the picture".
			_("answering your question about the picture"),
			# Translators: What the model is doing while it answers. {model} is "vision model" or "model".
			self._seeing(_("The {model} is answering.")), cancel=cancel)

		state = {"open": False}

		def opened():
			if not state["open"]:
				state["open"] = True
				job.hush()
				_sound("receive")

		def started():
			# The answer is being spoken: no more status updates, and from now on Control stops it. Not before: NVDA
			# silences itself at every key press, and reading on in the window must not throw the answer away.
			opened()
			self._speakingCancel = cancel

		speaker = SentenceSpeaker(cancel, onFirst=started, whole=_whole())

		def onText(delta):
			# Said whole, the answer is still being written: status updates go on until it is spoken.
			if not speaker.whole:
				opened()
			speaker.feed(delta)

		try:
			self._answerNow(conversation, question, dialog, cancel, messages, speaker, onText)
		finally:
			self.board.end(job)

	def _answerNow(self, conversation, question, dialog, cancel, messages, speaker, onText):
		answer = None
		# How fast the model wrote this answer: the window's box of tokens per second shows it once it is complete.
		record = speedWords.Record(speedWords.PICTURE_ANSWER)
		watch = getattr(dialog, "watchSpeed", None)
		if watch is not None:
			wx.CallAfter(watch, record)
		state = speedWords.FAILED_STATE
		debuglog.log("describe", f"Question about the picture: {question!r}")
		# A question that asks how something is done is given what NVDA's own help on this computer says about
		# it, found by plain code (followup.known). This only helps: a fault here never ends the answer.
		found = ""
		try:
			from . import asktools
			found = asktools.forPicture(self, question)
		except Exception as e:
			debuglog.error("describe", "What is known about the question could not be looked up", e)
		if found:
			debuglog.log("describe", f"Given with the question: {found.strip()!r}")
		try:
			with self._inUse():
				self._ensureEngine()
				with self.runtime.noting(record.speeds):
					answer = self._engine.chat(
						messages + [{"role": "user", "content": question + found + followup.ANSWER + _languageInstruction()}],
						followup.MAX_TOKENS, onText, cancel,
					)
				state = speedWords.STOPPED_STATE if answer is None else speedWords.DONE
		except EngineError as e:
			log.error("VisionClaw: follow-up question failed", exc_info=True)
			if not cancel.is_set():
				# Translators: Reported when a question about the image could not be answered. {error} is the reason.
				_speak(_("Could not answer the question: {error}").format(error=e))
		finally:
			if self._speakingCancel is cancel:
				self._speakingCancel = None
			self.speedsKept.keep(record.done(speedWords.STOPPED_STATE if cancel.is_set() else state))
		debuglog.log("describe", f"Answer about the picture: {answer!r}")
		if not answer:
			answer = None
		else:
			speaker.flush()
			answer = _clean(answer)
			conversation["history"] = (conversation["history"] + [(question, answer)])[-FOLLOWUP_HISTORY:]
			conversation.setdefault("asked", []).append((question, answer))
			scratchtools.answeredOn(self, question, answer)
		wx.CallAfter(dialog.addAnswer, question, answer)

	# --- Background work ---

	def _queueBackground(self, job, key, first=False):
		"""Returns whether the job was queued: not when the same work is queued already or there is no model.
		first: before the work already waiting, as for the name of the object the user has just reached."""
		if key in self._backgroundKeys or not self._dataReady():
			return False
		self._backgroundKeys.add(key)
		if first:
			self._background.appendleft((job, key))
		else:
			self._background.append((job, key))
		self._backgroundWake.set()
		return True

	def _backgroundLoop(self):
		while not self._stopped.is_set():
			self._backgroundWake.wait()
			self._backgroundWake.clear()
			while self._background and not self._stopped.is_set():
				# Give way to anything the user asked for, and to what they may ask next. Meanwhile the icons of the
				# overlay are not being named, so no status update says that they are.
				icons = self._iconStatus
				while self._userActive() and not self._stopped.is_set():
					if icons is not None:
						icons["job"].pause()
					time.sleep(0.2)
				if icons is not None:
					icons["job"].resume()
				try:
					job, key = self._background.popleft()
				except IndexError:
					break  # the overlay closed and dropped its work meanwhile
				self._backgroundCancel = cancel = threading.Event()
				self._backgroundKey = key
				try:
					with self._inUse():
						done = job(cancel)
				except Exception:
					log.debugWarning("VisionClaw: background work failed", exc_info=True)
					done = True
				self._backgroundKey = None
				if done or self._stopped.is_set() or key not in self._backgroundKeys:
					self._backgroundKeys.discard(key)
				else:
					self._background.appendleft((job, key))  # interrupted: try again later
			self.labels.save()

	def _userActive(self):
		return self._busy or time.monotonic() - self._lastRequest < BACKGROUND_IDLE_SECONDS

	def _backgroundDescribe(self, image, prompt, maxTokens, size, cancel, system=None):
		self._ensureEngine()
		# How fast the model named the icons, for "how fast was the last answer" (claw/speed.py).
		record = speedWords.Record(speedWords.ICON)
		state = speedWords.FAILED_STATE
		try:
			with self.runtime.noting(record.speeds):
				answer = self._engine.describe(prepareImage(image, size), prompt, maxTokens, cancel=cancel, system=system)
			state = speedWords.STOPPED_STATE if answer is None else speedWords.DONE
			return answer
		finally:
			self.speedsKept.keep(record.done(speedWords.STOPPED_STATE if cancel.is_set() else state))

	def nameIcons(self, app, icons, onNamed):
		"""Name icons for the overlay in the background, up to 16 at a time from one picture.
		onNamed() is called after new names arrive."""
		icons = [(k, crop) for k, crop in icons if (app, k) not in self._iconsQueued]
		for start in range(0, len(icons), imaging.SHEET_MAX_ICONS):
			batch = icons[start:start + imaging.SHEET_MAX_ICONS]
			self._iconsQueued.update((app, k) for k, _crop in batch)
			if self._queueBackground(self._iconJob(app, batch, onNamed), ("icon", app, tuple(k for k, _crop in batch))):
				self._iconsCounted(added=len(batch))

	def _iconsCounted(self, added=0, done=0, dropped=False):
		"""The icons of the overlay being named, on the board: added when queued, done when a batch is over, dropped
		when the overlay closed. When all are done, and the user was given a status update meanwhile, that is said."""
		with self._iconLock:
			status = self._iconStatus
			if dropped or (status is None and not added):
				if status is not None:
					self._iconStatus = None
					self.board.end(status["job"], said=False)
				return
			if status is None:
				# Made whole before it is kept: the background loop reads it without the lock.
				status = {"total": 0, "done": 0}
				status["job"] = self.board.begin(
					# Translators: What VisionClaw is doing, as a status update says it: "Still naming the icons in the
					# overlay".
					_("naming the icons in the overlay"),
					# Translators: How far the naming of the overlay's icons is: "4 of 12 icons done so far."
					lambda: _("{done} of {total} icons done so far.").format(done=status["done"], total=status["total"]),
					# Translators: Said when the icons of the overlay are named, after a status update about them.
					doneText=_("Finished naming the icons in the overlay."))
				self._iconStatus = status
			status["total"] += added
			status["done"] += done
			if status["done"] >= status["total"]:
				self._iconStatus = None
				self.board.end(status["job"])

	def _iconJob(self, app, batch, onNamed):
		def run(cancel):
			try:
				done = nameBatch(cancel)
			except Exception:
				done = True
				raise
			finally:
				if done is not False:
					self._iconsQueued.difference_update((app, k) for k, _crop in batch)
					self._iconsCounted(done=len(batch))
			return done

		def nameBatch(cancel):
			context = _contextPrompt([("app", app)])
			if len(batch) == 1:
				text = self._backgroundDescribe(
					batch[0][1], context + OVERLAY_ICON_PROMPT + _languageInstruction(), 8, ICON_SIZE, cancel)
				names = {1: text} if text is not None else None
			else:
				prompt = context + ICON_SHEET_PROMPT.format(count=len(batch)) + _languageInstruction()
				text = self._backgroundDescribe(
					imaging.iconSheet([crop for _k, crop in batch]), prompt, 8 * len(batch) + 8, SHEET_SIZE, cancel)
				names = _sheetNames(text, len(batch)) if text is not None else None
			if names is None:
				return False  # interrupted; tried again later
			named = False
			for number, (iconKey, _crop) in enumerate(batch, 1):
				name = _iconName(names.get(number, ""))
				if name:
					self.labels.setGuess(app, iconKey, name)
					named = True
			if named:
				onNamed()
				wx.CallAfter(self._refreshOverlaySoon)
			return True
		return run

	def _refreshOverlaySoon(self):
		if self._overlayRefreshPending:
			return
		self._overlayRefreshPending = True
		wx.CallLater(800, self._refreshOverlay)

	def _refreshOverlay(self):
		"""Show new icon names in an overlay that does not update by itself."""
		self._overlayRefreshPending = False
		from . import overlay
		obj = api.getFocusObject()
		recognizer = getattr(obj, "recognizer", None)
		if not isinstance(recognizer, overlay.OverlayRecognizer) or recognizer.allowAutoRefresh:
			return
		try:
			obj._recognize(obj._onResult)
		except Exception:
			log.debugWarning("VisionClaw: could not refresh the overlay", exc_info=True)

	@staticmethod
	def _progressBeeps(cancel, stop):
		while not stop.wait(1.0):
			if cancel.is_set():
				return
			_sound("working")

	@staticmethod
	def _pressMode():
		return DETAILED if scriptHandler.getLastScriptRepeatCount() > 0 else QUICK

	# --- Automatic descriptions of unlabeled images ---

	def _remember(self, key, text):
		self._autoCache[key] = text
		self._autoCache.move_to_end(key)
		while len(self._autoCache) > AUTO_CACHE_SIZE:
			self._autoCache.popitem(last=False)

	def _speakTextInfo(self, info, *args, **kwargs):
		namer = self.namer
		if namer.on:
			try:
				namer.prepare(getattr(info, "obj", None))
			except Exception:
				log.debugWarning("VisionClaw: a page could not be given object names", exc_info=True)
		result = self._origSpeakTextInfo(info, *args, **kwargs)
		reason = kwargs.get("reason", args[3] if len(args) > 3 else None)
		if namer.on and self._hasData and reason in (
				OutputReason.CARET, OutputReason.FOCUS, OutputReason.QUICKNAV, OutputReason.MOUSE):
			try:
				namer.reachedText(info, reason)
			except Exception:
				# Never let this break NVDA's own reading.
				log.debugWarning("VisionClaw: object names in browse mode failed", exc_info=True)
		if conf()["autoDescribe"] and self._hasData:
			if reason in (OutputReason.CARET, OutputReason.FOCUS, OutputReason.QUICKNAV):
				try:
					self._autoDescribeIn(info)
				except Exception:
					# Never let this break NVDA's own reading.
					log.debugWarning("VisionClaw: automatic description check failed", exc_info=True)
		return result

	def _autoDescribeIn(self, info):
		self._autoGeneration += 1
		if scriptHandler.isScriptWaiting():
			return  # the user is moving on; do not slow them down
		document = getattr(info, "obj", None)
		context = self._documentContext(info, document)
		found = autodescribe.findUnlabeledGraphic(info)
		if found is not None:
			locate, place = found
			# Give browse mode a moment to scroll the image into view before taking its picture.
			wx.CallLater(150, self._autoCapture, locate, self._autoGeneration, document, place, context)
		if conf()["readAhead"] and getattr(document, "getNVDAObjectFromIdentifier", None) is not None:
			wx.CallLater(READ_AHEAD_DELAY_MS, self._readAhead, info, self._autoGeneration, context)

	@staticmethod
	def _documentContext(info, document):
		return [
			("app", _safe(lambda: document.rootNVDAObject.appModule.appName) or _safe(lambda: document.appModule.appName)),
			("page title", _safe(lambda: document.rootNVDAObject.name)),
			("text next to the image", _safe(lambda: info.text)),
		]

	def _readAhead(self, info, generation, context):
		"""Describe images a little further down the page in the background, so they are instant when reached."""
		if generation != self._autoGeneration or self._busy or scriptHandler.isScriptWaiting():
			return
		try:
			ahead = info.copy()
			ahead.collapse(end=True)
			ahead.move(textInfos.UNIT_LINE, READ_AHEAD_LINES, endPoint="end")
			found = autodescribe.findUnlabeledGraphics(ahead, limit=READ_AHEAD_IMAGES * 3)
		except Exception:
			log.debugWarning("VisionClaw: read ahead failed", exc_info=True)
			return
		window = _safe(lambda: api.getForegroundObject().location)
		queued = 0
		for locate, _place in found:
			loc = _safe(locate)
			if not autodescribe.bigEnough(loc) or not window or not self._inside(loc, window):
				continue
			image = self._grabOrReport(_bbox(loc), quiet=True)
			if image is None or autodescribe.isBlank(image):
				continue
			key = hashlib.sha1(image.tobytes()).hexdigest()
			if key in self._autoCache:
				continue
			self._queueBackground(self._readAheadJob(image, key, context), ("auto", key))
			queued += 1
			if queued >= READ_AHEAD_IMAGES:
				break

	def _readAheadJob(self, image, key, context):
		prompt = _contextPrompt(context[:2]) + prompts.part("brief") + _languageInstruction()

		def run(cancel):
			text = self._backgroundDescribe(image, prompt, 80, conf()["quickSize"], cancel, prompts.seeing())
			if text is None:
				return False
			if text:
				wx.CallAfter(self._remember, key, text)
			return True
		return run

	@staticmethod
	def _inside(loc, outer):
		return (loc.left >= outer.left and loc.top >= outer.top
			and loc.left + loc.width <= outer.left + outer.width and loc.top + loc.height <= outer.top + outer.height)

	def _autoCapture(self, locate, generation, document=None, place=None, context=()):
		if generation != self._autoGeneration or scriptHandler.isScriptWaiting():
			return
		loc = _safe(locate)
		if not autodescribe.bigEnough(loc):
			return
		image = self._grabOrReport(_bbox(loc), quiet=True)
		if image is None or autodescribe.isBlank(image):
			return
		key = hashlib.sha1(image.tobytes()).hexdigest()
		if self._repeats.seen(document, key, place):
			return
		cached = self._autoCache.get(key)
		if cached:
			self._autoCache.move_to_end(key)
			# Translators: Spoken before an automatic description of an image without a label.
			ui.message(_("Image: ") + _clean(cached))
			return
		self._describe(image, AUTO, cacheKey=key, context=context)

	def setAutoDescribe(self, on):
		conf()["autoDescribe"] = on
		if not on:
			self._autoGeneration += 1

	@script(
		# Translators: Description of a command in the Input Gestures dialog.
		description=_("Turns automatic descriptions of images without a label on or off."),
		gesture="kb:NVDA+alt+g",
	)
	def script_toggleAutoDescribe(self, gesture):
		on = not conf()["autoDescribe"]
		self.setAutoDescribe(on)
		if on and not self._dataReady():
			self.showDataDialog()
		ui.message(
			# Translators: Reported when automatic image descriptions are turned on.
			_("Automatic image descriptions on") if on
			# Translators: Reported when automatic image descriptions are turned off.
			else _("Automatic image descriptions off")
		)

	# --- Object names, and images that get focus outside browse mode ---

	def chooseNVDAObjectOverlayClasses(self, obj, clsList):
		"""NVDA asks this for every object it makes (only of a plugin whose own class has this method). An object that
		may need a name gets the class that gives its saved name (nametools.Namer)."""
		namer = getattr(self, "namer", None)
		if namer is not None and namer.on:
			namer.chooseOverlay(obj, clsList)

	def event_gainFocus(self, obj, nextHandler):
		if self._overlayDoc is not None and self._holdOverlay(obj):
			return  # NVDA stays in the overlay, which updates in place
		if self._isQuiet(obj):
			return
		nextHandler()
		self._focusGeneration += 1
		self._helperKeys()
		# Accessibility trouble is looked for where the user stays a moment, and help offered (helpoffer.py).
		helpOffers = getattr(self, "helpOffers", None)
		if helpOffers is not None:
			helpOffers.focusMoved()
		try:
			localmedia.warmUp(obj.appModule.appName)
		except Exception:
			pass  # objects can die at any time
		try:
			self._sayChatPhoto(obj)
		except Exception:
			log.debugWarning("VisionClaw: WinZapp photo check failed", exc_info=True)
		if not self._hasData:
			return
		try:
			self._checkFocus(obj, self._focusGeneration)
		except Exception:
			# Never let this break NVDA's own focus handling.
			log.debugWarning("VisionClaw: focus check failed", exc_info=True)

	def event_foreground(self, obj, nextHandler):
		if self._isQuiet(obj):
			return
		nextHandler()
		self._helperKeys()
		follower = getattr(self, "programFollower", None)
		if follower is not None and self._hasData:
			# Never lets an error reach NVDA (Follower.foreground).
			follower.foreground(obj)

	def _helperKeys(self):
		"""Another program may be in front, with hotkeys of its own helpers: Linda has to be told of them (onlinux/heldkeys.py)."""
		if host.LINUX:
			from .onlinux import heldkeys
			heldkeys.changed(self)

	def _isQuiet(self, obj):
		"""True for focus changes caused by fetching a WinZapp photo: the viewer it opens, which is hidden at once, and
		WinZapp getting the focus back on the same message."""
		if time.monotonic() > self._quietUntil:
			return False
		try:
			app = (obj.appModule.appName or "").lower()
			if app in winzapp.VIEWER_APPS:
				return True
			if winzapp.isWinZapp(app):
				# The window coming back to the front, or the message the user is still on.
				return obj.windowHandle == self._quietTop or (self._quietFocus is not None and obj == self._quietFocus)
		except Exception:
			log.debugWarning("VisionClaw: quiet check failed", exc_info=True)
		return False

	# --- Photos in WinZapp ---

	def _chatPhotoTarget(self, obj):
		"""(WinZapp window, Open image button, message key) when obj is a selected photo message in WinZapp, else None."""
		appModule = _safe(lambda: obj.appModule)
		if appModule is None or not winzapp.isWinZapp(appModule.appName) or obj.role != controlTypes.Role.LISTITEM:
			return None
		if controlTypes.State.SELECTED not in obj.states:
			return None  # the button belongs to the selected message
		top = api.getForegroundObject().windowHandle
		appDir = os.path.dirname(_safe(lambda: appModule.appPath) or "")
		button = winzapp.openImageButton(top, winzapp.openImageNames(appDir))
		if not button:
			return None
		return top, button, winzapp.messageKey(winzapp.chatName(obj.windowHandle), obj.name)

	def _sayChatPhoto(self, obj):
		"""On a WinZapp photo message that was described before, say what the photo shows."""
		appName = _safe(lambda: obj.appModule.appName)
		if not winzapp.isWinZapp(appName) or obj.role != controlTypes.Role.LISTITEM:
			return
		text = self.chatPhotos.get(winzapp.messageKey(winzapp.chatName(obj.windowHandle), obj.name))
		if text:
			# Translators: Spoken after a WinZapp photo message, before what its photo shows.
			ui.message(_("Image: ") + text)

	def _describeChatPhoto(self, obj):
		"""NVDA+Alt+A on a photo message in WinZapp. Returns False if obj is not one."""
		target = self._chatPhotoTarget(obj)
		if target is None:
			return False
		key = target[2]
		mode = self._pressMode()
		fetch = self._chatFetch
		if fetch is not None and fetch["key"] == key and fetch["image"] is None and not fetch["cancel"].is_set():
			fetch["mode"] = mode  # a second press while the photo is still coming
			return True
		if mode == QUICK:
			saved = self.chatPhotos.get(key)
			if saved:
				ui.message(saved)
				return True
		elif self._chatPhoto is not None and self._chatPhoto[0] == key:
			self._describeChatPhotoNow(key, self._chatPhoto[1], mode)
			return True
		if not self._dataReady():
			self.showDataDialog()
			return True
		self._startChatFetch(target, mode)
		return True

	def _startChatFetch(self, target, mode):
		"""Get the photo of a WinZapp message in the background, then describe it."""
		top, button, key = target
		if self._chatFetch is not None:
			self._chatFetch["cancel"].set()
		focus = api.getFocusObject()
		fetch = self._chatFetch = {"key": key, "mode": mode, "image": None, "cancel": threading.Event(), "focus": focus}
		self._quietFocus = focus
		self._quietTop = top
		self._quietUntil = time.monotonic() + winzapp.FETCH_SECONDS + winzapp.VIEWER_SECONDS

		def onPhoto(image):
			fetch["image"] = image if image is not None else False
			wx.CallAfter(self._chatPhotoReady, fetch)

		def run():
			try:
				winzapp.fetchPhoto(top, button, fetch["cancel"], onPhoto)
			except Exception:
				log.error("VisionClaw: could not get the photo from WinZapp", exc_info=True)
				if fetch["image"] is None:
					onPhoto(None)
			finally:
				if self._chatFetch is fetch:
					self._quietUntil = time.monotonic() + CHAT_PHOTO_QUIET_SECONDS

		def stillComing():
			if fetch["image"] is None and not fetch["cancel"].is_set() and self._chatFetch is fetch:
				# Translators: Spoken when a WinZapp photo takes a while, usually because it is being downloaded.
				ui.message(_("Getting the photo"))

		threading.Thread(target=run, name="visionClaw-winzapp", daemon=True).start()
		if mode != AUTO:
			wx.CallLater(CHAT_PHOTO_WAIT_MS, stillComing)

	def _chatPhotoReady(self, fetch):
		if fetch["cancel"].is_set() or self._chatFetch is not fetch:
			return
		if fetch["image"] is False:
			if fetch["mode"] != AUTO:
				_sound("error")
				# Translators: Reported when WinZapp did not give VisionClaw the photo of a message.
				ui.message(_("Could not get the photo from WinZapp."))
			return
		key, image = fetch["key"], fetch["image"]
		self._chatPhoto = (key, image)
		if fetch["mode"] == AUTO and api.getFocusObject() != fetch["focus"]:
			# The user moved on: describe it quietly, so it is ready when they come back.
			self._queueBackground(self._chatPhotoJob(key, image), ("chat", key))
			return
		self._describeChatPhotoNow(key, image, fetch["mode"])

	def _chatPhotoJob(self, key, image):
		prompt = _contextPrompt(CHAT_PHOTO_CONTEXT) + prompts.part("brief") + _languageInstruction()

		def run(cancel):
			text = self._backgroundDescribe(image, prompt, 80, conf()["quickSize"], cancel, prompts.seeing())
			if text is None:
				return False
			if text and not self.chatPhotos.get(key):
				self.chatPhotos.set(key, " ".join(_clean(text).split()))
			return True
		return run

	def _describeChatPhotoNow(self, key, image, mode):
		def onDone(text, doneMode):
			# The short description is the one said on the message; a detailed one is kept only if there is none.
			if doneMode == QUICK or not self.chatPhotos.get(key):
				self.chatPhotos.set(key, " ".join(_clean(text).split()))

		# Translators: What is described, as a status update says it: "Still describing the screen".
		self._describe(image, mode, context=CHAT_PHOTO_CONTEXT, onDone=onDone, what=_("the photo"))

	def _checkFocus(self, obj, generation):
		c = conf()
		if c["autoDescribe"] and self._autoPhoto(obj, generation):
			return
		# Objects without a name are named by self.namer, which NVDA asks for the focused object's name.
		if not c["autoDescribe"] or not autodescribe.isUnlabeled(obj.name):
			return
		role = obj.role
		if role == controlTypes.Role.GRAPHIC:
			ti = obj.treeInterceptor
			if ti is None or ti.passThrough:  # browse mode is handled while reading
				wx.CallLater(150, self._autoCapture, lambda: obj.location, self._autoGeneration, None, None,
					_windowContext())

	# --- Automatic descriptions of photos: in messages of any app, and in image viewers ---

	def _autoPhoto(self, obj, generation):
		"""Describe a photo where the focus landed, once the user stays there for a moment. Returns True if obj is a
		photo message or the focus is in an image viewer, so nothing else needs checking."""
		if self._viewerName(api.getForegroundObject()):
			wx.CallLater(VIEWER_DELAY_MS, self._autoViewer)
			return True
		if obj.role not in PHOTO_HOLDER_ROLES and not (
				host.LINUX and explorer.isItem(obj) and explorer.isExplorer(_safe(lambda: obj.appModule.appName))):
			return False
		if explorer.isExplorer(_safe(lambda: obj.appModule.appName)):
			# Image files in File Explorer and on the desktop are described from the file, not the thumbnail.
			wx.CallLater(AUTO_FOCUS_DELAY_MS, self._autoExplorerFile, obj, generation)
			return True
		target = self._chatPhotoTarget(obj)
		if target is not None:
			if not self.chatPhotos.get(target[2]):  # a described one was already said with the message
				wx.CallLater(AUTO_FOCUS_DELAY_MS, self._autoChatPhoto, obj, target, generation)
			return True
		loc = obj.location
		if winzapp.isWinZapp(_safe(lambda: obj.appModule.appName)) or not loc or loc.height < imaging.PHOTO_MIN_SIDE:
			return False
		wx.CallLater(AUTO_FOCUS_DELAY_MS, self._autoMessagePhoto, obj, generation)
		return False

	def _stillThere(self, generation):
		return generation == self._focusGeneration and not scriptHandler.isScriptWaiting()

	def _autoChatPhoto(self, obj, target, generation):
		if self._stillThere(generation) and self._dataReady():
			self._startChatFetch(target, AUTO)

	def _autoMessagePhoto(self, obj, generation):
		"""A message in a chat app that shows its photo on screen, like WhatsApp or Telegram."""
		if not self._stillThere(generation) or not self._dataReady():
			return
		loc = _safe(lambda: obj.location)
		if not loc or loc.width <= 0 or loc.height <= 0:
			return
		bbox = _bbox(loc)
		image = self._grabOrReport(bbox, quiet=True)
		if image is None:
			return
		photo = _safe(lambda: self._photoIn(obj, bbox, image))
		if not photo:
			return
		image = image.crop(photo)
		if autodescribe.isBlank(image):
			return
		key = hashlib.sha1(image.tobytes()).hexdigest()
		cached = self._autoCache.get(key)
		if cached:
			self._autoCache.move_to_end(key)
			ui.message(_("Image: ") + _clean(cached))
			return
		self._describeMessagePhoto(image, AUTO, _safe(lambda: obj.appModule.appName), cacheKey=key, generation=generation)

	def _describeMessagePhoto(self, preview, mode, appName, cacheKey=None, generation=None):
		"""Describe a photo cut from a chat message. If the app keeps the full-size photo as a file, like Unigram, that
		is found in the background and described instead, so small text can be read. With a focus generation, it is
		dropped if the user moved on meanwhile."""
		context = _windowContext() + [("shown", "a photo someone sent in a chat")]
		if not localmedia.folders(appName):
			# Translators: What is described, as a status update says it: "Still describing the screen".
			self._describe(preview, mode, cacheKey=cacheKey, context=context, screen=True, what=_("the photo"))
			return
		self._originalRequest += 1
		request = self._originalRequest

		def describe(image):
			# Only the newest request: a second press replaces the first.
			if request != self._originalRequest or (generation is not None and not self._stillThere(generation)):
				return
			# Translators: What is described, as a status update says it: "Still describing the screen".
			self._describe(image, mode, cacheKey=cacheKey, context=context, screen=True, what=_("the photo"))

		def find():
			path = localmedia.findOriginal(preview, appName)
			image = viewers.openImage(path) if path else None
			wx.CallAfter(describe, image if image is not None else preview)

		threading.Thread(target=find, name="visionClaw-original", daemon=True).start()

	@staticmethod
	def _viewerName(fg):
		"""The image file name in the title of the window in front, like "beach.jpg - Photos", or None."""
		return viewers.imageName(_safe(lambda: fg.name))

	def _describeViewerImage(self):
		"""In an image viewer, describe the image file it shows at full quality. Returns False if not in one."""
		if not self._viewerName(api.getForegroundObject()):
			return False
		found = viewers.imageInWindow(_safe(lambda: api.getForegroundObject().name))
		# If the file was not found, the screen is described instead.
		return bool(found) and self._describeFile(found[0], self._pressMode())

	@staticmethod
	def _fileKey(path):
		try:
			return f"file:{path}:{os.path.getmtime(path)}"
		except OSError:
			return None

	def _describeFile(self, path, mode):
		"""Describe an image file. Returns False if it cannot be read, like a format VisionClaw does not know."""
		key = self._fileKey(path)
		if mode == AUTO:
			cached = self._autoCache.get(key)
			if cached:
				self._autoCache.move_to_end(key)
				ui.message(_("Image: ") + _clean(cached))
				return True
		image = viewers.openImage(path)
		if image is None:
			return False
		# Translators: What is described, as a status update says it: "Still describing the screen".
		self._describe(image, mode, cacheKey=key, context=[("file name", os.path.basename(path))], what=_("the picture file"),
			path=path)
		return True

	def _explorerImage(self, obj):
		"""The image file an item in File Explorer or on the desktop stands for, or None."""
		if not explorer.isExplorer(_safe(lambda: obj.appModule.appName)) or not explorer.isItem(obj):
			return None
		fg = api.getForegroundObject()
		return explorer.imageFile(_safe(lambda: fg.windowHandle), obj.name, _safe(lambda: explorer.isDesktop(fg)))

	def _autoExplorerFile(self, obj, generation):
		if not self._stillThere(generation) or not self._dataReady():
			return
		path = _safe(lambda: self._explorerImage(obj))
		if path:
			self._describeFile(path, AUTO)

	def _autoViewer(self):
		"""An image viewer is in front: describe its photo once."""
		if not conf()["autoDescribe"] or not self._dataReady() or time.monotonic() < self._quietUntil:
			return
		found = viewers.imageInWindow(_safe(lambda: api.getForegroundObject().name))
		if not found:
			return
		path = found[0]
		key = self._fileKey(path)
		if key is None or key == self._viewerShown:
			return  # the focus moved inside the viewer; this photo was already said
		self._viewerShown = key
		self._describeFile(path, AUTO)

	def event_nameChange(self, obj, nextHandler):
		nextHandler()
		# A viewer shows the next photo by changing its title.
		try:
			if conf()["autoDescribe"] and obj == api.getForegroundObject() and self._viewerName(obj):
				wx.CallLater(VIEWER_DELAY_MS, self._autoViewer)
		except Exception:
			log.debugWarning("VisionClaw: viewer title check failed", exc_info=True)

	@script(
		# Translators: Description of a command in the Input Gestures dialog.
		description=_(
			"Turns object names on or off. When on, every object that is truly unlabelled, with no label from Windows, "
			"the browser or the program, is named by the local model wherever you move, in browse mode too, and the name "
			"is saved."),
		gesture="kb:NVDA+alt+b",
	)
	def script_toggleIconLabeler(self, gesture):
		on = not conf()["iconLabeler"]
		conf()["iconLabeler"] = on
		self.namer.refresh()
		if on and not self._dataReady():
			self.showDataDialog()
		text = (
			# Translators: Reported when object names are turned on.
			_("Object names on") if on
			# Translators: Reported when object names are turned off.
			else _("Object names off")
		)
		if on and not conf()["objectNamesTold"]:
			conf()["objectNamesTold"] = True
			text += ". " + self._objectNamesAdvice()
		ui.message(text)

	@script(
		# Translators: Description of a command in the Input Gestures dialog.
		description=_(
			"Asks the local model to name the object where you are, in browse mode the control or picture at the "
			"cursor, from its picture: also where object names left it alone or could not name it, and where it has a "
			"label you do not understand. The name is said and saved."),
		gesture="kb:NVDA+shift+alt+b",
	)
	def script_nameByModel(self, gesture):
		if not self._dataReady():
			self.showDataDialog()
			return
		focus = api.getFocusObject()
		try:
			from . import overlay
		except ImportError:
			overlay = None
		if overlay is not None and isinstance(getattr(focus, "recognizer", None), overlay.OverlayRecognizer):
			# Translators: Said when NVDA+Shift+Alt+B is pressed in the overlay, whose items already come from the picture.
			ui.message(_("The overlay's items are read from the picture already. NVDA+Alt+N gives one your own name."))
			return
		try:
			why = self.namer.askHere()
		except Exception:
			log.error("VisionClaw: the object here could not be read for naming", exc_info=True)
			# Translators: Reported when there is nothing at the review position that can be named.
			why = _("Nothing here can be named.")
		if why:
			ui.message(why)

	def _objectNamesAdvice(self):
		"""Said once, the first time object names are turned on: a small model is best for fixes made on the fly
		(claw/naming.py firstTimeText). A suggestion; nothing is changed."""
		entry = _safe(lambda: self.runtime.entry(VISION)) if self._dataReady() else None
		return naming.firstTimeText(
			(entry or {}).get("name", ""), policy.roleName(VISION, policy.isOneModel(self.runtime)),
			# Translators: Said once, the first time object names are turned on. {size} is a number, such as 7.
			said=_("This is said once: object names are accessibility fixes made on the fly, as you move, so a small "
				"model, {size}B or smaller, is best for them: it names an object quickly."),
			# Translators: Said after the sentence above when the model in use is larger. {model} is "vision model" or
			# "model"; {name} is the model's name, such as "Qwen3.5 9B".
			larger=_("The {model} you use now, {name}, is larger, so names may come slowly."),
			# Translators: The last sentence said the first time object names are turned on.
			choose=_("You can choose another model in the models window, NVDA+Alt+M."))

	@script(
		# Translators: Description of a command in the Input Gestures dialog.
		description=_(
			"Gives your own name to the object where you are, in browse mode to the control or picture at the cursor, "
			"or to the current item in the overlay. Press twice to open the window of saved object names."),
		gesture="kb:NVDA+alt+n",
	)
	def script_nameItem(self, gesture):
		later = getattr(self, "_nameLater", None)
		if scriptHandler.getLastScriptRepeatCount() > 0:
			if later is not None:
				later.Stop()
			self._nameLater = None
			self.showNames()
			return
		# Pressed once: wait for a second press before the naming window opens.
		self._nameLater = wx.CallLater(NAME_TWICE_MS, self._nameHere)

	def _nameHere(self):
		self._nameLater = None
		focus = api.getFocusObject()
		recognizer = getattr(focus, "recognizer", None)
		try:
			from . import overlay
		except ImportError:
			overlay = None
		if overlay is not None and isinstance(recognizer, overlay.OverlayRecognizer):
			result = recognizer.lastResult
			try:
				offset = focus.makeTextInfo(textInfos.POSITION_CARET)._startOffset
			except Exception:
				offset = None
			item = result.itemAt(offset) if result is not None and offset is not None else None
			if item is None:
				# Translators: Reported when there is no overlay item to name at the cursor.
				ui.message(_("No item here to name."))
				return
			app = recognizer.app

			def onName(name):
				self.labels.setUser(app, item["key"], name)
				recognizer.namesChanged()
				# The naming window took the focus away from the overlay, so open it again on the same item.
				self._overlayItem = name or item["text"]
				wx.CallLater(400, self.openOverlay, True)

			self._askName(item["text"], onName)
			return
		try:
			here = self.namer.current()
		except Exception:
			log.error("VisionClaw: the object here could not be read for naming", exc_info=True)
			here = None
		if not isinstance(here, dict):
			# Translators: Reported when there is nothing at the review position that can be named.
			ui.message(here or _("Nothing here can be named."))
			return
		self._askName(here["name"] or "", lambda name: self.namer.giveName(here, name))

	def showNames(self, parent=None):
		"""The window of saved object names: change, forget, share and add shared names (namesui.py)."""
		from . import namesui
		namesui.show(self, parent)

	def _askName(self, current, onName):
		def show():
			# Translators: Title and prompt of the window for naming a button or overlay item.
			dlg = wx.TextEntryDialog(gui.mainFrame, _("Name (leave empty to remove your name):"), _("VisionClaw name"),
				value=current)
			gui.mainFrame.prePopup()
			try:
				ok = dlg.ShowModal() == wx.ID_OK
				name = dlg.GetValue().strip()
			finally:
				dlg.Destroy()
				gui.mainFrame.postPopup()
			if ok:
				onName(name)
				# Translators: Reported after a name was saved or removed.
				ui.message(_("Name saved") if name else _("Name removed"))

		wx.CallAfter(show)

	# --- The overlay for inaccessible windows ---

	def captureForOverlay(self, box):
		try:
			return self._grab(box)
		except curtain.CurtainBlocked:
			raise RuntimeError(_curtainBlockedMessage())

	@script(
		# Translators: Description of a command in the Input Gestures dialog.
		description=_(
			"Opens the overlay: the current window as a list of its texts and icons. "
			"Enter clicks an item in the real window, Escape closes."
		),
		gesture="kb:NVDA+alt+o",
	)
	def script_overlay(self, gesture):
		self.openOverlay()

	def openOverlay(self, restore=False):
		try:
			from contentRecog import RecogImageInfo, recogUi
			from . import overlay
		except ImportError:
			log.debugWarning("VisionClaw: content recognition is not available", exc_info=True)
			return
		focus = api.getFocusObject()
		if isinstance(focus, overlay.OverlayDocument):
			if not restore:
				# Pressing NVDA+Alt+O again closes the overlay.
				focus.script_exit(None)
			return
		fg = api.getForegroundObject()
		loc = _windowBox(fg)
		app = _safe(lambda: fg.appModule.appName) or "?"
		recognizer = overlay.OverlayRecognizer(self, app, live=conf()["overlayLive"], underCurtain=curtain.isOn(),
			title=_safe(lambda: fg.name) or "")
		try:
			imageInfo = RecogImageInfo.createFromRecognizer(loc.left, loc.top, loc.width, loc.height, recognizer)
		except ValueError:
			ui.message(_("This window has no location on screen."))
			return
		# The same steps as NVDA's own recognizeNavigatorObject, but with the overlay's own document.
		if getattr(recogUi, "_activeRecog", None):
			recogUi._activeRecog.cancel()
		recogUi._activeRecog = recognizer
		if not restore:
			sounds.play("overlayOpen")
			# Translators: Reported while the overlay is being prepared.
			ui.message(_("Overlay"))
		try:
			# NVDA creates its objects from keyword arguments only.
			document = overlay.OverlayDocument(
				plugin=self, restoreText=self._overlayItem if restore else None, recognizer=recognizer,
				imageInfo=imageInfo,
			)
			document.start()
		except Exception:
			log.error("VisionClaw: could not open the overlay", exc_info=True)
			self.overlayClosed()
			sounds.play("error")
			# Translators: Reported when the overlay could not be opened.
			ui.message(_("Could not open the overlay."))
			return
		self._overlayWindow = _handleOf(fg)
		self._overlayDoc = document

	def overlayClicked(self, itemText):
		"""An item was clicked. A click can open another window, so for a moment the overlay follows the window
		in front. Without live updates, show the result of the click once the window has reacted."""
		self._overlayItem = itemText
		self._overlayFollowUntil = time.monotonic() + OVERLAY_FOLLOW_SECONDS
		doc = self._overlayDoc
		if doc is not None and not doc.recognizer.allowAutoRefresh:
			wx.CallLater(OVERLAY_REOPEN_MS, self._refreshOverlayNow, doc)

	def _overlayLeft(self):
		"""True if the user has moved to another window, not just clicked something that opened one."""
		fg = api.getForegroundObject()
		return (_handleOf(fg) != self._overlayWindow
			and time.monotonic() > self._overlayFollowUntil)

	def overlayClosed(self):
		# Icons not named yet are not needed now; naming them would only hold up the next description.
		icons = [item for item in list(self._background) if item[1][0] == "icon"]
		for item in icons:
			try:
				self._background.remove(item)
			except ValueError:
				pass
			self._backgroundKeys.discard(item[1])
		key = self._backgroundKey
		if key is not None and key[0] == "icon":
			self._backgroundKeys.discard(key)
			self._backgroundCancel.set()
		self._iconsQueued.clear()
		self._iconsCounted(dropped=True)
		self._overlayWindow = None
		self._overlayItem = None
		self._overlayFollowUntil = 0
		self._overlayDoc = None

	def _holdOverlay(self, obj):
		"""The real window took the focus, for example after a click. Keep NVDA in the overlay, silently, and
		update it in place: the same window refreshes, a new window replaces the contents.
		Returns False if the overlay should close, because the user moved to another program."""
		from . import overlay
		doc = self._overlayDoc
		if isinstance(obj, overlay.OverlayDocument):
			return False
		if self._overlayLeft():
			self.overlayClosed()
			return False
		fg = api.getForegroundObject()
		# Escape goes back to the real control that has the focus now. Set first: NVDA builds the focus
		# ancestors from it.
		doc.parent = obj
		try:
			api.setFocusObject(doc)
		except Exception:
			log.debugWarning("VisionClaw: could not keep the overlay", exc_info=True)
			self.overlayClosed()
			return False
		handle = _handleOf(fg)
		if handle != self._overlayWindow:
			self._retargetOverlay(doc, fg)
			self._overlayWindow = handle
		doc.recognizer.namesChanged()  # read the window again even if it looks the same
		doc.keepAlive()
		return True

	def _retargetOverlay(self, doc, fg):
		"""Point the overlay at a new window."""
		from contentRecog import RecogImageInfo
		loc = _windowBox(fg)
		recognizer = doc.recognizer
		recognizer.app = _safe(lambda: fg.appModule.appName) or "?"
		recognizer.title = _safe(lambda: fg.name) or ""
		try:
			doc.imageInfo = RecogImageInfo.createFromRecognizer(loc.left, loc.top, loc.width, loc.height, recognizer)
		except ValueError:
			return
		doc.newWindow()

	def _refreshOverlayNow(self, doc):
		if doc is self._overlayDoc and api.getFocusObject() is doc:
			doc.refreshNow()

	# --- Image sources ---

	@staticmethod
	def _grab(bbox=None):
		return curtain.capture(bbox)

	def _grabOrReport(self, bbox=None, quiet=False):
		"""Take a picture of the screen. Returns None, and unless quiet tells the user, if that is not possible."""
		try:
			return self._grab(bbox)
		except curtain.CurtainBlocked:
			if not quiet:
				ui.message(_curtainBlockedMessage())
			return None
		except Exception:
			log.error("VisionClaw: could not capture the screen", exc_info=True)
			if quiet:
				return None
			# Translators: Reported when the screen could not be captured.
			ui.message(_("Could not take a picture of the screen."))
		return None

	@script(
		# Translators: Description of a command in the Input Gestures dialog.
		description=_("Describes the current element. Press twice for a detailed description in a window."),
		gesture="kb:NVDA+alt+a",
	)
	def script_describeElement(self, gesture):
		obj = api.getNavigatorObject()
		# WinZapp never shows photos on screen; its photo messages are described from the photo itself.
		try:
			if obj and self._describeChatPhoto(obj):
				return
		except Exception:
			log.error("VisionClaw: WinZapp photo failed", exc_info=True)
		# In an image viewer, the photo itself is described, unless a button is chosen.
		if obj and _safe(lambda: obj.role not in ICON_ROLES) and self._describeViewerImage():
			return
		# An image file in File Explorer or on the desktop: the file itself, without opening it.
		path = obj and _safe(lambda: self._explorerImage(obj))
		if path and self._describeFile(path, self._pressMode()):
			return
		loc = obj.location if obj else None
		if not loc or loc.width <= 0 or loc.height <= 0:
			# Translators: Reported when the current element has no position on screen.
			ui.message(_("This element has no location on screen."))
			return
		bbox = _bbox(loc)
		context = _windowContext() + [
			("element type", _safe(lambda: obj.role.displayString)),
			("element name", _safe(lambda: obj.name)),
		]
		image = self._grabOrReport(bbox)
		if image is None:
			return
		# A message with a photo, like in WhatsApp or Telegram: describe the photo, not the name and time around it.
		photo = _safe(lambda: self._photoIn(obj, bbox, image))
		if photo:
			self._describeMessagePhoto(image.crop(photo), self._pressMode(), _safe(lambda: obj.appModule.appName))
			return
		# Translators: What is described, as a status update says it: "Still describing the screen".
		self._describe(image, self._pressMode(), context=context, screen=True, what=_("the current element"))

	@staticmethod
	def _photoIn(obj, bbox, image):
		"""Where the photo is in a picture of a message, in image pixels, or None. The app's own picture element is
		used if it has one; otherwise the photo is found in the pixels."""
		if obj.role not in PHOTO_HOLDER_ROLES:
			return None
		best, seen, todo = None, 0, [(obj, 0)]
		while todo and seen < PHOTO_SEARCH_OBJECTS:
			current, depth = todo.pop(0)
			seen += 1
			children = current.children or ()
			if current is not obj and _isPhotoElement(current, children):
				loc = current.location
				if loc and min(loc.width, loc.height) >= imaging.PHOTO_MIN_SIDE:
					if best is None or loc.width * loc.height > best.width * best.height:
						best = loc
			if depth < PHOTO_SEARCH_DEPTH:
				todo.extend((child, depth + 1) for child in children)
		if best is not None:
			left, top = max(best.left, bbox[0]) - bbox[0], max(best.top, bbox[1]) - bbox[1]
			right = min(best.left + best.width, bbox[2]) - bbox[0]
			bottom = min(best.top + best.height, bbox[3]) - bbox[1]
			if right - left >= imaging.PHOTO_MIN_SIDE and bottom - top >= imaging.PHOTO_MIN_SIDE:
				return (left, top, right, bottom)
		return imaging.findPhoto(image)

	@script(
		# Translators: Description of a command in the Input Gestures dialog.
		description=_("Describes the current window. Press twice for a detailed description in a window."),
		gesture="kb:NVDA+alt+w",
	)
	def script_describeWindow(self, gesture):
		if self._describeViewerImage():
			return
		image = self._grabOrReport(_bbox(_windowBox(api.getForegroundObject())))
		if image is not None:
			# Translators: What is described, as a status update says it: "Still describing the screen".
			self._describe(image, self._pressMode(), context=_windowContext(), screen=True, what=_("the window"))

	@script(
		# Translators: Description of a command in the Input Gestures dialog.
		description=_("Describes the whole screen. Press twice for a detailed description in a window."),
		gesture="kb:NVDA+alt+f",
	)
	def script_describeScreen(self, gesture):
		image = self._grabOrReport()
		if image is not None:
			# Translators: What is described, as a status update says it: "Still describing the screen".
			self._describe(image, self._pressMode(), context=_windowContext(), screen=True, what=_("the screen"))

	@script(
		# Translators: Description of a command in the Input Gestures dialog.
		description=_(
			"Describes the image or image file on the clipboard. Press twice for a detailed description in a window."
		),
		gesture="kb:NVDA+alt+d",
	)
	def script_describeClipboard(self, gesture):
		from PIL import Image
		try:
			if host.LINUX:
				from .onlinux import picture
				content = picture.fromClipboard()
			else:
				from PIL import ImageGrab
				content = ImageGrab.grabclipboard()
		except Exception as e:
			if host.LINUX:
				ui.message(str(e))  # a whole sentence, where a program that is needed for it is not installed
				return
			log.debugWarning("VisionClaw: could not read clipboard", exc_info=True)
			content = None
		context = []
		if isinstance(content, list):
			for path in content:
				try:
					img = Image.open(path)
					img.load()
					content = img
					context = [("file name", os.path.basename(path))]
					break
				except Exception:
					continue
			else:
				content = None
		if content is None:
			# Translators: Reported when there is no image on the clipboard.
			ui.message(_("No image or image file on the clipboard."))
			return
		# Translators: What is described, as a status update says it: "Still describing the screen".
		self._describe(content, self._pressMode(), context=context, what=_("the image on the clipboard"))


def _clean_paragraphs(text):
	return "\n".join(_clean(line) for line in text.splitlines() if _clean(line))


if globalVars.appArgs.secure:
	# Do not run on secure screens such as the Windows sign-in screen.
	GlobalPlugin = globalPluginHandler.GlobalPlugin  # noqa: F811
