# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - skills: short instruction files, after SmallClaw's SKILL.md, that teach VisionClaw how and when
# to do a kind of job the way a blind person needs it done. A skill is a folder with one SKILL.md in it:
#
#   ---
#   name: Describe a photo
#   description: what the skill is for, in one line
#   when: photo, picture, selfie            the words that start it, separated by commas
#   uses: describe                          the recipes it is for (planner.RECIPES), separated by commas; chat (CHAT)
#                                           for a skill of the VisionClaw chat's own, whose sentences only its model reads
#   instead of: another-skill               optional: skills that are not used when this one is, by folder name
#   log: errors, objects                    optional: what the skill wants from NVDA's own log (LOG_KINDS), given with
#                                           its sentences where NVDA logged it in the last minutes (claw/skilllog.py)
#   lands: told                             where the job leaves the user (LANDS): stay (it only looks, and must not
#                                           move the focus), moved (told where they are when the focus moved), told
#                                           (always told where they are at the end); checked by claw/landing.py
#   type: read                              the kind of job (claw/scope.py TYPES); every skill of VisionClaw's has one
#   app type: browser                       optional, and so are app, window, control, class and role: where the skill
#                                           applies (claw/scope.py). A skill is left out where one of these lines
#                                           contradicts what is known about where the user is, and among the skills
#                                           the words start, the one that says most about the place comes first.
#                                           These lines narrow; they never start a skill.
#   needs tools: grep                       optional: command-line tools the skill cannot do without (requirements)
#   risk: read                              optional: read (its jobs only look) or change; checked against its jobs
#   confirm: always                         optional: always (every change is asked about while this skill is used,
#                                           whatever the settings say) or changes (as the settings say; the default)
#   gives: files                            optional, for chains of skills (claw/skillchain.py): what it hands on,
#   takes: files                            and what it is handed, by name; works with: skills that help it;
#   works with: another-skill               after: and before: skills whose step comes before or after its own;
#   guards: no secrets, no buying           guards: rules that plain code checks before a step it guides is done
#   verifies: change_setting                (GUARD_NAMES); verifies: the jobs whose result it has checked, and
#   check: numbers                          check: how (CHECKS). A guard can only forbid, a check can only judge.
#   steps:                                  optional: a fixed list of recipes, each with the words it is given
#   - where_am_i
#   - describe: say what this window shows
#   ---
#   Plain sentences that say how the job is done well.
#
# Plain code chooses the skill, by its words (choose); no model is asked which skill fits. The chosen skill's
# sentences are given, clipped, to the models where they write: the forms of its recipes' steps, the question
# put to the vision model, the add-on the coder writes, and the answer the user hears. A skill with steps is a
# plan of the user's own, or one VisionClaw ships: when the request has one of its starting phrases word for
# word, its steps are run as they are, each one a proven recipe, and no model plans anything.
#
# VisionClaw comes with its own skills (the folder skills next to this file); the user's are kept in
# VisionClaw's data folder, where they survive updates. A skill of the user's with the name of one of
# VisionClaw's takes its place, so a built-in skill is changed by saving a copy, and put back by deleting that
# copy. Any skill can be turned off. A skill is text, never code: it can only say how the tools are used, and
# every tool still asks before it changes anything. No NVDA dependencies.

import json
import os
import re
import shutil
import threading

from . import debuglog, host, reading, scope as scopeModule
from .llm import CUT, clip
from .memory import wordList

FILE = "SKILL.md"
BUILT_IN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "skills")
STATE = "skills.json"
YOURS, OURS = "yours", "built-in"
# A skill VisionClaw wrote by itself, from a request that went well more than once (claw/curator.py; docs/skillschain.md,
# Part 11). Learned skills are a layer of their own, in the folder "learned" inside the user's skills folder: below the
# user's own skills and VisionClaw's own, never in place of either. A learned skill is not chosen by starting words: it
# is used only where the request is, word for word, one of the requests it was learned from (Skills.learnedFor).
LEARNED = "learned"
LEARNED_FOLDER = "learned"
# How many of the user's requests a learned skill keeps, each whole.
MAX_SAID = 6
README = "README.md"
README_TEXT = """# Your VisionClaw skills

Each skill is a folder in this folder, with one file in it called SKILL.md. The easiest way to make, change,
turn off or delete a skill is the skills window: press NVDA+Alt+I. You can also ask VisionClaw in words, for
instance to make a new skill, to list the skills, or to delete one.

A SKILL.md file is plain text. It starts with a few lines between two lines of three dashes:

    ---
    name: the name of the skill
    description: what it is for, in one line
    when: the words in a request that start it, separated by commas
    uses: the jobs it is for, separated by commas; leave this line out for every job
    ---
    Then, in plain sentences, what VisionClaw should do or keep to for this kind of job.

A skill may also say where it applies, each on a line of its own between the dashes; leave them all out and it
applies everywhere:

    app type: the kinds of program it is for, such as browser or text editor
    app: the programs it is for, by the names NVDA reports, such as notepad
    window: dialog, main window, menu, a window class, or a title with a star in it
    control: the kinds of control it is for, such as combo box or edit field
    class: the classes of control it is for
    role: NVDA's roles it is for, such as COMBOBOX
    needs tools: command-line tools it cannot do without, such as grep

A skill is started only by its words. Where it applies only leaves it out where it does not belong, and puts it
first where it does. The file SKILLS-BY-SCOPE.md in this folder, which VisionClaw writes again whenever the skills
change, lists every skill by where it applies; do not edit that file.

A skill is text, never a program. It can only tell VisionClaw how to work; VisionClaw still asks you before it
changes anything. Your skill with the same name as one of VisionClaw's own takes its place.
"""

NAME_CHARS = 60
DESCRIPTION_CHARS = 200
PHRASE_CHARS = 60
MAX_PHRASES = 16
MAX_STEPS = 6
STEP_WORDS_CHARS = 200
INSTRUCTION_CHARS = 1500
MAX_SKILLS = 300
# How much of a skill's sentences a model is given with a step, and with the answer.
GUIDE_CHARS = reading.MEASURED[reading.GUIDE]
# How many skills are used with one request, at most.
MAX_CHOSEN = 2

_FENCE = re.compile(r"^\s*---\s*$")
_KEY = re.compile(r"^([A-Za-z][\w -]*?)\s*:\s*(.*)$")
_STEP = re.compile(r"^\s*(?:[-*]|\d+[.)])\s*([a-z_]+)\s*(?::\s*(.*))?$")
_HEADING = re.compile(r"^\s*#+\s*(.+?)\s*$")
_ALIASES = {
	"triggers": "when", "trigger": "when", "keywords": "when", "trigger words": "when", "starts when": "when",
	"recipes": "uses", "recipe": "uses", "use": "uses", "for": "uses", "title": "name",
	"needs": "needs tools", "needs tool": "needs tools", "tools": "needs tools", "requires": "needs tools",
	"confirms": "confirm", "last-resort": "last resort"}
