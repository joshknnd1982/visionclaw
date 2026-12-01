# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Runs VisionClaw's native helpers for real, reading only (docs/skillschain.md, Part 10). NOT in run_all.py, and
never run for the owner without asking: it starts the helper programs of addon/native on this computer.

  python tests/live_native.py                  says what it would do, and does nothing
  python tests/live_native.py --yes            each helper's own check, then each helper on a small window of this
                                               script's own, which never takes the focus
  python tests/live_native.py --yes --notepad  also opens a new Notepad window, looks at it, and leaves it open
  python tests/live_native.py --yes --hwnd N   also looks at the window with that number
  python tests/live_native.py --yes --build    also builds one new helper the way VisionClaw would (claw/nativebuild.py):
                                               the real compiler, the real checks, the real program run on this
                                               script's own window; in place of the model for hard cases, ONE line
                                               the developer wrote (BODY below), so that no model is needed. It
                                               answers yes to the builder's three questions, which is why this
                                               needs the owner's yes beforehand. What it builds goes into a
                                               temporary folder that is deleted at the end.
  python tests/live_native.py --yes --model MODELSFOLDER [--hard ID] [--answers FOLDER] [--request "..."]
                                               builds one new helper whose lines the REAL model for hard cases wrote,
                                               in place of BODY: the model is loaded as tests/live_hard.py loads it
                                               and asked as nativetools.py asks it (only inside runtime.hardCase, the
                                               coder's job, 500 tokens, reasoning medium). The builder's three
                                               questions are NOT answered by this script. With --answers FOLDER each
                                               question is written to FOLDER/question-N.txt and the script waits for
                                               FOLDER/answer-N.txt, which holds yes or no, so that the owner can be
                                               asked before each one; without --answers it asks on the terminal.
                                               Anything but yes is a no. Every line the model wrote is printed.
                                               --hard names the catalog id of the model for hard cases (else the
                                               one that is on the disk); --request gives another request than
                                               BUILD_REQUEST, and then nothing is expected of what the helper finds.
  python tests/live_native.py --yes --lines MODELSFOLDER [--hard ID]
                                               measures the model for hard cases on a helper's lines: for each request
                                               of LINE_REQUESTS it writes the lines, and the helper is built and run on
                                               this script's own window the way VisionClaw does it, up to its four
                                               tries. What each helper reports is held against what the shipped
                                               uia-tree helper reports of the same window, chosen by a rule written
                                               in Python beside the request. THIS SCRIPT answers yes to the builder's
                                               three questions for every request, which is why the owner is asked
                                               once beforehand. The model stays loaded for all of them.
                                               --set third takes LINE_THIRD (states in plain words); --facts plain
                                               asks with the question's sentence about an element's facts that says
                                               what each state means, where claw/nativebuild.py does not have it yet.
                                               --set held takes LINE_HELD, the held-out requests, in place of
                                               LINE_REQUESTS. The model is asked as nativetools.py asks it (as prose,
                                               with the engine's setting against repeating on); --ask code asks it as
                                               the other writers of code are asked (as code, at temperature 0), which
                                               was measured on 2026-11-23 and not taken: see docs/STATUS.md.

What a helper does: it reads names, kinds, states and places of the things in ONE window through UI Automation,
MSAA and the window's own child controls. It presses nothing, changes nothing, writes no file, goes nowhere online,
and never asks for what was typed into a field. This script checks that last point: its own window has a field with
typed text and a password field, and it fails if either text is anywhere in what a helper wrote.

Each helper is started the way VisionClaw starts it: through claw/native.Helpers, by its full path with a list of
arguments and no shell (psrun.native), after its SHA-256 was held against the manifest.
"""
import ctypes
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import winreg

import harness  # noqa: F401
from visionClaw import psrun
from visionClaw.claw import lastresort, native, nativebuild

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SHIPPED = os.path.join(ROOT, "addon", "native")
TYPED, PASSWORD = "typed-words-nobody-may-read-7391", "password-nobody-may-read-2846"
ORDER = ("uia-tree", "msaa-tree", "win-controls", "a11y-probe", "compare-views")
# For --build: what stands in for the model's answer, written by the developer. The request it is for:
BUILD_REQUEST = "write a native helper that lists the buttons without a name"
BODY = "return isKind(seen, \"button\") && seen.name.empty();"
# For --lines: requests for a helper, each with the rule that says which elements of this script's own window it must
# report, over what the shipped uia-tree helper reports of an element. Written on 2026-11-23, before the model for
# hard cases was asked for any of them.
LINE_REQUESTS = (
	("write a native helper that lists the check boxes", lambda node: node.get("typeName") == "check box"),
	("write a native helper that lists every element the keyboard can reach that has no name",
		lambda node: bool(node.get("focusable")) and not node.get("name")),
	("write a native helper that lists the list items", lambda node: node.get("typeName") == "list item"),
	("write a native helper that lists the buttons whose name starts with Save",
		lambda node: node.get("typeName") == "button" and str(node.get("name") or "").lower().startswith("save")),
	("write a native helper that lists the password fields", lambda node: bool(node.get("password"))),
	("write a native helper that lists the elements that can be toggled", lambda node: "toggle" in (node.get("patterns") or ())),
	("write a native helper that lists the sliders and the progress bars", lambda node: node.get("typeName") in ("slider", "progress bar")),
	("write a native helper that lists the elements whose name contains the word line",
		lambda node: "line" in str(node.get("name") or "").lower()),
	("write a native helper that lists the buttons that are unavailable",
		lambda node: node.get("typeName") == "button" and not node.get("enabled", True)),
	("write a native helper that lists the edit fields and the lists that have no name",
		lambda node: node.get("typeName") in ("edit", "list") and not node.get("name")),
	("write a native helper that lists everything on the first two levels that is not a pane",
		lambda node: int(node.get("depth") or 0) <= 1 and node.get("typeName") != "pane"),
	("write a native helper that lists the text labels and the buttons that have a name",
		lambda node: node.get("typeName") in ("text", "button") and bool(node.get("name"))),
)
# The held-out requests for --lines --set held: written on 2026-11-23 after the first two helpers of LINE_REQUESTS had
# been written by the model (one of them came back with a dot missing, which is what --ask is about) and before the
# model was asked for any of these. Never change how the model is asked from what these show; write new ones first.
LINE_HELD = (
	("write a native helper that lists the edit fields", lambda node: node.get("typeName") == "edit"),
	("write a native helper that lists the buttons the keyboard cannot reach",
		lambda node: node.get("typeName") == "button" and not node.get("focusable")),
	("write a native helper that lists the elements whose name starts with Page",
		lambda node: str(node.get("name") or "").lower().startswith("page")),
	("write a native helper that lists every element that has no name", lambda node: not node.get("name")),
	("write a native helper that lists the list items whose name contains second",
		lambda node: node.get("typeName") == "list item" and "second" in str(node.get("name") or "").lower()),
	("write a native helper that lists the elements that can be invoked and have no name",
		lambda node: "invoke" in (node.get("patterns") or ()) and not node.get("name")),
	("write a native helper that lists the menu bars and the menu items", lambda node: node.get("typeName") in ("menu bar", "menu item")),
	("write a native helper that lists the elements of the class Button", lambda node: str(node.get("class") or "").lower() == "button"),
	("write a native helper that lists everything deeper than level two", lambda node: int(node.get("depth") or 0) > 2),
	("write a native helper that lists the buttons named Close or Minimize",
		lambda node: node.get("typeName") == "button" and str(node.get("name") or "").lower() in ("close", "minimize")),
	("write a native helper that lists the elements that have an automation id and no name",
		lambda node: bool(node.get("id")) and not node.get("name")),
	("write a native helper that lists the sliders and their thumbs", lambda node: node.get("typeName") in ("slider", "thumb")),
)
# A third set, for --lines --set third: requests that name an element's states in plain words (what the keyboard can
# reach, what is shown, what is available). Written on 2026-11-23 after the first two sets showed the model taking the
# wrong fact for "the keyboard can reach it" twice, before the wording of the facts in the question was changed and
# before the model was asked for any of these.
LINE_THIRD = (
	("write a native helper that lists the things the keyboard can reach", lambda node: bool(node.get("focusable"))),
	("write a native helper that lists the buttons the keyboard cannot get to",
		lambda node: node.get("typeName") == "button" and not node.get("focusable")),
	("write a native helper that lists what is not shown on the screen", lambda node: bool(node.get("offscreen"))),
	("write a native helper that lists the fields that hold a password", lambda node: bool(node.get("password"))),
	("write a native helper that lists everything that is unavailable", lambda node: not node.get("enabled", True)),
	("write a native helper that lists the element that has the focus", lambda node: bool(node.get("focused"))),
	("write a native helper that lists the edit fields the keyboard can reach that have a name",
		lambda node: node.get("typeName") == "edit" and bool(node.get("focusable")) and bool(node.get("name"))),
	("write a native helper that lists the named things the keyboard cannot reach",
		lambda node: bool(node.get("name")) and not node.get("focusable")),
	("write a native helper that lists the things that are controls and have no name",
		lambda node: bool(node.get("control")) and not node.get("name")),
	("write a native helper that lists the list items the keyboard can reach",
		lambda node: node.get("typeName") == "list item" and bool(node.get("focusable"))),
	("write a native helper that lists what is available and can be invoked",
		lambda node: node.get("enabled", True) and "invoke" in (node.get("patterns") or ())),
	("write a native helper that lists the buttons that are shown on the screen and have no name",
		lambda node: node.get("typeName") == "button" and not node.get("offscreen") and not node.get("name")),
)
# For --facts plain: the sentence of the question that names an element's facts, with what each state means said in
# plain words. Measured against the sentence as it was on LINE_THIRD before it was put into claw/nativebuild.py.
FACTS_AS_THEY_WERE = (
	"depth, a whole number; control, focusable, focused, enabled, offscreen, password, each true or false.")
FACTS_IN_PLAIN_WORDS = (
	"depth, a whole number, 0 for the window itself; and these, each true or false: control (it is a control, not only a "
	"part of one), focusable (the keyboard can reach it), focused (it has the focus now), enabled (it is available), "
	"offscreen (it is not shown on the screen), password (it holds a password).")


def toolchain():
	"""Where the C++ build tools are, as nativetools._toolchain finds them: vswhere through the runner, and the registry."""
	base = os.environ.get("ProgramFiles(x86)") or r"C:\Program Files (x86)"
	vswhere = os.path.join(base, native.VSWHERE)
	installation = ""
	if os.path.isfile(vswhere):
		done = psrun.native(vswhere, list(native.VSWHERE_ARGUMENTS), timeout=30)
		found = str(done.out or "").strip().splitlines()
		installation = found[0].strip() if found else ""
	sdk = ""
	try:
		with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, native.SDK_KEY) as key:
			sdk = winreg.QueryValueEx(key, "InstallationFolder")[0]
	except OSError:
		pass
	return native.toolchain(installation, sdk)


def option(name, default=""):
	"""The word after an option of the command line, or the default."""
	arguments = sys.argv[1:]
	return arguments[arguments.index(name) + 1] if name in arguments and arguments.index(name) + 1 < len(arguments) else default


class HardModel:
	"""The real model for hard cases in place of BODY. It is loaded as tests/live_hard.py loads it (a runtime over the
	models folder, runtime.hardCase around what is asked) and asked exactly as nativetools.py asks it. Every answer is
	kept as the model gave it, so that every line it wrote can be read."""

	def __init__(self, folder, hardId="", keep=False, prose=False):
		from live_orchestrator import OneModelCatalog
		from visionClaw.claw import hardcase, runtime
		from visionClaw.claw import task as taskModule
		from visionClaw.claw.catalog import CODER
		from visionClaw.claw.llm import LLM, MEDIUM
		self.role, self.reasoning, self.hardcase = CODER, MEDIUM, hardcase
		models = OneModelCatalog(folder, harness.visionMateData())
		entries = models.entries(CODER)
		# Which model: as nativetools._hardEntry finds it (the owner's decision D14: only the model for hard cases).
		self.entry = native.modelFor(entries, models.isInstalled, hardId)
		self.missing = "" if self.entry is not None else native.modelMissingText(entries, hardId)
		self.rt = runtime.ModelRuntime(harness.ENGINE_DIR, models, lambda: {"backend": "auto"})
		self.llm = LLM(self.rt, taskModule.Task("a native helper's own lines"))
		self.answers, self.where = [], ""
		# keep: the model stays loaded from the first question to stop(), for a measurement of many requests;
		# otherwise it is loaded for each question and unloaded after it, as nativetools.py does.
		self.keep, self.held = keep, None
		# prose: asked as nativetools.py asks. Not prose: as code at temperature 0, for the measurement of that way.
		self.how = {} if prose else {"temperature": 0, "code": True}

	def model(self):
		return (self.hardcase.name(self.entry), "") if self.entry is not None else (None, self.missing)

	def write(self, system, user):
		begun = time.time()
		if self.keep:
			if self.held is None:
				self.held = self.rt.hardCase(self.entry)
				self.held.__enter__()
			answer = self.llm.text(self.role, system, user, maxTokens=500, reasoning=self.reasoning, **self.how)
			self.where = self.rt.whereText()
		else:
			with self.rt.hardCase(self.entry):
				answer = self.llm.text(self.role, system, user, maxTokens=500, reasoning=self.reasoning, **self.how)
				self.where = self.rt.whereText()
		self.answers.append((user, answer, time.time() - begun))
		print(f"\n--- the model's answer, round {len(self.answers)} ({time.time() - begun:.0f} s with loading), as it gave it:", flush=True)
		print(answer, flush=True)
		print("--- end of the answer", flush=True)
		return answer

	def stop(self):
		if self.held is not None:
			self.held.__exit__(None, None, None)
			self.held = None
		self.rt.stop()


def asker(asked, folder=""):
	"""Answers the builder's questions only as the owner answers them. With a folder: the question is written to
	question-N.txt there and answer-N.txt is waited for; without one: asked on the terminal. Anything but yes is no."""
	def agree(question):
		asked.append(question)
		number = len(asked)
		print(f"\n=== QUESTION {number} of the builder ===\n{question}", flush=True)
		if not folder:
			try:
				return input("yes or no? ").strip().lower() in ("y", "yes")
			except EOFError:
				return False
		os.makedirs(folder, exist_ok=True)
		answer = os.path.join(folder, f"answer-{number}.txt")
		with open(os.path.join(folder, f"question-{number}.txt"), "w", encoding="utf-8") as f:
			f.write(question)
		print(f"=== WAITING for {answer} (yes or no)", flush=True)
		until = time.time() + 45 * 60
		while time.time() < until:
			if os.path.isfile(answer):
				with open(answer, encoding="utf-8") as f:
					said = f.read().strip().lower()
				print(f"=== ANSWER {number}: {said}", flush=True)
				return said in ("y", "yes")
			time.sleep(0.5)
		print(f"=== NO ANSWER to question {number} in 45 minutes: taken as no", flush=True)
		return False
	return agree


def buildOne(window, failures, hard=None, request=BUILD_REQUEST, answers="", yes=False, facts=None):
	"""One helper built the way VisionClaw builds one, with the real compiler and the real checks, and run on this
	script's own window. The model's part is BODY, or, with hard (HardModel), what the real model for hard cases
	wrote; then the three questions are answered by whoever is asked (asker), not by this script, unless yes is True
	(the measurement of many requests, for which the owner was asked once beforehand). facts, a dict, is given what
	happened: built, rounds, reported (the elements the helper reported), text."""
	base = tempfile.mkdtemp(prefix="visionclaw-live-native-")
	asked, said = [], []
	try:
		made = native.Helpers(SHIPPED, os.path.join(base, "data"), store=None, run=lambda path, arguments, **options: psrun.native(path, arguments, **options))
		env = nativebuild.Env(
			tried=lastresort.Tried(), findToolchain=toolchain,
			model=hard.model if hard else (lambda: ("a line the developer wrote, in place of the model for hard cases", "")),
			write=hard.write if hard else (lambda system, user: BODY), run=lambda path, arguments, **options: psrun.native(path, arguments, **options),
			agree=asker(asked, answers) if hard and not yes else (lambda question: asked.append(question) or True),
			say=(lambda line: (said.append(line), print("  said:", line, flush=True))) if hard else said.append,
			check=lambda: None, helpers=made,
			source=os.path.join(SHIPPED, native.SOURCE_FOLDER), window=(window, "this script's own window"))
		started = time.time()
		outcome = nativebuild.build(request, env)
		if facts is not None:
			facts.update(built=outcome.built, rounds=outcome.rounds, text=outcome.text, reported=[
				record for record in (outcome.look.records if outcome.look is not None else ()) if record.get("kind") == "node"])
		print(f"\n=== A helper built the way VisionClaw builds one ({time.time() - started:.1f} s) ===")
		print("  the request:", request)
		if not hard:
			for line in said:
				print("  said:", line)
			for number, question in enumerate(asked, 1):
				print(f"  question {number}: {question}")
		else:
			print(f"  rounds: {outcome.rounds}; links begun: {outcome.links}; the model ran: {hard.where}")
		print(outcome.text)
		# A build that failed leaves no file: what was written and what the compiler said are in the log (claw/debuglog.py).
		if not outcome.built:
			failures.append("the builder did not build a helper: " + outcome.text)
			return
		kept = os.path.join(base, "data", outcome.built)
		print("  kept:", sorted(os.listdir(kept)))
		if hard:
			with open(os.path.join(kept, "main.cpp"), encoding="utf-8") as f:
				source = f.read()
			begins = source.find("static bool wanted(")
			print("\n--- the function as it was built, with the model's lines:\n" + source[begins:source.find("\n}", begins) + 2])
		entry = made.entry(outcome.built)[0]
		print("  what it imports:", {name: len(found) for name, found in entry["imports"].items()})
		raw = "\n".join(str(record) for record in outcome.look.records)
		for secret in (TYPED, PASSWORD):
			if secret in raw:
				failures.append("the built helper WROTE WHAT WAS TYPED INTO A FIELD")
		reported = [record for record in outcome.look.records if record.get("kind") == "node"]
		if request == BUILD_REQUEST and (len(reported) != 1 or reported[0].get("typeName") != "button" or reported[0].get("name")):
			failures.append(f"the built helper should report the one button without a name, and reported {len(reported)}: {reported}")
		if len(asked) != 3:
			failures.append(f"the builder asked {len(asked)} times, not 3")
		print("  " + made.remove(outcome.built))
	except Exception as e:
		failures.append(f"the builder: {type(e).__name__}: {e}")
	finally:
		shutil.rmtree(base, ignore_errors=True)


def linesOf(found, window, failures):
	"""The model for hard cases on a helper's lines: every request of LINE_REQUESTS written, built and run, and what
	each helper reports held against the rule beside its request."""
	def key(node):
		return (node.get("typeName"), node.get("name") or "", node.get("id") or "", node.get("class") or "")
	whole = [node for node in found.look("uia-tree", window).of("node") if node.get("layer", "uia") == "uia"]
	print(f"\n=== The model for hard cases on a helper's lines; the window has {len(whole)} elements ===")
	for node in whole:
		print("   ", native._nodeLine(node))
	hard = HardModel(option("--lines"), option("--hard"), keep=True, prose=option("--ask", "prose") == "prose")
	requests = {"held": LINE_HELD, "third": LINE_THIRD}.get(option("--set"), LINE_REQUESTS)
	# The plain words are in claw/nativebuild.py since 2026-11-23; --facts was asks with the sentence as it was before.
	if option("--facts") == "plain" and FACTS_AS_THEY_WERE in nativebuild.SYSTEM:
		nativebuild.SYSTEM = nativebuild.SYSTEM.replace(FACTS_AS_THEY_WERE, FACTS_IN_PLAIN_WORDS)
	elif option("--facts") == "was" and FACTS_IN_PLAIN_WORDS in nativebuild.SYSTEM:
		nativebuild.SYSTEM = nativebuild.SYSTEM.replace(FACTS_IN_PLAIN_WORDS, FACTS_AS_THEY_WERE)
	print(f"The set: {'LINE_HELD, held out' if requests is LINE_HELD else 'LINE_THIRD' if requests is LINE_THIRD else 'LINE_REQUESTS'}; "
		f"asked as {'prose' if not hard.how else 'code'}; the facts {'in plain words' if FACTS_IN_PLAIN_WORDS in nativebuild.SYSTEM else 'as they were'}.")
	rows = []
	try:
		for request, rule in requests:
			print(f"\n##### {request}", flush=True)
			wanted = sorted(key(node) for node in whole if rule(node))
			facts, problems, before = {}, [], len(hard.answers)
			buildOne(window, problems, hard=hard, request=request, yes=True, facts=facts)
			got = sorted(key(node) for node in facts.get("reported") or ())
			right = bool(facts.get("built")) and got == wanted
			rows.append((request, right, bool(facts.get("built")), facts.get("rounds"), len(hard.answers) - before))
			print(f"##### {'RIGHT' if right else 'WRONG'}: built {bool(facts.get('built'))}, {facts.get('rounds')} tries; wanted {len(wanted)} elements, got {len(got)}")
			if not right:
				print("      wanted:", wanted)
				print("      got:   ", got)
				for problem in problems:
					print("      ", problem)
			if any("WROTE WHAT WAS TYPED" in problem for problem in problems):
				failures.append(f"a helper the model wrote lines for WROTE WHAT WAS TYPED INTO A FIELD: {request}")
	finally:
		hard.stop()
	print(f"\n=== {hard.model()[0]}: {sum(row[1] for row in rows)} of {len(rows)} helpers report exactly what was asked; "
		f"{sum(row[2] for row in rows)} were built; at the first try {sum(row[2] and row[3] == 1 for row in rows)}; the model ran: {hard.where}")
	for request, right, built, rounds, _asked in rows:
		print(f"  {'right' if right else 'WRONG'}  built {built}  tries {rounds}  {request}")


def helpers():
	return native.Helpers(SHIPPED, "", store=None, run=lambda path, arguments, **options: psrun.native(path, arguments, **options))


def lookAt(found, window, what, failures, secrets=()):
	print(f"\n=== {what} (window {window}) ===")
	for name in ORDER:
		look = found.look(name, window)
		raw = "\n".join(str(record) for record in look.records)
		layers = {record["name"]: record for record in look.of("layer")}
		print(f"\n--- {name}: exit {look.exit}, {len(look.records)} lines, {look.seconds:.2f} s" + (f", problem: {look.problem}" if look.problem else ""))
		for layer in layers.values():
			print("   ", {key: value for key, value in layer.items() if key != "kind"})
		print(native.said(look))
		if not look.worked:
			failures.append(f"{name} on {what}: {look.problem or 'did not finish'}")
		for secret in secrets:
			if secret in raw:
				failures.append(f"{name} on {what}: IT WROTE WHAT WAS TYPED INTO A FIELD ({secret})")
	return failures


def ownWindow(found, failures):
	"""A small window of this script's own with real Windows controls; it is shown without taking the focus. The
	helpers look at it from their own processes while this one answers Windows' messages."""
	import wx
	app = wx.App(False)
	frame = wx.Frame(None, title="VisionClaw native helper test", size=(420, 360), style=wx.DEFAULT_FRAME_STYLE & ~wx.STAY_ON_TOP)
	panel = wx.Panel(frame)
	sizer = wx.BoxSizer(wx.VERTICAL)
	label = wx.StaticText(panel, label="Your &name:")
	field = wx.TextCtrl(panel, value=TYPED)
	secret = wx.TextCtrl(panel, value=PASSWORD, style=wx.TE_PASSWORD)
	save = wx.Button(panel, label="&Save the test")
	nameless = wx.BitmapButton(panel, bitmap=wx.Bitmap(16, 16))
	listing = wx.ListBox(panel, choices=["First line", "Second line", "Third line"])
	slider = wx.Slider(panel, value=37, minValue=0, maxValue=100)
	check = wx.CheckBox(panel, label="Remember this")
	for control in (label, field, secret, save, nameless, listing, slider, check):
		sizer.Add(control, 0, wx.ALL | wx.EXPAND, 4)
	panel.SetSizer(sizer)
	frame.ShowWithoutActivating()
	window = frame.GetHandle()
	done = {}

	def work():
		try:
			time.sleep(0.5)
			lookAt(found, window, "this script's own window", failures, secrets=(TYPED, PASSWORD))
			# What must be found there, by at least one layer.
			look = found.look("compare-views", window)
			names = {str(record.get("name") or record.get("text") or "") for record in look.of("node")}
			for wanted in ("Save the test", "Remember this", "First line"):
				if not any(wanted in name for name in names):
					failures.append(f"compare-views did not find {wanted!r} in this script's own window")
			if not any(record.get("layer") == "uia" and record.get("password") for record in look.of("node")):
				failures.append("UI Automation's password field was not marked as one")
			if not any(record.get("layer") == "win32" and record.get("typed") for record in look.of("node")):
				failures.append("the field that holds typed text was not marked as one")
			done["names"] = sorted(name for name in names if name)
			if "--build" in sys.argv[1:]:
				buildOne(window, failures)
			if "--model" in sys.argv[1:]:
				hard = HardModel(option("--model"), option("--hard"), prose=option("--ask", "prose") == "prose")
				try:
					buildOne(window, failures, hard=hard, request=option("--request", BUILD_REQUEST), answers=option("--answers"))
				finally:
					hard.stop()
			if "--lines" in sys.argv[1:]:
				linesOf(found, window, failures)
		except Exception as e:
			failures.append(f"this script's own window: {type(e).__name__}: {e}")
		finally:
			wx.CallAfter(frame.Close)

	threading.Thread(target=work, daemon=True).start()
	app.MainLoop()
	print("\nNames found in this script's own window:", done.get("names"))


def notepadWindow():
	"""Opens a new Notepad and gives its window's number, or 0. The window is left open: this script closes nothing
	that might hold someone's text."""
	user32 = ctypes.windll.user32
	before = set()

	def collect(into):
		@ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
		def each(window, _value):
			name = ctypes.create_unicode_buffer(64)
			user32.GetClassNameW(ctypes.c_void_p(window), name, 64)
			if name.value == "Notepad" and user32.IsWindowVisible(ctypes.c_void_p(window)):
				into.add(window)
			return True
		user32.EnumWindows(each, 0)

	collect(before)
	subprocess.Popen([os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "notepad.exe")])
	for _try in range(40):
		time.sleep(0.25)
		after = set()
		collect(after)
		if after - before:
			return sorted(after - before)[0]
	after = set()
	collect(after)
	return sorted(after)[0] if after else 0


def main():
	arguments = sys.argv[1:]
	if "--yes" not in arguments:
		print(__doc__)
		print("Nothing was run. Add --yes to run it.")
		return 0
	found = helpers()
	if found.manifest() is None:
		print("addon/native has no helpers: run python tools/build_native.py first.")
		return 1
	failures = []
	print("=== Each helper's own check, which looks at no window ===")
	for name in ORDER:
		passed, checks = found.selftest(name)
		print(f"{name}: {'passed' if passed else 'FAILED'}: {checks}")
		if not passed:
			failures.append(f"{name} did not pass its own check: {checks}")
	ownWindow(found, failures)
	if "--notepad" in arguments:
		window = notepadWindow()
		if window:
			time.sleep(1.0)
			lookAt(found, window, "a new Notepad window, which is left open", failures)
		else:
			failures.append("no Notepad window appeared")
	if "--hwnd" in arguments:
		window = int(arguments[arguments.index("--hwnd") + 1], 0)
		lookAt(found, window, "the window that was named", failures)
	# A window that is not there, and one of this script's own that is hung, are said, not waited for.
	gone = found.look("uia-tree", 0x7FFFFFF0)
	print(f"\nA window that is not there: exit {gone.exit}: {gone.problem}")
	if gone.exit != 3:
		failures.append(f"a window that is not there ended with {gone.exit}, not 3")
	print("\n" + ("ALL RIGHT: every helper passed its own check, looked, and wrote nothing that was typed into a field." if not failures
		else "NOT RIGHT:\n  " + "\n  ".join(failures)))
	return 1 if failures else 0


if __name__ == "__main__":
	sys.exit(main())
