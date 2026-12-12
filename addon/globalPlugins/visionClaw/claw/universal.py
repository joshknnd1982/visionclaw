# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - working a task out: the one general way of getting something done that no job of VisionClaw's was
# made for. The owner said on 2026-12-12: "I want visionclaw to be smarter. It must work universally. It must know
# how to do things based on the user's prompt, do it, get it right the first time around", "this must be truely
# universal, working across visionclaw skills, memory, scratchpads, skill chains, all learning tasks, all agentic pc
# use tasks, all addon-writing tasks. And visionclaw must adapt its universal usage depending on user-selected model
# or models, too", and: "When a general rule breaks, visionclaw must detect this, and use its models to offer and
# implement solutions depending on task, app, app type, including apps that use browse mode, web apps, window,
# object, object type, control, control state, and or role, skill, skill chain, use its memory and scratchpad".
#
# Before, a request that fitted no job was planned blind: a model wrote several steps ahead without looking at the
# window between them. Here nothing is planned ahead. It is one loop, the same for every program, web page and
# model:
#   look      what the window in front offers now, read at that moment (the add-on's side reads NVDA, the web page
#             or, where NVDA knows next to nothing, the window's picture);
#   choose    one small step: plain code ranks the things by the user's own words and takes the one it is sure of;
#             a model only chooses among the few things plain code found, in one small form;
#   check     before the step: who chose it, what kind of thing it is, whether it can be taken back;
#   do        press it the way that works here, or type the user's own text into a field;
#   check     after the step: what it brought up, what went away, whether a state changed. Where nothing changed,
#             the general way broke: another way is tried, and the way that worked is remembered for the program;
#   again     until what was asked for is done, as far as the window shows, or nothing here leads further.
# How much is asked is the user's choice (LEVELS). The owner chose on 2026-12-12 "One yes per task", and that a
# thing the model chose on the way is not asked about where it can be undone: a step that only opens or moves is
# done and said. Still asked every time: a thing that changes something and that the user's words do not name,
# and anything that may not be possible to take back. Text is only ever typed where it is the user's own.
# How much a model is shown and trusted with follows the model and the computer (profile), never one number for all.
# What reads the window and presses things is in universaltools.py. No NVDA dependencies.

import collections
import re

from . import guide, tries

# The tool, and the kind of request, that works a task out.
TOOL = "work_out"

# How much the user is asked while a task is worked out.
ASK_TASK, ASK_FINAL, ASK_STEP = "task", "final", "step"
LEVELS = (ASK_TASK, ASK_FINAL, ASK_STEP)
# The user's choice not to have a task worked out at all: a part no job fits is then planned ahead, as before.
OFF = "off"
LEVEL_NAMES = {
	ASK_TASK: "One yes for the task, then it goes on and says each step",
	ASK_FINAL: "Only before what cannot be taken back",
	ASK_STEP: "Before every step",
}

# What a step does to the program: it only opens or moves (a menu, a tab, a field given the focus), it changes
# something, or it may not be possible to take back.
OPENS, CHANGES, FINAL = "opens", "changes", "final"
PRESS, TYPE = "press", "type"
# The ways a thing is pressed, the least risky first: its own action (NVDA's, the page's), the keyboard with the
# focus on it, one click of the mouse in its middle.
OWN, KEYS, MOUSE = "its own action", "the keyboard", "the mouse"
WAYS = (OWN, KEYS, MOUSE)

# The kinds of thing (guide.KINDS) whose press only opens something or moves the focus: Escape, or going back,
# undoes it.
_OPENING_KINDS = frozenset((
	"menu", "menu button", "tab", "tree item", "list item", "drop-down button", "combo box", "link", "edit field"))
# A name that ends in three dots opens a dialog: Windows' own convention for menus and buttons.
_OPENS_MORE = re.compile(r"(\.\.\.|…)\s*$")
FIELD_KINDS = ("edit field", "combo box")
# A program's own question: a dialog that brings up nothing but answers. It is the user's to answer.
_ANSWERS = frozenset((
	"yes", "no", "ok", "cancel", "retry", "abort", "ignore", "continue", "close", "skip", "replace", "overwrite",
	"save", "don't save", "dont save", "do not save", "discard", "keep", "allow", "deny", "accept", "decline",
	"yes to all", "no to all", "not now", "later", "apply"))
# Plain code's best is taken for a model that does not choose only where it shares this much with what is wanted.
PLAIN_BEST = 0.3
# Steps in a row that changed nothing before the walk stops.
QUIET = 2

# The one question for a task: yes; not this way, which has the task planned ahead instead, as it was before there was
# a loop (a wrong first step must never end the request); or no.
YES_GO = ("Yes, go ahead", "No, not that way; plan it instead", "No, leave it")
YES_PRESS = ("Yes, press it", "No, stop here")
YES_TYPE = ("Yes, type it", "No, stop here")
GO_ON_THERE = ("Yes, go on there", "No, stop here")
OTHER_WAY = ("Yes, try it another way", "No, stop here")
# For a thing the request does not name: the user may say that it is not the one, and VisionClaw looks further.
NOT_THAT = ("Yes, press it", "No, not that one; look further", "No, stop here")
NOT_THAT_MOST = 2