_ALIASES.update(scopeModule.ALIASES)
# The file plain code writes into the user's skills folder: every skill by where it applies.
INDEX = "SKILLS-BY-SCOPE.md"
# What a skill may say of its own risk, and of the questions asked while it is used.
RISKS = ("read", "change")
CONFIRMS = ("always", "changes")
# What a skill is, for a job: ready, or it needs a tool that is not on this computer and can be downloaded, or one
# that cannot.
READY, NEEDS_SETUP, BLOCKED = "ready", "needs setup", "blocked"
RUNGS = (1, 7)
# The group of the skills that are a last resort, wherever skills are shown in groups.
LAST_RESORT = "last resort"
# The rules a skill may name to guard the steps it guides in a chain (guards:), and the ways it may have a step's
# result checked (check:). Plain code has each rule (claw/skillchain.py): a skill stays text and names them only.
GUARD_NAMES = ("only looks", "no secrets", "no buying", "no deleting", "no power", "no downloads", "stay in program",
	"ask every change")
CHECKS = ("found", "numbers", "changed")
_TOOL_NAME = re.compile(r"^[a-z0-9][a-z0-9_.+-]{0,40}$")


class SkillError(Exception):
	"""A skill that cannot be read or saved. The message says why, in plain words."""


# What a skill may want from NVDA's own log (log: in SKILL.md), in the words a person uses for them. Plain code finds each
# in what NVDA logged in the last minutes (claw/skilllog.py); the owner asked on 2026-11-19 that every skill and system
# prompt be able to query NVDA's log.
LOG_KINDS = ("errors", "add-ons", "speech", "audio", "braille", "freezes", "session", "settings", "objects", "input help",
	"remote")


# Where a skill's job leaves the user (lands: in SKILL.md), checked at the end of the request by plain code
# (claw/landing.py). The owner said on 2026-11-19 that the user must never be "left in the middle of nowhere".
LANDS = ("stay", "moved", "told")

# The job of a skill of the VisionClaw chat's own (docs/PLAN-chatbot.md, Phase 6): its sentences are given only to the
# model that answers in the chat (chattools._skillLines, choose(chat=True)), never to a request of the Ask window, a step,
# a chain's link or the model that chooses a job. A skill that is for the chat and for recipes too is chosen for both.
CHAT = "chat"
# What the job is called where a skill is said in words or listed in the skills window.
CHAT_LABEL = "answering in the VisionClaw chat"


def logKinds(text):
	"""The kinds of a skill's log: line, in order, each once, lower case. Unknown kinds are kept, so check() names them."""
	parts = text if isinstance(text, (list, tuple)) else str(text or "").split(",")
	return tuple(dict.fromkeys(" ".join(str(part).split()).lower() for part in parts if str(part).strip()))


def hereWords(skill):
	"""What a skill or chain that comes with VisionClaw says, as it is true on this system. The words that call it (when) stay:
	a request is read the same way everywhere (host.asked)."""
	skill.name, skill.description = host.words(skill.name), host.words(skill.description)
	said = host.words(skill.instructions)
	if len(said) <= GUIDE_CHARS or len(skill.instructions) > GUIDE_CHARS:
		skill.instructions = said  # else it would be too long for a step; those are about PowerShell and the like, which Linux has not


class Skill:
	"""One skill. slug: its folder name. source: YOURS or OURS. on: whether it is used."""

	def __init__(self, name, description="", when=(), uses=(), steps=(), instructions="", slug="", source=YOURS,
			path="", instead=(), log=(), lands="", scope=None, needs=(), risk="", confirm="", lastResort=False, rung=0):
		self.name = " ".join(str(name or "").split())[:NAME_CHARS]
		self.description = " ".join(str(description or "").split())[:DESCRIPTION_CHARS]
		self.when = _phrases(when)
		self.uses = tuple(_names(uses))
		# The folder names of skills that say the opposite for the same words: where this one fits, they are not
		# used. A hand on the mouse is not helped by being told to use the keyboard instead.
		self.instead = tuple(slugOf(name) for name in _names(instead))
		# What the skill wants from NVDA's own log, by LOG_KINDS (claw/skilllog.py); nothing when it names nothing.
		self.log = logKinds(log)
		# Where the job leaves the user, by LANDS; "" says nothing, and the steps decide (claw/landing.py).
		self.lands = " ".join(str(lands or "").split()).lower()
		self.steps = tuple(
			(recipe, " ".join(str(words or "").split())[:STEP_WORDS_CHARS]) for recipe, words in steps)[:MAX_STEPS]
		self.instructions = str(instructions or "").strip()[:INSTRUCTION_CHARS]
		# Where it applies (claw/scope.py): its kind of job, and the lines that narrow it. Without lines: everywhere.
		self.scope = scope if scope is not None else scopeModule.Scope()
		# What could not be read of its scope lines, as a plain sentence; check() says it, and the skill is not used.
		self.scopeError = ""
		# The command-line tools it cannot do without, by their names (claw/toolpacks.py finds them).
		self.needs = tuple(dict.fromkeys(name for name in _names(needs) if name))
		self.risk = " ".join(str(risk or "").split()).lower()
		self.confirm = " ".join(str(confirm or "").split()).lower()
		# A last resort (docs/skillschain.md, Part 10): never chosen from its words alone.
		self.lastResort = bool(lastResort)
		self.rung = rung
		self.slug = slug or slugOf(self.name)
		self.source = source
		self.path = path
		self.on = True
		# Set by Skills when one of the user's skills takes the place of a built-in skill of the same name.
		self.replaces = False
		# For chains of skills (claw/skillchain.py), each from a line of its own: what it hands on and is handed, by
		# name; the skills that help it; those whose step comes before or after its own; the rules that guard the
		# steps it guides (GUARD_NAMES); the jobs whose result it has checked, and how (CHECKS).
		self.gives, self.takes, self.worksWith, self.after, self.before = (), (), (), (), ()
		self.guards, self.verifies, self.check = (), (), ""
		# For a skill VisionClaw learned by itself (LEARNED): the user's own requests it was learned from, each whole;
		# what it was learned from, in a few words; and the day it was written.
		self.said, self.evidence, self.made = (), "", ""

	def __repr__(self):
		return f"Skill({self.slug}, {self.source}, on={self.on})"


