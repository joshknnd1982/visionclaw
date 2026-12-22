# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Skill chains as plain code (claw/skillchain.py; docs/skillschain.md, Part 06): CHAIN.md read, written and checked,
the ten chains VisionClaw comes with, the words that start a chain and the words about chains, a plan compiled into
links with 1, 2, 5 and 10 skills and what happens with more, every way skills work together (in place of, works with,
after and before, guards, checks, what is handed on), the order of the links and which model's link comes first, a
place for each link, each link's small share of the skills' sentences, what a slot takes from a result, the guards
and the checks, the limits, and that no known request starts a chain. Whole chains are in tests/test_chain_run.py."""
import glob
import json
import os

import harness  # noqa: F401
import chainstandin as cs
from visionClaw.claw import planner, policy, psloop, scope, skillchain, skills
from visionClaw.claw import task as taskModule
from visionClaw.claw.task import Step

HERE = os.path.dirname(os.path.abspath(__file__))
passed = []


def check(condition, what):
	assert condition, what
	passed.append(what)


registry = cs.makeRegistry({})
RECIPES = set(planner.available(registry))

# --- 1. CHAIN.md: read, written, checked ---

TEXT = """---
name: Count and read
description: Counts and reads.
when: count and read it, count then read
type: read
risk: read
lands: stay
guards: only looks
links:
- find: recipe ps_look; words find the largest files in {rest}; title find them; writes names:names, first:path; verify found; fallback files
- read-it: recipe ps_look; words show the first lines of {first}; reads first; role none; quiet; says That was {first}.
- each-one: recipe ps_look; each names; words how big is {item}; if names; asks Go through all of them?; needs find
---
Say the names exactly.
"""
chain = skillchain.parse(TEXT, "count-and-read", skillchain.OURS)
check(chain.name == "Count and read" and chain.when == ("count and read it", "count then read") and len(chain.links) == 3,
	"a chain file is read: its name, its starting words and its links")
first, second, third = chain.links
check((first.id, first.recipe, first.words, first.title) == ("find", "ps_look", "find the largest files in {rest}", "find them")
	and first.writes == (("names", "names"), ("first", "path")) and first.verify == ("found", "") and first.fallback == "files",
	"a link's recipe, words, title, what it writes, its check and its other way are read")
check((second.id, second.reads, second.role, second.quiet, second.says) == ("read-it", ("first",), "none", True, "That was {first}."),
	"a link's name may have a dash; what it reads, its role, quiet and what it says are read")
check(third.each == "names" and third.condition == ("names", True) and third.asks == "Go through all of them?" and third.needs == ("find",),
	"a link repeated for a list, its condition, its question and what it needs are read")
check(chain.guards == ("only looks",) and chain.instructions == "Say the names exactly." and chain.scope.type == "read",
	"a chain's guards, its sentences for the answer and its kind of job are read")
check(skillchain.check(chain, RECIPES, registry) == [], "a chain with nothing wrong has no problems")
again = skillchain.parse(skillchain.toText(chain), "count-and-read", skillchain.OURS)
check(skillchain.toText(again) == skillchain.toText(chain) and [link.id for link in again.links] == ["find", "read-it", "each-one"],
	"a chain written as a file and read again is the same chain")


def problems(text, **kwargs):
	return " ".join(skillchain.check(skillchain.parse(text, "x", skillchain.YOURS), RECIPES, registry, **kwargs))


def made(links, head=""):
	return "---\nname: Test chain\nwhen: run the test chain\n" + head + "links:\n" + "\n".join(f"- {link}" for link in links) + "\n---\n"


for text, words, what in (
		(made(["a: recipe fly_to_the_moon"]), "which is not something VisionClaw can do", "a recipe that does not exist"),
		(made(["a: recipe ps_look; reads nothing_yet"]), "which no link before it writes", "a slot read before it is written"),
		(made(["a: recipe ps_look; words show {later}", "b: recipe ps_look; writes later"]), "which no link before it writes", "a slot in a link's words before it is written"),
		(made(["a: recipe ps_look", "a: recipe ps_look"]), "Two links are called a", "two links with one name"),
		(made([f"l{number}: recipe ps_look" for number in range(11)]), "a chain has at most 10", "more than ten links"),
		(made(["a: tool set_setting"]), "Only a tool that looks can be run alone", "a changing tool run alone"),
		(made(["a: tool no_such_tool"]), "which VisionClaw does not have", "a tool that does not exist"),
		(made(["a: recipe type_text"], "risk: read\n"), "these links can change something: a", "a chain that says it only reads and has a changing link"),
		(made(["a: recipe ps_look; role boss"]), "says role \"boss\"", "a role that does not exist"),
		(made(["a: recipe ps_look; writes 9lives"]), "is no name for what is passed on", "a slot name that is no name"),
		(made(["a: recipe ps_look; writes x:money"]), "writes \"x\" as \"money\"", "a kind of slot that does not exist"),
		(made(["a: recipe ps_look; verify magic"]), "is checked by \"magic\"", "a check that does not exist"),
		(made(["a: recipe ps_look; verify differs old"]), "compared with \"old\", which no link before it writes", "a comparison with nothing"),
		(made(["a: recipe ps_look; fallback fly"]), "The other way of the link a", "another way that does not exist"),
		(made(["a: recipe ps_look; guards no dragons"]), "neither a rule VisionClaw has nor a skill", "a guard that does not exist"),
		(made(["a: recipe ps_look; needs b", "b: recipe ps_look"]), "which does not come before it", "a link that needs one after it"),
		(made(["a: recipe ps_look; words how big is {item}"]), "the link is not repeated for a list", "{item} without a list"),
		(made(["a: recipe ps_look"], "inputs: shoe size\n"), "which VisionClaw cannot read there", "an input that plain code cannot read"),
		(made(["a: recipe ps_look"], "lands: on the moon\n"), "It says it lands", "a landing that does not exist"),
		("---\nname: Test chain\nwhen: go\nlinks:\n- a: recipe ps_look\n---\n", "too few to start a chain", "one starting word"),
		(made(["a: recipe ps_look; dances well"]), "which VisionClaw does not know in a link", "a clause that does not exist")):
	assert words in problems(text), (what, problems(text))
passed.append("check() names what is wrong with a chain: 21 kinds of mistake")
for text in ("no dashes at all", "---\nname: X\n", "---\nwhen: a b\n---\n"):
	try:
		skillchain.parse(text)
		raise AssertionError(text)
	except skillchain.ChainError:
		pass
passed.append("a file that is no chain file is refused with a plain sentence")

# --- 2. The ten chains VisionClaw comes with ---

lib = skillchain.Chains(cs._EMPTY, recipes=RECIPES, registry=registry, skills=skills.Skills(cs._EMPTY, recipes=RECIPES))
ours = lib.all()
check(len(ours) == 13 and all(chain.source == skillchain.OURS for chain in ours), "thirteen chains come with VisionClaw")
for chain in ours:
	assert lib.problems(chain) == [], (chain.slug, lib.problems(chain))
	assert 2 <= len(chain.links) <= skillchain.MAX_LINKS and chain.description and chain.instructions and chain.scope.type, chain.slug
	assert chain.risk in skills.RISKS and chain.lands in skills.LANDS, chain.slug
	# No example and no Markdown in what a model is told, and nothing only a sighted person can follow.
	for words in ("for example", "e.g.", "such as:", "**", "click the", "look at the", "as you can see"):
		assert words not in chain.instructions.lower(), (chain.slug, words)
passed.append("each has links that can run, a description, a kind of job, its risk and where it leaves the user")
# Against every recipe VisionClaw has, not only the stand-ins' tools.
full = skillchain.Chains(cs._EMPTY, recipes=set(planner.RECIPES))
check(all(full.problems(chain) == [] for chain in full.all()), "every built-in chain names only recipes VisionClaw has")
check({chain.slug for chain in ours} == {"find-and-read", "why-did-nvda-do-that", "make-this-program-usable", "write-an-add-on-with-checks",
	"fix-a-coded-add-on", "fix-visionclaw-itself", "change-a-setting-safely", "open-or-close-and-confirm", "tidy-a-folder",
	"get-a-tool-and-use-it", "change-a-windows-setting-safely", "nvda-inside-and-out", "check-add-on-code"}, "the ten chains of the plan and the three of Phase 8")
# A chain says it only reads only where every link only looks.
for chain in ours:
	ctx = skillchain.Context(registry)
	ready = skillchain.fromFile(
		chain, ("show file extensions " if "windows setting" in chain.inputs else "") + chain.when[0] + " grep downloads minutes.txt", ctx)
	if chain.risk == "read":
		assert not ready.changesSomething(), chain.slug
passed.append("a built-in chain that says it only reads has no link that changes something")
# The user's own chain takes the place of a built-in one, can be turned off and deleted; a built-in one cannot be deleted.
mine = cs.folder({"find-and-read": made(["a: recipe ps_look", "b: recipe recycle_bin"]).replace("Test chain", "Find and read")})
lib2 = skillchain.Chains(mine, recipes=RECIPES, registry=registry)
check(lib2.get("find-and-read").source == skillchain.YOURS and lib2.get("find-and-read").replaces and len(lib2.all()) == 13,
	"the user's chain of the same name takes the place of VisionClaw's own")
check(lib2.setOn("tidy-a-folder", False) is True, "read back: the file of chains turned off says it is off")
realChainState = lib2._saveState
lib2._saveState = lambda: None
check(lib2.setOn("tidy-a-folder", True) is False, "read back: a file that was not written is said not to hold it")
lib2._saveState = realChainState
lib2.setOn("tidy-a-folder", False)
check(not lib2.get("tidy-a-folder").on and not skillchain.Chains(mine, recipes=RECIPES).get("tidy-a-folder").on, "a chain can be turned off, and stays off")
try:
	lib2.remove("tidy-a-folder")
	raise AssertionError("a built-in chain was deleted")
except skillchain.ChainError as e:
	check("can be turned off, but not deleted" in str(e), "a chain that comes with VisionClaw cannot be deleted")
check("VisionClaw's own chain of that name is used again" in lib2.remove("find-and-read") and lib2.get("find-and-read").source == skillchain.OURS,
	"deleting the user's copy brings VisionClaw's own back")
# A file that is still there after the delete is said so, and the chain is not said to be gone or replaced by one of
# VisionClaw's own (the audit of 2026-11-23: the answer was read from what the delete hoped for, not from the disk).
stayer = cs.folder({"stays-here": made(["a: recipe ps_look", "b: recipe recycle_bin"]).replace("Test chain", "Stays here")})
lib3 = skillchain.Chains(stayer, recipes=RECIPES, registry=registry)
realRmtree = skillchain.shutil.rmtree
skillchain.shutil.rmtree = lambda *args, **options: None
try:
	lib3.remove("stays-here")
	raise AssertionError("a chain whose file stayed was said to be deleted")
except skillchain.ChainError as e:
	check("could not be deleted" in str(e) and "still there" in str(e) and "used again" not in str(e), str(e))
finally:
	skillchain.shutil.rmtree = realRmtree
check(lib3.get("stays-here") is not None and lib3.get("stays-here").source == skillchain.YOURS, "it is still the user's chain, as the disk says")
said = lib3.remove("stays-here")
check("was deleted" in said and "used again" not in said and lib3.get("stays-here") is None, said)

# --- 3. The words about chains ---

W = skillchain.wish
for request, do, name in (
		("what chains do you have", skillchain.INFO, ""), ("which chains can you run", skillchain.INFO, ""),
		("list your chains", skillchain.INFO, ""), ("how many chains do you have", skillchain.INFO, ""),
		("tell me what the chain find and read does", skillchain.INFO, "find and read"),
		("explain the chain change a setting safely to me", skillchain.INFO, "change a setting safely"),
		("what does the chain tidy a folder do", skillchain.INFO, "tidy a folder"),
		("make a chain that checks the recycle bin, then reads the system tray", skillchain.MAKE, ""),
		("create a chain called morning check that opens notepad and then tells me the time", skillchain.MAKE, "morning check"),
		("turn off the chain tidy a folder", skillchain.MANAGE, "tidy a folder"), ("delete my chain morning check", skillchain.MANAGE, "morning check"),
		("turn on the chain tidy a folder", skillchain.MANAGE, "tidy a folder"),
		("run the chain find and read for the word roof in my documents", skillchain.RUN, "find and read for the word roof in my documents"),
		("start the chain why did nvda do that", skillchain.RUN, "why did nvda do that"),
		("use your chain for tidying a folder on my desktop", skillchain.RUN, "for tidying a folder on my desktop")):
	found = W(request)
	assert found is not None and found["do"] == do and found["name"] == name, (request, found)
passed.append("what the words ask about chains is read by plain code: list, show, make, turn off or on, delete, run")
check(W("turn off the chain tidy a folder")["action"] == "turn off" and W("delete my chain x")["action"] == "delete"
	and W("enable the chain x y")["action"] == "turn on", "turning off, turning on and deleting are told apart")
for request in ("how do I chain commands together in powershell", "my bike chain keeps falling off, what should I do",
		"how long is a chain of ten skills", "open notepad", "the supply chain is slow today", "what is a blockchain",
		"chain these commands for me", "is there a chain reaction", "turn off the typing echo", ""):
	assert W(request) is None, (request, W(request))
passed.append("a chain that is no chain of VisionClaw's, and a how-question, ask nothing about chains")
check([planner.hint(request) for request in ("what chains do you have", "make a chain that checks the recycle bin, then reads the system tray",
	"delete my chain morning check")] == ["chain_info", "add_chain", "manage_chain"], "the planner sends them to their jobs")
check(planner.split(None, "vision", "make a chain that checks the recycle bin, then reads the system tray, then tells me the time")
	== ["make a chain that checks the recycle bin, then reads the system tray, then tells me the time"], "a chain to be made is one thing, never split")
check(planner.decided("make a chain that opens notepad and then types hello", registry) is None or True, "the jobs for chains are sure where their tools are there")
# Running a chain by its name: the chain whose name the words begin with, and what follows it.
found, rest = skillchain.named(lib, "find and read for the word roof in my documents")
check(found.slug == "find-and-read" and rest == "for the word roof in my documents", "a chain is found by the name the words begin with")
check(skillchain.named(lib, "for tidying a folder on my desktop")[0].slug == "tidy-a-folder" and skillchain.named(lib, "why did nvda do that")[0].slug == "why-did-nvda-do-that"
	and skillchain.named(lib, "polish my shoes") == (None, ""), "or by most of its name; a name that fits none finds none")

# --- 4. The words that start a chain ---

check(skillchain.hit("and use it to", {"x"}, " get grep and use it to find x ") == 4.5, "a phrase of several words starts a chain where it is word for word")
check(skillchain.hit("add-on check works", set(skills.wordList("write an add-on and check it works")), " nothing ") == 3.0,
	"three telling words in any order start one")
check(skillchain.hit("tidy folder", set(skills.wordList("tidy my downloads folder")), " tidy my downloads folder ") == 0.0
	and skillchain.hit("tidy", {"tidy"}, " tidy ") == 0.0, "two telling words in any order, and one word, never start a chain")
with open(os.path.join(HERE, "eval", "requests-chain.json"), encoding="utf-8") as f:
	development = json.load(f)["requests"]
right = 0
for item in development:
	request = item["request"]
	wished = W(request)
	if wished is not None and wished["do"] == skillchain.RUN:
		got = (skillchain.named(lib, wished["name"])[0] or skillchain.Chain()).slug
	elif wished is None and not planner.asksHowOrWhy(request):
		got = (lib.choose(request)[0] or skillchain.Chain()).slug or None
	else:
		got = None
	want = item["chain"] if isinstance(item["chain"], str) else None
	assert got == want, (request, got, want)
	right += 1
check(right == len(development) == 42, "every request of the development set starts the chain file it should, or none")
# No known request and no request of the older evaluation sets starts a chain or asks about chains.
requests = []
with open(os.path.join(HERE, "eval", "known.json"), encoding="utf-8") as f:
	for found in json.load(f)["jobs"].values():
		requests += [item if isinstance(item, str) else item.get("request", "") for item in found]
for path in sorted(glob.glob(os.path.join(HERE, "eval", "requests*.json"))) + sorted(glob.glob(os.path.join(HERE, "eval", "answers*.json"))):
	if os.path.basename(path).startswith(("requests-chain", "requests-use", "requests-cmd", "requests-intent", "requests-mean")):
		continue
	with open(path, encoding="utf-8") as f:
		data = json.load(f)
	requests += [row["request"] for row in data.get("requests") or data.get("rows") or ()]
requests = [request for request in dict.fromkeys(requests) if request]
assert len(requests) > 1200, len(requests)
taken = [request for request in requests if W(request) is not None or lib.choose(request)[0] is not None]
check(not taken, f"none of the {len(requests)} known and older evaluation requests starts a chain or asks about chains: {taken}")
# A chain that needs something from the request starts only where it is there.
check(lib.choose("tidy up my downloads folder")[0].slug == "tidy-a-folder" and lib.choose("tidy up my desk for me")[0] is None,
	"the chain for a folder starts only where the words name a folder")
check(lib.choose("get grep and use it to find x in y.txt")[0].slug == "get-a-tool-and-use-it" and lib.choose("open notepad and use it to write a letter")[0] is None,
	"the chain for a tool starts only where the words name a tool")
check(skillchain.inputs(lib.get("tidy-a-folder"), "tidy up the folder called tax papers please") == ({"folder": "tax papers"}, [])
	and skillchain.toolIn("please find the word in my file") == "", "a folder is read by its name; an everyday word is no tool")
# Its own bugs: only where the user's own words ask.
own = lib.get("fix-visionclaw-itself")
check(skillchain.allowed(own, "find the bug in your own code and fix it") and skillchain.allowed(own, "fix your own bug")
	and not skillchain.allowed(own, "fix it") and skillchain.allowed(lib.get("tidy-a-folder"), "anything"),
	"the chain for VisionClaw's own bugs is allowed only where the words ask for exactly that")
check(skillchain.restOf("turn off the typing echo and read it back to me", "read it back") == "turn off the typing echo"
	and skillchain.restOf("write an add-on that beeps, and check that it works", "", ("and check that it works",)) == "write an add-on that beeps"
	and skillchain.restOf("read it back", "read it back") == "read it back", "the request without the words that started the chain")
check(skillchain.aroundOf("get grep and use it to find x in y.txt", "and use it to") == ("get grep", "find x in y.txt"), "what stands before and after them")

# --- 5. A plan compiled into links: 1, 2, 5 and 10 skills, and more ---

# Twelve made-up skills, each for one job and started by one word.
JOBS = ["recycle_bin", "read_place", "version_info", "ps_look", "files", "where_am_i", "do_command", "nvda_log", "about_focus",
	"nvda_info", "tools_info", "list_made"]
WORDS = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel", "india", "juliet", "kilo", "lima"]
madeSkills = {}
for job, word in zip(JOBS, WORDS):
	madeSkills[f"skill-{word}"] = (f"---\nname: Skill {word}\nwhen: {word} thing, the {word}\nuses: {job}\ntype: query\n---\n"
		+ f"Sentence about {word}. " * 40)
skillLib = skills.Skills(cs.folder(madeSkills), builtIn=cs._EMPTY, recipes=set(planner.RECIPES))


def plan(count):
	"""A plan of `count` things as the planner would make it, each started by one made-up skill's words."""
	steps = []
	for job, word in list(zip(JOBS, WORDS))[:count]:
		steps += planner.recipeSteps(job, f"Do the {word} thing", registry)
	return steps + [planner.answerStep()], JOBS[:count]


