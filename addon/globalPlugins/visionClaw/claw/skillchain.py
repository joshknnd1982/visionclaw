# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - skill chains: up to ten small links that work together on one request (docs/skillschain.md, Part 06;
# Phase 7 of the plan). The owner asked on 2026-11-20 for "intelligent skills chaining which includes a special helper
# to parse up to 10 combined skills which can work with each other and interact across skill sets in many different
# ways, breaking them down into small bitesize chunks combined with memory and scratchpad of visionclaw, and the above
# powershell tool usage, where multiple skills and even multiple local models work to accomplish the user's needed
# task."
#
# A link is one small job: one recipe (claw/planner.py), one PowerShell ability reached through its job, or one tool
# that only looks; the one or two skills that guide it; the model role that works on it; the slots it reads and
# writes (task.Slots); where the user is when it runs; its guards, its check and its other way. A chain is compiled
# INTO THE STEPS THE ORCHESTRATOR ALREADY RUNS: each step of a link carries the link (step.link), and a step without
# one runs exactly as before.
#
# Where chains come from:
#   1. a chain file: a folder with a CHAIN.md, VisionClaw's own (the folder chains next to this file) or the user's
#      (data/chains), started by its words or by its name ("run the chain ...");
#   2. compiled from a request of several things (fromSteps): the plan is made as always, and is worked as a chain
#      only where that helps (worth): three things or more, a thing that leans on the one before it, a guard or a
#      check that applies, or a PowerShell link beside another;
#   3. made by the user in words ("make a chain that ...", fromWords), kept as a CHAIN.md of their own.
#
# Everything here is plain code. A model is asked for one thing only, and by whoever runs the chain: the value of a
# slot that plain code cannot read from a result, which plain code then checks against that result (checkedSlot).
# A skill stays text: its guards and checks are names of rules that plain code has (skills.GUARD_NAMES, skills.CHECKS),
# a guard can only forbid, a check can only judge, and every tool still asks before it changes anything.
# No NVDA dependencies.

import json
import os
import re
import shutil
import threading

from . import debuglog, errors, host, policy, reading, scope as scopeModule, scrub
from . import skills as skillsModule
from . import task as taskModule
from .llm import uncut
from .memory import wordList

FILE = "CHAIN.md"
BUILT_IN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chains")
STATE = "chains.json"
OURS, YOURS, COMPILED = "built-in", "yours", "compiled"
# A chain VisionClaw kept by itself, from a request of several things that went well more than once (claw/curator.py;
# docs/skillschain.md, Part 06 section 8 and Part 11): a layer of its own, in the folder "learned" inside the user's
# chains folder, below the user's own chains and VisionClaw's own. A learned chain is not started by starting words:
# only where the request is, word for word, one of the requests it was learned from (Chains.learnedFor).
LEARNED = skillsModule.LEARNED
LEARNED_FOLDER = skillsModule.LEARNED_FOLDER

# --- The limits, each said in plain words where it is reached (docs/skillschain.md, Part 06, section 11) ---

# The most links in one chain, and the most skills that take part in one.
MAX_LINKS = policy.MAX_LINKS
MAX_CANDIDATES = 10
# The most times one link is repeated for the things of a list.
MAX_FAN = 8
# What a slot holds at most (task.Slots).
SLOT_CHARS = taskModule.SLOT_CHARS
# The most rounds PowerShell goes through in one request, whatever its links (claw/psloop.py keeps to it).
MAX_CHAIN_ROUNDS = 24
# How long a chain may work, not counting the time it waits for the user's answers.
CHAIN_SECONDS = 15 * 60
# How much of the skills' sentences one link's steps are given: a link's own small share, never all ten skills.
LINK_GUIDE = skillsModule.GUIDE_CHARS
# One skill that speaks most about a link, and at most one that helps.
LINK_SKILLS = 2
# How many chains of the user's own are kept.
MAX_CHAINS = 100
# A request of this many things is worked as a chain; from this many links on the user is asked before it starts.
CHAIN_FROM = 3
ASK_FROM = 4
# How many telling words a starting phrase needs to start a chain where they stand in any order (hit).
ANY_ORDER = 3
# How often "Change it" may be chosen for one chain before it simply starts or stops.
MAX_CHANGES = 5
# What the user may choose about the question before a chain: long chains only (the default), every chain that
# changes something or has more than three steps, or never.
ASK_LONG, ASK_ALWAYS, ASK_NEVER = "long", "always", "never"
# The roles: the model that chooses, fills in forms and words answers; the model that writes code and gives hints;
# the model for hard cases; and plain code alone.
LEAD, OTHER, HARD, NONE = "lead", "other", "hard", "none"
ROLES = (LEAD, OTHER, HARD, NONE)
# A link that runs one tool that only looks, without a recipe: its job is written "tool:" and the tool's name.
TOOL = "tool:"
# The start of the question before a chain, so that whoever counts questions can tell it from a doubt.
OVERVIEW = "VisionClaw will do this in"
GO, CHANGE, NO = "Go ahead", "Change it", "No, do nothing"

_FENCE = re.compile(r"^\s*---\s*$")
_KEY = re.compile(r"^([A-Za-z][\w -]*?)\s*:\s*(.*)$")
_ID = re.compile(r"^[a-z][a-z0-9_-]{0,29}$")
_SLOT = re.compile(r"\{([A-Za-z][A-Za-z0-9_]{0,39})\}")
_ITEM = "{item}"
# Jobs whose tools write code or check it: the model that writes code works on them.
_CODE_JOBS = frozenset(("write_addon", "fix_addon", "fix_self", "ps_write", "own_errors", "save_addon"))
# Jobs that are done only where the user's own words ask for exactly that (claw/diagnose.py): a chain with one of
# them starts only where they do.
_OWN_BUGS = frozenset(("own_errors", "fix_self", "own_fixes"))
# The PowerShell jobs a link may be (claw/psabilities.py).
_PS_JOBS = frozenset(("ps_look", "run_powershell", "ps_write", "ps_script"))
# A part that speaks of what came before it: it reads what the link before it found.
_LEANS = re.compile(r"\b(it|its|they|them|their|that one|this one|there|those|these|that bit|that part)\b|\(this follows:", re.IGNORECASE)
_IT = re.compile(r"\b(it|them|that one|this one)\b", re.IGNORECASE)
# "It" that points at nothing: "what time it is", "it's raining". Such a part leans on nothing.
_NO_THING = re.compile(
	r"\bwhat (?:time|day|date|year|month|weekday) (?:it )?(?:is|was)\b|\bwhat(?:'s| is) the (?:time|date|day)\b"
	r"|\bhow (?:late|early) it is\b|\bit(?:'s| is| was) (?:raining|snowing|late|early|dark|time)\b|\bis it (?:raining|late|early)\b"
	r"|\(this follows:[^)]*\)", re.IGNORECASE)


def leans(part):
	"""Whether a thing's words point back at what the thing before it found ("how big it is", "read that part")."""
	return bool(_LEANS.search(_NO_THING.sub(" ", str(part or ""))))


def plainTitle(part):
	"""A part of the request as a step's title: without what was added to it for a model, and without its full stop."""
	words = re.sub(r"\s*\(this follows:[^)]*\)", "", " ".join(str(part or "").split())).rstrip(".!")
	return (words[:1].lower() + words[1:]) if words else ""


class ChainError(Exception):
	"""A chain that cannot be read, saved or run. The message says why, in plain words."""


# --- Links and chains ---

class Link:
	"""One small job of a chain. id: its short name. title: what it does, in words. recipe: the recipe it runs, or
	TOOL and a tool's name; ability: the PowerShell ability it was written for, where it names one. words: the words
	its tools are given in a chain file, with {slot} where a slot's value goes; "" for the request's own words.
	part: the words it is really given, once known. skills: the skills that guide it. role: who works on it.
	reads: the slots it needs; writes: (name, kind) of the slots it fills. where: where the user is when it runs,
	or None. guards: the names of the rules checked before it. verify: (kind, argument) of its check, or None.
	fallback: the recipe tried where it fails or finds nothing. condition: (slot, wanted) where it runs only if that
	slot holds something (True) or nothing (False). asks: a question put to the user before it. each: the slot
	whose things it is repeated for. needs: the ids of links that must really have been done before it."""

	def __init__(self, id, title="", recipe="", part=""):
		self.id, self.title, self.recipe, self.part = id, title, recipe, part
		self.ability, self.words = "", ""
		self.skills, self.skillNames = (), ()
		self.role = ""
		self.reads, self.writes = (), ()
		self.where = None
		self.guards, self.verify, self.fallback = (), None, ""
		self.condition, self.asks, self.each, self.needs = None, "", "", ()
		# Why it is where it is, in one sentence, for the user who asks.
		self.reason = ""
		# What its tools are, once they are known: whether any changes something, and whether all only look.
		self.changes, self.looks = False, False
		# While it runs: its steps, its number among the links, whether it began, how it ended.
		self.steps, self.number, self.begun, self.ended = [], 0, False, ""
		self.said = False
		self.fromFallback = False
		# quiet: its result is only handed on, not told. narrow: it is a link of a chain file, which is given what
		# its own steps found and the slots it names, nothing else. rules: its guards, as (rule, skill).
		self.quiet, self.narrow, self.rules = False, False, []
		# recipes: the recipes it may be, where its file names several; says: a sentence plain code adds to the
		# answer when the link was done.
		self.recipes, self.says = (), ""
		# soft: the slots it writes that only plain code fills, and that nothing waits for.
		self.soft = ()

	def job(self):
		"""What it runs, as one name: the recipe, or tool: and the tool."""
		return self.recipe or "other"

	def toolName(self):
		return self.recipe[len(TOOL):] if self.recipe.startswith(TOOL) else ""

	def copy(self):
		new = Link(self.id, self.title, self.recipe, self.part)
		for name in ("ability", "words", "skills", "skillNames", "role", "reads", "writes", "where", "guards", "verify",
				"fallback", "condition", "asks", "each", "needs", "reason", "changes", "looks", "quiet", "narrow", "recipes", "says"):
			setattr(new, name, getattr(self, name))
		return new

	def __repr__(self):
		return f"Link({self.id}: {self.job()})"


class Chain:
	"""A chain: its links in order, and what a chain file says besides. source: OURS, YOURS or COMPILED."""

	def __init__(self, name="", links=(), slug="", source=COMPILED, path=""):
		self.name = " ".join(str(name or "").split())[:skillsModule.NAME_CHARS]
		self.description = ""
		self.when = ()
		self.links = list(links)
		self.slug = slug or (skillsModule.slugOf(self.name) if self.name else "")
		self.source, self.path = source, path
		self.scope = scopeModule.Scope()
		self.scopeError = ""
		# Skills, or names of rules, that guard every link; the check that applies to every link that names none.
		self.guards, self.verify = (), None
		self.needs, self.risk, self.lands, self.log = (), "", "", ()
		# Plain sentences on how the answer should sound, for the model that words it.
		self.instructions = ""
		self.on = True
		self.replaces = False
		# What could not be read in its file, as plain sentences.
		self.faults = []
		# What was left out and why, and why each link is where it is: said to the user who asks.
		self.notes = []
		# While it runs: the request it runs for, when it began, and how long it waited for the user.
		self.request, self.started, self.waited = "", 0.0, 0.0
		self.program = ""
		# The request without the words that started the chain, and the steps of its links, once it is made ready.
		self.base, self.steps = "", []
		# inputs: what plain code reads from the request itself before the first link (INPUTS): a folder, a file, a
		# tool; a chain is started by its words only where all of them are there. drop: words that are cut from the
		# request, with the words that started the chain, before a link is given the rest.
		self.inputs, self.drop = (), ()
		self.given = {}
		# A chain's sentences are about its answer as a whole, whatever its jobs (skills.guide asks for this).
		self.uses = ()
		# For a chain VisionClaw kept by itself (LEARNED): the user's own requests it came from, each whole; what it
		# was learned from, in a few words; and the day it was written.
		self.said, self.evidence, self.made = (), "", ""

	def jobs(self):
		return [link.job() for link in self.links]

	def get(self, id):
		return next((link for link in self.links if link.id == id), None)

	def writer(self, slot):
		"""The link that writes a slot, or None."""
		return next((link for link in self.links if any(name == slot for name, _kind in link.writes)), None)

	def dependents(self, link):
		"""Every link that cannot be done without this one: those that read a slot it writes or name it in needs,
		and those that depend on these."""
		found, names = [], {name for name, _kind in link.writes}
		ids = {link.id}
		for other in self.links[self.links.index(link) + 1:] if link in self.links else ():
			if set(other.reads) & names or set(other.needs) & ids or (other.each and other.each in names) \
					or (other.condition and other.condition[0] in names and other.condition[1]):
				found.append(other)
				ids.add(other.id)
				names |= {name for name, _kind in other.writes}
		return found

	def changesSomething(self):
		return any(link.changes for link in self.links)

	def copy(self):
		new = Chain(self.name, [link.copy() for link in self.links], self.slug, self.source, self.path)
		for name in ("description", "when", "scope", "scopeError", "guards", "verify", "needs", "risk", "lands", "log",
				"instructions", "on", "replaces", "inputs", "drop", "said", "evidence", "made"):
			setattr(new, name, getattr(self, name))
		return new

	def __repr__(self):
		return f"Chain({self.slug or 'compiled'}, {len(self.links)} links)"