def slugOf(name):
	"""A folder name for a skill, from its name."""
	return re.sub(r"[^a-z0-9]+", "-", str(name or "").lower()).strip("-")[:50] or "skill"


def _phrases(value):
	if isinstance(value, str):
		value = value.split(",")
	found = []
	for phrase in value or ():
		phrase = " ".join(str(phrase).strip(" .;\"'").split()).lower()[:PHRASE_CHARS]
		if phrase and phrase not in found:
			found.append(phrase)
	return tuple(found[:MAX_PHRASES])


def _names(value):
	if isinstance(value, str):
		value = value.split(",")
	found = []
	for name in value or ():
		name = str(name).strip().lower().replace(" ", "_")
		if name and name not in found:
			found.append(name)
	return found


# --- SKILL.md ---

def parse(text, slug="", source=YOURS, path=""):
	"""A Skill from the text of a SKILL.md. Without the lines between --- at the top, a Markdown heading
	gives the name and the rest is the instructions."""
	lines = str(text or "").replace("\r\n", "\n").replace("\r", "\n").lstrip("﻿").split("\n")
	head, body = {}, lines
	if lines and _FENCE.match(lines[0]):
		end = next((i for i in range(1, len(lines)) if _FENCE.match(lines[i])), None)
		if end is None:
			raise SkillError("The lines at the top of the skill start with three dashes but never end with them.")
		head, body = _head(lines[1:end]), lines[end + 1:]
	if "name" not in head:
		for i, line in enumerate(body):
			if line.strip():
				heading = _HEADING.match(line)
				if heading:
					head["name"] = heading.group(1)
					body = body[i + 1:]
				break
	if not head.get("name"):
		raise SkillError("The skill has no name.")
	problem = ""
	try:
		where = scopeModule.checked(head)
	except scopeModule.ScopeError as e:
		# The skill is kept, so that the user is told what is wrong with it; check() says it, and it is not used.
		where, problem = scopeModule.Scope(), str(e)
	last = str(head.get("last resort", "")).strip().lower() in ("yes", "true", "on", "1")
	try:
		rung = int(str(head.get("rung", "") or 0).strip())
	except ValueError:
		rung = -1
	skill = Skill(
		head.get("name"), head.get("description", ""), head.get("when", ""), head.get("uses", ""),
		head.get("steps", ()), "\n".join(body).strip(), slug, source, path, head.get("instead of", head.get("instead", "")),
		head.get("log", ""), head.get("lands", ""), where, head.get("needs tools", ""), head.get("risk", ""),
		head.get("confirm", ""), last, rung)
	skill.scopeError = problem
	skill.gives = tuple(_names(head.get("gives", "")))
	skill.takes = tuple(_names(head.get("takes", "")))
	skill.worksWith = tuple(slugOf(name) for name in _names(head.get("works with", "")))
	skill.after = tuple(slugOf(name) for name in _names(head.get("after", "")))
	skill.before = tuple(slugOf(name) for name in _names(head.get("before", "")))
	skill.guards = tuple(dict.fromkeys(
		" ".join(str(rule).lower().split()) for rule in _listed(head.get("guards", "")) if str(rule).strip()))
	skill.verifies = tuple(_names(head.get("verifies", "")))
	skill.check = " ".join(str(head.get("check", "") or "").lower().split())
	skill.said = saidOf(head.get("said", ""))
	skill.evidence = " ".join(str(head.get("evidence", "") or "").split())
	skill.made = " ".join(str(head.get("made", "") or "").split())
	return skill


def saidOf(value):
	"""The requests a learned skill or chain was learned from, each whole, from its "said:" line: they stand one
	after the other with " | " between them, because a request may have commas of its own."""
	if isinstance(value, (list, tuple)):
		value = " | ".join(str(item) for item in value)
	found = []
	for item in str(value or "").split(" | "):
		item = " ".join(item.split())
		if item and item not in found:
			found.append(item)
	return tuple(found[:MAX_SAID])


def sameWords(first, second):
	"""Whether two requests are the same words: letters and digits alike, whatever the capitals and the punctuation."""
	return bool(_plain(first).strip()) and _plain(first) == _plain(second)


def _listed(value):
	return value if isinstance(value, (list, tuple)) else str(value or "").split(",")


def _head(lines):
	"""The lines between the dashes, as a dictionary. A key with nothing after it takes the indented or listed
	lines below it, as steps or as a list."""
	head, key = {}, None
	for line in lines:
		if not line.strip() or line.lstrip().startswith("#"):
			continue
		step = _STEP.match(line) if key else None
		if step and (line[:1] in " \t-*" or line.lstrip()[:1].isdigit()):
			if key == "steps":
				head.setdefault("steps", []).append((step.group(1), step.group(2) or ""))
			else:
				items = head.get(key) or []
				head[key] = (items if isinstance(items, list) else [items]) + [line.strip(" -*\t")]
			continue
		match = _KEY.match(line.strip())
		if not match:
			continue
		key = match.group(1).strip().lower()
		key = _ALIASES.get(key, key)
		value = match.group(2).strip().strip("\"'")
		if key == "steps":
			head["steps"] = []
		elif value.startswith("[") and value.endswith("]"):
			head[key] = [part.strip().strip("\"'") for part in value[1:-1].split(",")]
		else:
			head[key] = value
	return head


def toText(skill):
	"""The SKILL.md of a skill."""
	lines = ["---", f"name: {skill.name}"]
	if skill.description:
		lines.append(f"description: {skill.description}")
	lines.append(f"when: {', '.join(skill.when)}")
	if skill.uses:
		lines.append(f"uses: {', '.join(skill.uses)}")
	if skill.instead:
		lines.append(f"instead of: {', '.join(skill.instead)}")
	if skill.log:
		lines.append(f"log: {', '.join(skill.log)}")
	if skill.lands:
		lines.append(f"lands: {skill.lands}")
	lines += skill.scope.head()
	if skill.needs:
		lines.append(f"needs tools: {', '.join(skill.needs)}")
	if skill.risk:
		lines.append(f"risk: {skill.risk}")
	if skill.confirm:
		lines.append(f"confirm: {skill.confirm}")
	if skill.lastResort:
		lines += ["last resort: yes", f"rung: {skill.rung}"]
	for key, value in (("gives", skill.gives), ("takes", skill.takes), ("works with", skill.worksWith), ("after", skill.after),
			("before", skill.before), ("guards", skill.guards), ("verifies", skill.verifies)):
		if value:
			lines.append(f"{key}: {', '.join(value)}")
	if skill.check:
		lines.append(f"check: {skill.check}")
	if skill.source == LEARNED or skill.said:
		lines.append("learned: yes")
		if skill.said:
			lines.append("said: " + " | ".join(skill.said))
		if skill.evidence:
			lines.append(f"evidence: {skill.evidence}")
		if skill.made:
			lines.append(f"made: {skill.made}")
	if skill.steps:
		lines.append("steps:")
		lines += [f"- {recipe}: {words}" if words else f"- {recipe}" for recipe, words in skill.steps]
	lines += ["---", "", skill.instructions.strip(), ""]
	return "\n".join(lines)