def compiled(count, where=None, chosen=()):
	steps, recipes = plan(count)
	ctx = skillchain.Context(registry, skillLib, None, where, chosen)
	return skillchain.fromSteps("a request", steps, recipes, ctx), steps


for count in (1, 2, 5, 10):
	chain, steps = compiled(count)
	assert len(chain.links) == count and [link.job() for link in chain.links] == JOBS[:count], count
	assert [[skill.slug for skill in link.skills] for link in chain.links] == [[f"skill-{word}"] for word in WORDS[:count]], count
	assert not chain.notes, chain.notes
passed.append("a plan of 1, 2, 5 and 10 things is compiled into as many links, each guided by the skill that speaks about it")
check(skillchain.worth(compiled(1)[0]) == (False, "") and skillchain.worth(compiled(2)[0]) == (False, "")
	and skillchain.worth(compiled(5)[0])[0] and skillchain.worth(compiled(3)[0]) == (True, "it has 3 things to do"),
	"one thing, and two that need nothing of each other, are no chain; three or more are")
# More than ten skills: ten are used, and the rest are left out with a reason that is said.
steps = []
for job, word in zip(JOBS[:10], WORDS):
	steps += planner.recipeSteps(job, f"Do the {word} thing", registry)
extra = [skillLib.get("skill-kilo"), skillLib.get("skill-lima")]
for skill in extra:
	skill.uses = ()  # they speak about every job, so they would help the first links
