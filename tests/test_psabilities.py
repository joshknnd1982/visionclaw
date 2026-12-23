# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""VisionClaw's abilities (claw/psabilities.py, claw/abilities, claw/scope.py, claw/psfacts.py): every ability loads
and is checked; every PowerShell text is rendered with sample values, handed to PowerShell's own parser and sorted by
the checker, and must be of the class the ability says and no worse; what the words ask for; at most twelve are
offered; where an ability applies; and whole requests with a scripted model: VisionClaw's own tool with no model at
all, a form a model fills in, a model's value that is not the user's refused, a pipeline a model names, and one whose
end writes a file, which goes through the flow like every script.

PARSING RUNS FOR REAL, AND NOTHING ELSE DOES: no ability's script is run here. The flow and PowerShell's facts are
stood in for. VisionClaw's own pocket tools read files the test made in a folder of its own.

  python tests/test_psabilities.py
"""
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import types

import harness  # noqa: F401
from visionClaw import psrun
from visionClaw.claw import planner, pocket, psabilities, pscheck, psfacts, psflow, psforms, scope
from visionClaw.claw import psrules as R

BASE = tempfile.mkdtemp(prefix="visionclaw-abilities-")
OWN = {name: os.path.join(BASE, name.capitalize()) for name in ("documents", "downloads", "music", "pictures", "desktop", "videos")}
DOCS = OWN["documents"]
for folder in list(OWN.values()) + [os.path.join(DOCS, "notes"), os.path.join(DOCS, "notes", "old"), os.path.join(DOCS, "recipes"), os.path.join(BASE, "work")]:
	os.makedirs(folder)


def write(path, text):
	with open(path, "w", encoding="utf-8") as f:
		f.write(text)


write(os.path.join(DOCS, "notes", "plan.txt"), "The budget is due in March.\nNothing else here.\n")
write(os.path.join(DOCS, "notes", "old", "last-year.txt"), "Last year's Budget was smaller.\nbudget again\n")
write(os.path.join(DOCS, "notes", "list.md"), "milk\neggs\n")
write(os.path.join(DOCS, "report.txt"), "one\ntwo words\nthree\n")
write(os.path.join(DOCS, "old.txt"), "same\nonly old\n")
write(os.path.join(DOCS, "new.txt"), "same\nonly new\n")
write(os.path.join(DOCS, "package.json"), json.dumps({"name": "demo", "version": "1.2.3"}))
write(os.path.join(OWN["downloads"], "big.bin"), "x" * 5000)
write(os.path.join(OWN["downloads"], "small.txt"), "x" * 10)

WHERE = pscheck.Where(cwd=DOCS, home=BASE, own=list(OWN.values()), work=os.path.join(BASE, "work"), data=os.path.join(BASE, "data"),
	addon=os.path.join(BASE, "addon"), nvda=[os.path.join(BASE, "nvda")], env=psrun.childEnvironment())
ABILITIES = psabilities.Abilities()
EVAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval")


def check(condition, message):
	if not condition:
		raise AssertionError(message)


class Task:
	def __init__(self, request=""):
		self.request, self.cancel, self.params = request, threading.Event(), None


class Model:
	"""A scripted model: gives the answers it was handed, in order, and writes down what it was asked."""

	def __init__(self, *answers):
		self.answers, self.asked = list(answers), []

	def json(self, role, system, user, schema, maxTokens=300, **more):
		self.asked.append((system, user, schema))
		check(self.answers, f"the model was asked once more than expected: {user}")
		return self.answers.pop(0)


class Done:
	def __init__(self, out="", worked=True):
		self.out, self.worked = out, worked


class Flow:
	"""Stands in for claw/psflow.Flow: writes down the script it was handed and answers as if it had run."""

	def __init__(self, out="", changed=(), made=(), kind=psflow.RAN):
		self.out, self.changed, self.made, self.kind, self.scripts, self.lookOnly = out, changed, made, kind, [], []

	def attempt(self, task, script, asked="", lookOnly=False, model=""):
		self.scripts.append(script)
		self.lookOnly.append(lookOnly)
		if self.kind != psflow.RAN:
			return psflow.Outcome(self.kind, "You said no, so the script was not run and nothing was changed.")
		text = "The script ran and reported no error. " + ("It wrote:\n" + self.out if self.out else "It wrote nothing.")
		if self.changed:
			text += "\nWhat changed: " + " ".join(self.changed) + " To put it back, say: undo that."
		return psflow.Outcome(psflow.RAN, text, None, Done(self.out), "run-1", self.changed, self.made, {"sha256": "x"})


def runner(flow=None, model=None, small=False, facts=None, here=None):
	return psabilities.Runner(
		ABILITIES, lambda: flow, lambda: psabilities.Places(OWN, WHERE), llm=(lambda task: model) if model is not None else None,
		small=lambda: small, ask=lambda question, choices: 0, facts=facts, here=lambda: here)


def testLoaded():
	check(not ABILITIES.problems, f"abilities that are not used: {ABILITIES.problems}")
	every = ABILITIES.all()
	check(len(every) >= 60 and len(ABILITIES.stages()) >= 5, f"{len(every)} abilities, {len(ABILITIES.stages())} links")
	for ability in every:
		check(ability.scope.type in scope.TYPES, f"{ability.slug} has no type")
		check(ability.description.endswith(".") and len(ability.name) <= 70, f"{ability.slug}: its name and description")
		check(not ability.pocket or ability.looks, f"{ability.slug}: a pocket tool only reads")
		# Options of a field are separated by semicolons: a "|" inside an after: or before: list made "before: is hung"
		# part of the last "after" word, so that no "before" word ever worked (end-program, found on 2026-11-24).
		for param in ability.params.values():
			for word in tuple(param.after) + tuple(param.before):
				check(not re.search(r"[|:]", word), f"{ability.slug}: the field {param.name} has a word that holds an option: {word}")
		for text in (ability.name, ability.description, ability.about, ability.one, ability.each, ability.none, ability.lead):
			check(not re.search(r"\*\*|`|\b(?:click|look at|as you can see|red|green|blue|hover)\b", text), f"{ability.slug}: {text}")
	check(ABILITIES.get("this-program-memory").scope.lines == {"app type": ["not windows shell"]}, "a scope line is read")
	# What the user wrote takes the place of VisionClaw's own; what cannot be read is said and not used.
	yours = os.path.join(BASE, "yours")
	for slug, text in (("time-zone", "---\nname: My time zone\ndescription: Says the time zone, my way.\ntype: system\nwhen: time zone\npowershell: Get-TimeZone\n---\n"),
			("broken", "---\nname: Broken\ndescription: Has no type.\nwhen: broken\npowershell: Get-Date\n---\n"),
			("too-risky", "---\nname: Risky\ndescription: Deletes.\ntype: files\nrisk: FILES_DELETE\nwhen: risky\npowershell: Remove-Item x\n---\n"),
			("encoded", "---\nname: Encoded\ndescription: Hides.\ntype: system\nwhen: encoded\npowershell: powershell.exe -EncodedCommand abc\n---\n")):
		os.makedirs(os.path.join(yours, slug))
		write(os.path.join(yours, slug, "ABILITY.md"), text)
	both = psabilities.Abilities([(psabilities.BUILT_IN, psabilities.OURS), (yours, psabilities.YOURS)])
	check(both.get("time-zone").source == psabilities.YOURS and both.get("time-zone").name == "My time zone", "the user's copy takes the built-in one's place")
	check(set(both.problems) == {"broken", "too-risky", "encoded"}, f"what is wrong is said and not used: {both.problems}")
	print(f"  {len(every)} abilities load, {len(ABILITIES.sources())} that begin something and {len(ABILITIES.stages())} links of a pipeline; each has a type")


# Facts of this computer for fields that say `here:`; empty here, so that such a field gets a value of its kind.
HERE = {}


def sample(ability, source=None):
	"""Values of every kind for an ability's fields, with files and folders the test made."""
	values, files = {}, [os.path.join(DOCS, "old.txt"), os.path.join(DOCS, "new.txt")]
	for name, param in ability.params.items():
		kind = param.kind
		if param.here and param.here in HERE:
			# A fact of this computer that plain code gives (psabilities.computerFacts); the live test hands in real ones.
			values[name] = HERE[param.here]
		elif kind == psforms.PROGRAM:
			values[name] = os.path.join(os.environ.get("SystemRoot", "C:\Windows"), "System32", "notepad.exe")
		elif kind == psforms.FILE:
			values[name] = os.path.join(DOCS, "package.json") if ability.slug == "json-value" else files.pop(0) if files else os.path.join(DOCS, "report.txt")
		elif kind == psforms.FOLDER:
			values[name] = os.path.join(DOCS, "notes")
		elif kind == psforms.NEWFILE:
			values[name] = os.path.join(DOCS, f"made-by-{ability.slug}" + (".zip" if "zip" in ability.slug else ".txt"))
		elif kind == psforms.NEWFOLDER:
			values[name] = os.path.join(DOCS, "made-folder")
		elif kind == psforms.FILES:
			values[name] = [os.path.join(DOCS, "notes", "plan.txt"), os.path.join(DOCS, "report.txt")]
		elif kind == psforms.INT:
			values[name] = int(param.default or param.low)
		elif kind == psforms.ENUM:
			values[name] = param.default or param.choices[0]
		elif kind == psforms.SWITCH:
			values[name] = True
		elif kind == psforms.FIELD:
			values[name] = (source.shows if source is not None else ability.shows)[0]
		elif kind == psforms.REGKEY:
			values[name] = "HKCU:\\Control Panel\\Desktop"
		elif kind == psforms.PATTERN:
			values[name] = "*.txt"
		elif name == "command":
			values[name] = "Get-ChildItem"
		elif kind == psforms.NAME:
			values[name] = {"json-value": "version", "registry-value": "WallPaper", "environment-variable": "TEMP"}.get(ability.slug, "notepad")
		elif kind == psforms.CONTAINS:
			values[name] = "print"
		else:
			values[name] = "it's a \"budget\" $HOME"
	return values


