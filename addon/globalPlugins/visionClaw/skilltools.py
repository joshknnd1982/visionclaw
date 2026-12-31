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

from .claw import debuglog, planner, scope, skills as skillsModule, verify
from .claw import host
from .claw.memory import wordList
from .claw.tools import FILE, VERBATIM, WORDS, ToolError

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


_TURN_ON = re.compile(r"\b(turn on|switch on|enable|start using|use again)\b", re.IGNORECASE)
_TURN_OFF = re.compile(r"\b(turn off|switch off|disable|stop using|pause)\b", re.IGNORECASE)
# The words that say to delete a skill. A bare "remove" or "forget" is one too: the recipe is started by them.
_DELETE = re.compile(r"\b(delete|remove|forget|erase|get rid of)\b", re.IGNORECASE)


# The words that say to make a skill.
_MAKES = re.compile(
	r"\b(?:make|making|create|add|write|teach|save|set\s+up|new)\b[^.;!?]*?\bskills?\b|"
	r"\bskills?\b[^.;!?]*?\b(?:make|create|add|write|teach|save)\b", re.IGNORECASE)


def actionOf(asked):
	low = f" {str(asked or '').lower()} "
	if _TURN_ON.search(low):
		return "turn on"
	if _TURN_OFF.search(low):
		return "turn off"
	return "delete"


def actionsSaid(words):
	"""What the user's own words say to do with a skill: the actions of manage_skill they name, in no order. Empty where
	they name none ("I don't want the game skill"): then actionOf would give "delete" by default, which nobody said."""
	low = f" {str(words or '').lower()} "
	return {action for action, pattern in (("turn on", _TURN_ON), ("turn off", _TURN_OFF), ("delete", _DELETE))
		if pattern.search(low)}


