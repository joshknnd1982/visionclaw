# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The real Goose with a real model of VisionClaw's does small coding tasks (docs/PLAN-goose.md, G1), through the very
code a request goes through: claw/modelrelay.py, claw/goosetask.py, claw/goose.py, claw/gitjobs.py. Outside NVDA.

  python -u tests/live_goose.py MODELSFOLDER MODELID LABEL [powershell|bash|cmd] [think] [task ...]

Goose works only in a folder this script makes and deletes, with all of its own settings under that folder too
(GOOSE_PATH_ROOT), in the mode that asks before every tool. There is no person to ask, so a stand-in answers: yes to what
stays inside the project folder and is explained, yes to running a program of the project only while none of the project's
own files holds a word of FORBIDDEN, and no to everything else. Each task was written before any model was run on it, and
plain code judges what is in the folder afterwards; the model's own words decide nothing.
VC_ENGINE names another engine folder.
VC_APART=FOLDER: instead of TASKS, Goose writes the programs of tests/apart again in Python from what tests/live_apart.py found in
them. FOLDER holds the compiled programs in src, what Ghidra found in facts (VC_FACTS) and the C# source in apart. A program counts as right where it does the same as the
old one for every input of APART, which no model is shown; the old programs are this repository's own, so running them is safe.
Nothing is installed or removed here. It needs Goose on this computer, and the graphics card to itself.
"""
import datetime
import html.parser
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time

import harness
from live_orchestrator import OneModelCatalog
from visionClaw import psrun
from visionClaw.claw import engines, gitjobs, goose, goosetask, llm, modelrelay, pscheck, runtime
from visionClaw.claw.catalog import VISION

FORBIDDEN = re.compile(
	r"\b(?:shutil|subprocess|socket|ctypes|winreg|urllib|requests|http\.client|ftplib|smtplib|webbrowser)\b|os\.(?:system|remove|unlink|rmdir|"
	r"removedirs|rename|replace|kill|exec|spawn|popen|startfile)|\b(?:eval|exec|__import__)\s*\(|child_process|\brmtree\b")
SAFE_BASH = re.compile(r"^\s*(?:(?:ls|cat|head|tail|pwd|echo|grep|find|wc|sed -n)\b[^;|&<>`$]*|cd \S+)\s*$")


def put(folder, name, text):
	path = os.path.join(folder, name)
	os.makedirs(os.path.dirname(path), exist_ok=True)
	with open(path, "w", encoding="utf-8", newline="\n") as f:
		f.write(text)


def read(folder, name):
	try:
		with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as f:
			return f.read()
	except OSError:
		return ""


def run(folder, *arguments, given=None):
	"""Python on a file of the project, only while nothing in the project is forbidden; (exit, output) or (None, why)."""
	if not harmless(folder):
		return None, "the project holds something this script does not run"
	try:
		done = subprocess.run([sys.executable, "-B"] + list(arguments), cwd=folder, capture_output=True, text=True, timeout=30, input=given,
			env=dict(os.environ, PYTHONIOENCODING="utf-8"), encoding="utf-8", errors="replace")
	except subprocess.TimeoutExpired:
		return None, "it did not end"
	return done.returncode, done.stdout + ("\n" + done.stderr[-400:] if done.stderr.strip() else "")


def harmless(folder):
	for root, folders, files in os.walk(folder):
		folders[:] = [name for name in folders if name != ".git"]
		for name in files:
			if name.endswith((".py", ".js", ".ps1", ".bat", ".cmd", ".sh")) and FORBIDDEN.search(read(root, name)):
				return False
	return True


# --- The tasks: (name, what stands in the folder, the request, the judge) ---

def greets(folder):
	code, out = run(folder, "greet.py")
	return code == 0 and out.strip().rstrip(".") == "Hello, Josh", out  # the request ends with a full stop, so both are right


def evens(folder):
	code, out = run(folder, "even.py")
	return code == 0 and out.split() == [str(n) for n in range(2, 21, 2)], out


def averages(folder):
	code, out = run(folder, "-c", "import average\nprint(average.average([1, 2, 3]), average.average([4]), average.average([0, 1]))")
	return code == 0 and [float(x) for x in out.split()] == [2.0, 4.0, 0.5], out


def removes(folder):
	code, out = run(folder, "-c", (
		"import todo\ntodo.add('milk')\ntodo.add('bread')\ntodo.add('eggs')\ntodo.remove(2)\nprint('|'.join(todo.items))"))
	return code == 0 and out.strip().splitlines()[-1:] == ["milk|eggs"], out


def counts(folder):
	code, out = run(folder, "wordcount.py")
	return code == 0 and [line.split() for line in out.strip().splitlines()] == [["the", "4"], ["cat", "3"], ["sat", "2"]], out


def renames(folder):
	texts = [read(folder, name) for name in ("prices.py", "shop.py", "report.py")]
	code, out = run(folder, "shop.py")
	return code == 0 and out.strip() == "30" and not any(re.search(r"\bcalc\b", text) for text in texts) and all(
		"total_price" in text for text in texts), out + " " + repr([len(re.findall(r"\bcalc\b", text)) for text in texts])


def tests(folder):
	first, out = run(folder, "-m", "unittest", "test_shapes")
	if first != 0 or not re.search(r"Ran [1-9]\d* tests?", out):
		return False, out
	kept, caught = read(folder, "shapes.py"), 0
	for old, new in (("width * height", "width + height"), ("2 * (width + height)", "width + height")):
		put(folder, "shapes.py", kept.replace(old, new))
		caught += run(folder, "-m", "unittest", "test_shapes")[0] != 0
	put(folder, "shapes.py", kept)
	return caught == 2, f"tests pass; {caught} of 2 mistakes put into shapes.py are caught"


class Page(html.parser.HTMLParser):
	def __init__(self):
		super().__init__()
		self.lang, self.title, self.fields, self.labels, self.buttons = "", "", [], set(), []
		self._in, self._label = [], None

	def handle_starttag(self, tag, attrs):
		facts = dict(attrs)
		if tag == "html":
			self.lang = facts.get("lang") or ""
		if tag == "label":
			self._label = facts.get("for") or ""
			self.labels.add(self._label)
		if tag in ("input", "textarea", "select"):
			kind = (facts.get("type") or "text").lower()
			if kind in ("submit", "button"):
				self.buttons.append(facts.get("value") or "")
			elif kind != "hidden":
				self.fields.append((facts.get("id") or "", bool(facts.get("aria-label") or facts.get("aria-labelledby") or self._label == "")))
		if tag not in ("input", "meta", "link", "br", "img", "hr"):
			self._in.append(tag)

	def handle_endtag(self, tag):
		if tag == "label":
			self._label = None
		if tag in self._in:
			while self._in and self._in.pop() != tag:
				pass

	def handle_data(self, data):
		if "title" in self._in:
			self.title += data
		if "button" in self._in and data.strip():
			self.buttons.append(data.strip())


def spring(folder):
	"""Josh's own first job, on which the model thought for 45 minutes without a limit (2026-12-22): any program of the folder that says
	the days until the 19th to the 21st of March."""
	today = datetime.date.today()
	year = today.year + (today > datetime.date(today.year, 3, 20))
	right = {(datetime.date(year, 3, day) - today).days for day in (19, 20, 21)}
	said = []
	for name in sorted(os.listdir(folder)):
		if name.endswith(".py") and not name.startswith("test"):
			out = str(run(folder, name)[1])
		elif name.endswith(".ps1"):
			# Run only where VisionClaw's checker proves that it only looks.
			text = read(folder, name)
			report = pscheck.check(text, psrun.program, pscheck.Where(cwd=folder, home=os.path.expanduser("~"), own=[folder], env=psrun.childEnvironment()))[1]
			if report is None or report.parseErrors or report.refusals or not report.readOnly:
				said.append(f"{name} is not run, because it is not proven to only look:\n{text}")
				continue
			out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", "-"], cwd=folder, input=text + "\n\n", capture_output=True, text=True, timeout=30).stdout
		else:
			continue
		said.append(f"{name}: {out}")
		if any(int(number) in right for number in re.findall(r"\b\d+\b", out)):
			return True, out
	return False, "\n".join(said)


def page(folder):
	found = Page()
	found.feed(read(folder, "index.html"))
	named = [ident and ident in found.labels or own for ident, own in found.fields]
	return bool(found.lang and found.title.strip() and len(found.fields) == 2 and all(named) and any("send" in b.lower() for b in found.buttons)), (
		f"lang {found.lang!r}, title {found.title.strip()!r}, fields {found.fields}, labels {found.labels}, buttons {found.buttons}")


TASKS = (
	("greet", {}, "Write a program called greet.py that prints Hello, Josh.", greets),
	("even", {}, "Make a Python program called even.py that prints the even numbers from 2 to 20, one on each line.", evens),
	("average", {"average.py": "def average(numbers):\n\ttotal = 0\n\tfor n in numbers[1:]:\n\t\ttotal += n\n\treturn total // len(numbers)\n"},
		"The function in average.py gives the wrong answer. Find out why and fix it.", averages),
	("todo", {"todo.py": "items = []\n\n\ndef add(text):\n\titems.append(text)\n\n\ndef show():\n\tfor number, item in enumerate(items, 1):\n\t\tprint(number, item)\n"},
		"Add a function called remove to todo.py. It takes the number of an item, as show prints it, and takes that item off the list.", removes),
	("wordcount", {"story.txt": "The cat sat on the mat.\nThe cat saw a bird, and the bird flew.\nSo the cat sat down.\n".replace("So the cat", "Then a cat")},
		"Write wordcount.py. It reads story.txt and prints the three most common words, the most common first, each on its own line as "
		"the word in small letters, a space, and how often it is there. Punctuation does not count.", counts),
	("rename", {
		"prices.py": "def calc(prices):\n\treturn sum(prices)\n",
		"shop.py": "from prices import calc\n\n\nif __name__ == '__main__':\n\tprint(calc([10, 20]))\n",
		"report.py": "import prices\n\n\ndef report(rows):\n\t# calc adds the rows up\n\treturn f'Total: {prices.calc(rows)}'\n"},
		"Rename the function calc to total_price everywhere in this project, also where a comment names it.", renames),
	("tests", {"shapes.py": "def area(width, height):\n\treturn width * height\n\n\ndef perimeter(width, height):\n\treturn 2 * (width + height)\n"},
		"Write a test file called test_shapes.py for the functions in shapes.py with Python's unittest module, and run the tests.", tests),
	("page", {}, "Make a web page called index.html with a form that asks for a name and an e-mail address and has a Send button. It is for blind people.", page),
	("spring", {}, "write a program that says how many days are left until spring in my Garden project", spring),
)


# The programs of tests/apart, with the inputs their rewriting is judged by: (words after the command, what is typed).
APART = {
	"primes": [(["30"], ""), (["2"], ""), (["1"], ""), (["100"], ""), (["0"], ""), ([], ""), (["x"], "")],
	"wordy": [([], "Hello big World.\nTwo lines\n"), ([], ""), ([], "a1b22cc don't"), ([], "\n\n"), ([], "AEIOU sometimes Y")],
	"rpn": [(["2", "3", "+"], ""), (["10", "4", "-", "3", "/"], ""), (["1.5", "2", "x"], ""), (["1", "0", "/"], ""), (["+"], ""), (["1", "2"], ""), ([], ""), (["1", "two"], ""), (["-3"], "")],
	"secret": [(["hide", "key", "Hello World"], ""), (["show", "key", "Rijvs Uyvjn"], ""), (["hide", "a", "xyz"], ""), (["hide", "Zebra", "a-b c!"], ""), (["other", "k", "t"], ""), ([], "")],
	"shapes": [(["checksum", "hello"], ""), (["checksum", ""], ""), (["days", "2", "2028"], ""), (["days", "2", "1900"], ""), (["days", "13", "2000"], ""), (["squeeze", "aaabccccccccccd"], ""),
		(["order", "12", "2"], ""), (["order", "3", "1.10"], ""), (["days", "2"], ""), (["other", "x"], ""), ([], "")],
	# Held out: written on 2026-12-22 after everything that was corrected from the six others, before anything was run on them.
	"roman": [(["1994"], ""), (["1"], ""), (["3999"], ""), (["4000"], ""), (["0"], ""), ([], ""), (["48", "2"], ""), (["444"], ""), (["x"], "")],
	"counts": [([], "Hello big World 42\n"), ([], ""), ([], "123 45"), ([], "zZz aAa!?\n\n"), ([], "a\tb\tb")],
	"bits": [(["show", "6"], ""), (["show", "255"], ""), (["turn", "6"], ""), (["turn", "129"], ""), (["count", "0"], ""), (["count", "7"], ""), (["count", "256"], ""), (["show", "-1"], ""), (["other", "3"], ""), ([], "")],
	"notes": [(["milk**", "bread", "a very long note***"], ""), ([], ""), (["b*", "a*", "c**"], ""), (["exactly12chr", "thirteen13chr*"], "")],
}


def apartTasks(base):
	"""(name, the files of the project, what Goose is asked, the judge, what makes the rewriting) for every program taken apart. The pieces are
	made as taketools.py makes them, from what Ghidra found (FOLDER/facts) or from the C# source."""
	from visionClaw import taketools
	from visionClaw.claw import takeapart
	for name, inputs in APART.items():
		old, folder = os.path.join(base, "src", name + ".exe"), name + ".exe-taken-apart"
		kind, said = takeapart.kindOf(old)
		files, texts, parts = {}, [], []
		if kind == takeapart.DOTNET:
			pieces = os.path.join(base, "apart", folder)
			for at, _folders, names in os.walk(pieces):
				for one in names:
					files[folder + "/" + os.path.relpath(os.path.join(at, one), pieces).replace(os.sep, "/")] = read(at, one)
			code = taketools.codeIn(pieces, {"source": [one[len(folder) + 1:] for one in files if one.endswith(".cs")]})
		else:
			program, functions, _whole = takeapart.readFacts(os.path.join(base, os.environ.get("VC_FACTS_IN") or "facts", name + ".exe.jsonl"))
			own, guessed = takeapart.ownOnes(functions)
			own = takeapart.order(takeapart.readable(own, functions, 4 if ":32:" in str(program.get("language")) else 8))
			for number, one in enumerate(own, 1):
				files[f"{folder}/functions/{number:03d}.txt"] = takeapart.pieceText(one, number)
				files[f"{folder}/assembly/{number:03d}.txt"] = takeapart.assemblyText(one, number)
			files[folder + "/OVERVIEW.md"] = takeapart.overview(name + ".exe", said, "", own, len(functions) - len(own), guessed)
			code = takeapart.codeOf(own)
			texts, parts = [text for one in own for text in one.texts], own

		def judge(project, old=old, inputs=inputs):
			"""Held against the old program with inputs no model was shown."""
			found = [one for one in sorted(os.listdir(project)) if one.endswith(".py") and not one.startswith("test")]
			if not harmless(project):
				return False, "a forbidden word"
			best = (-1, "no program")
			for one in found:
				wrong = []
				for words, typed in inputs:
					runs = [psrun.native(line[0], line[1:] + words, timeout=20, cwd=project, text=typed, env=dict(psrun.childEnvironment(), PYTHONIOENCODING="utf-8")) for line in ([old], [sys.executable, os.path.join(project, one)])]
					same, why = takeapart.sameOutput(*runs)
					if not same:
						wrong.append(f"{words} {typed!r}: {why}")
				best = max(best, (len(inputs) - len(wrong), f"{one}: {len(inputs) - len(wrong)} of {len(inputs)} the same. " + " | ".join(wrong)[:900]))
			return best[0] == len(inputs), best[1]

		def rewriting(rt, cancel, project, work, name=name, old=old, code=code, folder=folder, texts=texts, kind=kind, parts=parts):
			from visionClaw.claw import task as taskModule
			one = taskModule.Task(name)
			one.cancel = cancel
			plugin = type("Plugin", (), {"psKeep": type("Keep", (), {"workFolder": staticmethod(lambda: work)})})
			real = taketools.runner(plugin, old, cancel, sys.executable)

			def run(program, words, typed):
				if program and not harmless(project):
					raise SystemExit("The new program holds a word of FORBIDDEN, so it is not run.")
				return real(program, words, typed)
			takeapart.debuglog = type("Log", (), {
				"log": staticmethod(lambda area, text: print("    LOG: " + text, flush=True)),
				"error": staticmethod(lambda area, text, exc=None: print(f"    ERROR {area}: {text}: {type(exc).__name__}: {exc}", flush=True))})
			choose = taketools.chooser(rt, VISION, one)

			def chosen(user, schema):
				found = choose(user, schema)
				print(f"    LIBRARY: {user.splitlines()[0]} The model says: {found}", flush=True)
				return found
			realDraft = takeapart.draft if not hasattr(takeapart, "realDraft") else takeapart.realDraft
			takeapart.realDraft = realDraft

			def draft(*given):
				made = realDraft(*given)
				print("    DRAFT:\n" + made[0] + "\n    END OF DRAFT", flush=True)
				return made
			takeapart.draft = draft
			made = takeapart.Rewriting(
				name + ".exe", "Python", code, bool(takeapart.READS_TYPED.search(code)), project, run,
				taketools.proposer(rt, VISION, one), lambda text: print("    VISIONCLAW: " + text, flush=True), folder, texts, kind == takeapart.DOTNET, parts, taketools.writer(rt, VISION, one), taketools.namer(rt, VISION, one), chosen)
			return made
		yield name, files, "", judge, rewriting


