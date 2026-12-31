# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Runs the tests of a program (claw/proving.py says which, and what came of them).

Everything runs from a copy of the project in a folder of VisionClaw's own that is deleted at the end, each program in a job that ends it with everything it started (psrun), and nothing is seen or heard:
a window is worked by the driver on a desktop of its own (claw/drive.cs.txt, compiled with the C# compiler of Windows, a program outside NVDA), a web page in Edge or Chrome without a window, with a profile
of its own and every address switched off (claw/drivepage.js.txt), and a program that asks in text gets its lines through a pipe. What such a start may be is read first (proving.notTried). No NVDA imports."""
import base64
import json
import os
import re
import shutil
import signal
import subprocess
import tempfile

from . import psrun
from .claw import accessible, building, debuglog, gooserun, host, languages, proving, trystart

PREFIX = "vc-test-"
# On Linux: the driver, and what makes the display nobody sees (onlinux/drive.py).
DRIVE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "onlinux", "drive.py")
SERVERS = ("Xvfb", "dbus-daemon", "at-spi2-registryd")
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "claw")
TEXT_SECONDS, PAGE_SECONDS, COMES_UP, MOST_STARTS, OWN_SECONDS = 8, 40, 12, 4, 150
MAX_REPORT = 24 * 1024 * 1024
# Starts a Python program without its sounds. A fixed text: the program's file is an argument, never part of it.
QUIET = '''import os, runpy, sys
try:
	import winsound
	winsound.Beep = winsound.PlaySound = winsound.MessageBeep = lambda *a, **k: None
except ImportError:
	pass
try:
	import wx
	wx.Bell = lambda *a, **k: None
except Exception:
	pass
path = sys.argv[1]
sys.argv = sys.argv[1:]
sys.path[0] = os.path.dirname(path)
runpy.run_path(path, run_name="__main__")
'''


# The tests a Python project brings, all of them. unittest alone passes over a function test_ that stands by itself, as models write them and pytest runs them: a program that left the year out of its dates had a test
# that would have said so, and "NO TESTS RAN" (inside NVDA, 2026-12-24). A fixed text: the files are arguments, never part of it. A function that wants something given to it needs pytest itself and is left out.
OWN = '''import importlib, inspect, os, sys, unittest
sys.path.insert(0, os.getcwd())
suite, loader = unittest.TestSuite(), unittest.defaultTestLoader
for name in sys.argv[1:]:
	folder, file = os.path.split(name)
	if folder and not os.path.isfile(os.path.join(folder, "__init__.py")):
		sys.path.insert(1, os.path.abspath(folder))
		module = file[:-3]
	else:
		module = name[:-3].replace("/", ".")
	try:
		found = importlib.import_module(module)
	except unittest.SkipTest:
		continue
	except Exception:
		suite.addTests(loader.loadTestsFromName(module))
		continue
	suite.addTests(loader.loadTestsFromModule(found))
	for one, does in list(vars(found).items()):
		if one.startswith("test") and inspect.isfunction(does) and does.__module__ == found.__name__ and not inspect.iscoroutinefunction(does) and all(
				given.default is not given.empty or given.kind in (given.VAR_POSITIONAL, given.VAR_KEYWORD) for given in inspect.signature(does).parameters.values()):
			suite.addTest(unittest.FunctionTestCase(does, description=module + "." + one))
sys.exit(not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful())
'''


class NotTried(Exception):
	"""Why a program is not tested here, as the end of a sentence."""


class Prover:
	"""The tests of one task. look(name): a program of this computer by its name, or None. work(): VisionClaw's work folder. framework(version): Windows' own C# compiler."""

	def __init__(self, look, work, framework, environ=None):
		self.look, self._work, self.framework = look, work, framework
		self.environ = environ if environ is not None else os.environ
		self.folder = self._driver = ""

	def __enter__(self):
		os.makedirs(self._work(), exist_ok=True)
		self.folder = tempfile.mkdtemp(prefix=PREFIX, dir=self._work())
		return self

	def __exit__(self, *_error):
		_away(self.folder)

	def _env(self, home=True):
		"""What a tested program finds as its surroundings: a made-up home folder, so that what it keeps in Documents or for its settings never lands in the user's real files. home=False: as it is, for the browser."""
		env = dict(psrun.childEnvironment(host.languageFolders() if host.LINUX else ()), PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1", PYTHONUNBUFFERED="1", VISIONCLAW_TRY="1")
		if home and host.LINUX:
			return self._here(env)
		if home:
			real = {name.upper(): value for name, value in env.items()}
			made = os.path.join(self.folder, "home")
			for name, place in (("USERPROFILE", ""), ("HOME", ""), ("APPDATA", r"AppData\Roaming"), ("LOCALAPPDATA", r"AppData\Local"), ("", "Documents"), ("", "Desktop"), ("", "Downloads")):
				os.makedirs(os.path.join(made, place), exist_ok=True)
				if name:
					env = {key: value for key, value in env.items() if key.upper() != name}
					env[name] = os.path.join(made, place).rstrip("\\")
			drive, rest = os.path.splitdrive(made)
			env.update(HOMEDRIVE=drive, HOMEPATH=rest)
			if real.get("APPDATA"):
				env.setdefault("PYTHONUSERBASE", os.path.join(real["APPDATA"], "Python"))  # the libraries installed for this user only
		return env

	def _here(self, env):
		"""The same on Linux: folders of its own, and neither the user's desktop nor its message bus or sound."""
		made = os.path.join(self.folder, "home")
		for place in ("Documents", "Desktop", "Downloads"):
			os.makedirs(os.path.join(made, place), exist_ok=True)
		# What a compiler already has for the user is found where it is.
		for name, place in (("CARGO_HOME", ".cargo"), ("RUSTUP_HOME", ".rustup"), ("GOPATH", "go"), ("NUGET_PACKAGES", ".nuget/packages")):
			real = env.get(name) or os.path.expanduser("~/" + place)
			if os.path.isdir(real):
				env[name] = real
		for name in [name for name in env if name in ("DISPLAY", "WAYLAND_DISPLAY", "WAYLAND_SOCKET", "XAUTHORITY", "DBUS_SESSION_BUS_ADDRESS", "AT_SPI_BUS_ADDRESS", "SESSION_MANAGER") or name.startswith("XDG_") and name.endswith("_HOME")]:
			del env[name]
		none = os.path.join(self.folder, "none")
		return dict(
			env, HOME=made, XDG_CONFIG_HOME=os.path.join(made, ".config"), XDG_DATA_HOME=os.path.join(made, ".local", "share"), XDG_CACHE_HOME=os.path.join(made, ".cache"), XDG_STATE_HOME=os.path.join(made, ".local", "state"),
			XDG_RUNTIME_DIR=self.folder, PULSE_SERVER="unix:" + none, PIPEWIRE_REMOTE=none, ALSA_CONFIG_PATH=none, SDL_AUDIODRIVER="dummy", CARGO_NET_OFFLINE="true", GOPROXY="off", GOFLAGS="-mod=mod", GOTOOLCHAIN="local")

	def driver(self, cancel=None):
		"""The driver's program, compiled once for this task. "" where Windows' compiler is not here or does not do it."""
		if host.LINUX:
			return (self.look("python3") or "") if all(host.program(name) for name in SERVERS) else ""
		if not self._driver:
			csc = self.framework("v4.0.30319")
			if not csc:
				return ""
			source, made = os.path.join(self.folder, "drive.cs"), os.path.join(self.folder, "drive.exe")
			shutil.copyfile(os.path.join(HERE, "drive.cs.txt"), source)
			parts = os.path.join(os.path.dirname(csc), "WPF")
			done = psrun.native(csc, [
				"/nologo", "/optimize+", "/codepage:65001", "/target:winexe", "/out:" + made, "/r:System.Web.Extensions.dll", "/r:Accessibility.dll", *("/r:" + os.path.join(parts, name + ".dll") for name in ("UIAutomationClient", "UIAutomationTypes", "WindowsBase")),
				source], cancel=cancel, timeout=60, cwd=self.folder)
			if not os.path.isfile(made):
				debuglog.log("build", f"The driver for tests did not compile: {str(done.out or done.err or '')[-400:]}")
				return ""
			self._driver = made
		return self._driver

	def browser(self, number=0):
		"""Edge, which every Windows of today has, or Chrome. number: on Linux, the one after so many others, or ""."""
		if host.LINUX:
			found = [path for path in map(host.program, ("chromium", "chromium-browser", "google-chrome-stable", "google-chrome", "brave", "vivaldi", "microsoft-edge-stable", "microsoft-edge")) if path]
			return found[number] if number < len(found) else ""
		for name in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
			for place in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
				path = os.path.join(self.environ.get(place) or "", name)
				if self.environ.get(place) and os.path.isfile(path):
					return path
		return ""

	def stage(self, folder, ident, project, finished="", name="new"):
		"""The program of a project, ready to be tried from a copy. finished: the .exe that was built. NotTried where it is not."""
		if ident in (languages.ANDROID, languages.IOS):
			raise NotTried("an app for a phone runs on the phone and not here")
		found = gooserun.find(folder, project=project)
		program = next((item for item in found if not gooserun.isBuilt(item.path)), None) if ident in (languages.PYTHON, languages.WEB, languages.NODE, languages.SHELL, "") else None
		if program is None and finished:
			program = gooserun.programOf(finished, folder)
		if program is None:
			raise NotTried("there is no program that can be started here")
		if program.kind == gooserun.SCRIPT:
			raise NotTried("a PowerShell script is only run after you were asked for it")
		texts = [accessible.read(path) for path in gooserun.sourcesOf(folder) if not gooserun.ours(path)]
		why = proving.notTried("\n".join(texts), quiet=ident == languages.PYTHON)
		if why:
			raise NotTried(why)
		target = os.path.join(self.folder, name)
		shutil.rmtree(target, ignore_errors=True)
		os.makedirs(target)
		if not trystart.copy(folder, target):
			raise NotTried("its files are too large to be copied for a test")
		path = os.path.join(target, os.path.relpath(program.path, folder))
		if host.LINUX and os.path.isfile(path) and os.path.basename(path) == building.START:
			done = psrun.native(host.program("bash"), [path, "--build"], timeout=OWN_SECONDS, cwd=target, env=self._env())
			if done.exit != 0:
				debuglog.log("build", f"The copy was not built: {str(done.err or done.out or done.problem or '')[-600:]}")
				raise NotTried("a copy of it could not be built for a test")
		if not os.path.isfile(path):
			# What was built is left out of the copy, and is put beside it.
			whole = os.path.dirname(finished) if finished and os.path.basename(os.path.dirname(finished)).lower() != building.DIST else ""
			place = os.path.join(target, "vc-built")
			if whole:
				shutil.copytree(whole, place)
				path = os.path.join(place, os.path.basename(finished))
			else:
				os.makedirs(place, exist_ok=True)
				path = shutil.copy2(program.path, place)
		return Stage(self, program, path, target, ident, "\n\n".join(texts))

	def own(self, folder, ident, cancel=None):
		"""The project's own tests, run with the test tool of its language in a copy: ((how many, how many failed), the last of what the tool wrote), or (None, "") where there are none or nothing could run them."""
		names = [os.path.relpath(path, folder).replace(os.sep, "/") for path in _files(folder)]
		tool = proving.ownTests(names)
		texts = "\n".join(accessible.read(path) for path in gooserun.sourcesOf(folder) if not gooserun.ours(path))
		if not tool or proving.notTried(texts, quiet=tool == "python") or tool == "rust" and building.runsMore(folder, languages.RUST):
			return None, ""
		target = os.path.join(self.folder, "own")
		shutil.rmtree(target, ignore_errors=True)
		os.makedirs(target)
		if not trystart.copy(folder, target):
			return None, ""
		mine = [name for name in names if re.search(r"(?:^|/)(?:test_[^/]*|[^/]*_test)\.py$", name)]
		runner = os.path.join(self.folder, "vc_own.py")
		with open(runner, "w", encoding="utf-8") as f:
			f.write(OWN)
		program, arguments = {
			"python": (self.look("python") or self.look("py"), [runner, *mine[:60]]), "go": (self.look("go"), ["test", "-v", "./..."]),
			"node": (self.look("node"), ["--test", "--test-reporter=tap"]), "rust": (self.look("cargo"), ["test", "--offline"])}[tool]
		if not program:
			return None, ""
		done = psrun.native(program, arguments, cancel=cancel, timeout=OWN_SECONDS, cwd=target, env=dict(self._env(), GOPROXY="off", GOFLAGS="-mod=mod", CARGO_TARGET_DIR=os.path.join(self.folder, "cargo")))
		said = "\n".join(str(part or "").strip() for part in (done.out, done.err) if str(part or "").strip()).replace(target + os.sep, "").replace(target, "")
		count = proving.ownRead(said)
		debuglog.log("build", f"The project's own tests: {count}, the tool ended with {done.exit} {done.ended or ''}.")
		return (count if count and count[0] else None), said


class Stage:
	"""One program ready to be tried. text: it asks and answers in text. there: what its window offers (proving.Window), None for text. source: its files as one text."""

	def __init__(self, prover, program, path, folder, ident, source):
		self.prover, self.program, self.path, self.folder, self.ident, self.source = prover, program, path, folder, ident, source
		self.text = program.kind in (gooserun.SAYS, gooserun.TYPED, gooserun.NODE)
		self.page = program.kind == gooserun.PAGE
		self.there = None

	def _command(self):
		ending = os.path.splitext(self.path)[1].lower()
		if ending in gooserun.PYTHON:
			quiet = os.path.join(self.prover.folder, "vc_quiet.py")
			with open(quiet, "w", encoding="utf-8") as f:
				f.write(QUIET)
			return [self.prover.look("python") or self.prover.look("py"), quiet, self.path]
		if ending in gooserun.JAVASCRIPT:
			return [self.prover.look("node"), self.path]
		return [host.program("bash"), self.path] if ending == ".sh" else [self.path]

	def comes(self, cancel=None):
		"""The program started once: "" where it comes up as it should, else the error, or NotTried where nothing in it can be worked. Fills there."""
		if self.text:
			command = self._command()
			if not command[0]:
				raise NotTried("what runs it is not on this computer")
			return ""
		report = self._drive([], cancel)
		wrong = proving.fault(report.get("errors"))
		if report.get("problem"):
			raise NotTried("it could not be started for a test")
		if wrong:
			return wrong
		looks = report.get("looks") or []
		if not looks:
			code = report.get("ended")
			if code:
				return f"it was over at once: {_signal(code)}" if host.LINUX and code < 0 else f"it was over at once, and Windows gave the number {code}"
			raise NotTried("no window of it came up where it was started for a test")
		self.there = proving.window(looks[0].get("things"))
		if not self.there.buttons:
			raise NotTried(proving.NOTHING_THERE)
		return ""

	def run(self, checks, cancel=None):
		"""What came of each check, in their order. A program that was over in the middle is started again for the rest."""
		if self.text:
			return [self._typed(check, cancel) for check in checks]
		found, left = [], list(checks)
		for _start in range(MOST_STARTS + len(checks) // 8):
			if not left:
				break
			steps, ends = proving.plan(left, self.there)
			got = proving.results(self._drive(steps, cancel), left, ends)
			reached = [item for item in got if item.reached]
			if not reached:
				break
			found += reached
			left = left[len(reached):]
		return found + [proving.Result(check, reached=False) for check in left]

	def _typed(self, check, cancel):
		command = self._command()
		text = "".join(line + "\n" for line in check["types"])
		done = psrun.native(command[0], command[1:], cancel=cancel, timeout=TEXT_SECONDS, cwd=self.folder, env=self.prover._env(), text=text)
		said = [line.strip() for line in gooserun.readable(str(done.out or "")).split("\n") if line.strip()]
		wrong = proving.fault(str(done.err or "") or str(done.out or ""), typed=True)
		if not wrong and done.exit is not None and done.exit & 0xFFFFFFFF >= 0xC0000000 and not done.ended:
			wrong = f"it crashed: {_signal(done.exit)}" if host.LINUX else f"it crashed, and Windows gave the number {done.exit & 0xFFFFFFFF:X}"
		return proving.Result(check, said, wrong, True, said)

	def _drive(self, steps, cancel):
		if self.page:
			return self._show(steps, cancel)
		driver = self.prover.driver(cancel)
		if not driver:
			raise NotTried("what works a window for a test could not be made here")
		plan, report = os.path.join(self.prover.folder, "plan.json"), os.path.join(self.prover.folder, "report.json")
		if os.path.isfile(report):
			os.remove(report)
		command = self._command()
		with open(plan, "w", encoding="utf-8") as f:
			json.dump(dict(
				{"program": command[0], "arguments": command[1:] if host.LINUX else subprocess.list2cmdline(command[1:]), "folder": os.path.dirname(self.path), "seconds": COMES_UP, "steps": steps},
				**({"programs": {name: host.program(name) for name in SERVERS}} if host.LINUX else {})), f)
		seconds = COMES_UP + 6 + 3 * len(steps) + (10 if host.LINUX else 0)
		done = psrun.native(driver, [DRIVE, plan, report] if host.LINUX else [plan, report, str(seconds)], cancel=cancel, timeout=seconds + 5, cwd=self.prover.folder, env=self.prover._env())
		try:
			with open(report, encoding="utf-8") as f:
				found = json.load(f)
		except (OSError, ValueError):
			debuglog.log("build", f"The driver for tests gave no report: it ended with {done.exit} {done.ended or ''}.")
			return {"problem": "no report"}
		debuglog.detail("build", f"The driver did {len(steps)} steps; the program ended with {found.get('ended')}; it reported: {str(found.get('errors') or '')[-600:]}")
		return found

	def _show(self, steps, cancel):
		browser = self.prover.browser()
		if not browser:
			raise NotTried("there is no Edge or Chrome on this computer to try a page in")
		report = self._showIn(browser, steps, cancel)
		other = self.prover.browser(1) if host.LINUX and report.get("problem") else ""
		return self._showIn(other, steps, cancel) if other else report

	def _showIn(self, browser, steps, cancel):
		with open(os.path.join(HERE, "drivepage.js.txt"), encoding="utf-8") as f:
			script = f.read()
		text = accessible.read(self.path)
		# On one line and as base64: so no word of the plan can end the script, and every line of the page keeps its number, which an error names.
		script = script.replace('/*PLAN*/{ "steps": [] }', json.dumps({"steps": steps}))
		script = "<script>(0,eval)(new TextDecoder().decode(Uint8Array.from(atob('" + base64.b64encode(script.encode("utf-8")).decode("ascii") + "'),function(c){return c.charCodeAt(0)})))</script>"
		at = re.search(r"<head[^>]*>|<html[^>]*>|<!doctype[^>]*>", text, re.IGNORECASE)
		page = os.path.join(os.path.dirname(self.path), "vc-try.html")
		with open(page, "w", encoding="utf-8") as f:
			f.write(text[:at.end()] + script + text[at.end():] if at else script + text)
		profile = os.path.join(self.prover.folder, "browser" if not host.LINUX else "browser-" + os.path.basename(browser))
		done = psrun.native(browser, [
			"--headless=new", "--dump-dom", "--virtual-time-budget=120000", "--user-data-dir=" + profile, "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-sync", "--disable-background-networking",
			"--disable-component-update", "--mute-audio", "--disable-gpu", "--host-resolver-rules=MAP * ~NOTFOUND", ("file://" if host.LINUX else "file:///") + page.replace(os.sep, "/").replace("%", "%25").replace("#", "%23").replace(" ", "%20")],
			cancel=cancel, timeout=PAGE_SECONDS, cwd=self.folder, env=self.prover._env(home=False), maxOutput=MAX_REPORT)
		found = re.search(r"id=\"visionclaw-report\">([A-Za-z0-9+/=]+)<", str(done.out or ""))
		if not found:
			debuglog.log("build", f"The page gave no report: the browser ended with {done.exit} {done.ended or ''}. {str(done.err or '')[-600:]}")
			return {"problem": "no report"}
		return json.loads(base64.b64decode(found.group(1)).decode("utf-8", "replace"))


def _signal(code):
	try:
		return signal.strsignal(-code) or f"signal {-code}"
	except ValueError:
		return f"signal {-code}"


def _files(folder):
	for at, folders, names in os.walk(folder):
		folders[:] = [name for name in folders if name.lower() not in ("node_modules", ".git", "dist", "build", "target", "venv", ".venv", "__pycache__", "attached")]
		for name in names:
			yield os.path.join(at, name)


def _away(folder):
	"""A folder of a test deleted: a browser lets go of its files a moment after it ended."""
	import time
	for _again in range(20):
		if not folder or not os.path.isdir(folder):
			return
		shutil.rmtree(folder, ignore_errors=True)
		time.sleep(0.1)


def clean(work):
	"""What NVDA's end cut short left behind."""
	if os.path.isdir(work):
		for name in os.listdir(work):
			if name.startswith(PREFIX):
				_away(os.path.join(work, name))
