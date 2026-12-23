# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - asking a model for one small thing: a JSON form that must match a schema, or a short text.
# The context size is chosen for each request from how long it is, and the reasoning level decides how much
# the model may think first. No NVDA dependencies.

import base64
import collections
import copy
import json
import re

from . import debuglog
from . import reading
from . import runtime as runtimeModule
from . import task as taskModule
from ..engine import EngineError

OFF, LOW, MEDIUM, HIGH = "off", "low", "medium", "high"
LEVELS = (OFF, LOW, MEDIUM, HIGH)
# How long the written-out reasoning before a JSON answer may be, in characters.
_THOUGHT_CHARS = {LOW: 160, MEDIUM: 400, HIGH: 900}
# Extra tokens a model with its own thinking mode may spend thinking before a text answer.
_THINK_TOKENS = {MEDIUM: 700, HIGH: 1800}


def thinkRoom(level):
	"""How many tokens a model may spend on its own thinking at a level of the user's setting; 0 where it does not think."""
	return _THINK_TOKENS.get(level, 0)


# Gemma 4's own thinking, the user's choice in the settings (gemmaThinking). The owner said on 2026-12-12: "ensures that
# visionclaw can optionally use gemma 4 thinking reasoning modes for all supported gemma 4 models, and let the user choose
# thinking modes from a combo box." Gemma 4 has one switch, read that day in Google's model card (google/gemma-4-12B-it,
# "Thinking Mode Configuration") and in the chat template of every Gemma 4 GGUF VisionClaw offers: enable_thinking puts the
# token <|think|> at the top of the system turn, and the model then writes its thoughts between <|channel>thought and
# <channel|> before the answer; without it the template gives the model an empty thought block, and it answers at once.
# VisionClaw's modes are how often it is switched on and how long the thinking may be:
#   follow: as the general setting "How much the models think before acting" says, as for every model (Medium and High
#     let a model think for itself before a written answer); the default, as VisionClaw did before.
#   off: never, whatever that setting says: the fastest answers.
#   short, long: before every written answer and every piece of code, with the room of Medium or of High.
# A form (LLM.json) is never answered with the model's own thinking, for every model: the form's rules would stop it
# writing its thoughts; a form gets VisionClaw's own written-out reasoning (THOUGHT) as before.
GEMMA_FOLLOW, GEMMA_OFF, GEMMA_SHORT, GEMMA_LONG = "follow", "off", "short", "long"
GEMMA_THINKING = (GEMMA_FOLLOW, GEMMA_OFF, GEMMA_SHORT, GEMMA_LONG)
_GEMMA_TOKENS = {GEMMA_SHORT: _THINK_TOKENS[MEDIUM], GEMMA_LONG: _THINK_TOKENS[HIGH]}
# The family a Gemma model's catalog entry names (catalog.GEMMA).
_GEMMA_FAMILY = "gemma"


# A form is never answered with Gemma 4's own thinking. Measured on 2026-12-12 with the engine b13030 (llama.cpp) and
# Gemma 4 E2B, 12B and 26B A4B: given a form (response_format), the engine lets an answer begin with a block of
# thoughts, and every Gemma 4 model took it although its thinking was off (enable_thinking false), until the few tokens
# of a form were gone: the answer was empty, and VisionClaw said "did not give a complete answer". With the engine's
# budget for thinking at 0 (the request's thinking_budget_tokens; its other name, reasoning_budget, changed nothing),
# each answered the form at once: E2B in 0.3 seconds, the 12B in 1.7, the 26B A4B in 0.9. A Qwen model is asked as
# before: its forms were measured without this.
NO_FORM_THINKING = {"thinking_budget_tokens": 0}


def _formThinking(runtime, role):
	"""What a form asks of the engine about the model's own thinking: none for a Gemma 4 model, nothing for any other."""
	try:
		entry = runtime.entry(role)
	except Exception:
		return {}
	return dict(NO_FORM_THINKING) if entry and entry.get("family") == _GEMMA_FAMILY else {}


def ownThinking(entry, reasoning, gemmaMode=GEMMA_FOLLOW):
	"""How many tokens a model may think for itself before a written answer, or 0 for none: only a model with its own
	thinking mode (the catalog's thinking); for Gemma 4 the user's mode (GEMMA_THINKING), else the reasoning level."""
	if not entry or not entry.get("thinking"):
		return 0
	if entry.get("family") == _GEMMA_FAMILY and gemmaMode != GEMMA_FOLLOW:
		return _GEMMA_TOKENS.get(gemmaMode, 0)
	return _THINK_TOKENS.get(reasoning, 0)
