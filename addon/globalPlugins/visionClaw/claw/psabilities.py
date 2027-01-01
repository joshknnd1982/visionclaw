# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - abilities: what VisionClaw can do with a command, as data (docs/skillschain.md, Part 03, sections
# 1 to 3; Phase 3 of the plan). An ability is a folder with an ABILITY.md: where it applies (claw/scope.py), the
# words that ask for it, its class of risk, a few typed fields (claw/psforms.py), one or more implementations
# (a pocket tool in Python, a PowerShell text with holes, a fact VisionClaw keeps about PowerShell), and how its
# result is said to a blind person. It holds no free code: plain code fills the holes.
#
# How a request becomes a run, in bite-size pieces:
#   1. plain code finds the abilities whose starting words are in the request and that fit where the user is,
#      at most MAX_OFFERED; where one is clearly it, no model is asked;
#   2. else a model chooses one by its name, or, where it is not one of the very smallest, up to MAX_LINKS in
#      order, which plain code joins where one's rows fit the next (a pipeline);
#   3. plain code reads each field from the user's own words; a model is asked only for what is left, in one
#      small form, one field at a time for the very smallest; what it writes for a field of words must be in the
#      user's own words, and a file or folder is looked up by its name in the user's own folders, never taken as
#      a path a model wrote;
#   4. the first implementation that can do it is used: VisionClaw's own pocket tool where there is one, else
#      PowerShell, whose script goes through claw/psflow.py like every script: checked, said in plain words,
#      asked about, run. Nothing here runs PowerShell by any other way.
# No model ever writes PowerShell here, and no model is shown an ability's text.
# No NVDA dependencies; what comes from outside (the flow, the asking, the models, the user's folders) is handed in.

import csv
import io
import math
import os
import re

from . import concepts, debuglog, host, pocket, psalike, psforms, scope, toolpacks
from . import psrules as R

FILE = "ABILITY.md"
BUILT_IN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "abilities")
INDEX = "ABILITIES-BY-SCOPE.md"
OURS, YOURS = "built in", "yours"
# The most abilities a model is given to choose from, and the most links of a pipeline.
MAX_OFFERED = 12
MAX_LINKS = 4
MAX_ABILITIES = 300
MAX_PARAMS = 4
# How deep a file or folder is looked for by its name in the user's own folders, and how many places are looked at.
FIND_DEPTH = 5
FIND_MOST = 60000
# The jobs (recipes of claw/planner.py) a request for PowerShell is one of.
LOOK, DO, SCRIPT, HISTORY, FORGET, KEEP, INFO, WRITE = (
	"ps_look", "run_powershell", "ps_script", "ps_history", "ps_forget", "ps_keep", "ability_info", "ps_write")
# Tools (claw/toolpacks.py; Phase 5 of the plan): what VisionClaw downloaded, a tool downloaded after a question, and
# one removed again. They are read from the user's own words like the PowerShell jobs, and stand with them.
TOOLS, GET, REMOVE = toolpacks.JOBS
JOBS = (LOOK, DO, SCRIPT, HISTORY, FORGET, KEEP, INFO, WRITE) + toolpacks.JOBS
NONE = "none"
# The facts an ability may name: about PowerShell itself (claw/psfacts.py), and about tools: whether one is here
# and what is closest (alike), and what one is for (about) (claw/psalike.py, claw/toolpacks.py).
FACT_KINDS = ("version", "policy", "command", "commands", "here", "alias", "alike", "about")

_FENCE = re.compile(r"^\s*---\s*$")
_KEY = re.compile(r"^([A-Za-z][\w -]*?)\s*:\s*(.*)$")
_FIELD = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)(?::([a-z]+))?\}")
_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")


class AbilityError(Exception):
	"""Something asked of an ability cannot be done. The message is a plain sentence for the user."""


class NoAbility(AbilityError):
	"""None of the abilities does what was asked: none was offered, or the model that chooses said that none of
	those offered does it. Whoever asked may then have it written (claw/pswriter.py), or tell the user."""


class Ability:
	"""One ability. slug: its folder's name. when: the words that ask for it. risk: its class (claw/psrules.py).
	params: {name: psforms.Param}, in order. pocket, powershell, facts: its implementations, each "" where it has
	none. stage: the PowerShell text of a link that takes rows from the link before it; then the ability is no
	beginning. sink: it ends a pipeline and gives nothing back (a file, the clipboard). shows: the columns of its
	rows. one, each, count, none: how its result is said. explicit: asked for only with the word PowerShell,
	because an older job of VisionClaw does the same in plain words. about: sentences on what it cannot do.
	native: a tool with its arguments, run without a shell where the user names that tool and it is here (Phase 5);
	needs: the tools the native line can name; nativeLead: a sentence before what the tool wrote."""

	def __init__(self, slug, name="", description="", source=OURS, path=""):
		self.slug, self.name, self.description, self.source, self.path = slug, name, description, source, path
		self.scope = scope.Scope()
		self.when, self.risk, self.params = [], R.READ, {}
		self.pocket = self.powershell = self.facts = self.stage = ""
		self.sink = self.explicit = False
		self.shows, self.one, self.each, self.count, self.none, self.about = [], "", "", ("", ""), "", ""
		# lead: a sentence before the lines. wants: what the request must name for this ability to be meant
		# (WANTS): a file, two files, a folder, a command's name, a tool; so that "how big is" alone means nothing.
		self.lead, self.wants = "", ""
		self.native, self.needs, self.nativeLead = "", [], ""
		# On Linux, what does it there in the place of PowerShell (onlinux/abilities.py): "look", "do", "end", or "windows" for
		# something that is only there on Windows.
		self.linux = ""

	@property
	def isStage(self):
		return bool(self.stage) or self.pocket in pocket.STAGES or self.linux == "end"

	@property
	def looks(self):
		return self.risk in R.LOOKING

	@property
	def own(self):
		"""Whether VisionClaw can do it without a tool the user names."""
		return bool(self.pocket or self.powershell or self.linux)

	def words(self):
		"""Everything that says what it is for, as one text, for ranking."""
		return " ".join([self.name, self.description, " ".join(self.when)])


def _head(lines):
	head, key = {}, None
	for line in lines:
		if not line.strip() or line.lstrip().startswith("#"):
			continue
		if key and line[:1] in " \t-*" and line.strip()[:1] in "-*":
			head[key] = (head.get(key) if isinstance(head.get(key), list) else []) + [re.sub(r"^\s*[-*]\s+", "", line).strip()]
			continue
		found = _KEY.match(line.strip())
		if not found:
			continue
		key = found.group(1).strip().lower()
		head[key] = found.group(2).strip()
	return head


def parse(text, slug, source=OURS, path=""):
	"""An Ability from the text of an ABILITY.md. Raises AbilityError where it cannot be read at all."""
	lines = str(text or "").replace("\r\n", "\n").split("\n")
	fences = [number for number, line in enumerate(lines) if _FENCE.match(line)]
	if len(fences) < 2:
		raise AbilityError(f"The ability {slug} has no header between two lines of three dashes.")
	head = _head(lines[fences[0] + 1:fences[1]])
	ability = Ability(slug, head.get("name", ""), head.get("description", ""), source, path)
	try:
		ability.scope = scope.parse(head)
		for line in head.get("params") if isinstance(head.get("params"), list) else []:
			param = psforms.parseParam(line)
			ability.params[param.name] = param
		ability.shows = psforms.properties(head.get("shows"))
	except (scope.ScopeError, psforms.FormError) as e:
		raise AbilityError(f"The ability {slug}: {e}")
	ability.when = [" ".join(part.lower().split()) for part in str(head.get("when") or "").split(",") if part.strip()]
	ability.risk = str(head.get("risk") or R.READ).strip().upper().replace(" ", "_")
	ability.pocket, ability.powershell = head.get("pocket", ""), head.get("powershell", "")
	ability.facts, ability.stage = head.get("facts", ""), head.get("stage", "")
	ability.sink = str(head.get("sink", "")).lower() in ("yes", "true")
	ability.explicit = str(head.get("explicit", "")).lower() in ("yes", "true")
	ability.one, ability.each, ability.none, ability.lead = (
		head.get("one", ""), head.get("each", ""), head.get("none", ""), head.get("lead", ""))
	count = [part.strip() for part in str(head.get("count") or "").split("|")]
	ability.count = (count[0], count[1] if len(count) > 1 else count[0])
	ability.wants = " ".join(str(head.get("wants") or "").lower().split())
	ability.about = " ".join(" ".join(lines[fences[1] + 1:]).split())
	ability.native = " ".join(str(head.get("native") or "").split())
	ability.nativeLead = str(head.get("native lead") or "")
	ability.needs = [part.strip().lower() for part in str(head.get("needs tools") or "").split(",") if part.strip()] or nativeTools(ability)
	return ability


# --- A tool run without a shell: the `native:` line ---

def nativeTools(ability):
	"""The tools an ability's native line can name: the one written, or one for each choice of the field in it."""
	tokens = ability.native.split()
	if not tokens:
		return []
	named = psforms.holes(tokens[0])
	if not named:
		return [tokens[0].lower()]
	param = ability.params.get(named[0])
	if param is None or param.kind != psforms.ENUM:
		return []
	return [tokens[0].replace("{" + named[0] + "}", choice).lower() for choice in param.choices]


def nativeProblems(ability):
	"""What is wrong with a native line, as sentences; empty where nothing is. A tool is named only where
	claw/toolpacks.py allows it for abilities, beside it only the options allowed for it, and a text of the user's
	stands only right after an option and an equals sign, so that it can never be read as an option."""
	tokens = ability.native.split()
	if not tokens:
		return []
	wrong = []
	names = nativeTools(ability)
	if not names:
		wrong.append("Its native line names no tool, or names one through a field that is no list of choices.")
	for name in names:
		if name not in toolpacks.NATIVE:
			wrong.append(f"VisionClaw runs no tool called {name} for an ability.")
	if not ability.looks:
		wrong.append("A tool is run for an ability only where the ability only looks.")
	allowed = [set(toolpacks.NATIVE.get(name, {}).get("options", ())) for name in names]
	for token in tokens[1:]:
		named = psforms.holes(token)
		if not named:
			if any(token not in options for options in allowed):
				wrong.append(f"Its native line has an option VisionClaw does not allow for that tool: {token}.")
			continue
		param = ability.params.get(named[0])
		if len(named) > 1:
			wrong.append(f"Its native line puts two fields into one argument: {token}.")
			continue
		if param is None:
			wrong.append(f"Its native line names a field it does not have: {named[0]}.")
			continue
		if token == "{" + named[0] + "}":
			if param.kind not in (psforms.FILE, psforms.FILES, psforms.FOLDER, psforms.INT):
				wrong.append(f"In its native line the field {named[0]} must stand right after an option and an equals sign.")
			continue
		prefix = token[:token.index("{")]
		if token != prefix + "{" + named[0] + "}" or not prefix.endswith("=") or any(prefix not in options for options in allowed):
			wrong.append(f"Its native line has an option VisionClaw does not allow for that tool: {token}.")
	return wrong