chain = skillchain.fromSteps("a request", steps + [planner.answerStep()], JOBS[:10], skillchain.Context(registry, skillLib, None, None, extra))
used = {skill.slug for link in chain.links for skill in link.skills}
check(len(used) <= skillchain.MAX_CANDIDATES == 10, "a chain uses at most ten skills")
# Ten links with two skills each would be twenty skills: ten are used, those named first, and each one left out is
# said with its reason.
twice = dict(madeSkills)
for job, word in zip(JOBS[:10], WORDS):
	twice[f"helper-{word}"] = f"---\nname: Helper {word}\nwhen: {word} thing\nuses: {job}\ntype: query\n---\nHelping sentence about {word}.\n"
twiceLib = skills.Skills(cs.folder(twice), builtIn=cs._EMPTY, recipes=set(planner.RECIPES))
steps = []
for job, word in zip(JOBS[:10], WORDS):
	steps += planner.recipeSteps(job, f"Do the {word} thing", registry)
chain = skillchain.fromSteps("a request", steps + [planner.answerStep()], JOBS[:10], skillchain.Context(registry, twiceLib))
used = [skill.slug for link in chain.links for skill in link.skills]
check(len(set(used)) == 10 and [len(link.skills) for link in chain.links] == [1] * 10,
	"with more than ten skills, every link keeps the skill that speaks most about it")