NOTHING_HERE = "Nothing in the window in front is clearly the way to do this."
NOT_THAT_WAY = "You said that is not the way, so nothing was pressed."
# Kinds of thing whose press leaves something open that Escape closes again.
_MENU_KINDS = frozenset(("menu", "menu item", "menu button", "drop-down button", "combo box"))
STILL_OPEN = "What the last step opened is still open; Escape closes it."
SAID_NO = "You said no, so nothing was done."


def level(value):
	"""A setting's value as one of LEVELS: the owner's choice, one yes for the task, where it is none of them."""
	return value if value in LEVELS else ASK_TASK


# --- The model: how much it is shown and trusted with ---

Profile = collections.namedtuple("Profile", (
	"offered",     # how many things it is shown to choose among
	"rounds",      # the most steps for one task
	"chooses",     # whether it is asked to choose at all; else plain code's best is taken
	"mayDecline",  # whether it may say that none of the things leads there
))
# What each size of model is shown. A very small model takes "none of these" at random and is not asked to choose
# (guidetools.choose, measured for the guided walk); a model of many billions of parameters is shown more.
TINY_OFFERED, SMALL_OFFERED, OFFERED, LARGE_OFFERED = 4, 6, guide.MAX_OFFERED, 10
# Billions of parameters in all from which a model counts as large here.
LARGE_B = 20.0
MIN_ROUNDS, ROUNDS, MAX_ROUNDS = 5, guide.MAX_STEPS, 12


def profile(entry=None, usual=None):
	"""How the loop adapts to the model that chooses and to this computer. entry: the model's facts from the catalog
	(small, suggest, moe, totalB); usual: how long one question to it takes here, in seconds (claw/pace.py), or None
	where that is not known yet. A model nothing is known of is treated as an everyday one."""
	entry = entry or {}
	tiny = entry.get("suggest") is False
	small = tiny or bool(entry.get("small"))
	try:
		total = float(entry.get("totalB") or 0)
	except (TypeError, ValueError):
		total = 0.0
	large = not small and (entry.get("moe") is True or total >= LARGE_B)
	offered = TINY_OFFERED if tiny else SMALL_OFFERED if small else LARGE_OFFERED if large else OFFERED
	rounds = MIN_ROUNDS if tiny else ROUNDS
	# A model that answers fast here may take more steps in the same time; a slow one takes fewer, so that a task
	# does not keep the user waiting for minutes (the same bounds as the other ways of claw/tries.py).
	if usual is not None and not tiny:
		if usual <= tries.FAST:
			rounds = MAX_ROUNDS
		elif usual >= tries.SLOW:
			rounds = max(MIN_ROUNDS, ROUNDS - 2)
	return Profile(offered, rounds, not tiny, not tiny)


# --- What the user's words hold ---

_QUOTED = re.compile(r"[\"“”]([^\"“”]{1,300})[\"“”]")
_CALLED = re.compile(
	r"\b(?:called|named|titled)\s+(.{1,120}?)(?=$|[,.;!?](?:\s|$)|\s+(?:and|then|in|into|to|on|inside|under)\b)", re.IGNORECASE)
_FILE_NAME = re.compile(r"(?<![\w./\\@:-])([\w-]{1,60}\.[A-Za-z][A-Za-z0-9]{1,4})(?![\w/\\@-])")
# Endings of web addresses: "example.com" is a place on the internet and no file's name to type.
_WEB_ENDINGS = frozenset(("com", "org", "net", "io", "gov", "edu", "co", "uk", "de", "fr", "es", "it", "nl", "ca", "au", "us", "info", "app", "dev"))


def ownText(goal):
	"""The text the user's own words give to be typed, in order: what stands in quotes, what follows "called" or
	"named", and a file's name written with its ending. Only ever the user's own text: nothing a model wrote is
	typed by this loop."""
	text = " ".join(str(goal or "").split())
	found = []

	def add(piece):
		piece = piece.strip().strip("\"“”'").strip()
		if piece and not any(piece.lower() in other.lower() for other in found):
			found.append(piece)

	for match in _QUOTED.finditer(text):
		add(match.group(1))
	for match in _CALLED.finditer(text):
		add(match.group(1))
	for match in _FILE_NAME.finditer(text):
		name = match.group(1)
		if name.rsplit(".", 1)[-1].lower() not in _WEB_ENDINGS:
			add(name.rstrip("."))
	return found


def isFileName(text):
	return bool(_FILE_NAME.fullmatch(str(text or "").strip()))


def named(goal, thing):
	"""Whether the user's own words name a thing: every telling word of its name is in them, itself, not as a word
	that only means the same. "Save as" is named by "save this as report.txt"; File is not."""
	has = set(guide._stems(thing.name))
	return bool(has) and has <= set(guide._stems(goal))


# Words that say what is to be done and name nothing of a window.
_DOING = frozenset(guide._stems(
	"turn switch set make show hide open close go put take start stop enable disable change select choose press click "
	"check uncheck toggle let give bring move please would like could tell find on off"))