_IMAGE_TOKENS = 1300
THOUGHT = "reasoning"
# For an answer that copies what was looked up: the engine's setting against repeating is off (LLM.text, exact).
EXACT = {"dry_multiplier": 0}
# How much chance is in the answers after the first, when a small model's choice is voted on, and the first seed.
VOTE_TEMPERATURE = 0.7
VOTE_SEED = 1000
# The VisionClaw chat (converse): how long an answer may be at most, and how much chance is in it. A conversation is no
# form: a little chance keeps a small model from answering every message alike, and little enough that it does not make
# things up for it. First numbers, not measured yet (docs/PLAN-chatbot.md, Phase 9 measures them).
CHAT_TOKENS = 1500
CHAT_TEMPERATURE = 0.3


def _shownText(content):
	"""A message's content as text, for counting its tokens: the text of every part, and a picture as about what it costs."""
	if isinstance(content, list):
		return " ".join(
			str(part.get("text", "")) if isinstance(part, dict) and part.get("type") == "text" else "x" * (_IMAGE_TOKENS * 3)
			for part in content)
	return str(content or "")


class LLMError(EngineError):
	"""The model did not give a usable answer."""


def clip(text, chars):
	"""Cut text to a length a small model can take in, saying that it was cut. Only for what a model reads of
	results, notes, pages and code: never for the user's own words, never for what the user reads or hears, and
	never for the log (uncut)."""
	text = str(text or "").strip()
	return text if len(text) <= chars else text[:chars].rstrip() + CUT


# What clip puts at the end of a text it cut. The user never reads or hears it (tests/test_whole.py).
CUT = " ...[cut]"


def uncut(text):
	"""Text as it is, however long: for the user's own words wherever they go, and for everything the user reads
	or hears. The owner said on 2026-11-19: "ensure the whole prompt is always displayed no matter how long"."""
	return str(text or "").strip()


_MARKUP = re.compile(r"\*\*|__|`|^\s*#+\s*|^\s*[-*\u2022]\s+", re.MULTILINE)


class AsWritten(str):
	"""What a command or a program wrote: no Markdown, so its lines stay lines and every sign in it is its own."""


# A line that ends a clause already, also inside quotes or brackets: He whispers, "Over there."
_ENDED = re.compile(r"[.,:;!?][\"'\u201d\u2019)\]]*$")


def plainSpeech(text):
	"""Text as it should be spoken: one flowing line, without Markdown marks or list bullets."""
	if isinstance(text, AsWritten):
		return "\n".join(line.rstrip() for line in text.splitlines() if line.strip())
	lines = []
	for line in str(text or "").splitlines():
		line = " ".join(_MARKUP.sub("", line).split())
		if line:
			# A list item or heading becomes a clause of its own, so items are not run together.
			lines.append(line if _ENDED.search(line) else line + ",")
	spoken = " ".join(lines)
	return spoken[:-1] + "." if spoken.endswith(",") else spoken


# A key a model spelled out: a modifier, then "plus" and a key, once or more. NVDA writes keys of more than one word
# as one ("upArrow").
_KEY_MODIFIER = r"(?:NVDA|Control|Ctrl|Alt|Shift|Windows|Insert|Caps ?Lock)"
_KEY_NAME = (
	r"(?:(?:up|down|left|right) arrow|page (?:up|down)|caps ?lock|escape|esc|tab|enter|space|backspace|delete|home|"
	r"end|applications|f1[0-9]|f2[0-4]|f[1-9]|numpad ?[a-z0-9]+|[a-z0-9])")
_SPELLED_KEY = re.compile(
	rf"(?<![\w+]){_KEY_MODIFIER}(?:\s+plus\s+(?:{_KEY_MODIFIER}|{_KEY_NAME}))+(?![\w+])", re.IGNORECASE)
_KEY_WORDS = {"up arrow": "upArrow", "down arrow": "downArrow", "left arrow": "leftArrow", "right arrow": "rightArrow",
	"page up": "pageUp", "page down": "pageDown", "caps lock": "capsLock"}
# "Shift plus a click" holds Shift during a click: the "a" is a word there, and no key.
_WORD_AFTER = re.compile(
	r"\s+(click|mouse|key|letter|number|word|button|command|shortcut|combination|second|few|single|double)\b",
	re.IGNORECASE)