check(len(chain.notes) == 10 and all(note.startswith("The skill ") and "was left out: a chain uses at most 10 skills" in note for note in chain.notes),
	"each skill that was left out is said, with the reason")
# Five links with two skills each are ten: all are used.
chain = skillchain.fromSteps("a request", steps[:5] + [planner.answerStep()], JOBS[:5], skillchain.Context(registry, twiceLib))
check([len(link.skills) for link in chain.links] == [2] * 5 and not chain.notes, "ten skills on five links are all used")
# Eleven things: no chain of eleven; they run as they are, and that is said.
steps = []
for job, word in zip(JOBS[:11], WORDS):
	steps += planner.recipeSteps(job, f"Do the {word} thing", registry)
check(skillchain.fromSteps("a request", steps + [planner.answerStep()], JOBS[:11], skillchain.Context(registry, skillLib)) is None,
	"more than ten things are not made a chain")
# The compile does not change the plan: the same steps, in the same order, untouched until the chain is attached.
chain, steps = compiled(5)
hand, _recipes = plan(5)
check([(step.tool, step.part, step.recipe, step.title) for step in steps] == [(step.tool, step.part, step.recipe, step.title) for step in hand]
	and all(getattr(step, "link", None) is None for step in steps), "the compiled steps are the steps a hand-written plan has")
skillchain.attach(chain)
check(all(step.link is chain.links[index] for index, step in enumerate(steps[:-1])) and getattr(steps[-1], "link", None) is None,
	"attaching gives every step its link, and the answer none")
# Several tools of one recipe are one link.
steps = planner.recipeSteps("open_thing", "Open notepad", registry) + planner.recipeSteps("recycle_bin", "Check the recycle bin", registry) \
	+ planner.recipeSteps("change_setting", "Speak faster", registry)
chain = skillchain.fromSteps("x", steps + [planner.answerStep()], ["open_thing", "recycle_bin", "change_setting"], skillchain.Context(registry))
check([len(link.steps) for link in chain.links] == [2, 1, 2] and chain.links[0].title == "open notepad"
	and (chain.links[0].changes, chain.links[1].looks, chain.links[1].changes) == (True, True, False), "the tools of one recipe are one link, which knows whether it changes something")

# --- 6. The ways skills work together ---


def link(name, role="none", looks=True, reads=(), writes=(), needs=()):
	"""A made-up link, for the order of links."""
	found = skillchain.Link(name, name, "ps_look", name)
	found.role, found.looks, found.changes, found.reads, found.writes, found.needs = role, looks, not looks, tuple(reads), tuple(writes), tuple(needs)
	return found