def testClasses():
	if psrun.powershellPath() is None:
		print("  SKIPPED: Windows PowerShell is not on this computer, so no ability's text was handed to its parser")
		return
	services = ABILITIES.get("services-list")
	cases = []
	for ability in ABILITIES.all():
		if ability.powershell:
			links = [psabilities.Link(ability, sample(ability))]
		elif ability.stage:
			links = [psabilities.Link(services, sample(services)), psabilities.Link(ability, sample(ability, services))]
		else:
			continue
		cases.append((ability, psabilities.render(links)))
	facts = pscheck.parseMany([script for _ability, script in cases], psrun.program)
	wrong = []
	for (ability, script), fact in zip(cases, facts):
		if fact.get("failed"):
			wrong.append(f"{ability.slug}: the parser could not read it: {fact['failed']}: {script}")
			continue
		report = pscheck.sort(fact, WHERE)
		if not report.runs:
			wrong.append(f"{ability.slug}: not run: {[what for _cls, what, _why in report.refusals]} {report.parseErrors}: {script}")
		elif ability.looks and not report.readOnly:
			wrong.append(f"{ability.slug} says it only looks, and its text is {sorted(report.classes)}: {script}")
		elif not ability.looks and (report.risk != ability.risk or not report.classes <= {R.READ, R.REGISTRY_READ, ability.risk}):
			wrong.append(f"{ability.slug} says {ability.risk}, and its text is {sorted(report.classes)}: {script}")
	check(not wrong, f"{len(wrong)} of {len(cases)} abilities are not of the class they say:\n  " + "\n  ".join(wrong))
	print(f"  {len(cases)} PowerShell texts, rendered with sample values, were read by PowerShell's parser and are of the class their ability says; none was run")