# Words that say what kind of thing something is: "the view menu" is View, and says nothing more than that.
_KIND_WORDS = frozenset(guide._stems("menu tab button dialog list item box field link icon panel pane"))


def _besides(thing):
	"""The words that add nothing to a thing's name in a request: what is to be done, and what kind of thing it is."""
	return _DOING | _KIND_WORDS | frozenset(guide._stems(thing.kind))


def meant(goal, thing, typed=()):
	"""Whether the user's own words mean this thing: they name it whole (named), and its name is at least half of
	what they say besides the text to be typed and the words that only say what is to be done. "Word wrap" is what
	"turn on word wrap" means; "Play" is not what "play the songs in random order" means, and a tab called Message
	is not what "ask for a read receipt for this message" means. Measured on 2026-12-12 (tests/live_universal.py):
	taking a name that the words merely hold pressed Play and the Message tab."""
	if not named(goal, thing):
		return False
	rest = str(goal or "")
	for piece in typed or ():
		rest = rest.replace(piece, " ")
	has = set(guide._stems(thing.name))
	besides = _besides(thing)
	said = [word for word in guide._stems(rest) if word in has or word not in besides]
	# More than half: "play it backwards" does not mean Play, which is one of its two telling words. Measured on
	# 2026-12-12: with half, plain code was sure of Play there, and of nothing else.
	return bool(said) and 2 * sum(1 for word in said if word in has) > len(said)


# Words that ask for a thing to be brought up, and for nothing to be done with it.
_SHOWING = frozenset(guide._stems("open show go bring display take see switch"))


def whole(goal, thing, typed=()):
	"""Whether bringing a thing up is all of what the user's words ask for: they mean it (meant), they ask for it to
	be opened, shown or gone to, and besides the text to be typed and the words that only say what is to be done they
	say nothing else. "Open the equalizer" is done once the Equalizer is open. "Print this" is not done once Print...
	opened its dialog, and "go to the controller settings" says more than Controller."""
	if not meant(goal, thing, typed):
		return False
	rest = str(goal or "")
	for piece in typed or ():
		rest = rest.replace(piece, " ")
	has = set(guide._stems(thing.name))
	words = guide._stems(rest)
	besides = _besides(thing)
	return any(word in _SHOWING for word in words) and all(word in has or word in besides for word in words)


# Kinds whose press only opens, shows or selects, whatever the name says: a tab called Format Text formats nothing.
_ONLY_OPENS = frozenset((
	"menu", "menu button", "tab", "tree item", "list item", "drop-down button", "combo box", "edit field"))


def effect(thing):
	"""What pressing a thing does, as far as its kind and name tell: OPENS, CHANGES or FINAL."""
	if thing.kind in _ONLY_OPENS or getattr(thing, "opens", None):
		# Its kind only opens, or the program itself says that pressing it opens something (guide.Thing.opens).
		return OPENS
	if guide.isFinal(thing.name):
		return FINAL
	if thing.kind in _OPENING_KINDS or _OPENS_MORE.search(thing.name) or guide._OPENERS.match(thing.name):
		return OPENS
	return CHANGES


# --- One look ---

Seen = collections.namedtuple("Seen", ("things", "title", "program", "poor", "web"))


def seen(found):
	"""What a look gave, as Seen: (things, title, program) as the guided walk's look gives it, with whether NVDA
	knows next to nothing of the window (poor: its picture was read) and whether it is a web page, where the
	add-on's side says so."""
	found = tuple(found)
	things, title, program = found[:3]
	poor = bool(found[3]) if len(found) > 3 else False
	web = bool(found[4]) if len(found) > 4 else False
	return Seen(list(things), guide._clean(title), guide._clean(program), poor, web)


def _usable(things):
	return [thing for thing in things if thing.name and thing.usable]


def _plainWords(text):
	"""Every word of a text, the small ones too: "Save as..." is save, as."""
	return re.findall(r"[a-z0-9]+", str(text or "").lower())


# How many times the model is offered a further handful of the window's things after it said that none leads there.
BATCHES = 3
# From this many points a thing is in the first handful: it is about the request by its words, or the last step
# brought it up. The things that were there before come only after the model said that none of these leads there.
FIRST_POINTS = 0.06


def handfuls(ranked, size, fresh=(), elsewhere=False):
	"""The candidates as the handfuls a model is offered one after the other, at most BATCHES, each at most `size`
	things. Where the last step brought something up: first everything it brought up, with the things that are about
	the request by their words, and only then the things that were there before (a step was taken for what it brings
	up; measured on 2026-12-12: offered among the things that were there before, Qwen3.5 9B left the page it had just
	opened). Where it brought up nothing, as at the first look: all of them in their order.
	elsewhere: the user said of a thing the last step brought up that it is not the one. Then the things that were
	there before come first: what was opened was most likely the wrong place (measured on 2026-12-12: offered the
	rest of a wrong menu again, Qwen3.5 9B chose from it a second and a third time)."""
	fresh = {str(name).lower() for name in fresh or ()}
	first = [thing for points, thing in ranked if fresh and (thing.name.lower() in fresh or points > FIRST_POINTS)]
	rest = [thing for _points, thing in ranked if thing not in first]
	if elsewhere and first and rest:
		first, rest = rest, first
	groups = [first[index:index + size] for index in range(0, len(first), size)]
	groups += [rest[index:index + size] for index in range(0, len(rest), size)]
	return groups[:BATCHES]


