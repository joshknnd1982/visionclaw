# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Words typed in a hurry, spelled the way they sound, or heard wrongly, read as the words that were meant
(claw/spelling.py, claw/understand.py, the orchestrator's doubts, learned spellings in claw/learned.py and
claw/curator.py). Plain Python: a stand-in for Windows' spell checker and a scripted model; no NVDA.

  python tests/test_spelling.py
"""
import glob
import json
import os
import shutil
import tempfile

import harness  # noqa: F401
from visionClaw.claw import curator, learned, planner, spelling, understand

EVAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval")

# --- The parts of plain code ---

# Slips cost less than another letter: two letters swapped, a doubled letter, a key next to the right one, a vowel.
assert spelling.cost("teh", "the") == spelling.SWAPPED
assert spelling.cost("coppy", "copy") == spelling.DOUBLED
assert spelling.cost("speek", "speak") == spelling.VOWEL
assert spelling.cost("scren", "screen") == spelling.DOUBLED
assert spelling.cost("dog", "dot") == spelling.NEAR_KEY
assert spelling.cost("dog", "dot", strict=True) == 1.0
assert spelling.cost("same", "same") == 0.0
# Words a speech model hears alike sound alike.
for heard, said in (("tree", "tray"), ("write", "right"), ("scream", "screen"), ("brows", "browse"), ("been", "bin"),
		("tidal", "title"), ("eco", "echo")):
	assert spelling.sound(heard) == spelling.sound(said), (heard, said, spelling.sound(heard), spelling.sound(said))
assert spelling.sound("close") != spelling.sound("click")
# British and American spellings are one word.
assert spelling.variant("synthesiser", "synthesizer") and spelling.variant("colour", "color")
assert not spelling.variant("title", "tidal")

lexicon = spelling.builtIn()
words = spelling.Words([lexicon])
# A regular form of a known word is a real word; a form that keeps a letter the regular one drops is not.
for real in ("computers", "reopen", "summarise", "highlight", "maximize"):
	assert spelling.looksReal(real, words), real
assert not spelling.looksReal("useing", words)


def read(text, oracle=None, here=()):
	return spelling.correct(text, spelling.Words([lexicon, _here(here)], oracle))


def _here(names):
	near = spelling.Lexicon()
	near.addNames(names)
	return near


# Slips are read as the word meant.
for said, meant in (
		("trun off the typing echo", "turn off the typing echo"),
		("empty teh recycle bin", "empty the recycle bin"),
		("close this widnow", "close this window"),
		("how do i read the titel of this window", "how do i read the title of this window"),
		("nvad, what time is it", "nvda, what time is it"),
		("which braile display do i have", "which braille display do i have"),
		("turnoff the typing echo", "turn off the typing echo"),
		("Open note pad.", "Open Notepad."),
		("N V D A, what time is it?", "NVDA, what time is it?")):
	got = read(said).text
	assert got.lower() == meant.lower(), (said, got)
# A word that could be two known words nobody writes side by side stays, and what else is misspelt is still corrected: until
# 2026-12-21 such a word threw every correction of the request away, with an error in the log.
assert read("is dropbox in the tray").text == "is dropbox in the tray"
assert read("trun off the typing echo in dropbox").text == "turn off the typing echo in dropbox"
# A real word Windows knows is never changed, though VisionClaw's own text does not have it.
real = lambda unknown: {w for w in unknown if w in ("spider", "water", "weather", "dress", "dog", "turnoff", "folks")}
for said in ("how many legs has a spider got", "what is the weather in boston", "what colour is the dress",
		"remember that my dog is called Biscuit"):
	assert read(said, oracle=real).text == said, (said, read(said, oracle=real).text)
	assert read(said, oracle=real).changes == []
# A run-together word that Windows knows stays as it was typed.
assert read("turnoff the typing echo", oracle=real).text == "turnoff the typing echo"
# A real word that makes no pair with its neighbour, where it sounds like the word of a term: system tree, typing eco.
assert read("what's in my system tree", oracle=real).text == "what's in my system tray"
assert read("turn off the typing eco", oracle=real).text == "turn off the typing echo"
# A short word of the language is never read as another because of its neighbours.
assert read("why wont this from submit", oracle=real).text == "why wont this from submit"
# Without Windows, a closest word that is no swap or doubled letter is a doubt for a model, never a change.
fixed = read("blorp the sytem")
assert fixed.text == "blorp the sytem" and [d.typed for d in fixed.doubts] == ["sytem"], (fixed.text, fixed.doubts)
assert fixed.doubts[0].choices == ["system"], fixed.doubts
# With Windows saying that it is no real word, the same slip is read at once; and the words around a slip can say it.
assert read("blorp the sytem", oracle=real).text == "blorp the system"
assert read("describe the scren").text == "describe the screen"
# Two words as close: a doubt with both, the likeliest first.
fixed = read("helo there", oracle=lambda unknown: set())
assert fixed.doubts and {"hello", "help"} <= {c.lower() for c in fixed.doubts[0].choices}, fixed.doubts
# A name of where the user is counts: a control's name is a word a mistake is read as.
assert read("click the trasnpose button", oracle=lambda unknown: set()).text == "click the trasnpose button"
assert read("click the trasnpose button", oracle=lambda unknown: set(), here=["Transpose", "Cancel"]).text == "click the transpose button"
assert read("click the Trasnpose button", oracle=lambda unknown: set(), here=["Transpose"]).text == "click the Transpose button"
# A capitalised word in the middle of a sentence is a name, and is read only as a name.
assert read("switch to Thunderbrid", oracle=lambda unknown: set()).text == "switch to Thunderbrid"
assert read("open the Notpad", oracle=lambda unknown: set()).text == "open the Notepad"
# A word with a digit, and a word of two letters, are never changed.
assert read("set it to 5x", oracle=lambda unknown: set()).text == "set it to 5x"
# A fault of the oracle is no fault: only VisionClaw's own words count then.


def broken(unknown):
	raise OSError("no spell checker")


assert read("trun off the typing echo", oracle=broken).text == "turn off the typing echo"

# --- Words that must be left alone: found inside NVDA ---

# Josh, in Notepad, 2026-12-01: "What's in the ship menu?" was "Understood as: What's in the sub menu?". NVDA's user guide
# writes "sub-menu", and "ship" had the sound key of "sub". "sh" now has a sound of its own.
assert spelling.sound("ship") != spelling.sound("sub") and spelling.sound("shop") != spelling.sound("sub")
realWords = lambda unknown: {w for w in unknown if w in ("ship", "shop", "ten", "meet", "noon", "sea")}
subMenu = spelling.Lexicon()
subMenu.add("Open the sub-menu.\nthe sub menu\n" * 6, asked=True)
for said in ("What's in the ship menu?", "what is in the shop menu", "open the ship menu"):
	for oracle in (None, realWords):
		got = spelling.correct(said, spelling.Words([lexicon, subMenu], oracle))
		assert got.text == said and not got.changes, (said, got.text)
# Long prose (NVDA's help, the user's skills) writes everyday pairs often: there such a pair is no term a real word is read
# as. With NVDA's user guide as a source, "the first ten lines" had become "the first time lines", and "the text meet at
# noon" "the text mode".
prose = spelling.Lexicon(prose=True)
prose.add(("Press it the first time. The first item, the first line and the first word. Each time it speaks, at any time, "
	"some time later. The text mode is used. Read the text, select text, the text of the line. Browse mode, focus mode, "
	"say all mode, input help mode.\n") * 8, asked=True)
for said in ("read me the first ten lines of changelog.txt", "use powershell to put the text meet at noon on the clipboard",
		"What's in the ship menu?"):
	got = spelling.correct(said, spelling.Words([lexicon, prose], realWords))
	assert got.text == said and not got.changes, (said, got.text)
# Prose has slips of its own: NVDA's list of what is new writes "brows mode" three times and "speek" once. A word one slip
# from a word the same texts write far more often is no known word of theirs, and makes no known pair.
slipped = spelling.Lexicon(prose=True)
slipped.add(("Progress bars are announced in brows mode. Synths that speek fast.\n" + "In browse mode you speak and read. " * 70), asked=True)
slipped.add("Read in brows mode again. Then brows mode once more.\n", asked=True)
assert slipped.ownSlip("brows") and slipped.ownSlip("speek") and not slipped.ownSlip("browse") and not slipped.ownSlip("progress")
assert not slipped.known("speek") and not slipped.pairKnown("brows", "mode") and slipped.known("browse")
browsReal = lambda unknown: {w for w in unknown if w == "brows"}
for said, meant in (("Turn on brows mode.", "Turn on browse mode."), ("make nvda speek faster", "make nvda speak faster")):
	got = spelling.correct(said, spelling.Words([lexicon, slipped], browsReal)).text
	assert got == meant, (said, got)
# Other texts keep every word they write: only prose is read for its own slips.
plainText = spelling.Lexicon()
plainText.add("Synths that speek fast.\n" + "You speak and read. " * 25, asked=True)
assert plainText.known("speek") and not plainText.ownSlip("speek")
# A term that is most of its word's uses in prose still counts: the system tray, as NVDA's help writes it.
tray = spelling.Lexicon(prose=True)
tray.add("Icons in the system tray. The system tray holds icons. Open the system tray. A system tray icon.\n" * 3, asked=True)
assert tray.isTerm("system", "tray") and not prose.isTerm("first", "time") and not prose.isTerm("text", "mode")
# Without Windows' spell checker a capitalised name is no surer than any other word: "the screenshot Dave posted" had
# become "Wave", a name of NVDA's user guide.
wave = spelling.Lexicon()
wave.add("Wave files are played. Use Wave.\n" * 4, asked=True)
got = spelling.correct("can you tell me what's in the screenshot Dave posted", spelling.Words([lexicon, wave]))
assert got.text == "can you tell me what's in the screenshot Dave posted", got.text
# NVDA's help, as the add-on hands it to the grammar, only says which words are real: its long prose is no list of what
# people ask ("make nvda tlak faster" had become "make nvda dialog faster", "about the sea" "about these").
import types  # noqa: E402

from visionClaw import spellingtools  # noqa: E402

helpData = tempfile.mkdtemp(prefix="vc-spelling-")
try:
	os.makedirs(os.path.join(helpData, "help"))
	with open(os.path.join(helpData, "help", "userGuide.md"), "w", encoding="utf-8") as f:
		f.write("Open the sub-menu. The NVDA dialog opens. Read these. The NVDA dialog is closed. Read these lines.\n" * 10)
	stand = types.SimpleNamespace(understanding=understand.Grammar(None))
	spellingtools.setUp(stand, helpData)
	helped = stand.understanding
	helped.oracle = realWords
	assert [source[3] for source in helped.sources] == [False, True], helped.sources
	for said, meant in (("What's in the ship menu?", "What's in the ship menu?"), ("make nvda tlak faster", "make nvda talk faster"),
			("Read me a poem about the sea.", "Read me a poem about the sea.")):
		assert helped.read(said).text == meant, (said, helped.read(said).text)
	assert helped.lexicon().prose and helped.lexicon().known("dialog")
finally:
	shutil.rmtree(helpData, ignore_errors=True)

# --- The grammar ---

grammar = understand.Grammar(None)
grammar.oracle = real
# A word that decides what is kept as said, typed wrongly, is read first: what follows it stays the user's own.
reading = grammar.read("tpye helo into the search box")
assert reading.text == "type helo into the search box", reading.text
assert reading.said and ("tpye", "type", understand.GUESSED) in reading.changes
# A request to remember keeps the user's words; only the word that says remember is read.
reading = grammar.read("remeber that my dog is called Biscut")
assert reading.text == "remember that my dog is called Biscut", reading.text
# Words in quotes, a search and keys are never changed.
assert grammar.read('type "teh quik fox"').text == 'type "teh quik fox"'
assert grammar.read("search the web for quinao recipes").text == "search the web for quinao recipes"
assert grammar.read("press contrl+shift+escape").text in ("press control+shift+escape", "press contrl+shift+escape")
# What an add-on is to say is the user's own words.
addon = grammar.read("make an add-on that says helo wrold when I press nvda+shift+h", where=understand.ADDON)
assert "helo wrold" in addon.text, addon.text
# Heard wrongly: names a speech model gets wrong, said in the answer.
for said, meant in (("Make Nvidia speak faster.", "Make nvda speak faster."), ("And VDA, what time is it?", "nvda, what time is it?"),
		("Check for a new version of vision claw.", "Check for a new version of VisionClaw."),
		("Write click the volume icon.", "right click the volume icon.")):
	reading = grammar.read(said)
	assert reading.text.lower() == meant.lower() and reading.said, (said, reading.text)
# But "write" still begins text to be typed.
assert grammar.read("write hello there").text == "write hello there"
# Nothing is said for a request that needed nothing.
assert grammar.read("turn off the typing echo").changes == []
# The correction can be turned off, as the tests of the lines alone do.
bare = understand.Grammar(None)
bare.spelling = False
assert bare.read("trun off the typing echo").text == "trun off the typing echo"
# A settled doubt is written into the reading and said.
reading = understand.Reading("helo there", [], [spelling.Doubt("helo", 0, 4, ["help", "hello"])])
assert reading.settle("helo", "hello") and reading.text == "hello there" and reading.said and not reading.doubts

# --- Learned spellings: a layer below the user's own words ---

folder = tempfile.mkdtemp(prefix="visionclaw-spelling-")
try:
	store = learned.Spellings(folder)
	assert store.lines() == [] and store.find("vc") is None
	store.add("vc", "VisionClaw")
	assert store.lines() == [("vc", "VisionClaw")] and store.find("VC") == ("vc", "VisionClaw")
	mine = understand.Grammar(None)
	mine.learned = store
	reading = mine.read("check for a new version of vc")
	assert reading.text == "check for a new version of VisionClaw" and reading.said, reading.text
	assert ("vc", "VisionClaw", understand.LEARNT) in reading.changes
	# Never in a private place.
	assert mine.read("check for a new version of vc", learned=False).text == "check for a new version of vc"
	# Set aside: kept in the file and no longer used; taken away: gone.
	assert store.setAside("vc") and store.lines() == [] and store.find("vc") == ("vc", "VisionClaw")
	assert mine.read("check for a new version of vc").text == "check for a new version of vc"
	assert store.remove("vc") and store.find("vc") is None and not store.remove("vc")
	with open(store.path, encoding="utf-8") as f:
		assert f.read().startswith("# Words VisionClaw learned to read your way")

	# The curator writes one after a model read the same word the same way in requests that went well.
	cur = curator.Curator(folder)
	evidence = curator.Evidence()
	evidence.said, evidence.went, evidence.spelled = "plz opne the hlep page", True, [("hlep", "help", "model")]
	assert cur.curate(evidence) == "" and cur.spellings.find("hlep") is None
	told = cur.curate(evidence)
	assert told.startswith('VisionClaw noticed that "hlep" meant "help" in 2 of your requests'), told
	assert cur.spellings.find("hlep") == ("hlep", "help")
	item = cur.last()
	assert item["kind"] == learned.SPELLING and cur.exists(item)
	# Undo takes it away again.
	assert cur.undo(item["id"]).startswith("VisionClaw forgot a word you type or say your own way")
	assert cur.spellings.find("hlep") is None
	# What plain code read by itself, and a request that went badly, teach nothing.
	other = curator.Evidence()
	other.said, other.went, other.spelled = "trun it of", True, [("trun", "turn", understand.GUESSED)]
	cur.curate(other)
	cur.curate(other)
	assert cur.spellings.find("trun") is None
	bad = curator.Evidence()
	bad.said, bad.went, bad.spelled = "x", False, [("wrd", "word", "model")]
	cur.curate(bad)
	cur.curate(bad)
	assert cur.spellings.find("wrd") is None
finally:
	shutil.rmtree(folder, ignore_errors=True)

# --- A doubt put to a model ---


class Scripted:
	def __init__(self, answer):
		self.answer, self.asked = answer, []

	def json(self, role, system, user, schema, maxTokens=300):
		self.asked.append((system, user, schema))
		if isinstance(self.answer, Exception):
			raise self.answer
		return {"meant": self.answer}


doubt = spelling.Doubt("helo", 0, 4, ["help", "hello"])
model = Scripted(2)
assert spelling.settleDoubt(model, "vision", "system", "helo there", doubt) == "hello"
system, user, schema = model.asked[0]
assert schema["properties"]["meant"]["enum"] == [1, 2, 3] and '3. helo, as it was written' in user, user
assert "for example" not in (spelling.DOUBT_SYSTEM + user).lower()
assert spelling.settleDoubt(Scripted(3), "vision", "system", "helo there", doubt) is None
assert spelling.settleDoubt(Scripted(9), "vision", "system", "helo there", doubt) is None
assert spelling.settleDoubt(Scripted(ValueError("no")), "vision", "system", "helo there", doubt) is None


class Cancelled(Exception):
	pass


try:
	spelling.settleDoubt(Scripted(Cancelled()), "vision", "system", "helo there", doubt)
	raise AssertionError("a stop must pass on")
except Cancelled:
	pass

# --- Whole requests through the orchestrator, with a scripted model ---

from test_core import FakeRuntime, makeRegistry, script  # noqa: E402
from visionClaw.claw import orchestrator  # noqa: E402
from visionClaw.claw import task as taskModule  # noqa: E402

GOOD = {"setting": "speech.rate", "value": "70"}


def runner(pick, entry=None):
	base = script(forms=[GOOD] * 6)
	asked = []

	def run(role, system, user):
		if "may be a mistake" in user:
			asked.append(user)
			return {"meant": pick}
		return base(role, system, user)
	runtime = FakeRuntime(run)
	if entry is not None:
		runtime.entry = lambda role: entry
	orch = orchestrator.Orchestrator(runtime, makeRegistry({}), lambda question, choices: 0, lambda: "Program: notepad.")
	orch.understanding = understand.Grammar(None)
	orch.understanding.oracle = lambda unknown: set()
	orch.wordsHere = lambda: ["Notepad"]
	return orch, asked


orch, asked = runner(2)
task = orch.run(taskModule.Task("helo, make nvda speak faster"))
assert task.state == taskModule.DONE, task.log
assert len(asked) == 1 and '"helo"' in asked[0] and "as it was written" in asked[0], asked
assert ("helo", "hello", "model") in task.spelled, task.spelled
# Read as a greeting, it is left out, and the user is told how the request was understood.
assert task.request == "make nvda speak faster" and task.answer.startswith("Understood as: make nvda speak faster."), task.answer
# The word as it was written, chosen: nothing changes for it.
orch, asked = runner(3)
task = orch.run(taskModule.Task("helo, make nvda speak faster"))
assert len(asked) == 1 and not any(by == "model" for _t, _m, by in task.spelled), task.spelled
# The very smallest models are not asked: the word stays as it was written.
orch, asked = runner(1, entry={"thinking": False, "suggest": False})
task = orch.run(taskModule.Task("helo, make nvda speak faster"))
assert asked == [] and not any(by == "model" for _t, _m, by in task.spelled), (asked, task.spelled)
# A slip plain code is sure of needs no model, and is said.
orch, asked = runner(1)
task = orch.run(taskModule.Task("make nvda speak fatser"))
assert asked == [] and task.request == "make nvda speak faster", (asked, task.request)
assert task.answer.startswith("Understood as: make nvda speak faster."), task.answer

# --- Nothing that was spelled right is changed ---

texts = [t for ts in json.load(open(os.path.join(EVAL, "known.json"), encoding="utf-8"))["jobs"].values() for t in ts]
for path in sorted(glob.glob(os.path.join(EVAL, "requests*.json"))):
	texts += [item["request"] for item in json.load(open(path, encoding="utf-8")).get("requests", [])
		if isinstance(item, dict) and isinstance(item.get("request"), str)]
plainGrammar = understand.Grammar(None)
changed = [text for text in dict.fromkeys(texts) if plainGrammar.read(text).text != bare.read(text).text]
otherJob = [text for text in changed if planner.hint(plainGrammar.read(text).text) != planner.hint(bare.read(text).text)]
# Without Windows' spell checker (as here), measured on 2026-11-25: one of 1,803 changed ("cutoff" read as "cut off"),
# none to another job. With it, none (tests/eval_typos.py --windows; the script in docs/STATUS.md).
assert len(changed) <= 1 and not otherJob, (changed, otherJob)

# --- The sets written before the code: never fewer than on 2026-11-25 ---

# Without Windows (as here): "remeber" is no swap or doubled letter, so it is left for a model (the word that says
# remember must never be read from a real word, such as "tape" read as "type").
LEAST = {"typos": 43, "misheard": 18}
for name, least in LEAST.items():
	items = json.load(open(os.path.join(EVAL, name + ".json"), encoding="utf-8"))["pairs"]
	right = sum(" ".join(plainGrammar.read(i["said"]).text.lower().split()) == " ".join(plainGrammar.read(i["meant"]).text.lower().split())
		for i in items)
	assert right >= least + sum(i["said"] == i["meant"] for i in items), (name, right)
print("OK")
