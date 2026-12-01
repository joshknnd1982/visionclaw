# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - skills in words: making one, listing them, reading one, turning one off or on, and deleting one,
# all from the Ask VisionClaw window (claw/skills.py says what a skill is). What a new skill tells VisionClaw
# is the user's own words, cut by plain code to what comes after "make a skill"; a model only gives it a short
# name and picks out the words that start it, and plain code keeps only starting words the user really said.
# The skills window (skillsui.py) does all of this too, with the steps a skill can have.
# Where a skill applies (claw/scope.py) is read from the user's own words too: a new skill made "only in Notepad"
# or "for web browsers" is kept with that, and "which skills work in browsers", "which skills are for combo
# boxes", "which skills work here" and "which skills need a tool" are answered by plain code.

import os
import re

import addonHandler
import wx

from .claw import planner, scope, skills as skillsModule
from .claw.memory import wordList
from .claw.tools import FILE, VERBATIM, ToolError

addonHandler.initTranslation()

# The words before what a new skill tells VisionClaw: "please make a new skill called Recipes: ...".
_LEAD = re.compile(
	r"^\s*(?:please\s+)?(?:can you\s+|could you\s+|would you\s+|i want\s+|i'd like\s+)?(?:to\s+)?"
	r"(?:make|create|add|write|teach|save|set up)\s+(?:me\s+|you\s+|visionclaw\s+)?(?:an?\s+|the\s+)?(?:new\s+)?"
	r"skills?\b(?:\s+(?:called|named)\s+[\"']?[^:,.\"']{1,60}[\"']?)?\s*(?:[:,.-]\s*|\s+(?:that|which|so that|for|to)\b\s*)?",
	re.IGNORECASE)
_ALL = re.compile(r"\b(all|every|everything)\b", re.IGNORECASE)
# The words of a request about skills that say nothing about which skill is meant.
_ABOUT = frozenset(wordList(
	"skill skills delete remove forget erase turn off switch disable enable stop start using read show explain "
	"describe tell about called named which list open window folder many have does"))
# Questions about the skills by where they apply, read by plain code.
_HERE = re.compile(
	r"\b(here|where i am|in this (program|app|application|window|dialog|game|page)|for this (program|app|application|"
	r"window|dialog|game|page|control)|on this (page|control|site|website))\b", re.IGNORECASE)
_NEED_TOOLS = re.compile(r"\bneeds? (a |any |some )?(tools?|downloads?|setup|setting up)\b|\bneeds? setup\b|\bnot ready\b", re.IGNORECASE)
_BY_TYPE = re.compile(r"\bby (type|kind)( of job)?\b|\bkinds? of (job|skill)s?\b|\btypes? of (job|skill)s?\b", re.IGNORECASE)
_LINE_SAID = {"app type": "programs of this kind", "app": "the program", "window": "windows of this kind", "control": "controls of this kind"}


def placeWished(wish):
	"""A made-up place from a scope the user's words name, to hold the skills against: (where, what it is called)."""
	here, said = {}, []
	if wish.get("app type"):
		here["appTypes"] = tuple(wish["app type"])
		here["appType"] = wish["app type"][0]
		said.append(scope._listed((scope.APP_TYPE_SAID.get(kind, kind) for kind in wish["app type"]), "or"))
	if wish.get("app"):
		here["app"] = wish["app"][0]
		said.append(scope.friendly(wish["app"][0]))
	if wish.get("window"):
		here["windowKind"] = wish["window"][0]
		said.append(scope._WINDOW_SAID.get(wish["window"][0], wish["window"][0]))
	if wish.get("control"):
		here["controlKind"] = wish["control"][0]
		said.append(scope.plural(wish["control"][0]))
	return here, ", ".join(said)