def nativeArgs(ability, values):
	"""(the tool's name, its arguments as a list, the options used, the places handed to it) for an ability's
	native line with the values filled in. Raises psforms.FormError where a value is missing or does not fit."""
	tokens = ability.native.split()
	tool = tokens[0]
	for name in psforms.holes(tool):
		tool = tool.replace("{" + name + "}", str(psforms.checked(ability.params[name], values.get(name))))
	tool = tool.lower()
	args, options, places = [], [], []
	for token in tokens[1:]:
		named = psforms.holes(token)
		if not named:
			args.append(token)
			options.append(token)
			continue
		param = ability.params[named[0]]
		if values.get(named[0]) is None:
			raise psforms.FormError(f"{param.about or named[0]} is missing.")
		found = psforms.argument(param, values[named[0]])
		if token == "{" + named[0] + "}":
			args += found
			places += found if param.kind in psforms.PLACES + (psforms.FILES,) else []
		else:
			prefix = token[:token.index("{")]
			args.append(prefix + found[0])
			options.append(prefix)
	return tool, args, options, places


def saidNative(ability, tool, done, places, values=None):
	"""What a tool wrote, for the ear: its own lines, with each full path that was handed to it said as the file's
	name, and how many lines there are where there are several. Nothing is cut and nothing is reworded."""
	out = str(getattr(done, "out", "") or "").replace("\r\n", "\n").strip("\n")
	for path in sorted(set(places), key=len, reverse=True):
		out = out.replace(path, os.path.basename(path.rstrip("\\/")) or path)
	lines = [line for line in out.split("\n") if line.strip()]
	if not lines:
		return formatted(ability.none, {}, values or {}) or f"{tool} found nothing."
	lead = formatted(ability.nativeLead, {}, values or {}) if ability.nativeLead else ""
	head = f"{tool} wrote {len(lines)} lines:" if len(lines) > 1 else f"{tool} wrote:"
	return "\n".join(part for part in (lead, head, "\n".join(lines)) if part)


_OWN_WORD = r"\b(?:folders?|director(?:y|ies)|desktop|documents|docs|downloads|pictures|photos|music|videos)\b"
_TOOL_WORD = (
	r"\b(?:grep|egrep|sed|awk|curl|wget|git|python|node|npm|pip|winget|ffmpeg|tar|ssh|rg|ripgrep|jq|7z|7zip|findstr|pwsh|wsl|"
	r"choco|java|gcc|make|cmake|dotnet|docker|code|perl|ruby|go|cargo|rustc|bash|zip|unzip|ls|cat|head|tail|wc|diff|sort|uniq)\b"
	r"|\b(?:command|tool|program|utility) (?:called|named)\b")
_ELSEWHERE = re.compile(
	r"\b(?:this|that|the|my) (?:program|app|application|window|page|web ?page|site|web ?site|dialog|document|game|browser|tab)\b"
	r"|\b(?:in|on|for|inside) (?:nvda|visionclaw|chrome|firefox|edge|brave|word|excel|outlook|powerpoint|notepad|teams|discord|vs ?code|"
	r"visual studio|youtube|google|gmail|facebook|whatsapp|spotify|vlc|thunderbird|reaper|audacity|steam)\b", re.IGNORECASE)
_WEB_NAME = re.compile(r"^www\.|\.(?:com|org|net|io|co|uk|de|gov|edu|info|tv|fm|app|dev|ai|eu|us|ca|au|fr|es|it|nl|ch|at)$", re.IGNORECASE)
# What a request must name for an ability that wants it.
WANTS = {
	"file": lambda request: len(psforms.fileNames(request)) >= 1,
	"folder only": lambda request: bool(re.search(_OWN_WORD, request.lower())) and not psforms.fileNames(request),
	"two files": lambda request: len(psforms.fileNames(request)) >= 2,
	"no file": lambda request: not psforms.fileNames(request),
	"folder": lambda request: bool(re.search(_OWN_WORD, request.lower())),
	# A command's name as PowerShell writes it, Verb-Noun with capitals; or any name with a hyphen where the words
	# say command or cmdlet. "The Clock add-on" and "aria-label" are no commands.
	"command": lambda request: bool(
		re.search(psforms.CMDLET, request)
		or (re.search(r"\b(?:commands?|cmdlets?)\b", request.lower()) and re.search(r"\b[A-Za-z]{2,12}-[A-Za-z]{2,30}\b", request))),
	"tool": lambda request: bool(re.search(_TOOL_WORD, request.lower())) or psalike.mentioned(request) is not None,
	# A tool named by a name that is no everyday word, or said to be a tool (claw/psalike.py). "The focus went to Make
	# screen black instead of the Logging level combo box" names none: "make" is an everyday word.
	"named tool": lambda request: psalike.mentioned(request) is not None,
	# A tool VisionClaw can say what it is for: one of a pack's, or one of a family (claw/psalike.py).
	"known tool": lambda request: (psalike.mentioned(request) or "") in toolpacks.COMMANDS or psalike.familyOf(psalike.mentioned(request))[0] is not None,
	# Windows itself is meant, not a program, a window or a page: "turn on dark mode in this program" is a control
	# of that program (Phase 8).
	"windows itself": lambda request: not _ELSEWHERE.search(request),
	# A file of the user's by its name, where the name is no web address: "open amazon.com in firefox" names a site.
	"document": lambda request: any(not _WEB_NAME.search(name) for name in psforms.fileNames(request)),
	# A tool that is run on one file, named as the means, and the file's name.
	"tool on file": lambda request: psalike.toolNamed(request) in toolpacks.ON_FILE and len(psforms.fileNames(request)) >= 1,
}


def wanted(ability, request):
	"""Whether the request names what the ability wants named."""
	if ability.wants.startswith("word "):
		# One word, exactly as written: "services" and not "service".
		return bool(re.search(r"\b" + re.escape(ability.wants[5:]) + r"\b", str(request or "").lower()))
	return ability.wants not in WANTS or WANTS[ability.wants](str(request or ""))


def check(ability):
	"""What is wrong with an ability, as plain sentences; empty where nothing is. The class of its PowerShell text
	is checked against PowerShell's own parser by the tests and when it is used, not here."""
	wrong = []
	if not _SLUG.match(ability.slug):
		wrong.append("Its folder's name must be small letters, digits and hyphens.")
	if not ability.name or not ability.description:
		wrong.append("It needs a name and a description.")
	if not ability.scope.type:
		wrong.append(f"It needs a type, one of: {', '.join(scope.TYPES)}.")
	if ability.risk not in R.CLASSES or ability.risk in R.REFUSED:
		wrong.append(f"Its risk must be a class VisionClaw runs after a yes; {ability.risk} is not.")
	if not (ability.own or ability.facts or ability.stage or ability.native):
		wrong.append("It has no implementation: no pocket tool, no PowerShell text, no tool and no fact.")
	wrong += nativeProblems(ability)
	if ability.pocket and ability.pocket not in pocket.SOURCES and ability.pocket not in pocket.STAGES:
		wrong.append(f"There is no pocket tool called {ability.pocket}.")
	if ability.facts and ability.facts not in FACT_KINDS:
		wrong.append(f"VisionClaw keeps no fact called {ability.facts}.")
	if ability.pocket and not ability.looks:
		wrong.append("A pocket tool only reads, so an ability that changes something cannot have one.")
	if not ability.isStage and not ability.when:
		wrong.append("It needs the words that ask for it.")
	if ability.wants and ability.wants not in WANTS and not re.match(r"^word [a-z0-9-]+$", ability.wants):
		wrong.append(f"It wants something VisionClaw does not know: {ability.wants}.")
	if len([param for param in ability.params.values() if param.kind != psforms.FILES and not param.here]) > MAX_PARAMS:
		wrong.append(f"It has more than the {MAX_PARAMS} fields a small model fills in at once.")
	for template in (ability.powershell, ability.stage):
		for name in psforms.holes(template):
			if name not in ability.params:
				wrong.append(f"Its PowerShell text names a field it does not have: {name}.")
		if re.search(r"-enc(odedcommand)?\b|-executionpolicy\b|\.ps1\b", template, re.IGNORECASE):
			wrong.append("Its PowerShell text must not use an encoded command, a script file or a script policy.")
	for form in (ability.one, ability.each):
		for name, _kind in _FIELD.findall(form):
			if ability.shows and name not in ability.shows and name not in ability.params:
				wrong.append(f"It says a column it does not show: {name}.")
	if ability.sink and not ability.isStage:
		wrong.append("Only a link of a pipeline can be its end.")
	return wrong


# --- Starting words ---

def _stem(word):
	return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


# Where one sentence ends and another begins: a full stop, question mark or exclamation mark, a space, and a letter. A full
# stop inside a word (a file's name, 2.1) is no end.
_SENTENCE_END = re.compile(r"[a-z0-9)\"'][.!?]\s+[A-Za-z]", re.IGNORECASE)


def _wordsOf(text):
	# A full stop inside a word is part of it (a file's name, b.note, 2.1); one at its end ends the sentence. Found inside
	# NVDA on 2026-12-01: "turn on dark mode." with its full stop matched no ability, because its last word was "mode.".
	return [_stem(word.rstrip(".")) for word in re.findall(r"[a-z0-9][a-z0-9_.+#]*", str(text or "").lower().replace("'", ""))]


def phraseIn(phrase, words):
	"""Whether a starting phrase is in the request's words: its words in order, with at most two other words
	between one and the next."""
	wanted = _wordsOf(phrase)
	if not wanted:
		return False
	for start, word in enumerate(words):
		if word != wanted[0]:
			continue
		at, good = start, True
		for nextWord in wanted[1:]:
			found = next((index for index in range(at + 1, min(len(words), at + 4)) if words[index] == nextWord), None)
			if found is None:
				good = False
				break
			at = found
		if good:
			return True
	return False


def hitScore(ability, words):
	"""How strongly an ability's starting words are in the request: the words of its longest phrase that is there."""
	return max((len(_wordsOf(phrase)) for phrase in ability.when if phraseIn(phrase, words)), default=0)


def _bm25(query, texts):
	"""BM25 scores, by words and by the concepts they belong to (claw/concepts.py)."""
	def bag(text):
		return _wordsOf(text) + [concept for concept in concepts.concepts(text)]
	docs = [bag(text) for text in texts]
	if not docs:
		return []
	average = sum(len(doc) for doc in docs) / len(docs) or 1.0
	having = {}
	for doc in docs:
		for word in set(doc):
			having[word] = having.get(word, 0) + 1
	wanted = set(bag(query)) - _EVERYDAY
	scores = []
	for doc in docs:
		score = 0.0
		for word in wanted:
			times = doc.count(word)
			if times:
				idf = math.log(1 + (len(docs) - having[word] + 0.5) / (having[word] + 0.5))
				score += idf * times * 2.2 / (times + 1.2 * (0.25 + 0.75 * len(doc) / average))
		scores.append(score)
	return scores


_EVERYDAY = frozenset(_wordsOf(
	"a an the my me i you your it its this that these those is are was be do does did have has what which who how "
	"many much in on at of to for from with and or please can could would tell show give list say read find get "
	"use using powershell power shell command commands script computer pc all any some there here now just right "
	"into up out about set am not"))


# --- What the words ask for ---

_PS = re.compile(r"\b(power\s?shell|pwsh|cmdlets?)\b", re.IGNORECASE)
# PowerShell named as the means: "use PowerShell to", "with a PowerShell command", "in PowerShell". Its name alone
# is not enough: "type this into PowerShell" and "close the PowerShell window" are about a window.
_BY_PS = re.compile(
	r"\b(?:use|using|with|via|through|by|in|from|have|let|ask)\s+(?:a\s+|the\s+|windows\s+)?power\s?shell\b(?!\s+(?:window|prompt|console|ise)\b)"
	r"|\bpower\s?shell\s+(?:commands?|scripts?|to|can|could|should)\b|\bcmdlets?\b", re.IGNORECASE)