def candidates(goal, things, done, fresh, remembered, most=None):
	"""The things one step may press, in the order they are worth offering: [(points, thing)], and the one plain code
	is sure of, or None. First as the guided walk ranks them (guide.offer): by the user's own words and the words
	menus use for the same, a thing a remembered line about the goal names, the things that open more of the program.
	Then what the last step brought up, then the window's other things, those that open something first: a model can
	tell by its meaning what plain words do not (Shuffle for "in random order", Layout for "turn the page sideways").
	Measured on 2026-12-12: offered only what shares a word, the model could not reach 8 of 16 tasks. A field to
	type in is never among them: it is typed into, with the user's own text, or left to the user.
	most: no longer cuts the list; the loop offers it a handful at a time."""
	ranked, sure, _asked = guide.offer(goal, things, done, fresh, remembered)
	ranked = [(points, thing) for points, thing in ranked if thing.kind != "edit field"]
	typed = ownText(goal)
	if sure is not None and (sure.kind == "edit field" or not meant(goal, sure, typed)):
		sure = None
	if sure is None and ranked:
		# The user's own words decide which thing is meant: among the things they mean, the one that covers the most
		# of them. "Save this as report.txt" means Save as, not Save; "save this" means Save.
		said = set(_plainWords(goal))
		whole = []
		for _points, thing in ranked:
			words = _plainWords(thing.name)
			if words and all(word in said for word in words) and meant(goal, thing, typed):
				whole.append((len(words), thing))
		whole.sort(key=lambda found: -found[0])
		if whole and (len(whole) == 1 or whole[0][0] > whole[1][0]):
			sure = whole[0][1]
	gone = {name.lower() for name in done}
	kept = {thing.name.lower() for _points, thing in ranked}
	rest = [thing for thing in _usable(things)
		if thing.kind != "edit field" and thing.name.lower() not in gone and thing.name.lower() not in kept]
	more, seenNames = [], set()
	for points, group in (
			(0.06, [thing for thing in rest if thing.name.lower() in fresh]),
			(0.03, [thing for thing in rest if thing.name.lower() not in fresh and effect(thing) == OPENS]),
			(0.0, [thing for thing in rest if thing.name.lower() not in fresh and effect(thing) != OPENS])):
		for thing in group:
			if thing.name.lower() not in seenNames:
				seenNames.add(thing.name.lower())
				more.append((points, thing))
	# The best first; among equals, the order of the window. What the last step brought up comes before the things
	# that only open more of the program, where neither is about what is wanted by its words.
	return sorted(list(ranked) + more, key=lambda found: -found[0]), sure


def fieldFor(goal, text, things, fresh, typedInto):
	"""The field the user's text is typed into now, or None while no field fits: a field the user's words name; for
	a file's name, a field for a name; else the one field the last step brought up. Never a field that was typed
	into already."""
	fields = [thing for thing in _usable(things) if thing.kind in FIELD_KINDS and thing.name.lower() not in typedInto]
	if not fields:
		return None
	new = [field for field in fields if field.name.lower() in fresh]
	if isFileName(text):
		for field in new or fields:
			if "name" in guide._stems(field.name):
				return field
	# A field the user's words name, whole: "type cats into the search box" names Search; "save this as" does not
	# name Save as type.
	rest = goal.replace(text, " ")
	called = [field for field in fields if named(rest, field)]
	if len(called) == 1:
		return called[0]
	edits = [field for field in new if field.kind == "edit field"]
	if len(edits) == 1:
		return edits[0]
	return new[0] if len(new) == 1 else None


def programAsks(goal, things, fresh):
	"""Whether what the last step brought up is a question of the program's own: nothing but answers (Yes, No,
	Save, Don't save, Cancel), none of which the user's words name. That is the user's to answer; VisionClaw never
	answers it for them. Returns the answers' names, or ()."""
	new = [thing for thing in _usable(things) if thing.name.lower() in fresh]
	if len(new) < 2 or any(thing.kind in FIELD_KINDS for thing in new):
		return ()
	if not all(thing.name.lower().strip(" .!") in _ANSWERS for thing in new):
		return ()
	if any(named(goal, thing) for thing in new):
		return ()
	# Every answer the window has now, also one that an earlier window had under the same name (Cancel).
	return tuple(thing.said() for thing in _usable(things) if thing.name.lower().strip(" .!") in _ANSWERS)