def byPlaceText(lib, here, called):
	"""The skills made for a place and how many more apply everywhere, in sentences."""
	fitting = lib.fitting(here, onlyUsable=False)
	made = sorted((skill for skill, specific in fitting if specific), key=lambda skill: skill.name.lower())
	everywhere = [skill for skill, specific in fitting if not specific]
	other = len(lib.all()) - len(fitting)
	lines = []
	if made:
		lines.append(f"{len(made)} of VisionClaw's skills are made for {called}:")
		lines += [f"{number}. {skill.name}" + ("" if skill.on else " (off)") + (" (yours)" if skill.source == skillsModule.YOURS else "")
			for number, skill in enumerate(made, 1)]
	else:
		lines.append(f"No skill is made only for {called}.")
	lines.append(
		f"{len(everywhere)} more skills apply everywhere, so also there"
		+ (f"; {other} are left out there, because they are for another place." if other else "."))
	lines.append("A skill is started by the words of your request; where it applies only narrows that. The skills "
		"window, NVDA+alt+i, shows the skills by where they apply.")
	return "\n".join(lines)


def ownWords(asked):
	"""What a new skill tells VisionClaw: the user's own words after "make a skill", unchanged."""
	text = " ".join(str(asked or "").split())
	rest = _LEAD.sub("", text, count=1).strip()
	return rest[:1].upper() + rest[1:] if rest else text


def keptPhrases(when, asked):
	"""The starting words a model picked, kept only where every telling word of them is in the user's request."""
	said = set(wordList(asked))
	kept = []
	for phrase in skillsModule._phrases(when):
		telling = set(wordList(phrase))
		if telling and telling <= said and phrase not in kept:
			kept.append(phrase)
	return kept


def actionOf(asked):
	low = f" {str(asked or '').lower()} "
	if re.search(r"\b(turn on|switch on|enable|start using|use again)\b", low):
		return "turn on"
	if re.search(r"\b(turn off|switch off|disable|stop using|pause)\b", low):
		return "turn off"
	return "delete"


