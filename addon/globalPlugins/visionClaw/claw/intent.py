# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""What the user means, asked of the user's own model where plain code is not sure, as plain logic.

The owner, 2026-12-22: "visionclaw code, chat, and all other prompt dialogs must really lean on the user's installed models to lean
into user intent. this must be easy to use like various frontier cloud webUI models." So before a model is given the long list of jobs
(planner.classify), and before the chat takes a message for talk (chattools.py), it gets one small question with four answers:

  talk       a conversation, an answer about the world, a text written
  program    a program, game, script or website written, or one of the user's changed (Goose does it)
  command    done with a command or a command-line tool, or a question about one (claw/cmdline.py)
  computer   anything else on this computer: opened, read, found, changed, or asked about

What plain code is sure of is not asked (it is quick and was measured), and nothing the model says takes a question away: a program and a
command are asked about first, and every change asks for itself. Where the model reads slowly here, plain code's reading stands, and the
very smallest models are not asked. No NVDA imports.
"""
import re

from .llm import uncut

TALK, PROGRAM, COMMAND, COMPUTER, UNSURE = "talk", "program", "command", "computer", "unsure"
SYSTEM = (
	"You decide what a blind person wants from what they typed to VisionClaw. VisionClaw can talk about any subject, have programs written, run commands in a terminal, and work "
	"their computer, its programs and the NVDA screen reader. Answer with one word:\n"
	"- talk: they want to talk, to be told something about the world, or a text, idea or opinion from you\n"
	"- program: they want a program, game, script or website to be written, or one of their own to be changed\n"
	"- command: they want something done with a command or a command-line tool, or ask about one\n"
	"- computer: they want something opened, read, found, clicked, typed, set or changed on their computer, or ask about its screen, programs, files, settings or screen reader")
UNSURE_LINE = "\n- unsure: it could as well be talk as something to be done"
# A question that takes longer than this to read is not asked: plain code's reading stands.
MOST_SECONDS = 4.0


def affordable(rate):
	"""Whether the small question is worth its time here. rate: seconds the model reads 1000 characters in, or None where
	that is not known yet (runtime.readingRate)."""
	return rate is None or rate * len(SYSTEM) / 1000 <= MOST_SECONDS


def ways(available, unsure=False):
	"""The answers offered. available: which of TALK, PROGRAM and COMMAND VisionClaw can do here."""
	return [way for way in (TALK, PROGRAM, COMMAND) if way in available] + [COMPUTER] + ([UNSURE] if unsure else [])


def system(offered):
	kept = [line for line in SYSTEM.split("\n") if not line.startswith("- ") or line[2:].split(":")[0] in offered]
	return "\n".join(kept) + (UNSURE_LINE if UNSURE in offered else "")


def question(message, before="", where=""):
	return ((f"Where they are: {where}\n" if where else "") + (f"What they typed before it: \"{uncut(before)}\"\n" if before else "")
		+ f"They typed: \"{uncut(message)}\"\nWhat do they want?")


def schema(offered):
	return {"type": "object", "properties": {"wants": {"type": "string", "enum": list(offered)}}, "required": ["wants"]}


def read(answer, offered):
	"""The model's answer as one of the offered ways, or None."""
	said = str((answer or {}).get("wants", "") if isinstance(answer, dict) else "").strip().lower()
	return said if said in offered else None


# Jobs that a sentence typed in the description window can hand on, where its words are sure: nothing about a picture is among them.
HANDED = frozenset((
	"command_line", "goose_task", "goose_run", "goose_project", "open_thing", "open_website", "search_web", "change_setting", "system_volume", "file_task", "create_addon", "window", "media"))


def handsOn(text):
	"""Whether what is typed where a picture is described is something to be done, and no question about the picture: "open my Documents
	folder", "write a dice game in Python", "ping google.com". Plain code alone; a question is always the picture's."""
	from . import finder, planner  # planner reads this module
	words = " ".join(str(text or "").split())
	if not words or words.endswith("?") or planner.asksHowOrWhy(words) or _ABOUT_PICTURE.search(words) and finder.command(words) is None:
		return False
	return planner.hint(words) in HANDED


_ABOUT_PICTURE = re.compile(
	r"^(?:what|which|who|whose|where|when|is|are|was|were|does|do|did|has|have|can you (?:see|tell|read)|tell me|describe|read|count|look|say|name|list|explain|translate|spell|how)\b|\b(?:picture|image|photo|screenshot|shown|description|described)\b", re.IGNORECASE)