def register(plugin, add, text, onMain, confirm, mustAgree=None, userWords=None):
	"""The skill tools. add, text, onMain, confirm and mustAgree are the helpers of nvdatools.build; userWords(task, asked)
	gives the user's own words for a step (nvdatools.ownWords), where a model may have written "asked" itself."""
	mustAgree = mustAgree or confirm

	def library():
		return plugin.skills

	def named(words):
		"""The skill the user's own words name, or None. Only their words: nothing a model wrote is looked at."""
		return meant(words) if set(wordList(words)) - _ABOUT else None

	def skillChosen(task, skill, asked, action):
		"""Checked before the step (the owner's rule of 2026-12-05): the skill and what is done with it are fields a model
		fills in, so they are held against the user's own words. Gives (the skill or None, the action, the words, a
		sentence for the question or ""). Nothing says which fields code filled in (a tool called without the agent): as
		before. The one skill the request names is used whatever the model wrote; one it does not name is the model's
		choice, and the sentence says so. An action the request says is used; where it says several, the model's is
		kept if it is among them; where it says none, what is done is not the user's, and the sentence says so. The
		question is then asked whatever the settings say. Never refused: "turn off that skill" leaves the choice to the
		model."""
		if getattr(task, "codeFilled", None) is None or userWords is None:
			return meant(asked, skill), action, asked, ""
		words = userWords(task, asked)
		notes = []
		found = named(words)
		if found is not None:
			if found is not library().find(skill):
				debuglog.log("verify", f"The user's words name the skill {found.name}; the model wrote {skill!r}. The one the words name is used.")
		else:
			found = library().find(skill)
			if found is not None:
				debuglog.log("verify", f"The user's own words do not name the skill {found.name}: asked about, whatever the settings say.")
				# Translators: Said at the start of the question before VisionClaw changes or deletes a skill that the user's request does not name. {name} is the skill's name.
				notes.append(_("Your request does not name the skill {name}; the model chose it.").format(name=found.name))
		said = actionsSaid(words)
		if len(said) == 1:
			chosen = next(iter(said))
			if chosen != action:
				debuglog.log("verify", f"The user's words say to {chosen} the skill; the model wrote {action!r}. What the words say is done.")
			action = chosen
		elif action not in said:
			debuglog.log("verify", f"The user's own words do not say to {action} a skill: asked about, whatever the settings say.")
			if action == "turn on":
				# Translators: Said at the start of the question before VisionClaw turns on a skill where the user's request does not say to.
				notes.append(_("Your request does not say to turn on a skill."))
			elif action == "turn off":
				# Translators: Said at the start of the question before VisionClaw turns off a skill where the user's request does not say to.
				notes.append(_("Your request does not say to turn off a skill."))
			else:
				# Translators: Said at the start of the question before VisionClaw deletes a skill where the user's request does not say to.
				notes.append(_("Your request does not say to delete a skill."))
		return found, action, words, " ".join(notes)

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

	def skillMade(task, name, asked):
		"""Checked before the step (the owner's rule of 2026-12-05): the name and the starting words of a new skill are
		fields a model fills in, and in a plan a model wrote itself so is "asked", which is what the skill tells
		VisionClaw. Gives (the name, the user's own words, a sentence for the question or ""). Nothing says which fields
		code filled in (a tool called without the agent): as before. The user's own words are the step's where code
		filled them in, else the request; what the skill tells VisionClaw and the words that start it are taken from
		them alone. The name the words give ("a skill called ...") is used whatever the model wrote; a name the model
		wrote is kept only where it is made of the user's own words; else plain code names the skill by its first
		starting words, which the user said. Where the words do not say to make a skill, the model chose that: the
		sentence says so, for a question that is asked whatever the settings say. Never refused."""
		if getattr(task, "codeFilled", None) is None or userWords is None:
			return name, asked, ""
		words = userWords(task, asked)
		given = verify.nameGiven(words, name, verify.SKILL_NOUNS)
		if given:
			if " ".join(str(name or "").split()).lower() != given.lower():
				debuglog.log("verify", f"The user's words call the skill {given!r}; the model wrote {name!r}. The user's name is used.")
			name = given
		elif name and not verify.ownWording(words, name):
			debuglog.log("verify", f"The name {name!r} is not made of the user's own words: the skill is named by its first starting words.")
			name = ""
		note = ""
		if not _MAKES.search(words or ""):
			debuglog.log("verify", "The user's own words do not say to make a skill: asked about, whatever the settings say.")
			# Translators: Said at the start of the question before VisionClaw keeps a new skill where the user's request does not say to make one.
			note = _("Your request does not say to make a skill; the model chose that.")
		return name, words, note

	def addSkill(task, name, when, asked):
		# Before the step: the name, the starting words and what the skill says are held against the user's own words.
		name, asked, note = skillMade(task, name, asked)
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
		question = _(
			"Save a new skill called {name}? It is used when your request says: {words}. {where} It tells VisionClaw: "
			"{instructions}").format(
				name=skill.name, words="; ".join(skill.when), instructions=skill.instructions,
				where=("It is used only there: " + applies) if applies else "It is used everywhere.")
		if note:
			mustAgree(f"{note} {question}")
		else:
			confirm(question)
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
		# Before the step: the name, the starting words and what the skill tells VisionClaw are held against the user's
		# own words (skillMade, keptPhrases).
		}, changes=True, title="Making the skill", tell=VERBATIM, readback=FILE, precheck=WORDS)

	def listSkills(task, asked):
		lib = library()
		low = str(asked or "").lower()
		if re.search(r"\bfolder\b", low):
			folder = lib.folder
			try:
				lib.prepare()
				host.startfile(folder)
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
		# Before the step: the skill and the action a model chose are held against the user's own words (skillChosen).
		found, action, words, note = skillChosen(task, skill, asked, action)
		if action == "delete" and _ALL.search(words or ""):
			raise ToolError("Skills are deleted one at a time. Name the skill to delete.")
		if found is None:
			raise ToolError(f"There is no skill called \"{skill}\". Use a name from list_skills.")

		def ask(question):
			"""The usual question, which the user can turn off; with a note it is asked whatever the settings say, and
			begins with the note."""
			if note:
				mustAgree(f"{note} {question}")
			else:
				confirm(question)

		def turned(on):
			"""Turn it off or on, and look again: the file of skills turned off is read from the disk."""
			if lib.setOn(found.slug, on) is False:
				raise ToolError(
					f"The skill {found.name} was to be turned {'on' if on else 'off'}, but when the file of skills turned "
					f"off was read again it did not say so, so it may be {'off' if on else 'on'} after NVDA restarts.")

		if action == "turn on":
			if note:
				# Translators: Asked before VisionClaw turns on a skill, where the user's request does not name it or does not say to. {name} is its name.
				mustAgree(f"{note} " + _("Turn on the skill {name}?").format(name=found.name))
			turned(True)
			return f"The skill {found.name} is on."
		if action == "delete" and found.source != skillsModule.YOURS:
			# Translators: Asked when the user wants to delete a skill that comes with VisionClaw. {name} is its name.
			ask(_("The skill {name} comes with VisionClaw and cannot be deleted. Turn it off instead?").format(
				name=found.name))
			turned(False)
			return f"The skill {found.name} comes with VisionClaw, so it was turned off. It can be turned on again."
		if action == "turn off":
			if note:
				# Translators: Asked before VisionClaw turns off a skill, where the user's request does not name it or does not say to. {name} is its name.
				mustAgree(f"{note} " + _("Turn off the skill {name}?").format(name=found.name))
			turned(False)
			return f"The skill {found.name} is off. It can be turned on again."
		# Translators: Asked before one of the user's skills is deleted. {name} is its name.
		ask(_("Delete your skill {name}? Its file is removed from this computer.").format(name=found.name))
		try:
			return lib.remove(found.slug)
		except (skillsModule.SkillError, OSError) as e:
			raise ToolError(f"The skill could not be deleted: {e}")

	add("manage_skill", "delete one of the user's skills, or turn a skill off or on", manageSkill, {
		"skill": text("the name of the skill, from list_skills", maxLength=80),
		"action": text("what to do with it", enum=["delete", "turn off", "turn on"], auto=actionOf),
		"asked": text("what the user asked for, in their own words", maxLength=300, auto=True),
		# Before the step: the skill and the action are held against the user's own words (skillChosen).
	}, changes=True, before="list_skills", title="Changing the skill", tell=VERBATIM, readback=FILE, precheck=WORDS)