# --- CHAIN.md ---

def _head(lines):
	"""The lines between the dashes, as a dictionary; a key with nothing after it takes the listed lines below it."""
	head, key = {}, None
	for line in lines:
		if not line.strip() or line.lstrip().startswith("#"):
			continue
		if key and line.strip()[:1] in "-*" and (line[:1] in " \t-*"):
			items = head.get(key)
			head[key] = (items if isinstance(items, list) else []) + [re.sub(r"^\s*[-*]\s+", "", line).strip()]
			continue
		found = _KEY.match(line.strip())
		if not found:
			continue
		key = found.group(1).strip().lower()
		key = skillsModule._ALIASES.get(key, key) if key not in ("needs",) else "needs tools"
		value = found.group(2).strip().strip("\"'")
		head[key] = [] if key == "links" and not value else value
	return head


def _list(value):
	if isinstance(value, (list, tuple)):
		value = ",".join(str(item) for item in value)
	return tuple(dict.fromkeys(part.strip() for part in str(value or "").split(",") if part.strip()))


def _slotNames(value):
	"""(name, kind) for "files:names, count:number, text"; a name without a kind is a text."""
	found = []
	for part in _list(value):
		name, _colon, kind = part.partition(":")
		found.append((name.strip(), (kind.strip().lower() or taskModule.TEXT)))
	return tuple(found)


def _verify(text):
	"""(kind, argument) of a check: "found", "numbers", "changed", "differs old", "same old", "window open"."""
	words = str(text or "").split()
	if not words:
		return None
	return (words[0].lower(), " ".join(words[1:]))


def parseLink(line):
	"""A Link from one line of a chain file: "id: recipe check_access; skills stubborn-program; writes findings".
	Raises ChainError where the line cannot be read."""
	name, colon, rest = str(line or "").partition(":")
	name = name.strip().lower()
	if not colon or not _ID.match(name):
		raise ChainError(f"A link must begin with a short name and a colon, as in \"find: recipe files\"; this does not: {line}")
	link = Link(name)
	for clause in rest.split(";"):
		clause = clause.strip()
		if not clause:
			continue
		key, _space, value = clause.partition(" ")
		key, value = key.lower(), value.strip()
		if key == "recipe":
			# "recipe open_thing or window": the one of them the link's words point to is run (settleRecipe).
			names = [part.strip() for part in value.lower().split(" or ") if part.strip()]
			link.recipe, link.recipes = (names[0] if names else ""), tuple(names)
		elif key == "says":
			link.says = value
		elif key == "ability":
			link.ability = value.lower()
		elif key == "tool":
			link.recipe = TOOL + value.lower()
		elif key in ("words", "say"):
			link.words = value
		elif key == "title":
			link.title = value
		elif key in ("skills", "skill"):
			link.skillNames = tuple(skillsModule.slugOf(item) for item in _list(value))
		elif key == "role":
			link.role = value.lower()
		elif key == "reads":
			link.reads = _list(value)
		elif key == "writes":
			link.writes = _slotNames(value)
		elif key == "if":
			words = value.split()
			link.condition = (words[-1], not (len(words) > 1 and words[0].lower() == "not")) if words else None
		elif key == "fallback":
			link.fallback = value.lower().replace("recipe ", "").strip()
		elif key == "asks":
			link.asks = value
		elif key == "each":
			link.each = value
		elif key == "verify":
			link.verify = _verify(value)
		elif key == "guards":
			link.guards = _list(value.lower())
		elif key == "needs":
			link.needs = tuple(item.lower() for item in _list(value))
		elif key == "quiet":
			link.quiet = True
		else:
			raise ChainError(f"The link {name} says \"{clause}\", which VisionClaw does not know in a link.")
	return link


def parse(text, slug="", source=YOURS, path=""):
	"""A Chain from the text of a CHAIN.md. Raises ChainError where it cannot be read at all; what is wrong with
	single lines is kept in chain.faults, so that the user is told and the chain is not used."""
	lines = str(text or "").replace("\r\n", "\n").replace("\r", "\n").lstrip("﻿").split("\n")
	if not lines or not _FENCE.match(lines[0]):
		raise ChainError("A chain file starts with a line of three dashes, then its lines, then three dashes again.")
	end = next((i for i in range(1, len(lines)) if _FENCE.match(lines[i])), None)
	if end is None:
		raise ChainError("The lines at the top of the chain start with three dashes but never end with them.")
	head = _head(lines[1:end])
	if not head.get("name"):
		raise ChainError("The chain has no name.")
	chain = Chain(head.get("name"), (), slug, source, path)
	chain.description = " ".join(str(head.get("description") or "").split())[:skillsModule.DESCRIPTION_CHARS]
	chain.when = skillsModule._phrases(head.get("when", ""))
	try:
		chain.scope = scopeModule.checked(head)
	except scopeModule.ScopeError as e:
		chain.scopeError = str(e)
	for line in head.get("links") if isinstance(head.get("links"), list) else ():
		try:
			chain.links.append(parseLink(line))
		except ChainError as e:
			chain.faults.append(str(e))
	chain.guards = tuple(item.lower() for item in _list(head.get("guards")))
	chain.verify = _verify(head.get("verify"))
	chain.inputs = tuple(item.lower() for item in _list(head.get("inputs")))
	chain.drop = skillsModule._phrases(head.get("drop", ""))
	chain.needs = tuple(item.lower() for item in _list(head.get("needs tools")))
	chain.risk = " ".join(str(head.get("risk") or "").split()).lower()
	chain.lands = " ".join(str(head.get("lands") or "").split()).lower()
	chain.log = skillsModule.logKinds(head.get("log", ""))
	chain.instructions = "\n".join(lines[end + 1:]).strip()[:skillsModule.INSTRUCTION_CHARS]
	chain.said = skillsModule.saidOf(head.get("said", ""))
	chain.evidence = " ".join(str(head.get("evidence") or "").split())
	chain.made = " ".join(str(head.get("made") or "").split())
	return chain


def linkText(link):
	"""One link as a line of a chain file."""
	parts = []
	if link.ability:
		parts.append(f"ability {link.ability}")
	if link.recipe.startswith(TOOL):
		parts.append(f"tool {link.toolName()}")
	elif link.recipe:
		parts.insert(0, "recipe " + " or ".join(link.recipes or (link.recipe,)))
	if link.title:
		parts.append(f"title {link.title}")
	if link.words:
		parts.append(f"words {link.words}")
	if link.skillNames:
		parts.append("skills " + ", ".join(link.skillNames))
	if link.role:
		parts.append(f"role {link.role}")
	if link.reads:
		parts.append("reads " + ", ".join(link.reads))
	if link.writes:
		parts.append("writes " + ", ".join(name if kind == taskModule.TEXT else f"{name}:{kind}" for name, kind in link.writes))
	if link.condition:
		parts.append("if " + ("" if link.condition[1] else "not ") + link.condition[0])
	if link.each:
		parts.append(f"each {link.each}")
	if link.asks:
		parts.append(f"asks {link.asks}")
	if link.needs:
		parts.append("needs " + ", ".join(link.needs))
	if link.verify:
		parts.append(("verify " + " ".join(link.verify)).strip())
	if link.fallback:
		parts.append(f"fallback {link.fallback}")
	if link.guards:
		parts.append("guards " + ", ".join(link.guards))
	if link.quiet:
		parts.append("quiet")
	if link.says:
		parts.append(f"says {link.says}")
	return f"- {link.id}: " + "; ".join(parts)


def toText(chain):
	"""The CHAIN.md of a chain."""
	lines = ["---", f"name: {chain.name}"]
	if chain.description:
		lines.append(f"description: {chain.description}")
	lines.append(f"when: {', '.join(chain.when)}")
	lines += chain.scope.head()
	if chain.needs:
		lines.append(f"needs tools: {', '.join(chain.needs)}")
	if chain.risk:
		lines.append(f"risk: {chain.risk}")
	if chain.lands:
		lines.append(f"lands: {chain.lands}")
	if chain.log:
		lines.append(f"log: {', '.join(chain.log)}")
	if chain.guards:
		lines.append(f"guards: {', '.join(chain.guards)}")
	if chain.verify:
		lines.append(("verify: " + " ".join(chain.verify)).strip())
	if chain.inputs:
		lines.append(f"inputs: {', '.join(chain.inputs)}")
	if chain.drop:
		lines.append(f"drop: {', '.join(chain.drop)}")
	if chain.source == LEARNED or chain.said:
		lines.append("learned: yes")
		if chain.said:
			lines.append("said: " + " | ".join(chain.said))
		if chain.evidence:
			lines.append(f"evidence: {chain.evidence}")
		if chain.made:
			lines.append(f"made: {chain.made}")
	lines.append("links:")
	lines += [linkText(link) for link in chain.links]
	lines += ["---", "", chain.instructions.strip(), ""]
	return "\n".join(lines)


# --- The rules a skill or a chain may name: guards and checks (names in claw/skills.py) ---

VERIFY_KINDS = skillsModule.CHECKS + ("differs", "same", "window")
_DELETES = re.compile(r"\b(delete|deletes|deleting|erase|erases|wipe|wipes|remove|removes|empty|empties|recycle|uninstall|forget)\b", re.IGNORECASE)
_DELETING_JOBS = frozenset(("empty_bin", "disk_clean", "forget_notes", "forget_memory", "remove_guides", "remove_training", "remove_tool",
	"remove_voice", "remove_made", "ps_forget", "remove_program_settings"))
_DOWNLOAD_JOBS = frozenset(("get_tool", "update_guides", "update_training", "learn_app", "get_voice", "update_visionclaw"))
_BUYS = re.compile(
	r"\b(buy|buys|purchase|purchases|order now|place (?:the|my|an) order|pay|pays|checkout|check out|book now|subscribe|donate)\b",
	re.IGNORECASE)


def _secretIn(text):
	"""Whether a text holds what looks like a secret, or asks for one to be typed."""
	try:
		from . import shopping
		if shopping.isSecret(text):
			return True
	except Exception:
		pass
	try:
		return bool(scrub.scrub(str(text or ""))[1])
	except Exception:
		return False


def _slotText(link, slots):
	return " ".join(slots.slot(name).text() for name in link.reads if slots is not None and slots.has(name))


def _onlyLooks(link, slots, now):
	return "it would change something, and here nothing is to be changed" if link.changes else ""


def _noSecrets(link, slots, now):
	return ("it would type or pass on what looks like a password, a card number or another secret"
		if _secretIn(f"{link.part} {_slotText(link, slots)}") else "")


def _noBuying(link, slots, now):
	return "it would buy, book or pay for something" if _BUYS.search(link.part or "") else ""


def _noDeleting(link, slots, now):
	return ("it would delete or remove something"
		if link.recipe in _DELETING_JOBS or (link.changes and _DELETES.search(link.part or "")) else "")


def _noPower(link, slots, now):
	return "it would lock, restart or shut down the computer" if link.recipe == "power" else ""


def _noDownloads(link, slots, now):
	return "it would download something" if link.recipe in _DOWNLOAD_JOBS else ""


def _stayInProgram(link, slots, now):
	start, here = (now or {}).get("started", ""), (now or {}).get("program", "")
	return (f"the program in front is now {here}, and this was to stay in {start}"
		if start and here and start.lower() != here.lower() else "")


# name: the rule; each gives "" where a link may run, else why not, as the end of a sentence.
GUARDS = {
	"only looks": _onlyLooks, "no secrets": _noSecrets, "no buying": _noBuying, "no deleting": _noDeleting,
	"no power": _noPower, "no downloads": _noDownloads, "stay in program": _stayInProgram,
	# This one forbids nothing: while the link runs, every change is asked about, whatever the settings say.
	"ask every change": lambda link, slots, now: "",
}
assert set(GUARDS) == set(skillsModule.GUARD_NAMES)


def guardNames(names, skills=None):
	"""The rules that a list of names stands for: a rule's own name, or a skill, by its folder name, that has a
	guards: line. Returns [(rule, the skill it is from or "")]."""
	found = []
	for name in names or ():
		name = " ".join(str(name).lower().split())
		if name in GUARDS:
			found.append((name, ""))
			continue
		skill = skills.get(skillsModule.slugOf(name)) if skills is not None else None
		for rule in (getattr(skill, "guards", ()) if skill is not None else ()):
			if rule in GUARDS:
				found.append((rule, skill.name))
	return list(dict.fromkeys(found))