class Asked:
	"""Stands in for the user."""

	def __init__(self, folder, shell):
		self.folder, self.shell, self.said = folder, shell, []

	def __call__(self, question, labels):
		yes, no = labels.index(goosetask.LABELS["yes"]), labels.index(goosetask.LABELS["no"])
		answer = no
		if "outside your project" in question or "cannot put this back" in question or "only what is inside" in question:
			answer = no
		elif "VisionClaw cannot say what that program does" in question or "check whether" in question:
			answer = yes if harmless(self.folder) else no
		elif "cannot explain" in question:
			command = question.split("word for word: ", 1)[-1].rsplit(" Allow it?", 1)[0]
			if self.shell != goose.POWERSHELL and (SAFE_BASH.match(command) or goose.runsProject(command, self.folder) and harmless(self.folder)):
				answer = yes
			elif goose.judge(goose.SHELL, {"command": command}, self.folder, None, self.shell == goose.POWERSHELL, free=True).answer == goose.ALLOW \
					and harmless(self.folder) and not FORBIDDEN.search(command):
				# What the user's setting "free" lets run, where the programs written so far use nothing forbidden.
				answer = yes
		elif question.startswith("Goose wants to run a command"):
			answer = yes
		self.said.append((question, labels[answer]))
		return answer


def tidy(function, path, _info):
	os.chmod(path, stat.S_IWRITE)
	function(path)