def chooseQuestion(goal, numbered, program="", title="", done=(), remembered=(), mayDecline=True):
	"""The question to the model that chooses the next thing: what the user wants in their own words, where they
	are, what was done so far, the few remembered lines, and the things found. Plain sentences, no example."""
	parts = [f"The user wants to: \"{goal}\""]
	if program or title:
		parts.append("They are in: " + ", ".join(part for part in (program, f"window {title}" if title else "") if part) + ".")
	if done:
		parts.append("Done so far: " + "; ".join(done) + ".")
	if remembered:
		parts.append("Known from before:\n" + "\n".join(f"- {line}" for line in remembered))
	parts.append(f"Things in the window:\n{numbered}")
	parts.append("Which one is pressed next? Give its number" + (", or 0 if none leads there." if mayDecline else "."))
	return "\n".join(parts)


# --- A request that has nothing to do with the window ---
#
# There is no check of its own for it. Where the model that chooses says at the first look that none of the window's
# things leads there, nothing is done or asked and the caller plans another way (Outcome.nothing). Where it chooses a
# thing all the same, the one question before the first step names that step, and "No, not that way; plan it instead"
# has the same end.
#
# A check of its own was built, measured and taken out on 2026-12-12 (tests/live_universal.py, five sets of nineteen
# tasks, sixteen about the made-up program and three that have nothing to do with it): where no thing of the window
# shared a word with the request, a model was asked one yes or no, "Is what they asked for done inside this window?".
# It saw only the window's first things and said no to requests whose control was inside a menu: Qwen3.5 9B to 6 of
# the 59 it was asked about, Qwen4 35B A3B to 30 of 59; those went to the blind plan. With the check the 9B ended
# right on 68 of the 80 tasks about the program and Qwen4 on 44; without it on 72 and 68. What the check spared was
# one question for a request that has nothing to do with the program, which only the 9B asks (15 of 15; Qwen4 says
# that none of the things leads there, 15 of 15). Nothing was pressed for such a request either way. Asked whether it
# is "something this program does", the 9B said yes to all but 2 of 15 such requests, which spares nothing. Do not
# bring such a check back without measuring it on the smallest and the largest model on the disk.

# --- The questions to the user ---

def firstQuestion(goal, program, first):
	"""The one yes for a task (ASK_TASK): what will be worked out, where, how, and the first step."""
	where = f" in {program}" if program else ""
	return (
		f"No ready-made job fits this, so VisionClaw works it out{where}, one small step at a time: {goal}. It says "
		"each step as it takes it, and still asks before anything that may not be possible to take back and before a "
		f"thing your words do not name that changes something. The first step: {first}. Go ahead?")


def stepWords(move):
	"""A step in words: press the Save as menu item; type what you said into the File name edit field."""
	if move.did == TYPE:
		return f"type what you said into {move.thing.said()}"
	return f"press {move.thing.said()}"


def question(asking, move, goal, number, title=""):
	"""The question before a step, with its choices, or None where the step is done and said without one.
	ASK_STEP: every step. Else: a thing that may not be possible to take back, always; a thing the user's words name,
	or one that only opens or moves, never; any other thing, which the model or plain code chose and which changes
	something, always, in a sentence that says who chose it."""
	thing = move.thing
	where = f"In {title}: " if title else ""
	if move.did == TYPE:
		if asking != ASK_STEP:
			return None
		return f"{where}Step {number}: {stepWords(move)[:1].upper()}{stepWords(move)[1:]}?", YES_TYPE
	if asking == ASK_STEP:
		return where + guide.stepQuestion(number, thing, goal), YES_PRESS
	what = effect(thing)
	if what == FINAL:
		return (
			f"{where}Step {number}: {thing.said()} looks like the way to {goal}. Pressing it may not be possible to take "
			"back. Press it?"), YES_PRESS
	if what == OPENS or meant(goal, thing, ownText(goal)):
		return None
	who = "the model" if move.byModel else "VisionClaw"
	return (
		f"{where}Your request does not name {thing.said()}; {who} chose it as step {number} towards this: {goal}. "
		"It changes something. Press it?"), YES_PRESS


def notNamed(asking, move, goal):
	"""Whether the question before a step is the one about a thing that changes something and that the user's words
	do not name: the one question to which "not that one" is an answer."""
	return (asking != ASK_STEP and move.did == PRESS and effect(move.thing) == CHANGES
		and not meant(goal, move.thing, ownText(goal)))


# --- What a step did ---

def brought(before, after, known):
	"""What a step changed in what is in front: (the names that are new, never seen in this walk; the names that
	went away; whether the window's title changed). known: every name seen so far in this walk, so that coming back
	to a window that was there before brings up nothing new."""
	old = {thing.name.lower() for thing in before.things if thing.name}
	now = {thing.name.lower() for thing in after.things if thing.name}
	new = [thing.name for thing in after.things if thing.name and thing.name.lower() not in known]
	return new, sorted(old - now), after.title != before.title


def broughtText(after, new, retitled):
	"""What a step brought up, in a sentence: another window, and the things that were not there before."""
	parts = []
	if retitled and after.title:
		parts.append(f"The window in front is now {after.title[:80]}.")
	if new:
		fresh = {name.lower() for name in new}
		names = [thing.said() for thing in after.things if thing.name.lower() in fresh]
		more = f", and {len(names) - guide.LIST_SHOWN} more" if len(names) > guide.LIST_SHOWN else ""
		parts.append("New here: " + ", ".join(names[:guide.LIST_SHOWN]) + more + ".")
	return " ".join(parts)