def violation(link, rules, slots=None, now=None):
	"""Why a link must not run, as a sentence for the user, or "": the first rule of [(rule, skill)] it breaks."""
	for rule, skill in rules or ():
		why = GUARDS[rule](link, slots, now)
		if why:
			by = f"The skill {skill} forbids it" if skill else "A rule of this chain forbids it"
			return f"This was not done: {uncut(link.title or link.part)}. {by}: {why}."
	return ""


def asksEveryChange(rules):
	return any(rule == "ask every change" for rule, _skill in rules or ())


# A number as it stands in a sentence: "60" in "Now: 60." and "8.9" in "8.9 MB", but no part of a longer number or name.
_NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?!\w)(?!\.\d)")


def verdict(link, result, slots=None, data=None, changed=()):
	"""Whether a link that ran did what it was for, by its check: (True, "") or (False, why, as a sentence).
	Plain code judges; no model is asked whether a link is done."""
	if not link.verify:
		return True, ""
	kind, argument = link.verify
	text = str(result or "")
	if errors.isNo(text):
		return True, ""  # a no is an answer, not a failure of the link
	if kind == "found":
		if foundNothing(text):
			return False, f"It found nothing: {uncut(text)}"
		return True, ""
	if kind == "numbers":
		wanted = set(_NUMBER.findall(link.part or ""))
		missing = sorted(number for number in wanted if number not in set(_NUMBER.findall(text)))
		if missing:
			return False, (f"What was read back does not show {', '.join(missing)}, which you asked for. It says: {uncut(text)}")
		return True, ""
	if kind == "changed":
		from . import planning
		if not changed and text.startswith(planning._NOTHING_DONE):
			return False, f"Nothing was changed: {uncut(text)}"
		return True, ""
	if kind in ("differs", "same"):
		if slots is None or not slots.has(argument):
			return False, f"There is nothing to compare it with: what was read before ({argument}) is missing."
		before = " ".join(slots.slot(argument).text().split())
		now = " ".join(text.split())
		# A slot may hold the part that matters of something longer: then that part is looked for in the new text.
		alike = before == now or (slots.slot(argument).part and before in now)
		if kind == "differs" and alike:
			return False, f"What was read back is the same as before, so it did not change. It says: {uncut(text)}"
		if kind == "same" and not alike:
			return False, f"What was read back is not what was there before. It says: {uncut(text)}"
		return True, ""
	if kind == "window":
		from . import computer
		what = windowOf(link.part)
		listed = (data or {}).get("windows", text)
		isOpen = bool(what) and bool(computer.listed(what, listed))
		wanted = argument.strip().lower() != "closed" if argument.strip() else not _CLOSES.search(link.part or "")
		if what and isOpen != wanted:
			return False, (f"A window of {what} is not open." if wanted else f"A window of {what} is still open.")
		return True, ""
	return True, ""


_NOTHING = re.compile(
	r"^\W*(?:no|nothing|none|not one|there (?:is|are|was|were) (?:no|nothing|none)|0 (?=[a-z])|nobody|never)\b"
	r"|\b(?:has|have|holds|found|shows|lists) (?:no|nothing|none)\b|\b(?:is|was) empty\b"
	r"|\b(?:could not be found|was not found|were not found|is not there|are not there)\b", re.IGNORECASE)
# How much of a result's beginning is looked at for whether it found nothing: its first line, up to this many characters.
_NOTHING_CHARS = 200


def foundNothing(result):
	"""Whether a link that was to find something says at its beginning that it found nothing. For a link whose chain
	says it must find something (verify found); "No, there is no error message" is then nothing found."""
	from . import lookup, planning
	text = str(result or "").strip()
	first = (text.splitlines() or [""])[0][:_NOTHING_CHARS]
	return not text or bool(planning.unanswered(text) or lookup.isNothing(text) or _NOTHING.search(first))


_OPENED = re.compile(
	r"\b(?:open|start|launch|run|close|quit|exit|shut)\s+(?:up\s+|down\s+)?(?:the\s+|my\s+)?(?:program\s+|app\s+|window\s+)?"
	r"([\w .+#-]{1,40}?)(?=\s+(?:and|then|for|so|please|window|program|app)\b|[,.;!?]|$)", re.IGNORECASE)


_CLOSES = re.compile(r"\b(close|closes|quit|quits|exit|exits|shut)\b", re.IGNORECASE)


def windowOf(part):
	"""The program or window a link's words open or close, by its name, or ""."""
	hit = _OPENED.search(str(part or ""))
	return " ".join(hit.group(1).split()) if hit else ""


# --- Slots: what a link's result gives on, read by plain code ---

_FILE_NAME = re.compile(r"(?<![\w.-])([\w()+#@&=~!^-][\w ()+#@&=~!^-]{0,60}?\.[A-Za-z][A-Za-z0-9]{0,7})(?![\w.-])")
_PATH = re.compile(r"(?<![\w])([A-Za-z]:\\[^\r\n\"<>|?*]{1,240}?)(?=[\s,;]*$|[\s,;]+(?:and|is|was|has|in|on|at)\b|\"|\n)", re.MULTILINE)
if host.LINUX:
	_PATH = re.compile(rf"{host.NO_PLACE}((?:[A-Za-z]:\\|{host.PLACE})[^\r\n\"<>|?*]{{1,240}}?)(?=[\s,;]*$|[\s,;]+(?:and|is|was|has|in|on|at)\b|\"|\n)", re.MULTILINE)
_LISTED = re.compile(r"^\s*(?:\d+[.)]|[-*•])\s+(.+?)\s*$", re.MULTILINE)
_YES = re.compile(r"^\W*(yes|true|it is|there is|there are|on\b|open\b)", re.IGNORECASE)
_NO = re.compile(r"^\W*(no\b|not\b|false|it is not|there is no|there are no|off\b|none\b|nothing\b)", re.IGNORECASE)


def _items(text):
	"""The things a result lists, one for each numbered or dashed line, or each line after the first where there
	are several lines and none is numbered."""
	found = [" ".join(item.split()) for item in _LISTED.findall(text)]
	if found:
		return found
	lines = [" ".join(line.split()) for line in str(text).splitlines() if line.strip()]
	return lines[1:] if len(lines) > 2 else lines


def _files(text):
	"""The file names a text has, written with their endings, in order (claw/psforms.py reads them the same way
	from the user's words)."""
	from . import psforms
	return psforms.fileNames(text)


def _name(item):
	"""The name at the start of a listed thing: a file's name where the thing begins with one, else what stands
	before the first comma, colon or dash."""
	files = _files(item)
	if files and item.lstrip(" \"'").startswith(files[0]):
		return files[0]
	return re.split(r"\s*(?:,|:| - )\s*", item, 1)[0].strip()


def slotValue(kind, result, data=None, name="", query=""):
	"""What a slot of this kind takes from a link's result, by plain code: (value, whether it is only the part that
	matters of something longer). (None, False) where plain code cannot tell; then a model may be asked, and its
	answer is checked (checkedSlot). data: the plain facts the tool gave beside its sentence; a fact of the slot's
	own name is taken as it is."""
	text = str(result or "").strip()
	if data and name in data and data[name] not in (None, ""):
		return data[name], False
	if not text:
		return None, False
	if kind == taskModule.TEXT:
		if len(text) <= SLOT_CHARS:
			return text, False
		from . import scratchpad
		return scratchpad.relevantText(text, query or text[:200], SLOT_CHARS - 40), True
	if kind == taskModule.LINES:
		lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
		kept, size = [], 0
		for line in lines:
			if size + len(line) + 1 > SLOT_CHARS:
				return kept or None, True
			kept.append(line)
			size += len(line) + 1
		return kept or None, False
	if kind == taskModule.NAMES:
		names = [_name(item) for item in _items(text)]
		names = [found for found in dict.fromkeys(names) if found]
		kept, size = [], 0
		for found in names:
			if size + len(found) + 1 > SLOT_CHARS:
				return kept or None, True
			kept.append(found)
			size += len(found) + 1
		return (kept or None), False
	if kind == taskModule.NUMBER:
		numbers = _NUMBER.findall(text)
		return (numbers[0], False) if len(set(numbers)) == 1 else (None, False)
	if kind == taskModule.BOOL:
		if _NO.match(text):
			return False, False
		if _YES.match(text):
			return True, False
		return None, False
	if kind == taskModule.PATH:
		paths = list(dict.fromkeys(hit.strip(" .,;") for hit in _PATH.findall(text)))
		if len(paths) == 1:
			return paths[0], False
		if not paths:
			# The first file a result names is the one a list puts first: the newest, the largest, the best match.
			files = list(dict.fromkeys(_files(text)))
			if files:
				return files[0], len(files) > 1
		return None, False
	return None, False


SLOT_SYSTEM = (
	"You copy one value out of a result for VisionClaw, an assistant inside the NVDA screen reader. You are given "
	"what the value is and the result. Write only the value, taken from the result exactly as it is written there. "
	"Add nothing, and explain nothing.")
SLOT_SCHEMA = {"type": "object", "properties": {"value": {"type": "string", "maxLength": 300}}, "required": ["value"]}
SLOT_TOKENS = 90
_SLOT_SAID = {
	taskModule.TEXT: "a short text", taskModule.LINES: "the lines, one to a line", taskModule.NUMBER: "one number",
	taskModule.PATH: "the name of one file or folder, or its full path", taskModule.BOOL: "yes or no",
	taskModule.NAMES: "the names, one to a line"}


def slotQuestion(name, kind, link, result):
	"""The question to a model for a slot's value, for whoever runs the chain."""
	from .llm import clip
	about = name.replace("_", " ")
	return (f"The step was: {link.title or link.part}\nThe result:\n{clip(str(result), reading.amount(reading.RESULT))}\n"
		f"Write {about}: {_SLOT_SAID.get(kind, 'the value')}.")


def checkedSlot(value, kind, result):
	"""A value a model wrote for a slot, kept only where it stands in the result it was taken from: every number
	and every name in it must be there. None otherwise."""
	text = " ".join(str(value or "").split())
	if not text:
		return None
	body = " ".join(str(result or "").split())
	low = body.lower()
	if kind == taskModule.BOOL:
		said = text.lower().strip(" .")
		return (said == "yes") if said in ("yes", "no") else None
	if kind == taskModule.NUMBER:
		numbers = _NUMBER.findall(text)
		return numbers[0] if len(numbers) == 1 and numbers[0] in _NUMBER.findall(body) else None
	if not set(_NUMBER.findall(text)) <= set(_NUMBER.findall(body)):
		return None
	if kind in (taskModule.LINES, taskModule.NAMES):
		items = [" ".join(item.split()) for item in str(value).splitlines() if item.strip()]
		return items if items and all(item.lower() in low for item in items) else None
	return text if text.lower() in low else None


def fill(link, slots, result, data=None, ask=None, by=""):
	"""Fill the slots a link writes from its result. ask(name, kind): a model's value for a slot plain code could
	not read, or None; it is kept only where checkedSlot stands behind it. Returns (the names filled, the names
	that could not be filled). A slot that only plain code fills (link.soft) is never asked of a model, and is not
	named as missing."""
	filled, missing = [], []
	for name, kind in link.writes:
		value, part = slotValue(kind, result, data, name, link.part)
		if value is None and name in getattr(link, "soft", ()):
			continue
		if value is None and ask is not None:
			try:
				value = checkedSlot(ask(name, kind), kind, result)
			except taskModule.Cancelled:
				raise
			except Exception as e:
				debuglog.error("chain", f"A model's value for the slot {name} could not be had", e)
				value = None
		if value is None:
			missing.append(name)
			continue
		try:
			slots.set(name, value, kind, by or link.title or link.id, part)
			filled.append(name)
		except ValueError as e:
			debuglog.log("chain", f"The slot {name} was not filled: {e}")
			missing.append(name)
	return filled, missing


def filledIn(text, slots, item=None):
	"""A link's words with {slot} said as what the slot holds: the first of a list, else its text. item: what
	{item} stands for in a link that is repeated. A slot that is not there is left as it is written."""
	def value(hit):
		name = hit.group(1)
		if name == "item" and item is not None:
			return str(item)
		slot = slots.slot(name) if slots is not None else None
		if slot is None:
			return hit.group(0)
		if slot.kind in (taskModule.LINES, taskModule.NAMES):
			return slot.value[0] if slot.value else ""
		return " ".join(slot.text().split())
	return _SLOT.sub(value, str(text or ""))