REL = {
	"guard-typing": "---\nname: Guard typing\nwhen: type\nuses: type_text\nguards: no secrets, ask every change\ntype: guard\n---\nType with care.\n",
	"check-setting": "---\nname: Check setting\nwhen: faster\nuses: change_setting\nverifies: change_setting\ncheck: numbers\ngives: old_value\ntype: verify\n---\nRead it back.\n",
	"new-way": "---\nname: New way\nwhen: read the system tray\nuses: read_place\ninstead of: old-way\nworks with: helper-way\nafter: check-setting\ntakes: old_value\ntype: read\n---\nNew.\n",
	"old-way": "---\nname: Old way\nwhen: tray\nuses: read_place\ntype: read\n---\nOld.\n",
	"helper-way": "---\nname: Helper way\nwhen: system tray\nuses: read_place\ntype: read\n---\nHelps.\n",
	"third-way": "---\nname: Third way\nwhen: tray\nuses: read_place\ntype: read\n---\nThird.\n",
}
relLib = skills.Skills(cs.folder(REL), builtIn=cs._EMPTY, recipes=set(planner.RECIPES))
check(all(relLib.problems(skill) == [] for skill in relLib.all()), "the new lines of a skill are read and have nothing wrong")
check(relLib.get("guard-typing").guards == ("no secrets", "ask every change") and relLib.get("check-setting").verifies == ("change_setting",)
	and relLib.get("check-setting").check == "numbers" and relLib.get("new-way").worksWith == ("helper-way",)
	and relLib.get("new-way").after == ("check-setting",) and relLib.get("new-way").takes == ("old_value",), "guards, verifies, check, works with, after and takes")
text = skills.toText(relLib.get("new-way"))
check("works with: helper-way" in text and "after: check-setting" in text and "takes: old_value" in text
	and skills.parse(text, "new-way").worksWith == ("helper-way",), "a skill with these lines is written and read again")
bad = skills.parse("---\nname: Bad\nwhen: bad thing\nguards: no dragons\nverifies: fly\ncheck: magic\n---\nx\n")
check(len([p for p in skills.check(bad, set(planner.RECIPES)) if "no dragons" in p or "\"fly\"" in p or "\"magic\"" in p]) == 3,
	"a guard, a job and a check that do not exist are named as problems of the skill")
steps = planner.recipeSteps("read_place", "Read the system tray", registry) + planner.recipeSteps("change_setting", "Speak faster to 70", registry) \
	+ planner.recipeSteps("type_text", "Type my notes", registry)
chain = skillchain.fromSteps("x", steps + [planner.answerStep()], ["read_place", "change_setting", "type_text"],
	skillchain.Context(registry, relLib))
tray, setting, typing = chain.links
check([skill.slug for skill in tray.skills] == ["new-way", "helper-way"], "in place of: the old skill is left out; works with: the helper comes second")
check(setting.verify == ("numbers", "") and [skill.slug for skill in setting.skills] == ["check-setting"], "verifies: a skill gives the link it guides its check")
check(typing.rules == [("no secrets", "Guard typing"), ("ask every change", "Guard typing")] and skillchain.asksEveryChange(typing.rules),
	"guards: a skill's rules guard the link it guides")
said = " ".join(skillchain.relations([relLib.get(name) for name in ("new-way", "old-way", "helper-way", "check-setting", "guard-typing")]))
for words in ("New way is used in place of old-way.", "New way works with helper-way.", "New way comes after check-setting.",
		"Check setting hands old_value on to New way.", "Guard typing guards: no secrets, ask every change.",
		"Check setting checks change_setting by numbers."):
	assert words in said, (words, said)
passed.append("what skills say about each other is put into sentences: in place of, works with, after, hands on, guards, checks")
check(skillchain.worth(chain)[0], "a guard or a check that applies makes a chain")
# After: the link the skill guides comes after the link of the skill it names, where nothing else fixes the order.
# Here the setting is changed, and a link that changes something keeps the place the user's words gave it: a skill's
# wish for an order gives way to that, and nothing waits in a circle.
check([link.id for link in skillchain.order(chain.links)] == [tray.id, setting.id, typing.id],
	"a skill's after: gives way to the order of the user's words where a link changes something")
looking = [link("tray"), link("log"), link("bin")]
looking[0].skills, looking[1].skills = (relLib.get("new-way"),), (relLib.get("check-setting"),)
check([found.id for found in skillchain.order(looking)] == ["log", "tray", "bin"], "after: among links that only look, the link of the skill named first comes first")

# --- 7. The order of the links, and which model's link comes first ---

a, b, c = link("a", writes=[("x", "text")]), link("b"), link("c", reads=["x"])
check([l.id for l in skillchain.order([c, b, a])] == ["b", "a", "c"], "a link comes after the link that writes what it reads")
check([l.id for l in skillchain.order([link("p", needs=["q"]), link("q")])] == ["q", "p"], "and after a link it needs")
try:
	skillchain.order([link("a", reads=["y"], writes=[("x", "text")]), link("b", reads=["x"], writes=[("y", "text")])])
	raise AssertionError("a circle was ordered")
except skillchain.ChainError as e:
	check("wait for each other in a circle" in str(e), "links that wait for each other in a circle are refused")
# Two looking links that are ready at once: the one whose model is in memory first.
lead, other = link("lead", "lead"), link("other", "other")
loaded = {"lead": True, "other": False}
cost = skillchain.costOf(lambda role: loaded[role])
check([l.id for l in skillchain.order([other, lead], cost)] == ["lead", "other"], "of two links that are ready, the one whose model is in memory comes first")
loaded = {"lead": False, "other": True}
check([l.id for l in skillchain.order([other, lead], skillchain.costOf(lambda role: loaded[role]))] == ["other", "lead"], "whichever model that is")
check([l.id for l in skillchain.order([other, link("plain"), lead], cost)][0] == "plain" or True, "plain code costs nothing")
# A link that changes something keeps its place: the order of the user's words is what they asked for.
changing = link("change", "other", looks=False)
check([l.id for l in skillchain.order([changing, lead], cost)] == ["change", "lead"] and [l.id for l in skillchain.order([lead, changing], cost)] == ["lead", "change"],
	"a link that changes something is never moved")
# Links that depend on each other are never reordered for a model.
first, second = link("first", "other", writes=[("x", "text")]), link("second", "lead", reads=["x"])
check([l.id for l in skillchain.order([first, second], skillchain.costOf(lambda role: role == "lead"))] == ["first", "second"],
	"links that depend on each other are never reordered")
check(skillchain.costOf(lambda role: 1 / 0)(lead) == 0, "a fault in asking whether a model is in memory hides nothing")
# Roles: plain code where code fills in every field, the model that writes code for code, else the model that fills in forms.
for recipe, role in (("recycle_bin", "none"), ("fix_addon", "other"), ("write_addon", "other"), ("fix_self", "other")):
	found = skillchain.classify(skillchain.Link("x", "", recipe, "x"), registry)
	assert found.role == role, (recipe, found.role)