def testWishes():
	W = ABILITIES.wish
	cases = {
		"find the lines that mention budget in my notes folder": ("ps_look", "search-text"),
		"how many lines are in report.txt": ("ps_look", "count-lines"),
		"is the print spooler service running": ("ps_look", "service-state"),
		"which services are running right now": ("ps_look", "services-list"),
		"zip up my recipes folder into recipes.zip": ("run_powershell", "zip-files"),
		"put the list of running services on the clipboard": ("run_powershell", "services-list"),
		"use powershell to make a folder called archive in my documents": ("run_powershell", "make-folder"),
		"run this powershell: Get-Date": ("ps_script", ""),
		"what powershell did you run just now": ("ps_history", ""),
		"forget the powershell history": ("ps_forget", ""),
		"keep that last powershell script and call it folder sizes": ("ps_keep", ""),
		"what can you do with powershell": ("ability_info", ""),
	}
	for request, (job, ability) in cases.items():
		found = W(request)
		check(found is not None and found["job"] == job and found["ability"] == ability, f"{request}: {found}")
	# What looks like one of these jobs and is another: a window of PowerShell, a question about it, something to be
	# done in a window, and words that only happen to be an ability's.
	for request in ("open powershell", "what is powershell", "close the powershell window", "type get-date into powershell",
			"turn on my nvidia gpu", "In this multipage dialog, turn on my nvidia gpu", "What does the Clock add-on do?", "What does aria-label do?",
			"how big is this button", "is there a cat anywhere in this picture", "how many pictures are on this page",
			"save the page as a file", "make a folder called archive in my documents", "how much free space is on my c drive",
			"make it mention my name", "what does it say", "sort the list by name", "", "the word"):
		check(W(request) is None, f"this is no PowerShell job: {request}: {W(request)}")
	# Every request of the older sets and every known request stays with the job it had: none is a PowerShell job.
	taken = []
	for name in sorted(os.listdir(EVAL)):
		# The sets for chains of skills (Phase 7) were written with PowerShell jobs among their links, on purpose.
		if not name.endswith(".json") or name.startswith(("results", "requests-ps", "requests-chain", "requests-use", "requests-cmd", "requests-intent", "requests-mean", "requests-tools", "words")):
			continue
		data = json.load(open(os.path.join(EVAL, name), encoding="utf-8"))
		requests = [text for texts in data["jobs"].values() for text in texts] if "jobs" in data else [item["request"] for item in data.get("requests", [])]
		# The sets for native helpers (Phase 8b) hold, among the requests that must reach no helper, a few that are
		# PowerShell or tools jobs on purpose ("remove grep"): there a PowerShell job is right where the set says so.
		wanted = {item["request"]: {job for part in item.get("expect", []) for job in part} for item in data.get("requests", [])} if name.startswith("requests-native") else {}
		taken += [f"{name}: {request}" for request in requests
			if planner.hint(request) in psabilities.JOBS and planner.hint(request) not in wanted.get(request, ())]
	check(not taken, "requests of the older sets that a PowerShell job takes:\n  " + "\n  ".join(taken))
	# The set that was written for these jobs, by plain code alone: the job, and the ability.
	right = total = 0
	for item in json.load(open(os.path.join(EVAL, "requests-ps.json"), encoding="utf-8"))["requests"]:
		total += 1
		got = planner.hint(item["request"])
		found = W(item["request"])
		named = found["ability"] if found else None
		right += got in item["expect"][0] and (got not in ("ps_look", "run_powershell") or not item["ability"] or named == item["ability"])
	check(right >= 63, f"the PowerShell set by plain code: {right} of {total}, before 63")
	check(planner.hint("I'm stuck, I want to list the printers in this printer utility") == "work_through", "someone who is stuck is led")
	check(planner.hint("how do I list services with powershell") == "command_help", "a how-question is answered and nothing is run")
	print(f"  what the words ask for: twelve jobs read, nineteen that are something else left alone, no request of the older sets taken, {right} of {total} of the new set")