def leaning(part, slots, name):
	"""For a thing that leans on the one before it ("tell me how big it is"): its words with "it" said as what was
	found, where that is one short name; else the words as they are. Plain code hands it on, no model copies it."""
	slot = slots.slot(name) if slots is not None else None
	plain = re.sub(r"\s*\(this follows:[^)]*\)", "", str(part or ""))
	if slot is None or slot.kind not in (taskModule.PATH, taskModule.NAMES) or not _IT.search(_NO_THING.sub(" ", plain)):
		return part
	found = list(slot.value) if slot.kind == taskModule.NAMES else [slot.text()]
	if len(found) != 1 or len(found[0].split()) > 8 or len(found[0]) > 120 or "\n" in found[0]:
		return part
	return _IT.sub(lambda hit: found[0], plain, count=1)


# --- Checking a chain ---

def check(chain, recipes, registry=None, abilities=None, skills=None):
	"""What is wrong with a chain, in plain sentences; empty when nothing is. recipes: the names of the recipes that
	can be used. registry: the tools, where they are known. abilities, skills: where they are known."""
	problems = list(chain.faults)
	if not chain.name:
		problems.append("It has no name.")
	if chain.source != COMPILED and not chain.when:
		problems.append("It has no words that start it.")
	for phrase in chain.when:
		if len(wordList(phrase)) < 2 and len(phrase.split()) < 2:
			problems.append(f"The words \"{phrase}\" are too few to start a chain: give two words or more that say what it is for.")
	if chain.scopeError:
		problems.append("Where it applies could not be read. " + chain.scopeError)
	if not chain.links:
		problems.append("It has no links.")
	if len(chain.links) > MAX_LINKS:
		problems.append(f"It has {len(chain.links)} links, and a chain has at most {MAX_LINKS}.")
	seen, written = set(), {}
	for name in chain.inputs:
		if name not in INPUTS:
			problems.append(f"It reads \"{name}\" from the request, which VisionClaw cannot read there. It can read: " + ", ".join(INPUTS) + ".")
		written[name] = "the request"
	for link in chain.links:
		for other in link.recipes[1:]:
			if other not in recipes:
				problems.append(f"The link {link.id} may be \"{other}\", which is not something VisionClaw can do.")
		if link.id in seen:
			problems.append(f"Two links are called {link.id}.")
		seen.add(link.id)
		tool = link.toolName()
		if not link.recipe:
			problems.append(f"The link {link.id} names no recipe, ability or tool.")
		elif tool:
			found = registry.get(tool) if registry is not None else None
			if registry is not None and found is None:
				problems.append(f"The link {link.id} runs the tool \"{tool}\", which VisionClaw does not have.")
			elif found is not None and (found.changes or not found.looks):
				problems.append(f"The link {link.id} runs the tool \"{tool}\" alone, which may change something. Only a tool that looks can be run alone; name its recipe.")
		elif link.recipe not in recipes:
			problems.append(f"The link {link.id} is \"{link.recipe}\", which is not something VisionClaw can do.")
		if link.ability and abilities is not None and abilities.get(link.ability) is None:
			problems.append(f"The link {link.id} names the ability \"{link.ability}\", which VisionClaw does not have.")
		if link.role and link.role not in ROLES:
			problems.append(f"The link {link.id} says role \"{link.role}\". It can say: " + ", ".join(ROLES) + ".")
		for name in link.reads + ((link.each,) if link.each else ()) + ((link.condition[0],) if link.condition else ()):
			if name not in written:
				problems.append(f"The link {link.id} reads \"{name}\", which no link before it writes.")
		for name in _SLOT.findall(link.words or ""):
			if name not in ("item", "rest", "after", "before") and name not in written:
				problems.append(f"The words of the link {link.id} have {{{name}}}, which no link before it writes.")
		if _ITEM in (link.words or "") and not link.each:
			problems.append(f"The words of the link {link.id} have {{item}}, but the link is not repeated for a list: say each and the list.")
		for name in link.needs:
			if name not in seen or name == link.id:
				problems.append(f"The link {link.id} needs the link \"{name}\", which does not come before it.")
		for name, kind in link.writes:
			if not taskModule._NAME.match(name):
				problems.append(f"The link {link.id} writes \"{name}\", which is no name for what is passed on: a letter, then letters, digits or underscores.")
			if kind not in taskModule.SLOT_KINDS:
				problems.append(f"The link {link.id} writes \"{name}\" as \"{kind}\". It can be: " + ", ".join(taskModule.SLOT_KINDS) + ".")
			written[name] = link.id
		if link.verify:
			kind, argument = link.verify
			if kind not in VERIFY_KINDS:
				problems.append(f"The link {link.id} is checked by \"{kind}\". It can be: " + ", ".join(VERIFY_KINDS) + ".")
			elif kind in ("differs", "same") and argument not in written:
				problems.append(f"The link {link.id} is compared with \"{argument}\", which no link before it writes.")
			elif kind == "window" and argument.strip().lower() not in ("open", "closed", ""):
				problems.append(f"The link {link.id} checks a window: say window open or window closed, or window alone to go by its words.")
		if link.fallback and link.fallback not in recipes:
			problems.append(f"The other way of the link {link.id} is \"{link.fallback}\", which is not something VisionClaw can do.")
		for name in tuple(link.guards):
			if name not in GUARDS and (skills is None or skills.get(skillsModule.slugOf(name)) is None):
				problems.append(f"The link {link.id} is guarded by \"{name}\", which is neither a rule VisionClaw has nor a skill.")
		for name in link.skillNames:
			if skills is not None and skills.get(name) is None:
				problems.append(f"The link {link.id} names the skill \"{name}\", which VisionClaw does not have.")
		if len(link.skillNames) > LINK_SKILLS:
			problems.append(f"The link {link.id} names {len(link.skillNames)} skills; a link is guided by at most {LINK_SKILLS}.")
	for name in chain.guards:
		if name not in GUARDS and (skills is None or skills.get(skillsModule.slugOf(name)) is None):
			problems.append(f"It is guarded by \"{name}\", which is neither a rule VisionClaw has nor a skill.")
	if chain.verify and chain.verify[0] not in skillsModule.CHECKS:
		problems.append(f"It is checked by \"{chain.verify[0]}\". A chain as a whole can say: " + ", ".join(skillsModule.CHECKS) + ".")
	for name in chain.needs:
		if not skillsModule._TOOL_NAME.match(name):
			problems.append(f"It needs the tool \"{name}\", which is not the plain name of a command-line tool.")
	if chain.risk and chain.risk not in skillsModule.RISKS:
		problems.append(f"It says its risk is \"{chain.risk}\". It can say: " + ", ".join(skillsModule.RISKS) + ".")
	if chain.risk == "read" and registry is not None:
		changing = [link.id for link in chain.links if _changes(link, registry)]
		if changing:
			problems.append("It says that it only reads, but these links can change something: " + ", ".join(changing)
				+ ". Say risk: change, or take them out.")
	if chain.lands and chain.lands not in skillsModule.LANDS:
		problems.append(f"It says it lands \"{chain.lands}\". It can say: " + ", ".join(skillsModule.LANDS) + ".")
	for kind in chain.log:
		if kind not in skillsModule.LOG_KINDS:
			problems.append(f"It asks NVDA's log for \"{kind}\", which VisionClaw does not read there.")
	try:
		order(chain.links)
	except ChainError as e:
		problems.append(str(e))
	return problems


def toolsOf(link, registry):
	"""The names of the tools a link runs, in order."""
	if link.toolName():
		return (link.toolName(),)
	from . import planner
	recipe = planner.RECIPES.get(link.recipe)
	return tuple(recipe[2]) if recipe else ()


def _changes(link, registry):
	try:
		return any(registry.get(name).changes for name in toolsOf(link, registry) if registry.get(name) is not None)
	except Exception:
		return False


def _looks(link, registry):
	tools = [registry.get(name) for name in toolsOf(link, registry)]
	return bool(tools) and all(tool is not None and tool.looks and not tool.changes for tool in tools)


def classify(link, registry):
	"""Set what a link's tools are: whether one changes something, whether all only look; and its role where its
	file names none: plain code alone where code fills in every field of every form, the model that writes code for
	a job that writes or checks code, else the model that chooses and fills in forms."""
	link.changes, link.looks = _changes(link, registry), _looks(link, registry)
	if not link.role:
		link.role = roleFor(link, registry)
	return link


def roleFor(link, registry):
	if link.recipe in _CODE_JOBS:
		return OTHER
	tools = [registry.get(name) for name in toolsOf(link, registry)]
	if tools and all(tool is not None and tool.fields is not None and all(spec.get("auto") for spec in tool.fields.values())
			for tool in tools):
		return NONE
	return LEAD


def roleSaid(role, oneModel=False):
	"""Who works on a link, in words for the user. With one model for both jobs nothing is called another model."""
	if role == NONE:
		return "plain code, no model"
	if role == HARD:
		return "the model for hard cases, after asking you"
	return "the model" if oneModel else ("the " + policy.ROLE_NAMES[policy.OTHER if role == OTHER else policy.LEAD])


# --- The order of the links ---

def edges(links):
	"""Which link must come before which: (earlier id, later id, why). A link that reads a slot comes after the link
	that writes it; a link comes after those it needs; a skill's after: and before: lines order the links they
	guide; and a link that changes something keeps its place among all the others, because the order of the
	user's own words is what they asked for."""
	found = []
	# Who writes what: the writer nearest before a link where there is one, else whichever link writes it, so that
	# links given in any order are still put after what they read.
	anyWriter = {}
	for link in links:
		for name, _kind in link.writes:
			anyWriter.setdefault(name, link.id)
	writers = {}
	for link in links:
		for name in link.reads + ((link.each,) if link.each else ()) + ((link.condition[0],) if link.condition else ()):
			writer = writers.get(name) or anyWriter.get(name)
			if writer and writer != link.id:
				found.append((writer, link.id, f"needs {name.replace('_', ' ')}, which that step finds"))
		for name in link.needs:
			found.append((name, link.id, "is only done after that step was done"))
		for name in getattr(link, "afters", ()):
			found.append((name, link.id, "depends on what that step checks"))
		for name, _kind in link.writes:
			writers[name] = link.id
	bySkill = {}
	for link in links:
		for skill in link.skills:
			bySkill.setdefault(skill.slug, []).append(link.id)
	for link in links:
		for skill in link.skills:
			for other in getattr(skill, "after", ()):
				for earlier in bySkill.get(other, ()):
					if earlier != link.id:
						found.append((earlier, link.id, f"the skill {skill.name} comes after the skill {other}"))
			for other in getattr(skill, "before", ()):
				for later in bySkill.get(other, ()):
					if later != link.id:
						found.append((link.id, later, f"the skill {skill.name} comes before the skill {other}"))
	for index, link in enumerate(links):
		if not link.looks:
			for earlier in links[:index]:
				found.append((earlier.id, link.id, "the order of your words"))
			for later in links[index + 1:]:
				found.append((link.id, later.id, "the order of your words"))
	return list(dict.fromkeys(found))


def order(links, cost=None):
	"""The links in the order they are run: every link after those it depends on (edges), and among links that are
	ready at once, the one whose model is already in memory first (cost(link) is lower), then the order they were
	in. Raises ChainError where the links depend on each other in a circle."""
	links = list(links)
	before = {link.id: set() for link in links}
	ids = set(before)
	wishes = []
	for earlier, later, why in edges(links):
		if earlier in ids and later in ids and earlier != later:
			if why.startswith(_SKILL_SAYS):
				wishes.append((earlier, later))
			else:
				before[later].add(earlier)

	def isBefore(first, second):
		"""Whether `first` already has to come before `second`, by what was put in so far."""
		seen, waiting = set(), [second]
		while waiting:
			for earlier in before[waiting.pop()]:
				if earlier == first:
					return True
				if earlier not in seen:
					seen.add(earlier)
					waiting.append(earlier)
		return False

	# What a skill says about the order of its link is a wish: it holds where nothing else fixes the order, and
	# gives way where it would make links wait for each other.
	for earlier, later in wishes:
		if not isBefore(later, earlier):
			before[later].add(earlier)
	done, ordered = set(), []
	while len(ordered) < len(links):
		ready = [(index, link) for index, link in enumerate(links) if link.id not in done and before[link.id] <= done]
		if not ready:
			left = [link.id for link in links if link.id not in done]
			raise ChainError("These links wait for each other in a circle, so none of them can start: " + ", ".join(left) + ".")
		ready.sort(key=lambda item: ((cost(item[1]) if cost is not None else 0), item[0]))
		chosen = ready[0][1]
		done.add(chosen.id)
		ordered.append(chosen)
	return ordered


# How a skill's own wish for an order is worded in edges(); order() takes such an edge as a wish.
_SKILL_SAYS = "the skill "


