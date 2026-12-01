# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The runner of PowerShell (psrun.py), with Windows PowerShell on this computer.

EVERY SCRIPT THAT RUNS HERE ONLY LOOKS OR WAITS: the date, the version, text written out, an error on purpose,
exit numbers, a wait that is ended, a child PowerShell that only sleeps. One script would write a file, and it
is run only as "what would it do", which writes nothing; the test checks that the file was not made. Nothing
is installed, nothing runs as administrator, and nothing outside the test's own temporary folder is touched.
Skipped with a clear message where Windows PowerShell is not on the computer.

  python tests/test_psrun.py
"""
import ctypes
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from ctypes import wintypes

import harness  # noqa: F401
from visionClaw import psrun

BASE = tempfile.mkdtemp(prefix="visionclaw-psrun-")
SLEEPER = "'-NoProfile','-NonInteractive','-Command','Start-Sleep {seconds}'"


def check(condition, message):
	if not condition:
		raise AssertionError(message)


def alive(pid):
	"""Whether a process of this number is there, asked of Windows' own tasklist, which only looks."""
	found = subprocess.run(
		["tasklist", "/FI", f"PID eq {int(pid)}", "/NH", "/FO", "CSV"], capture_output=True, text=True,
		creationflags=psrun.CREATE_NO_WINDOW)
	return f'"{int(pid)}"' in found.stdout


def windows():
	"""The top-level windows that can be seen now: {window: (process number, class name)}. Looking only."""
	user32 = ctypes.WinDLL("user32", use_last_error=True)
	found = {}
	kind = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

	def each(window, _more):
		if user32.IsWindowVisible(window):
			pid = wintypes.DWORD(0)
			user32.GetWindowThreadProcessId(window, ctypes.byref(pid))
			name = ctypes.create_unicode_buffer(256)
			user32.GetClassNameW(window, name, 256)
			found[window] = (pid.value, name.value)
		return True

	user32.EnumWindows(kind(each), 0)
	return found


def testPlainCode():
	"""What needs no PowerShell: the child's environment, VisionClaw's own record lines, the starter."""
	env = psrun.childEnvironment(
		[r"C:\VisionClawTools"], base={"Path": r"C:\A;C:\B", "PSExecutionPolicyPreference": "Bypass", "X": "1"},
		registry=[r"C:\B", r"C:\C"])
	check("PSExecutionPolicyPreference" not in env, "a script policy handed down by the parent is not passed on")
	check(env["VISIONCLAW"] == "1" and env["X"] == "1", "the child's environment is the parent's, with VISIONCLAW=1")
	check(env["Path"] == r"C:\A;C:\B;C:\C;C:\VisionClawTools", f"PATH has folders added and none taken away: {env['Path']}")
	check('"' not in psrun.STARTER and len(psrun.STARTER) < 400, "the starter is one short line without a double quote")
	for word in ("-EncodedCommand", "-ExecutionPolicy", "-enc ", "-File"):
		check(word.lower() not in psrun.STARTER.lower(), f"the starter has no {word}")
	check(psrun.RUN_PROGRAM.isascii() and psrun.SUPERVISE_PROGRAM.isascii(), "VisionClaw's own programs are plain ASCII")
	done = psrun.Done()
	done.out = "first\r\nM E {\"message\": \"went wrong\"}\r\nM W {\"text\": \"careful\"}\r\nM N {\"text\": \"tool said\"}\r\nM what\r\nM X {\"errors\": 1, \"stopped\": false, \"native\": 2}\r\nlast"
	psrun._records(done, "M")
	check(done.out == "first\r\nM what\r\nlast", f"record lines are taken out and other lines stay: {done.out!r}")
	check(done.errors == [{"message": "went wrong"}] and done.warnings == ["careful"] and done.native == ["tool said"], "the records are sorted")
	check(done.finished and done.nativeExit == 2 and not done.worked, "the end is seen, and an error means it did not work")
	try:
		psrun._input("pr\u00f6gram", "x")
		raise AssertionError("a program that is not ASCII must be refused")
	except ValueError:
		pass
	check(psrun._input("abc", "\u00e4") == b"0000000003abc\xc3\xa4", "the input is the length, the program and the payload")
	check(not psrun.ELEVATED_BUILT, "nothing starts anything as administrator")
	for state, word in (
			({"on": True, "admin": 0, "user": 3, "asks": False}, "will not ask you again"),
			({"on": True, "admin": 5, "user": 3, "asks": True}, "whether to allow it"),
			({"on": True, "admin": 1, "user": 3, "asks": True}, "name and password"),
			({"on": False, "admin": 5, "user": 3, "asks": False}, "will not ask you again")):
		check(word in psrun.uacWords(state), f"what Windows will do is said for {state}")
	print("  plain code: the environment, the starter, the record lines, what Windows would ask")