# A key a model said in words: a modifier, then more keys joined by commas, "and", "then" or "plus", as in "the Alt
# key and then the N key" and "the NVDA key, Control, and Escape together".
_SAID_JOIN = r"(?:\s*,\s*(?:and\s+)?(?:then\s+)?|\s+(?:and\s+then|and|then|plus|followed\s+by)\s+)"
_SAID_END = r"(?:\s+keys?)?(?:\s+(?:together|at\s+the\s+same\s+time|at\s+once|simultaneously))?"
_SAID_KEY = re.compile(
	rf"(?<![\w+])(?:the\s+)?{_KEY_MODIFIER}(?:\s+key)?(?:{_SAID_JOIN}(?:the\s+)?(?:{_KEY_MODIFIER}|{_KEY_NAME})(?:\s+key)?)+"
	rf"{_SAID_END}(?![\w+])", re.IGNORECASE)
_SAID_SURE = re.compile(r"\bkeys?\b|\btogether\b|\bsame time\b|\bat once\b|\bsimultaneously\b", re.IGNORECASE)


def _saidParts(said):
	"""The keys of a combination said in words, in order: "the NVDA key, Control, and Escape together" gives NVDA,
	Control, Escape."""
	said = re.sub(r"\s+(?:together|at\s+the\s+same\s+time|at\s+once|simultaneously)$", "", said.strip(), flags=re.IGNORECASE)
	parts = []
	for part in re.split(_SAID_JOIN, said, flags=re.IGNORECASE):
		part = re.sub(r"\s+keys?$", "", re.sub(r"^the\s+", "", part.strip(), flags=re.IGNORECASE), flags=re.IGNORECASE)
		if part:
			parts.append(part)
	return parts


def nvdaKeys(text, sources=()):
	"""Keys a model spelled out, "NVDA plus control plus escape", written as NVDA writes them, "NVDA+control+escape".
	Measured with Qwen3.5 4B on 2026-11-19 (tests/eval_answers.py): told to copy keys exactly, it answered "The key is
	NVDA plus t". Keys are written exactly as NVDA names them, and a braille display shows the words as they are.

	sources: the user's words and what was looked up. With them, a combination said in words with "and" or commas is
	written as it stands there, and only where it stands there: plain code never makes one key press out of two keys
	that may be meant one after the other. Measured on 2026-11-21 and 2026-11-23 (tests/eval_answers.py): Qwen3.5 9B
	answered "press the NVDA key, Control, and Escape together" and Qwen3.5 2B "press the Alt key and then the N key",
	where what was looked up had NVDA+control+escape and Alt+N."""
	text = str(text or "")

	def joined(match):
		parts = re.split(r"\s+plus\s+", match.group(0), flags=re.IGNORECASE)
		if parts[-1].lower() in ("a", "i") and _WORD_AFTER.match(text, match.end()):
			return match.group(0)
		return "+".join(_KEY_WORDS.get(" ".join(part.lower().split()), part) for part in parts)
	text = _SPELLED_KEY.sub(joined, text)
	if not sources:
		return text
	written = {}
	for match in _KEY_COMBO.finditer(" \n ".join(str(source or "") for source in sources)):
		written.setdefault(_keyOf(match.group(0)), match.group(0))
	if not written:
		return text
	said = text

	def asFound(match):
		parts = _saidParts(match.group(0))
		found = written.get(_keyOf("+".join(parts))) if len(parts) > 1 else None
		if not found:
			return match.group(0)
		# "Alt and a menu opens": a lone letter at the end is a key only where the words say so, or the sentence ends.
		after = said[match.end():].lstrip()
		if len(parts[-1]) == 1 and not _SAID_SURE.search(match.group(0)) and after and after[0] not in ".,;:!?)":
			return match.group(0)
		return found
	return _SAID_KEY.sub(asFound, said)


# A key as NVDA and Windows write it, with a modifier: "NVDA+t", "Control+Shift+Escape".
_KEY_COMBO = re.compile(
	rf"(?<![\w+]){_KEY_MODIFIER}(?:\s?\+\s?(?:(?:up|down|left|right) ?arrow|page ?(?:up|down)|caps ?lock|[a-z0-9]+))+",
	re.IGNORECASE)
# A key named alone: "the Jump key". What follows "the" must be a key every keyboard or NVDA has, or be named so in what
# was looked up.
_NAMED_KEY = re.compile(r"\bthe ([A-Za-z][\w-]*) key\b")
KEY_NAMES = frozenset((
	"nvda", "insert", "control", "ctrl", "alt", "shift", "windows", "win", "applications", "menu", "context", "escape",
	"esc", "tab", "enter", "return", "space", "spacebar", "backspace", "delete", "del", "home", "end", "caps", "capslock",
	"numlock", "scroll", "pause", "break", "fn", "function", "arrow", "up", "down", "left", "right", "pageup", "pagedown",
	"period", "comma", "slash", "backslash", "semicolon", "apostrophe", "grave", "minus", "plus", "equals", "numpad"))
