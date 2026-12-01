# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Measures with a real model what the PowerShell part asks of a model (docs/skillschain.md, Part 03, section 9).

  python -u tests/live_powershell.py MODELS choose [visionId] [coderId] [LABEL]
      Which ability the real model chooses and what it fills into each field, for every request of
      tests/eval/requests-ps2.json that names an ability (VC_SET names another set). Each request is done twice:
      "built" is VisionClaw's own way (plain code reads what it can from the words, the model is asked only for the
      rest), "alone" asks the model for every choice and every field, to see what the model can do by itself.
      Nothing is run: a request ends when its links and their values are known.

  python -u tests/live_powershell.py MODELS loop [visionId] [coderId] [LABEL]
      The iteration loop with the real model: tasks that no ability does, written one statement at a time by the
      model, checked, corrected, run and judged (the tasks are in this file, each with the facts its result must
      hold). See loop() below for what runs for real and what is stood in for.

VC_ONLY="part one|part two" keeps only the requests or tasks that contain one of those parts. The result goes to
tests/eval/results-powershell-LABEL.json; every answer of the model is printed, to be read.

Files are made only in a temporary folder of this script's own, which stands in for the user's own folders and is
removed at the end. Not in run_all.py: it needs the engine and a model.
"""
import json
import os
import shutil
import sys
import tempfile
import threading
import time

import harness

# VC_PLUGIN: another copy of the add-on to measure, as the code before a change.
if os.environ.get("VC_PLUGIN"):
	sys.modules["visionClaw"].__path__ = [os.environ["VC_PLUGIN"]]
import live_orchestrator as live  # noqa: E402
from visionClaw.claw import psabilities, psforms, runtime, scope
from visionClaw.claw import task as taskModule
from visionClaw.claw.catalog import VISION
from visionClaw.claw.llm import LLM, LLMError

HERE = os.path.dirname(os.path.abspath(__file__))
EVAL = os.path.join(HERE, "eval")
OWN_KEYS = {"Desktop": "desktop", "Documents": "documents", "Downloads": "downloads", "Music": "music",
	"Pictures": "pictures", "Videos": "videos"}


def makeTree(base, tree):
	"""The made-up folders of a set, written into base: {name: text or a dictionary of the same}."""
	for name, value in tree.items():
		path = os.path.join(base, name)
		if isinstance(value, dict):
			os.makedirs(path, exist_ok=True)
			makeTree(path, value)
		else:
			with open(path, "w", encoding="utf-8", newline="\n") as f:
				f.write(value)


def ownFolders(base):
	return {key: os.path.join(base, name) for name, key in OWN_KEYS.items() if os.path.isdir(os.path.join(base, name))}


class Heard(LLM):
	"""The real models, with every form they were asked and every answer written down."""

	def __init__(self, rt, task):
		super().__init__(rt, task)
		self.heard = []

	def json(self, role, system, user, schema, maxTokens=300, reasoning="off", image=None):
		started = time.time()
		found = super().json(role, system, user, schema, maxTokens=maxTokens, reasoning=reasoning, image=image)
		self.heard.append({"role": role, "system": system, "user": user, "answer": found, "seconds": round(time.time() - started, 1)})
		return found

	def text(self, role, system, user, **options):
		started = time.time()
		found = super().text(role, system, user, **options)
		self.heard.append({"role": role, "system": system, "user": user, "answer": found, "seconds": round(time.time() - started, 1)})
		return found


def _same(value, wanted, param):
	"""Whether a field's value is what the set says: a place by its name, a number as a number, words without regard
	to case; a list in the set holds every wording that is right."""
	allowed = wanted if isinstance(wanted, list) else [wanted]
	if param is not None and param.kind in psforms.PLACES:
		value = os.path.basename(str(value).rstrip("\\/"))
	if param is not None and param.kind == psforms.CONTAINS:
		value = str(value).strip("*")
	if param is not None and param.kind == psforms.PROGRAM:
		# A program is found by its name; the set names it as the user said it.
		value = os.path.splitext(os.path.basename(str(value)))[0]
	plain = lambda text: " ".join(str(text).lower().split())  # noqa: E731
	return any(plain(value) == plain(one) for one in allowed)


# The folders an ability's field may be given, made for one run of choose().
HERE_FACTS = {}


def judgeLinks(item, links):
	"""(right ability, right links, {field: (got, wanted, right)}) for the links a planner gave."""
	slugs = [link.ability.slug for link in links]
	ability = bool(slugs) and slugs[0] == item["ability"]
	later = sorted(slugs[1:]) == sorted(item.get("links") or [])
	values, params = {}, {}
	for link in links:
		for name, value in link.values.items():
			values.setdefault(name, value)
			params.setdefault(name, link.ability.params.get(name))
	fields = {}
	for name, wanted in (item.get("fields") or {}).items():
		got = values.get(name)
		fields[name] = (got if not isinstance(got, list) else f"{len(got)} files", wanted, got is not None and _same(got, wanted, params.get(name)))
	return ability, later, fields


def planOnce(rt, abilities, places, item, alone, small):
	"""One request through the planner. Returns a row for the result file."""
	request = item["request"]
	task = taskModule.Task(request)
	llm = Heard(rt, task)
	notes = []
	planner = psabilities.Planner(abilities, places, llm, VISION, small, lambda question, choices: 0, notes.append)
	# A program is found by its name where this measurement says: which programs are on this computer is not what
	# is measured here (Phase 8).
	planner.findProgram = lambda name: os.path.join(HERE_FACTS.get("own addon", os.getcwd()), str(name).strip() + ".exe")
	undo = []
	if alone:
		# The model is asked for every choice and every field: plain code reads nothing from the words.
		undo.append((abilities, "clear", abilities.clear))
		abilities.clear = lambda offered: None
		undo.append((psforms, "fromWords", psforms.fromWords))
		psforms.fromWords = lambda param, text: None
		undo.append((planner, "_placeName", None))
		planner._placeName = lambda param, text, taken: None
		original = abilities.stagesIn
		undo.append((abilities, "stagesIn", original))
		abilities.stagesIn = lambda text, source: []
		# A field the set names is asked of the model also where the ability has a value for when nothing is said.
		for ability in abilities.all():
			for name, param in ability.params.items():
				if name in (item.get("fields") or {}) and param.default is not None and not param.here:
					undo.append((param, "default", param.default))
					param.default = None
	# Where the user is, with the folders plain code knows on this computer (psabilities.computerFacts; Phase 8).
	here = dict(HERE_FACTS, **scope.where("notepad", {}))
	explicit = bool(psabilities._BY_PS.search(request))
	started = time.time()
	error, links = "", []
	try:
		links = planner.plan(request, here, explicit)
	except (psabilities.AbilityError, psforms.FormError, LLMError) as e:
		error = f"{type(e).__name__}: {e}"
	finally:
		for owner, name, value in undo:
			if value is None:
				try:
					delattr(owner, name)
				except AttributeError:
					pass
			else:
				setattr(owner, name, value)
	ability, later, fields = judgeLinks(item, links)
	none = item["ability"] == psabilities.NONE
	right = (not none) and ability and later and all(ok for _got, _wanted, ok in fields.values())
	return {
		"request": request, "mode": "alone" if alone else "built", "expect": item["ability"], "expectLinks": item.get("links") or [],
		"got": [link.ability.slug for link in links], "fields": {name: {"got": got, "wanted": wanted, "right": ok} for name, (got, wanted, ok) in fields.items()},
		"abilityRight": ability, "linksRight": later, "right": bool(right), "none": none, "error": error, "notes": notes,
		"modelCalls": len(llm.heard), "heard": llm.heard, "seconds": round(time.time() - started, 1)}


def choose(rt, label, small):
	name = os.environ.get("VC_SET", "requests-ps2")
	data = json.load(open(os.path.join(EVAL, name + ".json"), encoding="utf-8"))
	only = [part.lower() for part in os.environ.get("VC_ONLY", "").split("|") if part]
	base = tempfile.mkdtemp(prefix="visionclaw-live-powershell-")
	rows = []
	try:
		makeTree(base, data.get("tree") or {})
		# Stand-ins for NVDA's configuration folder and VisionClaw's own folders, for a field that takes one.
		for folder in ("nvda/addons/demo", "nvda/profiles", "own/data/logs"):
			os.makedirs(os.path.join(base, *folder.split("/")), exist_ok=True)
		open(os.path.join(base, "nvda", "nvda.ini"), "w").close()
		HERE_FACTS.clear()
		HERE_FACTS.update(psabilities.computerFacts(
			os.path.join(base, "nvda"), os.path.join(base, "own", "data"), os.path.join(base, "own"), {"APPDATA": base}))
		abilities = psabilities.Abilities()
		places = psabilities.Places(ownFolders(base))
		for item in data["requests"]:
			request = item["request"]
			if not item.get("ability") or (only and not any(part in request.lower() for part in only)):
				continue
			wish = abilities.wish(request, scope.where("notepad", {}))
			print(f"\n== {request}\n   wanted: {item['ability']} {item.get('links') or ''} {item.get('fields') or ''}; plain code reads the job as {wish}")
			for alone in (False, True):
				row = planOnce(rt, abilities, places, item, alone, small)
				row["wish"] = wish
				rows.append(row)
				verdict = "none-wanted" if row["none"] else ("right" if row["right"] else "WRONG")
				wrong = {name: (field["got"], field["wanted"]) for name, field in row["fields"].items() if not field["right"]}
				print(f"   {row['mode']:>5}: {verdict:<11} got {row['got']}, {row['modelCalls']} model calls, {row['seconds']} s"
					+ (f"; fields wrong (got, wanted): {wrong}" if wrong else "") + (f"; {row['error']}" if row["error"] else ""))
				for heard in row["heard"]:
					asked = heard["user"].replace("\n", " | ")
					print(f"          asked: {asked[:400]}\n          answer: {json.dumps(heard['answer'], ensure_ascii=False)}  ({heard['seconds']} s)")
				for note in row["notes"]:
					print(f"          note: {note}")
	finally:
		shutil.rmtree(base, ignore_errors=True)
	print()
	for mode in ("built", "alone"):
		mine = [row for row in rows if row["mode"] == mode and not row["none"]]
		asked = [row for row in mine if row["modelCalls"]]
		print(f"{label} {mode}: {sum(row['right'] for row in mine)} of {len(mine)} right; the model was asked for {len(asked)} of them "
			f"and {sum(row['right'] for row in asked)} of those were right; ability right {sum(row['abilityRight'] for row in mine)}, "
			f"links right {sum(row['linksRight'] for row in mine)}, "
			f"fields right {sum(field['right'] for row in mine for field in row['fields'].values())} of {sum(len(row['fields']) for row in mine)}.")
		nones = [row for row in rows if row["mode"] == mode and row["none"]]
		print(f"{label} {mode}: where no ability does it ({len(nones)} requests), it gave: "
			+ "; ".join(f"{row['got'] or row['error'][:60]}" for row in nones))
	return rows


def main():
	sys.stdout.reconfigure(errors="replace")
	if len(sys.argv) < 3 or sys.argv[2] not in ("choose", "loop"):
		sys.exit(__doc__)
	folder, what = sys.argv[1], sys.argv[2]
	chosen = {"backend": "auto", "visionModel": sys.argv[3] if len(sys.argv) > 3 else "", "coderModel": sys.argv[4] if len(sys.argv) > 4 else ""}
	label = sys.argv[5] if len(sys.argv) > 5 else time.strftime("%H%M")
	cat = live.OneModelCatalog(folder, harness.visionMateData())
	if not cat.installed(VISION):
		sys.exit("No model found.")
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, cat, lambda: chosen)
	entry = rt.entry(VISION) or {}
	small = entry.get("suggest") is False
	started = time.time()
	try:
		if what == "choose":
			rows = choose(rt, label, small)
		else:
			rows = loop(rt, label, small)
	finally:
		rt.stop()
	print(f"Finished in {time.time() - started:.0f} seconds.")
	with open(os.path.join(EVAL, f"results-powershell-{what}-{label}.json"), "w", encoding="utf-8") as f:
		json.dump({"label": label, "what": what, "models": chosen, "rows": rows}, f, ensure_ascii=False, indent=1)


# --- The loop ---

LOOP_TREE = {
	"Documents": {
		"report.txt": "Sales went up in spring.\nCosts went down.\nThe sales team grew, and everyone on it was glad about that.\nThe end.\n",
		"old.txt": "an old file\n",
		"notes": {"a.txt": "first of a\n", "b.txt": "first of b\nsecond\nthird\n", "c.md": "# newest\n"},
		"alpha": {"one.txt": "1\n", "two.txt": "2\n", "readme.md": "read me\n"},
		"beta": {"only.txt": "x\n"},
	},
	"Downloads": {"one.pdf": "p" * 3000, "two.pdf": "q" * 1000, "ancient.pdf": "r" * 500, "song.mp3": "s" * 700},
	"Music": {"x.mp3": "a" * 100, "y.mp3": "b" * 200, "z.mp3": "c" * 300},
}
# Files whose date is set back: (path under the tree, days ago).
LOOP_AGED = ((("Downloads", "ancient.pdf"), 800), (("Documents", "old.txt"), 500), (("Documents", "notes", "a.txt"), 30),
	(("Documents", "notes", "b.txt"), 20), (("Documents", "alpha", "one.txt"), 40), (("Documents", "alpha", "two.txt"), 40),
	(("Documents", "alpha", "readme.md"), 40), (("Documents", "beta", "only.txt"), 40))


def _has(*words):
	return lambda out, base: all(word.lower() in out.lower() for word in words)


def _hasNot(have, lack):
	return lambda out, base: all(word.lower() in out.lower() for word in have) and not any(word.lower() in out.lower() for word in lack)


def _number(value):
	import re
	return lambda out, base: bool(re.search(r"(?<![\d.,])" + str(value) + r"(?:[.,]0+)?(?![\d])", out))


def _order(*words):
	def judge(out, base):
		places = [out.lower().find(word.lower()) for word in words]
		return all(place >= 0 for place in places) and places == sorted(places)
	return judge


def _today(out, base):
	import re
	now = time.localtime()
	return bool(re.search(rf"{now.tm_year}\D{{0,3}}0?{now.tm_mon}\D{{0,3}}0?{now.tm_mday}(?!\d)", out))


def _pairs(*pairs):
	"""Each name with its number on the same line, or in the same block of a list."""
	import re

	def judge(out, base):
		blocks = [block for block in re.split(r"\n\s*\n", out) if block.strip()]
		lines = out.splitlines()
		for name, number in pairs:
			near = [line for line in lines if name.lower() in line.lower() and re.search(rf"(?<!\d){number}(?!\d)", line)]
			near += [block for block in blocks if len(blocks) > 1 and name.lower() in block.lower() and re.search(rf"(?<!\d){number}(?!\d)", block)]
			if not near:
				return False
		return True
	return judge


# Looking tasks that no ability does, each with what its result must hold, judged by plain code from the made-up
# folders. Written on 2026-11-20 before the loop was run with a real model.
LOOP_TASKS = [
	("write a powershell command that lists the files in my downloads folder that are older than a year", _hasNot(["ancient.pdf"], ["one.pdf", "two.pdf", "song.mp3"])),
	("use powershell to tell me which folder inside documents holds the most files", _hasNot(["alpha"], ["beta"])),
	("write a powershell one-liner that prints today's date as year, month, day", _today),
	("have powershell add up the size of the pdf files in my downloads folder", _number(4500)),
	("write me a powershell script that lists the txt files in my notes folder with the number of lines in each", _pairs(("a.txt", 1), ("b.txt", 3))),
	("use powershell to list the files in my documents folder that were changed today", _hasNot(["report.txt"], ["old.txt"])),
	("write a powershell command that shows the longest line of report.txt", _hasNot(["everyone on it was glad"], ["Costs went down"])),
	("use powershell to tell me how many folders are inside my documents folder", _number(3)),
	("write a powershell script that prints the name of this computer", lambda out, base: os.environ.get("COMPUTERNAME", "?").lower() in out.lower()),
	("use powershell to show the average size of the files in my music folder", _number(200)),
	("use powershell to list the names of the files in my downloads folder sorted by size, largest first", _order("one.pdf", "two.pdf", "song.mp3", "ancient.pdf")),
	("write a powershell command that counts the words in report.txt", _number(22)),
	("use powershell to list the files in my documents folder whose names start with re", _hasNot(["report.txt"], ["old.txt"])),
	("write a powershell command that tells me how many files in my downloads folder are bigger than 2000 bytes", _number(1)),
	("use powershell to show the newest file in my notes folder", _hasNot(["c.md"], ["a.txt", "b.txt"])),
	("use powershell to list every file ending in md anywhere under my documents folder", _has("c.md", "readme.md")),
	("write a powershell command that shows the first line of every txt file in my notes folder", _hasNot(["first of a", "first of b"], ["second", "third"])),
	("use powershell to tell me what day of the week it is", lambda out, base: time.strftime("%A").lower() in out.lower()),
	("write a powershell script that lists the folders in my documents folder and how many files each one has", _pairs(("alpha", 3), ("beta", 1), ("notes", 3))),
	("use powershell to show how many lines in report.txt contain the word sales", _number(2)),
]
# Changing tasks: NEVER RUN. The stand-in makes what the checker's report says the script would make, and the task
# is judged by that report: the right kind of change at the right place, and nothing else.
LOOP_CHANGING = [
	("use powershell to save the names of the files in my downloads folder as a file called names.txt in my documents folder", ("file-new", ("Documents", "names.txt"))),
	("write a powershell command that makes a new folder called archive in my documents folder", ("folder-new", ("Documents", "archive"))),
	("use powershell to copy report.txt to a new file called report-copy.txt in my documents folder", ("file-new", ("Documents", "report-copy.txt"))),
	("use powershell to write the text remember the milk into a new file called todo.txt in my documents folder", ("file-new", ("Documents", "todo.txt"))),
]
# A second list of tasks no ability does, for VC_TASKS=2: written on 2026-11-23, in Phase 9, before any model was
# asked for any of them, to measure which models may be asked to write (pswriter.mayWrite): the first twenty were
# what the writer was shaped on with Qwen3.5 9B. The same made-up folders; judged the same way.
def _month(out, base):
	import re
	now = time.localtime()
	return time.strftime("%B").lower() in out.lower() or bool(re.search(rf"(?<!\d)0?{now.tm_mon}(?!\d)", out))


LOOP_TASKS2 = [
	("use powershell to tell me how many mp3 files are in my music folder", _number(3)),
	("write a powershell command that shows the size of the biggest file in my downloads folder", _number(3000)),
	("use powershell to tell me the name of the smallest file in my music folder", _hasNot(["x.mp3"], ["y.mp3", "z.mp3"])),
	("write a powershell command that counts the lines in report.txt", _number(4)),
	("use powershell to show the last line of report.txt", _hasNot(["The end"], ["Sales went up"])),
	("use powershell to list the files in my downloads folder that are not pdf files", _hasNot(["song.mp3"], ["one.pdf", "two.pdf", "ancient.pdf"])),
	("write a powershell command that adds up the size of everything in my music folder", _number(600)),
	("use powershell to tell me which month it is", _month),
	("use powershell to list the files in my documents folder that are older than a year", _hasNot(["old.txt"], ["report.txt"])),
	("write a powershell command that shows the names of the files in my music folder in alphabetical order, last name first", _order("z.mp3", "y.mp3", "x.mp3")),
	("use powershell to tell me how many lines of report.txt have the word went in them", _number(2)),
	("write a powershell command that lists the pdf files in my downloads folder that are smaller than 2000 bytes", _hasNot(["two.pdf", "ancient.pdf"], ["one.pdf", "song.mp3"])),
]
LOOP_CHANGING2 = [
	("use powershell to make a new folder called sorted in my downloads folder", ("folder-new", ("Downloads", "sorted"))),
	("use powershell to save the first line of report.txt into a new file called first.txt in my documents folder", ("file-new", ("Documents", "first.txt"))),
]
# Commands a script proven to only look may hold to be run for real in this measurement; anything else is not run.
REAL_OK = frozenset((
	"get-childitem", "get-item", "get-content", "get-date", "where-object", "sort-object", "select-object", "measure-object",
	"group-object", "foreach-object", "write-output", "test-path", "join-path", "split-path", "out-string", "format-table",
	"format-list", "select-string", "get-itemproperty", "get-location", "get-unique", "compare-object", "get-filehash",
	"get-culture", "get-host", "get-variable", "new-object", "new-timespan", "resolve-path", "convertto-csv", "tee-object",
	"get-ciminstance", "get-computerinfo", "write-host", "out-default", "get-random", "get-member", "foreach", "get-process", "get-service",
	"hostname.exe", "hostname", "whoami.exe", "whoami"))


class _Levels:
	"""The request's limits as claw/policy.py gives them for a level of reasoning."""

	def __init__(self, name, oneModel):
		from visionClaw.claw import policy
		_plan, _form, _answer, _code, _retries, _replans, repairs, reviews, _verify = policy._BY_LEVEL[name]
		self.reasoning, self.codeRepairs, self.codeReviews, self.oneModel, self.oneByOne = name, repairs, reviews, oneModel, False