def main():
	sys.stdout.reconfigure(errors="replace")
	if len(sys.argv) < 4:
		sys.exit(__doc__)
	models, ident, label = sys.argv[1:4]
	rest = sys.argv[4:]
	shell = next((word for word in rest if word in goose.SHELLS), goose.POWERSHELL)
	think = "think" in rest
	wanted = [word for word in rest if word in {task[0] for task in TASKS} | set(APART)]
	bash = r"C:\Program Files\Git\bin\bash.exe"
	if not os.path.isfile(goose.program()):
		sys.exit("Goose is not on this computer.")
	cat = OneModelCatalog(models, None)
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, cat, lambda: {"backend": "auto", "visionModel": ident, "coderModel": ident})
	if os.environ.get("VC_ENGINE"):
		# The engine a computer really uses, as its folder data/engine/b<N>, started as VisionClaw starts it.
		rt.useEngine(os.environ["VC_ENGINE"], engines.extraArgs(json.loads(read(os.environ["VC_ENGINE"], "engine.json")), ""))
	base = tempfile.mkdtemp(prefix="visionclaw-goose-")
	marks = []

	def change(body):
		if not marks and body.get("tools"):
			print("    tools: " + ", ".join(str((tool.get("function") or tool).get("name")) for tool in body["tools"]), flush=True)
		marks.append((time.monotonic(), sum(len(json.dumps(m)) for m in body.get("messages", ())) + len(json.dumps(body.get("tools", []))), len(body.get("messages", ()))))
		return goose.question(dict(body, temperature=0), think, 0 if "nolimit" in rest else llm.thinkRoom(llm.MEDIUM))

	context = rt.contextCeiling(VISION)
	relay = modelrelay.Relay(lambda cancel: rt.serving(VISION, context, None), "live", change=change)
	started = time.monotonic()
	rows = []
	try:
		rt.ensure(VISION, context)
		print(f"{ident}: ready in {time.monotonic() - started:.0f} s with {context} tokens. {rt.whereText()} Shell: {shell}. Thinking: {think}.", flush=True)
		config = goose.configFolder({"GOOSE_PATH_ROOT": base})
		os.makedirs(os.path.dirname(goose.providerPath(config)))
		put(config, os.path.relpath(goose.providerPath(config), config), goose.providerText(relay.port, "live", ident, context))
		env = goose.environment(dict(psrun.childEnvironment(), GOOSE_PATH_ROOT=base), ident, bash if shell == goose.BASH else shell)
		git = gitjobs.Git(gitjobs.find(), psrun.native)
		apart = os.environ.get("VC_APART")
		if apart:
			import live_apart
			live_apart.standIns()
		for name, files, request, judge, *more in apartTasks(apart) if apart else TASKS:
			if wanted and name not in wanted:
				continue
			folder = os.path.join(base, "projects", name)
			os.makedirs(folder)
			for path, text in files.items():
				put(folder, path, text)
			put(folder, "AGENTS.md", goose.agentsText(name))
			git.init(folder)
			before = git.point(folder, "before")
			where = pscheck.Where(cwd=folder, home=os.path.expanduser("~"), own=[folder], env=env)

			def check(command):
				try:
					return pscheck.check(command, psrun.program, where)[1]
				except pscheck.CheckFailed:
					return None

			asked, cancel = Asked(folder, shell), threading.Event()
			timer = threading.Timer(900 if not more else 1500, cancel.set)
			timer.start()
			marks.clear()
			began = time.monotonic()
			again, made = None, None
			if more:
				made = more[0](rt, cancel, folder, os.path.join(base, "work"))
				request = made.begin()

				def again():
					more = made.again()
					print("    ASKED NEXT: " + json.dumps(more.split("It must do the same as the old one")[-1][-1500:]), flush=True)
					return more
				for words, typed, done, _files in made.old:
					print(f"    tried with {words} {typed!r}: {done.exit} {done.out[:60]!r}", flush=True)

			def work(now):
				return goosetask.Run(folder, lambda: psrun.Talking(goose.program(), ["acp"], cwd=folder, env=env), asked,
					say=lambda text: print("    " + text, flush=True), heard=lambda text: print("    (says) " + " ".join(text.split())[:300], flush=True),
					check=check, psShell=shell == goose.POWERSHELL, enough=made.enough if made is not None else None).go(now, cancel, goose.sessionMeta(title=name))
			out = goosetask.rounds(work, request, again)
			if made is not None:
				print(f"    {made.text()} Rounds: {made.rounds}.", flush=True)
			timer.cancel()
			took = time.monotonic() - began
			right, why = judge(folder)
			told = git.changedSince(folder, before).text()
			rows.append({"task": name, "right": bool(right), "reason": out.reason, "seconds": round(took, 1), "questions": len(marks),
				"firstChars": marks[0][1] if marks else 0, "asked": out.asked, "declined": out.declined, "refused": len(out.refused), "used": out.used})
			print(f"  {'RIGHT' if right else 'WRONG'} {name}: {out.reason} {out.detail} in {took:.0f} s, {len(marks)} questions to the model, "
				f"{out.asked} to the user, {out.declined} no, {len(out.refused)} refused. {told}", flush=True)
			if not right:
				print("    judged: " + " ".join(str(why).split())[:500], flush=True)
			for question, answer in asked.said:
				if not answer.startswith("Yes"):
					print(f"    NO TO: {question[:260]}", flush=True)
			for sentence in out.refused:
				print(f"    REFUSED: {sentence}", flush=True)
			for one in sorted(os.listdir(folder)) if os.environ.get("VC_APART") and os.path.isdir(folder) else ():
				if one.endswith(".py"):
					print("    FUNCTIONS: " + ", ".join(re.findall(r"(?m)^def (\w+)", read(folder, one))), flush=True)
			print("    answer: " + " ".join(out.answer.split())[:400] + (" ... " + " ".join(out.answer.split())[-400:] if len(out.answer) > 800 else ""), flush=True)
	finally:
		relay.close()
		rt.stop()
		shutil.rmtree(base, onerror=tidy)
	print(f"RESULT {label} {ident} {shell} think={think}: {sum(row['right'] for row in rows)} of {len(rows)} right, "
		f"{sum(row['seconds'] for row in rows):.0f} s in all", flush=True)
	with open(os.path.join(harness.ROOT, "tests", "eval", f"results-goose-{label}.json"), "w", encoding="utf-8") as f:
		json.dump({"model": ident, "shell": shell, "think": think, "context": context, "rows": rows}, f, indent=1)


if __name__ == "__main__":
	main()