def stateChanged(thing, after):
	"""Whether a thing that is checked or not is the other way round after its press, where both are known."""
	if thing.checked is None:
		return False
	for other in after.things:
		if other.name.lower() == thing.name.lower() and other.kind == thing.kind:
			return other.checked is not None and other.checked != thing.checked
	return False


def waysFor(thing, known=None):
	"""The ways to press a thing, in the order they are tried: the way that worked before in this program for this
	kind of thing first (known), then the least risky."""
	order = list(WAYS)
	if known in order:
		order.remove(known)
		order.insert(0, known)
	return order


def wayOut(now, thing):
	"""Where the general way broke: what can be tried instead, by where the user is, as one sentence with the words
	that ask for it. Plain code; nothing is done because of it."""
	if now.poor:
		return (
			"This window tells NVDA almost nothing, as a game or a window a program draws itself does. NVDA+Alt+O opens "
			"the overlay with the things read from its picture, where the arrow keys move and Enter clicks; or say: "
			"make this program accessible.")
	if now.web:
		return (
			f"To find out why, say: check this page for accessibility problems. To have {thing.name} pressed by a key of "
			f"its own from now on, say: give this page a hotkey that clicks {thing.name}.")
	return (
		f"To find out why, say: inspect this window. To have {thing.name} pressed by a key of its own from now on, say: "
		f"give this program a hotkey that clicks {thing.name}.")


def routeLine(goal, steps):
	"""What worked, as one line for the program's learning scratchpad: the things in order, never the text that was
	typed. "" for fewer than two steps: one step needs no route."""
	if len(steps) < 2:
		return ""
	words = []
	for step in steps:
		words.append(f"type the text into {step['name']}" if step["did"] == TYPE else f"press {step['name']}")
	return f"To {goal.rstrip('.!? ')}: " + ", then ".join(words) + "."


Move = collections.namedtuple("Move", ("did", "thing", "text", "byModel"))


class Outcome:
	"""How a walk ended. text: what the user is told, whole. steps: what was done, in order, as plain facts.
	reached: True where the window shows that what was asked for is done, as far as plain code can tell; False where
	it stopped before; None where nothing was done. nothing: nothing here was about it at the first look, so nothing
	was done or asked, and the caller may plan another way. declined: the user said no, to the task or to a step of it.
	broke: where the general way broke (the thing, the ways tried), or None. route: the line that says what worked."""

	def __init__(self):
		self.text, self.steps, self.reached, self.nothing, self.declined = "", [], None, False, False
		self.broke, self.route, self.handed = None, "", False


class Away(Exception):
	"""Raised by ask() where, after the user answered, the window in front is not the one the question was asked in:
	nothing more is done, and its sentence names both windows (claw/verify.py; the owner, 2026-11-24)."""