_KEY_ALIASES = {"ctrl": "control", "win": "windows", "esc": "escape", "del": "delete", "ins": "insert", "return": "enter",
	"up": "uparrow", "down": "downarrow", "left": "leftarrow", "right": "rightarrow", "up arrow": "uparrow",
	"down arrow": "downarrow", "left arrow": "leftarrow", "right arrow": "rightarrow", "page up": "pageup",
	"page down": "pagedown", "caps lock": "capslock"}


def _keyOf(written):
	parts = [" ".join(part.lower().split()) for part in written.split("+")]
	return frozenset(_KEY_ALIASES.get(part, part) for part in parts if part)


def keysNotFound(text, sources):
	"""The keys a model's answer names that none of the sources has, as written: a key with a modifier that is in no
	source, and "the ... key" with a name that is no key and is in no source. Measured with Qwen3.5 4B on 2026-11-19
	(tests/eval_answers.py): asked how to jump to the main part of a page, it answered "Press the Jump key", a key no
	keyboard has. sources: the user's words and what was looked up."""
	text = str(text or "")
	together = " \n ".join(str(source or "") for source in sources)
	found = {_keyOf(match.group(0)) for match in _KEY_COMBO.finditer(together)}
	low = " ".join(together.lower().split())
	missing = []
	for match in _KEY_COMBO.finditer(text):
		if _keyOf(match.group(0)) not in found:
			missing.append(match.group(0))
	for match in _NAMED_KEY.finditer(text):
		name = match.group(1).lower()
		if len(name) == 1 or name in KEY_NAMES or re.fullmatch(r"f([1-9]|1[0-9]|2[0-4])", name):
			continue
		if f"{name} key" not in low:
			missing.append(match.group(0))
	return missing


# Words a model may write with a capital letter in the middle of a sentence without having them from anywhere.
_ORDINARY_NAMES = KEY_NAMES | frozenset((
	"i", "nvda", "visionclaw", "windows", "ok", "okay", "yes", "no", "page", "lock", "start", "internet", "web",
	"keyboard", "braille", "sorry", "note", "please", "understood",
	# Little words of the language, which begin a clause after a colon or a list's mark and are never a name (found with
	# Qwen4 35B A3B on 2026-12-16: "- **Current conditions:** It is 39 degrees" stopped an answer at "It").
	"it", "its", "the", "this", "that", "these", "those", "there", "they", "their", "he", "his", "she", "her", "we", "our",
	"you", "your", "a", "an", "and", "but", "or", "so", "if", "then", "here", "now", "also", "in", "on", "at", "for",
	"with", "from", "by", "as", "of", "to", "not", "all", "some", "most", "one", "each", "both", "after", "before",
	"when", "while", "today", "tonight", "tomorrow", "yesterday"))
# The end of a sentence, a clause after a colon or a semicolon, or a line; marks of Markdown and closing quotes or
# brackets may stand between the punctuation and the space ("conditions:** It").
_SENTENCE_END = re.compile(r"(?<=[.!?:;])[*_)\]\"'\u201d\u2019]*\s+|\n+")
# What an answer counts off by itself is no fact: "the 12th", "item 12", "step 10".
_ORDINAL = re.compile(r"(?:st|nd|rd|th)\b", re.IGNORECASE)
_COUNTED = re.compile(r"\b(?:item|step|number|line|point|part)\s+$", re.IGNORECASE)
_CAPITAL_WORD = re.compile(r"[A-Za-z][A-Za-z\u00c0-\u024f'\u2019-]*")


def _singular(word):
	"""A word without the ending of its plural, or "" where it has none: "saturdays" is "saturday", "branches" "branch"."""
	if len(word) > 4 and word.endswith("es") and word[-3] in "sxzh":
		return word[:-2]
	if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
		return word[:-1]
	return ""