def testOffered():
	many = ("use powershell to list files folders services printers updates memory checksum lines words zip clipboard graphics bios battery "
		"processor network adapters scheduled tasks event log time zone registry modules startup programs path variable in my documents folder report.txt")
	offered = ABILITIES.offered(many, None, True)
	check(len(offered) == psabilities.MAX_OFFERED, f"at most {psabilities.MAX_OFFERED} are offered: {len(offered)}")
	check(not any(ability.isStage for ability, _hit, _rank in offered), "a link is not offered as a beginning")
	check(ABILITIES.clear(ABILITIES.offered("how many lines are in report.txt")).slug == "count-lines", "one that is clearly it")
	# 2026-11-24: the pocket tools columns and sort_unique, each an ability of its own.
	check(ABILITIES.clear(ABILITIES.offered("how often each line comes in names.txt")).slug == "line-counts", "lines with their counts")
	check(ABILITIES.clear(ABILITIES.offered("read the column called City of table.csv")).slug == "csv-column", "a column of a table")
	# 2026-11-24: how each ability went on this computer (powershelltools' count) moves one that went badly behind one that
	# fits the words just as well; with no counts, or too few, the order is exactly as before.
	twins = tempfile.mkdtemp(prefix="vc-abilities-went-")
	try:
		for slug in ("aa-count-words", "bb-count-words", "cc-count-words-and-lines"):
			os.makedirs(os.path.join(twins, slug))
			when = "count the words, words in" + (", words and lines" if slug.startswith("cc") else "")
			with open(os.path.join(twins, slug, "ABILITY.md"), "w", encoding="utf-8") as f:
				f.write(f"---\nname: {slug}\ndescription: Counts the words of a file.\ntype: text\nwhen: {when}\nwants: file\n"
					"params:\n- file | file | the name of the file, with its ending\npocket: count_text\nnone: {file:name} is empty.\n---\n")
		ties = psabilities.Abilities([(twins, psabilities.YOURS)])
		request = "count the words in notes.txt"
		before = [ability.slug for ability, _h, _r in ties.offered(request)]
		check(before[:2] == ["aa-count-words", "bb-count-words"], before)
		poor = {"aa-count-words": (0, 6), "cc-count-words-and-lines": (0, 9)}
		ties.went = types.SimpleNamespace(counts=lambda: poor)
		check([ability.slug for ability, _h, _r in ties.offered(request)][:2] == ["bb-count-words", "aa-count-words"],
			"one that went badly here goes behind one the words fit as well")
		poor["aa-count-words"] = (0, 2)
		check([ability.slug for ability, _h, _r in ties.offered(request)] == before, "too few counts change nothing")
		ties.went = None
		check([ability.slug for ability, _h, _r in ties.offered(request)] == before, "no counts, the order as before")
	finally:
		shutil.rmtree(twins, ignore_errors=True)
	check(psabilities.wentPoorly((1, 6)) and not psabilities.wentPoorly((3, 3)) and not psabilities.wentPoorly((0, 4)), "Laplace's rule, at least 5")
	column = ABILITIES.get("csv-column").params["column"]
	for said, name in (("read the column called City of table.csv", "City"), ("read the City column of table.csv", "City"),
			("what are the values in the column Price in prices.csv", "Price"), ("read me the Name column in people.csv", "Name")):
		check(psforms.fromWords(column, said) == name, (said, psforms.fromWords(column, said)))
	check(ABILITIES.clear(ABILITIES.offered("use powershell to tell me about my files in documents", None, True)) is None, "words that name none clearly leave the choice open")
	# Where it applies: the program in front, read from where the user is.
	memory = "how much memory is this program using"
	check([a.slug for a, _h, _r in ABILITIES.offered(memory, scope.where("notepad"))][:1] == ["this-program-memory"], "in a program")
	check(not ABILITIES.offered(memory, scope.where("explorer", {"shell": True})), "not on the desktop, where no program is in front")
	check(ABILITIES.offered(memory, None), "where nothing is known, nothing is hidden")
	fits = scope.fits
	narrow = scope.parse({"type": "query", "app type": "browser, text editor", "role": "EDITABLETEXT", "window": "dialog, #32770"})
	check(fits(narrow, {"appType": "browser"}) == (True, 1), "one line that fits")
	check(fits(narrow, {"appType": "browser", "controlRole": "editabletext", "windowClass": "#32770"}) == (True, 7), "the narrower, the more it says")
	check(fits(narrow, {"appType": "game"}) == (False, 0), "a line that contradicts a known fact")
	check(fits(narrow, {"app": "notepad"}) == (True, 0), "a fact that is not known hides nothing")
	check(fits(scope.parse({"type": "query", "class": "Chrome_*"}), {"controlClass": "Chrome_WidgetWin_1"}) == (True, 4), "a star in a class")
	for bad in ({"type": "sideways"}, {"type": "query", "app type": "toaster"}):
		try:
			scope.parse(bad)
			raise AssertionError(f"this scope should be refused: {bad}")
		except scope.ScopeError:
			pass
	index = ABILITIES.indexText()
	check("## By type of job" in index and "### system" in index and "## By app type" in index and "not windows shell" in index, "the file of abilities by where they apply")
	info = ABILITIES.infoText(scope.where("notepad"))
	check("only look" in info and "asked about before it runs" in info and "run this PowerShell" in info, info)
	print("  at most twelve abilities are offered; an ability made for a program is left out on the desktop and kept where nothing is known")


