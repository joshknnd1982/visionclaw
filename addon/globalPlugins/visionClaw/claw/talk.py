# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Plain talk in the Ask window, as plain logic: a greeting, a joke, a story, an opinion, a text to be written, a question about the
world.

The owner, 2026-12-22: "visionclaw code should be smart enough to know that I want to code, run various terminal commands, or just
chat, all based on user prompts, just like how frontier cloud models do." Before it, "tell me a joke" fitted no job, "write a poem
about snow" was typed into the window in front, and "what is the capital of France" ended with "nothing was found". Now:

  wish   the words can hardly be anything but talk: answered at once by the user's model, no other job and nothing on the computer
  may    a question or a wish that names nothing of this computer and points at nothing here: the job is offered to the model that
         chooses, and such a question is still looked up first (NVDA, the program, Windows, the user's own library and memories);
         only where nothing there answers it does the model answer from what it knows, and that is said

The VisionClaw chat has its own way of talking (claw/chatdo.py, chattools.py); this is for a request made anywhere else. No word of a
prompt here restricts a subject. No NVDA imports.
"""
import re
import time

from . import goose

JOB = TOOL = "just_talk"
# How long a talk goes on: a message within this many seconds of the last answer, with no other request between, goes on with it.
SECONDS = 15 * 60
TURNS = 4
_AGAIN = r"(?:\s+(?:there|again|now|today|everyone|all|friend|buddy|mate|visionclaw|then|to you(?: too)?|too|so much|very much|a lot))*"
_GREETS = re.compile(
	rf"^(?:(?:hi|hello|hey|hiya|howdy|yo|greetings|hey ho|(?:good )?(?:morning|afternoon|evening|day)|good night|goodbye|bye(?: bye)?|see you(?: later)?|"
	rf"thanks|thank you|thankyou|thx|cheers|ta|much appreciated|nice to meet you|welcome back){_AGAIN}[\s,.!?]*)+"
	r"(?:how(?:'?s| is| are) (?:it going|you|things|life|your day)(?: doing| going)?(?: today| tonight)?|(?:that|this|it) (?:really )?(?:helped|worked|was (?:great|lovely|helpful|good))(?: a lot)?)?$", re.IGNORECASE)
_HOW_ARE_YOU = re.compile(
	r"^(?:so |and )?(?:how(?:'?s| is| are) (?:it going|you|things|life|your day)(?: doing| going)?(?: today| tonight| this (?:morning|evening))?|what'?s up|are you (?:there|awake|ok(?:ay)?|alright)|"
	r"how do you (?:do|feel)(?: today)?|(?:can|could|may) (?:we|i) (?:just )?(?:talk|chat)\b(?!.* (?:instead|typing|voice|microphone)).*|(?:let'?s|let us|i(?:'d like| want| just want| would like)? to|just want to|wanna|i wanna) (?:just )?(?:talk|chat|have a (?:chat|talk))\b(?!.* (?:nvda|faster|slower|louder|instead|typing|voice|microphone)).*|talk to me|keep me company)$",
	re.IGNORECASE)
_PRAISE = re.compile(r"^you(?:'re| are)\s+(?:so |really |very |just |such an? |an? )*(?:great|good|awesome|amazing|the best|funny|kind|sweet|clever|smart|wonderful|lovely|brilliant|star|gem|life ?saver|helpful|nice)\b[\w ]{0,20}$", re.IGNORECASE)
_MOOD = re.compile(
	r"^(?:i(?:'m| am)|i(?:'ve| have) been|i feel|i(?:'ve| have)? had)\s+(?:(?:feeling|so|really|very|quite|rather|pretty|a|an|a bit|a little|kind of|just|such a|the)\s+)*"
	r"(?:bored|lonely|sad|down|tired|happy|excited|nervous|worried|anxious|stressed|angry|upset|fed up|blue|exhausted|proud|scared|rough|bad|long|hard|great|good|lovely|terrible|awful|wonderful|busy)\b"
	r"(?!.*\b(?:with|of|at) (?:the|this|my) (?:speech|voice|sound|window|program|computer|screen)\b).*$", re.IGNORECASE)
_TEXTS = (r"(?:jokes?|riddles?|story|stories|tales?|poems?|haikus?|limericks?|sonnets?|rhymes?|songs?|lyrics|ballads?|pep talk|(?:fun|interesting|random|surprising|strange) facts?|tongue twisters?|compliments?|bedtime story|proverbs?|quotes?|"
	r"something (?:funny|nice|interesting|cheerful|silly|clever|new|kind|encouraging|sweet|good|fun))")
_TELLS = re.compile(
	rf"^(?:tell|give|sing|write|make up|compose|invent|recite|say|share|think up|come up with|create|make|i want|i'd like|got|know)\s+(?:me |us |up )?(?:(?:a|an|another|any|some|one|one more|the|two|three|a few|your)\s+)?(?:(?!(?:named|called|about|from|in|on|file|folder)\b)[\w'-]+\s+){{0,3}}{_TEXTS}\b"
	r"(?!.*\b(?:file|folder|document|library|on (?:this|the) (?:page|screen|site)|on my (?:computer|pc)|i (?:saved|wrote)|window|here)\b)", re.IGNORECASE)
_IDEAS = re.compile(
	r"^(?:(?:give|tell) (?:me |us )(?:some |a few |an? |two |three |four |five |ten |\d+ )?(?:(?:good|quick|easy|fun|simple|new|cheap|nice|more) )*(?:ideas?|tips?|suggestions?|advice|recipes?|names? for)\b|(?:any|some) (?:ideas?|tips?|suggestions?|advice)\b(?! (?:how|why|what|where|which|when))|"
	r"suggest\s+(?:me\s+)?(?:some|an?|two|three|four|five|ten|\d+|something|names?)\b|(?:(?:help me|let'?s|can you) (?:to )?)?(?:think of|come up with|word|phrase|brainstorm|plan (?:a|my) (?:trip|meal|week|menu|party|holiday|birthday|garden)|decide (?:what|where|whether))\b|"
	r"brainstorm\b|what should i (?:cook|eat|wear|name|call my|read|give|buy|do (?:today|tonight|this|on))\b|recommend\s+(?:me\s+)?(?:some|an?|two|three|something)\b)", re.IGNORECASE)
_OPINION = re.compile(
	r"^(?:so |and |but )?(?:what(?:'s| is|s) your (?:favou?rite|opinion|view)\b|what do you (?:think|like|love|enjoy|feel) (?:about|of|to|best|most)?|do you (?:ever )?(?:like|love|enjoy|believe|dream|have feelings|prefer|get (?:bored|tired|lonely))\b|would you rather\b|who are your\b|"
	r"which do you (?:like|prefer)\b)", re.IGNORECASE)
_DRAFT = re.compile(
	r"^(?:write|draft|compose|word|phrase)\s+(?:out\s+|up\s+)?(?:(?:for\s+)?(?:me|us)\s+)?(?:a|an|some|another|one|two|three|four|five|\d+)\s+"
	r"(?!(?:[\w'+#-]+\s+){0,3}(?:powershell|one-liner|add-?on|addon|script|skill|macro|chain|hot\s*key|shortcut|text\s+file|file|folder|program|app|game|website|command|helper|scratchpad|memory|code|function|line|(?<!thank you )note)s?\b)", re.IGNORECASE)
# What is still about this computer although chatdo's words do not see it: the clock, what VisionClaw or the user did, his own things.
_OWN = re.compile(
	r"\bmy\b|\b(?:got|know|have|remember|kept?|stored?) (?:on|about|of) me\b|\b(?:did|have|has|had|were|was) (?:you|i)\b|\byou (?:made|did|changed|learned|have|say|said|told|got|found|just)\b|"
	r"\bi (?:say|said|just|did|made|saved?|wrote|asked|selected|typed)\b|(?<!how )\bdo (?:i|you|they|we)\b(?! (?:know|think|like))|\byou(?:r|'re| are)\b|\b(?:they|their|it|its|this|that|these|those|here|there(?! (?:in|on|are|is)\b))\b(?! (?:mean|is|are|take|cost|rain|snow|true|possible|safe|healthy|normal|better|worth|called|hurt)\b)|"
	r"\b(?:what(?:'s|s| is)? (?:the )?(?:time|date|day)|time is it|the bin|todays?|today's date|weather|title|selected|line|paragraph|word(?! (?!mean)\w)|heading|volume|speech|braille display|native helpers?|msaa|uia|ui automation|iaccessible\w*|scratchpads?|"
	r"skills?|chains?|layouts?|goose|qwen|gemma|llama|models?|toolbars?|buttons?|box|check ?box\w*|headings?|icons?|links?|ticked|checked|pic|pictures?|photos?|images?|shot|frame|chart|"
	r"graph|trend ?line|logo|background|error code|up to date|am i|running on|opening hours|the (?:shop|store|site|company))\b|\.\w{2,5}(?=\s|$)", re.IGNORECASE)
# Things of VisionClaw and of a window: a wish for ideas or an opinion that names one is about them.
_THINGS = re.compile(r"\b(?:skills?|chains?|layouts?|goose|qwen|gemma|llama|models?|quants?|toolbars?|buttons?|check ?box\w*|headings?|speech|braille|synthesi[sz]ers?|add-?ons?)\b", re.IGNORECASE)
_ASKS = re.compile(
	r"^(?:and |so |but |ok |okay )?(?:what|who|whom|whose|which|when|where|why|how|is|are|was|were|does|do|did|can|could|would|will|should|has|have|tell me (?:about|how|why|what|who|when|where|whether|if|more about|a bit about)|explain|describe how|define|compare|"
	r"teach me|i wonder|i want to know|give me|help me|translate|spell|summari[sz]e the|list)\b", re.IGNORECASE)
_state = {"at": None, "meant": ""}


def went(on):
	"""Told at the end of every request: whether it was talk, so that the next message may go on with it."""
	_state["at"] = time.monotonic() if on else None


def goesOn():
	return _state["at"] is not None and time.monotonic() - _state["at"] < SECONDS


def _plain(text):
	return " ".join(str(text or "").replace("’", "'").split()).strip().rstrip(".!?").strip()


def _computer(words):
	from . import chatdo  # chatdo reads planner, which reads this file
	return chatdo.aboutComputer(words) or chatdo._HERE.search(words) is not None


def ofComputer(text):
	"""Whether the words name something of this computer or point at something here."""
	return _computer(goose.plain(_plain(text)) or _plain(text))


def meant(text):
	"""The user's model said that this is talk (claw/intent.py): then it is also answered by it, where nothing here answers it."""
	_state["meant"] = _plain(text)


def _where(words):
	from . import chatdo
	return chatdo._WRITE_WHERE.search(words) is not None


def codes(text):
	"""Whether the words ask for a program to be written while Goose, which writes them, does not take it."""
	return goose.codes(text) and goose.jobOf(text) is None


def programs(text):
	"""Whether a request that came here is for a program: the words say so, or the user's model did (claw/planner.py)."""
	return codes(text) or not goose.takes() and _state.get("program") == _plain(text)


def meantProgram(text):
	_state["program"] = _plain(text)


def wish(text):
	"""Whether a request can hardly be anything but talk, by plain code."""
	words = _plain(text)
	if not words or len(words) > 1500:
		return False
	if _GREETS.match(words) or _HOW_ARE_YOU.match(words) or _PRAISE.match(words) or codes(words):
		return True
	bare = goose.plain(words) or words
	if _where(bare):
		return False
	if _TELLS.match(bare) or _DRAFT.match(bare):
		return True
	return bool((_MOOD.match(bare) or _IDEAS.match(bare) or _OPINION.match(bare)) and not _computer(bare) and not _THINGS.search(bare))


def may(text):
	"""Whether a request may be talk: it asks or wishes something, and names nothing of this computer or of the user's own things."""
	words = goose.plain(_plain(text)) or _plain(text)
	if not words:
		return False
	if wish(text) or _state["meant"] and _plain(text) == _state["meant"]:
		return True
	return bool(_ASKS.match(words)) and not _computer(words) and not _OWN.search(words)


def goesOnWith(text):
	"""Whether a message goes on with the talk before it: "another one", "why is that funny", "make it shorter"."""
	words = _plain(text)
	return goesOn() and bool(words) and len(words) <= 400 and not _computer(words) and re.match(
		r"^(?:(?:ok|okay|yes|no|and|so|but|well|haha|ha|lol|oh|hm+|cool|nice|great|now)[\s,]+)*(?:another|one more|again|more\b|tell me (?:more|another)|go on|why\b|who\b|what\b|how\b|when\b|where\b|really|is (?:it|that|he|she)|are they|can you|could you|"
		r"make (?:it|that|them|the (?:poem|story|joke|letter|message|text))\b|(?:a )?(?:shorter|longer|funnier|sadder|simpler|different|happier)\b|shorten|add\b|change (?:it|the (?:ending|title|name|last|first))\b|i (?:think|like|love|agree|don'?t|never|always|used)\b|that(?:'s| is| was)\b|"
		r"you(?:'re| are)\b|do you\b|the (?:first|second|last|third) one)\b", words, re.IGNORECASE) is not None


# --- What the model is told and what is said ---

TASK = (
	"The user talks with you, or asks you something or asks for a text. They may speak about any subject and tell you how to answer. Answer exactly that, in your own words, as in a "
	"conversation; a story, a poem or a letter is written out whole. You do nothing on the user's computer yourself, and never say that you did. Say plainly what you do not know.")
FROM_MODEL = "This is from what your model knows; nothing was looked up."
CODE = "Writing a program is done by Goose, the AI agent for it, and Goose is not set up here. To set it up, say: set up Goose. Then ask for the program again."
CODE_NAMED = "You chose that Goose writes a program only when you name it. Say: ask Goose to, and then what the program is to do."


def changing(text):
	"""What is said where an answer changes from day to day, which no model on this computer can know; "" else."""
	from . import websearch
	words = _plain(text)
	if not websearch.changes(words) or wish(text):
		return ""
	return f"The answer to that changes, and your model cannot know how it is today. Say: search the web for {websearch.plainQuery(words) or words}."


def label(text):
	"""Said after an answer to a question: where it is from. A greeting, a joke or a letter needs none."""
	words = goose.plain(_plain(text)) or _plain(text)
	return "" if wish(text) or goesOnWith(text) or not _ASKS.match(words) else FROM_MODEL
