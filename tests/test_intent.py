# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""What a person means: a program to be written, a command to be run, a file to be run, or plain talk (claw/intent.py, cmdline.py,
namedpath.py, talk.py, goose.py), by plain code and with a scripted model, in the Ask window's planning and in the chat. Nothing is
run and no program is looked for on this computer."""
import json
import os
import tempfile

import harness  # noqa: F401
from eval_chatdo import registry as standIns
from eval_cmd import score as commands
from eval_intent import score as intents
from visionClaw.claw import chatdo, cmdline, computer, goose, intent, llm as llmModule, lookup, namedpath, planner, planning, talk, understand

EVAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval")

# --- The sets, written before the code. Never write a rule from the second and third; they were run on 2026-12-22 and are spent. ---
for name, least in (("requests-cmd", 68), ("requests-cmd2", 54), ("requests-cmd3", 31)):
	right, count, misses, reached, wanted = commands(name)
	assert right >= least, (name, right, misses)
for name, ask, chat in (("requests-intent", 68, 62), ("requests-intent2", 56, 51), ("requests-intent3", 38, 36)):
	items, misses, chatMisses = intents(name)
	assert len(items) - len(misses) >= ask and len(items) - len(chatMisses) >= chat, (name, misses, chatMisses)

# --- Nothing that was asked of VisionClaw before is taken. ---
older, taken = 0, []
expected = {"tell me a joke"}
goose.setState(True, goose.ASK_ME, ["Garden", "Dice Game"])
for name in sorted(os.listdir(EVAL)):
	if not name.startswith(("requests", "answers", "known", "words")) or name.startswith(("requests-cmd", "requests-intent", "requests-goose", "requests-mean", "requests-tools", "requests-test")):
		continue
	with open(os.path.join(EVAL, name), encoding="utf-8") as f:
		data = json.load(f)
	for item in data if isinstance(data, list) else data.get("requests") or data.get("items") or [text for texts in (data.get("jobs") or {}).values() for text in texts]:
		text = item if isinstance(item, str) else item.get("request") or item.get("ask") or ""
		older += 1
		if text and text not in expected and (planner.hint(text) in cmdline.JOBS + (talk.JOB, goose.TASK)):
			taken.append((name, text, planner.hint(text)))
assert older > 1500, older
assert taken == [("requests-ps4.json", "how do i install grep on windows", cmdline.HELP)], taken
goose.setState(False)

# --- A file written out by its whole path is that file, and nothing is searched for by its words. ---
folder = tempfile.mkdtemp(prefix="visionclaw-test-intent-")
try:
	program = os.path.join(folder, "One Drive", "Garden", "days_until_spring.py")
	os.makedirs(os.path.dirname(program))
	letter = os.path.join(folder, "my letter.txt")
	for path in (program, letter):
		with open(path, "w", encoding="utf-8") as f:
			f.write("print(1)\n")
	# The owner's own words of 2026-12-22, with this path in place of theirs: Documents was opened.
	for said in (f'run "{program}"', f"run {program}", f"please run the program {program}.", f"start '{program}'", f'python "{program}"', f"run the file at {program} for me", f'"{program}"'):
		found = goose.wish(said)
		assert found and found["job"] == goose.RUN and os.path.normcase(found["path"]) == os.path.normcase(program), (said, found)
		assert planner.hint(said) == goose.RUN, (said, planner.hint(said))
	assert goose.wish(f'run "{program}" --days 3')["given"] == "--days 3"
	for said in (f"open {letter}", f'open "{letter}"', f'open the folder "{os.path.dirname(program)}"', f"{letter}"):
		assert planner.hint(said) == "open_thing" and computer.pathSaid(said).there, (said, planner.hint(said))
	assert computer.wanted(f'open "{letter}"') == letter and computer.wanted("open my recycle bin, please") == "recycle bin"
	assert goose.wish(f"what is in {program}") is None and goose.wish(f"delete {program}") is None and goose.wish(f"open {letter}") is None
	gone = os.path.join(folder, "gone.py")
	assert not namedpath.find(f"run {gone}").there and "There is no file" in namedpath.notThere(namedpath.find(f"run {gone}"))
	assert namedpath.find("run garden.py") is None and namedpath.find("what does 3:4 mean") is None
	# A path on another computer is not even looked at: asking whether it is there would reach that computer.
	assert namedpath.find(r"open \\server\share\a.txt") is None
	# Its words are not read as other words.
	assert understand.Grammar().read(f'run "{program}"').text == f'run "{program}"'
finally:
	import shutil
	shutil.rmtree(folder, ignore_errors=True)
assert goose.wish("run days_until_spring.py")["file"] == "days_until_spring.py"

# --- A command typed as one is run as it stands; a wish in other words is worked out. ---
for said, command in (("adb devices", "adb devices"), ("run ipconfig /all", "ipconfig /all"), ("can you run `git status`", "git status"), ("Get-Process | Sort-Object CPU", "Get-Process | Sort-Object CPU"),
		('git commit -m "fix the thing"', 'git commit -m "fix the thing"'), ("in the terminal, run whoami", "whoami"), ("run git log for the last five changes", ""), ("run ipconfig and read me the default gateway", ""),
		("python is a snake", ""), ("sort names.txt", ""), ("open notepad", ""), ("clear out the recycle bin", "")):
	assert cmdline.literal(said, locate=lambda name: None) == command, (said, cmdline.literal(said, locate=lambda name: None))
	if command:
		assert cmdline.wish(said)["command"] == command and planner.hint(said) == cmdline.DO
assert cmdline.wish("use ffmpeg to turn a.wav into an mp3")["tool"] == "ffmpeg" and planner.hint("use ffmpeg to turn a.wav into an mp3") == cmdline.DO
assert cmdline.onlyItself("adb") and not cmdline.onlyItself("grep")
assert "not on this computer" in cmdline.missing("adb") and "does not download" in cmdline.missing("adb")
# What only lists or reads on a phone is not asked about; what changes it is.
for command in ("adb devices", "adb -s 12 shell getprop ro.product.model", "adb shell pm list packages", "adb pull /sdcard/a.jpg", "adb shell wm size"):
	assert not goose.reaches(command, r"C:\x"), command
for command in ("adb install a.apk", "adb shell reboot", "adb shell ls; reboot", "adb shell find /sdcard -delete", "adb shell wm size 10x10", "adb uninstall com.x", "adb push a /sdcard", "adb shell pm list packages | sh"):
	assert goose.reaches(command, r"C:\x"), command

# --- Plain talk. ---
for said in ("hello", "Tell me a joke.", "write a poem about snow", "I'm bored", "thank you, that helped"):
	assert talk.wish(said) and planner.hint(said) == talk.JOB, said
for said in ("write my address in this document", "thank you note.docx open it", "write a poem in Notepad", "write a skill for the game", "tell me the title", "how are the controls in this window laid out"):
	assert not talk.wish(said), said
assert talk.may("who wrote dracula") and not talk.may("what does this button do") and not talk.may("when is the shop open")
assert talk.label("who wrote dracula") == talk.FROM_MODEL and talk.label("tell me a joke") == ""
assert talk.changing("what's the weather like in Leeds").startswith("The answer to that changes") and not talk.changing("who wrote dracula")
talk.went(False)
assert not talk.goesOnWith("another one")
talk.went(True)
assert talk.goesOnWith("another one") and talk.goesOnWith("make it shorter") and not talk.goesOnWith("make the speech slower") and not talk.goesOnWith("open notepad")
talk.went(False)
# Nothing on this computer answers a question about the world: then the model does, and that is said.
nothing = lookup.nothingText("who wrote dracula", "notepad")
assert planning.unanswered(nothing) and planning.nextWay("who wrote dracula", ["nvda_question"], planner.RECIPES) == talk.JOB
assert planning.nextWay("what does this button do", ["nvda_question"], planner.RECIPES) is None
assert planning.nextWayText(talk.JOB) == "Nothing on this computer is about that."


# --- The user's model says what is meant where plain code is not sure. ---
class Model:
	"""A scripted model: says[...] is what it answers, by the start of the question's system prompt."""

	def __init__(self, wants, choice="click", suggest=True, rate=None):
		self.wants, self.choice, self.asked = wants, choice, []
		self.runtime = self
		self.suggest, self.rate = suggest, rate

	def entry(self, role):
		return {"suggest": self.suggest}

	def readingRate(self, role):
		return self.rate

	def json(self, role, system, user, schema, **options):
		name = next(iter(schema["properties"]))
		self.asked.append((name, schema["properties"][name].get("enum")))
		if name == "wants":
			return {"wants": self.wants}
		return {"choice": self.choice if self.choice in schema["properties"]["choice"]["enum"] else planner.OTHER}


