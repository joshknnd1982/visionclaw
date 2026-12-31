# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a native helper written and built on this computer, link by link (docs/skillschain.md, Part 10,
# sections 5 to 8, Route B; Phase 8b of the plan). The owner said on 2026-11-20: "for rare c or c++, the largest
# local offline model must be used", and: "for the plan, powershell + visionclaw + modded smallclaw inside visionclaw
# + needed powershell tools must be used." Asked on the same day he chose: both routes, this one on, with a question
# every time something is built or run; and C and C++ by a local model only with the 14B model on the disk.
#
# Ten links, always in this order, each one small job (LINKS). Plain code does nine of them. A model does one: it
# writes the body of ONE small function, which says for one element of a window whether the helper reports it
# (native/frame/uia-filter.cpp). Everything that touches Windows is the frame's, written by a developer and read on
# Microsoft Learn. The model never writes a command line, a path, an include or a call into Windows.
#
#   - the model's lines are checked by plain code before anything is built (native.checkBody);
#   - the compiler is started by its full path with a list of arguments plain code made, and no shell;
#   - what the compiler says is sorted by plain code (native.compilerCategory) and fed back in general words;
#   - what the built program imports is read from the program itself and held against what a helper may import
#     (native.checkImports): that check does not depend on reading the source;
#   - the user is asked three times: before anything is written, before anything is built, before what was built is
#     run. A no at any of them ends it, and what was made until then is named and can be deleted.
#
# The checks prevent accidents. They are not a sandbox: never describe them as one.
#
# This file does nothing by itself: whoever uses it hands it what it needs (Env), which is how the tests give it a
# scripted model and stand-ins for the compiler, and how nativetools.py gives it the real ones. No NVDA imports.

import datetime
import json
import os
import re
import shutil

from . import debuglog, host, lastresort, native, prompts

if host.LINUX:
	from ..onlinux import deeplook

# The ten links: (its short name, what it does, as the user is told when it begins).
LINKS = (
	("gate", "check that this is the last resort"),
	("tools", "find the C++ build tools on this computer"),
	("ask", "say what will happen and ask you"),
	("plan", "plan what the helper reports"),
	("write", "have the model for hard cases write the helper's own lines"),
	("check", "check what was written"),
	("build", "build the program, after asking you"),
	("iterate", "read what the compiler said and try again"),
	("verify", "check the program that was built"),
	("run", "run it after asking you, say what it found, and keep it"),
)
ROUNDS = 4
COMPILE_SECONDS = 180
BUILD = "build"

# What each true-or-false fact means is said in plain words. Measured with Qwen3 14B on 2026-11-23
# (python tests/live_native.py --lines MODELS --set third, twelve requests that name states in plain words, written
# before the wording changed): with the facts named only, 9 of 12 helpers reported exactly what was asked, twice with
# "control" taken for "the keyboard can reach it"; with these words, 12 of 12.
# The wording is the part "nativeCode" of claw/prompts.py, which the user can rewrite in How VisionClaw answers
# (2026-11-24); system() gives the user's rewrite where there is one.
SYSTEM = prompts.IDENTITY + "\n" + prompts.NATIVE_CODE


def system():
	"""The instructions for the model that writes a helper's lines: VisionClaw's own (SYSTEM), or the user's rewrite."""
	return prompts.IDENTITY + "\n" + prompts.part("nativeCode") if prompts.isCustom("nativeCode") else SYSTEM
KINDS = (
	"button, calendar, check box, combo box, edit, link, image, list item, list, menu, menu bar, menu item, progress bar, "
	"radio button, scroll bar, slider, spinner, status bar, tab control, tab, text, toolbar, tooltip, tree, tree item, "
	"custom control, group, thumb, data grid, data item, document, split button, window, pane, header, header item, table, "
	"title bar, separator")
PATTERNS = (
	"invoke, value, range value, toggle, expand collapse, selection item, selection, scroll, grid, table, text, legacy "
	"accessible, window, transform")