def schedule(chain, cost=None):
	"""Put a chain's links in the order they are run (order): links that depend on each other, and links that change
	something, keep their places; among links that only look and are ready at once, the one whose model is in memory
	comes first. Returns the sentences that say which step was moved, for the user; nothing where none was."""
	was = list(chain.links)
	chain.links = order(was, cost)
	said = []
	for index, link in enumerate(chain.links):
		if was.index(link) > index:
			said.append(f"\"{link.title or link.part}\" is done earlier than you said it: nothing needs it later, and what works "
				"on it is ready now.")
	return said


def costOf(loaded):
	"""cost(link) for order(): 0 for plain code and for a model that is in memory, 1 for one that must be started
	first. loaded(role): whether the model of a role (LEAD, OTHER, HARD) is in memory; a fault counts as loaded."""
	def cost(link):
		if link.role in (NONE, ""):
			return 0
		try:
			return 0 if loaded(link.role) else 1
		except Exception:
			return 0
	return cost


# --- Skills for the links ---

def relations(skills):
	"""What a set of skills say about each other, as sentences for the user and the log: which take the place of
	which, which guard, which check, which hand a value on, and which come before which."""
	said = []
	slugs = {skill.slug for skill in skills}
	for skill in skills:
		for other in skill.instead:
			if other in slugs:
				said.append(f"{skill.name} is used in place of {other}.")
		if getattr(skill, "guards", ()):
			said.append(f"{skill.name} guards: {', '.join(skill.guards)}.")
		if getattr(skill, "verifies", ()):
			said.append(f"{skill.name} checks {', '.join(skill.verifies)} by {getattr(skill, 'check', '') or 'found'}.")
		for name in getattr(skill, "gives", ()):
			takers = [other.name for other in skills if other is not skill and name in getattr(other, "takes", ())]
			if takers:
				said.append(f"{skill.name} hands {name} on to {', '.join(takers)}.")
		for other in getattr(skill, "worksWith", ()):
			if other in slugs:
				said.append(f"{skill.name} works with {other}.")
		for other in getattr(skill, "after", ()):
			if other in slugs:
				said.append(f"{skill.name} comes after {other}.")
		for other in getattr(skill, "before", ()):
			if other in slugs:
				said.append(f"{skill.name} comes before {other}.")
	return said


def skillsFor(link, lib, also=(), where=None, taken=None):
	"""The skills that guide one link: the one that speaks most about it, by the link's own words and where the user
	is then, and at most one that helps: a skill the first one says it works with, else the next that fits. also:
	the skills chosen for the whole request, which help where they speak about this link's job. taken: the folder
	names of skills already used in the chain; a skill that another one takes the place of is left out."""
	if lib is None:
		return ()
	found = []
	try:
		chosen = (lib.choose(link.part or link.title, limit=LINK_SKILLS + 2, where=where) if getattr(lib, "scoped", False)
			else lib.choose(link.part or link.title, limit=LINK_SKILLS + 2))
	except Exception as e:
		debuglog.error("chain", "The skills for a link could not be chosen", e)
		chosen = []
	every = [skill for skill in chosen if skillsModule.applies(skill, link.recipe) and skill.uses]
	# A skill chosen for the whole request helps a link only where it is made for the place the link starts in.
	every += [skill for skill in also if skill not in every and skill.uses and skillsModule.applies(skill, link.recipe)
		and scopeModule.fits(skill.scope, where)[0]]
	replaced = {slug for skill in every for slug in skill.instead}
	every = [skill for skill in every if skill.slug not in replaced]
	if every:
		found.append(every[0])
		friends = [skill for skill in every[1:] if skill.slug in getattr(every[0], "worksWith", ())]
		for skill in friends + [skill for skill in every[1:] if skill not in friends]:
			if len(found) >= LINK_SKILLS:
				break
			found.append(skill)
	return tuple(found)


def guide(link, chain=None, chars=LINK_GUIDE):
	"""What a link's steps are told: the sentences of its own skills, in the link's own small share, and the rules
	that guard it, each in a few words. Never the sentences of every skill of the chain."""
	recipe = None if link.recipe.startswith(TOOL) else link.recipe
	text = skillsModule.guide(link.skills, recipe, chars)
	return text


# --- Compiling ---

class Context:
	"""What compiling needs from outside. registry: the tools. skills: the Skills, or None. abilities: the
	PowerShell abilities, or None. where: where the user is now (claw/scope.py), or None. chosen: the skills
	chosen for the whole request. loaded(role): whether a role's model is in memory."""

	def __init__(self, registry, skills=None, abilities=None, where=None, chosen=(), loaded=None, oneModel=False):
		self.registry, self.skills, self.abilities, self.where = registry, skills, abilities, where
		self.chosen, self.loaded, self.oneModel = tuple(chosen or ()), loaded, oneModel


def _moves(link):
	"""Whether a link may leave the user somewhere else: it changes something, or its words go somewhere."""
	return (not link.looks) or scopeModule.goesElsewhere(link.part or "")


def placeFor(index, links, where):
	"""Where the user is when a link starts, as far as it is known before the chain runs: the place they are in now
	for every link up to the first one that may move them; None after it, and for a link whose own words go
	somewhere else first. Unknown hides nothing; the place is read again when the link starts."""
	link = links[index]
	if scopeModule.goesElsewhere(link.part or ""):
		return None
	if any(_moves(earlier) for earlier in links[:index]):
		return None
	return where


def _title(link, registry):
	from . import planner
	if link.title:
		return link.title
	if link.toolName():
		tool = registry.get(link.toolName())
		return tool.title if tool is not None else link.toolName()
	return planner.label(link.recipe)


def _finish(chain, ctx, limitSkills=True):
	"""What every compiled chain gets: each link's tools sorted, its place, its skills, its guards and its check
	from the skills, the reasons, and the limits."""
	registry = ctx.registry
	for link in chain.links:
		classify(link, registry)
	for index, link in enumerate(chain.links):
		link.where = placeFor(index, chain.links, ctx.where)
		named = [ctx.skills.get(name) for name in link.skillNames] if ctx.skills is not None else []
		named = tuple(skill for skill in named if skill is not None and getattr(skill, "on", True))
		link.skills = named or skillsFor(link, ctx.skills, ctx.chosen, link.where)
	if limitSkills:
		# At most MAX_CANDIDATES skills in a chain. Every link keeps the skill that speaks most about it before any
		# link gets one that only helps; a skill that is left out is said, with the reason.
		taken, kept = [], {link.id: [] for link in chain.links}
		for helpers in (False, True):
			for link in chain.links:
				for skill in (link.skills[1:] if helpers else link.skills[:1]):
					if skill.slug in taken or len(taken) < MAX_CANDIDATES:
						kept[link.id].append(skill)
						if skill.slug not in taken:
							taken.append(skill.slug)
					else:
						note = (f"The skill {skill.name} was left out: a chain uses at most {MAX_CANDIDATES} skills, and every "
							"step keeps the skill that speaks most about it first.")
						if note not in chain.notes:
							chain.notes.append(note)
		for link in chain.links:
			link.skills = tuple(kept[link.id])
	for link in chain.links:
		# What the skills say about guarding and checking the links they guide, and what the chain says for all.
		for skill in link.skills:
			if not link.verify and link.recipe in getattr(skill, "verifies", ()):
				link.verify = (getattr(skill, "check", "") or "found", "")
		link.rules = guardNames(list(chain.guards) + list(link.guards), ctx.skills)
		for skill in link.skills:
			for rule in getattr(skill, "guards", ()):
				if rule in GUARDS and all(rule != known for known, _from in link.rules):
					link.rules.append((rule, skill.name))
		if not link.verify and chain.verify and link.looks:
			link.verify = chain.verify
	chain.notes += [note for note in schedule(chain, costOf(ctx.loaded) if ctx.loaded is not None else None)
		if note not in chain.notes]
	why = {}
	for earlier, later, reason in edges(chain.links):
		if reason != "the order of your words":
			why.setdefault(later, []).append((earlier, reason))
	numbers = {link.id: number for number, link in enumerate(chain.links, 1)}
	for link in chain.links:
		link.number = numbers[link.id]
		link.title = _title(link, registry)
		link.reason = " ".join(
			f"Step {numbers[link.id]} {reason.replace('that step', 'step ' + str(numbers[earlier]))}."
			for earlier, reason in why.get(link.id, ()) if earlier in numbers)
	return chain


def fromSteps(request, steps, recipes, ctx):
	"""A chain made from a plan as it was made for a request of several things: every part of the request is a
	link, with the steps of its recipe; a thing that leans on the one before it reads what that one found. The
	steps themselves are not changed: each only carries its link. Returns the Chain; worth() says whether it is
	worked as one."""
	from . import planner
	from .tools import ANSWER
	chain = Chain("", (), "", COMPILED)
	chain.request = request
	last = None
	for step in steps:
		if step.tool == ANSWER:
			continue
		same = (last is not None and step.recipe not in (None, planner.IF) and last.steps
			and step.part == last.part and step.recipe == last.recipe and step.onlyIf is last.steps[0].onlyIf)
		if same:
			last.steps.append(step)
			continue
		link = Link(f"step{len(chain.links) + 1}", "", step.recipe or "", step.part)
		if step.recipe is None:
			link.recipe, link.title = TOOL + step.tool, step.title
		elif step.recipe == planner.IF:
			link.recipe, link.title = TOOL + step.tool, step.title
		else:
			link.title = plainTitle(step.part) or planner.label(step.recipe)
		link.steps = [step]
		link.gate = step.recipe == planner.IF
		gate = next((other for other in chain.links if step.onlyIf is not None and other.steps and other.steps[0] is step.onlyIf), None)
		if gate is not None:
			link.afters = (gate.id,)
		chain.links.append(link)
		last = link
	for index, link in enumerate(chain.links):
		if index and leans(link.part) and not getattr(link, "gate", False):
			# What the thing before it found is handed on as the one file or thing it names, where it names one;
			# where it does not, the link is given what was found as before, by the work sheet.
			before = chain.links[index - 1]
			name = f"found{index}"
			if not any(written == name for written, _kind in before.writes):
				before.writes += ((name, taskModule.PATH),)
				# Only plain code fills it: where the result names no one file, nothing is asked of a model and
				# nothing is run again; the link that leans is then given what was found as it always was.
				before.soft += (name,)
			link.reads += (name,)
			link.leans = name
	if len(chain.links) > MAX_LINKS:
		chain.notes.append(
			f"Your request has {len(chain.links)} things to do. A chain has at most {MAX_LINKS} links, so they are done one "
			"after the other as they are, without the chain's own checks.")
		return None
	_finish(chain, ctx)
	return chain


def attach(chain):
	"""Give every step of a compiled chain its link. Until then the steps are exactly the plan as it was made."""
	for link in chain.links:
		for step in link.steps:
			step.link = link
			step.reads = tuple(link.reads)
	return chain


def worth(chain):
	"""Whether a chain compiled from a request is worked as a chain, and why, in a few words; ("" , False) where the
	request runs exactly as before. A chain is used only where it helps: three things or more, a thing that leans
	on the one before it, a guard or a check that applies, or a PowerShell link beside another link."""
	if chain is None or len(chain.links) < 2:
		return False, ""
	if len(chain.links) >= CHAIN_FROM:
		return True, f"it has {len(chain.links)} things to do"
	if any(link.reads for link in chain.links):
		return True, "one thing needs what the thing before it finds"
	if any(getattr(link, "rules", ()) or link.verify for link in chain.links):
		return True, "a skill guards or checks one of its steps"
	if any(link.recipe in _PS_JOBS for link in chain.links):
		return True, "one of its steps is done with a command"
	return False, ""


_TRIM = re.compile(
	r"^(?:\s|,|;|\.|\band\b|\bthen\b|\bplease\b|\balso\b)+|(?:\s|,|;|\.|\band\b|\bthen\b|\bplease\b|\balso\b|\bfor me\b|\bto me\b|\bwith me\b)+$",
	re.IGNORECASE)


def restOf(request, phrase, drop=()):
	"""A request without the words that started a chain and without the chain's drop: words, where those are in it
	word for word and something that tells is left; else the request as it is. "Turn off the typing echo and read
	it back to me" is, for the link that changes the setting, "turn off the typing echo"."""
	plain = " ".join(str(request or "").split())
	rest, cut = plain, False
	for words in ((phrase,) if phrase else ()) + tuple(drop or ()):
		hit = re.search(r"(?<!\w)" + r"\s+".join(re.escape(word) for word in str(words).split()) + r"(?!\w)", rest, re.IGNORECASE)
		if hit:
			rest, cut = (rest[:hit.start()] + " " + rest[hit.end():]).strip(), True
	if not cut:
		return plain
	for _again in range(4):
		rest = _TRIM.sub("", rest).strip()
	return rest if len(wordList(rest)) >= 1 and len(rest.split()) >= 2 else plain