_NOT_A_JOB = re.compile(
	r"^\W*(?:please\s+)?(?:open|start|launch|close|quit|exit|fire up|bring up|switch to|go to)\s+(?:a |the |windows |my )*power\s?shell(?: window| prompt| console)?\W*$"
	r"|^\W*what(?:'s| is| are)?\s+(?:a |the |windows )?(?:power\s?shell|cmdlets?)\W*$"
	r"|^\W*(?:tell me|explain)\s+(?:about |what )?(?:windows )?power\s?shell(?: is)?\W*$", re.IGNORECASE)
_HISTORY = re.compile(
	r"\bwhat (?:power\s?shell|scripts?|commands?)\b.{0,20}\b(?:did|have) (?:you|visionclaw)\b.{0,12}\b(?:run|ran|execute[d]?|use[d]?)\b"
	r"|^\W*what did (?:you|visionclaw) (?:just |last )?run\b"
	r"|\b(?:last|latest|previous|most recent)\s+(?:power\s?shell\s+)?(?:run|script)\b"
	r"|\b(?:last|latest|previous)\s+power\s?shell\s+(?:command|run|script)\b"
	r"|\bpower\s?shell\s+(?:history|runs)\b|\bhistory of (?:the |your )?(?:power\s?shell|scripts)\b"
	r"|\bscripts? (?:that )?(?:you|visionclaw) (?:ran|have run|ran today)\b", re.IGNORECASE)
_FORGET = re.compile(
	r"\b(?:forget|delete|clear|erase|wipe|remove|throw away)\b.{0,30}\b(?:power\s?shell|scripts?)\s+(?:history|runs?|records?)\b"
	r"|\b(?:forget|delete|clear|erase|wipe|remove)\b.{0,20}\bhistory of (?:the |your |all )?(?:power\s?shell|scripts)\b"
	r"|\b(?:forget|delete|erase)\b.{0,12}\b(?:the |that )?last (?:power\s?shell )?(?:run|script)\b", re.IGNORECASE)
if host.LINUX:
	# There the list is one of commands (onlinux/commands.py).
	_FORGET = re.compile(_FORGET.pattern
		+ r"|^\W*(?:please\s+)?(?:forget|delete|clear|erase)\s+(?:all\s+)?(?:the\s+)?(?:last\s+command|(?:whole\s+)?list\s+of\s+(?:the\s+)?commands|commands)(?:\s+(?:that\s+)?you\s+(?:ran|have\s+run))?\W*$",
		re.IGNORECASE)
_KEEP = re.compile(
	r"\b(?:keep|save|store|hold on to)\b.{0,12}\b(?:that|the|this)\b.{0,12}\b(?:last\s+)?(?:power\s?shell\s+)?script\b"
	r"|\b(?:keep|save|store)\b.{0,12}\b(?:that|the|this)\s+(?:last\s+)?power\s?shell\s+(?:command|run|script)\b", re.IGNORECASE)
_INFO = re.compile(
	r"\bwhat (?:all )?(?:can|could) (?:you|visionclaw) do (?:with|in|through|using|by)\s+(?:windows\s+)?(?:power\s?shell|commands)\b"
	r"|\b(?:which|what|list|show|tell me)\b.{0,24}\b(?:power\s?shell\s+)?abilities\b"
	r"|\bwhat (?:power\s?shell )?(?:commands|things) (?:can|do) (?:you|visionclaw) (?:run|know|have|do) (?:with|in|through) power\s?shell\b"
	r"|\bwhat (?:are|is) (?:you|visionclaw) able to do (?:with|in|through) power\s?shell\b", re.IGNORECASE)
# The user asks to have a PowerShell script or command written (Phase 4): "write a PowerShell command that ...".
# Then a model that may write PowerShell writes it one piece at a time (claw/pswriter.py), unless an ability does it.
_WRITE = re.compile(
	r"\b(?:write|make|create|generate|give|build)(?:\s+me)?\s+(?:a\s+|an\s+|some\s+|the\s+)?(?:short\s+|small\s+|quick\s+|little\s+)?"
	r"(?:windows\s+)?power\s?shell\s+(?:script|command|one[- ]liner|line|code|snippet|pipeline)\s+(?:that|which|to|for|so)\b", re.IGNORECASE)
# Words that send what was found somewhere: then the job changes something.
_TO_FILE = re.compile(
	r"\b(?:save|write|put|export|store|dump)\b.{0,40}\b(?:as|in|into|to)\s+(?:a |the )?(?:file|csv|text file|spreadsheet)\b"
	r"|\b(?:save|write|export)\b.{0,30}\b(?:list|result|results|output|them|it)\b.{0,30}\b[\w-]+\.(?:csv|txt)\b", re.IGNORECASE)
_TO_CLIPBOARD = re.compile(r"\b(?:on|onto|to|into) (?:the |my )?clipboard\b|\bcopy (?:the |that |this )?(?:list|result|results|output)\b", re.IGNORECASE)
_COUNTS = re.compile(r"\b(?:and|then)\s+(?:count (?:them|those|how many)|tell me how many|say how many)\b|\bhow many of (?:them|those)\b", re.IGNORECASE)
_SORTS = re.compile(r"\b(?:sorted?|order(?:ed)?|arranged?)\s+by\s+(?:the\s+|their\s+)?([a-z ]{2,30})", re.IGNORECASE)
_ONLY = re.compile(r"\bonly (?:the ones|those|the lines|the rows|them)\s+(?:that|which|with|whose)\b.{0,30}\b(?:contain|contains|containing|mention|mentions|has|have|with|named|called)\s+", re.IGNORECASE)


# A request that asks something, by how it begins. A question never changes anything: where an ability that only
# looks and one that changes something are both named by the words ("does explorer show hidden files", "show
# hidden files"), the question gets the one that looks and the instruction the one that changes (Phase 8).
_ASKS = re.compile(
	r"^\W*(?:is|are|am|was|were|does|do|did|has|have|which|what|what's|whats|who|where|when|"
	r"how (?:many|much|fast|slow|big|large|long|far|often))\b", re.IGNORECASE)


def asks(request):
	return bool(_ASKS.match(str(request or "")))


_DOES = re.compile(
	r"^\W*(?:please\s+)?(?:(?:in|on) (?:this|the|that) [\w' -]{1,40},\s*)?(?:can you\s+|could you\s+)?(?:turn|switch|set|click|press|open|close|"
	r"enable|disable|check|uncheck|tick|untick|select|choose|type|go to|move|drag|start|stop|launch|change|make|install)\b", re.IGNORECASE)


def sinkOf(request):
	"""Where the words send what was found: "file", "clipboard" or None."""
	if _TO_CLIPBOARD.search(request or ""):
		return "clipboard"
	if _TO_FILE.search(request or ""):
		return "file"
	return None


# An ability went poorly here when it was used at least this often and Laplace's rule, (good + 1) / (good + bad + 2),
# is below this share (2026-11-24; as modelpick.LEAST_SEEN and POOR for models).
WENT_LEAST, WENT_POOR = 5, 0.5


def wentPoorly(pair):
	"""Whether (good, bad) says that an ability went poorly on this computer."""
	if not pair:
		return False
	good, bad = pair
	return good + bad >= WENT_LEAST and (good + 1) / (good + bad + 2) < WENT_POOR