def register(plugin, add, text, onMain, confirm):
	"""The skill tools. add, text, onMain and confirm are the helpers of nvdatools.build."""

	def library():
		return plugin.skills

	def meant(asked, said=""):
		"""The skill the user's own words name, else the one the model wrote."""
		lib = library()
		found = None
		words = set(wordList(asked)) - _ABOUT
		if words:
			# The user's words decide. First a skill whose short name, its folder name, they say whole ("the
			# game skill" is the skill game, not every skill with "game" in its name); then the skill with most
			# of its name in them, and among equals the one whose name says least else.
			best, most = None, (0, 0)
			for skill in lib.all():
				short = set(wordList(skill.slug.replace("-", " ")))
				named = set(wordList(skill.name))
				rank = (len(short) if short and short <= words else 0, len(words & named))
				if rank > most or (rank == most and best is not None and rank[1]
						and len(named) < len(set(wordList(best.name)))):
					best, most = skill, rank
			found = best if most[1] or most[0] else None
		return found or lib.find(said)

	def addSkill(task, name, when, asked):
		instructions = ownWords(asked)
		phrases = keptPhrases(when, asked)
		if not phrases:
			# The name, if the user said it, is the least that can start the skill.
			phrases = keptPhrases(name, asked)
		if not phrases:
			raise ToolError("Say in the request which words should make VisionClaw use this skill.")
		# Where the skill applies, only where the user's own words say it: "only in Notepad", "for web browsers".
		wished = scope.wishOf(asked, getattr(plugin, "appTypes", None), strict=True)
		try:
			where = scope.checked(wished)
		except scope.ScopeError:
			where = scope.Scope()
		skill = skillsModule.Skill(" ".join(str(name or "").split()) or phrases[0].capitalize(), "", phrases, (),
			(), instructions, scope=where)
		problems = skillsModule.check(skill, planner.RECIPES)
		if problems:
			raise ToolError(" ".join(problems))
		applies = where.text()
		# Translators: Asked before VisionClaw keeps a new skill. {name} is its name, {words} the words that start
		# it, {where} says where it applies, {instructions} what it tells VisionClaw, in the user's own words.
		confirm(_(
			"Save a new skill called {name}? It is used when your request says: {words}. {where} It tells VisionClaw: "
			"{instructions}").format(
				name=skill.name, words="; ".join(skill.when), instructions=skill.instructions,
				where=("It is used only there: " + applies) if applies else "It is used everywhere."))
		try:
			saved = library().save(skill)
		except (skillsModule.SkillError, OSError) as e:
			raise ToolError(f"The skill could not be saved: {e}")
		return (
			f"Saved the skill {saved.name}. It is used when your request says: {'; '.join(saved.when)}. "
			+ (f"It is used only there: {applies} " if applies else "")
			+ "You can read, change, turn off or delete it in the skills window, NVDA+alt+i.")

	add("add_skill",
		"make a new skill: what the user says VisionClaw should do, kept and used whenever later requests have "
		"its starting words", addSkill, {
			"name": text("a short name for the new skill, in two to five words", maxLength=60),
			"when": text(
				"the words of the user's request that should start the skill, separated by commas", maxLength=200),
			"asked": text("what the user asked for, in their own words", maxLength=1000, auto=True),
		}, changes=True, title="Making the skill", tell=VERBATIM, readback=FILE)

	def listSkills(task, asked):
		lib = library()
		low = str(asked or "").lower()
		if re.search(r"\bfolder\b", low):
			folder = lib.folder
			try:
				lib.prepare()
				os.startfile(folder)
			except OSError as e:
				raise ToolError(f"The folder could not be opened ({e}). It is {folder}.")
			return f"Your skills folder is open. It is {folder}. Each skill is a folder with a file SKILL.md in it."
		if re.search(r"\b(open|window)\b", low):
			wx.CallAfter(plugin.showSkills)
			return "The skills window is open."
		every = lib.all()
		if not every:
			return "VisionClaw has no skills."
		# The skills by where they apply, read from the user's own words by plain code (claw/scope.py).
		if _NEED_TOOLS.search(low):
			needing = [skill for skill in every if skill.needs]
			if not needing:
				return ("None of VisionClaw's skills needs a tool that has to be downloaded. A skill of your own can say "
					"which tools it needs; then VisionClaw says here whether they are on this computer.")
			lines = [f"{len(needing)} of VisionClaw's {len(every)} skills need a tool:"]
			for number, skill in enumerate(needing, 1):
				status, missing = lib.requirements(skill)
				lines.append(f"{number}. {skill.name} needs {', '.join(skill.needs)}. " + (
					"All of it is on this computer." if status == skillsModule.READY else
					"Not on this computer: " + ", ".join(missing) + (
						". VisionClaw asks whether to download it when your words start the skill."
						if status == skillsModule.NEEDS_SETUP else ". VisionClaw has no download for it, so the skill is not used.")))
			return "\n".join(lines)
		if _BY_TYPE.search(low):
			groups = lib.groups("type")
			lines = [f"VisionClaw's {len(every)} skills, by the kind of job:"]
			for kind in sorted(groups):
				said = scope.TYPE_SAID.get(kind)
				lines.append(f"{kind}" + (f", which is {said}" if said else "") + f": {len(groups[kind])} skills: "
					+ "; ".join(skill.name for skill in groups[kind]) + ".")
			return "\n".join(lines)
		wished = scope.wishOf(asked, getattr(plugin, "appTypes", None))
		if wished:
			here, called = placeWished(wished)
			return byPlaceText(lib, here, called)
		if _HERE.search(low):
			try:
				here = plugin._clawWhere(getattr(task, "facts", None))
			except Exception:
				here = {}
			app = here.get("app") or "the program in front"
			kinds = here.get("appTypes") or ()
			called = "where you are now: " + scope.friendly(app) + (
				", which VisionClaw takes for one of the " + scope._listed((scope.APP_TYPE_SAID.get(kind, kind) for kind in kinds), "and")
				if kinds else ", whose kind of program VisionClaw does not know") + (
				(", with the focus on " + ("an " if here["controlKind"][:1] in "aeiou" else "a ") + here["controlKind"])
				if here.get("controlKind") else "")
			return byPlaceText(lib, here, called)
		words = set(wordList(asked)) - _ABOUT
		named = [s for s in every if words & set(wordList(s.name))] if words else []
		# The user's own skills first: the list is long, and what is cut off at its end must never be theirs.
		shown = named or sorted(every, key=lambda s: s.source != skillsModule.YOURS)
		yours = sum(1 for s in every if s.source == skillsModule.YOURS)
		off = sum(1 for s in every if not s.on)
		head = (f"{len(named)} of VisionClaw's {len(every)} skills fit those words:" if named else
			f"VisionClaw has {len(every)} skills, {yours} of them yours"
			+ (f", {off} turned off" if off else "") + ":")
		lines = [head] + [
			f"{number}. {s.name}" + (" (yours)" if s.source == skillsModule.YOURS else "") + ("" if s.on else " (off)")
			for number, s in enumerate(shown, 1)]
		return "\n".join(lines)

	add("list_skills",
		"say which skills VisionClaw has, or open the skills window or the folder of the user's skills",
		listSkills, {"asked": text("what the user asked for, in their own words", maxLength=300, auto=True)},
		looks=True, title="Looking at the skills", tell=VERBATIM)

	def showSkill(task, skill, asked):
		found = meant(asked, skill)
		if found is None:
			raise ToolError(f"There is no skill called \"{skill}\". Use a name from list_skills.")
		return skillsModule.describe(found, planner.label, library())

	add("show_skill", "say what one skill does, when it is used and what it tells VisionClaw", showSkill, {
		"skill": text("the name of the skill, from list_skills", maxLength=80),
		"asked": text("what the user asked for, in their own words", maxLength=300, auto=True),
	}, looks=True, before="list_skills", title="Reading the skill", tell=VERBATIM)

	def manageSkill(task, skill, action, asked):
		lib = library()
		if action == "delete" and _ALL.search(asked or ""):
			raise ToolError("Skills are deleted one at a time. Name the skill to delete.")
		found = meant(asked, skill)
		if found is None:
			raise ToolError(f"There is no skill called \"{skill}\". Use a name from list_skills.")
		def turned(on):
			"""Turn it off or on, and look again: the file of skills turned off is read from the disk."""
			if lib.setOn(found.slug, on) is False:
				raise ToolError(
					f"The skill {found.name} was to be turned {'on' if on else 'off'}, but when the file of skills turned "
					f"off was read again it did not say so, so it may be {'off' if on else 'on'} after NVDA restarts.")

		if action == "turn on":
			turned(True)
			return f"The skill {found.name} is on."
		if action == "delete" and found.source != skillsModule.YOURS:
			# Translators: Asked when the user wants to delete a skill that comes with VisionClaw. {name} is its name.
			confirm(_("The skill {name} comes with VisionClaw and cannot be deleted. Turn it off instead?").format(
				name=found.name))
			turned(False)
			return f"The skill {found.name} comes with VisionClaw, so it was turned off. It can be turned on again."
		if action == "turn off":
			turned(False)
			return f"The skill {found.name} is off. It can be turned on again."
		# Translators: Asked before one of the user's skills is deleted. {name} is its name.
		confirm(_("Delete your skill {name}? Its file is removed from this computer.").format(name=found.name))
		try:
			return lib.remove(found.slug)
		except (skillsModule.SkillError, OSError) as e:
			raise ToolError(f"The skill could not be deleted: {e}")

	add("manage_skill", "delete one of the user's skills, or turn a skill off or on", manageSkill, {
		"skill": text("the name of the skill, from list_skills", maxLength=80),
		"action": text("what to do with it", enum=["delete", "turn off", "turn on"], auto=actionOf),
		"asked": text("what the user asked for, in their own words", maxLength=300, auto=True),
	}, changes=True, before="list_skills", title="Changing the skill", tell=VERBATIM, readback=FILE)