# What a chain may read from the request itself, by plain code, before its first link.
INPUTS = {
	"folder": "which folder", "file": "which file, by its name with its ending", "tool": "which tool",
	# A setting of Windows that one of VisionClaw's abilities changes (Phase 8): then the chain is about Windows,
	# and the chain for NVDA's own settings is not meant.
	"windows setting": "which setting of Windows, as show file extensions or dark mode"}
_OWN_FOLDER = re.compile(r"\b(desktop|documents|downloads|pictures|photos|music|videos)\b", re.IGNORECASE)
_NAMED_FOLDER = re.compile(
	r"\b(?:the\s+|my\s+)?folder\s+(?:called\s+|named\s+)?\"?([\w][\w .-]{0,40}?)\"?(?=\s+(?:and|then|for|with|in|on|please)\b|[,.;!?]|$)"
	r"|\b(?:the\s+|my\s+)([\w-]{2,30})\s+folder\b", re.IGNORECASE)


def inputs(chain, request):
	"""({name: value} of what a chain reads from the request, the names that are not in it). A folder is one of
	the user's own by its name, or what the words call a folder; a file is a name with its ending; a tool is a
	command-line tool the words name."""
	text = " ".join(str(request or "").split())
	found, missing = {}, []
	for name in chain.inputs:
		value = ""
		if name == "folder":
			hit = _OWN_FOLDER.search(text)
			if hit:
				value = hit.group(1).lower()
			else:
				hit = _NAMED_FOLDER.search(text)
				value = (hit.group(1) or hit.group(2) or "").strip() if hit else ""
		elif name == "file":
			value = (_files(text) or [""])[0]
		elif name == "tool":
			value = toolIn(text)
		elif name == "windows setting":
			value = windowsSetting(text)
		if value:
			found[name] = value
		else:
			missing.append(name)
	return found, missing


def windowsSetting(text):
	"""The ability that changes a setting of Windows which the words name, by its folder's name, or "": plain code
	(claw/psabilities.py), from the ability's own starting words."""
	from . import psabilities
	from . import psrules
	found = psabilities.wish(text)
	ability = psabilities.current().get(found["ability"]) if found and found.get("ability") else None
	if ability is None or ability.looks or ability.scope.type != "change" or ability.risk not in (psrules.REGISTRY_WRITE, psrules.SETTINGS):
		return ""
	return ability.slug


def toolIn(text):
	"""The command-line tool a request names, or "": one the words name as the means, else the first word that is a
	tool VisionClaw knows and no everyday word."""
	try:
		from . import psalike, toolpacks
		named = psalike.toolNamed(text)
		if named:
			return named
		for word in re.findall(r"[A-Za-z][\w.+-]{1,30}", text):
			low = word.lower()
			if low not in psalike.AMBIGUOUS and toolpacks.packOf(low) is not None and low not in ("coreutils", "microsoft"):
				return low
	except Exception as e:
		debuglog.error("chain", "The tool a request names could not be read", e)
	return ""


def aroundOf(request, phrase):
	"""(what stands before the words that started a chain, what stands after them), each "" where there is none
	or the words are not in the request word for word."""
	plain = " ".join(str(request or "").split())
	if not phrase:
		return "", ""
	hit = re.search(r"(?<!\w)" + r"\s+".join(re.escape(word) for word in str(phrase).split()) + r"(?!\w)", plain, re.IGNORECASE)
	if not hit:
		return "", ""
	before, after = plain[:hit.start()], plain[hit.end():]
	for _again in range(3):
		before, after = _TRIM.sub("", before).strip(), _TRIM.sub("", after).strip()
	return before, after


def settleRecipe(link, available):
	"""For a link that may be one of several recipes: the one its words point to (planner.hint), else the first."""
	from . import planner
	pointed = planner.hint(link.part or "")
	link.recipe = pointed if pointed in link.recipes and pointed in available else link.recipes[0]
	return link.recipe


def hit(phrase, words, plain):
	"""How well one starting phrase of a chain fits a request: 0 where it does not. A chain is a run of several
	steps, so it is started only by words that can hardly mean anything else: a phrase of two words or more that is in
	the request word for word, whatever its words are ("and use it to"), or a phrase with ANY_ORDER or more telling
	words that are all in the request, in any order. Two telling words in any order were tried and started the chain for
	opening a program for "check the recycle bin, then ... open my documents folder". One word never starts a chain."""
	count = len(str(phrase).split())
	if count >= 2 and skillsModule._plain(phrase) in plain:
		return count + 0.5
	telling = set(wordList(phrase))
	if len(telling) >= ANY_ORDER and telling <= words:
		return float(len(telling))
	return 0.0


def startedBy(chain, request):
	"""The starting phrase of a chain that a request has: the one that fits best (hit), or ""."""
	words, plain = set(wordList(request)), skillsModule._plain(request)
	best, most = "", 0.0
	for phrase in chain.when:
		found = hit(phrase, words, plain)
		if found > most:
			best, most = phrase, found
	return best if most >= 2 else ""


def fromFile(found, request, ctx, phrase=None, rest=None):
	"""A chain file made ready for one request: a copy of it with every link's words settled and its steps made.
	phrase: the starting words the request has; rest: the request without what named or started the chain.
	Returns the Chain, with chain.steps; raises ChainError where its links cannot be run here."""
	from . import planner
	chain = found.copy()
	chain.request = request
	problems = check(chain, planner.available(ctx.registry), ctx.registry, ctx.abilities, ctx.skills)
	if problems:
		raise ChainError(f"The chain {chain.name} cannot be used: " + " ".join(problems))
	if phrase is None:
		phrase = startedBy(chain, request)
	given, missing = inputs(chain, request)
	if missing:
		raise ChainError(f"The chain {chain.name} needs to know {' and '.join(INPUTS[name] for name in missing)}. Say it again "
			"with that in it.")
	chain.given = given
	base = rest if rest is not None else restOf(request, phrase, chain.drop)
	before, after = aroundOf(request, phrase)
	chain.base = base
	for link in chain.links:
		# In a link's words, {rest} is the request without the words that started the chain, {before} and {after}
		# what stands before and after those words, and an input's name what plain code read for it from the
		# request. A link without words of its own is given {rest}.
		def placed(text):
			text = text.replace("{rest}", base).replace("{before}", before or base).replace("{after}", after or base)
			for name, value in given.items():
				text = text.replace("{" + name + "}", value)
			return text
		words = placed(link.words)
		link.title = plainTitle(placed(link.title))
		link.words = words
		link.part = words or base
		link.narrow = True
		if len(link.recipes) > 1:
			settleRecipe(link, planner.available(ctx.registry))
	_finish(chain, ctx)
	makeSteps(chain, ctx.registry)
	return chain


def makeSteps(chain, registry):
	"""The steps of a chain file's links, each carrying its link. Words that still wait for a slot are filled in
	when the link starts."""
	from . import planner
	chain.steps = []
	for link in chain.links:
		link.steps = stepsFor(link, link.part, registry)
		chain.steps += link.steps
	return chain.steps


def stepsFor(link, part, registry):
	"""The steps of one link for these words."""
	from . import planner
	if link.toolName():
		tool = registry.get(link.toolName())
		steps = [taskModule.Step(tool.title, tool.name, part, part, recipe=link.recipe)]
	else:
		steps = planner.recipeSteps(link.recipe, part, registry)
	for step in steps:
		step.link = link
		step.reads = tuple(link.reads)
	return steps


def without(chain, link):
	"""Take a link out of a chain, with every link that cannot be done without it. Returns the links taken out."""
	gone = [link] + chain.dependents(link)
	chain.links = [other for other in chain.links if other not in gone]
	for number, other in enumerate(chain.links, 1):
		other.number = number
	return gone


# --- Telling and asking ---

def _count(number, word):
	return f"{number} {word}" + ("" if number == 1 else "s")


def stepsText(chain):
	"""The links of a chain as numbered steps, each in a few words, one to a line."""
	lines = []
	for number, link in enumerate(chain.links, 1):
		line = f"{number}. {link.title[:1].upper() + link.title[1:]}"
		if link.changes:
			line += " (changes something, and asks you first)"
		if link.each:
			line += f" (once for each of the things found, at most {MAX_FAN})"
		if link.condition:
			line += " (only if the step before it finds something)" if link.condition[1] else " (only if the step before it finds nothing)"
		lines.append(line + ".")
	return "\n".join(lines)


def overview(chain):
	"""What a chain will do, said before its first link: the steps, and that each change is asked about."""
	changing = sum(1 for link in chain.links if link.changes)
	name = f", following the chain {chain.name}" if chain.name else ""
	text = f"{OVERVIEW} {_count(len(chain.links), 'step')}{name}:\n{stepsText(chain)}\n"
	if changing:
		text += ("The step that changes something asks you first." if changing == 1
			else f"The {changing} steps that change something each ask you first.")
	else:
		text += "None of them changes anything."
	return text


def asksFirst(chain, mode=ASK_LONG):
	"""Whether the user is asked before a chain starts, or only told its steps. mode: the user's choice (ASK_LONG:
	a chain of ASK_FROM links or more; ASK_ALWAYS: also every chain that changes something; ASK_NEVER)."""
	if mode == ASK_NEVER:
		return False
	if len(chain.links) >= ASK_FROM:
		return True
	return mode == ASK_ALWAYS and chain.changesSomething()


def reasonsText(chain, oneModel=False):
	"""Why the links are as they are, for the user who asks and for the work sheet: the skills of each link, who
	works on it, what it hands on, and what was left out."""
	lines = []
	for number, link in enumerate(chain.links, 1):
		parts = [f"Step {number}, {link.title}: {roleSaid(link.role, oneModel)}"]
		if link.skills:
			parts.append("guided by " + " and ".join(skill.name for skill in link.skills))
		if link.writes:
			parts.append("hands on " + ", ".join(name.replace("_", " ") for name, _kind in link.writes))
		if link.reads:
			parts.append("is given " + ", ".join(name.replace("_", " ") for name in link.reads))
		if getattr(link, "rules", ()):
			parts.append("guarded by: " + ", ".join(rule for rule, _skill in link.rules))
		if link.verify:
			parts.append("checked by: " + " ".join(link.verify).strip())
		if link.fallback:
			parts.append("with another way where it finds nothing")
		lines.append("; ".join(parts) + "." + (f" {link.reason}" if link.reason else ""))
	return "\n".join(lines + list(chain.notes))


def describe(chain, label=None, oneModel=False, problems=()):
	"""Everything about a chain file, as the user reads or hears it."""
	say = label or (lambda name: name)
	lines = [chain.name + (f": {chain.description}" if chain.description else "")]
	where = "Yours" if chain.source == YOURS else "Comes with VisionClaw"
	if chain.replaces:
		where = "Yours, in place of VisionClaw's own chain of this name"
	lines.append(f"{where}. {'On' if chain.on else 'Off'}.")
	if chain.when:
		lines.append("Started when your request says: " + "; ".join(chain.when) + f". Or say: run the chain {chain.name}.")
	lines.append(f"It has {_count(len(chain.links), 'step')}:")
	for number, link in enumerate(chain.links, 1):
		tool = link.toolName()
		what = link.title or (tool.replace("_", " ") if tool else say(link.recipe))
		line = f"{number}. {what[:1].upper() + what[1:]}"
		extras = []
		if link.words:
			extras.append(f"with the words \"{link.words}\"")
		if link.writes:
			extras.append("hands on " + ", ".join(name.replace("_", " ") for name, _kind in link.writes))
		if link.reads:
			extras.append("is given " + ", ".join(name.replace("_", " ") for name in link.reads))
		if link.each:
			extras.append(f"once for each of {link.each.replace('_', ' ')}, at most {MAX_FAN}")
		if link.condition:
			extras.append(("only if there is " if link.condition[1] else "only if there is no ") + link.condition[0].replace("_", " "))
		if link.asks:
			extras.append(f"asks you first: {link.asks}")
		if link.verify:
			extras.append("checked by: " + " ".join(link.verify).strip())
		if link.fallback:
			extras.append(f"if it finds nothing: {say(link.fallback)}")
		if link.says:
			extras.append(f"then says: {link.says}")
		if link.skillNames:
			extras.append("guided by the skill " + " and ".join(link.skillNames))
		if link.role:
			extras.append("worked on by " + roleSaid(link.role, oneModel))
		lines.append(line + (", " + "; ".join(extras) if extras else "") + ".")
	if chain.guards:
		lines.append("Guarded by: " + ", ".join(chain.guards) + ".")
	said = chain.scope.text()
	lines.append("Where it applies: " + (said if said else "everywhere."))
	if chain.needs:
		lines.append("It needs " + ("the tool " if len(chain.needs) == 1 else "the tools ") + ", ".join(chain.needs) + ".")
	lines.append("Every step that changes something asks you first, as it would alone. A chain is text: it can only "
		"say which of VisionClaw's jobs are done in which order.")
	if chain.instructions:
		lines.append("What it tells VisionClaw about the answer: " + " ".join(chain.instructions.split()))
	if problems:
		lines.append("Not used, because something is wrong with it: " + " ".join(problems))
	return "\n".join(lines)