def work(goal, look, press, typeInto, choose, ask, say, prof, asking=ASK_TASK, check=None, pause=None, remembered=(),
		knownWay=None, learnWay=None, own=()):
	"""Work a task out. look() gives what is in front now (seen). press(thing, way) presses a thing one way: True
	where it was pressed, False where the user said no to it inside (a button that buys), None where that way cannot
	be used for this thing. typeInto(thing, text) types the user's text into a field: (worked, sentence), or None
	where the user said no. choose(goal, things, question) is the model's choice among a few things, as an index, or
	None for none of them. ask(question, choices) is the user's choice as an index, or None; it waits until the window
	the question was asked in is back in front and the focus is steady, and raises Away where another window is in
	front instead. say(sentence) tells the
	user a step as it is taken. prof: the model's profile. asking: one of LEVELS. knownWay(program, kind) gives the
	way that worked before, learnWay(program, kind, way) keeps one. own: programs that are never worked.
	Returns an Outcome."""
	check = check or (lambda: None)
	pause = pause or (lambda: None)
	asking = level(asking)
	out = Outcome()
	goal = " ".join(str(goal or "").split())
	now = seen(look())
	if not _usable(now.things):
		out.nothing, out.text = True, NOTHING_HERE
		return out
	program = now.program
	texts = ownText(goal)
	typedAll = list(texts)
	known = {thing.name.lower() for thing in now.things if thing.name}
	fresh, pressed, typedInto, said, doneWords = set(), [], set(), [], []
	# Things the user said are not the one: never offered again in this task.
	aside = []
	elsewhere = False
	agreed = asking != ASK_TASK
	quiet = 0
	opened = False
	brokeAt = None
	try:
		while len(out.steps) < prof.rounds:
			# The number of the step that is taken next. A thing the user said is not the one takes no step.
			number = len(out.steps) + 1
			check()
			# A question of the program's own is the user's to answer.
			answers = programAsks(goal, now.things, fresh)
			if answers:
				said.append(
					f"{now.title or 'The program'} asks something now, and that is yours to answer. Its choices: "
					+ ", ".join(answers) + ". VisionClaw stopped here.")
				out.handed = True
				break
			# A window that just opened and wants text the request does not give: VisionClaw makes no text up.
			wants = [thing for thing in _usable(now.things) if thing.kind == "edit field" and thing.name.lower() in fresh]
			if opened and wants and not texts:
				said.append(
					f"{now.title or 'What came up'} wants something typed, into " + ", ".join(thing.said() for thing in wants)
					+ ", and your request gives no text for it. That is yours to type. VisionClaw stopped here.")
				out.handed = True
				break
			# The next small step: the user's own text into a field that fits, else one thing pressed.
			move = None
			if texts:
				field = fieldFor(goal, texts[0], now.things, fresh, typedInto)
				if field is not None:
					move = Move(TYPE, field, texts[0], False)
			if move is None:
				ranked, sure = candidates(goal, now.things, pressed + aside, fresh, remembered)
				thing, byModel = sure, False
				if thing is None and ranked:
					if prof.chooses:
						# A handful at a time, the most likely first; where the model says that none leads there, the
						# next handful, at most BATCHES times.
						for things in handfuls(ranked, prof.offered, fresh, elsewhere):
							numbered = "\n".join(f"{index}. {one.said()}" for index, one in enumerate(things, 1))
							index = choose(goal, things, chooseQuestion(
								goal, numbered, now.program, now.title, doneWords, remembered, prof.mayDecline))
							if index is not None and 0 <= index < len(things):
								thing, byModel = things[index], True
								break
					elif ranked[0][0] >= PLAIN_BEST:
						thing = ranked[0][1]
				if thing is None:
					if not out.steps:
						out.nothing, out.text = True, NOTHING_HERE
						return out
					said.append(f"Nothing more here is clearly the way to {goal}. " + guide.hereText(now.things, now.title))
					break
				move = Move(PRESS, thing, "", byModel)
			# The one yes for the task, before the first step.
			if not agreed:
				answer = ask(firstQuestion(goal, program, stepWords(move)), list(YES_GO))
				if answer == 1:
					# Not this way: nothing was pressed, and the task may be planned ahead instead.
					out.nothing, out.text = True, NOT_THAT_WAY
					return out
				if answer != 0:
					out.declined, out.text = True, SAID_NO
					return out
				agreed = True
			asked = question(asking, move, goal, number, now.title if now.title and out.steps else "")
			if asked is not None:
				# A thing the request does not name: the user may say that it is not the one, and VisionClaw looks
				# further, at most NOT_THAT_MOST times in a task. A no to anything else stops there.
				further = notNamed(asking, move, goal) and len(aside) < NOT_THAT_MOST
				answer = ask(asked[0], list(NOT_THAT if further else asked[1]))
				if further and answer == 1:
					aside.append(move.thing.name)
					# It was among what the last step brought up: the other places of the window come first now.
					elsewhere = move.thing.name.lower() in fresh
					doneWords.append(f"not {move.thing.name}, as the user said")
					say(f"Not {move.thing.said()}. Looking further.")
					continue
				if answer != 0:
					said.append(f"Stopped before step {number}, which would have been to {stepWords(move)}, as you said.")
					out.declined = True
					break
			check()
			say(f"Step {number}: {stepWords(move)}.")
			way = ""
			if move.did == TYPE:
				result = typeInto(move.thing, move.text)
				if result is None:
					said.append(f"Stopped before step {number}: nothing was typed into {move.thing.said()}, as you said.")
					out.declined = True
					break
				worked, sentence = result
				if not worked:
					said.append(f"Step {number}: typing into {move.thing.said()} did not work. {sentence}".strip())
					break
				texts.pop(0)
				typedInto.add(move.thing.name.lower())
				pause()
				check()
				after = seen(look())
				new, gone, retitled = brought(now, after, known)
				said.append(f"Step {number}: typed what you said into {move.thing.said()}. {sentence}".strip())
				moved = True
			else:
				# Pressed the way that works here; where a press brings up nothing, the general way broke, and the next
				# way is tried. A thing that only opens is pressed again by itself; one that changes something only after
				# a yes, because it may then be done twice.
				order = waysFor(move.thing, knownWay(program, move.thing.kind) if knownWay else None)
				moved, tried, after, new, gone, retitled = False, [], now, [], [], False
				stopped = False
				for way in order:
					if tried and effect(move.thing) != OPENS:
						# A thing that changes something is never pressed a second way: that nothing VisionClaw can find
						# changed is no proof that nothing happened, and it could then be done twice. The answer says
						# so, with the words that press it the other way.
						break
					did = press(move.thing, way)
					if did is None:
						continue
					if did is False:
						said.append(f"Stopped before step {number}: {move.thing.said()} was not pressed, as you said.")
						out.declined = True
						stopped = True
						break
					tried.append(way)
					pause()
					check()
					after = seen(look())
					new, gone, retitled = brought(now, after, known)
					moved = bool(new or gone or retitled or stateChanged(move.thing, after))
					if moved:
						break
					if way != order[-1]:
						say(f"Pressing it by {way} brought up nothing.")
				if stopped and not tried:
					break
				if not tried:
					said.append(f"VisionClaw found no way to press {move.thing.said()} here.")
					out.broke = {"thing": move.thing.name, "kind": move.thing.kind, "ways": []}
					break
				way = tried[-1]
				if moved and way != order[0] and learnWay is not None:
					# The way that worked where the first one brought up nothing, or could not be used at all, is kept for
					# this program and kind of thing.
					learnWay(program, move.thing.kind, way)
				pressed.append(move.thing.name)
				what = broughtText(after, new, retitled)
				if not moved and effect(move.thing) == OPENS:
					# The general way broke here: every way was tried and nothing came up. That thing is set aside and
					# another is chosen from the same look; two in a row end the task, with what can be tried instead.
					said.append(f"Step {number}: pressing {move.thing.said()} brought up nothing, by " + ", ".join(tried) + ".")
					if out.broke is None:
						out.broke = {"thing": move.thing.name, "kind": move.thing.kind, "ways": tried}
						brokeAt = (now, move.thing)
					out.steps.append({"did": PRESS, "name": move.thing.name, "kind": move.thing.kind, "way": way, "moved": False})
					doneWords.append(f"pressed {move.thing.name}, which brought up nothing")
					quiet += 1
					now = after
					if quiet >= QUIET or number == prof.rounds or meant(goal, move.thing, typedAll):
						# Two in a row; or it was the very thing the user's words name: nothing else is tried for it.
						break
					continue
				how = f" by {way}" if way != OWN else ""
				if moved:
					said.append(f"Step {number}: pressed {move.thing.said()}{how}. {what}".strip())
				else:
					said.append(
						f"Step {number}: pressed {move.thing.said()}{how}. Nothing VisionClaw can find changed, so it cannot "
						f"tell whether that did it. If it did nothing, say: click {move.thing.name} with the mouse.")
				if stopped:
					break
			out.steps.append({
				"did": move.did, "name": move.thing.name, "kind": move.thing.kind, "way": way, "moved": moved,
				"byModel": move.byModel, "opened": bool(new) and move.did == PRESS})
			doneWords.append(("typed the text into " if move.did == TYPE else "pressed ") + move.thing.name)
			fresh = {name.lower() for name in new}
			elsewhere = False
			known |= {thing.name.lower() for thing in after.things if thing.name}
			now = after
			opened = bool(retitled and new)
			# Done, as far as the window shows: nothing is left to type, and the last press did something itself and
			# brought up nothing more to work. Where the press changed nothing VisionClaw can find, it cannot tell,
			# has said so, and stops: pressing on would be guessing.
			if move.did == PRESS and not texts and effect(move.thing) != OPENS and not fresh:
				out.reached = True if moved else None
				break
			# The thing that is all of what the user's words ask for was pressed, and something came of it: done.
			# "Open the equalizer" ends with the Equalizer open, not with a choice among what it shows.
			# Not where what came of it is a question of the program's own: that is the user's to answer, next round.
			if (move.did == PRESS and not texts and moved and whole(goal, move.thing, typedAll)
					and not programAsks(goal, now.things, fresh)):
				out.reached = True
				break
			if now.program.lower() in {name.lower() for name in own}:
				said.append("One of VisionClaw's own windows, or NVDA's, is in front now. VisionClaw does not work those, and stopped.")
				break
			if now.program.lower() != program.lower():
				if asking == ASK_TASK:
					if ask(
							f"Another program is in front now, {now.program or 'not known'}. Your yes was for {program}. "
							f"Go on there with this: {goal}?", list(GO_ON_THERE)) != 0:
						said.append(f"Stopped there, as you said. {now.program or 'Another program'} is in front.")
						break
				else:
					say(f"Another program is in front now, {now.program or 'not known'}. VisionClaw goes on there.")
				program = now.program
			quiet = 0 if moved else quiet + 1
			if quiet >= QUIET:
				said.append("The last two steps changed nothing VisionClaw can find, so it stopped. " + guide.hereText(now.things, now.title))
				break
			if number == prof.rounds:
				said.append(f"That was {prof.rounds} steps, the most VisionClaw takes for one task with this model. "
					+ guide.hereText(now.things, now.title))
	except Away as away:
		# Another window was in front after a question: nothing more is done, and what was done so far is said.
		said.append(f"{away} VisionClaw stopped here.")
	last = out.steps[-1] if out.steps else None
	if (not out.reached and not out.handed and last and last.get("did") == PRESS and last.get("moved")
			and last.get("kind") in _MENU_KINDS and last.get("opened")):
		# The task stopped right after a step that opened a menu or a list: it is not left open without a word.
		said.append(STILL_OPEN)
	if brokeAt is not None and not out.reached:
		# The general way broke on the way and the task was not done: what can be tried instead, by where the user is.
		said.append(wayOut(*brokeAt))
	if out.reached:
		said.append("That did it, as far as the window shows.")
		out.route = routeLine(goal, [step for step in out.steps if step.get("moved")])
	elif out.steps and out.reached is None:
		out.reached = False
	out.text = " ".join(part for part in said if part)
	return out
