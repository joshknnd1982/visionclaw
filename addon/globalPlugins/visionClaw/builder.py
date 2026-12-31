# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - builds a coding project into the finished thing on this computer: the compilers run, PyInstaller offered where Python
# needs it, the installer put around the program. What is built how, what the words ask and every sentence are claw/building.py.
#
# Every tool runs by its full path with a list of arguments and no shell (psrun.native), in a job that ends with the request, and only
# writes into the project's folder dist, or into a folder of VisionClaw's own that is deleted afterwards. The finished file is only
# said to be there after it was looked at again.
import glob
import gzip
import json
import os
import shutil
import struct
import tempfile
import time

from . import psrun
from .claw import accessible, building, debuglog, gooserun, host, languages, libraries, proving, safewrite, trystart
from .claw.tools import ToolError

SECONDS = 600
MAX_PACK = 900 * 1024 * 1024


class Builder:
	"""The compilers of this computer for one languagetools.Languages. agree(question): asks, and raises where the answer is no."""

	def __init__(self, tongues, agree, work, environ=None):
		self.tongues, self.agree, self._work = tongues, agree, work
		self.environ = environ if environ is not None else os.environ
		self._python = {}
		# Said no to PyInstaller while NVDA runs: not asked again until the user asks for a program to be compiled.
		self.refused = False
		# What a Python program imports and this computer does not have is asked about once and installed (librarytools.Libraries); None where nobody set it.
		self.libraries = None

	def clean(self):
		"""What a build left that NVDA's end cut short."""
		for path in glob.glob(os.path.join(self._work(), building.WORK + "*")):
			shutil.rmtree(path, ignore_errors=True)

	# --- What is here ---

	def _framework(self, version):
		root = os.path.join(self.environ.get("SystemRoot") or r"C:\Windows", "Microsoft.NET")
		return next((path for path in (os.path.join(root, kind, version, "csc.exe") for kind in ("Framework64", "Framework")) if os.path.isfile(path)), "")

	def tools(self, ident, target=""):
		"""(what plan() may use, the commands' environment, what the tools build for)."""
		found, env, folders = {}, {}, []
		if ident in (languages.C, languages.CPP):
			compiler = self.tongues.compiler()
			if compiler:
				folder, env = compiler
				found["cl"] = os.path.join(folder, "cl.exe")
				folders.append(folder)
				# ...\VC\Tools\MSVC\14.44.35207\bin\Hostx64\x64
				found["target"] = next((part for part in folder.split(os.sep) if part[:3] == "14."), "")
			else:
				for name in ("clang", "clang++", "gcc", "g++"):
					path = self.tongues.look(name)
					if path:
						found[name] = path
						folders.append(os.path.dirname(path))
		if ident == languages.CSHARP:
			found["csc"], found["oldcsc"] = self._framework("v4.0.30319"), self._framework("v3.5")
			found["target"] = building.OLD_CSHARP if target and found["oldcsc"] else ""
		return found, env, folders

	def oldKit(self, target):
		"""What Goose is told for a C# program that reaches an old Windows, or None where Windows has no such compiler here."""
		path = self._framework("v3.5") or self._framework("v4.0.30319")
		return languages.Kit(languages.CSHARP, languages.NAMES[languages.CSHARP], building.oldSays(target), "the C# compiler that comes with Windows", [os.path.dirname(path)]) if path else None

	def _pyInstaller(self, python, cancel, say):
		"""PyInstaller in a Python: offered, and installed after a yes, where it is not there."""
		def there():
			done = psrun.native(python, ["-c", "import importlib.util as u; print(bool(u.find_spec('PyInstaller')))"], timeout=30)
			return done.exit == 0 and "True" in str(done.out or "")
		# Asked of the Python every time: the user may have had it removed since ("remove the libraries").
		self._python[python] = there()
		if self._python[python]:
			return
		self.agree(building.pyInstallerQuestion(os.path.dirname(python)))
		say("Python's installer fetches PyInstaller.")
		before = self.libraries.versions(python, cancel) if self.libraries is not None else {}
		done = psrun.native(python, ["-m", "pip", "install", "--disable-pip-version-check", "--no-input", f"pyinstaller=={building.PYINSTALLER['version']}"], cancel=cancel, timeout=SECONDS)
		if not there():
			raise ToolError("PyInstaller could not be installed: " + (str(done.err or done.out or done.problem or "").strip().splitlines() or ["pip said nothing"])[-1])
		self._python[python] = True
		if self.libraries is not None:
			# On the list of what VisionClaw installed, so that it goes again in words like everything else.
			self.libraries.came(python, before, "pyinstaller", cancel)

	# --- Building ---

	def build(self, ident, name, folder, cancel=None, say=lambda text: None, target="", asked=False, console=False, tries=False, prove=None):
		"""Build a project. Returns (the finished file or "", the folder that belongs to it or "", what went wrong or "", whether the
		program's own source is at fault). asked: the user asked for exactly this, so a no from before is not kept. console: a program for the
		command line, which gets no window of VisionClaw's. tries: the user lets programs run by themselves, so a new one may be started unseen first
		(claw/trystart.py). prove(): the program's tests (programtests.py), before the source is made one file, which takes the longest: what it gives back is Goose's next task, marked with proving.MARK."""
		project = os.path.basename(os.path.normpath(folder)) if not name else name
		tools, env, folders = self.tools(ident, target)
		program = building.main(folder, project) if ident in (languages.PYTHON, languages.NODE) else None
		os.makedirs(self._work(), exist_ok=True)
		work = tempfile.mkdtemp(prefix=building.WORK, dir=self._work())
		try:
			if ident == languages.ANDROID:
				# Only the build script VisionClaw wrote is run, never one a model changed.
				kit = self.tongues.kit(languages.ANDROID, languages.NAMES[languages.ANDROID])
				if kit is None:
					return "", "", "Java or Google's build tools are not on this computer", False
				self.tongues.place(kit, folder)
			plan = building.plan(ident, project, folder, work, self.tongues.look, tools, target, program)
			if plan is None or any(not step.program for step in plan.steps):
				return "", "", "VisionClaw knows no way to build it by itself", False
			for step in building.checkSteps(ident, folder, self.tongues.look):
				done = psrun.native(step.program, step.args, cancel=cancel, timeout=60, cwd=work)
				if done.exit == 1:
					said = str(done.err or done.out or "")
					debuglog.log("build", f"The program is not valid: {said[-600:]}")
					return "", "", said, True
			stops = building.stops(folder) if ident == languages.PYTHON else ""
			if stops:
				debuglog.log("build", stops)
				return "", "", stops, True
			if ident == languages.PYTHON and self.libraries is not None:
				# What the program imports that this computer's Python does not have: one question for all of it, then pip installs exactly that (claw/libraries.py).
				texts = {}
				for path in gooserun.sourcesOf(folder):
					if path.lower().endswith((".py", ".pyw")) and not gooserun.ours(path):
						texts[os.path.relpath(path, folder)] = accessible.read(path)
				lacking = self.libraries.need(plan.steps[0].program, sorted(libraries.imported(texts)), folder, cancel, say, asked=asked)
				if lacking:
					return "", "", lacking, True
			fault = self._tried(plan.steps[0].program, folder, program, work, cancel, say) if tries and ident == languages.PYTHON else ""
			if fault:
				return "", "", fault, True
			again = prove() if prove is not None else ""
			if again:
				return "", "", proving.MARK + again, True
			if plan.needs == "PyInstaller":
				if self.refused and not asked and not self._python.get(plan.steps[0].program):
					return "", "", "", False
				try:
					self._pyInstaller(plan.steps[0].program, cancel, say)
				except ToolError as e:
					return "", "", str(e), False
				except Exception:
					# The user's no (agree raises it): said once, and the task itself goes on without the .exe.
					self.refused = True
					raise
			if not host.LINUX:
				os.makedirs(os.path.join(folder, building.DIST), exist_ok=True)
			for path, text in plan.writes.items():
				with open(path, "w", encoding="utf-8", newline="") as f:
					f.write(text)
			started = time.time()
			environment = dict(psrun.childEnvironment(folders), PYTHONDONTWRITEBYTECODE="1", DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1",
				# Nothing is downloaded while a program is built.
				CARGO_NET_OFFLINE="true", GOFLAGS="-mod=mod", GOPROXY="off", GOTOOLCHAIN="local", **env)
			if plan.needs == "PyInstaller":
				self._whole(plan.steps[0], folder, cancel, work)
			for step in plan.steps:
				say(f"VisionClaw is {step.what}.")
				done = psrun.native(step.program, step.args, cancel=cancel, timeout=SECONDS, cwd=step.at or folder, env=environment)
				if done.ended == psrun.STOPPED:
					return "", "", "you stopped it", False
				if done.exit != 0:
					said = "\n".join(part for part in (str(done.out or ""), str(done.err or "")) if part.strip()) or str(done.problem or "it ended without a word")
					debuglog.log("build", f"{os.path.basename(step.program)} ended with {done.exit}: {said[-1500:]}")
					return "", "", said, done.exit is not None and not done.ended
			made = self._kept(plan, project, folder, started)
			return self._around(made, ident, project, folder, program, target, work, cancel, say) if made[0] and not console else made
		finally:
			shutil.rmtree(work, ignore_errors=True)

	def _whole(self, step, folder, cancel, work):
		"""PyInstaller finds what a program imports by reading it. A library that loads its own parts only when they are asked for goes into the finished file whole, or the .exe stops with an error where the source works."""
		names = set()
		for path in gooserun.sourcesOf(folder):
			if path.lower().endswith((".py", ".pyw")) and not gooserun.ours(path):
				names |= libraries.imported({os.path.basename(path): accessible.read(path)}, optional=True)
		names = sorted(names - set(libraries.WHOLE_ALREADY))
		if not names:
			return
		done = psrun.native(step.program, ["-c", libraries.UNKNOWN_TO_PYINSTALLER, *names], cancel=cancel, timeout=60, cwd=work)
		try:
			found = [name for name in json.loads(str(done.out or "").strip().splitlines()[-1]) if name in names]
		except (ValueError, IndexError, TypeError):
			return
		step.args[-1:-1] = [part for name in found for part in ("--collect-all", name)]

	def _tried(self, python, folder, program, work, cancel, say):
		"""A Python program with a window started for a few seconds where nobody sees it, from a copy (claw/trystart.py). Returns what it reported, or ""."""
		if host.LINUX:
			return self._seen(folder, program, cancel, say)
		if not trystart.mayTry(folder, program):
			return ""
		target, launcher = os.path.join(work, "try"), os.path.join(work, "vc_try.py")
		if not trystart.copy(folder, target):
			return ""
		with open(launcher, "w", encoding="utf-8") as f:
			f.write(trystart.launcher())
		say("VisionClaw is starting the program for a moment where nobody sees it, to notice errors.")
		done = psrun.native(python, [launcher, os.path.join(target, os.path.relpath(program.path, folder))], cancel=cancel, timeout=trystart.SECONDS + 6, cwd=target,
			env=dict(psrun.childEnvironment(), PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1", VISIONCLAW_TRY="1"))
		fault = trystart.wrong(done.err, done.exit, target)
		debuglog.log("build", f"Started unseen: it ended with {done.exit} {done.ended or ''}. {fault}")
		return fault

	def _seen(self, folder, program, cancel, say):
		"""The same on Linux, by the driver that tests programs there (prover.py)."""
		if program is None or program.kind != gooserun.WINDOW:
			return ""
		from .prover import NotTried, Prover
		say("VisionClaw starts the program for a moment, where nobody sees it.")
		try:
			with Prover(self.tongues.look, self._work, self._framework) as made:
				fault = made.stage(folder, languages.PYTHON, os.path.basename(folder)).comes(cancel)
		except NotTried as e:
			debuglog.log("build", f"The program was not started for a trial: {e}.")
			return ""
		return trystart.STARTED + f"it stopped with this error:\n{fault}" if fault else ""

	def _kept(self, plan, project, folder, started):
		"""What a build made, put where the finished program belongs and looked at again."""
		if plan.folder:
			# What the program itself kept there, such as a list of scores, stays.
			shutil.copytree(plan.out, plan.folder, dirs_exist_ok=True)
			made = [os.path.join(plan.folder, os.path.basename(path)) for path in sorted(glob.glob(os.path.join(plan.out, "*.exe")))]
			return (made[0], plan.folder, "", False) if made else ("", "", "no program was there when VisionClaw looked", False)
		path = plan.out
		if "*" in path:
			made = [item for item in glob.glob(path)]
			if not made:
				return "", "", "no program was there when VisionClaw looked", False
			path = building.distOf(folder, project)
			os.makedirs(os.path.dirname(path), exist_ok=True)
			shutil.copy2(max(made, key=os.path.getmtime), path)
			os.utime(path)
		# A compiler that found nothing changed leaves the file as it is: then it is as new as the source.
		if not os.path.isfile(path) or not os.path.getsize(path):
			return "", "", "no program was there when VisionClaw looked; Windows security can take a new program away", False
		if os.path.getmtime(path) < started:
			os.utime(path)
		for beside, text in plan.beside.items():
			with open(beside, "w", encoding="utf-8", newline="") as f:
				f.write(text)
		return path, "", "", False

	def _around(self, made, ident, project, folder, program, target, work, cancel, say):
		"""VisionClaw's window around a finished program that only writes text (claw/window.cs.txt), so that whoever opens it can read what it says and close
		it. Returns what build() does. Where no window can be made, the program stays as it is, which is written to the log."""
		path, whole, _why, _own = made
		if not path.lower().endswith(".exe") or gooserun.windowed(path):
			return made
		csc = (self._framework("v3.5") if target else "") or self._framework("v4.0.30319")
		if not csc:
			debuglog.log("build", "Windows' own C# compiler is not here, so the program has no window around it.")
			return made
		name = building.fileName(project)
		source, window = os.path.join(work, "window.cs"), os.path.join(work, "window.exe")
		with open(source, "w", encoding="utf-8-sig") as f:
			f.write(building.windowSource(name, *building.typing(folder, ident, program), version=time.strftime("%Y.%m.%d")))
		for step in building.windowSteps(csc, source, window):
			say(f"VisionClaw is {step.what}.")
			done = psrun.native(step.program, step.args, cancel=cancel, timeout=SECONDS, cwd=work)
			if done.exit != 0 or not os.path.isfile(window):
				debuglog.log("build", f"The window failed: {done.out} {done.err} {done.problem}")
				return made
		if whole:
			# The program needs the files around it, so it stays among them, and the window beside it starts it.
			inner, first, path = os.path.join(whole, name + building.INNER + ".exe"), path, os.path.join(whole, name + ".exe")
			if os.path.normcase(first) != os.path.normcase(inner):
				shutil.copy2(first, inner)
			building.wrap(window, beside=os.path.basename(inner))
		else:
			building.wrap(window, path)
			first = inner = path
		# Put in the program's place in one go: a window without its program would start nothing.
		with open(window, "rb") as ready, safewrite.atomic(path, mode="wb") as f:
			shutil.copyfileobj(ready, f)
		if os.path.normcase(first) not in (os.path.normcase(inner), os.path.normcase(path)):
			os.remove(first)
		if "v3.5" in csc:
			with open(path + ".config", "w", encoding="utf-8", newline="") as f:
				f.write(building.APP_CONFIG)
		return path, whole, "", False

	# --- An installer ---

	def installer(self, name, folder, program, whole="", target="", cancel=None, say=lambda text: None):
		"""An installer around a finished program. whole: the folder that belongs to it. Returns (the installer or "", why not)."""
		if host.LINUX:
			from .onlinux import finished
			ident = (languages.ofFiles(gooserun.sourcesOf(folder)) or [""])[0]
			started = building.main(folder, name) if ident in (languages.PYTHON, languages.NODE) else None
			window = started.kind == gooserun.WINDOW if started is not None else any(gooserun.programOf(path, folder).kind == gooserun.WINDOW for path in gooserun.sourcesOf(folder))
			path = os.path.join(folder, finished.INSTALL)
			with safewrite.atomic(path, encoding="utf-8", newline="\n") as f:
				f.write(finished.installScript(name, building.fileName(name), building.START, window))
			return path, ""
		csc = (self._framework("v3.5") if target else "") or self._framework("v4.0.30319")
		if not csc:
			return "", "Windows' own C# compiler, which makes the installer, is not on this computer"
		if whole:
			files = [os.path.join(at, item) for at, _folders, items in os.walk(whole) for item in items]
			root = whole
		else:
			files, root = [path for path in (program, program + ".config") if os.path.isfile(path)], os.path.dirname(program)
		out = building.setupOf(folder, name)
		os.makedirs(os.path.dirname(out), exist_ok=True)
		work = tempfile.mkdtemp(prefix=building.WORK, dir=self._work())
		try:
			if sum(os.path.getsize(path) for path in files) > MAX_PACK:
				return "", "the program is too large for one file"
			pack, source = os.path.join(work, "pack"), os.path.join(work, "setup.cs")
			with gzip.open(pack, "wb") as f:
				f.write(struct.pack("<i", len(files)))
				for path in files:
					inner = os.path.relpath(path, root).encode("utf-8")
					f.write(struct.pack("<i", len(inner)) + inner + struct.pack("<i", os.path.getsize(path)))
					with open(path, "rb") as g:
						shutil.copyfileobj(g, f)
			with open(source, "w", encoding="utf-8-sig") as f:
				f.write(building.setupSource(building.fileName(name), os.path.relpath(program, root), time.strftime("%Y.%m.%d")))
			started = time.time()
			for step in building.setupSteps(csc, source, pack, out):
				say(f"VisionClaw is {step.what}.")
				done = psrun.native(step.program, step.args, cancel=cancel, timeout=SECONDS, cwd=work)
				if done.exit != 0 or not os.path.isfile(out) or os.path.getmtime(out) < started - 2:
					debuglog.log("build", f"The installer failed: {done.out} {done.err} {done.problem}")
					return "", "the compiler did not make it"
			if "v3.5" in csc:
				with open(out + ".config", "w", encoding="utf-8", newline="") as f:
					f.write(building.APP_CONFIG)
			return out, ""
		finally:
			shutil.rmtree(work, ignore_errors=True)