class Abilities:
	"""VisionClaw's abilities and the user's own. folders: (folder, source) pairs; a later ability of the same
	name takes the place of an earlier one, so the user's copy of a built-in ability is used in its place."""

	def __init__(self, folders=None):
		self.folders = list(folders) if folders is not None else [(BUILT_IN, OURS)]
		self.byName, self.problems = {}, {}
		# How each ability went here: something with counts() giving {slug: (good, bad)}, or a function that gives it,
		# or None (offered()).
		self.went = None
		self.load()

	def load(self):
		self.byName, self.problems = {}, {}
		for folder, source in self.folders:
			try:
				names = sorted(os.listdir(folder))
			except OSError:
				continue
			for slug in names:
				path = os.path.join(folder, slug, FILE)
				if not os.path.isfile(path) or len(self.byName) >= MAX_ABILITIES:
					continue
				try:
					with open(path, encoding="utf-8-sig") as f:
						ability = parse(f.read(), slug, source, path)
				except (OSError, AbilityError, UnicodeDecodeError) as e:
					self.problems[slug] = [str(e)]
					continue
				wrong = check(ability)
				if wrong:
					self.problems[slug] = wrong
					continue
				if host.LINUX:
					from ..onlinux import abilities as onLinux
					ability, why = onLinux.fit(ability)
					if ability is None:
						self.problems[slug] = [why]
						continue
				self.byName[slug] = ability
		return self

	def get(self, slug):
		return self.byName.get(slug)

	def all(self):
		return list(self.byName.values())

	def sources(self):
		return [ability for ability in self.byName.values() if not ability.isStage]

	def stages(self):
		return [ability for ability in self.byName.values() if ability.isStage]

	# Offering.

	def offered(self, request, here=None, explicit=False, most=MAX_OFFERED, looking=False):
		"""The abilities a request may mean, the best first, at most `most`: those that fit where the user is and
		whose starting words are in the request; with the word PowerShell in the request (explicit), also those
		whose description shares telling words with it. looking: only abilities that only look, as for a link of a
		chain that reads a setting before it is changed ("turn on dark mode" then means: say the mode).
		Returns (ability, starting-word score, ranking score)."""
		words = _wordsOf(request)
		self._asked = str(request or "")
		found = []
		fitting = []
		for ability in self.sources():
			fit, specific = scope.fits(ability.scope, here)
			if fit and (explicit or not ability.explicit) and wanted(ability, request) and (ability.looks or not looking):
				fitting.append((ability, specific))
		ranks = _bm25(request, [ability.words() for ability, _specific in fitting])
		for (ability, specific), rank in zip(fitting, ranks):
			hit = hitScore(ability, words)
			if hit or (explicit and rank > 0):
				found.append((ability, hit, rank, specific))
		# A tool the user names as the means ("with nl", "use grep to"): the abilities that can run that very tool
		# come before those that cannot, whatever other words they share with the request.
		named = psalike.toolNamed(request)
		# Among abilities whose words are in the request equally strongly, a question takes the one that only looks
		# first and an instruction the one that changes something. Where no ability's own words are in the request
		# (PowerShell was named as the means), nothing is put first for that: the nearest by what they say come first.
		question = asks(request)
		# How each ability went on this computer (powershelltools: abilities-went.json), 2026-11-24: one that went badly
		# here goes behind one the words fit just as well; it never goes before one they fit better, and with no counts or
		# too few the order is as it was.
		went = self.went() if callable(self.went) else self.went
		try:
			counts = went.counts() if went is not None else {}
		except Exception:
			counts = {}
		found.sort(key=lambda item: (
			0 if named and named in item[0].needs else 1, -item[1], 0 if (not item[1] or item[0].looks == question) else 1,
			1 if wentPoorly(counts.get(item[0].slug)) else 0, -item[3], -item[2], item[0].slug))
		return [(ability, hit, rank) for ability, hit, rank, _specific in found[:most]]

	def clear(self, offered):
		"""The offered ability that is clearly the one, or None where a model must choose: its starting words are
		in the request and no other's are as strongly."""
		if not offered or not offered[0][1]:
			return None
		if len(offered) > 1 and offered[1][1] >= offered[0][1]:
			# Two with equally strong words: clear all the same where only the first can run the tool the user named,
			# or where one only looks and the other changes something: then how the request begins tells them apart,
			# and offered() put the right one first.
			named = psalike.toolNamed(self._asked) if getattr(self, "_asked", None) else None
			moods = offered[0][0].looks != offered[1][0].looks and offered[0][0].looks == asks(getattr(self, "_asked", ""))
			third = len(offered) > 2 and offered[2][1] >= offered[0][1]
			if not (named and named in offered[0][0].needs and named not in offered[1][0].needs) and not (moods and not third):
				return None
		return offered[0][0]

	def stagesIn(self, request, source):
		"""The links plain code reads from the words, after a beginning: a count, an order, an end."""
		found = []
		if source is not None and not source.shows:
			return found
		# "only the ones whose name has ...": kept to those, before they are put in order or counted.
		if _ONLY.search(request or "") and self.get("only-matching"):
			found.append(self.get("only-matching"))
		order = _SORTS.search(request or "")
		if order and self.get("sort-them") and source is not None and columnOf(order.group(1), source.shows):
			found.append(self.get("sort-them"))
		if _COUNTS.search(request or "") and self.get("count-them"):
			found.append(self.get("count-them"))
		sink = sinkOf(request)
		if sink == "file" and self.get("save-as-file"):
			found.append(self.get("save-as-file"))
		elif sink == "clipboard" and self.get("list-to-clipboard"):
			found.append(self.get("list-to-clipboard"))
		return found

	def wish(self, request, here=None):
		"""Which PowerShell job a request asks for, read from the user's own words by plain code, or None. Kept
		narrow: it stands before every older job in the planner's list. {"job": one of JOBS, "explicit": the words
		name PowerShell, "ability": the best ability's name or ""}."""
		text = " ".join(str(request or "").split())
		if not text:
			return None
		if psforms.scriptOf(text) is not None:
			return {"job": SCRIPT, "explicit": True, "ability": ""}
		if _NOT_A_JOB.match(text):
			return None
		# A request of several sentences is several things: each is read on its own once the request is split
		# (planner.split). Found on 2026-12-01: "Look through my folders for plan. Then tell me how big it is." was taken
		# whole for the folder's size, once a sentence's full stop no longer hid the ability's words.
		if _SENTENCE_END.search(text.rstrip(" .!?")):
			return None
		# Tools: what VisionClaw downloaded, a tool to download, a tool to remove (claw/toolpacks.py).
		tools = toolpacks.wish(text)
		if tools is not None:
			return {"job": tools["job"], "explicit": False, "ability": "", "tool": tools["tool"]}
		if _FORGET.search(text):
			return {"job": FORGET, "explicit": True, "ability": ""}
		if _KEEP.search(text) and not _TO_FILE.search(text.replace("script", "")):
			return {"job": KEEP, "explicit": True, "ability": ""}
		if _HISTORY.search(text):
			return {"job": HISTORY, "explicit": True, "ability": ""}
		if _INFO.search(text):
			return {"job": INFO, "explicit": True, "ability": ""}
		if _WRITE.search(text):
			return {"job": WRITE, "explicit": True, "ability": ""}
		explicit = bool(_BY_PS.search(text))
		offered = self.offered(text, here, explicit)
		if not offered:
			# PowerShell named as the means for something no ability's words fit: it is written for it.
			return {"job": WRITE, "explicit": True, "ability": ""} if explicit else None
		best = offered[0][0]
		if not explicit and not offered[0][1]:
			return None
		if not best.looks and asks(text):
			# A question changes nothing: where an ability that only looks is named by the words too, it is meant.
			looker = next((ability for ability, hit, _rank in offered if ability.looks and hit), None)
			if looker is not None:
				best = looker
		changes = not best.looks or sinkOf(text) is not None
		# Words that begin something to be done in a window ("turn on my nvidia gpu", "click the printers tab") ask
		# for no fact, whatever they name.
		if not explicit and not changes and _DOES.match(text) and not self._ownVerb(best, text):
			return None
		return {"job": DO if changes else LOOK, "explicit": explicit, "ability": best.slug}

	def _ownVerb(self, ability, text):
		"""Whether an instruction begins with the very word one of the ability's own starting phrases begins with,
		and that phrase is in it: "check the syntax of ..." is the syntax check, though "check" mostly begins
		something to be done in a window."""
		words = _wordsOf(re.sub(r"^\W*(?:please\s+)?(?:can you\s+|could you\s+)?", "", text, flags=re.IGNORECASE))
		return bool(words) and any(
			len(_wordsOf(phrase)) >= 2 and _wordsOf(phrase)[0] == words[0] and phraseIn(phrase, words) for phrase in ability.when)

	# The file the user can open.

	def indexText(self):
		"""ABILITIES-BY-SCOPE.md: every ability under the type of job it is, and under each place it is narrowed to."""
		lines = [
			"# VisionClaw's abilities, by where they apply", "",
			"Made by VisionClaw from its abilities; it is written again when they change, so do not edit it. An "
			"ability is something VisionClaw can do with a command on this computer. Ask for one in plain words. "
			"Those that change something are asked about first, every time.", ""]
		byType = {}
		for ability in self.all():
			byType.setdefault(ability.scope.type or "other", []).append(ability)
		lines.append("## By type of job")
		for kind in sorted(byType):
			lines += ["", f"### {kind}", ""]
			for ability in sorted(byType[kind], key=lambda item: item.name.lower()):
				lines.append(f"- {ability.name} ({ability.source}{', a link of a pipeline' if ability.isStage else ''}{', changes something' if not ability.looks else ''}): {ability.description}")
		groups, everywhere = scope.grouped((ability.name, ability.scope) for ability in self.all())
		for line, _fact, _weight in scope.LINES:
			if line in groups:
				lines += ["", f"## By {line}"]
				for value in sorted(groups[line]):
					lines += ["", f"### {value}", ""] + [f"- {name}" for name in sorted(groups[line][value])]
		lines += ["", "## Everywhere", "", ", ".join(sorted(everywhere)) + "."]
		return "\n".join(lines) + "\n"

	def infoText(self, here=None):
		"""What VisionClaw can do with PowerShell, in sentences, for the user who asks."""
		if host.LINUX:
			from ..onlinux import abilities as onLinux
			return onLinux.infoText(self, here)
		sources = self.sources()
		looking = sorted(ability.name for ability in sources if ability.looks)
		changing = sorted(ability.name for ability in sources if not ability.looks)
		links = sorted(ability.name for ability in self.stages())
		narrow = sorted(ability.name for ability in sources if not ability.scope.everywhere and scope.fits(ability.scope, here)[0] and here)
		parts = [
			f"VisionClaw has {len(sources)} abilities that work through a command on this computer. Ask for one in "
			"plain words; you never need to read or write a command.",
			f"{len(looking)} only look and change nothing: {_listed(looking)}.",
			(f"{len(changing)} change something, and each is said in plain words and asked about before it runs: {_listed(changing)}."
				if changing else ""),
			(f"What one of them finds can go on to: {_listed(links)}." if links else ""),
			(f"Made for where you are now: {_listed(narrow)}." if narrow else ""),
			"Where VisionClaw's own tool can do it, no PowerShell is started; say with PowerShell to have PowerShell do it. "
			"You can also hand over a script of your own: say run this PowerShell, a colon, and the script. It is "
			"checked, said in plain words and asked about like every script. To hear what was run, ask what PowerShell "
			"did you run.",
			"Where you name a tool such as grep, VisionClaw uses it if it is on this computer, and otherwise says what is "
			"closest and asks whether to download it. To hear what it downloaded, ask what tools did you download.",
		]
		return " ".join(part for part in parts if part)


def _listed(names):
	return ", ".join(names) if names else "none"


def computerFacts(config="", data="", addon="", environ=None):
	"""Places on this computer that plain code knows and a field of an ability may be given (`here:` in its line):
	NVDA's configuration folder with its add-ons, profiles and settings file, VisionClaw's own folders, and where
	programs keep their settings. Only what is there is in it; a field whose fact is missing says so and nothing
	runs. config: NVDA's configuration folder. data, addon: VisionClaw's data folder and its own folder."""
	environ = os.environ if environ is None else environ
	facts = {"nvda program": "nvda"}
	if config and os.path.isdir(config):
		facts["nvda config"] = os.path.normpath(config)
		addons = os.path.join(config, "addons")
		if os.path.isdir(addons):
			facts["nvda addons"] = os.path.normpath(addons)
			# Every manifest, and the Python files one to four folders below an add-on's own: named as patterns,
			# because a script is not handed a listing it makes while it runs.
			facts["nvda manifests"] = (os.path.join(addons, "*", "manifest.ini"),)
			facts["nvda addon code"] = tuple(os.path.join(addons, *(["*"] * depth), "*.py") for depth in (1, 2, 3, 4, 5))
		if os.path.isfile(os.path.join(config, "nvda.ini")):
			facts["nvda settings file"] = os.path.normpath(os.path.join(config, "nvda.ini"))
		if os.path.isdir(os.path.join(config, "profiles")):
			facts["nvda profiles"] = os.path.normpath(os.path.join(config, "profiles"))
	if data and os.path.isdir(data):
		facts["own data"] = os.path.normpath(data)
		if os.path.isdir(os.path.join(data, "logs")):
			facts["own logs"] = os.path.normpath(os.path.join(data, "logs"))
	if addon and os.path.isdir(addon):
		facts["own addon"] = os.path.normpath(addon)
	if host.LINUX:
		facts["nvda program"], home = "linda", os.path.expanduser("~")
		places = (environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config"), environ.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share"))
	else:
		places = (environ.get("APPDATA"), environ.get("LOCALAPPDATA"))
	settings = tuple(os.path.normpath(folder) for folder in places if folder and os.path.isdir(folder))
	if settings:
		facts["app settings"] = settings
	return facts


_PROGRAM_NAME = re.compile(r"^[\w][\w .+-]{0,60}$")
# Where Windows keeps the file of a program that is started by its name alone: the App Paths key, under the
# user's part of the registry first, then the computer's (seen on the owner's computer on 2026-11-21, where it
# gave the files of chrome, msedge, firefox and notepad; the key's name is also in claw/psrules.py, read in Phase 2).
APP_PATHS = "Software\\Microsoft\\Windows\\CurrentVersion\\App Paths"


def programPath(name, environ=None):
	"""The full path of a program's file for a name the user said ("notepad", "chrome"), or None: what Windows
	itself finds for that name, on the PATH first, then under App Paths. Plain code; only reads. A name with a
	folder in it, or with anything but letters, digits, spaces and a few marks, finds nothing."""
	name = str(name or "").strip().strip("\"'")
	if name.lower().endswith(".exe"):
		name = name[:-4]
	if not _PROGRAM_NAME.match(name):
		return None
	if host.LINUX:
		return host.program(name) or None
	import shutil
	found = shutil.which(name + ".exe", path=(environ or os.environ).get("PATH"))
	if not found:
		try:
			import winreg
		except ImportError:
			return None
		for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
			try:
				with winreg.OpenKey(hive, APP_PATHS + "\\" + name + ".exe") as key:
					value = str(winreg.QueryValueEx(key, None)[0] or "").strip().strip("\"")
			except OSError:
				continue
			value = os.path.expandvars(value)
			if value and os.path.isfile(value):
				found = value
				break
	return os.path.normpath(found) if found and os.path.isfile(found) else None