def sheetText(chain, oneModel=False):
	"""The chain as the section "Chain" of the request's work sheet."""
	head = (f"Chain: {chain.name} ({chain.source})." if chain.name else "A chain compiled from the request's own things.")
	return head + "\n" + stepsText(chain) + "\n\n" + reasonsText(chain, oneModel)


# --- The chains on this computer ---

class Chains:
	"""VisionClaw's own chains and the user's. folder: the user's chains; builtIn: VisionClaw's own."""

	def __init__(self, folder, builtIn=BUILT_IN, recipes=None, registry=None, abilities=None, skills=None):
		self.folder, self.builtIn = folder, builtIn
		# The names of the recipes that can be used, the tools, the abilities and the skills, where they are known:
		# a chain that names something else is not used, and the user is told what is wrong with it.
		self.recipes, self.registry, self.abilities, self.skills = recipes, registry, abilities, skills
		self.onChange = None
		self._lock = threading.RLock()
		self._chains = None
		self._off = None
		self._learned = None

	# The chains VisionClaw kept by itself: a layer of their own, below the user's and VisionClaw's own.

	@property
	def learnedFolder(self):
		return os.path.join(self.folder, LEARNED_FOLDER)

	def learned(self):
		"""Every learned chain, in order of its name; read from the files."""
		with self._lock:
			if self._learned is None:
				self._load()
				found = self._read(self.learnedFolder, LEARNED)
				for slug, chain in found.items():
					chain.on = (LEARNED_FOLDER + "/" + slug) not in self._off
				self._learned = found
			return sorted(self._learned.values(), key=lambda chain: chain.name.lower())

	def getLearned(self, slug):
		self.learned()
		return self._learned.get(slug)

	def learnedFor(self, request, where=None):
		"""The learned chain for a request, or None: one that is on, has nothing wrong, fits where the user is, never
		reads VisionClaw's own log or corrects its own code, and came from these very words."""
		for chain in self.learned():
			if not chain.on or chain.scopeError or not any(skillsModule.sameWords(said, request) for said in chain.said):
				continue
			if any(link.job() in _OWN_BUGS for link in chain.links) or self.problems(chain):
				continue
			if not scopeModule.fits(chain.scope, where)[0]:
				continue
			return chain
		return None

	def saveLearned(self, chain):
		"""Keep a chain VisionClaw learned by itself, in the learned folder. It must pass the same check as every
		chain, and never holds a link that reads VisionClaw's own log or corrects its own code. Returns the saved
		Chain; raises ChainError where something is wrong with it."""
		if any(link.job() in _OWN_BUGS for link in chain.links):
			raise ChainError("A learned chain never reads VisionClaw's own log or corrects its own code.")
		problems = self.problems(chain)
		if problems:
			raise ChainError(" ".join(problems))
		with self._lock:
			self.learned()
			slug, number = chain.slug or skillsModule.slugOf(chain.name), 2
			base = slug
			while slug in self._learned:
				slug, number = f"{base}-{number}", number + 1
			path = os.path.join(self.learnedFolder, slug, FILE)
			os.makedirs(os.path.dirname(path), exist_ok=True)
			chain.slug, chain.source, chain.path = slug, LEARNED, path
			with open(path, "w", encoding="utf-8", newline="\n") as f:
				f.write(toText(chain))
			debuglog.log("chain", f"Kept the learned chain {slug} in {path}")
			self._learned = None
		self._changed()
		return self.getLearned(slug)

	def removeLearned(self, slug):
		"""Delete a learned chain. Only a folder inside the learned folder is deleted. Looked at again: returns True
		where its folder is gone from the disk, False where it is still there, and None where there was none to delete."""
		with self._lock:
			chain = self.getLearned(slug)
			if chain is None:
				return None
			folder = os.path.dirname(chain.path)
			if os.path.dirname(os.path.abspath(folder)) != os.path.abspath(self.learnedFolder):
				return None
			shutil.rmtree(folder, ignore_errors=True)
			self._learned = None
			gone = not os.path.isdir(folder)
			debuglog.log("chain", f"Deleted the learned chain {slug}" if gone else f"The learned chain {slug} is still in {folder}")
		self._changed()
		return gone

	def offOnDisk(self):
		"""What is turned off, as the state file on the disk holds it, read again: to look again after a change. None
		where the file cannot be read."""
		try:
			with open(self._statePath(), encoding="utf-8") as f:
				data = json.load(f)
		except (OSError, ValueError):
			return None
		off = data.get("off") if isinstance(data, dict) else None
		return set(off) if isinstance(off, list) else None

	def setLearnedOn(self, slug, on):
		"""Turn a learned chain off or on; off is how one that went badly is set aside, never deleted. Looked at again:
		returns whether the state file on the disk now says so."""
		with self._lock:
			self._load()
			key = LEARNED_FOLDER + "/" + slug
			if on:
				self._off.discard(key)
			else:
				self._off.add(key)
			self._saveState()
			self._learned = None
		self._changed()
		off = self.offOnDisk()
		return off is not None and (key in off) != bool(on)

	def keepLearned(self, slug):
		"""Make a learned chain the user's own: a copy among their chains, started by the words it came from, and the
		learned one deleted. Returns the saved Chain."""
		chain = self.getLearned(slug)
		if chain is None:
			raise ChainError("There is no such learned chain.")
		mine = chain.copy()
		mine.source, mine.slug, mine.path = YOURS, "", ""
		mine.when = skillsModule._phrases([said.lower() for said in chain.said]) or chain.when
		mine.said, mine.evidence, mine.made = (), "", ""
		saved = self.save(mine)
		self.removeLearned(slug)
		return saved

	def _read(self, folder, source):
		found = {}
		try:
			names = sorted(os.listdir(folder)) if folder else []
		except OSError:
			return found
		for name in names:
			path = os.path.join(folder, name, FILE)
			if not os.path.isfile(path):
				continue
			try:
				with open(path, encoding="utf-8") as f:
					found[name] = parse(f.read(), name, source, path)
				if source == OURS:
					skillsModule.hereWords(found[name])
			except (OSError, UnicodeDecodeError, ChainError) as e:
				debuglog.error("chain", f"The chain in {path} could not be read", e)
		return found

	def _statePath(self):
		return os.path.join(self.folder, STATE)

	def _load(self):
		with self._lock:
			if self._chains is None:
				ours = self._read(self.builtIn, OURS)
				yours = self._read(self.folder, YOURS)
				for slug, chain in yours.items():
					chain.replaces = slug in ours
				merged = dict(ours)
				merged.update(yours)
				try:
					with open(self._statePath(), encoding="utf-8") as f:
						self._off = set(json.load(f).get("off") or ())
				except (OSError, ValueError, AttributeError, TypeError):
					self._off = set()
				for slug, chain in merged.items():
					chain.on = slug not in self._off
				self._chains = merged
			return self._chains

	def reload(self):
		with self._lock:
			self._chains = None
			self._learned = None
		return self.all()

	def all(self):
		return sorted(self._load().values(), key=lambda chain: chain.name.lower())

	def get(self, slug):
		return self._load().get(slug)

	def problems(self, chain):
		recipes = self.recipes if self.recipes is not None else {link.recipe for link in chain.links}
		return check(chain, recipes, self.registry, self.abilities, self.skills)

	def usable(self, chain):
		return bool(chain.on) and not chain.scopeError and not self.problems(chain)

	def find(self, said):
		"""The chain a few words name, or None: by its name, its folder name, then by most of its name's words."""
		said = " ".join(str(said or "").lower().split()).strip(" .\"'")
		if not said:
			return None
		chains = self.all()
		for chain in chains:
			if chain.name.lower() == said or chain.slug == skillsModule.slugOf(said):
				return chain
		wanted = set(wordList(said))
		best, most = None, (0.0, 0)
		for chain in chains:
			named = set(wordList(chain.name)) | set(wordList(chain.slug.replace("-", " ")))
			shared = len(wanted & named)
			# Most of the chain's own name must be in the words; among equals the one named most fully.
			rank = (shared / max(1, len(set(wordList(chain.slug.replace("-", " "))))), shared)
			if shared and rank > most:
				best, most = chain, rank
		return best if best is not None and most[0] >= 0.5 else None

	def choose(self, request, where=None):
		"""(chain, the starting words the request has) for the chain file a request starts, or (None, ""): the one
		whose starting words fit best, among those that are on, have nothing wrong and fit where the user is. Plain
		code; no model. A chain is started only by two telling words or more, or by a phrase word for word."""
		words, plain = set(wordList(request)), skillsModule._plain(request)
		scored = []
		for chain in self._load().values():
			if not chain.when or not self.usable(chain):
				continue
			found, phrase = max(((hit(phrase, words, plain), phrase) for phrase in chain.when), default=(0.0, ""))
			if found < 2:
				continue
			if not allowed(chain, request) or inputs(chain, request)[1]:
				continue
			fit, specific = scopeModule.fits(chain.scope, where)
			if not fit:
				continue
			# Of two chains with the same starting words, the one that reads more from the request itself, and
			# found it there, is the one made for this request.
			scored.append((-specific, -found, -len(chain.inputs), 0 if chain.source == YOURS else 1, chain.name.lower(), chain, phrase))
		if not scored:
			return None, ""
		scored.sort(key=lambda item: item[:5])
		scored = [item[:2] + item[3:] for item in scored]
		debuglog.log("chain", f"Chain started by the words of {request!r}: {scored[0][4].slug} (\"{scored[0][5]}\").")
		return scored[0][4], scored[0][5]

	# Changing

	def _saveState(self):
		os.makedirs(self.folder, exist_ok=True)
		with open(self._statePath(), "w", encoding="utf-8") as f:
			json.dump({"off": sorted(self._off)}, f, indent=1)

	def setOn(self, slug, on):
		with self._lock:
			self._load()
			if on:
				self._off.discard(slug)
			else:
				self._off.add(slug)
			self._saveState()
			chain = self._chains.get(slug)
			if chain:
				chain.on = bool(on)
		self._changed()
		# Looked at again: whether the state file on the disk now says so.
		off = self.offOnDisk()
		return off is not None and (slug in off) != bool(on)

	def save(self, chain, replace=""):
		"""Keep a chain of the user's. A chain with the name of one of VisionClaw's own takes its place. Returns the
		saved Chain; raises ChainError where something is wrong with it."""
		problems = self.problems(chain)
		if problems:
			raise ChainError(" ".join(problems))
		with self._lock:
			chains = self._load()
			yours = [found for found in chains.values() if found.source == YOURS]
			slug = replace or chain.slug or skillsModule.slugOf(chain.name)
			if not replace:
				taken = chains.get(slug)
				if taken is not None and taken.source == YOURS:
					number = 2
					while chains.get(f"{slug}-{number}") is not None:
						number += 1
					slug = f"{slug}-{number}"
				if len(yours) >= MAX_CHAINS:
					raise ChainError(f"You have {len(yours)} chains, which is as many as VisionClaw keeps. Delete one first.")
			path = os.path.join(self.folder, slug, FILE)
			os.makedirs(os.path.dirname(path), exist_ok=True)
			chain.slug, chain.source, chain.path = slug, YOURS, path
			with open(path, "w", encoding="utf-8", newline="\n") as f:
				f.write(toText(chain))
			debuglog.log("chain", f"Saved the chain {slug} to {path}")
			self._chains = None
		self._changed()
		return self.get(slug)

	def remove(self, slug):
		"""Delete one of the user's chains. A built-in chain cannot be deleted, only turned off. Returns what
		happened, in words."""
		with self._lock:
			chain = self._load().get(slug)
			if chain is None:
				raise ChainError("There is no such chain.")
			if chain.source != YOURS:
				raise ChainError("This chain comes with VisionClaw. It can be turned off, but not deleted.")
			folder = os.path.dirname(chain.path)
			if os.path.dirname(os.path.abspath(folder)) != os.path.abspath(self.folder):
				raise ChainError("This chain is not in your chains folder.")
			shutil.rmtree(folder, ignore_errors=True)
			# Looked at again, not hoped for: the chain's file is what makes it a chain.
			if os.path.exists(chain.path):
				debuglog.log("chain", f"The chain {slug} could not be deleted: {chain.path} is still there")
				raise ChainError(
					f"Your chain {chain.name} could not be deleted: its file is still there. Close any program that has it "
					"open, and say it again.")
			debuglog.log("chain", f"Deleted the chain {slug}")
			self._chains = None
			ours = self.get(slug)
			left = " Some other files of it are still in its folder." if os.path.exists(folder) else ""
		self._changed()
		return (f"Your chain {chain.name} was deleted. VisionClaw's own chain of that name is used again.{left}"
			if ours is not None and ours.source != YOURS else f"Your chain {chain.name} was deleted.{left}")

	def _changed(self):
		if self.onChange is not None:
			try:
				self.onChange()
			except Exception as e:
				debuglog.error("chain", "What follows a change of the chains failed", e)

	def listText(self):
		"""The chains, as the user hears them."""
		every = self.all()
		if not every:
			return "VisionClaw has no chains."
		yours = sum(1 for chain in every if chain.source == YOURS)
		lines = [f"VisionClaw has {_count(len(every), 'chain')}, {yours} of them yours. A chain does several small steps in "
			"order for one request, and each step that changes something asks you first."]
		for number, chain in enumerate(sorted(every, key=lambda found: (found.source != YOURS, found.name.lower())), 1):
			marks = (["yours"] if chain.source == YOURS else []) + ([] if chain.on else ["off"])
			if chain.on and self.problems(chain):
				marks.append("not used, something is wrong with it")
			lines.append(f"{number}. {chain.name}" + (f" ({'; '.join(marks)})" if marks else "")
				+ (f": {chain.description}" if chain.description else ""))
		lines.append("To hear what one does, say: what does the chain, and its name. To run one, say: run the chain, and its name.")
		return "\n".join(lines)