_AFTER = re.compile(
	r"\bhelpers?\b\s*(?:for nvda\s*)?(?:that|which|to|for|so that it)\s+(?P<what>.+)$", re.IGNORECASE)
_LEAD = re.compile(r"^(?:lists?|reads?|reports?|shows?|finds?|tells? me|gives? me|says?)\s+", re.IGNORECASE)


def whatOf(request):
	"""What the helper is to report, in the user's own words: what follows "helper that", "helper for", "helper to"."""
	text = " ".join(str(request or "").split()).rstrip(".!? ")
	found = _AFTER.search(text)
	what = found.group("what").strip() if found else ""
	return _LEAD.sub("", what).strip() or what


def nameOf(what, taken=()):
	"""A helper's name from what it is for: "built-" and its telling words; a number where the name is taken."""
	words = [word for word in re.findall(r"[a-z0-9]+", str(what or "").lower()) if word not in (
		"the", "a", "an", "of", "this", "that", "in", "on", "for", "to", "and", "window", "windows", "program", "its", "my", "all", "every")]
	base = ("built-" + "-".join(words[:3]))[:26].rstrip("-") or "built-helper"
	if base == "built":
		base = "built-helper"
	name, number = base, 2
	while name in taken:
		name, number = f"{base}-{number}", number + 1
	return name


def looksText(what):
	return f"it looks at one window through {'AT-SPI' if host.LINUX else 'UI Automation'} and reports the elements that fit what you asked for: {what}"


def pieceQuestion(what, feedback=""):
	"""The user message for the model: what the helper must list, the words it may compare with, and, after a round
	that failed, what went wrong in general words. Never an example."""
	lines = [
		f"The helper must list these elements of a window, and no others: {what}",
		f"The kinds an element can be, for isKind: {KINDS}.",
		f"The patterns an element can have, for has: {PATTERNS}."]
	if feedback:
		lines.append("The lines you wrote before were not used. " + feedback + " Write the whole body again.")
	return "\n".join(lines)


def question(what, window, model, chain, folder):
	"""The first question: what will happen. Always asked, whatever the settings say."""
	return (
		f"Write and build a small native helper for {window or 'the window in front'}? This is VisionClaw's last resort, and "
		f"rare. You asked for: {what}. What will happen: {model}, the model for hard cases, writes a few lines that say "
		"which elements of the window the helper reports; everything else of the program is a frame that came with "
		"VisionClaw. VisionClaw checks those lines, and asks you again before it builds anything and again before it "
		f"runs what was built. It would be built with {chain.said()}, which is already on this computer; nothing is "
		f"downloaded or installed. The files go into {folder}, in VisionClaw's own data. The helper only looks: it "
		"presses nothing, changes nothing and goes nowhere online. Loading the model for hard cases takes a few "
		"minutes, and the models you use every day are unloaded meanwhile. NVDA+Alt+X stops it at any time.")


def buildQuestion(name, chain, folder, lines):
	count = "1 line that only compares" if lines == 1 else f"{lines} lines that only compare"
	return (
		f"The model's lines for the helper {name} passed VisionClaw's checks: {count} names and "
		f"kinds, with no call into Windows of their own. Build it now? That starts {chain.said()} on this computer and "
		f"writes the program and its source into {folder}. Nothing is run yet.")


def runQuestion(name, imports, window):
	libraries = ", ".join(sorted(imports))
	return (
		f"The helper {name} was built. VisionClaw read from the program itself what it uses of Windows: only what a "
		f"helper that looks may use, from {libraries}. Run it now on {window or 'the window in front'}? It first checks "
		"itself without looking at anything, then looks at that window and changes nothing. These checks prevent "
		"accidents; they are no promise about a program a model had a hand in, which is why you are asked.")


