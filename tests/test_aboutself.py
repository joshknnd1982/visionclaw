# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Tests what VisionClaw says about itself to a question (claw/aboutself.py; docs/skillschain.md, Part 08): its
chains, its abilities, the tools it downloaded and what it learned by itself, as passages for look_up, each behind
a gate of its own; the prompt parts for answers made from them; and the gates of the notes written in Phase 8.
Plain Python, no model, nothing run.

Run:  python tests/test_aboutself.py
"""
import json
import os
import shutil
import tempfile

import harness  # noqa: F401
from visionClaw.claw import aboutself, knowledge, learned, lookup, prompts, psabilities, skillchain

passed = []
chains = skillchain.Chains("")
abilities = psabilities.Abilities()


class Tools:
	def infoText(self, request=""):
		return "VisionClaw has not downloaded or installed any tool on this computer."


def titles(question, **more):
	return [title for title, _text, _origin in aboutself.passages(question, chains=chains, abilities=abilities, tools=Tools(), **more)]


# --- 1. Chains: only where the question speaks of chains; each with its steps and the words that start it ---
found = aboutself.passages("what chains do you have", chains=chains)
# (Without the add-on's own list of jobs two of the thirteen chains name a job this test does not know.)
assert len(found) == len([chain for chain in chains.all() if chains.usable(chain)]) >= 11, len(found)
one = next(text for title, text, _origin in found if title.endswith("Change a Windows setting safely"))
assert "Its steps, in order: read the setting as it is now; then change the setting, after asking you; then read the setting back." in one, one
assert "run the chain Change a Windows setting safely" in one and all(origin == aboutself.CHAINS for _t, _x, origin in found)
for question in ("how do I open a file", "what is the weather", "how do I read a table", "tell me about the food chain store"):
	assert not titles(question), (question, titles(question))
passed.append("a question about chains gets each chain with its steps in order and how to start it; other questions get none")

# --- 2. Abilities: only a question that asks how, or whether VisionClaw can, and has an ability's own words ---
found = titles("how do i show file extensions in file explorer")
assert "From VisionClaw's abilities: Show file extensions in File Explorer" in found, found
text = dict((title, text) for title, text, _o in aboutself.passages("can you turn on dark mode", abilities=abilities))["From VisionClaw's abilities: Switch Windows to dark mode"]
assert "It changes something: VisionClaw says in plain words what it would change and asks first." in text and "Words that ask for it: turn on dark mode." in text, text
assert "Set-ItemProperty" not in text and "HKCU" not in text, "no command and no registry path is given to a model that words an answer"
assert "It only looks and changes nothing." in aboutself.passages("how do i check the syntax of a python file", abilities=abilities)[0][1]
# An instruction and a plain question about something else open none: only "how" and "can you".
for question in ("show file extensions", "turn on dark mode", "is dark mode on", "what time is it", "how do i read the title bar"):
	assert not titles(question), (question, titles(question))
assert len(titles("how do i change the time zone")) <= aboutself.MAX_ABILITIES
passed.append("a how-question that has an ability's own words gets what the ability does, whether it changes something and the words to say; never a command")

# --- 3. Tools and what was learned ---
assert titles("what tools did you download") == ["From VisionClaw's list of tools: what was downloaded and what is here"]
assert not titles("what tools does nvda have for tables")
base = tempfile.mkdtemp(prefix="visionclaw-aboutself-")
try:
	journal = learned.Journal(base, clock=lambda: 1000.0)
	journal.add(learned.PROMPT, "Keep answers short.", program="notepad")
	journal.add(learned.PAD, "a line on a scratchpad", silent=True)
	more = dict(journal=journal, kinds=learned.TOLD, said=learned.KIND_SAID)
	found = aboutself.passages("what have you learned by yourself", **more)
	assert len(found) == 1 and "Keep answers short." in found[0][1] and "It was learned in notepad." in found[0][1] and "undo that" in found[0][1], found
	# Never in a private place, and never for a question that is not about learning.
	assert not aboutself.passages("what have you learned by yourself", private=True, **more)
	assert not aboutself.passages("how do i learn braille", **more) and not aboutself.passages("learn about this program", **more)
finally:
	shutil.rmtree(base, ignore_errors=True)
passed.append("what was downloaded and what was learned are given only to a question about them; what was learned never in a private place")

# --- 4. The prompt parts for answers made from these lines ---
for head, part in (("From VisionClaw's chains: x", "chainHelp"), ("From VisionClaw's abilities: x", "abilityHelp"),
		("From what VisionClaw learned by itself: a skill", "learnedHelp"), ("From VisionClaw's list of tools: what", "toolHelp")):
	assert prompts.aboutFound(head) == (part,), (head, prompts.aboutFound(head))
	assert part in prompts.PARTS and prompts.DEFAULTS[part] in prompts.speaking("answer", found=head), part
for part in ("chainHelp", "abilityHelp", "learnedHelp"):
	words = prompts.DEFAULTS[part]
	assert len(words) <= 420 and "for example" not in words.lower() and "such as" not in words.lower() and "`" not in words, part
	assert not any(role in words.lower() for role in ("vision model", "coder model", "both models", "the two models")), part
assert prompts.aboutFound("From NVDA's user guide: x") == ()
passed.append("an answer made from these lines is told what they are, by where they are from; nothing is added for other lines")

# --- 5. The notes of Phase 8: each has a gate, each section is short, each says what it was made from ---
NOTES = (
	"powershell-basics", "powershell-files", "powershell-processes", "powershell-registry", "powershell-uia", "coreutils-for-windows",
	"winget", "powershell-errors", "powershell-nvda", "powershell-settings")
folder = os.path.join(os.path.dirname(os.path.abspath(knowledge.__file__)), "knowledge")
for name in NOTES:
	assert name in lookup.NOTES and len(lookup.NOTES[name]) == 3 and name in knowledge.ONLY_FOR, f"{name} has no gate"
	with open(os.path.join(folder, name + ".md"), encoding="utf-8") as f:
		text = f.read()
	assert text.startswith("<!--") and "2026-11-21" in text.split("-->")[0], f"{name} must say what it was made from, and when"
	sections = [part for part in text.split("\n## ")[1:]]
	assert len(sections) >= 5, name
	for section in sections:
		heading, _line, body = section.partition("\n")
		body = " ".join(body.split())
		assert 40 <= len(body) <= 345, (name, heading, len(body))
		# No table and no Markdown emphasis; a bar may stand in a command line, where it is PowerShell's pipe.
		assert not body.startswith("|") and "| --- |" not in body and "**" not in body, (name, heading)
		assert not any(words in body.lower() for words in ("click the", "look at the", "as you can see", "hover")), (name, heading)
# A question that names none of their subjects opens none of them; one that does opens its own.
for question, opens in (
		("how do I find out what time it is", ()), ("how do I read the title bar", ()), ("how do I press a button", ()),
		("how do I get help for a powershell command", ("powershell-basics",)), ("how do I read a value in the registry", ("powershell-registry",)),
		("what does winget show do", ("winget",)), ("what is coreutils", ("coreutils-for-windows",)),
		("where does nvda keep its settings", ("powershell-nvda",)), ("how do i show file extensions", ("powershell-settings",))):
	opened = tuple(name for name in NOTES if lookup.NOTES[name][2].search(question))
	assert all(name in opened for name in opens) and (opens or not opened), (question, opened)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval", "known.json"), encoding="utf-8") as f:
	known = [item if isinstance(item, str) else item.get("request", "") for found in json.load(f)["jobs"].values() for item in found]
opened = [request for request in known if any(lookup.NOTES[name][2].search(request) for name in NOTES if name != "powershell-settings")]
assert len(opened) <= len(known) // 20, f"the notes on PowerShell open for {len(opened)} of {len(known)} known requests: {opened[:8]}"
passed.append(f"the ten notes of Phase 8 each have a gate, say what they were made from, and keep to one short answer a section; of {len(known)} known requests {len(opened)} name PowerShell, the registry, winget or NVDA's folders")

for line in passed:
	print("  " + line)
print("OK")