def testPocket():
	# L0: VisionClaw's own tool, no model, no PowerShell, no question.
	flow = Flow()
	text, data, changed, made = runner(flow).run(Task(), "find the lines that mention budget in my notes folder")
	check(data["how"] == "pocket" and data["modelCalls"] == 0 and not flow.scripts, "its own tool did it, and nothing else was started")
	check(text.startswith("Found 3 lines:") and "plan.txt, line 1: The budget is due in March." in text and "last-year.txt, line 2: budget again" in text, text)
	text, data, _c, _m = runner(flow).run(Task(), "how many lines are in report.txt")
	check(text == f"report.txt has 3 lines, 4 words and {len(open(os.path.join(DOCS, 'report.txt'), newline='').read())} characters.", text)
	text, _d, _c, _m = runner(flow).run(Task(), "are old.txt and new.txt the same or what's different between them")
	check("only in the first file: only old" in text and "only in the second file: only new" in text, text)
	text, _d, _c, _m = runner(flow).run(Task(), "what are the ten biggest files in downloads")
	check(text.splitlines()[1].startswith("big.bin, 4.9 kilobytes, in ") and "small.txt, 10 bytes" in text, text)
	text, _d, _c, _m = runner(flow).run(Task(), "does list.md say anything about cheese")
	check(text == "list.md has no line with cheese.", text)
	# More than was asked for is said, and nothing is cut.
	write(os.path.join(DOCS, "long.txt"), "".join(f"row {number} with a mark\n" for number in range(80)))
	text, _d, _c, _m = runner(flow).run(Task(), "find the lines in long.txt that mention mark")
	check(text.startswith("Found 50 lines; there are more than these 50:") and len(text.splitlines()) == 51, text[:120])
	# A file or folder that is not there, or two of one name, is said; nothing is guessed.
	for request, part in (("how many lines are in nowhere.txt", "No file called nowhere.txt was found"),
			("how big is my holiday folder", "No folder called holiday was found")):
		try:
			runner(flow).run(Task(), request)
			raise AssertionError(f"this should not have been done: {request}")
		except psabilities.AbilityError as e:
			check(part in str(e) and "Nothing was run" in str(e), str(e))
	check(not flow.scripts, "no script was made for any of it")
	print("  VisionClaw's own tools answer without a model, without PowerShell and without a question; what is not there is said")