class Env:
	"""What a build is handed. tried: lastresort.Tried for the program in front. findToolchain(): (native.Toolchain or
	None, why). model(): (the model's name or None, the sentence where it is missing). write(system, user): the
	model's answer, asked of the model for hard cases. run(path, arguments, cwd=, timeout=): psrun.native. agree(
	question): True or False, asked whatever the settings say. say(text): progress the user hears. check(): raises
	where the request was stopped. helpers: native.Helpers. source: the folder with common/ and frame/ as text.
	window: (the window's number, how it is said)."""

	def __init__(self, tried, findToolchain, model, write, run, agree, say, check, helpers, source, window, clock=None):
		self.tried, self.findToolchain, self.model, self.write, self.run = tried, findToolchain, model, write, run
		self.agree, self.say, self.check, self.helpers, self.source, self.window = agree, say, check, helpers, source, window
		self.clock = clock or datetime.date.today


class Outcome:
	"""How a build ended. built: the helper's name where it was built and kept, else "". text: what the user is told.
	links: the links that were begun, in order. look: what the first look found (native.Look), or None."""

	def __init__(self):
		self.built, self.text, self.links, self.look, self.rounds = "", "", [], None, 0


def _folderSize(folder):
	total = 0
	for dirpath, _dirnames, files in os.walk(folder):
		for name in files:
			try:
				total += os.path.getsize(os.path.join(dirpath, name))
			except OSError:
				pass
	return total


def _begin(env, outcome, index):
	env.check()
	name, words = LINKS[index]
	outcome.links.append(name)
	env.say(f"Step {index + 1} of {len(LINKS)}: {words}.")


def cleanBuilds(folder):
	"""The folder a build is made in goes when VisionClaw starts: a build that NVDA was closed in the middle of leaves
	it. Only the build folder of the native helpers' own folder, never a pattern over the data folder. Returns True
	where something went."""
	work = os.path.join(folder, BUILD) if folder else ""
	if not work or not os.path.isdir(work):
		return False
	shutil.rmtree(work, ignore_errors=True)
	return True


def _logFailure(name, source, log):
	"""A build that failed leaves no file (the owner, 2026-11-23: "never leaving stray markdown or text files behind
	unless they are memories"). What was written and what the compiler said go to VisionClaw's own log, which the
	user owns and reads. Returns the sentence that says where it went, to be added to what the user is told."""
	debuglog.log("native", f"The build of {name} did not give a helper.")
	debuglog.detail("native", f"What was written for {name}:\n{source or ''}\nWhat the compiler said:\n{log or ''}")
	if debuglog.detailed():
		return " What was written and what the compiler said are in VisionClaw's log."
	return " VisionClaw's log is not set to Detailed, so what was written and what the compiler said were not kept."