def testRuns():
	"""Harmless runs: what comes back, errors, exit numbers, text that is not ASCII, the computer's own policy."""
	done = psrun.run("Get-Date -Format yyyy")
	check(done.worked and done.finished and done.exit == 0 and done.out.strip() == time.strftime("%Y"), f"the year came back: {done.out!r}")
	done = psrun.run("$PSVersionTable.PSVersion.Major; 'gr\u00fc\u00dfe \u4e2d\u6587 \U0001F600'")
	check(done.out.split("\r\n")[1] == "gr\u00fc\u00dfe \u4e2d\u6587 \U0001F600", f"text that is not ASCII goes in and comes back the same: {done.out!r}")
	done = psrun.run("Get-Item C:\\visionclaw-no-such-thing; 'after'")
	check(done.exit == 0 and not done.worked and done.finished, "the exit number is 0 after an error that did not stop it, and it did not work")
	check(len(done.errors) == 1 and "does not exist" in done.errors[0]["message"] and done.errors[0]["command"] == "Get-Item", f"the error is a record: {done.errors}")
	check(done.out.strip() == "after", "what it wrote after the error is there")
	done = psrun.run("'before'; throw 'stop here'; 'never'")
	check(done.exit == 1 and done.stopped and done.errors[0]["message"] == "stop here" and "never" not in done.out, "a throw ends it with 1")
	done = psrun.run("'x'; exit 7")
	check(done.exit == 7 and not done.finished and not done.worked and done.out.strip() == "x", "its own exit number comes back")
	done = psrun.run("'a' ||| 'b'; 'never'")
	check(not done.worked and done.errors and "never" not in done.out, "a script that does not parse runs none of itself")
	done = psrun.run("Write-Warning 'careful'; Write-Host 'host'; Write-Output 'out'")
	check(done.warnings == ["careful"] and done.out.split() == ["host", "out"] and done.worked, f"a warning is a record, not an error: {done.out!r}")
	done = psrun.run("(Get-ExecutionPolicy -Scope Process).ToString(); Get-Variable vc* | ForEach-Object Name; 'end'", env=psrun.childEnvironment(
		base=dict(os.environ, PSExecutionPolicyPreference="Bypass")))
	check(done.out.split() == ["Undefined", "end"], f"the child gets no policy from its parent and cannot see VisionClaw's own names: {done.out!r}")
	done = psrun.run("'plain ' + (2 + 3)", way=psrun.PLAIN)
	check(done.out.strip() == "plain 5" and done.exit == 0 and done.way == psrun.PLAIN, "the other plain way runs a short script written out")
	check(psrun.run("x" * (psrun.PLAIN_MOST + 1), way=psrun.PLAIN).ended == psrun.NO_START, "a long script is not written out after -Command")
	done = psrun.program("[Console]::Out.Write($VCPayload.Length)", "payl\u00f6ad")
	check(done.out == "7" and done.exit == 0, "one of VisionClaw's own programs gets its payload as data")
	print("  runs: output, an error record with exit 0, throw, exit 7, a parse error, a warning, UTF-8, the computer's own policy")


def testNative():
	whoami = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "whoami.exe")
	done = psrun.native(whoami)
	check(done.exit == 0 and "\\" in done.out and done.worked, f"a program by its full path with no shell: {done.out!r}")
	check(psrun.native("whoami").ended == psrun.NO_START, "a program is run by its full path only")
	print("  a program by its full path, with a list of arguments and no shell")


def testEnding():
	"""Ended by its time, by a stop, and for writing too much; and nothing it started is left."""
	started = time.monotonic()
	done = psrun.run("'start'; Start-Sleep 60; 'never'", timeout=1)
	check(done.ended == psrun.TIMED_OUT and time.monotonic() - started < 6 and "start" in done.out and "never" not in done.out, f"ended when its time was up: {done.ended}")
	stop = threading.Event()
	threading.Timer(3.0, stop.set).start()
	started = time.monotonic()
	done = psrun.run(
		f"$p = Start-Process -FilePath powershell.exe -ArgumentList {SLEEPER.format(seconds=120)} -NoNewWindow -PassThru; \"child $($p.Id)\"; Start-Sleep 120",
		cancel=stop, timeout=60)
	took = time.monotonic() - started
	check(done.ended == psrun.STOPPED and took < 10, f"stopped {took:.1f} seconds after it began")
	pid = int(done.out.split("child ")[1].split()[0])
	time.sleep(0.5)
	check(not alive(pid), "what the script started was ended with it: nothing is left running")
	done = psrun.run("1..100000 | ForEach-Object { 'x' * 100 }", maxOutput=100000)
	check(done.ended == psrun.TOO_MUCH and 100000 <= len(done.out) <= 110000, f"ended for writing too much: {len(done.out)}")
	# A script that ends by itself: what it started is ended too, unless the user was told that a program is started.
	script = f"$p = Start-Process -FilePath powershell.exe -ArgumentList {SLEEPER.format(seconds=4)} -NoNewWindow -PassThru; \"child $($p.Id)\""
	done = psrun.run(script)
	time.sleep(0.5)
	check(done.worked and not alive(int(done.out.split("child ")[1].split()[0])), "after a script that ended by itself nothing it started is left")
	done = psrun.run(script, keepStarted=True)
	pid = int(done.out.split("child ")[1].split()[0])
	check(done.worked and done.left and alive(pid), "a program the user was told about is left open")
	for _wait in range(40):
		if not alive(pid):
			break
		time.sleep(0.25)
	check(not alive(pid), "the sleeping child ended by itself")
	print(f"  ended by its time, by a stop after {took:.1f} s with nothing left running, and for writing too much")