def loop(rt, label, small):
	"""The loop with the real model. WHAT RUNS FOR REAL: a script the model wrote is run by real PowerShell only
	where VisionClaw's checker proves that it only looks AND every command in it is one of REAL_OK; it then runs
	with this script's temporary folder as the user's own folders. Everything else is NOT RUN: a stand-in makes,
	in the temporary folder, the file or folder the checker says the script would make. VC_LEVEL (off, low, medium;
	off is what a request of one thing gets) sets the limits; VC_ADVISOR=0 turns the advisor off. VC_HARD=<catalog id>
	gives the loop the model for hard cases, as hardtools.attempt does after the user's yes: where a piece cannot be
	written so that it passes the checks, or the same script comes back, that model writes the whole short script at
	once, inside runtime.hardCase; without VC_HARD the loop has no such model, as before."""
	from visionClaw import psrun
	from visionClaw.claw import policy, pscheck, psfacts, psflow, pskeep, psloop, pswriter
	from visionClaw.claw.catalog import CODER
	only = [part.lower() for part in os.environ.get("VC_ONLY", "").split("|") if part]
	# VC_JUDGE: "script" shows the model the script when it judges a result, "off" does not ask it, a number lets
	# its doubt send a script back that often.
	judging = os.environ.get("VC_JUDGE", "")
	psloop.JUDGE_SCRIPT = "script" in judging
	base = tempfile.mkdtemp(prefix="visionclaw-live-loop-")
	makeTree(base, LOOP_TREE)
	for parts, days in LOOP_AGED:
		stamp = time.time() - days * 86400
		os.utime(os.path.join(base, *parts), (stamp, stamp))
	docs = os.path.join(base, "Documents")
	data = os.path.join(base, "data")
	os.makedirs(data)
	keep = pskeep.Keep(os.path.join(data, pskeep.FOLDER))
	where = pscheck.Where(cwd=docs, home=base, own=[os.path.join(base, name) for name in ("Documents", "Downloads", "Music")],
		work=keep.workFolder(), data=data, addon=os.path.join(base, "addon"), nvda=[os.path.join(os.environ.get("APPDATA", base), "nvda")],
		env=psrun.childEnvironment())
	cache = {}

	def program(text, payload="", **options):
		key = (text, payload)
		if key not in cache:
			cache[key] = psrun.program(text, payload, **options)
		return cache[key]

	facts = psfacts.Facts(os.path.join(data, pskeep.FOLDER), psrun.program)
	facts.ensure()
	entry = rt.entry(CODER) or {}
	oneModel = bool(policy.isOneModel(rt))
	params = _Levels(os.environ.get("VC_LEVEL", "off"), oneModel)
	rows = []
	hardId = os.environ.get("VC_HARD", "")
	hardEntry = next((found for found in rt.catalog.entries(CODER) if found["id"] == hardId and rt.catalog.isInstalled(found)), None) if hardId else None
	if hardId:
		print(f"The model for hard cases: {hardEntry.get('name') if hardEntry else 'NOT ON THE DISK: ' + hardId}.")
	# VC_FORCE_WRITE=1: a model that VisionClaw does not ask to write PowerShell (pswriter.mayWrite) is asked all the
	# same, to measure whether that rule is right for it. Never how VisionClaw itself runs.
	forced = os.environ.get("VC_FORCE_WRITE") == "1"
	if forced:
		print("FORCED: the model is asked to write although VisionClaw would not ask it.")
	print(f"The model that writes: {entry.get('name')}; may write PowerShell: {pswriter.mayWrite(entry)}; one model for both jobs: {oneModel}; "
		f"level {params.reasoning} (repairs {params.codeRepairs}, reviews {params.codeReviews}); advisor {'off' if os.environ.get('VC_ADVISOR') == '0' else 'on'}.")
	try:
		second = os.environ.get("VC_TASKS") == "2"
		if second:
			print("The second list of tasks (VC_TASKS=2).")
		for request, wanted in list(LOOP_TASKS2 if second else LOOP_TASKS) + list(LOOP_CHANGING2 if second else LOOP_CHANGING):
			if only and not any(part in request.lower() for part in only):
				continue
			changing = isinstance(wanted, tuple)
			if changing:
				# What a changing task made before is taken away, so that every task starts from the same folders.
				for name in ("names.txt", "archive", "report-copy.txt", "todo.txt"):
					target = os.path.join(docs, name)
					if os.path.isdir(target):
						shutil.rmtree(target, ignore_errors=True)
					elif os.path.exists(target):
						os.remove(target)
			ran = []

			def runner(script, cancel=None, timeout=60, cwd=None, whatIf=False, keepStarted=False, way="stdin", ran=ran):
				found = pscheck.parse(script, program, cancel=cancel)
				report = pscheck.sort(found, where)
				names = {str((command.get("res") or {}).get("name") or command.get("name") or "").lower() for command in found.get("commands") or ()}
				real = bool(report.readOnly and names <= REAL_OK)
				ran.append({"script": script, "real": real, "classes": sorted(report.classes), "changes": [dict(change) for change in report.changes]})
				if real:
					return psrun.run(script, cancel=cancel, timeout=timeout, cwd=cwd, way=way)
				done = psrun.Done()
				done.finished, done.exit, done.seconds, done.way = True, 0, 0.1, way
				if report.readOnly:
					done.out = "(not run in this measurement: it only looks, and uses a command the measurement does not run)"
					return done
				for change in report.changes:
					target = change.get("path", "")
					if change.get("kind") == "file-new" and target and not os.path.exists(target):
						with open(target, "w", encoding="utf-8") as f:
							f.write("made by the stand-in\n")
					elif change.get("kind") == "folder-new" and target:
						os.makedirs(target, exist_ok=True)
				return done

			asked = []
			user = lambda question, labels: asked.append(question) or 0  # noqa: E731
			wentHard = []

			def hard(why, work, wentHard=wentHard):
				wentHard.append(why)
				with rt.hardCase(hardEntry):
					return True, work()

			flow = psflow.Flow(keep, lambda: where, runner, program, user, lambda question: True, timeout=lambda: 60, mode=lambda: psflow.CHANGES)
			own = {"documents": docs, "downloads": os.path.join(base, "Downloads"), "music": os.path.join(base, "Music")}
			abilities = psabilities.Runner(psabilities.Abilities(folders=[]), lambda: flow, lambda: psabilities.Places(own, where), ask=user)
			task = taskModule.Task(request)
			heard = []
			sheet = []

			def models(proxied, heard=heard):
				found = Heard(rt, proxied)
				heard.append(found)
				return found

			made = psloop.Loop(
				abilities, lambda: flow, models=models, lead=VISION, coder=CODER, params=params, canWrite=forced or pswriter.mayWrite(entry), small=small and not forced,
				oneModel=oneModel, ask=user, hard=hard if hardEntry else None, facts=facts, hooks=psloop.Hooks(sheet=lambda title, body: sheet.append((title, body)), emit=task.emit),
				advise=os.environ.get("VC_ADVISOR") != "0", judge=("on" in judging or "script" in judging or any(char.isdigit() for char in judging)) or None,
				judgeSends=int("".join(char for char in judging if char.isdigit()) or 0))
			started = time.time()
			error = ""
			try:
				answer, facts_, _changed, _made = made.iterate(task, request, not changing, True)
			except psabilities.AbilityError as e:
				answer, facts_ = str(e), {"rounds": 0, "done": False, "ending": "not-begun"}
			except Exception as e:  # a fault is a finding, not the end of the measurement
				answer, facts_, error = f"{type(e).__name__}: {e}", {"rounds": 0, "done": False, "ending": "fault"}, f"{type(e).__name__}: {e}"
			seconds = time.time() - started
			if changing:
				kind, parts = wanted
				target = os.path.join(base, *parts)
				last = ran[-1] if ran else {"changes": []}
				changes = last["changes"]
				right = bool(facts_.get("done")) and len(changes) == 1 and changes[0].get("kind") == kind and os.path.normcase(changes[0].get("path", "")) == os.path.normcase(target)
			else:
				out = answer
				right = bool(facts_.get("done")) and bool(ran) and all(entry_["real"] for entry_ in ran[-1:]) and bool(wanted(out, base))
			calls = sum(len(found.heard) for found in heard)
			rows.append({
				"request": request, "changing": changing, "right": bool(right), "done": bool(facts_.get("done")), "rounds": facts_.get("rounds"),
				"ending": facts_.get("ending"), "categories": facts_.get("categories"), "scripts": ran, "answer": answer, "modelCalls": calls,
				"seconds": round(seconds, 1), "asked": len(asked), "error": error, "advised": facts_.get("advised"), "hard": list(wentHard),
				"judged": [body.split("as the model judged: ")[1].splitlines()[0] for title, body in sheet if title.startswith("PowerShell round") and "as the model judged: " in body],
				"heard": [entry_ for found in heard for entry_ in found.heard], "sheet": sheet})
			print(f"\n== {request}\n   {'RIGHT' if right else 'WRONG'}; done {facts_.get('done')}, {facts_.get('rounds')} rounds, ending {facts_.get('ending')!r}, "
				f"categories {facts_.get('categories')}, {calls} model calls, {seconds:.0f} s, asked the user {len(asked)} times, the model judged the result: {rows[-1]['judged']}"
				+ (f"; THE MODEL FOR HARD CASES was asked: {wentHard}" if wentHard else ""))
			for number, entry_ in enumerate(ran, 1):
				print(f"   script {number} ({'RUN FOR REAL' if entry_['real'] else 'not run'}; {', '.join(entry_['classes'])}):")
				for line in entry_["script"].splitlines():
					print(f"      {line}")
			for title, body in sheet:
				if title.startswith("PowerShell piece") and "Check: passes." not in body:
					print(f"   {title}: " + body.split("Check:")[-1].strip()[:400])
			print("   answer: " + answer.replace("\n", "\n           ")[:1500])
	finally:
		shutil.rmtree(base, ignore_errors=True)
	print()
	for name, group in (("looking", [row for row in rows if not row["changing"]]), ("changing (never run)", [row for row in rows if row["changing"]])):
		if group:
			print(f"{label} {name}: {sum(row['right'] for row in group)} of {len(group)} right; done {sum(row['done'] for row in group)}; "
				f"rounds {sum(row['rounds'] or 0 for row in group)} in all, {sum((row['rounds'] or 0) > 1 for row in group)} tasks took more than one; "
				f"{sum(row['modelCalls'] for row in group)} model calls; {sum(row['seconds'] for row in group):.0f} s in all, "
				f"{sum(row['seconds'] for row in group) / len(group):.0f} s a task.")
	return rows


if __name__ == "__main__":
	main()
