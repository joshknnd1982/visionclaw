# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Recall (claw/recall.py; docs/skillschain.md, Part 11, section 7): one place that decides which lines of what
VisionClaw keeps go to whom. The budgets by consumer and for the very smallest models, the labels, a weak line left
out, a repeat giving way, nothing when nothing fits, nothing in a private place, what a chain's link is given, the
log of what was given, and the answer to "what did you use for that". Also the learned instructions as a third
layer of the prompts: below VisionClaw's own wording, above the user's own instructions, at most two with a call.
Stand-in tools and a scripted model (eval_learning.World); plain Python.

  python tests/test_recall.py
"""
import harness  # noqa: F401
import eval_learning
from visionClaw.claw import learned, learnrules, prompts, recall, scratchpad

done = [0]


def check(holds, what):
	assert holds, what
	done[0] += 1


# --- 1. Budgets ---

check(recall.BUDGETS == {recall.CHOOSER: 4, recall.LINK: 3, recall.STEP: 3, recall.ANSWER: 2, recall.WRITER: 3, recall.ADVISOR: 2},
	"the budgets are the plan's")
check(all(recall.budget(consumer, small=True) <= recall.SMALL_MOST == 2 for consumer in recall.BUDGETS), "the very smallest models never get more than two lines")

world = eval_learning.World()
for text in ("I like the speech rate at 70 in notepad", "I like the speech rate slower when reading mail", "My speech synthesizer is eSpeak",
		"I like speech punctuation set to some", "I like the speech pitch low", "I like speech to say capitals with a beep"):
	world.memories.add(text, asked=text)
world.curator.begin({"app": "notepad"})
facade = world.recall
for consumer, most in recall.BUDGETS.items():
	found = facade.lines(consumer, "change the speech rate", "notepad")
	limit = min(most, recall.LINK_MEMORIES) if consumer == recall.LINK else most
	check(0 < len(found) <= limit, f"{consumer} is given at most {limit} lines, and got {len(found)}")
	check(len(facade.lines(consumer, "change the speech rate", "notepad", small=True)) <= 2, f"{consumer} with a very small model: at most two")
check(facade.lines(recall.CHOOSER, "empty the recycle bin", "notepad") == [], "nothing is given when nothing fits")
check(facade.lines(recall.CHOOSER, "", "notepad") == [], "and nothing for no words")
found = facade.lines(recall.CHOOSER, "change the speech rate", "notepad")
check(all(line.store == recall.MEMORY and line.ident and line.labelled().startswith("From what you asked VisionClaw to remember") for line in found),
	"every line is labelled with the store it is from")
check(any("speech rate" in line.text for line in found), "the lines are those about the words")

# --- 2. Several stores together: a scratchpad line and a lesson beside the memories ---

world.pads.learn("notepad", "The speech rate slider is on the Speech page of NVDA's settings.", scratchpad.BY_VISIONCLAW, "a request")
world.lessons.add("Tool set_setting: the speech rate takes a number from 0 to 100.", topic="change the speech rate")
given = []
found = facade.lines(recall.CHOOSER, "change the speech rate", "notepad", given=given)
stores = {line.store for line in found}
check(recall.PAD in stores and recall.MEMORY in stores and len(found) <= 4, f"memories and scratchpad lines are ranked together: {found}")
check(len(given) == sum(1 for line in found if line.store == recall.PAD), "the scratchpad lines are handed on, so that how the request goes is counted on them")
check(len({line.text for line in found}) == len(found), "no line is given twice")
only = facade.lines(recall.STEP, "change the speech rate", "notepad", stores=(recall.LESSON,))
check([line.store for line in only] == [recall.LESSON], "a consumer can ask one store alone")

# --- 3. A private place: nothing is recalled, whatever is kept ---

world.curator.begin({"app": "firefox", "web": True, "title": "Online banking - Example Bank"})
check(not facade.allowed() and facade.lines(recall.CHOOSER, "change the speech rate", "firefox") == [], "in a banking place nothing is recalled")
world.curator.begin({"app": "notepad", "curtain": True})
check(facade.lines(recall.ANSWER, "change the speech rate", "notepad") == [], "nor while the screen curtain is on")
world.curator.begin({"app": "notepad"})
check(facade.lines(recall.ANSWER, "change the speech rate", "notepad") != [], "and elsewhere it is again")

# --- 4. Whole requests: what the model that chooses is told, and "what did you use for that" ---

world = eval_learning.World()
world.memories.add("I prefer the eloquence voice for reading", asked="I prefer the eloquence voice for reading")
task = world.say({"say": "which voice is good for reading", "job": "nvda_question"})
told = world.wasGiven()
check("You prefer the eloquence voice for reading" in told, "the model that chooses was told the memory")
task = world.say({"say": "what did you use for that"})
check(task.steps[0].tool == "recall_explain" and "which voice is good for reading" in task.answer and "eloquence" in task.answer
	and "choosing what to do" in task.answer, f"asked what was used, plain code says the line and what it was for: {task.answer!r}")
task = world.say({"say": "what did you use for that"})
check("eloquence" in task.answer, "asking again says the same: the question itself is not what the last answer was")
task = world.say({"say": "how do I open the NVDA menu", "job": "explain_keys"})
task = world.say({"say": "what did you use for that"})
check("used nothing that it remembers" in task.answer, "where nothing was given, that is said")
check("its model this" in world.recall.explainText(True) or "used nothing" in world.recall.explainText(True), "with one model, it is the model")
world.recall.before = [(recall.CHOOSER, "x", [recall.Line(recall.MEMORY, "m", "You like short answers.")])]
check("gave its model this" in world.recall.explainText(True) and "gave its models this" in world.recall.explainText(False),
	"one model for both jobs is never called two")
world.recall.before = []
# In a private place the memory is not told to any model.
task = world.say({"say": "which voice is good for reading", "job": "nvda_question",
	"where": {"app": "chrome", "web": True, "title": "Sign in to your account"}})
check("eloquence" not in world.wasGiven() and task.private == learnrules.SIGN_IN, "on a sign-in page the memory is told to no model")

# --- 5. A chain's link is given its memories by the facade ---

world = eval_learning.World()
world.memories.add("I like the recycle bin emptied only when I say so", asked="I like the recycle bin emptied only when I say so")
task = world.say({"say": "check the recycle bin, then read the system tray, then open notepad", "choose": {"VisionClaw will do this in": "Go ahead"}})
link = task.chain.links[0]
check(link.memories == ["You like the recycle bin emptied only when you say so."] and task.chain.links[1].memories == [],
	f"each link is given the memories about its own words: {[found.memories for found in task.chain.links]}")
check(any(consumer == recall.LINK for consumer, _words, _lines in world.recall.before), "and the facade wrote down that it gave them")

# --- 6. Learned instructions: a third layer of the prompts ---

world = eval_learning.World()
cur = world.curator
for number in range(1, 5):
	cur.lines.add("speaking", f"Learned instruction number {number}.", f"k{number}")
cur.begin({"app": "notepad"})
prompts.configure(own="Always say the time in 24 hours.")
system = prompts.speaking("You answer a question.")
lines = system.split("\n")
head = next(index for index, line in enumerate(lines) if line.startswith(prompts.LEARNED_HEAD))
own = next(index for index, line in enumerate(lines) if "Always say the time in 24 hours." in line)
speaking = next(index for index, line in enumerate(lines) if line == prompts.part("speaking"))
check(speaking < head < own, "the learned lines stand after VisionClaw's own wording and before the user's own instructions")
check(sum(f"Learned instruction number {number}." in lines[head] for number in range(1, 5)) == learnrules.PER_CALL == 2,
	"at most two learned lines go with one call")
cur.small = lambda: True
check(sum(f"Learned instruction number {number}." in prompts.speaking("You answer.") for number in range(1, 5)) == learnrules.PER_CALL_SMALL == 1,
	"and one for the very smallest models")
cur.small = lambda: False
check(len(prompts.takeGiven()) >= 2 and prompts.takeGiven() == [], "what was given is written down once, for the request's trust")
check(prompts.LEARNED_HEAD not in prompts.coding("You write an add-on.", "a key that says the time"), "the writer of an add-on gets none: the lines are for answers")
check(prompts.part("speaking") in system and prompts.part("user") in system, "VisionClaw's own wording is there whole: a learned line never takes its place")
cur.begin({"app": "keepass", "title": "Passwords - KeePass"})
check(prompts.LEARNED_HEAD not in prompts.speaking("You answer."), "in a private place no learned line is given")
cur.begin({"app": "notepad"})
world.level = learnrules.OFF
check(prompts.LEARNED_HEAD not in prompts.speaking("You answer."), "nor while learning by itself is turned off")
world.level = learnrules.AUTO
prompts.setLearned(None)
prompts.configure(own="")
check(prompts.LEARNED_HEAD not in prompts.speaking("You answer."), "without a curator the prompts are as they always were")
check(learned.contradicted(learned.Line("speaking", "Keep answers short.", "short"), "Give long answers."), "a contradicted line is told by plain words")

print(f"{done[0]} checks")
print("OK")