def testNoWindow():
	"""No window and no console appears while a script runs."""
	before = windows()
	seen = {}
	watching = threading.Event()

	def watch():
		while not watching.is_set():
			seen.update(windows())
			time.sleep(0.02)

	thread = threading.Thread(target=watch, daemon=True)
	thread.start()
	done = psrun.run("\"pid $PID\"; whoami.exe | Out-Null; Start-Sleep -Milliseconds 1200; 'end'")
	watching.set()
	thread.join(2)
	pid = int(done.out.split("pid ")[1].split()[0])
	new = {window: what for window, what in seen.items() if window not in before}
	check(not [what for what in new.values() if what[0] == pid], "the child showed no window")
	check(not [what for what in new.values() if what[1] in ("ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS", "PseudoConsoleWindow")], f"no console window appeared: {new}")
	print("  no window of the child and no console window appeared")


def testWhatIf():
	"""What a file-writing script would do is asked of PowerShell, and nothing is written."""
	target = os.path.join(BASE, "never.txt")
	done = psrun.run(f"Set-Content -Path '{target}' -Value 'x'; 'end'", whatIf=True)
	check(not os.path.exists(target), "asked what it would do, the script wrote nothing")
	check("What if" in done.out and "never.txt" in done.out and "end" in done.out, f"PowerShell said what it would do: {done.out!r}")
	print("  \"what would it do\": PowerShell said so and wrote nothing")


def testSupervised():
	"""The design for an elevated step, shown WITHOUT administrator rights: a child that gets none of VisionClaw's
	pipes, is read over a named pipe, and ends itself and what it started when it is told to with one byte."""
	done = psrun.supervised("Get-Date -Format yyyy; 'gr\u00fc\u00dfe'; Get-Variable vc*, b, h, c, o -ErrorAction SilentlyContinue | ForEach-Object Name")
	check(done.worked and done.exit == 0 and done.out.split() == [time.strftime("%Y"), "gr\u00fc\u00dfe"], f"read over the pipe, and its own names are hidden: {done.out!r}")
	check(done.seconds < 10, f"a script that finished ended the child at once: {done.seconds:.1f} s")
	done = psrun.supervised("Get-Item C:\\visionclaw-no-such-thing; 'after'")
	check(not done.worked and done.finished and len(done.errors) == 1 and done.out.strip() == "after", "errors come over the pipe as records")
	started = time.monotonic()
	done = psrun.supervised("'start'; Start-Sleep 60; 'never'", timeout=2)
	check(done.ended == psrun.TIMED_OUT and done.exit == psrun.EXIT_TIME and time.monotonic() - started < 8, f"the child's own clock ended it: exit {done.exit}")
	stop = threading.Event()
	threading.Timer(3.0, stop.set).start()
	started = time.monotonic()
	done = psrun.supervised(
		f"$p = Start-Process -FilePath powershell.exe -ArgumentList {SLEEPER.format(seconds=120)} -NoNewWindow -PassThru; \"child $($p.Id)\"; Start-Sleep 120",
		cancel=stop, timeout=60)
	took = time.monotonic() - started
	check(done.ended == psrun.STOPPED and done.exit == psrun.EXIT_STOPPED and took < 10, f"one byte ended it: exit {done.exit} after {took:.1f} s")
	time.sleep(0.5)
	check(not alive(int(done.out.split("child ")[1].split()[0])), "the child ended what it had started itself")
	done = psrun.supervised("'must not run'", sha="0" * 64)
	check(done.exit == psrun.EXIT_WRONG and done.ended == psrun.NO_START and not done.out, "handed something other than what was said yes to, the child runs nothing")
	state = psrun.uac()
	check(set(state) == {"on", "admin", "user", "asks"} and psrun.uacWords(state), "what Windows would ask is read from this computer")
	print(f"  supervised, without administrator rights: read over a pipe, ended by its own clock, by one byte in {took:.1f} s, and not at all with a wrong checksum")
	print(f"    on this computer: {psrun.uacWords(state)}")


def main():
	print("The runner of PowerShell")
	testPlainCode()
	if psrun.powershellPath() is None:
		print("  SKIPPED: Windows PowerShell is not on this computer, so nothing could be run.")
		print("OK")
		return
	try:
		check(psrun.Job().ok, "Windows gives a job object")
		testRuns()
		testNative()
		testEnding()
		testNoWindow()
		testWhatIf()
		testSupervised()
	finally:
		shutil.rmtree(BASE, ignore_errors=True)
	print("OK")


if __name__ == "__main__":
	sys.exit(main())