def columnOf(said, columns):
	"""The column of an ability's rows that the user's words name: "size" is Length, "name" is Name."""
	low = " ".join(str(said or "").lower().split())
	alike = {
		"size": ("length", "size", "sum", "workingset64", "capacity"), "biggest": ("length", "size"), "date": ("lastwritetime", "installedon", "timecreated"),
		"newest": ("lastwritetime", "installedon"), "name": ("name", "fullname", "processname", "displayname", "taskname"),
		"memory": ("workingset64",), "count": ("count",), "status": ("status", "state"), "time": ("lastwritetime", "timecreated"),
		"line": ("linenumber",), "type": ("extension", "name")}
	for column in columns:
		if column.lower() in low.replace(" ", ""):
			return column
	for word, names in alike.items():
		if re.search(r"\b" + word + r"\b", low):
			for column in columns:
				if column.lower() in names:
					return column
	return None


# --- The user's own places ---

_OWN_NAMES = {
	"desktop": "desktop", "documents": "documents", "document": "documents", "docs": "documents", "downloads": "downloads",
	"download": "downloads", "pictures": "pictures", "photos": "pictures", "music": "music", "videos": "videos", "video": "videos"}
_FOLDER_SAID = re.compile(
	r"\b(?:in|inside|within|under|from|of|at|on|to|into|through|across)\s+(?:my|the|this|that)\s+([\w' .&+-]{1,40}?)\s+(?:folder|directory)\b"
	r"|\b(?:the|my|a)\s+(?:folder|directory)\s+(?:called|named)?\s*([\w' .&+-]{1,40}?)(?=\s+(?:in|for|and|into|to|with|as)\b|[.,?!]|$)"
	r"|\b(?:my|the)\s+([\w'&+-]{1,30}(?:\s[\w'&+-]{1,30})?)\s+(?:folder|directory)\b"
	r"|\b(?:zip|pack|compress)(?: up)?\s+(?:my|the)\s+([\w' .&+-]{1,40}?)\s+(?:folder|directory)?\b", re.IGNORECASE)
_NAME_END = r"\"?(?=\s+(?:in|inside|into|under|on|to|with|and|using|that|which|saying|containing|holding|so|then|please|for|from)\b|[,?!]|\.?\s*$)"
_CALLED = re.compile(r"\b(?:called|named|name it|call it)\s+\"?([\w .()+#@&=~!^-]{1,80}?)" + _NAME_END, re.IGNORECASE)
_AS_NAME = re.compile(r"\b(?:as|into|to)\s+\"?([\w()+#@&=~!^-]{1,80}\.[A-Za-z][A-Za-z0-9]{0,7})" + _NAME_END, re.IGNORECASE)


def newName(request):
	"""What the user's words call something new: after "called" or "named"; else a name with an ending after "as",
	"into" or "to"."""
	found = _CALLED.search(request or "") or _AS_NAME.search(request or "")
	if not found:
		return None
	name = found.group(1).strip()
	# A name with an ending ends there: "hello.txt that says good morning" is hello.txt.
	ending = re.match(r"^([\w()+#@&=~!^-]+(?:\.[\w()+#@&=~!^-]+)*\.[A-Za-z][A-Za-z0-9]{0,7})(?=\s|$)", name)
	return ending.group(1) if ending else name


class Places:
	"""Files and folders found by their names in the user's own folders. own: {key: path} for Desktop, Documents,
	Downloads, Music, Pictures, Videos (the keys of _OWN_NAMES). judge: a claw/pscheck.Where, whose zone() says
	whose a place is; without one every place under the own folders counts as the user's own."""

	def __init__(self, own, judge=None):
		self.own = {key: os.path.normpath(path) for key, path in (own or {}).items() if path and os.path.isdir(path)}
		self.judge = judge

	def mine(self, path):
		"""Whether a place is in the user's own folders, judged by where it really leads, and not where keys are kept."""
		if self.judge is not None:
			try:
				return self.judge.zone(path) in ("own", "work") or (self.judge.mine(path) and self.judge.zone(path) not in ("secret", "lasting"))
			except Exception:
				return False
		real = os.path.realpath(path).lower()
		return any(real == os.path.realpath(root).lower() or real.startswith(os.path.realpath(root).lower() + os.sep) for root in self.own.values())

	def root(self, said):
		"""One of the user's own folders by its name, or None."""
		low = " ".join(str(said or "").lower().replace("my ", "").split())
		key = _OWN_NAMES.get(low) or _OWN_NAMES.get(low.replace(" folder", ""))
		return self.own.get(key) if key else None

	def rootsIn(self, request):
		"""The own folders the words name, in the order said."""
		found = []
		for word in re.findall(r"[a-z]+", str(request or "").lower()):
			path = self.own.get(_OWN_NAMES.get(word, ""))
			if path and path not in found:
				found.append(path)
		return found

	def _walk(self, roots):
		seen = 0
		for root in roots:
			base = root.rstrip(os.sep).count(os.sep)
			for folder, folders, files in os.walk(root):
				if folder.count(os.sep) - base >= FIND_DEPTH:
					folders[:] = []
				folders[:] = [name for name in folders if not name.startswith((".", "$")) and name.lower() not in ("node_modules", "appdata", "__pycache__")]
				seen += len(folders) + len(files)
				yield folder, folders, files
				if seen > FIND_MOST:
					return

	def folders(self, name, request=""):
		"""The folders called this, in the user's own folders: one of the own folders by its name; else a folder of
		exactly this name; else folders whose name has every word of it."""
		root = self.root(name)
		if root:
			return [root]
		wanted = " ".join(str(name or "").lower().split())
		if not wanted:
			return []
		roots = self.rootsIn(request) or list(self.own.values())
		exact, close = [], []
		words = wanted.split()
		for folder, folders, _files in self._walk(roots):
			for found in folders:
				low = found.lower()
				if low == wanted:
					exact.append(os.path.join(folder, found))
				elif all(word in low for word in words):
					close.append(os.path.join(folder, found))
		return [path for path in (exact or close) if self.mine(path)][:20]

	def files(self, name, request=""):
		"""The files called this, in the user's own folders: exactly this name first; a name without an ending
		also finds files that have it before their ending."""
		wanted = " ".join(str(name or "").lower().split())
		if not wanted:
			return []
		roots = self.rootsIn(request) or list(self.own.values())
		exact, stems = [], []
		for folder, _folders, files in self._walk(roots):
			for found in files:
				low = found.lower()
				if low == wanted:
					exact.append(os.path.join(folder, found))
				elif os.path.splitext(low)[0] == wanted:
					stems.append(os.path.join(folder, found))
		return [path for path in (exact or stems) if self.mine(path)][:20]

	def folderNames(self, request):
		"""What the words call a folder, in order: "my notes folder" gives notes; an own folder's name counts too."""
		found = []
		for match in _FOLDER_SAID.finditer(str(request or "")):
			name = next((group for group in match.groups() if group), "").strip(" .'")
			name = re.sub(r"^(?:my|the|whole|entire|all of my)\s+", "", name, flags=re.IGNORECASE)
			if name and name.lower() not in ("this", "that", "a", "the", "same") and name not in found:
				found.append(name)
		for word in re.findall(r"[a-z]+", str(request or "").lower()):
			if word in _OWN_NAMES and not any(_OWN_NAMES.get(name.lower()) == _OWN_NAMES[word] for name in found):
				found.append(word)
		return found


# --- A plan: the links, their values, and how it is done ---

class Link:
	def __init__(self, ability, values=None, tooMany=None):
		self.ability, self.values = ability, dict(values or {})
		# (the folder, the field) where the folder holds more files than are handed to PowerShell or a tool by name
		# (psforms.MAX_FILES): VisionClaw's own tool walks the folder itself; a way that needs every file named says so
		# when it is the way that is taken (Runner.do).
		self.tooMany = tooMany


def render(links):
	"""The PowerShell script of a chain of links: the beginning's text, each link's text after a pipe, the columns
	as a table of text, and an end where there is one. Raises psforms.FormError where a value does not fit."""
	source = links[0].ability
	if not source.powershell:
		raise AbilityError(f"{source.name} has no PowerShell text.")
	shows = list(source.shows)
	parts = [psforms.render(source.powershell, source.params, links[0].values, shows)]
	ends = []
	for link in links[1:]:
		text = psforms.render(link.ability.stage, link.ability.params, link.values, shows)
		if link.ability.sink:
			ends.append(text)
			continue
		parts.append(text)
		if link.ability.shows:
			shows = list(link.ability.shows)
	if shows:
		parts.append("Select-Object -Property " + ", ".join(shows))
		parts.append("ConvertTo-Csv -NoTypeInformation")
	return " | ".join(parts + ends)


def rowsOf(output):
	"""The rows of a table of text as PowerShell's ConvertTo-Csv writes it: a list of dictionaries."""
	text = str(output or "").strip("\r\n")
	if not text.strip():
		return []
	lines = text.splitlines()
	if lines and lines[0].startswith("#TYPE"):
		text = "\n".join(lines[1:])
	return [dict(row) for row in csv.DictReader(io.StringIO(text))]


def _size(value):
	try:
		number = float(str(value).replace(",", ""))
	except ValueError:
		return str(value)
	for unit, size in (("gigabytes", 1 << 30), ("megabytes", 1 << 20), ("kilobytes", 1 << 10)):
		if number >= size:
			return f"{number / size:.1f} {unit}"
	return f"{int(number)} bytes"


_BATTERY = {
	"1": "running on the battery", "2": "plugged in", "3": "fully charged", "4": "low", "5": "critically low", "6": "charging",
	"7": "charging, and high", "8": "charging, and low", "9": "charging, and critically low", "10": "in a state Windows does not name",
	"11": "partly charged"}
_FORMATS = {
	"size": _size,
	"name": lambda value: os.path.basename(str(value).rstrip("\\/")) or str(value),
	"side": lambda value: {"<=": "only in the first file", "=>": "only in the second file", "==": "in both"}.get(str(value).strip(), str(value)),
	"yesno": lambda value: {"true": "yes", "false": "no"}.get(str(value).strip().lower(), str(value) or "not known"),
	"kind": lambda value: "folder" if str(value).strip().lower() == "true" else "file",
	"battery": lambda value: _BATTERY.get(str(value).strip(), f"in state {value}"),
	"connected": lambda value: {"1": "connected", "2": "not connected", "connected": "connected", "disconnected": "not connected"}.get(
		str(value).strip().lower(), "in a state that is not known"),
	"or": lambda value: str(value) if str(value).strip() else "not given",
	"dir": lambda value: os.path.dirname(str(value).rstrip("\\/")) or str(value),
	# The folder a file is in, by its name alone: an add-on's folder for its manifest.
	"folder": lambda value: os.path.basename(os.path.dirname(str(value).rstrip("\\/"))) or str(value),
	# Settings of Windows as their values say them (Phase 8). What each value means was read on Microsoft Learn or
	# seen on the owner's computer against what Windows itself reports, on 2026-11-21; the abilities name the page.
	# A value that is not one of those known is said as it is, never guessed.
	"showhide": lambda value: _valueSaid(value, {"0": "shown", "1": "hidden"}),
	"showonly": lambda value: _valueSaid(value, {"1": "shown"}, other="not shown"),
	"lightdark": lambda value: _valueSaid(value, {"0": "dark", "1": "light"}),
	"swapped": lambda value: _valueSaid(value, {"0": "the usual way round", "1": "swapped"}),
	"align": lambda value: _valueSaid(value, {"0": "at the left", "1": "in the centre"}),
}


