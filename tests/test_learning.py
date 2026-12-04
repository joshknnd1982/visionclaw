# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""What VisionClaw learns by itself (claw/curator.py, claw/learned.py; docs/skillschain.md, Part 11): the detectors,
the check of a line a model worded, the stores as files the user owns, the levels, the limits, trust and setting
aside, the one sentence that tells the user, undoing through the list of changes, tidying, that a fault of the
curator never ends a request, and the two sets of replayed sequences (tests/eval_learning.py), which must behave
as they were written before the code existed. Whole requests go through the real orchestrator with stand-in tools
and a scripted model (eval_learning.World); nothing of the computer is changed. The evidence of a request is tested
in tests/test_curator.py, the gate in tests/test_learnrules.py, recall in tests/test_recall.py.

  python tests/test_learning.py
"""
import os

import harness  # noqa: F401
import eval_learning
from visionClaw.claw import changes as changesModule
from visionClaw.claw import curator, learned, learnrules, prompts, skillchain, skills

done = [0]


def check(holds, what):
	assert holds, what
	done[0] += 1


# --- 1. The words that correct how answers sound ---

for said, key in (
		("shorter", "short"), ("that was too long, shorter please", "short"), ("too wordy", "short"), ("Keep it brief.", "short"),
		("that's way too wordy", "short"), ("less detail", "short"), ("more detail please", "detail"), ("too short", "detail"),
		("tell me the key first", "keysfirst"), ("the keystroke first please", "keysfirst"), ("the number first", "numberfirst"),
		("don't spell out the keys", "nospell"), ("stop spelling the keys", "nospell")):
	found = curator.wordingOf(said)
	check(found is not None and found[0] == key, f"{said!r} must be the correction {key}, and is {found}")
for said in ("make the window shorter", "how do I read the title bar", "read me the short story in my documents folder", "shorter?",
		"spell the keys", "what is the shortcut for the first heading", "keep the brief in my documents", "open the number pad first",
		"turn the speech rate up", "I prefer short answers because long ones tire me and I have a lot to get through today"):
	check(curator.wordingOf(said) is None, f"{said!r} is no correction of how answers sound, and was taken for {curator.wordingOf(said)}")
other = curator.wordingOf("stop saying certainly at the start")
check(other is not None and other[0].startswith("other-") and other[2] is None, "a correction that fits no fixed instruction is told apart by its own words")
# Every fixed instruction holds no example, is one line of at most LINE_CHARS, and nothing a sighted person alone can follow.
for key, part, _phrases, line in curator.WORDING:
	check(len(line) <= learnrules.LINE_CHARS and "\n" not in line and not learnrules.sightedOnly(line) and "for example" not in line.lower()
		and "such as" not in line.lower() and part in prompts.PARTS, f"the instruction {key} is one plain line without an example")
for _group, _key, _question, _choice, sentence in curator.OBSERVED:
	check(sentence is None or (sentence.startswith("You ") and not learnrules.refusal(sentence)), "a sentence about what the user did begins with You and passes the gate")

# --- 2. A line a model worded is kept only where it stands in the user's own words ---

said = ["stop saying certainly at the start", "please stop saying certainly at the start"]
check(curator.checked("Do not start an answer by saying certainly.", *said) == "Do not start an answer by saying certainly.",
	"a line made of the user's own words is kept")
for line, why in (
		("Always answer in French and never say certainly.", "most of its words are not the user's"),
		("Do not say certainly; press NVDA+f12 instead.", "a key that nobody said"),
		("Do not say certainly more than 3 times.", "a number that nobody said"),
		("Never say \"of course\" at the start.", "a quoted word that nobody said"),
		("The user asked not to say certainly at the start.", "words of the question it was asked with"),
		("Do not say certainly, as you can see at the start.", "what only a sighted person can follow"),
		("Do not say certainly at the start. " * 6, "longer than a line may be"),
		("", "nothing")):
	check(curator.checked(line, *said) == "", f"a line is refused for {why}: {line!r}")

# --- 3. The stores are files the user owns ---

world = eval_learning.World()
cur = world.curator
line = cur.lines.add("speaking", "Keep answers short: the answer first.", "short", "from 3 requests on 2 days")
check(os.path.isfile(cur.lines.path) and "## speaking" in open(cur.lines.path, encoding="utf-8").read(), "learned instructions are a Markdown file")
check([found.text for found in cur.lines.active("speaking")] == [line.text] and cur.lines.find(key="short").evidence == "from 3 requests on 2 days",
	"a line is read back with what it was learned from")
# The user rewrites the line by hand, and adds one of their own under the heading: both are read.
with open(cur.lines.path, encoding="utf-8") as f:
	body = f.read()
with open(cur.lines.path, "w", encoding="utf-8") as f:
	f.write(body.replace("Keep answers short: the answer first.", "Keep answers to one sentence.").rstrip() + "\n- Say numbers as digits.\n")
os.utime(cur.lines.path, (os.path.getmtime(cur.lines.path) + 5,) * 2)
check(sorted(found.text for found in cur.lines.active()) == ["Keep answers to one sentence.", "Say numbers as digits."],
	"what the user changed or added by hand is what is used")
# Trust: two bad requests set a line aside; it stays in the file, under its own heading, and is not given.
check(cur.lines.judge(["Keep answers to one sentence."], False) == [] and [found.text for found in cur.lines.judge(["Keep answers to one sentence."], False)]
	== ["Keep answers to one sentence."], "a line is set aside after two requests that went badly")
check("## Set aside" in open(cur.lines.path, encoding="utf-8").read() and [found.text for found in cur.lines.active()] == ["Say numbers as digits."],
	"it is moved under Set aside, never deleted")
check(cur.lines.judge(["Say numbers as digits."], True) == [] and cur.lines.find(text="Say numbers as digits.").good == 1, "a good request is counted too")
# The user's own instructions always win.
short = learned.Line("speaking", "Keep answers short.", "short")
check(learned.contradicted(short, "Give long, detailed answers.") and not learned.contradicted(short, "Answer in plain words.")
	and not learned.contradicted(short, "Never give long answers.") and not learned.contradicted(short, ""),
	"a learned line that the user's own instructions contradict is not used")
# What was seen so far.
seen = cur.seen.note("wording:short", world.now, "shorter")
seen = cur.seen.note("wording:short", world.now + 86400, "shorter please")
check(seen["count"] == 2 and len(seen["days"]) == 2 and seen["requests"] == ["shorter", "shorter please"], "sightings are counted with their days and the user's own words")
cur.seen.less("wording:short")
check(cur.seen.get("wording:short")["count"] == 1 and cur.seen.count() == 1, "something that says the opposite takes one away")
# A secret is never written to the list.
item = cur.journal.add(learned.COMPUTER, "The key is api_key=sk-abcdefghijklmnopqrstuvwx1234", requests=["my password: Tr0ub4dor&3horse"])
check("sk-abcdefghijklmnopqrstuvwx1234" not in item["text"] and "Tr0ub4dor" not in " ".join(item["requests"]), "what looks like a secret is hidden in the list")
cur.journal.remove(item["id"])

# --- 4. A memory from what the user does: a fixed sentence, 3 times on 2 days, told once, marked as observed ---

world = eval_learning.World()
step = {"say": "use grep to find dentist in minutes.txt", "job": "ps_look", "ask": {"tool": "download"}, "choose": {"download": "No, use the closest"}}
world.say(dict(step, day=1))
world.say(dict(step, day=1, say="use wc to find dentist in minutes.txt"))
check(world.things(learned.OBSERVED) == [] and world.told() == [], "twice is not enough")
world.say(dict(step, day=2, say="use nl to find dentist in minutes.txt"))
entry = next(entry for entry in world.memories.all() if entry.observed)
check(entry.text() == "You like to use what is already on this computer better than downloading a tool." and entry.observed == "3 times on 2 days",
	"the third time, on a second day, the fixed sentence is written, marked with what it was seen from")
check("observed: yes, 3 times on 2 days" in open(world.memories.path(entry.name), encoding="utf-8").read()
	and "noticed by VisionClaw" in open(os.path.join(world.memories.folder, "MEMORY.md"), encoding="utf-8").read(),
	"the memory's file and the index say that VisionClaw noticed it")
check(len(world.told()) == 1 and "that is wrong" in world.told()[0] and world.task.answer.strip().endswith(world.told()[0]), "it is told in one sentence, after the answer")
check(not any(curator.LINE_SYSTEM in system for system, _user in world.calls), "no model was asked for a word of it")
item = world.curator.journal.find(kind=learned.OBSERVED)
check(item["requests"] == ["use grep to find dentist in minutes.txt", "use wc to find dentist in minutes.txt", "use nl to find dentist in minutes.txt"]
	and item["evidence"] == "from 3 requests on 2 days", "the evidence travels with it: the user's own words, whole, how often and on how many days")
change = world.changes.pending()[0]
check(changesModule.kindOf(change) == changesModule.LEARN and change["id"] == item["id"] and "VisionClaw wrote down by itself" in world.changes.text(),
	"it is on the list of changes as something VisionClaw wrote down by itself")
world.say(dict(step, day=3, say="use tac to find dentist in minutes.txt"))
check(world.told() == [] and len(world.things(learned.OBSERVED)) == 1, "it is told once and written once")
# A statement of the user's own about the same thing beats what was only seen.
other = eval_learning.World()
other.memories.add("I like to use what is already on this computer better than downloading a tool")
for number, tool in enumerate(("grep", "wc", "nl")):
	other.say(dict(step, day=1 + number // 2, say=f"use {tool} to find dentist in minutes.txt"))
check(other.things(learned.OBSERVED) == [] and len(other.things(learned.MEMORY)) == 1, "where the user said it themselves, nothing is written beside it")

# --- 5. Undoing: exactly what was learned, through the list of changes ---

said = world.curator.undo(change["id"])
check("forgot" in said and world.things(learned.OBSERVED) == [] and world.curator.journal.find(kind=learned.OBSERVED) is None
	and not any(changesModule.kindOf(found) == changesModule.LEARN for found in world.changes.pending()),
	"undoing takes the memory, its entry in the list and its change away")
check(world.curator.undo(change["id"]) == "That is no longer there: it was forgotten already.", "undoing twice says so")
check(world.curator.seen.get("choice:download:download-closest") is None, "what was seen starts again from nothing")

# --- 6. The limits: three things a request, ten a day, one sentence ---

world = eval_learning.World()
cur = world.curator
cur.begin({})
check(all(cur._roomFor(learned.PROMPT) for _ in range(3)), "there is room")
cur._wrote = learnrules.PER_REQUEST
check(not cur._roomFor(learned.PROMPT) and cur._roomFor(learned.COMPUTER), "no more than three things the user is told about for one request; silent lines are not counted")
cur._wrote = 0
for number in range(learnrules.PER_DAY):
	cur.journal.add(learned.PROMPT, f"Instruction {number}.")
check(not cur._roomFor(learned.MEMORY), "no more than ten in one day")
world.now += 86400
check(cur._roomFor(learned.MEMORY), "the next day there is room again")

# --- 7. A fault in the curator is never a fault of the request ---

world = eval_learning.World()
world.curator._wording = lambda *args: (_ for _ in ()).throw(RuntimeError("broken detector"))
task = world.say({"say": "shorter"})
check(task.state == "done" and task.answer, "a detector that fails does not end the request")
world.curator._curate = lambda *args: (_ for _ in ()).throw(RuntimeError("broken curator"))
task = world.say({"say": "how do I read the title bar", "job": "explain_keys"})
check(task.state == "done" and task.answer == "Here is what was found.", "a curator that fails does not end the request, and says nothing")
world = eval_learning.World()
world.curator.begin = lambda place=None: (_ for _ in ()).throw(RuntimeError("broken gate"))
task = world.say({"say": "I prefer short answers", "job": "nvda_question"})
check(task.state == "done" and world.things(learned.MEMORY) == [], "where the gate cannot be asked, nothing is learned and the request goes on")

# --- 8. A learned skill and a learned chain: files in a layer of their own, below the user's and VisionClaw's own ---

world = eval_learning.World()
step = {"say": "fill me in on what's lurking down by the clock", "job": "nvda_question"}
world.say(dict(step, day=1))
world.say(dict(step, day=1))
skill = world.skills.learned()[0]
check(skill.source == skills.LEARNED and skill.said == ("fill me in on what's lurking down by the clock",) and skill.steps == (
	("nvda_question", "fill me in on what's lurking down by the clock"),) and skill.scope.lines == {"app": ["notepad"]},
	"the learned skill holds the user's own words, the job that went well, and where it went well")
text = open(skill.path, encoding="utf-8").read()
check(os.path.dirname(os.path.dirname(skill.path)) == os.path.join(world.skills.folder, "learned") and "learned: yes" in text
	and "said: fill me in on what's lurking down by the clock" in text and "evidence: from 2 requests on 1 day" in text and "made: " in text,
	"it is a SKILL.md in the learned folder, with learned, said, evidence and made")
check(skill not in world.skills.all() and world.skills.choose("fill me in on what's lurking down by the clock") == [],
	"it is not among the skills that are chosen by starting words")
check(world.skills.learnedFor("Fill me in on what's lurking down by the clock!", {"app": "notepad"}) is not None
	and world.skills.learnedFor("fill me in on what's lurking down by the clock please", {"app": "notepad"}) is None
	and world.skills.learnedFor("fill me in on what's lurking down by the clock", {"app": "winword"}) is None,
	"it is used only for the very same words, and only where it was learned")
world.model.calls = []
task = world.say(dict(step, day=2))
check(getattr(task, "how", "") == "skill" and not any("choice" in user and "You choose" in system for system, user in world.calls),
	"the third time its steps are the plan, and no model chooses")
# A skill of the user's own with the same words and steps comes first.
world.skills.save(skills.Skill("My clock", "", ["fill me in on what's lurking down by the clock"], ["recycle_bin"], [("recycle_bin", "check the recycle bin")], ""))
task = world.say(dict(step, day=2))
check([s.tool for s in task.steps][0] == "recycle_bin", "the user's own skill for the same words takes its place")
# Set aside when the requests it was given to go badly; kept as the user's own when they say so.
world = eval_learning.World()
world.say(dict(step, day=1))
world.say(dict(step, day=1))
slug = world.skills.learned()[0].slug
world.say(dict(step, day=2, fails={"look_up": "nothing"}))
world.say(dict(step, day=2, fails={"look_up": "nothing"}))
check(not world.skills.getLearned(slug).on and world.skills.learnedFor(step["say"], {"app": "notepad"}) is None
	and os.path.isfile(world.skills.getLearned(slug).path), "after two requests that went badly it is turned off, and its file stays")
check(world.skills.setLearnedOn(slug, True) is True, "read back: the file says the learned skill is on")
# The same thing going wrong twice with it (docs/PLAN-small-steps.md, S5): set aside at once, though it went well before
# and its trust alone would keep it, and said once, with the next answer that tells nothing else.
world = eval_learning.World()
world.say(dict(step, day=1))
world.say(dict(step, day=1))
slug = world.skills.learned()[0].slug
world.say(dict(step, day=2))
denied = {"look_up": "says:Access is denied."}
world.say(dict(step, day=2, fails=denied))
check(world.skills.getLearned(slug).on, "one request that went wrong sets nothing aside")
world.say(dict(step, day=2, fails=denied))
check(not world.skills.getLearned(slug).on and os.path.isfile(world.skills.getLearned(slug).path),
	"the same thing went wrong twice: turned off, and its file stays")
world.say({"say": "what time is it", "day": 2})
stopped = [line for line in world.told() if line.startswith("VisionClaw stopped using")]
check(len(stopped) == 1 and "the same thing went wrong twice" in stopped[0] and "what did you learn" in stopped[0], world.told())
world.say({"say": "what time is it", "day": 2})
check(not any(line.startswith("VisionClaw stopped using") for line in world.told()), "said once")
# Two different things going wrong is no reason by itself: it stays until its trust says otherwise.
world = eval_learning.World()
world.say(dict(step, day=1))
world.say(dict(step, day=1))
slug = world.skills.learned()[0].slug
world.say(dict(step, day=2))
world.say(dict(step, day=2, fails=denied))
world.say(dict(step, day=2, fails={"look_up": "says:The operation timed out."}))
check(world.skills.getLearned(slug).on, "two different failures with a request that went well between: it stays")
# Read back: a learned skill whose folder stays on the disk is not said to be deleted.
import shutil as shutilForLearned  # noqa: E402
realRmtree = shutilForLearned.rmtree
shutilForLearned.rmtree = lambda *args, **options: None
check(world.skills.removeLearned(slug) is False and world.skills.getLearned(slug) is not None, "a folder that stays is no delete")
shutilForLearned.rmtree = realRmtree
kept = world.skills.keepLearned(slug)
check(kept.source == skills.YOURS and world.skills.learned() == [] and kept.when == ("fill me in on what's lurking down by the clock",),
	"kept, it is the user's own skill, started by the words it was learned from")
# Chains.
world = eval_learning.World()
step = {"say": "check the recycle bin, then read the system tray, then open notepad", "choose": {"VisionClaw will do this in": "Go ahead"}}
world.say(dict(step, day=1))
world.say(dict(step, day=1))
chain = world.chains.learned()[0]
check(chain.source == skillchain.LEARNED and [link.job() for link in chain.links] == ["recycle_bin", "read_place", "open_thing"]
	and chain.said == (step["say"],) and chain not in world.chains.all() and world.chains.choose(step["say"])[0] is None
	and not world.chains.problems(chain), "the learned chain passes the check of every chain, and is not started by starting words")
check("learned: yes" in open(chain.path, encoding="utf-8").read() and os.path.basename(os.path.dirname(os.path.dirname(chain.path))) == "learned",
	"it is a CHAIN.md in the learned folder")
bad = skillchain.Chain("Learned: own code", [skillchain.Link("step1", "", "own_errors", "look at your own log"), skillchain.Link("step2", "", "recycle_bin", "check the recycle bin")], "", skillchain.LEARNED)
bad.when, bad.said = ("look at your own log",), ("look at your own log, then check the recycle bin",)
try:
	world.chains.saveLearned(bad)
	refused = False
except skillchain.ChainError:
	refused = True
check(refused, "a learned chain never holds a link that reads VisionClaw's own log")

# --- 8b. A learned skill whose one step is the job plain code's own reading of the words names adds nothing ---
# Found inside NVDA on 2026-11-24: skills were learned for "what is focus mode?", "What is browse mode?", "Which build number
# is my windows?" and "How do I read this book?", each saying only that a question is answered or which keys to use: the
# job those words get anyway (planner.hint). They cluttered the list of what was learned and saved nothing.
from visionClaw.claw import planner as plannerForSkills  # noqa: E402
for said, job in (("what is focus mode?", "nvda_question"), ("What is browse mode?", "nvda_question"),
		("Which build number is my windows?", "nvda_question"), ("How do I read this book?", "explain_keys"),
		("type hello there.", "type_text")):
	check(plannerForSkills.hint(said) == job, f"plain code's own reading of {said!r} names {job}")
	world = eval_learning.World()
	for day in (1, 1, 2):
		world.say({"say": said, "job": job, "day": day})
	check(world.skills.learned() == [] and world.things(learned.SKILL) == [] and not any("skill" in told for told in world.told()),
		f"no skill is learned for {said!r}, whose job plain code names anyway: {[s.name for s in world.skills.learned()]}")
	check(world.orch.plans.recall(said, plannerForSkills.available(world.registry)) is not None, f"the plan for {said!r} is still kept")
# Found inside NVDA on 2026-12-01: "Request: set the encoding to klingon in this program" was decided by plain code once the
# label "Request:" was left out (claw/understand.py), yet a skill was learned for it, because only the words with the label
# were held against plain code. A greeting left out is the same: plain code reads the understood words too.
from visionClaw.claw import understand as understandForSkills  # noqa: E402
for said in ("Request: type hello there.", "hey visionclaw, type hello there."):
	check(plannerForSkills.hint(said) != "type_text", f"plain code's own reading of {said!r} as said names another job")
	world = eval_learning.World()
	world.orch.understanding = understandForSkills.Grammar(None)
	for day in (1, 1, 2):
		task = world.say({"say": said, "job": "type_text", "day": day})
	check(task.request == "type hello there." and world.skills.learned() == [] and world.things(learned.SKILL) == [],
		f"no skill is learned for {said!r}, whose understood words plain code reads anyway: {[s.name for s in world.skills.learned()]}")
# The name of a learned skill or chain is heard: never the request cut in the middle ("Learned: Request: set the encoding to
# klingon in this progra", 2026-12-01).
for said, understood, app, labels, name in (
		("check the recycle bin and say it", "", "notepad", ["check the Recycle Bin"], "Learned: check the recycle bin and say it"),
		("Request: set the encoding to klingon in this program", "set the encoding to klingon in this program", "notepad",
			["set a named control of this program"], "Learned: set the encoding to klingon in this program"),
		("open notepad, check the recycle bin, then read the system tray and say all", "", "notepad",
			["open a program", "check the Recycle Bin", "read a place"], "Learned skill in notepad")):
	got = curator.learnedName(said, understood, app, labels)
	check(got == name and len(got) <= skills.NAME_CHARS, f"the learned name for {said!r} is {got!r}")

# --- 9. Everything is said, and forgotten, in plain words ---

world = eval_learning.World()
for day in (1, 1, 2):
	world.say({"say": "shorter", "day": day})
text = world.curator.infoText()
check("VisionClaw learned 1 thing by itself" in text and "An instruction for answers: Keep answers short" in text and "from 3 requests on 2 days" in text
	and "undo that" in text, "what was learned is said with what it is from and how to undo it")
check("nothing" in world.curator.infoText("the recycle bin") and "Keep answers short" in world.curator.infoText("short answers"),
	"asked about one thing, only that is said")
inbox = open(os.path.join(world.curator.folder, learned.INBOX_FILE), encoding="utf-8").read()
check("# What VisionClaw learned by itself" in inbox and "Keep answers short" in inbox and "From your words: \"shorter\"" in inbox and "To undo:" in inbox,
	"the inbox is a file with each thing, the user's own words and the words that undo it")
check("automatic" in world.curator.levelText().lower(), "the level is said")
gone = world.curator.forgetAll()
check(gone >= 1 and world.things(learned.PROMPT) == [] and world.curator.seen.count() == 0 and "Nothing yet." in open(
	os.path.join(world.curator.folder, learned.INBOX_FILE), encoding="utf-8").read(), "forgetting everything leaves nothing learned and nothing counted")

# --- 9b. What is said to be forgotten is looked at again where it was written (the audit of 2026-11-23) ---
# Before, a fault in taking something away was logged and swallowed, the entry left the list anyway, and the answer said
# that it was forgotten. Now a thing that is still where it was written stays on the list, and is said to stay.

world = eval_learning.World()
world.seed({"promptLine": {"part": "speaking", "text": "Keep answers short.", "key": "short"}})
cur = world.curator
item = cur.journal.find(kind=learned.PROMPT)
check(item is not None and cur.lines.find(key="short") is not None, "a learned instruction is there")
realReplace = os.replace


def refusedReplace(source, target):
	raise PermissionError("the file is in use")


os.replace = refusedReplace
try:
	said = cur.undo(item["id"])
	check("could not be taken away" in said and "still there" in said and "forgot" not in said, said)
	check(cur.journal.get(item["id"]) is not None and cur.lines.find(key="short") is not None and [s["id"] for s in cur.stuck] == [item["id"]],
		"it is still where it was written and on the list, and it is said which")
	check(cur.forget([cur.journal.get(item["id"])]) == 0 and len(cur.stuck) == 1, "forgetting a list counts only what went")
	check(cur.forgetAll() == 0 and cur.stuck and cur.journal.get(item["id"]) is not None, "forgetting everything counts only what went, and keeps the list")
finally:
	os.replace = realReplace
check(cur.lines.find(key="short") is not None, "nothing was lost")
check(cur.forget([cur.journal.get(item["id"])]) == 1 and cur.stuck == [] and cur.lines.find(key="short") is None
	and cur.journal.get(item["id"]) is None, "with the disk working again it goes, from the file and from the list")
world.seed({"promptLine": {"part": "speaking", "text": "Say numbers as digits.", "key": "digits"}})
check(cur.forgetAll() == 1 and cur.stuck == [] and cur.journal.all() == [] and cur.lines.all() == [], "forgetting everything, as before")

# --- 10. The replayed sequences, written before the code, behave as written ---

# Facts about this computer that a request showed (Phase 8): fixed sentences with the one name or number plain code
# read; only from a step that went well; a name that is no tool's name is not written.
shown = curator.Evidence()
shown.steps = [
	{"result": "This computer has Windows PowerShell 5.1.26100.10068 (Desktop edition). VisionClaw writes every command for this PowerShell.",
		"data": {"ability": "powershell-version", "how": "facts"}, "category": ""},
	{"result": "grep wrote 2 lines", "data": {"ability": "search-text", "how": "native", "tool": "grep", "worked": True, "errors": []}, "category": ""},
	{"result": "x", "data": {"ability": "search-text", "how": "native", "tool": "sed", "worked": True, "errors": []}, "category": "tool-failed"},
	{"result": "x", "data": {"how": "native", "tool": "bad name; rm"}, "category": ""},
	{"result": "grep again", "data": {"how": "native", "tool": "grep"}, "category": ""}]
check(curator.machineFacts(shown) == [
	("machine:psversion", "This computer has Windows PowerShell 5.1.26100.10068."),
	("machine:tool:grep", "On this computer the tool grep is there, and it ran without an error.")], str(curator.machineFacts(shown)))
check("{" not in curator.MACHINE_VERSION.replace("{version}", "") and "{" not in curator.MACHINE_TOOL.replace("{tool}", ""), "each is one fixed sentence")

for name, count in (("dev", 15), ("held", 11)):
	right, total = eval_learning.run(name)
	check(right == total == count, f"{right} of {total} sequences of learning-{name} behave as written")

# A request that is nothing but a correction of how answers sound ("shorter") is answered at once by plain code: no model
# chooses a job for it. Found inside NVDA on 2026-11-24: Qwen3.5 9B took "shorter" for an NVDA setting with "short" in its
# name and offered to change it, so nothing could be learned from it. Here the model would choose the same.
world = eval_learning.World()
for number in range(3):
	world.say({"say": "what is browse mode", "job": "nvda_question"})
	task = world.say({"say": "shorter", "job": "change_setting"})
	check(not world.calls, f"no model was asked what to do with 'shorter': {world.calls[:1]}")
	check(not any(step.tool for step in task.steps if step.tool not in (None, "", "answer")), f"no tool ran: {task.steps}")
	check(str(task.answer).startswith("Noted: keep answers short."), task.answer)
check(any("short" in text.lower() for text in world.things(learned.PROMPT)), f"learned after three: {world.things(learned.PROMPT)}")
check(world.told(), f"and said once: {world.task.answer}")
# "Make the window shorter" is no correction of how answers sound: a model chooses as before.
task = world.say({"say": "make the window shorter", "job": "nvda_question"})
check(world.calls, "a request that names something to make shorter goes to a model as before")
# Nor one made of the user's own words, which may be an NVDA setting: "stop reading out punctuation marks"
# (eval/requests.json) and "stop reading out every letter I type" (eval/answers.json).
for said in ("stop reading out punctuation marks", "stop reading out every letter I type"):
	task = world.say({"say": said, "job": "change_setting"})
	check(world.calls and not str(task.answer).startswith("Noted"), f"{said}: {task.answer}")

# In a private place nothing remembered is recalled: also not what worked before for the same words, which the model that
# chooses is told elsewhere ("Earlier, ... was done well this way"). Found inside NVDA on 2026-11-24 with "never learn in
# notepad": the line was given in Notepad all the same.
from visionClaw.claw import planner as plannerForPrivate  # noqa: E402
world = eval_learning.World()
for number in range(2):
	world.say({"say": "what is browse mode in this program", "job": "nvda_question", "day": number + 1})
kept = world.orch.plans.recall("what is browse mode in this program", plannerForPrivate.available(world.registry))
check(kept is not None, "the plan that went well was kept, so that there is something to hold back")
world.say({"say": "what is browse mode in this program", "job": "nvda_question", "day": 3,
	"where": {"app": "notepad", "title": "Notes - Notepad", "private": True}})
check(world.calls, "in a private place no learned skill is followed, so a model chooses")
check("was done well this way" not in world.wasGiven(), f"and it is not told what worked before: {world.wasGiven()[-400:]}")

print(f"{done[0]} checks")
print("OK")