def testForms():
	# L1: plain code reads what it can; a model fills in what is left, in one small form, and its words must be the user's.
	model = Model({"key": "version"})
	text, data, _c, _m = runner(Flow(), model).run(Task(), "what does the version key say in package.json")
	check(text.endswith("1.2.3") and data["modelCalls"] == 1, f"{text} {data}")
	system, user, schema = model.asked[0]
	check(list(schema["properties"]) == ["key"] and "package.json" in user and "Select-" not in system + user and "Get-" not in system + user,
		"the model is shown a small form and no PowerShell")
	model = Model({"key": "license"}, {"key": "license"})
	try:
		runner(Flow(), model).run(Task(), "what does the version key say in package.json")
		raise AssertionError("a value that is not in the user's words must not be used")
	except psabilities.AbilityError as e:
		check("VisionClaw needs to know" in str(e), str(e))
	check("is not in what the user asked" in model.asked[1][1] and "license" not in model.asked[1][1], "told so without the wrong value")
	# A very small model: one field at a time, and never "none" among its choices.
	model = Model({"ability": "file-facts"})
	psabilities.Planner(ABILITIES, psabilities.Places(OWN, WHERE), model, small=True).chain("use powershell on report.txt in my documents", None, True)
	check(psabilities.NONE not in model.asked[0][2]["properties"]["ability"]["enum"], "a very small model is not given none")
	# With the word PowerShell, PowerShell does it: the script is rendered by plain code and handed to the flow.
	flow = Flow(out='"Lines","Words","Characters"\r\n"3","4","16"\r\n')
	text, data, _c, _m = runner(flow).run(Task(), "use powershell to count the lines in report.txt", lookOnly=True)
	check(flow.scripts == [f"Get-Content -LiteralPath '{os.path.join(DOCS, 'report.txt')}' | Measure-Object -Line -Word -Character | "
		"Select-Object -Property Lines, Words, Characters | ConvertTo-Csv -NoTypeInformation"], flow.scripts)
	check(flow.lookOnly == [True] and text == "report.txt has 3 lines, 4 words and 16 characters." and data["how"] == "powershell", text)
	# A no from the user is an answer, and nothing else is said.
	text, data, _c, _m = runner(Flow(kind=psflow.DECLINED)).run(Task(), "which services are running right now", lookOnly=True)
	check(text.startswith("You said no") and data["kind"] == psflow.DECLINED, text)
	# What changes something is not done by the job that only looks.
	flow = Flow()
	text, _d, _c, _m = runner(flow).run(Task(), "zip up my recipes folder into recipes.zip", lookOnly=True)
	check("changes something" in text and not flow.scripts, text)
	flow = Flow(changed=[f"It made the file {os.path.join(DOCS, 'recipes.zip')}."], made=[os.path.join(DOCS, "recipes.zip")])
	text, _d, changed, made = runner(flow).run(Task(), "zip up my recipes folder into recipes.zip")
	check(flow.scripts == [f"Compress-Archive -LiteralPath '{os.path.join(DOCS, 'recipes')}' -DestinationPath '{os.path.join(DOCS, 'recipes.zip')}'"], flow.scripts)
	check("What changed: It made the file" in text and "undo that" in text and made and changed, text)
	# Nothing is ever written over: a name that is there is refused before any script is made.
	write(os.path.join(DOCS, "taken.zip"), "x")
	try:
		runner(Flow()).run(Task(), "zip up my recipes folder into taken.zip")
		raise AssertionError("a file that is there must not be written over")
	except psabilities.AbilityError as e:
		check("is there already" in str(e), str(e))
	print("  a model fills in one small form and sees no PowerShell; its words must be the user's; with the word PowerShell the flow gets the script")