def build(request, env):
	"""Write, check, build and run a helper for what the request asks. Returns an Outcome. Nothing is built or run
	without a yes at each of its three questions; a no ends it."""
	outcome = Outcome()
	what = whatOf(request)

	_begin(env, outcome, 0)
	opened, why = lastresort.gate(request, env.tried)
	if not opened:
		outcome.text = lastresort.closedText(why)
		return outcome
	if not what:
		outcome.text = (
			"Say what the helper should report, as in: write a native helper that lists the buttons without a name. "
			"Nothing was written.")
		return outcome
	if not env.helpers.folder or not env.source or not os.path.isfile(os.path.join(env.source, deeplook.FRAME if host.LINUX else native.FRAME)):
		outcome.text = "The frame a new helper is built from is not in this copy of VisionClaw, so none can be built. Nothing was written."
		return outcome

	_begin(env, outcome, 1)
	chain, why = env.findToolchain()
	if chain is None:
		outcome.text = why + " Nothing was written and nothing was built."
		return outcome
	model, missing = env.model()
	if not model:
		outcome.text = missing
		return outcome
	held = _folderSize(env.helpers.folder) if os.path.isdir(env.helpers.folder) else 0
	if held > native.BUDGET_MB * 1024 * 1024:
		outcome.text = (
			f"VisionClaw's folder for native helpers already holds more than the {native.BUDGET_MB} MB it may hold. Remove a "
			"helper first: say, what native helpers do you have. Nothing was written.")
		return outcome

	_begin(env, outcome, 2)
	name = nameOf(what, env.helpers.names())
	work = os.path.join(env.helpers.folder, BUILD, name)
	kept = os.path.join(env.helpers.folder, name)
	hwnd, windowSaid = env.window
	if not env.agree(question(what, windowSaid, model, chain, kept)):
		outcome.text = "You said no, so nothing was written and nothing was built."
		return outcome

	_begin(env, outcome, 3)
	looks = looksText(what)
	with open(os.path.join(env.source, deeplook.FRAME if host.LINUX else native.FRAME), encoding="utf-8") as f:
		frame = f.read()

	body, source, feedback, log, asked = "", "", "", "", False
	exe = os.path.join(work, "frame", name + native.EXE)
	try:
		for round_ in range(1, ROUNDS + 1):
			outcome.rounds = round_
			_begin(env, outcome, 4 if round_ == 1 else 7)
			written = env.write(system(), pieceQuestion(what, feedback))
			env.check()
			# What plain code can correct in the model's lines, it corrects, before they are checked.
			body, corrected = native.tidyBody(native.bodyLines(written))
			if corrected:
				log += f"Round {round_}: corrected by plain code: " + "; ".join(corrected) + ".\n"
				debuglog.log("native", f"Round {round_}: plain code corrected the model's lines: {'; '.join(corrected)}.")

			if round_ == 1:
				_begin(env, outcome, 5)
			problems = native.checkBody(body)
			if problems:
				log += f"Round {round_}: the lines were refused: " + " ".join(problems) + "\n"
				feedback = "They did not pass the checks: " + " ".join(problems[:3])
				continue
			source = native.frameSource(frame, name, looks, body)

			if not asked:
				_begin(env, outcome, 6)
				if not env.agree(buildQuestion(name, chain, kept, body.count("\n") + 1)):
					outcome.text = "You said no, so nothing was built. The lines the model wrote were not kept."
					return outcome
				asked = True
			# A clean folder for every round: the shared headers and the frame with the model's lines.
			shutil.rmtree(work, ignore_errors=True)
			if not host.LINUX:
				shutil.copytree(os.path.join(env.source, "common"), os.path.join(work, "common"))
			os.makedirs(os.path.join(work, "frame"))
			os.makedirs(os.path.join(work, "obj"))
			main = os.path.join(work, "frame", "main.cpp")
			with open(main, "w", encoding="utf-8", newline="\n") as f:
				f.write(source)
			arguments = deeplook.compileArguments(main, exe) if host.LINUX else native.compileArguments(chain, main, exe, os.path.join(work, "obj"))
			done = env.run(chain.cl, arguments, cwd=work, timeout=COMPILE_SECONDS)
			env.check()
			said = str(getattr(done, "out", "") or "") + "\n" + str(getattr(done, "err", "") or "")
			log += f"Round {round_}: the compiler said:\n{said}\n"
			if getattr(done, "ended", ""):
				outcome.text = "The compiler did not finish and was ended. Nothing was built."
				break
			errors = (deeplook if host.LINUX else native).diagnostics(said)
			if getattr(done, "exit", None) == 0 and not errors and os.path.isfile(exe):
				break
			category, sentence, hint, following = native.compilerCategory(errors)
			debuglog.log("native", f"Round {round_} of the build of {name}: {category or 'no program'}: {sentence}")
			if following != "retry":
				outcome.text = (sentence or "The compiler did not make a program.") + " Nothing was built."
				break
			feedback = f"The compiler refused them: {sentence} {hint}" + (
				f" It names line {errors[0]['line']} of the whole file." if errors and errors[0]["line"] else "")
		else:
			outcome.text = (
				f"After {ROUNDS} tries the helper's own lines still did not " + ("pass the checks." if not asked else "build.")
				+ " Nothing was built.")
		if outcome.text or not os.path.isfile(exe):
			outcome.text = outcome.text or "No program was made. Nothing was built."
			if source or body:
				outcome.text += _logFailure(name, source or body, log)
			return outcome

		_begin(env, outcome, 8)
		if host.LINUX:
			imports = deeplook.imports(exe)
			problems = deeplook.checkImports(imports)
		else:
			dumped = env.run(chain.dumpbin, ["/nologo", "/imports", exe], cwd=work, timeout=60)
			imports = native.importsOf(getattr(dumped, "out", ""))
			problems = native.checkImports(imports)
		if problems:
			outcome.text = (
				"The program was built, but it uses more of Windows than a helper that only looks may: " + " ".join(problems[:3])
				+ " It was deleted and is not run."
				+ _logFailure(name, source, log + "What it imports: " + " ".join(problems) + "\n"))
			return outcome
		digest, size = native.sha256(exe), os.path.getsize(exe)

		_begin(env, outcome, 9)
		if not env.agree(runQuestion(name, imports, windowSaid)):
			outcome.text = "You said no, so the helper was not run and not kept."
			return outcome
		# Kept: the program, its source, what it is, and its own manifest with the SHA-256 that is checked before every run.
		os.makedirs(kept, exist_ok=True)
		shutil.copy2(exe, os.path.join(kept, name + native.EXE))
		shutil.copy2(os.path.join(work, "frame", "main.cpp"), os.path.join(kept, "main.cpp"))
		when = env.clock().isoformat()
		manifest = {"version": 1, "built": when, "toolchain": chain.said(), "helpers": {name: {
			"file": name + native.EXE, "sha256": digest, "size": size, "version": "1.0.0", "looks": looks, "imports": imports}}}
		with open(os.path.join(kept, native.MANIFEST), "w", encoding="utf-8", newline="\n") as f:
			json.dump(manifest, f, indent=1, ensure_ascii=False, sort_keys=True)
		with open(os.path.join(kept, "ABOUT.md"), "w", encoding="utf-8", newline="\n") as f:
			f.write(native.aboutText(name, looks, imports, model=model, request=str(request), chain=chain, when=when))
		record = env.helpers.record(name, make=True)
		record.update({
			"state": native.ON, "route": native.BUILT, "model": model, "request": str(request), "when": when,
			"toolchain": chain.said(), "size": size, "sha256": digest, "folder": kept})
		env.helpers._save()
		passed, checks = env.helpers.selftest(name)
		if not passed:
			said = env.helpers.remove(name)
			outcome.text = f"The helper was built, but it did not pass its own check ({checks}), so it was not used. {said}"
			return outcome
		outcome.built = name
		look = env.helpers.look(name, hwnd, request=str(request))
		outcome.look = look
		reported = [record for record in look.records if record.get("kind") == "node"]
		lines = [
			f"The helper {name} was built with {chain.said()}, its own lines written by {model}, and it passed its own check. "
			f"It is kept in {kept} and is in VisionClaw's list of native helpers. To remove it, say: remove the {name} helper."]
		if look.problem:
			lines.append(f"Its first look did not finish: {look.problem}")
		else:
			total = (look.of("reported") or [{}])[0].get("of", 0)
			lines.append(f"It looked at {windowSaid or 'the window in front'} and changed nothing: {len(reported)} of {total} elements fit what you asked for.")
			lines += [native._nodeLine(node) for node in reported]
		outcome.text = "\n".join(lines)
		return outcome
	finally:
		shutil.rmtree(work, ignore_errors=True)
		try:
			os.rmdir(os.path.dirname(work))  # the build folder itself, where no other build is in it
		except OSError:
			pass