def factsNotFound(text, sources):
	"""The numbers and names a model's answer gives that none of the sources has: a number of two digits or more whose
	digits stand nowhere in them, and a word written with a capital letter in the middle of a sentence that stands
	nowhere in them. sources: the user's words and what was looked up. Measured with Qwen3.5 2B on 2026-11-23
	(tests/eval_answers.py), where it words an answer itself: asked for the build of Windows it answered "the Windows
	11 build 22631" where what was looked up said 26100, "the Windows 2022 release" where it said 24H2, and "The
	capital of France is Paris" where nothing looked up names Paris. A blind user cannot check such an answer against
	the screen. A single digit is not judged (a count of a few things), nor what an answer counts off by itself (the
	12th, item 12, the number of a list's line), nor a word that begins a sentence, nor a word with capitals inside
	it, which is a name of a program as it is written."""
	text = str(text or "")
	together = " \n ".join(str(source or "") for source in sources)
	numbers = set(re.findall(r"\d+", together))
	missing = []
	for match in re.finditer(r"\d+", text):
		number = match.group(0)
		if len(number) < 2 or number in numbers or number in missing:
			continue
		before, after = text[:match.start()], text[match.end():]
		if _ORDINAL.match(after) or _COUNTED.search(before[-12:]):
			continue
		if re.match(r"[.)]\s", after) and (not before.strip() or before.rstrip()[-1] in ".:;!?"):
			continue
		missing.append(number)
	known = set(re.findall(r"[a-z\u00e0-\u024f]+", together.lower()))
	for sentence in _SENTENCE_END.split(text):
		for index, match in enumerate(_CAPITAL_WORD.finditer(sentence)):
			word = match.group(0)
			if index == 0 or not word[0].isupper() or not word[1:2].islower():
				continue
			bare = re.sub(r"['\u2019]s$", "", word)
			if bare != bare[0] + bare[1:].lower():
				continue
			parts = [part for part in re.split(r"['\u2019-]", bare.lower()) if part]
			# A plural of a word that is there is no name of its own: "Saturdays" where the page says "Saturday" (found with
			# the real Qwen4 35B A3B in the VisionClaw chat on 2026-12-17).
			if all(part in known or part in _ORDINARY_NAMES or _singular(part) in known for part in parts):
				continue
			if word not in missing:
				missing.append(word)
	return missing


# What a model writes about the question it was given, which means nothing to the user: "the information provided".
_FRAME_LEAD = re.compile(
	r"\b(?:based on|according to) the (?:information|passages?|lines?|text|context)(?: (?:found|given|provided|above))?"
	r",?\s*", re.IGNORECASE)
# Only words that take a verb as "what was looked up" does: "the passages given do not say" stays as it is.
_FRAME = re.compile(r"\bthe (?:information|context) (?:found|given|provided|above)\b", re.IGNORECASE)


def _sentenceStart(text, at):
	before = text[:at].rstrip()
	return not before or before[-1] in ".!?:"


def unframed(text):
	"""A model's answer without the words of the question it was given, which mean nothing to the user. Measured with
	Qwen3.5 4B on 2026-11-19 (tests/eval_answers.py): "I could not find the refund policy in the information
	provided." What is meant is said as what it is: what was looked up. "Based on the information found," is left
	out."""
	text = str(text or "")
	kept, last = [], 0
	for match in _FRAME_LEAD.finditer(text):
		kept.append(text[last:match.start()])
		last = match.end()
		if _sentenceStart("".join(kept), len("".join(kept))) and last < len(text) and text[last].islower():
			kept.append(text[last].upper())
			last += 1
	kept.append(text[last:])
	text = "".join(kept)
	return _FRAME.sub(
		lambda match: "What was looked up" if _sentenceStart(text, match.start()) else "what was looked up", text)


def tokens(text):
	"""A safe guess of how many tokens a text is."""
	return len(text) // 3 + 8


def withThought(schema, chars):
	"""The same schema, with a short reasoning text first. Writing its reasoning down before the answer is how a
	small model without a thinking mode thinks; the schema keeps it short."""
	schema = copy.deepcopy(schema)
	if "anyOf" in schema:
		schema["anyOf"] = [withThought(s, chars) for s in schema["anyOf"]]
		return schema
	properties = {THOUGHT: {"type": "string", "maxLength": chars}}
	properties.update(schema.get("properties", {}))
	schema["properties"] = properties
	schema["required"] = [THOUGHT] + [r for r in schema.get("required", []) if r != THOUGHT]
	return schema


def votedField(schema):
	"""The one field of a form that is voted on: a form with one field whose answers are fixed, or None."""
	properties = (schema or {}).get("properties") or {}
	if "anyOf" in (schema or {}) or len(properties) != 1:
		return None
	name, field = next(iter(properties.items()))
	return name if len(field.get("enum") or ()) >= 2 or field.get("type") == "boolean" else None


def _hashable(value):
	return json.dumps(value, sort_keys=True) if isinstance(value, (dict, list)) else value