def testPipelines():
	# L2 by plain code: the words send what was found on.
	flow = Flow(changed=["It made the file x."], made=["x"])
	text, data, _c, _m = runner(flow).run(Task(), "list the biggest files in downloads and save the list as a file called big.csv in documents")
	check(data["links"] == ["largest-files", "save-as-file"], data)
	check(flow.scripts == [f"Get-ChildItem -LiteralPath '{OWN['downloads']}' -Recurse -File | Sort-Object -Property Length -Descending | Select-Object -First 10 | "
		f"Select-Object -Property FullName, Length | ConvertTo-Csv -NoTypeInformation | Out-File -LiteralPath '{os.path.join(DOCS, 'big.csv')}' -Encoding utf8 -Width 32000 -NoClobber"], flow.scripts)
	check("written there as a table of text" in text and "What changed" in text, text)
	flow = Flow()
	text, data, _c, _m = runner(flow).run(Task(), "put the list of running services on the clipboard")
	check(flow.scripts[0].endswith("| Select-Object -Property Name, DisplayName, Status | ConvertTo-Csv -NoTypeInformation | Set-Clipboard"), flow.scripts)
	# L2: a model chooses the one ability that begins; what follows it is read from the user's words by plain code,
	# never named by the model (measured on 2026-11-20: the real model added links nobody had asked for).
	model = Model({"ability": "largest-files"}, {"text": "big"})
	text, data, _c, _m = runner(Flow(), model).run(Task(), "use my own tools on the files in downloads, only the ones whose name has big, and count them")
	check(data["links"] == ["largest-files", "only-matching", "count-them"] and data["how"] == "pocket", data)
	check(text == "That makes 1.", text)
	properties = model.asked[0][2]["properties"]
	check(list(properties) == ["ability"] and psabilities.NONE in properties["ability"]["enum"], "the model names one ability, or none")
	# A model that is not one of the very smallest may say that none fits; a very small one is never given that.
	model = Model({"ability": psabilities.NONE})
	try:
		psabilities.Planner(ABILITIES, psabilities.Places(OWN, WHERE), model).chain("use powershell on the files in my downloads folder", None, True)
		raise AssertionError("none must end it")
	except psabilities.NoAbility as e:
		check("None of VisionClaw's abilities" in str(e), str(e))
	model = Model({"ability": "list-folder"})
	psabilities.Planner(ABILITIES, psabilities.Places(OWN, WHERE), model, small=True).chain("use powershell on the files in my downloads folder", None, True)
	check(psabilities.NONE not in model.asked[0][2]["properties"]["ability"]["enum"], "a very small model is never given none")
	# Where the user asked to have a script written (sure=False) and the model that chooses is a very small one, which
	# cannot say that none fits, no ability is taken and no model is asked: the script is written. Found inside NVDA on
	# 2026-11-24 with Qwen3.5 2B: "write a powershell command that lists the files in my downloads folder that are older
	# than a year" was forced onto the text search, which looked for the words "older than a year" in the files.
	model = Model({"ability": "search-text"})
	try:
		psabilities.Planner(ABILITIES, psabilities.Places(OWN, WHERE), model, small=True).chain(
			"write a powershell command that lists the files in my downloads folder that are older than a year", None, True, sure=False)
		raise AssertionError("a very small model's forced choice must not stand for a script the user asked to have written")
	except psabilities.NoAbility as e:
		check(model.asked == [] and "Nothing was run" in str(e), f"{model.asked} {e}")
	# Asked to have it written, a model that is not one of the very smallest is still asked, and may name one.
	model = Model({"ability": "list-folder"})
	links = psabilities.Planner(ABILITIES, psabilities.Places(OWN, WHERE), model).chain(
		"write a powershell command that lists my downloads folder", None, True, sure=False)
	check([link.slug for link in links] == ["list-folder"] and len(model.asked) == 1, f"{links} {model.asked}")
	# A link the model names first is no beginning: the one the words point to most is taken, and that is said.
	model = Model({"ability": "count-them"})
	links = psabilities.Planner(ABILITIES, psabilities.Places(OWN, WHERE), model).chain("use powershell on the files in my downloads folder", None, True)
	check(not links[0].isStage, "a pipeline begins with something that finds")
	# Sorted by a column the words name, by VisionClaw's own tool.
	text, data, _c, _m = runner(Flow()).run(Task(), "break down my downloads folder by file type, sorted by name")
	check(data["links"] == ["files-by-type", "sort-them"] and text.splitlines()[1:] == [".bin: 1", ".txt: 1"], f"{data} {text}")
	print("  what was found goes on to a file, the clipboard, an order or a count; the model names the beginning, plain code the rest")