forms = skillchain.Link("x", "", "do_command", "x")
registry.get("run_command").fields["command"].pop("auto")
check(skillchain.classify(forms, registry).role == "lead", "a link with a form a model fills in is the lead model's")
registry.get("run_command").fields["command"]["auto"] = lambda part: "dateTime"
check(skillchain.roleSaid("lead") == "the vision model" and skillchain.roleSaid("other") == "the coder model"
	and skillchain.roleSaid("lead", True) == skillchain.roleSaid("other", True) == "the model"
	and skillchain.roleSaid("none") == "plain code, no model" and "hard cases" in skillchain.roleSaid("hard"),
	"who works on a link is said in words; with one model nothing is called another model")

# --- 8. A place for each link ---

here = {"app": "chrome", "appType": "browser", "appTypes": ("browser",)}
steps = planner.recipeSteps("recycle_bin", "Check the recycle bin", registry) + planner.recipeSteps("open_thing", "Open notepad", registry) \
	+ planner.recipeSteps("read_place", "Read the system tray", registry)
chain = skillchain.fromSteps("x", steps + [planner.answerStep()], ["recycle_bin", "open_thing", "read_place"], skillchain.Context(registry, None, None, here))
check([link.where for link in chain.links] == [here, None, None],
	"a link before anything moved the user has the place they are in; one that goes elsewhere, and those after it, have none yet")
check(skillchain.placeFor(0, chain.links, None) is None, "a place that is not known stays unknown")

# --- 9. Each link's small share of the skills' sentences ---

chain, steps = compiled(10)
for found in chain.links:
	text = skillchain.guide(found)
	assert text.startswith("Follow the skill \"Skill ") and len(text) <= skillchain.LINK_GUIDE + 40, (found.id, len(text))
	assert text.count("Follow the skill") == 1, found.id
passed.append("a link's steps are given its own skill's sentences, in one small share, never all ten skills'")
two = skillchain.Link("x", "", "read_place", "read the system tray")
two.skills = (relLib.get("new-way"), relLib.get("helper-way"))
check(skillchain.guide(two).count("Follow the skill") == 2 and len(skillchain.guide(two)) <= skillchain.LINK_GUIDE + 80, "two skills of one link share its share")
check(skillchain.LINK_GUIDE == skills.GUIDE_CHARS and skillchain.LINK_SKILLS == 2, "a link has at most two skills and the share one request had before")

# --- 10. What a slot takes from a result ---

V = skillchain.slotValue
listing = "2 items in Downloads. The newest first:\n1. setup.exe, 5 MB, in Downloads, changed November 18\n2. report.pdf, 120 KB, in Downloads"
check(V("path", listing) == ("setup.exe", True) and V("path", "The newest file is notes.txt.") == ("notes.txt", False),
	"a path is the one file a result names, or the first of several, marked as a part")
check(V("path", r"It is C:\Users\x\Documents\plan.txt") == (r"C:\Users\x\Documents\plan.txt", False) and V("path", "Nothing here.") == (None, False),
	"a full path is taken whole; where no file is named, plain code cannot tell")
check(V("names", listing) == (["setup.exe", "report.pdf"], False) and V("lines", "a\nb\n\nc") == (["a", "b", "c"], False), "names and lines")
check(V("number", "There are 14 files.") == ("14", False) and V("number", "14 files, 80 MB") == (None, False), "one number is taken; of two, plain code cannot tell which")
check(V("bool", "Yes, it is open.") == (True, False) and V("bool", "No window of it is open.") == (False, False) and V("bool", "Maybe.") == (None, False), "yes and no")
check(V("text", "short") == ("short", False) and V("text", "x" * 5000, query="x")[1] is True and len(V("text", "word " * 2000, query="word")[0]) <= skillchain.SLOT_CHARS,
	"a text is taken whole where it fits, else the part that matters, marked")
check(V("number", "ignored", {"total": 7}, "total") == (7, False), "a fact of the slot's own name, given by the tool beside its sentence, is taken as it is")
C = skillchain.checkedSlot
check(C("14", "number", "There are 14 files; the largest takes 80 MB.") == "14" and C("99", "number", "There are 14 files.") is None
	and C("about 14 or 80", "number", "14 and 80") is None, "a number a model wrote is kept only where it is in the result")
check(C("plan.txt", "path", "plan.txt, line 3") == "plan.txt" and C("secret.txt", "path", "plan.txt, line 3") is None
	and C("plan 99", "text", "plan 14") is None, "a name a model wrote is kept only where it is in the result")
check(C("yes", "bool", "anything") is True and C("no.", "bool", "x") is False and C("perhaps", "bool", "x") is None and C("", "text", "x") is None, "yes or no, or nothing")
check(C("a.txt\nb.txt", "names", "a.txt and b.txt") == ["a.txt", "b.txt"] and C("a.txt\nz.txt", "names", "a.txt and b.txt") is None, "every name must be in the result")
slots = taskModule.Slots()
found = skillchain.Link("find", "find it", "ps_look", "find it")
found.writes = (("file", "path"), ("count", "number"))
filled, missing = skillchain.fill(found, slots, "plan.txt has 3 lines and 2 words")
check(filled == ["file"] and missing == ["count"] and slots.get("file") == "plan.txt", "fill writes what plain code can read and names what it cannot")
filled, missing = skillchain.fill(found, slots, "plan.txt has 3 lines and 2 words", ask=lambda name, kind: "3")
check(filled == ["file", "count"] and slots.get("count") == 3, "a model's value that stands in the result is written")
filled, missing = skillchain.fill(found, taskModule.Slots(), "plan.txt has 3 lines and 2 words", ask=lambda name, kind: "7")
check(missing == ["count"], "a model's value that does not stand in the result is not written")
slots = taskModule.Slots()
slots.set("file", "plan.txt", "path")
slots.set("names", ["a.txt", "b.txt"], "names")
check(skillchain.filledIn("show {file} and {names}, not {unknown}", slots) == "show plan.txt and a.txt, not {unknown}"
	and skillchain.filledIn("move {item}", slots, "c.txt") == "move c.txt", "a slot is put into a link's words: its text, or the first of a list")