tools = standIns()


def chosen(text, wants, **options):
	model = Model(wants, **options)
	return planner.classify(model, "vision", text, "", tools), [name for name, _offered in model.asked]


goose.setState(True, goose.ASK_ME)
assert chosen("my brain needs something to chew on", intent.TALK) == (talk.JOB, ["wants"])
assert chosen("i fancy having a wee thing that shuffles my quiz cards", intent.PROGRAM) == (goose.TASK, ["wants"])
assert chosen("see whether the phone on the cable answers", intent.COMMAND) == (cmdline.DO, ["wants"])
# A question is looked up first, in what is on this computer; the model's word that it is talk is kept for the way after it.
assert chosen("where did the vikings come from", intent.TALK) == ("nvda_question", ["wants"]) and talk.may("where did the vikings come from")
# Words that name something of the computer are never talk, whatever a model says.
assert chosen("something with my taskbar maybe", intent.TALK)[0] != talk.JOB
# The computer: the usual choice among the jobs, without those the model has just ruled out.
found, asked = chosen("jiggle the thingamajig", intent.COMPUTER)
assert found == "click" and asked == ["wants", "choice"], (found, asked)
# What plain code is sure of is not asked, nor is a very small model, nor one that reads too slowly here.
assert chosen("adb devices", intent.TALK) == (cmdline.DO, []) and chosen("tell me a joke", intent.COMPUTER) == (talk.JOB, [])
assert "wants" not in chosen("jiggle the thingamajig", intent.TALK, suggest=False)[1] and "wants" not in chosen("jiggle the thingamajig", intent.TALK, rate=9.0)[1]
# Without Goose, a program is said to need it, and nothing is offered to be installed.
goose.setState(False)
assert chosen("i fancy having a wee thing that shuffles my quiz cards", intent.PROGRAM) == (talk.JOB, ["wants"])
assert talk.programs("i fancy having a wee thing that shuffles my quiz cards") and "set up Goose" in talk.CODE
assert intent.read({"wants": "Talk"}, [intent.TALK]) == intent.TALK and intent.read({"wants": "x"}, [intent.TALK]) is None and intent.read({}, [intent.TALK]) is None
offered = intent.ways([intent.TALK], unsure=True)
assert offered == [intent.TALK, intent.COMPUTER, intent.UNSURE] and "- program:" not in intent.system(offered) and "- unsure:" in intent.system(offered)