def _valueSaid(value, known, other=None):
	text = str(value).strip()
	if text in known:
		return known[text]
	if not text:
		return "not set, as when it was never changed"
	return other if other is not None else f"set to {text}, a value VisionClaw has no words for"


_ONE = re.compile(r"(?<![\w.,])1 (line|word|character|file|core|row|byte|error|thing|logical processor)s\b")


def formatted(form, row, values=None):
	"""One sentence or line from a form with {Column} and {Column:how} in it. A column that is not there is said
	as nothing; a field of the request ({text}) is said as the user gave it."""
	def fill(found):
		name, how = found.group(1), found.group(2)
		value = row.get(name) if name in row else (values or {}).get(name, "")
		if isinstance(value, (list, tuple)):
			value = f"{len(value)} files"
		value = "" if value is None else str(value).strip()
		return _FORMATS[how](value) if how in _FORMATS else value
	# One of a thing is said as one: "1 line", not "1 lines".
	return _ONE.sub(lambda found: "1 " + found.group(1), " ".join(_FIELD.sub(fill, form).split()))


def said(links, rows=None, text="", notes=()):
	"""What a chain found, as sentences and lines for the ear: how many first, then each thing on its own line,
	with every name and number as it is. Nothing is cut: where more was there than was asked for, that is said."""
	last = next((link.ability for link in reversed(links) if not link.ability.sink and (link.ability.shows or link.ability.one or link.ability.each)), links[0].ability)
	values = {}
	for link in links:
		values.update(link.values)
	limit = next((link.values.get(param.name) for link in links for param in link.ability.params.values() if param.more and link.values.get(param.name)), None)
	parts = []
	if rows is None:
		body = str(text or "").strip("\r\n")
		parts.append((formatted(last.lead, {}, values) + "\n" if last.lead and body.strip() else "") + body if body.strip() else (formatted(last.none, {}, values) or "Nothing was found."))
	elif not rows:
		parts.append(formatted(last.none, {}, values) or "Nothing was found.")
	else:
		more = limit is not None and len(rows) > int(limit)
		if more:
			rows = rows[:int(limit)]
		if last.each:
			one, many = last.count
			head = f"Found {len(rows)} {one if len(rows) == 1 else many}" if many else ""
			if more:
				head = (head or f"Here are {len(rows)}") + f"; there are more than these {len(rows)}"
			lines = [formatted(last.each, row, values) for row in rows]
			lead = formatted(last.lead, rows[0], values) if last.lead else ""
			parts.append("\n".join(([lead] if lead else []) + ([head + ":"] if head else []) + lines))
		elif last.one:
			parts.append("\n".join(formatted(last.one, row, values) for row in rows))
		else:
			parts.append("\n".join(", ".join(f"{name}: {value}" for name, value in row.items()) for row in rows))
	parts += [note for note in notes if note]
	return "\n".join(part for part in parts if part)


def runPocket(links, cancel=None):
	"""Do a chain with VisionClaw's own pocket tools. Returns a pocket.Found. Raises pocket.PocketError."""
	source = links[0]
	tool = pocket.SOURCES[source.ability.pocket]
	takes = tool.__code__.co_varnames[:tool.__code__.co_argcount]
	found = tool(cancel=cancel, **{name: value for name, value in source.values.items() if name in takes})
	for link in links[1:]:
		if found.rows is None:
			raise AbilityError(f"{source.ability.name} gives text, not rows, so {link.ability.name} cannot follow it.")
		found.rows = pocket.STAGES[link.ability.pocket](found.rows, **link.values)
	return found


def pocketCan(links, request):
	"""Whether VisionClaw's own pocket tools do the whole chain: every link has one, none is an end that writes,
	and the user did not ask for PowerShell by name, which on Linux changes nothing."""
	if _BY_PS.search(request or "") and not host.LINUX:
		return False
	return all(link.ability.pocket and not link.ability.sink for link in links) and links[0].ability.pocket in pocket.SOURCES


# --- Asking a model: one small form at a time ---

_CHOOSE_SYSTEM = (
	"You choose what VisionClaw, an assistant inside the NVDA screen reader for a blind person, does with a command "
	"on this computer for one thing the user asked. Choose the one that does what was asked:\n{0}")
# Said besides to a model that is not one of the very smallest, which can tell that nothing fits.
_NONE_FITS = (
	"\nChoose by what is to be found or done. A file's or folder's name, a number, a kind of file, and where the "
	"result is to go are filled in afterwards and are no reason to answer none. Answer none only where none of the "
	"lines is about what was asked.")
# The first wording, "Where none of them does the whole of what was asked, answer none", was measured with
# Qwen3.5 9B on 2026-11-20 with the model asked for every choice: it answered none for 12 of 51 requests of
# requests-ps2.json and 5 of 36 of requests-ps3.json that an ability does, taking a name or a place for the
# result as something the ability's line lacks.
# The form in which a model named several abilities in order was measured with Qwen3.5 9B on 2026-11-20
# (tests/live_powershell.py, requests-ps2.json): of 51 requests it added a link nobody had asked for to 9, four
# times one that puts what was found on the clipboard. So a model chooses one ability, and what follows it is
# read from the user's own words by plain code (stagesIn).
_FILL_SYSTEM = (
	"You fill in a small form for VisionClaw, an assistant inside the NVDA screen reader for a blind person. Take "
	"every answer from what the user asked and copy its words exactly. For a file or a folder write only its name, "
	"as the user said it, never a path.")


def chooseSchema(names, none=True):
	return {"type": "object", "properties": {"ability": {"type": "string", "enum": list(names) + ([NONE] if none else [])}}, "required": ["ability"]}


def formSchema(ability, names, fields=()):
	return {"type": "object", "properties": {name: ability.params[name].schema(fields) for name in names}, "required": list(names)}


# What is said to somebody who names PowerShell where there is none.
NO_POWERSHELL = "VisionClaw did this by itself: PowerShell is not a part of this computer."
_HEAR = "Ask which abilities do you have to hear what there is." if host.LINUX else "Ask what can you do with PowerShell to hear what there is."