def jobs(skill):
	"""Every job a skill names: those it is for and those of its steps, each once."""
	return tuple(dict.fromkeys(list(skill.uses) + [recipe for recipe, _words in skill.steps]))


def check(skill, recipes, looks=None):
	"""What is wrong with a skill, in plain sentences; empty when nothing is. recipes: the names of the recipes
	that can be used. looks(recipe): whether a job only looks and changes nothing, where that is known; a skill
	that says of itself that it only reads is then held against its jobs."""
	problems = []
	if not skill.name:
		problems.append("It has no name.")
	if not skill.when:
		problems.append("It has no words that start it.")
	for phrase in skill.when:
		if not wordList(phrase):
			problems.append(
				f"The words \"{phrase}\" are too common to tell this skill apart. Give words that name what it is about.")
	for name in skill.uses:
		if name not in recipes and name != CHAT:
			problems.append(f"It is for \"{name}\", which is not something VisionClaw can do.")
	for recipe, _words in skill.steps:
		if recipe not in recipes:
			problems.append(f"One of its steps is \"{recipe}\", which is not something VisionClaw can do.")
	if not skill.instructions and not skill.steps:
		problems.append("It says nothing about how the job is done, and it has no steps.")
	for kind in skill.log:
		if kind not in LOG_KINDS:
			problems.append(f"It asks NVDA's log for \"{kind}\", which VisionClaw does not read there. It can ask for: "
				+ ", ".join(LOG_KINDS) + ".")
	if skill.lands and skill.lands not in LANDS:
		problems.append(f"It says it lands \"{skill.lands}\", which VisionClaw does not know. It can say: " + ", ".join(LANDS) + ".")
	if skill.scopeError:
		problems.append("Where it applies could not be read. " + skill.scopeError)
	for name in skill.needs:
		if not _TOOL_NAME.match(name):
			problems.append(f"It needs the tool \"{name}\", which is not the plain name of a command-line tool.")
	if skill.risk and skill.risk not in RISKS:
		problems.append(f"It says its risk is \"{skill.risk}\", which VisionClaw does not know. It can say: " + ", ".join(RISKS) + ".")
	if skill.risk == "read" and looks is not None:
		changing = [name for name in jobs(skill) if name in recipes and not looks(name)]
		if changing:
			problems.append("It says that it only reads, but it is for \"" + "\", \"".join(changing)
				+ "\", which can change something. Say risk: change, or take those jobs out.")
	if skill.confirm and skill.confirm not in CONFIRMS:
		problems.append(f"It says confirm \"{skill.confirm}\", which VisionClaw does not know. It can say: " + ", ".join(CONFIRMS) + ".")
	if skill.lastResort and not RUNGS[0] <= skill.rung <= RUNGS[1]:
		problems.append(f"It is a last resort, so it must say its rung, a number from {RUNGS[0]} to {RUNGS[1]}.")
	if skill.rung and not skill.lastResort:
		problems.append("It names a rung, which only a skill that says last resort: yes has.")
	for rule in skill.guards:
		if rule not in GUARD_NAMES:
			problems.append(f"It guards with \"{rule}\", which is no rule VisionClaw has. It can say: " + ", ".join(GUARD_NAMES) + ".")
	for name in skill.verifies:
		if name not in recipes:
			problems.append(f"It checks \"{name}\", which is not something VisionClaw can do.")
	if skill.check and skill.check not in CHECKS:
		problems.append(f"It checks by \"{skill.check}\", which VisionClaw does not know. It can say: " + ", ".join(CHECKS) + ".")
	for name in skill.gives + skill.takes:
		if not re.match(r"^[a-z][a-z0-9_]{0,39}$", name):
			problems.append(f"It hands on or takes \"{name}\", which is no name for that: a letter, then letters, digits or underscores.")
	return problems


# --- Choosing ---

def _plain(text):
	return " " + re.sub(r"[^a-z0-9']+", " ", str(text or "").lower()).strip() + " "


def _hit(phrase, request, words, plain):
	"""How well one starting phrase fits a request: 0 when it does not. A phrase of one word fits a request
	with that word in any form ("photos" for "photo"). A phrase of several words fits where it is word for word,
	or, when two or more of its words tell what it is about, where all of those are, in any order. A phrase
	whose only telling word is an everyday one ("can't read", "new to nvda") must be there word for word,
	or it would start the skill for every request with that word. Longer phrases fit better."""
	telling = set(wordList(phrase))
	if not telling:
		return 0.0
	if _plain(phrase) in plain:
		return len(phrase.split()) + 0.5
	if (len(telling) >= 2 or len(phrase.split()) == 1) and telling <= words:
		return float(len(telling))
	return 0.0


def score(skill, request):
	words, plain = set(wordList(request)), _plain(request)
	return max((_hit(phrase, request, words, plain) for phrase in skill.when), default=0.0)


def exact(skill, request):
	"""Whether the request has one of the skill's starting phrases word for word."""
	plain = _plain(request)
	return any(wordList(phrase) and _plain(phrase) in plain for phrase in skill.when)


def applies(skill, recipe):
	"""Whether a skill speaks about a step of this recipe. A step a model planned itself (recipe None) is
	told every chosen skill."""
	return recipe is None or not skill.uses or recipe in skill.uses