class LLM:
	"""Talks to the models of a runtime for one task. votes: how often a choice is asked of a model; None decides
	by the model's size (policy.votes)."""

	votes = None
	# Called whenever the engine sends a piece of an answer or of a model's thinking, where someone watches for a
	# model that has stopped answering (claw/stall.py); None where nobody does.
	beat = None

	def __init__(self, runtime, task):
		self.runtime = runtime
		self.task = task

	def _messages(self, system, user, image):
		content = user
		if image is not None:
			b64 = base64.b64encode(image).decode("ascii")
			content = [
				{"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
				{"type": "text", "text": user},
			]
		return [{"role": "system", "content": system}, {"role": "user", "content": content}]

	def _context(self, system, user, image, maxTokens):
		need = tokens(system) + tokens(user) + maxTokens + (_IMAGE_TOKENS if image is not None else 0) + 128
		return runtimeModule.contextFor(need)

	def ceiling(self, role):
		"""The most context a question to the model of a role may need on this computer (runtime.contextCeiling), or
		None where the runtime cannot say. Never raises."""
		find = getattr(self.runtime, "contextCeiling", None)
		if find is None:
			return None
		try:
			found = find(role)
		except Exception as e:
			debuglog.error("model", "How much context the model may have here could not be worked out", e)
			return None
		return found if isinstance(found, int) and found > 0 else None

	def _fitted(self, role, system, user, image, maxTokens):
		"""(the room for the answer, the context) of a question, under the most context the model may have here
		(claw/reading.py): where the question needs more, its answer gets less room, down to half; where it still does
		not fit, nothing is asked and LLMError says why. The user's words are never cut for it."""
		need = tokens(system) + tokens(user) + maxTokens + (_IMAGE_TOKENS if image is not None else 0) + 128
		return self._fit(role, need, maxTokens)

	def _fit(self, role, need, maxTokens):
		"""_fitted for a question whose need in tokens of context is already counted, its answer's maxTokens included."""
		ceiling = self.ceiling(role)
		answer = reading.fit(need, maxTokens, ceiling)
		if answer is None:
			debuglog.log("model", (
				f"A question to the {role} model needs about {need} tokens of context, and this computer holds {ceiling} "
				"for it here; it was not asked."))
			raise LLMError(reading.TOO_LONG.format(need=need, ceiling=ceiling))
		if answer != maxTokens:
			debuglog.log("model", (
				f"A question to the {role} model needs about {need} tokens of context, and this computer holds {ceiling} "
				f"for it here; its answer may have {answer} tokens instead of {maxTokens}."))
		context = runtimeModule.contextFor(need - (maxTokens - answer))
		return answer, (min(context, ceiling) if ceiling is not None else context)

	def _loaded(self, role):
		"""Whether the model for a role is in memory and answers without being started first. A runtime that cannot
		say counts as loaded."""
		loaded = getattr(self.runtime, "loaded", None)
		try:
			return True if loaded is None else bool(loaded(role))
		except Exception:
			return True

	def waiting(self, role, thinking=OFF):
		"""What a task waits for while a model is asked, in a sentence, as it is now: the model is starting, thinking
		first, or answering. A large model can take a minute to start and longer to think; this says which."""
		from . import policy  # policy imports this module
		name = policy.roleName(role, policy.isOneModel(self.runtime))
		try:
			# Named only where it is not llama.cpp: Janas-LLM, which is slower to start and to read (claw/runtime.py).
			where = self.runtime.otherEngine(role)
		except Exception:
			where = ""
		if where:
			name += f" in {where}"
		if not self._loaded(role):
			return f"Starting the {name}."
		if thinking in _THOUGHT_CHARS:
			return f"The {name} is thinking before it answers; thinking is set to {thinking}."
		return f"The {name} is answering."

	def paced(self, role, system="", user=""):
		"""(how long until the first piece of an answer to this question is to be expected from the model of a role as it
		runs now, how long one of its questions usually takes here), in seconds, each None where it was not timed yet
		(claw/pace.py). Never raises: a runtime that keeps no pace gives (None, None)."""
		try:
			kept, key = self.runtime.pace, self.runtime.paceKey(role)
			return kept.first(key, len(str(system or "")) + len(str(user or ""))), kept.typical(key)
		except Exception:
			return None, None

	def _ask(self, role, messages, maxTokens, options, context, onText=None, raw=True, thinking=OFF):
		self.task.check()
		info = {"beat": self.beat} if self.beat is not None else {}
		# Whether this question words the answer the user hears, for how fast it was written (claw/speed.py).
		if getattr(self.task, "wording", False):
			info["answer"] = True
		debuglog.detail("model", f"Asking the {role} model, context {context}, at most {maxTokens} tokens.")
		self.task.now = lambda: self.waiting(role, thinking)
		try:
			answer = self.runtime.chat(
				role, messages, maxTokens, onText=onText, cancel=self.task.cancel, options=options, raw=raw, info=info,
				context=context,
			)
		finally:
			self.task.now = None
		if answer is None:
			debuglog.log("model", f"The question to the {role} model was stopped.")
			raise taskModule.Cancelled()
		if info.get("thinking"):
			self.task.emit(taskModule.THINK, f"{role}: {uncut(info['thinking'])}")
		return answer, info

	def json(self, role, system, user, schema, maxTokens=300, reasoning=OFF, image=None):
		"""Ask for a JSON object matching schema. The engine only lets the model write JSON that fits it. A small
		model is asked a choice among fixed answers more than once, and most of its answers decide (_vote)."""
		field = votedField(schema)
		found = self._json(role, system, user, schema, maxTokens, reasoning, image)
		count = self._votes(role) if field and image is None else 1
		if count > 1 and found.get(field) is not None:
			found = self._vote(role, system, user, schema, maxTokens, reasoning, found, field, count)
		return found

	def _votes(self, role):
		if self.votes is not None:
			return max(1, int(self.votes))
		try:
			from . import policy
			return policy.votes(self.runtime.entry(role))
		except Exception:
			return 1

	def _vote(self, role, system, user, schema, maxTokens, reasoning, first, field, count):
		"""The answer most of count answers gave: the first, greedy one, and the rest written with a little chance
		in them (VOTE_TEMPERATURE, each with a seed of its own). Asking stops as soon as one answer has more than half.
		Among answers given equally often, the first one wins. A fault in a later answer only ends the voting."""
		answers = [first]
		tally = collections.Counter([_hashable(first[field])])
		for number in range(1, count):
			if tally.most_common(1)[0][1] * 2 > count:
				break
			try:
				found = self._json(role, system, user, schema, maxTokens, reasoning, None,
					temperature=VOTE_TEMPERATURE, seed=VOTE_SEED + number, quiet=True)
			except LLMError:
				break
			if found.get(field) is None:
				continue
			answers.append(found)
			tally[_hashable(found[field])] += 1
		best = max(tally.values())
		winner = next(answer for answer in answers if tally[_hashable(answer[field])] == best)
		debuglog.log("model", (
			f"The {role} model answered {len(answers)} times for {field!r}: "
			+ ", ".join(f"{value!r} {times} times" for value, times in tally.most_common())
			+ f". Taken: {winner[field]!r}."))
		if winner is not first:
			self.task.emit(taskModule.THINK, f"{role}: most of its answers chose {winner[field]!r}, not its first answer.")
		return winner

	def _json(self, role, system, user, schema, maxTokens=300, reasoning=OFF, image=None, temperature=0, seed=None,
			quiet=False):
		if reasoning in _THOUGHT_CHARS:
			chars = _THOUGHT_CHARS[reasoning]
			schema = withThought(schema, chars)
			maxTokens += chars // 3
		ownThoughts = _formThinking(self.runtime, role)
		for attempt in range(2):
			options = {
				"response_format": {"type": "json_schema", "json_schema": {"name": "form", "strict": True, "schema": schema}},
				"temperature": temperature,
			}
			options.update(ownThoughts)
			if seed is not None:
				options["seed"] = seed
			messages = self._messages(system, user + "\nAnswer with the JSON form only.", image)
			room, context = self._fitted(role, system, user, image, maxTokens)
			answer, info = self._ask(
				role, messages, room, options, context,
				thinking=reasoning if reasoning in _THOUGHT_CHARS else OFF)
			try:
				found = json.loads(answer)
				if not isinstance(found, dict):
					raise ValueError("not an object")
			except ValueError:
				debuglog.log("model", (
					f"The {role} model's answer was not a complete form (try {attempt + 1}, it stopped because: "
					f"{info.get('finish')}): {answer!r}"))
				if attempt == 0:
					maxTokens *= 2  # most often it was cut off before the closing brace
					continue
				raise LLMError(f"The {role} model did not give a complete answer.")
			thought = found.pop(THOUGHT, None)
			if thought and not quiet:
				self.task.emit(taskModule.THINK, f"{role}: {thought}")
			return found

	def text(self, role, system, user, maxTokens=300, reasoning=OFF, image=None, temperature=0.2, onText=None,
			code=False, exact=False):
		"""Ask for plain text. code is for program code: nothing is filtered out of it ("long code" where it may have more lines than a small add-on). exact is for an answer that
		copies what was looked up: the engine's setting against repeating (DRY, engine.ANTI_LOOP) is off for it,
		because it counts the words of the question too. Measured with Qwen3.5 4B on 2026-11-19
		(tests/eval_answers.py): copying "within 30 days for a full refund" and "from nine to five" from a web page, it
		was pushed off the next word and answered "within 30 for a full refund" and "from nine to". A sentence said
		twice is still left out, and a model saying it again and again still stopped (engine.RepeatGuard)."""
		options = {"temperature": temperature}
		if exact:
			options.update(EXACT)
		entry = self.runtime.entry(role)
		mode = GEMMA_FOLLOW
		try:
			mode = self.runtime.gemmaThinking()
		except Exception:
			pass
		thinkTokens = ownThinking(entry, reasoning, mode)
		thinks = thinkTokens > 0
		limit = maxTokens
		if thinks:
			options["chat_template_kwargs"] = {"enable_thinking": True}
			limit += thinkTokens
			if entry.get("family") == _GEMMA_FAMILY and mode != GEMMA_FOLLOW:
				debuglog.log("model", f"Gemma 4's own thinking is on ({mode}, at most {thinkTokens} tokens), as the settings say.")
		messages = self._messages(system, user, image)
		room, context = self._fitted(role, system, user, image, limit)
		answer, info = self._ask(
			role, messages, room, options, context, onText,
			raw=code if code == "long code" else "code" if code else False,
			thinking=(reasoning if reasoning in _THINK_TOKENS else (MEDIUM if thinkTokens <= _THINK_TOKENS[MEDIUM] else HIGH))
			if thinks else OFF)
		if thinks and not (answer or "").strip():
			# A model with its own thinking mode can think until no tokens are left, and then the answer is empty:
			# measured with Qwen3.5 9B writing an add-on at reasoning High. Asked again without thinking, it answers.
			debuglog.log("model", (
				f"The {role} model thought until it had no tokens left (it stopped because: {info.get('finish')}) "
				"and gave no answer; asking again without thinking."))
			options = dict({"temperature": temperature}, **(EXACT if exact else {}))
			room, context = self._fitted(role, system, user, image, maxTokens)
			answer, _info = self._ask(
				role, messages, room, options, context, onText,
				raw=code if code == "long code" else "code" if code else False)
		return answer

	def converse(self, role, messages, maxTokens=CHAT_TOKENS, reasoning=OFF, onText=None, temperature=CHAT_TEMPERATURE,
			exact=False):
		"""Ask with a whole conversation, for the VisionClaw chat (claw/chat.py): messages is the list of turns in the
		engine's own form, the system prompt first, then each earlier turn as user and assistant, then the new message.
		The same room, thinking and repeat handling as text(): the answer gets less room where the conversation needs
		more, down to half, and nothing is asked where it still does not fit (LLMError says why); a model with its own
		thinking thinks as the reasoning level and Gemma 4's own setting say; a sentence said twice is left out and a
		model saying it again and again stopped (engine.RepeatGuard). The model's answer is returned as it wrote it; its
		thoughts go to the task's thinking (the engine hands them over apart), never into the answer. exact, as in
		text(): the conversation gives the model words to copy (passages of an attached file), so the engine's setting
		against repeating is off. Measured on 2026-12-16 with Qwen4 35B A3B on the chat's documents
		(tests/live_chatdocs.py): with it on, the model wrote "h edges", "12 egg s", "up to 1 2 eggs", "the bus leaves at 7
		in the." and "thelast frost", the same words in two runs."""
		messages = [dict(message) for message in messages or ()]
		if not messages:
			raise LLMError("There is nothing to ask.")
		options = dict({"temperature": temperature}, **(EXACT if exact else {}))
		entry = self.runtime.entry(role)
		mode = GEMMA_FOLLOW
		try:
			mode = self.runtime.gemmaThinking()
		except Exception:
			pass
		thinkTokens = ownThinking(entry, reasoning, mode)
		limit = maxTokens + thinkTokens
		if thinkTokens:
			options["chat_template_kwargs"] = {"enable_thinking": True}
		need = sum(tokens(_shownText(message.get("content"))) + 4 for message in messages) + limit + 128
		room, context = self._fit(role, need, limit)
		answer, info = self._ask(
			role, messages, room, options, context, onText, raw=False,
			thinking=(reasoning if reasoning in _THINK_TOKENS else (MEDIUM if thinkTokens <= _THINK_TOKENS[MEDIUM] else HIGH))
			if thinkTokens else OFF)
		if thinkTokens and not (answer or "").strip():
			# As in text(): it thought until no tokens were left; asked again without thinking, it answers.
			options = dict({"temperature": temperature}, **(EXACT if exact else {}))
			room, context = self._fit(role, need - thinkTokens, maxTokens)
			answer, _info = self._ask(role, messages, room, options, context, onText, raw=False)
		return answer