class Planner:
	"""Turns one request into a chain of links with their values. abilities: an Abilities. places: a Places.
	llm: the models (claw/llm.LLM), or None where plain code must do all of it. role: which model is asked.
	small: the model is one of the very smallest: it gets one field at a time and is never given "none".
	ask(question, choices): the user's choice as an index; used where several files or folders fit a name."""

	def __init__(self, abilities, places, llm=None, role="vision", small=False, ask=None, note=None):
		self.abilities, self.places, self.llm, self.role, self.small = abilities, places, llm, role, small
		self.ask, self.note = ask, note or (lambda text: None)
		# findProgram(name): a program's file by its name, or None; programPath where nothing else is handed in.
		self.findProgram = None
		self.modelCalls = 0
		# Abilities that were tried for this request and did not do it: not chosen again (claw/psloop.py).
		self.tried = set()
		# What the model is told besides when it chooses again after a failure, in general words.
		self.hint = ""

	def _json(self, system, user, schema, tokens=120):
		self.modelCalls += 1
		return self.llm.json(self.role, system, user, schema, maxTokens=tokens)

	def chain(self, request, here=None, explicit=False, sure=True, looking=False):
		"""The abilities for a request, in order: the beginning, then the links plain code reads from the words.
		Raises NoAbility where none does it. sure: where one ability's own words are clearly in the request, it is
		taken without a model; False where the user asked to have something written, so that the model is asked
		whether an ability does all of it. looking: the job only looks, so only abilities that only look are
		offered; where none of those fits, the others are, and whoever runs it says that it was not done."""
		# Reached without an ability's own words in the request, as through a skill: the nearest by what they say.
		offered = []
		if looking or asks(request):
			# A question never changes anything: where an ability that only looks has its own words in the request,
			# only those are offered, whatever job the request was sent to.
			only = self.abilities.offered(request, here, explicit, looking=True)
			if looking or any(hit for _ability, hit, _rank in only):
				offered = only
		offered = offered or self.abilities.offered(request, here, explicit) or self.abilities.offered(request, here, True)
		offered = [item for item in offered if item[0].slug not in self.tried]
		if not offered:
			raise NoAbility(
				f"None of VisionClaw's abilities does that. {_HEAR} Nothing was run.")
		if not sure and self.small:
			# Asked to have a script written: whether an ability does all of it is the model's to say, and a very small model
			# cannot say that none does. Plain code does not guess here: no ability is taken, and the script is written.
			# Found inside NVDA on 2026-11-24 with Qwen3.5 2B, which was made to take the text search for files by age.
			raise NoAbility(
				"VisionClaw takes none of its own abilities for a script you asked to have written, because the model that "
				"chooses is too small to tell whether one does all of it. Nothing was run.")
		source = self.abilities.clear(offered) if sure and not self.hint else None
		if source is None:
			if self.llm is None:
				source = offered[0][0]
			else:
				names = [ability.slug for ability, _hit, _rank in offered]
				listed = "\n".join(f"- {ability.slug}: {ability.description}" for ability, _hit, _rank in offered)
				user = f"The user asked: \"{request}\"\nWhich one fits?" + (f"\n{self.hint}" if self.hint else "")
				# A very small model cannot say that nothing fits, so it is never given that as a choice.
				system = _CHOOSE_SYSTEM.format(listed) + ("" if self.small else _NONE_FITS)
				answer = self._json(system, user, chooseSchema(names, none=not self.small), 40).get("ability")
				if answer == NONE and not self.small:
					raise NoAbility(
						f"None of VisionClaw's abilities does all of that. {_HEAR} Nothing was run.")
				source = self.abilities.get(answer)
				if source is None or source.isStage:
					# A model that names nothing that begins: the best by the words is taken, and that is said.
					source = offered[0][0]
					self.note(f"The model named no ability that fits, so the one the words point to most was taken: {source.name}.")
		links = [source]
		for ability in self.abilities.stagesIn(request, source):
			if ability in links or not source.shows or len(links) >= MAX_LINKS:
				continue
			if any(link.sink for link in links):
				break
			links.append(ability)
		# An end comes last, whatever order a model gave.
		links.sort(key=lambda ability: 1 if ability.sink else 0)
		return links

	# Fields.

	def _place(self, param, name, request, used):
		"""The full path a name stands for, for a field that is a place. Where several fit, the user chooses."""
		kind = param.kind
		if kind in (psforms.NEWFILE, psforms.NEWFOLDER):
			return self._newPlace(param, name, request, used)
		if kind == psforms.FOLDER:
			# "work folder" and "my work folder" are the folder work.
			name = re.sub(r"^(?:my|the|this|that)\s+", "", str(name).strip(), flags=re.IGNORECASE)
			name = re.sub(r"\s+(?:folder|directory)$", "", name, flags=re.IGNORECASE) or name
			# What the words call a folder may have more words before its name ("python files in my work"): the
			# longest end of it that is a folder is taken.
			words = name.split()
			for start in range(1, len(words)):
				if self.places.folders(name, request):
					break
				shorter = " ".join(words[start:])
				if self.places.folders(shorter, request):
					name = shorter
					break
		found = self.places.folders(name, request) if kind == psforms.FOLDER else self.places.files(name, request)
		found = [path for path in found if path not in used] or found
		what = "folder" if kind == psforms.FOLDER else "file"
		if not found:
			raise AbilityError(
				f"No {what} called {name} was found in your own folders: Desktop, Documents, Downloads, Music, Pictures and "
				"Videos. Say its name as it is written, and which folder it is in. Nothing was run.")
		if len(found) == 1:
			return found[0]
		if self.ask is None:
			raise AbilityError(f"{len(found)} {what}s are called {name}: {'; '.join(found)}. Say which folder it is in. Nothing was run.")
		index = self.ask(f"{len(found)} {what}s are called {name}. Which one do you mean?", found + ["None of these"])
		if index is None or index >= len(found):
			raise AbilityError("You chose none of them, so nothing was run.")
		return found[index]

	def _newPlace(self, param, name, request, used=()):
		"""Where something new is made: a name the user said, in the folder they named for it; where they named
		none, beside what it is made from, else in Documents. Never over something that is there."""
		name = str(name or "").strip().strip("\"'")
		if not name or os.sep in name or "/" in name or name in (".", ".."):
			raise AbilityError("Something new needs a name, and no folders in the name. Say what to call it. Nothing was run.")
		named = [folder for folder in self.places.folderNames(request) if folder.lower() != name.lower()]
		parent = None
		for folder in named:
			# A folder that is what the new thing is made from is not where it goes.
			found = [path for path in self.places.folders(folder, request) if path not in used]
			if found:
				parent = found[0]
				break
		if parent is None and used:
			parent = os.path.dirname(used[0])
			if not self.places.mine(parent):
				parent = None
		if parent is None:
			parent = self.places.own.get("documents") or next(iter(self.places.own.values()), None)
			if parent is None:
				raise AbilityError("Your own folders could not be found, so nothing was made.")
			self.note(f"No folder was named for it, so it goes into {parent}.")
		path = os.path.join(parent, name)
		if os.path.exists(path):
			raise AbilityError(f"{path} is there already, and VisionClaw never writes over something. Say another name. Nothing was run.")
		return path

	def _settle(self, ability, param, value, request, used, columns):
		"""A value for a field, checked. A place is looked up by its name; a model's words must be the user's own."""
		if param.kind in psforms.PLACES:
			path = self._place(param, value, request, used)
			used.append(path)
			return psforms.checked(param, path)
		if param.kind == psforms.FIELD:
			return psforms.checked(param, columnOf(value, columns) or value, columns)
		if param.kind == psforms.PROGRAM:
			path = (self.findProgram or programPath)(value)
			if not path:
				raise AbilityError(
					f"VisionClaw could not find a program file called {value} on this computer: it is not where Windows "
					"looks for programs by name. Say open and the program's name to have it looked for in the Start menu "
					"instead. Nothing was run.")
			return psforms.checked(param, path)
		return psforms.checked(param, value, columns)

	def _placeName(self, param, request, taken):
		"""What the user's own words call the file or folder a field wants, or None."""
		if param.kind in (psforms.FOLDER,):
			names = [name for name in self.places.folderNames(request) if name not in taken]
			return names[0] if names else None
		if param.kind == psforms.NEWFOLDER:
			return newName(request)
		files = [name for name in psforms.fileNames(request) if name not in taken]
		if param.kind == psforms.NEWFILE:
			# Something new is the name said after "called" or "as", or the last file name where there is no other.
			found = newName(request)
			if found and found not in taken:
				return found
			return files[-1] if files else None
		return files[0] if files else None

	def fill(self, ability, request, source=None, taken=None, used=None, here=None):
		"""The values of an ability's fields: by plain code from the user's own words first, by a model for what
		is left, by what the ability itself gives where the words say nothing. Raises AbilityError with a plain
		sentence where a field that is needed cannot be had."""
		taken = taken if taken is not None else []
		used = used if used is not None else []
		columns = list(source.shows) if source is not None else list(ability.shows)
		values, missing = {}, []
		self.tooMany = None
		for name, param in ability.params.items():
			if param.kind == psforms.FILES and not param.here:
				continue
			if param.here:
				# A fact of where the user is, as the program in front: plain code's, never a model's.
				fact = (here or {}).get(param.here)
				if not fact:
					raise AbilityError(f"{ability.name} needs to know {param.about or param.here}, and that could not be found out. Nothing was run.")
				try:
					values[name] = psforms.checked(param, fact, columns)
				except psforms.FormError as e:
					raise AbilityError(f"{e} Nothing was run.")
				continue
			try:
				if param.kind in psforms.PLACES:
					said_ = self._placeName(param, request, taken)
					if said_ is not None:
						taken.append(said_)
						values[name] = self._settle(ability, param, said_, request, used, columns)
						continue
				elif param.kind == psforms.FIELD:
					order = _SORTS.search(request or "")
					column = columnOf(order.group(1) if order else request, columns)
					if column:
						values[name] = column
						continue
				elif param.kind == psforms.PROGRAM:
					found = psforms.fromWords(param, request)
					if found is not None:
						values[name] = self._settle(ability, param, found, request, used, columns)
						continue
				else:
					found = psforms.fromWords(param, request)
					if found is not None:
						values[name] = psforms.checked(param, found, columns)
						continue
			except psforms.FormError:
				pass
			if param.default is not None:
				values[name] = psforms.checked(param, param.default, columns)
			elif param.needed:
				missing.append(name)
		if missing:
			self._askModel(ability, request, missing, values, taken, used, columns)
		# A list of files that plain code names one by one, from a folder and a kind of file it now knows.
		for name, param in ability.params.items():
			if param.kind == psforms.FILES and not param.here:
				folder = next((values[other] for other, kind in ability.params.items() if kind.kind == psforms.FOLDER and other in values), None)
				pattern = next((values[other] for other, kind in ability.params.items() if kind.kind == psforms.PATTERN and other in values), "*")
				if folder is None:
					raise AbilityError(f"{ability.name} needs a folder. Say which folder. Nothing was run.")
				notes = []
				paths = [path for path in pocket.walk(folder, pattern, None, notes, most=psforms.MAX_FILES + 1) if self.places.mine(path)]
				if len(paths) > psforms.MAX_FILES:
					# Too many to name one by one. That stops only a way that needs every file named: VisionClaw's own
					# tool walks the folder itself (Runner.do). Found on 2026-11-24 inside NVDA: "use grep to find the
					# lines that mention budget in my documents folder" ended here, before grep was asked about.
					self.tooMany = (folder, name)
					continue
				if not paths:
					raise AbilityError(f"There is no such file in {folder}. Nothing was run.")
				values[name] = paths
		return values

	def _askModel(self, ability, request, missing, values, taken, used, columns):
		if self.llm is None:
			raise AbilityError(self._missingText(ability, missing))
		groups = [[name] for name in missing] if self.small else [missing]
		for names in groups:
			user = f"The user asked: \"{request}\"\nFill in for \"{ability.name}\":\n" + "\n".join(
				f"- {name}: {ability.params[name].about}" for name in names)
			problem = ""
			for _attempt in range(2):
				answer = self._json(_FILL_SYSTEM, user + (f"\n{problem}" if problem else ""), formSchema(ability, names, columns), 160)
				problem = ""
				for name in names:
					param, value = ability.params[name], answer.get(name)
					try:
						if value is None or (isinstance(value, str) and not value.strip()):
							raise psforms.FormError(f"{param.about or name} is missing.")
						# What plain code can correct in what a model wrote, it corrects, and the model is not asked again.
						if param.kind == psforms.PATTERN:
							value = psforms.patternOf(value, request)
							if value is None:
								raise psforms.FormError(f"What was written for {name} is not a kind of file the user named.")
						elif param.kind in psforms.WORDS:
							value = psforms.trimmed(param, value)
						if param.kind in (psforms.STRING, psforms.NAME, psforms.CONTAINS, psforms.PROGRAM) + psforms.PLACES and not psforms.inWords(value, request):
							# No example of the wrong value goes back to the model: it would copy it.
							raise psforms.FormError(f"What was written for {name} is not in what the user asked. Copy the user's own words.")
						values[name] = self._settle(ability, param, value, request, used, columns)
					except psforms.FormError as e:
						problem = str(e)
				if not problem:
					break
			if problem:
				raise AbilityError(self._missingText(ability, [name for name in names if name not in values]))

	def _missingText(self, ability, names):
		what = "; ".join(ability.params[name].about or name for name in names)
		return f"To do this ({ability.name}), VisionClaw needs to know: {what}. Say it again with that in it. Nothing was run."

	def plan(self, request, here=None, explicit=False, sure=True, looking=False):
		"""The links of a request with their values filled in."""
		chain = self.chain(request, here, explicit, sure, looking)
		links, taken, used = [], [], []
		for ability in chain:
			values = self.fill(ability, request, chain[0] if ability is not chain[0] else None, taken, used, here)
			links.append(Link(ability, values, self.tooMany))
		debuglog.log("powershell", "Abilities for this: " + "; ".join(
			f"{link.ability.slug} {dict((name, value if not isinstance(value, list) else str(len(value)) + ' files') for name, value in link.values.items())}"
			for link in links))
		return links


# The abilities the planner's wishes are read with: VisionClaw's own until the add-on hands over the user's too.
_current = None


def current():
	global _current
	if _current is None:
		_current = Abilities()
	return _current


def use(abilities):
	"""The add-on hands over the abilities it has loaded, with the user's own among them."""
	global _current
	_current = abilities


_wished = {}


def wish(request, here=None):
	"""Which PowerShell job the user's words ask for, or None (Abilities.wish), with the abilities in use. The
	planner asks this many times for one request, so the last answers are kept."""
	abilities = current()
	key = (id(abilities), len(abilities.byName), str(request), None if here is None else tuple(sorted(here.items())))
	if key not in _wished:
		if len(_wished) > 400:
			_wished.clear()
		_wished[key] = abilities.wish(request, here)
	return _wished[key]


def pipelined(request):
	"""Whether the words send what is found on: to a file, to the clipboard, into an order or a count."""
	text = str(request or "")
	return bool(sinkOf(text) or _COUNTS.search(text) or _SORTS.search(text) or _ONLY.search(text))


def jobOf(request):
	found = wish(request)
	return found["job"] if found else None


# --- From a request to its answer ---