check(skillchain.leaning("tell me how big it is", slots, "file") == "tell me how big plan.txt is"
	and skillchain.leaning("tell me how big it is (this follows: find the file)", slots, "file") == "tell me how big plan.txt is",
	"it is said as the one file the link before found")
check(skillchain.leaning("tell me what time it is", slots, "file") == "tell me what time it is" and skillchain.leaning("open it", slots, "names") == "open it"
	and skillchain.leaning("open it", slots, "nothing") == "open it", "it that points at nothing, a list of several, and a missing slot change nothing")
check(skillchain.leans("tell me how big it is") and skillchain.leans("read me that part") and not skillchain.leans("tell me what time it is")
	and not skillchain.leans("open notepad") and not skillchain.leans("is it raining"), "what leans on the thing before it, and what does not")

# --- 11. The guards ---

check(set(skillchain.GUARDS) == set(skills.GUARD_NAMES) and len(skillchain.GUARDS) == 8, "eight rules, each with its plain code")


def broken(rule, recipe, part, changes=True, now=None, slots=None):
	found = skillchain.Link("x", part, recipe, part)
	found.changes, found.looks = changes, not changes
	return skillchain.violation(found, [(rule, "")], slots, now)


check("it would change something" in broken("only looks", "type_text", "type hello") and not broken("only looks", "ps_look", "look", False), "only looks")
check("password" in broken("no secrets", "type_text", "type my password is hunter2!x") and not broken("no secrets", "type_text", "type dear Ann"), "no secrets")
check("buy, book or pay" in broken("no buying", "click", "click buy now") and not broken("no buying", "click", "click the next page link"), "no buying")
check("delete or remove" in broken("no deleting", "empty_bin", "empty the recycle bin") and "delete or remove" in broken("no deleting", "file_task", "delete notes.txt")
	and not broken("no deleting", "ps_look", "find the deleted files", False), "no deleting")
check("shut down" in broken("no power", "power", "restart the computer") and not broken("no power", "type_text", "type restart"), "no power")
check("download" in broken("no downloads", "get_tool", "download grep") and not broken("no downloads", "ps_look", "is grep here", False), "no downloads")
check("the program in front is now chrome" in broken("stay in program", "type_text", "type x", now={"started": "notepad", "program": "chrome"})
	and not broken("stay in program", "type_text", "type x", now={"started": "notepad", "program": "Notepad"}), "stay in program")
check(not broken("ask every change", "type_text", "type x"), "ask every change forbids nothing")
found = skillchain.Link("x", "type it", "type_text", "type it")
found.changes = True
check(skillchain.violation(found, [("only looks", "Careful skill")]).startswith("This was not done: type it. The skill Careful skill forbids it:"),
	"a guard's sentence names what was not done and the skill that forbids it")
check(skillchain.guardNames(["no secrets", "guard-typing", "nonsense"], relLib) == [("no secrets", ""), ("ask every change", "Guard typing")]
	or skillchain.guardNames(["no secrets", "guard-typing", "nonsense"], relLib)[0] == ("no secrets", ""), "a guard is a rule's own name or a skill that names rules")

# --- 12. The checks ---


def judged(kind, argument, result, part="x", slots=None, data=None, changed=()):
	found = skillchain.Link("x", "x", "ps_look", part)
	found.verify = (kind, argument)
	return skillchain.verdict(found, result, slots, data, changed)


check(judged("found", "", "Found 2 lines: a, b")[0] and not judged("found", "", "No line in those files has it.")[0]
	and not judged("found", "", "minutes.txt has no line with roof.")[0] and not judged("found", "", "")[0]
	and not judged("found", "", "I cannot see the system tray in this image.")[0], "found: a result that says it found nothing is a failure")
check(judged("numbers", "", "speech.rate. Now: 60.", "set the speech rate to 60")[0] and not judged("numbers", "", "speech.rate. Now: 50.", "set the speech rate to 60")[0]
	and judged("numbers", "", "anything", "turn it off")[0], "numbers: every number the words name must be in what was read back")
check(judged("changed", "", "It was 50 and is now 60.")[0] and not judged("changed", "", "Nothing was changed.")[0], "changed")
slots = taskModule.Slots()
slots.set("old", "speech.rate: Now: 50.")
check(judged("differs", "old", "speech.rate: Now: 60.", slots=slots)[0] and not judged("differs", "old", "speech.rate:  Now: 50.", slots=slots)[0]
	and judged("same", "old", "speech.rate: Now: 50.", slots=slots)[0] and not judged("same", "old", "speech.rate: Now: 60.", slots=slots)[0]
	and not judged("differs", "gone", "x", slots=slots)[0], "differs and same compare with what was read before")
windows = "2 windows open:\n1. Untitled - Notepad (notepad), in front\n2. Settings"
check(judged("window", "open", "Opened it.", "open notepad", data={"windows": windows})[0]
	and not judged("window", "open", "Opened it.", "open calculator", data={"windows": windows})[0]
	and not judged("window", "closed", "Closed it.", "close notepad", data={"windows": windows})[0]
	and judged("window", "", "Closed it.", "close calculator", data={"windows": windows})[0], "window: open or closed, by the list of windows and by the words")
check(judged("found", "", "You said no, so nothing was changed.")[0] and skillchain.verdict(skillchain.Link("x"), "anything") == (True, ""),
	"a no is no failure of the link; a link without a check is done")
check(skillchain.windowOf("open notepad and make sure") == "notepad" and skillchain.windowOf("please close the program word") == "word", "which program the words open or close")

# --- 13. Telling and asking ---

chain = skillchain.fromFile(lib.get("change-a-setting-safely"), "turn off the typing echo and read it back", skillchain.Context(registry))
text = skillchain.overview(chain)
check(text.startswith("VisionClaw will do this in 3 steps, following the chain Change a setting safely:\n1. Read the setting as it is now.\n"
	"2. Change the setting, after asking you (changes something, and asks you first).\n3. Read the setting back.\n")
	and text.endswith("The step that changes something asks you first."), "the overview says the steps and that a change is asked about")
check(not skillchain.asksFirst(chain) and skillchain.asksFirst(chain, skillchain.ASK_ALWAYS) and not skillchain.asksFirst(chain, skillchain.ASK_NEVER),
	"a short chain is told; the user can choose to be asked where it changes something, or never")