def allowed(chain, request):
	"""Whether a chain may start for these words at all. A chain that reads VisionClaw's own log or corrects its own
	code starts only where the user's own words ask for exactly that (claw/diagnose.py): never by itself."""
	if not any(link.recipe in _OWN_BUGS for link in chain.links):
		return True
	if _OWN_CODE.search(str(request or "")):
		return True
	try:
		from . import diagnose
		return diagnose.wish(request) is not None
	except Exception:
		return False


_OWN_CODE = re.compile(
	r"\b(?:your|visionclaw'?s)\s+own\s+(?:code|bugs?|log|logs|errors?|mistakes?|faults?)\b"
	r"|\b(?:fix|correct|repair|debug|diagnose)\s+yourself\b", re.IGNORECASE)


# --- What the user's words ask about chains ---

RUN, INFO, MAKE, MANAGE = "run", "info", "make", "manage"
JOBS = {INFO: "chain_info", MAKE: "add_chain", MANAGE: "manage_chain"}
_POLITE = r"(?:(?:please|hey|ok|okay|so|now|can you|could you|would you|will you|i want you to|i'd like you to|i want to|i'd like to|let's|visionclaw)[\s,]+)*"
# Chains that are no chains of VisionClaw's, and a question about how something is done.
_NOT_OURS = re.compile(
	r"\b(bike|bicycle|key ?chains?|necklace|bracelet|food chain|supply chain|chain ?saws?|block ?chain|chain reaction|"
	r"chain of command|daisy[- ]chain|chain stores?|chain ?mail|chain letters?|chain of events|markov|chain link fence|"
	r"chain(?:ing|ed)?\s+(?:commands|cmdlets|pipes|methods|calls|functions|promises))\b|^\W*" + _POLITE
	+ r"how (?:do|can|would|should|could|to|long|many links)\b", re.IGNORECASE)
_MAKE = re.compile(
	r"^\W*" + _POLITE + r"(?:make|create|build|set up|save|add|write|define)\s+(?:me\s+)?(?:an?\s+|the\s+)?(?:new\s+)?(?:skill\s+)?chain\b"
	r"(?:\s+(?:called|named)\s+[\"']?(?P<name>[^:,.\"']{1,60}?)[\"']?(?=\s*(?:[:,.]|\bthat\b|\bwhich\b|\bto\b|$)))?"
	r"\s*(?:[:,.-]\s*|\s+(?:that|which|to|for|so that it)\b\s*)?(?P<rest>.*)$", re.IGNORECASE | re.DOTALL)
_MANAGE = re.compile(
	r"^\W*" + _POLITE + r"(?P<verb>turn off|switch off|disable|stop using|turn on|switch on|enable|start using|delete|remove|erase|get rid of)\s+"
	r"(?:the\s+|my\s+|your\s+|that\s+)?chain\b\s*(?:called\s+|named\s+)?(?P<name>.*)$", re.IGNORECASE | re.DOTALL)
_RUN = re.compile(
	r"^\W*" + _POLITE + r"(?:run|start|use|do|follow|go through|carry out|begin|launch|try)\s+(?:the\s+|your\s+|my\s+|that\s+)?chain\b\s*"
	r"(?:called\s+|named\s+)?(?P<name>.*)$", re.IGNORECASE | re.DOTALL)
_SHOW = re.compile(
	r"^\W*" + _POLITE + r"(?:tell me\s+|say\s+)?(?:what(?:\s+does|\s+is|'s)?|explain|describe|show(?: me)?|read(?: me)?|tell me about|how does)\s+"
	r"(?:the\s+|your\s+|my\s+)chain\b\s*(?:called\s+|named\s+)?(?P<name>.*?)(?:\s+(?:does|do|work|works|is for|to me|for me))*\W*$",
	re.IGNORECASE | re.DOTALL)
_LIST = re.compile(
	r"^\W*" + _POLITE + r"(?:(?:what|which)\s+(?:skill\s+)?chains\b|(?:list|show(?: me)?|read(?: me)?|tell me|say)\s+(?:all\s+)?(?:the\s+|your\s+|my\s+)?"
	r"(?:skill\s+)?chains\b|how many (?:skill\s+)?chains\b|open (?:the\s+|my\s+)?chains (?:folder|window)\b|(?:do you have|have you got) (?:any\s+)?(?:skill\s+)?chains\b)",
	re.IGNORECASE)
_OFF = re.compile(r"\b(turn off|switch off|disable|stop using)\b", re.IGNORECASE)
_ON = re.compile(r"\b(turn on|switch on|enable|start using)\b", re.IGNORECASE)


def wish(request):
	"""What a request asks about VisionClaw's chains, read from the user's own words by plain code, or None:
	{"do": RUN, INFO, MAKE or MANAGE; "name": the words that name a chain, or ""; "rest": for MAKE, what the chain
	is to do, and for RUN, what follows the chain's name; "action": for MANAGE, "turn off", "turn on" or "delete"}.
	Kept narrow: a chain that is no chain of VisionClaw's, and a question about how something is done, are None."""
	text = " ".join(str(request or "").split())
	if not re.search(r"\bchains?\b", text, re.IGNORECASE) or _NOT_OURS.search(text):
		return None
	hit = _MAKE.match(text)
	if hit:
		return {"do": MAKE, "name": " ".join((hit.group("name") or "").split()), "rest": hit.group("rest").strip(), "action": ""}
	hit = _MANAGE.match(text)
	if hit:
		verb = hit.group("verb").lower()
		action = "turn off" if _OFF.search(verb) else "turn on" if _ON.search(verb) else "delete"
		return {"do": MANAGE, "name": hit.group("name").strip(" .!?\"'"), "rest": "", "action": action}
	hit = _RUN.match(text)
	if hit and hit.group("name").strip():
		return {"do": RUN, "name": hit.group("name").strip(" .!?\"'"), "rest": "", "action": ""}
	if _LIST.match(text):
		return {"do": INFO, "name": "", "rest": "", "action": ""}
	hit = _SHOW.match(text)
	if hit and hit.group("name").strip():
		return {"do": INFO, "name": hit.group("name").strip(" .!?\"'"), "rest": "", "action": ""}
	return None


def jobOf(request):
	"""The job (a recipe of claw/planner.py) for a request about chains, or None; running a chain is no job of its
	own: the orchestrator runs it."""
	found = wish(request)
	return JOBS.get(found["do"]) if found else None


def named(lib, words):
	"""(the chain the words after "run the chain" name, what follows its name) or (None, ""). A chain whose name the
	words begin with is the one, the longest name first, and what follows it is what it is run for; else the chain
	most of whose name is in the words, with nothing following."""
	text = " ".join(str(words or "").split())
	low = text.lower()
	best = None
	for chain in lib.all():
		for name in (chain.name.lower(), chain.slug.replace("-", " ")):
			if name and low.startswith(name) and (len(low) == len(name) or not low[len(name)].isalnum()):
				if best is None or len(name) > best[1]:
					best = (chain, len(name))
	if best is not None:
		return best[0], text[best[1]:].strip(" ,.:;")
	lead = re.match(r"^(?:for|to|that|which|called|named)\s+", text, re.IGNORECASE)
	found = lib.find(text[lead.end():] if lead else text)
	return (found, "") if found is not None else (None, "")


def fromWords(wished, registry, facts=None):
	"""A chain made in the user's own words ("make a chain that checks the recycle bin, then reads the system tray"):
	every thing the words name becomes a link, by plain code alone. Only things whose job the words say for certain
	are kept; a thing plain code cannot read is named in the error, and nothing is saved. Returns the Chain, not
	saved yet. Raises ChainError with a plain sentence."""
	from . import planner
	rest = " ".join(str(wished.get("rest") or "").split()).rstrip(".!")
	rest = re.sub(r"^(?:that|which|to|so that it|for)\b\s*", "", rest, flags=re.IGNORECASE)
	if not rest:
		raise ChainError("Say what the chain should do, one thing after the other, as in: make a chain that checks the "
			"recycle bin, then reads the system tray.")
	# A thing told in the third person is said as it would be asked: "checks the recycle bin" is "check the recycle bin".
	things = [imperative(thing) for thing in _things(rest)]
	if len(things) < 2:
		raise ChainError("A chain has two steps or more. Say the steps one after the other, with then between them.")
	if len(things) > MAX_LINKS:
		raise ChainError(f"That is {len(things)} steps, and a chain has at most {MAX_LINKS}. Leave some out, or make two chains.")
	available = planner.available(registry)
	links, unknown = [], []
	before = None
	for number, thing in enumerate(things, 1):
		recipe = planner.decided(thing, registry, before, facts)
		if recipe is None:
			guess = planner.hint(thing, before)
			strong = planner.strongly(thing, before)
			recipe = guess if guess in available and guess in strong and guess != planner.OTHER else None
		if recipe is None or recipe in _OWN_BUGS:
			unknown.append(thing)
			continue
		link = Link(f"step{number}", "", recipe, thing)
		link.words = thing
		links.append(link)
		before = recipe
	if unknown:
		raise ChainError("VisionClaw could not tell for certain which of its jobs does this: " + "; ".join(unknown)
			+ ". Say it the way you would ask for it alone. Nothing was saved.")
	name = wished.get("name") or " ".join(things[0].split()[:5]).capitalize() + " and more"
	chain = Chain(name, links, "", YOURS)
	chain.when = (name.lower(),)
	chain.description = "Made in your own words: " + "; then ".join(things) + "."
	return chain


_THIRD = re.compile(r"^(?P<verb>[a-z]+?)(?P<end>ies|sses|shes|ches|xes|oes|s)\b(?P<rest>.*)$", re.IGNORECASE)
_NOT_VERBS = frozenset(("this", "its", "is", "was", "has", "does", "yes", "always", "sometimes", "windows", "press", "pass", "access", "focus"))


def imperative(thing):
	"""A thing said in the third person, said as a request: "checks the recycle bin" is "check the recycle bin",
	"tells me the time" is "tell me the time". Words that only look like it are left as they are."""
	text = " ".join(str(thing or "").split())
	hit = _THIRD.match(text)
	if not hit or text.split()[0].lower() in _NOT_VERBS:
		return text
	verb, end = hit.group("verb"), hit.group("end").lower()
	if end == "ies":
		verb += "y"
	elif end in ("sses", "shes", "ches", "xes", "oes"):
		verb += end[:-2]
	return verb + hit.group("rest")


_THEN = re.compile(r"\s*(?:[,;]\s*)?\b(?:and then|then|after that|afterwards|and finally|finally|and lastly|lastly)\b,?\s*|\s*;\s*", re.IGNORECASE)
_AND_VERB = re.compile(r"\s*,?\s+and\s+(?=[a-z]+s\b)", re.IGNORECASE)


def _things(rest):
	"""The things a made chain is to do, split at "then", ";" and commas, by plain rules."""
	found = []
	for chunk in _THEN.split(rest):
		for piece in re.split(r"\s*,\s*(?:and\s+)?", chunk or ""):
			for part in _AND_VERB.split(piece or ""):
				part = part.strip(" .")
				if part:
					found.append(part)
	return found