class Runner:
	"""Does what a request asks through an ability, from the words to the answer. Everything from outside is handed
	in: abilities: an Abilities. flow(): the one way a PowerShell script is run (claw/psflow.Flow). places(): a
	Places for now. llm(task): the models, or None. small(): whether the model that fills in forms is one of the
	very smallest. ask(question, choices): the user's choice. facts: a claw/psfacts.Facts, or None. here(): where
	the user is (claw/scope.py), or None. role: which model is asked. linux: on Linux, what does there what PowerShell
	does on Windows (onlinux/abilities.Doer)."""

	def __init__(self, abilities, flow, places, llm=None, small=None, ask=None, facts=None, here=None, role="vision",
			tools=None, getTool=None, linux=None):
		self.abilities, self.flow, self.places, self.llm = abilities, flow, places, llm
		self.small, self.ask, self.facts, self.here, self.role = small or (lambda: False), ask, facts, here or (lambda: None), role
		# tools: a claw/toolpacks.Tools, or None. getTool(task, tool, request, closest): asks the user whether to
		# download the pack that has a tool, and installs it after a yes; returns ("installed", "closest", "nothing"
		# or "failed", a sentence to say besides).
		self.tools, self.getTool, self.linux = tools, getTool, linux

	def planner(self, task, notes=None, llm=None):
		"""A Planner for this request, with the models, the places and the asking this runner was handed."""
		if llm is None:
			llm = self.llm(task) if self.llm is not None else None
		return Planner(self.abilities, self.places(), llm, self.role, bool(self.small()), self.ask, (notes if notes is not None else []).append)

	def run(self, task, request, lookOnly=False):
		"""(text for the user, plain facts, what changed, files made). Raises AbilityError with a plain sentence
		where it cannot be done; a no from the user and a refusal by the checker are answers, not errors."""
		request = str(request or "")
		notes = [NO_POWERSHELL] if host.LINUX and _BY_PS.search(request) else []
		planner = self.planner(task, notes)
		try:
			links = planner.plan(request, self.here(), bool(_BY_PS.search(request)), looking=lookOnly)
		except psforms.FormError as e:
			raise AbilityError(f"{e} Nothing was run.")
		text, data, changed, made, _outcome = self.do(task, links, request, lookOnly, notes, planner.modelCalls)
		return text, data, changed, made

	def do(self, task, links, request, lookOnly=False, notes=(), modelCalls=0, again=False):
		"""Do what the links of a request say, by the first way that can: a fact VisionClaw keeps, its own pocket
		tool, else PowerShell through the flow. Returns (text for the user, plain facts, what changed, files made,
		the flow's Outcome or None where no script was handed to it). Raises AbilityError."""
		request = str(request or "")
		notes = list(notes)
		source = links[0].ability
		data = {"ability": source.slug, "links": [link.ability.slug for link in links], "modelCalls": modelCalls}
		cancel = getattr(task, "cancel", None)
		if lookOnly and not all(link.ability.looks for link in links):
			return (
				f"{source.name} changes something, so it was not done as something that only looks. Ask for it again as "
				"something to do, and VisionClaw says what it would change and asks first. Nothing was run.", data, (), (), None)
		if source.facts:
			return self._fromFacts(source, links[0].values, cancel), dict(data, how="facts"), (), (), None
		# A tool the user named as the means (claw/psalike.py): used where it is here; where it is not, the user is
		# told what is closest and asked before anything is downloaded. Never a worse tool in silence.
		named = psalike.toolNamed(request) if self.tools is not None else None
		if named:
			found = self._byTool(task, named, links, request, data, notes)
			if found is not None:
				return found
		if not source.own:
			raise AbilityError(f"{source.name} is done with a tool that is not on this computer. Nothing was run.")
		if pocketCan(links, request):
			try:
				found = runPocket(links, cancel)
			except pocket.Stopped:
				return "Stopped. Nothing was changed.", dict(data, how="pocket"), (), (), None
			except (pocket.PocketError, OSError) as e:
				raise AbilityError(f"{e} Nothing was changed.")
			text = said(links, found.rows, found.text, found.notes + notes)
			return text, dict(data, how="pocket", rows=len(found.rows or ())), (), (), None
		if self.linux is not None:
			return self.linux.do(task, links, request, data, notes)
		if not source.powershell:
			raise AbilityError(
				f"{source.name} is done by VisionClaw's own tool, which only looks, and has no PowerShell beside it. Ask for it "
				"without the word PowerShell and without sending the result anywhere.")
		tooMany = next((link.tooMany for link in links if getattr(link, "tooMany", None)), None)
		if tooMany:
			instead = (
				"Ask without the word PowerShell, and VisionClaw's own tool does it; or name a smaller folder or a kind of file."
				if _BY_PS.search(request) and all(link.ability.pocket and not link.ability.sink for link in links)
				else "Name a smaller folder or a kind of file.")
			raise AbilityError(
				f"There are more than {psforms.MAX_FILES} such files in {tooMany[0]}, more than PowerShell is handed by name at "
				f"once. {instead} Nothing was run.")
		try:
			script = render(links)
		except psforms.FormError as e:
			raise AbilityError(f"{e} Nothing was run.")
		outcome = self.flow().attempt(task, script, request, lookOnly=lookOnly, **({"again": True} if again else {}))
		data.update(outcome.data, how="powershell", kind=outcome.kind, category=outcome.category)
		if not outcome.ran or outcome.done is None:
			return outcome.text, data, (), (), outcome
		done = outcome.done
		out = (done.out or "").strip("\r\n")
		rest = outcome.text
		for piece in ("It wrote:\n" + out, "It wrote nothing.", "The script ran and reported no error."):
			rest = rest.replace(piece, "", 1)
		rest = "\n".join(line.strip() for line in rest.splitlines() if line.strip())
		sink = next((link.ability for link in links if link.ability.sink), None)
		if sink is not None:
			body = "" if not done.worked else (
				"What was found was written there as a table of text: the columns' names in the first line, then one line for each thing."
				if sink.risk == R.FILES_NEW else "What was found is on the clipboard now, as a table of text.")
		elif not out.strip() and not all(link.ability.looks for link in links):
			# Something that changes and writes nothing: its own sentence about what was set, where it has one, and
			# only where no error was reported. What changed is read back and said by the flow.
			body = "\n".join(part for part in [formatted(source.none, {}, links[0].values) if done.worked and source.none else ""] + list(notes) if part)
		elif done.worked or out.strip():
			rows = rowsOf(out) if (source.shows or any(link.ability.shows for link in links)) else None
			body = said(links, rows, out if rows is None else "", notes)
			data["rows"] = len(rows or ())
		else:
			body = ""
		return "\n".join(part for part in (body, rest) if part), data, outcome.changed, outcome.made, outcome

	def _byTool(self, task, named, links, request, data, notes):
		"""A request that names a tool as the means. Returns what do() returns where the tool did it or the user
		chose that nothing be done; None where the ability's other way goes on, with a note that says so."""
		source = links[0].ability
		tools = self.tools
		does = len(links) == 1 and source.native and named in source.needs
		found = tools.resolve(named)
		if found is None:
			entry = toolpacks.packOf(named)
			inPack = entry is not None and named in entry["tools"]
			other = source.own
			if inPack and does and self.getTool is not None and not tools.declined(entry):
				answer, told = self.getTool(task, named, request, other)
				if answer == "nothing":
					return "You chose to do nothing, so nothing was downloaded and nothing was run.", dict(data, how="none"), (), (), None
				if told:
					notes.append(told)
				if answer == "installed":
					tools.forget()
					found = tools.resolve(named)
				elif answer == "failed" and not other:
					return " ".join(notes) + " Nothing was run.", dict(data, how="none"), (), (), None
			if found is None:
				if not other:
					raise AbilityError(psalike.said(tools.suggestion(named, self.facts)) + " Nothing was run.")
				instead = "VisionClaw's own tool" if pocketCan(links, request) else "VisionClaw itself" if host.LINUX else "PowerShell"
				notes.append(f"{named} is not on this computer, so {instead} did this instead."
					+ (f" To get {named}, say: download {named}." if inPack else ""))
				return None
		if not does:
			if source.own:
				notes.append(f"{named} was not used for this: VisionClaw has no way of its own to run it for this job.")
				return None
			raise AbilityError(f"VisionClaw has no way to run {named} for this. Nothing was run.")
		tooMany = getattr(links[0], "tooMany", None)
		if tooMany and "{" + tooMany[1] + "}" in source.native:
			# The tool would be handed every file by name, and there are too many: VisionClaw's own tool walks the folder.
			where = f"There are more than {psforms.MAX_FILES} such files in {tooMany[0]}, more than {named} is handed by name at once"
			if pocketCan(links, request):
				notes.append(f"{where}, so VisionClaw's own tool did this instead.")
				return None
			raise AbilityError(f"{where}. Name a smaller folder or a kind of file. Nothing was run.")
		try:
			tool, args, options, places = nativeArgs(source, links[0].values)
		except psforms.FormError as e:
			raise AbilityError(f"{e} Nothing was run.")
		if tool != named:
			notes.append(f"{tool} was used, which is the tool for this.")
			found = tools.resolve(tool)
			if found is None:
				return None
		if found.how == "pack" and not tools.mayUse(tool, options):
			notes.append(f"The {tool} on this computer does not take the options VisionClaw would give it, so it was not used.")
			return None if source.own else ("", dict(data, how="none"), (), (), None)
		entry = toolpacks.packOf(tool)
		what = (
			f"It runs {tool}, " + (f"one of the tools of {entry['name']}" if found.how == "pack" and entry else "a program on this computer")
			+ f", at {found.path}. " + (f"{tool} {toolpacks.COMMANDS[tool][1]}. " if tool in toolpacks.COMMANDS else "")
			+ (f"It is given {len(places)} files to read. " if len(places) > 1 else (f"It is given {places[0]} to read. " if places else ""))
			+ "It only looks: it is given no option that writes, and nothing is changed.")
		# A program that did not come from VisionClaw, from Windows or from a pack is asked about every time, by its place.
		foreign = found.how == "path"
		if foreign:
			what += (" This program is not a part of the system: someone put it on this computer." if host.LINUX
				else " This program did not come from VisionClaw or from Windows: someone put it on this computer.")
		outcome = self.flow().attemptTool(task, found.path, args, request, what, tool=tool, always=foreign,
			quiet=toolpacks.NATIVE.get(tool, {}).get("quiet", ()))
		data.update(outcome.data, how="native", kind=outcome.kind, category=outcome.category, tool=tool)
		if not outcome.ran or outcome.done is None:
			return outcome.text, data, (), (), outcome
		if found.how == "pack":
			tools.used(tool)
		done = outcome.done
		if outcome.category or getattr(done, "ended", ""):
			return outcome.text, data, (), (), outcome
		body = saidNative(source, tool, done, places, links[0].values)
		return "\n".join(part for part in [body] + [note for note in notes if note] if part), data, (), (), outcome

	def _fromFacts(self, ability, values, cancel):
		kind = ability.facts
		if kind in ("alike", "about") or (kind == "here" and self.tools is not None):
			# About a tool: whether it is here, what is closest, what it is for (claw/toolpacks.py, claw/psalike.py).
			name = values.get("tool") or values.get("name") or ""
			if self.tools is None:
				raise AbilityError("The part of VisionClaw that knows about tools is not ready. Nothing was run.")
			if kind == "here":
				return self.tools.hereText(name, self.facts, cancel)
			if self.facts is not None:
				try:
					self.facts.ensure(cancel)
				except Exception as e:
					debuglog.error("abilities", "PowerShell's own facts could not be asked", e)
			if kind == "about":
				return self.tools.aboutText(name, self.facts)
			return psalike.said(self.tools.suggestion(name, self.facts))
		if self.facts is None:
			raise AbilityError("The part of VisionClaw that asks PowerShell about itself is not ready. Nothing was run.")
		from . import psfacts
		try:
			kind = ability.facts
			if kind == "version":
				return self.facts.versionText(cancel)
			if kind == "policy":
				return self.facts.policyText(cancel)
			if kind == "command":
				return self.facts.commandText(values.get("command", ""), cancel)
			if kind == "commands":
				return self.facts.commandsText(values.get("word", ""), cancel)
			if kind == "here":
				return self.facts.hereText(values.get("name", ""), cancel)
			if kind == "alias":
				return self.facts.aliasText(values.get("name", ""), cancel)
		except psfacts.FactsError as e:
			raise AbilityError(f"{e} Nothing was changed.")
		raise AbilityError(f"{ability.name} names a fact VisionClaw does not keep.")