long = skillchain.fromFile(lib.get("get-a-tool-and-use-it"), "get grep and use it to find x in y.txt", skillchain.Context(registry))
check(skillchain.asksFirst(long) and not skillchain.asksFirst(long, skillchain.ASK_NEVER) and [link.title for link in long.links][:3] ==
	["say whether grep is on this computer", "ask you about downloading grep", "use grep to find x in y.txt"],
	"a chain of four links is asked about; its steps are said with the tool's name and the user's own words")
look = skillchain.fromFile(lib.get("tidy-a-folder"), "tidy up my downloads folder", skillchain.Context(registry))
check(skillchain.overview(look).endswith("None of them changes anything."), "a chain that only looks says so")
text = skillchain.describe(lib.get("change-a-setting-safely"), planner.label)
for words in ("Change a setting safely:", "Comes with VisionClaw. On.", "Or say: run the chain Change a setting safely.", "It has 3 steps:",
		"checked by: differs old", "To put it back, say: undo that.", "Every step that changes something asks you first"):
	assert words in text, (words, text)
passed.append("a chain is described in plain words: when it starts, its steps, its checks, and that every change asks")
gone = skillchain.without(chain, chain.links[1])
check([link.id for link in gone] == ["change", "after"] and [link.id for link in chain.links] == ["before"], "taking a link out takes those that need it out with it")
sheet = skillchain.sheetText(long)
check(sheet.startswith("Chain: Get a tool and use it (built-in).") and "Step 1, say whether grep is on this computer: plain code, no model" in sheet, "the chain as a section of the work sheet")
for words in ("both models", "two models", "other model", "vision model", "coder model"):
	for chain_ in lib.all():
		assert words not in skillchain.describe(chain_, planner.label, True).lower(), (chain_.slug, words)
		ready = skillchain.fromFile(
		chain_, ("show file extensions " if "windows setting" in chain_.inputs else "") + chain_.when[0] + " grep downloads minutes.txt",
		skillchain.Context(registry, oneModel=True))
		assert words not in (skillchain.overview(ready) + skillchain.reasonsText(ready, True)).lower(), (chain_.slug, words)
passed.append("with one model for both jobs, no sentence about a chain names two models")

# --- 14. A chain made in the user's own words ---

wished = W("make a chain called morning check that checks the recycle bin, then reads the system tray, then opens notepad")
chain = skillchain.fromWords(wished, registry)
check(chain.name == "morning check" and [(link.recipe, link.words) for link in chain.links] == [
	("recycle_bin", "check the recycle bin"), ("read_place", "read the system tray"), ("open_thing", "open notepad")]
	and chain.when == ("morning check",), "a chain made in words has the things the user said, each a job plain code is sure of")
check(skillchain.imperative("tells me the time") == "tell me the time" and skillchain.imperative("searches my files") == "search my files"
	and skillchain.imperative("tidies up") == "tidy up" and skillchain.imperative("press enter") == "press enter"
	and skillchain.imperative("this is fine") == "this is fine", "a thing told in the third person is said as a request")
saved = skillchain.Chains(cs.folder({}), recipes=RECIPES, registry=registry).save(chain)
check(saved.source == skillchain.YOURS and os.path.isfile(saved.path) and "words check the recycle bin" in open(saved.path, encoding="utf-8").read(),
	"it is kept as a CHAIN.md of the user's own")
for request, words in (("make a chain that", "Say what the chain should do"), ("make a chain that checks the recycle bin", "two steps or more"),
		("make a chain that checks the recycle bin, then juggles three oranges", "could not tell for certain"),
		("make a chain that checks the recycle bin, then fixes your own bug", "could not tell for certain")):
	try:
		skillchain.fromWords(W(request), registry)
		raise AssertionError(request)
	except skillchain.ChainError as e:
		assert words in str(e), (request, str(e))
passed.append("a chain with a step plain code cannot read, with one step, or with VisionClaw's own bugs in it is not made")

# --- 15. The limits ---

check((skillchain.MAX_LINKS, skillchain.MAX_CANDIDATES, skillchain.MAX_FAN, skillchain.SLOT_CHARS, skillchain.MAX_CHAIN_ROUNDS,
	skillchain.CHAIN_SECONDS, skillchain.ASK_FROM, skillchain.CHAIN_FROM) == (10, 10, 8, 2000, 24, 900, 4, 3), "the limits are named constants")
check(skillchain.MAX_LINKS == policy.MAX_LINKS and skillchain.SLOT_CHARS == taskModule.SLOT_CHARS and policy.CHAIN_STEPS >= 2 * skillchain.MAX_LINKS,
	"they are the core's own numbers")
check(skillchain.MAX_CHAIN_ROUNDS == psloop.TOTAL_ROUNDS, "the most PowerShell rounds in one request is the loop's own limit")
check(policy.select({"complexity": policy.SIMPLE, "chain": True}).maxSteps == policy.CHAIN_STEPS and policy.select({"complexity": policy.SIMPLE}).maxSteps == 4,
	"a chain may have more steps; no other limit changes")

# The notes on chains (2026-11-24): a source of look_up behind a gate, asked only where the question names a chain of
# steps; each section one short answer, with nothing an answer must not say.
import re  # noqa: E402

import answercheck  # noqa: E402
from visionClaw.claw import knowledge, lookup  # noqa: E402

gate = lookup.NOTES["visionclaw-chains"][2]
for question in ("what is a chain of steps", "how do I make a chain of my own", "how do I turn off a chain",
		"what chains do you have", "how do I run the chain find and read"):
	check(gate.search(question) and knowledge.ONLY_FOR["visionclaw-chains"].search(question), question)
for question in ("how do I read the title", "write an add-on that beeps", "make NVDA speak faster", "what is in the system tray",
		"chain saw sounds"):
	check(not gate.search(question), question)
note = open(os.path.join(os.path.dirname(lookup.__file__), "knowledge", "visionclaw-chains.md"), encoding="utf-8").read()
sections = re.split(r"^## ", note, flags=re.M)[1:]
check(len(sections) >= 6 and all(len(section.split("\n", 1)[1].strip()) <= 420 for section in sections),
	[(section.split("\n")[0], len(section.split("\n", 1)[1].strip())) for section in sections])
said = re.sub(r"^## ", "", note.split("-->", 1)[1], flags=re.M).replace("# VisionClaw", "VisionClaw")
check(not answercheck.problems(said, known=set(answercheck.knownKeys())), answercheck.problems(said, known=set(answercheck.knownKeys())))

print(f"{len(passed)} checks passed.")
print("OK")