def guide(chosen, recipe=None, chars=GUIDE_CHARS, anyRecipe=None):
	"""The sentences of the chosen skills that are about a step of this recipe, for a model to follow; "" when
	none are. anyRecipe: a set of recipes, for the answer, which is about all the steps."""
	texts = []
	for skill in chosen or ():
		fits = (any(applies(skill, r) for r in anyRecipe) if anyRecipe is not None else applies(skill, recipe))
		if fits and skill.instructions:
			texts.append(f"Follow the skill \"{skill.name}\": " + " ".join(skill.instructions.split()))
	if not texts:
		return ""
	share = max(120, chars // len(texts))
	return "\n".join(clip(text, share).replace(CUT, "") for text in texts)


# What, besides a skill's starting phrase, asks for something of its own: a question or a thing to do.
_MORE = re.compile(
	r"\b(how|what|which|where|why|who|when|can you|could you|please|help me|i want|i need|open|close|print|send|save|"
	r"click|type|read|find|turn|set|make|delete|go|switch"
	# "is the windows update service started" asks about the service of that name, not for the steps of looking
	# after Windows updates (found by tests/eval/requests-ps2.json, 2026-11-20).
	r"|service|services"
	# "Install the printer driver" would have pressed Control+P (found by tests/eval/requests-tools-held2.json, 2026-12-23).
	r"|install|uninstall|remove|update)\b", re.IGNORECASE)


def planned(chosen, request):
	"""The skill whose steps are run as they are, or None: one with steps, whose starting phrase is in the
	request word for word, and nothing more is asked besides it. "I'm lost, how do I print this" asks how to print,
	not for the steps of getting one's bearings (measured on the held-out set on 2026-11-18)."""
	for skill in chosen or ():
		if skill.steps and exact(skill, request) and not _asksMore(skill, request):
			return skill
	return None


def _asksMore(skill, request):
	"""Whether the request, without the skill's starting phrase, still asks something of its own."""
	plain = _plain(request)
	for phrase in skill.when:
		said = _plain(phrase)
		if wordList(phrase) and said in plain:
			rest = " ".join(plain.replace(said, " ", 1).split())
			return len(wordList(rest)) >= 2 and bool(_MORE.search(rest))
	return False


ADDON_JOBS = frozenset(("write_addon", "fix_addon"))


def addonGuide(lib, purpose):
	"""The sentences of the skills about writing add-ons that fit what an add-on is for; "" when none do or
	there are no skills. For the coder when there is no step to take them from, as when VisionClaw corrects an
	add-on by itself. Never raises: a skill only helps."""
	if lib is None:
		return ""
	try:
		return guide(lib.choose(purpose), anyRecipe=ADDON_JOBS)
	except Exception as e:
		debuglog.error("skills", "The skills for an add-on could not be chosen", e)
		return ""


def stepGuide(task):
	"""The skill sentences for the step a task is on; "" when there are none."""
	try:
		return task.steps[task.current].guide or ""
	except (AttributeError, IndexError, TypeError):
		return ""


# --- The skills on this computer ---

class Skills:
	"""VisionClaw's own skills and the user's. folder: the user's skills; builtIn: VisionClaw's own."""

	# choose() takes where the user is (claw/scope.py); a stand-in without this is asked the older way.
	scoped = True

	def __init__(self, folder, builtIn=BUILT_IN, recipes=None, tools=None, looks=None):
		self.folder = folder
		self.builtIn = builtIn
		# The names of the recipes that can be used; a skill for anything else is not used.
		self.recipes = recipes
		# What finds a command-line tool on this computer: anything with resolve(name), as claw/toolpacks.Tools has,
		# or something to call that gives it. Without it nothing is known about tools, and every skill counts as ready.
		self.tools = tools
		# looks(recipe): whether a job only looks, where the add-on knows its tools; for a skill's risk: line.
		self.looks = looks
		# What opens the gate for a last-resort skill (docs/skillschain.md, Part 10); nothing does yet.
		self.lastResort = None
		# Called with nothing when the skills changed, so that the file of skills by where they apply is written again.
		self.onChange = None
		self._lock = threading.RLock()
		self._skills = None
		self._off = None
		self._learned = None

	# The skills VisionClaw learned by itself: a layer of their own, below the user's and VisionClaw's own.

	@property
	def learnedFolder(self):
		return os.path.join(self.folder, LEARNED_FOLDER)

	def learned(self):
		"""Every learned skill, in order of its name. Read from the files, so one the user changed or deleted by hand
		is as they left it."""
		with self._lock:
			if self._learned is None:
				self._load()
				found = self._read(self.learnedFolder, LEARNED)
				for slug, skill in found.items():
					skill.on = (LEARNED_FOLDER + "/" + slug) not in self._off
				self._learned = found
			return sorted(self._learned.values(), key=lambda s: s.name.lower())

	def getLearned(self, slug):
		self.learned()
		return self._learned.get(slug)

	def learnedFor(self, request, where=None):
		"""The learned skill for a request, or None: one that is on, has nothing wrong, fits where the user is, and
		was learned from these very words. Never one whose words a skill of the user's or of VisionClaw's own has
		word for word and with steps: those come first (planned)."""
		for skill in self.learned():
			if not skill.on or not skill.steps or not any(sameWords(said, request) for said in skill.said):
				continue
			if self.recipes is not None and check(skill, self.recipes, self.looks):
				continue
			if not scopeModule.fits(skill.scope, where)[0]:
				continue
			return skill
		return None

	def saveLearned(self, skill):
		"""Keep a skill VisionClaw learned by itself, in the learned folder. Returns the saved Skill; raises
		SkillError where something is wrong with it, so that nothing that would not pass for the user's own is kept."""
		problems = check(skill, self.recipes, self.looks) if self.recipes is not None else []
		if problems:
			raise SkillError(" ".join(problems))
		with self._lock:
			self.learned()
			slug, number = skill.slug or slugOf(skill.name), 2
			base = slug
			while slug in self._learned:
				slug, number = f"{base}-{number}", number + 1
			path = os.path.join(self.learnedFolder, slug, FILE)
			os.makedirs(os.path.dirname(path), exist_ok=True)
			skill.slug, skill.source, skill.path = slug, LEARNED, path
			with open(path, "w", encoding="utf-8", newline="\n") as f:
				f.write(toText(skill))
			debuglog.log("skills", f"Kept the learned skill {slug} in {path}")
			self._learned = None
		self._changed()
		return self.getLearned(slug)

	def removeLearned(self, slug):
		"""Delete a learned skill. Only a folder inside the learned folder is deleted. Looked at again: returns True
		where its folder is gone from the disk, False where it is still there, and None where there was none to delete."""
		with self._lock:
			skill = self.getLearned(slug)
			if skill is None:
				return None
			folder = os.path.dirname(skill.path)
			if os.path.dirname(os.path.abspath(folder)) != os.path.abspath(self.learnedFolder):
				return None
			shutil.rmtree(folder, ignore_errors=True)
			self._learned = None
			gone = not os.path.isdir(folder)
			debuglog.log("skills", f"Deleted the learned skill {slug}" if gone else f"The learned skill {slug} is still in {folder}")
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
		"""Turn a learned skill off or on; off is how one that went badly is set aside, never deleted. Looked at again:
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
		"""Make a learned skill the user's own: a copy among their skills, started by the words it was learned from,
		and the learned one deleted. Returns the saved Skill."""
		skill = self.getLearned(slug)
		if skill is None:
			raise SkillError("There is no such learned skill.")
		mine = Skill(
			skill.name, skill.description, [said.lower() for said in skill.said] or skill.when, skill.uses, skill.steps,
			skill.instructions or "Kept from a skill VisionClaw learned by itself.", "", YOURS, "", skill.instead, skill.log,
			skill.lands, skill.scope, skill.needs, skill.risk, skill.confirm)
		saved = self.save(mine)
		self.removeLearned(slug)
		return saved

	# Loading

	def _read(self, folder, source):
		found = {}
		try:
			names = sorted(os.listdir(folder))
		except OSError:
			return found
		for name in names:
			path = os.path.join(folder, name, FILE)
			if not os.path.isfile(path):
				continue
			try:
				with open(path, encoding="utf-8") as f:
					skill = parse(f.read(), name, source, path)
				if source == OURS:
					hereWords(skill)
			except (OSError, UnicodeDecodeError, SkillError) as e:
				debuglog.error("skills", f"The skill in {path} could not be read", e)
				continue
			found[name] = skill
		return found

	def _statePath(self):
		return os.path.join(self.folder, STATE)

	def prepare(self):
		"""Make the user's skills folder, with a file that says how a skill is written, and return its path."""
		os.makedirs(self.folder, exist_ok=True)
		readme = os.path.join(self.folder, README)
		if not os.path.exists(readme):
			try:
				with open(readme, "w", encoding="utf-8") as f:
					f.write(README_TEXT)
			except OSError as e:
				debuglog.error("skills", "The note on writing skills could not be written", e)
		return self.folder

	def _load(self):
		with self._lock:
			if self._skills is None:
				ours = self._read(self.builtIn, OURS)
				yours = self._read(self.folder, YOURS)
				for slug, skill in yours.items():
					skill.replaces = slug in ours
				merged = dict(ours)
				merged.update(yours)
				try:
					with open(self._statePath(), encoding="utf-8") as f:
						self._off = set(json.load(f).get("off") or ())
				except (OSError, ValueError, AttributeError):
					self._off = set()
				for slug, skill in merged.items():
					skill.on = slug not in self._off
				self._skills = merged
			return self._skills

	def reload(self):
		with self._lock:
			self._skills = None
			self._learned = None
		return self.all()

	def all(self):
		"""Every skill, in order of its name. The learned ones are not among them (learned)."""
		return sorted(self._load().values(), key=lambda s: s.name.lower())

	def get(self, slug):
		return self._load().get(slug)

	def builtInCopy(self, slug):
		"""VisionClaw's own skill of this folder name, even when one of the user's takes its place."""
		return self._read(self.builtIn, OURS).get(slug)

	def find(self, said):
		"""The skill a few words name, or None: by its name, then by its folder name, then by most shared words."""
		said = " ".join(str(said or "").lower().split()).strip(" .\"'")
		if not said:
			return None
		skills = self.all()
		for skill in skills:
			if skill.name.lower() == said or skill.slug == slugOf(said):
				return skill
		for skill in skills:
			if said in skill.name.lower():
				return skill
		wanted = set(wordList(said))
		best, most = None, 0
		for skill in skills:
			shared = len(wanted & set(wordList(skill.name)))
			if shared > most:
				best, most = skill, shared
		return best if most and most * 2 >= len(wanted) else None

	def problems(self, skill):
		"""What is wrong with a skill, in plain sentences, with everything this computer knows."""
		return check(skill, self.recipes if self.recipes is not None else set(jobs(skill)), self.looks)

	def usable(self, skill):
		if not skill.on or skill.scopeError:
			return False
		return self.recipes is None or not check(skill, self.recipes, self.looks)

	def requirements(self, skill):
		"""(READY, NEEDS_SETUP or BLOCKED, the tools that are not here). A skill is ready where every tool it
		needs is on this computer; it needs setup where what is missing can be downloaded after a question
		(claw/toolpacks.py); it is blocked where a missing tool is in no pack VisionClaw may download. Where
		nothing can look for tools, a skill counts as ready."""
		if not skill.needs or self.tools is None:
			return READY, ()
		missing = []
		finder = self.tools() if callable(self.tools) else self.tools
		for name in skill.needs:
			try:
				found = finder.resolve(name)
			except Exception as e:
				debuglog.error("skills", f"The tool {name} could not be looked for", e)
				found = None
			if found is None:
				missing.append(name)
		if not missing:
			return READY, ()
		from . import toolpacks
		blocked = any(toolpacks.packOf(name) is None for name in missing)
		return (BLOCKED if blocked else NEEDS_SETUP), tuple(missing)

	def fitting(self, where=None, onlyUsable=True):
		"""[(skill, how specific its fit is)] for every skill whose scope fits where the user is."""
		found = []
		for skill in self._load().values():
			if onlyUsable and not self.usable(skill):
				continue
			fit, specific = scopeModule.fits(skill.scope, where)
			if fit:
				found.append((skill, specific))
		return found

	def choose(self, request, limit=MAX_CHOSEN, where=None, chat=False):
		"""The skills that fit a request, best first, by their starting words. Plain code; no model. chat: for the
		VisionClaw chat's model, which also gets the chat's own skills (CHAT); everywhere else they are passed over.
		where: where the user is (claw/scope.py), or None where that is not known. A skill whose scope contradicts
		a known fact is left out; among those the words start, the one whose scope says most about the place comes
		first, then the better words, then the user's own. Without where, nothing is left out and the order is by
		the words alone. A scope never starts a skill: only its words do."""
		scored, left = [], []
		for skill in self._load().values():
			if not self.usable(skill):
				continue
			if chatOnly(skill) and not chat:
				continue
			# A last resort is never chosen from its words alone (docs/skillschain.md, Part 10).
			if skill.lastResort and not (self.lastResort is not None and self.lastResort(skill, request, where)):
				continue
			found = score(skill, request)
			if not found:
				continue
			fit, specific = scopeModule.fits(skill.scope, where)
			if not fit:
				left.append(skill.slug)
				continue
			# Among equals, the user's own skill comes first.
			scored.append((-specific, -found, 0 if skill.source == YOURS else 1, skill.name.lower(), skill))
		scored.sort(key=lambda item: item[:4])
		# A skill that fits takes the place of those it names, wherever they stand.
		replaced = {slug for item in scored for slug in item[4].instead}
		# At most `limit` skills that are ready. One that still needs a tool takes no place among them: it is
		# given too, so that the user can be asked about its tool, and whoever asked drops it where it stays unready.
		chosen, ready = [], 0
		for item in scored:
			if item[4].slug in replaced:
				continue
			if ready >= limit:
				break
			chosen.append(item[4])
			if not item[4].needs or self.requirements(item[4])[0] == READY:
				ready += 1
		if chosen or left:
			debuglog.log("skills", f"Skills chosen for {request!r}: {[skill.slug for skill in chosen]}"
				+ (f"; where: {scopeModule.hereText(where)}" if where else "")
				+ (f"; left out because they are for another place: {left}" if left else ""))
		return chosen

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
			skill = self._skills.get(slug)
			if skill:
				skill.on = bool(on)
		self._changed()
		# Looked at again: whether the state file on the disk now says so.
		off = self.offOnDisk()
		return off is not None and (slug in off) != bool(on)

	def save(self, skill, replace=""):
		"""Keep a skill of the user's. replace: the folder name of the skill it is a new version of, "" for a new
		skill. A skill with the name of one of VisionClaw's own takes its place. Returns the saved Skill."""
		problems = check(skill, self.recipes, self.looks) if self.recipes is not None else []
		if problems:
			raise SkillError(" ".join(problems))
		with self._lock:
			skills = self._load()
			yours = [s for s in skills.values() if s.source == YOURS]
			slug = replace or skill.slug or slugOf(skill.name)
			if not replace:
				taken = skills.get(slug)
				if taken is not None and taken.source == YOURS:
					number = 2
					while skills.get(f"{slug}-{number}") is not None:
						number += 1
					slug = f"{slug}-{number}"
				if len(yours) >= MAX_SKILLS:
					raise SkillError(f"You have {len(yours)} skills, which is as many as VisionClaw keeps. Delete one first.")
			path = os.path.join(self.folder, slug, FILE)
			os.makedirs(os.path.dirname(path), exist_ok=True)
			skill.slug, skill.source, skill.path = slug, YOURS, path
			with open(path, "w", encoding="utf-8") as f:
				f.write(toText(skill))
			debuglog.log("skills", f"Saved the skill {slug} to {path}")
			self._skills = None
			self._changed()
			return self.get(slug)

	def remove(self, slug):
		"""Delete one of the user's skills. A built-in skill cannot be deleted, only turned off; one of the
		user's that took its place is deleted, and VisionClaw's own comes back. Returns what happened, in words."""
		with self._lock:
			skill = self._load().get(slug)
			if skill is None:
				raise SkillError("There is no such skill.")
			if skill.source != YOURS:
				raise SkillError("This skill comes with VisionClaw. It can be turned off, but not deleted.")
			folder = os.path.dirname(skill.path)
			# Only a folder inside the user's skills folder is ever deleted.
			if os.path.dirname(os.path.abspath(folder)) != os.path.abspath(self.folder):
				raise SkillError("This skill is not in your skills folder.")
			shutil.rmtree(folder, ignore_errors=True)
			# Looked at again, not hoped for: the skill's file is what makes it a skill.
			if os.path.exists(skill.path):
				debuglog.log("skills", f"The skill {slug} could not be deleted: {skill.path} is still there")
				raise SkillError(
					f"Your skill {skill.name} could not be deleted: its file is still there. Close any program that has it "
					"open, and say it again.")
			debuglog.log("skills", f"Deleted the skill {slug}")
			self._skills = None
			self._changed()
			ours = self.get(slug)
			left = " Some other files of it are still in its folder." if os.path.exists(folder) else ""
			return (f"Your skill {skill.name} was deleted. VisionClaw's own skill of that name is used again.{left}"
				if ours is not None and ours.source != YOURS else f"Your skill {skill.name} was deleted.{left}")

	def _changed(self):
		if self.onChange is not None:
			try:
				self.onChange()
			except Exception as e:
				debuglog.error("skills", "What follows a change of the skills failed", e)

	# By where they apply

	def groups(self, by, where=None):
		"""{value: [skills]} for one way of sorting the skills, each list in order of name. by: "type", one of the
		lines of the ladder (scope.LINE_NAMES), "here" (the skills for where the user is, under the one value ""),
		"tools" (those that need a tool, by whether it is here) or "all"."""
		every = self.all()
		found = {}
		if by == "all":
			return {"": every}
		if by == "here":
			fitting = sorted(self.fitting(where, onlyUsable=False), key=lambda item: (-item[1], item[0].name.lower()))
			return {"": [skill for skill, _specific in fitting]}
		for skill in every:
			if skill.lastResort and by != "tools":
				# A last resort has a group of its own, at the end of every list (docs/skillschain.md, Part 10).
				keys = [LAST_RESORT]
			elif by == "type":
				keys = [skill.scope.type or "no type"]
			elif by == "tools":
				if not skill.needs:
					continue
				keys = [self.requirements(skill)[0]]
			else:
				keys = skill.scope.lines.get(by) or ["everywhere"]
			for key in keys:
				found.setdefault(key, []).append(skill)
		return found

	def marks(self, skill):
		"""What is said of a skill beside its name in a list: yours, off, what it still needs, what is wrong."""
		marks = []
		if skill.source == YOURS:
			marks.append("yours")
		if not skill.on:
			marks.append("off")
		status, missing = self.requirements(skill)
		if status == NEEDS_SETUP:
			marks.append("needs setup: " + ", ".join(missing))
		elif status == BLOCKED:
			marks.append("needs a tool that is not here: " + ", ".join(missing))
		if skill.scopeError or (self.recipes is not None and skill.on and check(skill, self.recipes, self.looks)):
			marks.append("not used, something is wrong with it")
		return marks

	def indexText(self):
		"""Every skill by where it applies, as the Markdown file the user can open."""
		every = self.all()
		lines = [
			"# VisionClaw's skills, by where they apply", "",
			"Made by VisionClaw from its skills and yours; it is written again when they change, so do not edit it. A "
			"skill tells VisionClaw how a kind of job is done well for someone who works with speech, braille and the "
			"keyboard. A skill is started only by the words of a request. Where it applies only narrows that: a skill "
			"is left out where it is for another kind of program, another program, window or control than the one you "
			"are in, and among the skills your words start, the one made for where you are comes first. The skills "
			"window, NVDA+Alt+I, shows the same.", ""]

		def entry(skill):
			marks = self.marks(skill)
			return f"- {skill.name}" + (f" ({'; '.join(marks)})" if marks else "") + (f": {skill.description}" if skill.description else "")

		lines.append("## By type of job")
		byType = self.groups("type")
		for kind in sorted(byType):
			said = scopeModule.TYPE_SAID.get(kind)
			lines += ["", f"### {kind}" + (f": {said}" if said else ""), ""] + [entry(skill) for skill in byType[kind]]
		titles = {"app type": "By type of program", "app": "By program", "window": "By window", "control": "By kind of control",
			"role": "By NVDA's role", "class": "By class"}
		for line in scopeModule.LINE_NAMES:
			found = {key: skills for key, skills in self.groups(line).items() if key != "everywhere"}
			if not found:
				continue
			lines += ["", f"## {titles[line]}"]
			for value in sorted(found):
				lines += ["", f"### {value}", ""] + [f"- {skill.name}" for skill in found[value]]
		everywhere = [skill.name for skill in every if skill.scope.everywhere]
		lines += ["", "## Everywhere", "", ", ".join(everywhere) + "." if everywhere else "None."]
		needing = [skill for skill in every if skill.needs]
		lines += ["", "## Skills that need a tool", ""]
		if needing:
			for skill in needing:
				status, missing = self.requirements(skill)
				lines.append(f"- {skill.name}: needs {', '.join(skill.needs)}. "
					+ ("All of it is on this computer." if status == READY else "Not on this computer: " + ", ".join(missing) + "."))
		else:
			lines.append("No skill needs a tool that has to be downloaded.")
		return "\n".join(lines) + "\n"

	def writeIndex(self):
		"""Write the file of skills by where they apply into the user's skills folder, where it changed. Returns
		its path, or "" where it could not be written; a fault here is no fault of a request."""
		path = os.path.join(self.folder, INDEX)
		try:
			text = self.indexText()
			try:
				with open(path, encoding="utf-8") as f:
					if f.read() == text:
						return path
			except (OSError, UnicodeDecodeError):
				pass
			os.makedirs(self.folder, exist_ok=True)
			with open(path, "w", encoding="utf-8", newline="\n") as f:
				f.write(text)
			return path
		except Exception as e:
			debuglog.error("skills", "The file of skills by where they apply could not be written", e)
			return ""

	def importText(self, text, fileName=""):
		"""Keep a skill from the text of a SKILL.md or other Markdown file someone shared. Returns the Skill."""
		skill = parse(text, slugOf(os.path.splitext(os.path.basename(fileName))[0]) if fileName else "")
		skill.slug = slugOf(skill.name)
		return self.save(skill)


def scopeText(skill):
	"""Where a skill applies, as a sentence or two for the user."""
	said = skill.scope.text()
	return "Where it applies: " + (said if said else "everywhere.")


def riskText(skill, looks=None):
	"""What a skill may do, in a sentence: from its own risk: line, else from its jobs where their tools are known."""
	risk = skill.risk
	if not risk and looks is not None and jobs(skill):
		risk = "read" if all(looks(name) for name in jobs(skill)) else "change"
	if risk == "read":
		said = "Its jobs only look; they change nothing."
	elif risk == "change":
		said = "Some of its jobs can change something; each change is asked about first, as your settings say."
	else:
		said = ""
	if skill.confirm == "always":
		said = (said + " " if said else "") + "While this skill is used, every change is asked about, whatever your settings say."
	return said


def chatOnly(skill):
	"""Whether a skill is for the VisionClaw chat alone: then nothing but the chat's model reads it."""
	return bool(skill.uses) and all(name == CHAT for name in skill.uses)


def describe(skill, label=None, lib=None):
	"""Everything about a skill, as the user reads or hears it. label(recipe) says a recipe in words. lib: the
	Skills it is one of, for what it still needs on this computer."""
	named = label or (lambda name: name)

	def say(name):
		return CHAT_LABEL if name == CHAT else named(name)

	lines = [skill.name + (f": {skill.description}" if skill.description else "")]
	where = "Yours" if skill.source == YOURS else "Comes with VisionClaw"
	if skill.replaces:
		where = "Yours, in place of VisionClaw's own skill of this name"
	lines.append(f"{where}. {'On' if skill.on else 'Off'}.")
	lines.append("Used when your request says: " + "; ".join(skill.when) + ".")
	if skill.uses:
		lines.append("For: " + "; ".join(say(name) for name in skill.uses) + ".")
	if skill.steps:
		lines.append("Its steps, run when your request has one of those words exactly:")
		lines += [f"{number}. {say(recipe)}" + (f": {words}" if words else "")
			for number, (recipe, words) in enumerate(skill.steps, 1)]
	if skill.instructions:
		lines.append("What it tells VisionClaw:")
		lines.append(skill.instructions)
	if skill.scope.type:
		said = scopeModule.TYPE_SAID.get(skill.scope.type)
		lines.append(f"Kind of job: {skill.scope.type}" + (f", which is {said}." if said else "."))
	lines.append(scopeText(skill))
	if skill.lastResort:
		lines.append("A last resort: used only after simpler ways were tried.")
	risk = riskText(skill, lib.looks if lib is not None else None)
	if risk:
		lines.append(risk)
	if skill.guards:
		lines.append("In a chain of steps it guards the steps it guides: " + ", ".join(skill.guards)
			+ ". A step that breaks one of these is not done, and you are told why.")
	if skill.verifies:
		lines.append("In a chain of steps it has these jobs checked afterwards: " + "; ".join(say(name) for name in skill.verifies)
			+ f" (by: {skill.check or 'found'}).")
	if skill.gives or skill.takes:
		lines.append("In a chain of steps" + (f" it hands on {', '.join(skill.gives)}" if skill.gives else "")
			+ (" and" if skill.gives and skill.takes else "") + (f" it is handed {', '.join(skill.takes)}" if skill.takes else "") + ".")
	if skill.needs:
		line = "It needs " + ("the tool " if len(skill.needs) == 1 else "the tools ") + ", ".join(skill.needs) + "."
		if lib is not None and lib.tools is not None:
			status, missing = lib.requirements(skill)
			if status == READY:
				line += " All of it is on this computer."
			elif status == NEEDS_SETUP:
				line += (" Not on this computer: " + ", ".join(missing) + ". VisionClaw can download it after asking you; "
					"until then the skill is not ready.")
			else:
				line += (" Not on this computer: " + ", ".join(missing) + ", and VisionClaw has no download for it, so the "
					"skill is not used.")
		lines.append(line)
	problems = lib.problems(skill) if lib is not None else ([("Where it applies could not be read. " + skill.scopeError)] if skill.scopeError else [])
	if problems:
		lines.append("Not used, because something is wrong with it: " + " ".join(problems))
	return "\n".join(lines)