# --- In the chat. ---
goose.setState(True, goose.ASK_ME)
way = chatdo.act("read the whole page", tools)
assert way.kind == chatdo.TALK and chatdo.openMeaning("read the whole page", way, tools)
assert not chatdo.openMeaning("tell me a joke", chatdo.act("tell me a joke", tools), tools)
there = chatdo.meantWay(intent.COMPUTER, "read the whole page", tools)
assert there.kind == chatdo.DO and there.window, there
assert chatdo.meantWay(intent.COMPUTER, "what song is playing", tools).kind == chatdo.LOOK
assert chatdo.meantWay(intent.TALK, "x", tools) is None and chatdo.meantWay(None, "x", tools) is None
assert chatdo.meantWay(intent.PROGRAM, "x", tools).recipe == goose.TASK and chatdo.meantWay(intent.COMMAND, "see to the phone", tools).recipe == cmdline.DO
assert chatdo.meantWay(intent.UNSURE, "x", tools).kind == chatdo.UNSURE
assert intent.PROGRAM in chatdo.intentWays(tools) and intent.UNSURE in chatdo.intentWays(tools)
assert chatdo.route("adb devices", (), tools).recipe == cmdline.DO and chatdo.route("how do i list my phones with adb", (), tools).kind == chatdo.TALK
goose.setState(False)
assert intent.PROGRAM not in chatdo.intentWays(tools) and chatdo.act("write me a program that rolls dice", tools).kind == chatdo.TALK
assert llmModule is not None

# --- The description window hands on what is something to do, and keeps every question about the picture. ---
goose.setState(True, goose.ASK_ME)
for text in ("open my Documents folder", "ping google.com", "make NVDA speak faster", "write me a dice game in python", "open wikipedia.org"):
	assert intent.handsOn(text), (text, planner.hint(text))
asks = []
for name in ("chat-pics.json", "chat-pics-held.json"):
	with open(os.path.join(EVAL, name), encoding="utf-8") as f:
		data = json.load(f)
	for item in data if isinstance(data, list) else next(value for value in data.values() if isinstance(value, list)):
		text = item if isinstance(item, str) else item.get("message") or item.get("ask") or item.get("text") or ""
		asks.append(text)
wrong = [text for text in asks if intent.handsOn(text)]
assert len(asks) > 70 and not wrong, (len(asks), wrong)
for text in ("what does the button say", "is there a menu", "read the last line", "how do i open this", "open file dialog says what?", "translate the text", "who is this"):
	assert not intent.handsOn(text), text
assert planner.hint("squash holiday.mp4 so it fits in an email, ffmpeg should do") == cmdline.DO and planner.hint("get FFmpeg for video") == "get_ffmpeg"
print("intent, talk, commands, named files: all right")
print("OK")