class Program:
	"""Stands in for psrun.program: answers the two fixed programs of psfacts as PowerShell would."""

	def __init__(self):
		self.calls = []

	def __call__(self, text, payload="", **options):
		self.calls.append((text, payload))
		done = Done()
		done.ended, done.err, done.problem = "", "", ""
		if text == psfacts.GATHER_PROGRAM:
			done.out = json.dumps({"version": "5.1.26100.1", "edition": "Desktop", "policy": [{"scope": "LocalMachine", "policy": "Restricted"}],
				"commands": [{"n": "Get-Service", "t": "Cmdlet", "m": "Microsoft.PowerShell.Management"}, {"n": "Stop-Service", "t": "Cmdlet", "m": "M"},
					{"n": "Get-ChildItem", "t": "Cmdlet", "m": "M"}], "aliases": [{"n": "ls", "d": "Get-ChildItem"}], "programs": ["findstr.exe", "git.exe"]})
		else:
			found = payload == "Get-ChildItem"
			done.out = json.dumps({"found": found, "name": "Get-ChildItem", "type": "Cmdlet", "module": "M", "synopsis": "Gets the items in a place.",
				"parameters": ["Path", "LiteralPath", "Recurse", "Verbose"]} if found else {"found": False})
		return done


def testFacts():
	program = Program()
	facts = psfacts.Facts(os.path.join(BASE, "data", "powershell"), program)
	run = runner(Flow(), facts=facts)
	text, data, _c, _m = run.run(Task(), "which version of powershell do i have")
	check(text.startswith("This computer has Windows PowerShell 5.1.26100.1") and data["how"] == "facts", text)
	text, _d, _c, _m = run.run(Task(), "is grep on this computer")
	check(text.startswith("grep is not on this computer"), text)
	text, _d, _c, _m = run.run(Task(), "is git on this computer")
	check(text == "git.exe is on this computer, as a program Windows finds by its name.", text)
	check(len(program.calls) == 1, "the facts are asked for once and kept")
	text, _d, _c, _m = run.run(Task(), "what does the powershell command Get-ChildItem do")
	check("Gets the items in a place." in text and "Its parameters: Path, LiteralPath, Recurse." in text and program.calls[-1][1] == "Get-ChildItem", text)
	text, _d, _c, _m = run.run(Task(), "which powershell commands are there for services")
	check(text.splitlines() == ["2 PowerShell commands on this computer have services in their names:", "Get-Service", "Stop-Service"], text)
	text, _d, _c, _m = run.run(Task(), "what's my powershell execution policy")
	check("LocalMachine: Restricted" in text and "never changes it" in text, text)
	kept = psfacts.Facts(os.path.join(BASE, "data", "powershell"), program)
	check(kept.has("ls") and kept.names() == ["Get-Service", "Stop-Service", "Get-ChildItem"] and kept.nearest("Get-Servic")[:1] == ["Get-Service"], "kept in a file, read again")
	check(kept.passages("what does Get-Service do")[0][0] == "From PowerShell on this computer: Get-Service" and not kept.passages("how do I read the title"), "passages only for a command that is named")
	for text in (psfacts.GATHER_PROGRAM, psfacts.HELP_PROGRAM):
		check(text.isascii() and not any(word in text.lower() for word in ("set-", "remove-", "new-item", "-online", "invoke-", "start-", "out-file", "encodedcommand", "-executionpolicy bypass", "add-type")),
			"VisionClaw's own programs for the facts only read")
	print("  questions about PowerShell itself are answered by plain code from facts asked once and kept")


def testSkillsMay():
	# The owner, 2026-11-20: "all skills and skill combos can take advantage and use powershell if and when needed."
	check(planner.fitted("ps_look", "tidy my downloads", "other", also=("ps_look",)) == "ps_look", "a job a fitting skill names stands")
	check(planner.fitted("ps_look", "tidy my downloads", "other") == "other", "without a skill the words must ask for it")
	check("ps_look" in planner.RECIPES and "run_powershell" in planner.RECIPES, "a skill may name these among its jobs")
	print("  a skill that fits may lead to a PowerShell job; without one, only the user's own words do")


def main():
	print("VisionClaw's abilities")
	try:
		testLoaded()
		testClasses()
		testWishes()
		testOffered()
		testPocket()
		testForms()
		testPipelines()
		testFacts()
		testSkillsMay()
	finally:
		shutil.rmtree(BASE, ignore_errors=True)
	print("OK")


if __name__ == "__main__":
	sys.exit(main())
