# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - running Windows PowerShell, and a program with a list of arguments, as a child process: no
# window, no console, no change of the keyboard focus; what it writes is read while it runs; it is ended, with
# everything it started, when the request is stopped, when its time is up, or when it writes too much.
# (docs/skillschain.md, Part 02, section 1.) Nothing here decides whether a script may run: that is the checker
# (claw/pscheck.py) and the user's yes (powershelltools.py). This file only runs what it is handed.
#
# How a script reaches PowerShell (decided in Phase 0 of the plan, measured on the owner's computer):
#   powershell.exe -NoProfile -NonInteractive -Command <STARTER>
# STARTER is one short, fixed, readable line owned by VisionClaw. It reads standard input as UTF-8 and runs the
# fixed program it finds there (VisionClaw's own text, never a model's); what follows the program is handed to it
# as plain data in a variable. A script to be run is such data: it is never part of the command line and never
# spliced into VisionClaw's own text. Never -EncodedCommand, never a script file, never -ExecutionPolicy, and
# the child does not take a script policy from its parent either: it gets the computer's own.
#
# Windows itself, read on 2026-11-20, nothing written from memory:
# - Job objects, Microsoft Learn: CreateJobObjectW, AssignProcessToJobObject ("If a process is associated with a
#   job, all child processes it creates are associated with that job by default"; nested jobs since Windows 8),
#   SetInformationJobObject (JobObjectExtendedLimitInformation is 9), TerminateJobObject ("It is not possible for
#   any of the processes associated with the job to postpone or handle the termination"), the structures
#   JOBOBJECT_BASIC_LIMIT_INFORMATION and JOBOBJECT_EXTENDED_LIMIT_INFORMATION
#   (JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE is 0x00002000: "Causes all processes associated with the job to terminate
#   when the last handle to the job is closed"). IO_COUNTERS and the functions' arguments were compared with
#   winnt.h and jobapi2.h of the Windows SDK 10.0.26100.0 on the owner's computer.
# - "Process Creation Flags", Microsoft Learn: CREATE_NO_WINDOW is 0x08000000, "The process is a console
#   application that is being run without a console window."
# - PeekNamedPipe, namedpipeapi.h of the same SDK: it also takes the read end of an anonymous pipe, and says how
#   much can be read without waiting. So reading never blocks, and no thread is left waiting on a pipe that
#   something the script started still holds open.
# - "File System Redirector", Microsoft Learn: "32-bit applications can access the native system directory by
#   substituting %windir%\Sysnative for %windir%\System32." An NVDA of 32 bits gets the PowerShell of 64 bits.
# - Error numbers from winerror.h of the same SDK.
# Read the pages again before changing a structure or a number.
#
# No NVDA dependencies: tests use it with plain Python.

import ctypes
import json
import os
import secrets
import subprocess
import threading
import time
from ctypes import wintypes

from .claw import debuglog, host

if not host.LINUX:
	import msvcrt

CREATE_NO_WINDOW = 0x08000000
# How a child is started so that it can be ended with everything it starts: without a console window, and then put into a
# job; on Linux in a session of its own, which gives it a process group of its own.
START = {"start_new_session": True} if host.LINUX else {"creationflags": CREATE_NO_WINDOW}

# How long a script may run, in seconds: the choices of the setting, and what is used when nothing is chosen.
TIMEOUTS = (30, 60, 120, 300)
TIMEOUT = 60
# How much a script may write before it is ended, in bytes.
MAX_OUTPUT = 2 * 1024 * 1024
# How often the request's stop and the clock are looked at, in seconds. The project's rule: no wait ignores a stop.
TICK = 0.05
# After the child has ended: how long output is still read from something it started that holds the pipe open.
GRACE = 0.6
# After a child was ended: how long it is waited for to be gone.
GONE = 5.0
# How long a script may be to be written out after -Command, the other plain way (D19), in characters.
PLAIN_MOST = 2000

# How a run ended, where it did not end by itself.
STOPPED = "stopped"          # the request was stopped
TIMED_OUT = "timeout"        # its time was up
TOO_MUCH = "too-much"        # it wrote more than MAX_OUTPUT
NO_START = "no-start"        # Windows did not start it
SECURITY = "security"        # Windows security did not let it start
NO_JOB = "no-job"            # it could not be put where it can be ended, so nothing was handed to it

# The two plain ways a script is passed (D19): on standard input behind the starter, or written out after -Command.
STDIN, PLAIN = "stdin", "plain"

# Windows' error numbers that mean Windows security refused to start a program (winerror.h): access denied, the
# file contains a virus or unwanted software, it was deleted for that, and a policy of the computer forbids it.
ERROR_ACCESS_DENIED = 5
ERROR_VIRUS_INFECTED = 225
ERROR_VIRUS_DELETED = 226
ERROR_ACCESS_DISABLED_BY_POLICY = 1260
SECURITY_ERRORS = (ERROR_ACCESS_DENIED, ERROR_VIRUS_INFECTED, ERROR_VIRUS_DELETED, ERROR_ACCESS_DISABLED_BY_POLICY)

# The one line after -Command. It holds no double quote, so that Windows hands it over as it is. It reads all of
# standard input as UTF-8, makes what PowerShell writes UTF-8 without a mark at its start, takes the first ten
# characters as the length of VisionClaw's program, keeps what follows the program as data, and runs the program.
STARTER = (
	"$i=New-Object IO.StreamReader([Console]::OpenStandardInput(),(New-Object Text.UTF8Encoding $false));"
	"$t=$i.ReadToEnd();$u=New-Object Text.UTF8Encoding $false;[Console]::OutputEncoding=$u;$OutputEncoding=$u;"
	"$n=[int]$t.Substring(0,10);$VCPayload=$t.Substring(10+$n);& ([scriptblock]::Create($t.Substring(10,$n)))"
)

# VisionClaw's program that runs a script. The script is data: the first line of the payload is this run's
# settings as JSON, the rest is the script, which is parsed whole before any of it runs. What the script writes
# goes to standard output as it comes. An error, a warning and the end are each one line that begins with this
# run's marker, a random word the script cannot know: PowerShell's own way of printing errors is not relied on,
# and the exit code alone never says that all went well.
# Its own names are private to its scope, so the script, which runs one scope further in, cannot read them.
# Modules are looked for where the checker looked (claw/pscheck.py): those that came with Windows and those in
# Program Files, not the user's own folder, so that a command means at the run what it meant at the check.
RUN_PROGRAM = r"""
$ErrorActionPreference = 'Continue'
$ProgressPreference = 'SilentlyContinue'
$env:PSModulePath = (Join-Path $PSHOME 'Modules') + ';' + (Join-Path $env:ProgramFiles 'WindowsPowerShell\Modules')
$private:vcCut = $VCPayload.IndexOf([char]10)
$private:vcSet = ConvertFrom-Json $VCPayload.Substring(0, $vcCut)
$private:vcText = $VCPayload.Substring($vcCut + 1)
$private:vcMark = [string]$vcSet.marker
$private:vcOut = [Console]::Out
if (Test-Path variable:global:VCWriter) { $vcOut = $global:VCWriter }
Remove-Variable -Name t, i, u, n, VCPayload, VCWriter -Scope Global -ErrorAction SilentlyContinue
$private:vcHeld = New-Object System.Collections.ArrayList
$private:vcErrors = 0
$private:vcStopped = $false
$private:vcShow = { param($held, $out) if ($held.Count) { $out.Write(($held | Out-String -Width 250)); $held.Clear() } }
$private:vcFacts = { param($e, $stopped)
	$where = $e.InvocationInfo
	@{ message = [string]$e.Exception.Message; category = [string]$e.CategoryInfo.Category
		id = [string]$e.FullyQualifiedErrorId; target = [string]$e.TargetObject
		command = $(if ($where -and $where.MyCommand) { [string]$where.MyCommand.Name } else { '' })
		line = $(if ($where) { [int]$where.ScriptLineNumber } else { 0 }); stopped = [bool]$stopped }
}
if ($vcSet.whatIf) { $WhatIfPreference = $true }
$global:LASTEXITCODE = $null
try {
	$private:vcBlock = [scriptblock]::Create($vcText)
	& $vcBlock *>&1 | ForEach-Object {
		if ($_ -is [System.Management.Automation.ErrorRecord]) {
			& $vcShow $vcHeld $vcOut
			if ($_.FullyQualifiedErrorId -eq 'NativeCommandError' -or $_.FullyQualifiedErrorId -eq 'NativeCommandErrorMessage') {
				$vcOut.WriteLine($vcMark + ' N ' + (ConvertTo-Json -Compress -InputObject @{ text = [string]$_.Exception.Message }))
			} else {
				$vcErrors++
				$vcOut.WriteLine($vcMark + ' E ' + (ConvertTo-Json -Compress -InputObject (& $vcFacts $_ $false)))
			}
		} elseif ($_ -is [System.Management.Automation.WarningRecord]) {
			& $vcShow $vcHeld $vcOut
			$vcOut.WriteLine($vcMark + ' W ' + (ConvertTo-Json -Compress -InputObject @{ text = [string]$_.Message }))
		} elseif ($_ -is [System.Management.Automation.VerboseRecord]) {
			& $vcShow $vcHeld $vcOut
			$vcOut.WriteLine('VERBOSE: ' + [string]$_.Message)
		} elseif ($_ -is [System.Management.Automation.DebugRecord]) {
			& $vcShow $vcHeld $vcOut
			$vcOut.WriteLine('DEBUG: ' + [string]$_.Message)
		} elseif ($_ -is [System.Management.Automation.InformationRecord]) {
			& $vcShow $vcHeld $vcOut
			$vcOut.WriteLine([string]$_)
		} elseif ($_ -is [string]) {
			& $vcShow $vcHeld $vcOut
			$vcOut.WriteLine($_)
		} else {
			[void]$vcHeld.Add($_)
			if ($vcHeld.Count -ge 200) { & $vcShow $vcHeld $vcOut }
		}
	}
} catch {
	$vcErrors++
	$vcStopped = $true
	& $vcShow $vcHeld $vcOut
	$vcOut.WriteLine($vcMark + ' E ' + (ConvertTo-Json -Compress -InputObject (& $vcFacts $_ $true)))
}
& $vcShow $vcHeld $vcOut
$private:vcCode = $global:LASTEXITCODE
$vcOut.WriteLine($vcMark + ' X ' + (ConvertTo-Json -Compress -InputObject @{ errors = $vcErrors; stopped = $vcStopped; native = $vcCode }))
$vcOut.Flush()
$private:vcExit = 0
if ($vcStopped) { $vcExit = 1 }
if ($vcSupervised) { [void]$vcApi::TerminateJobObject($vcJob, $vcExit) }
exit $vcExit
"""

# On Linux a process group does what the job object does here (onlinux/runner.py).
_k32 = None if host.LINUX else ctypes.WinDLL("kernel32", use_last_error=True)


# --- The job object: what ends a child and everything it started ---

class _BasicLimit(ctypes.Structure):
	# JOBOBJECT_BASIC_LIMIT_INFORMATION, as Microsoft Learn gives it.
	_fields_ = [
		("PerProcessUserTimeLimit", ctypes.c_longlong),
		("PerJobUserTimeLimit", ctypes.c_longlong),
		("LimitFlags", wintypes.DWORD),
		("MinimumWorkingSetSize", ctypes.c_size_t),
		("MaximumWorkingSetSize", ctypes.c_size_t),
		("ActiveProcessLimit", wintypes.DWORD),
		("Affinity", ctypes.c_size_t),
		("PriorityClass", wintypes.DWORD),
		("SchedulingClass", wintypes.DWORD),
	]


class _IoCounters(ctypes.Structure):
	# IO_COUNTERS, from winnt.h.
	_fields_ = [
		("ReadOperationCount", ctypes.c_ulonglong),
		("WriteOperationCount", ctypes.c_ulonglong),
		("OtherOperationCount", ctypes.c_ulonglong),
		("ReadTransferCount", ctypes.c_ulonglong),
		("WriteTransferCount", ctypes.c_ulonglong),
		("OtherTransferCount", ctypes.c_ulonglong),
	]


class _ExtendedLimit(ctypes.Structure):
	# JOBOBJECT_EXTENDED_LIMIT_INFORMATION, as Microsoft Learn gives it.
	_fields_ = [
		("BasicLimitInformation", _BasicLimit),
		("IoInfo", _IoCounters),
		("ProcessMemoryLimit", ctypes.c_size_t),
		("JobMemoryLimit", ctypes.c_size_t),
		("PeakProcessMemoryUsed", ctypes.c_size_t),
		("PeakJobMemoryUsed", ctypes.c_size_t),
	]


_JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
_JobObjectExtendedLimitInformation = 9

if not host.LINUX:
	_k32.CreateJobObjectW.restype = wintypes.HANDLE
	_k32.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
	_k32.SetInformationJobObject.restype = wintypes.BOOL
	_k32.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
	_k32.AssignProcessToJobObject.restype = wintypes.BOOL
	_k32.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
	_k32.TerminateJobObject.restype = wintypes.BOOL
	_k32.TerminateJobObject.argtypes = (wintypes.HANDLE, wintypes.UINT)
	_k32.CloseHandle.restype = wintypes.BOOL
	_k32.CloseHandle.argtypes = (wintypes.HANDLE,)
	_k32.PeekNamedPipe.restype = wintypes.BOOL
	_k32.PeekNamedPipe.argtypes = (
		wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD),
		ctypes.POINTER(wintypes.DWORD))


class Job:
	"""A job object of Windows. A child put into it, and everything that child starts from then on, is ended
	together: by end(), and by Windows itself when VisionClaw goes away while the job is still held."""

	def __init__(self):
		self.handle = _k32.CreateJobObjectW(None, None)
		self.ok = bool(self.handle) and self._limit(_JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE)

	def _limit(self, flags):
		info = _ExtendedLimit()
		info.BasicLimitInformation.LimitFlags = flags
		return bool(_k32.SetInformationJobObject(
			self.handle, _JobObjectExtendedLimitInformation, ctypes.byref(info), ctypes.sizeof(info)))

	def assign(self, processHandle):
		"""Put a process into the job. False where Windows refuses: then the process must not be given work."""
		return bool(self.ok and _k32.AssignProcessToJobObject(self.handle, int(processHandle)))

	def end(self, code=1):
		"""End every process in the job, at once. They cannot put it off."""
		return bool(self.handle and _k32.TerminateJobObject(self.handle, code))

	def release(self):
		"""Let what is in the job live on when the job is closed: for a program the user was told is started."""
		return bool(self.handle and self._limit(0))

	def close(self):
		if self.handle:
			_k32.CloseHandle(self.handle)
			self.handle = None


def _handleOf(process):
	"""What a job is given to know a child by: its handle, or on Linux the child itself."""
	return process if host.LINUX else process._handle


if host.LINUX:
	from .onlinux.runner import Job  # noqa: F811


# --- What a run gives back ---

class Done:
	"""How a run went. out: what it wrote to standard output, as text, without VisionClaw's own record lines.
	err: what arrived on standard error. errors: the error records, each a dictionary (message, category, id,
	target, command, line, stopped). warnings: the warnings, as texts. native: what a program the script ran wrote
	to its error output, as texts; that is not always an error. exit: the number the process ended with, or None.
	ended: "" where it ended by itself, else one of STOPPED, TIMED_OUT, TOO_MUCH, NO_START, SECURITY, NO_JOB.
	finished: VisionClaw's program reached its end and said so; without it the script left by its own exit, or was
	ended. nativeExit: the number the last program the script ran ended with, or None. way: how it was passed.
	problem: what Windows said where it did not start. left: whether something the script started was let live."""

	__slots__ = (
		"out", "err", "errors", "warnings", "native", "exit", "ended", "finished", "stopped", "nativeExit",
		"seconds", "way", "problem", "winerror", "left")

	def __init__(self):
		self.out, self.err = "", ""
		self.errors, self.warnings, self.native = [], [], []
		self.exit, self.ended, self.finished, self.stopped, self.nativeExit = None, "", False, False, None
		self.seconds, self.way, self.problem, self.winerror, self.left = 0.0, STDIN, "", 0, False

	@property
	def worked(self):
		"""It ended by itself, nothing reported an error, and no program it ran ended with a number that is not 0.
		The exit number alone never says this: it is 0 after an error that did not stop the script."""
		if self.ended or self.errors:
			return False
		if self.finished:
			return self.nativeExit in (None, 0)
		return self.exit == 0

	def facts(self):
		"""Plain facts for plain code, as a dictionary: for a tool's Result and for the history."""
		return {
			"exit": self.exit, "ended": self.ended, "finished": self.finished, "worked": self.worked,
			"errors": list(self.errors), "warnings": list(self.warnings), "native": list(self.native),
			"nativeExit": self.nativeExit, "seconds": round(self.seconds, 2), "way": self.way,
			"outputChars": len(self.out), "left": self.left,
		}


def powershellPath():
	"""Windows PowerShell's own program by its full path, never looked for on PATH; the one of 64 bits also from a
	program of 32 bits. None where it is not there, and on Linux, where VisionClaw does nothing with PowerShell."""
	if host.LINUX:
		return None
	root = os.environ.get("SystemRoot") or os.environ.get("windir") or r"C:\Windows"
	for part in ("Sysnative", "System32"):
		path = os.path.join(root, part, "WindowsPowerShell", "v1.0", "powershell.exe")
		if os.path.isfile(path):
			return path
	return None


def registryPath():
	"""The folders of the computer's and the user's PATH as the registry has them now, expanded. A program that was
	started earlier, as NVDA was, does not have what was added since. On Linux the folders NixOS keeps programs in."""
	if host.LINUX:
		from .onlinux import runner
		return runner.folders()
	import winreg
	found = []
	for root, key in (
			(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
			(winreg.HKEY_CURRENT_USER, "Environment")):
		try:
			with winreg.OpenKey(root, key) as opened:
				value, _kind = winreg.QueryValueEx(opened, "Path")
			found.extend(part for part in winreg.ExpandEnvironmentStrings(str(value)).split(os.pathsep) if part.strip())
		except OSError:
			continue
	return found


def childEnvironment(folders=(), base=None, registry=None):
	"""The environment a child gets: the parent's, with VISIONCLAW=1, without a script policy handed down by the
	parent, and with a PATH that has the parent's folders first and then, added and never taken away, those of
	the registry and VisionClaw's own tool folders that are missing. Set by plain code, never by a model."""
	env = dict(os.environ if base is None else base)
	for name in list(env):
		if name.upper() == "PSEXECUTIONPOLICYPREFERENCE":
			del env[name]
	env["VISIONCLAW"] = "1"
	pathName = next((name for name in env if name.upper() == "PATH"), "PATH")
	parts = [part for part in env.get(pathName, "").split(os.pathsep) if part.strip()]
	have = {os.path.normcase(os.path.normpath(part)) for part in parts}
	for part in list(registryPath() if registry is None else registry) + list(folders or ()):
		key = os.path.normcase(os.path.normpath(part))
		if key not in have:
			have.add(key)
			parts.append(part)
	env[pathName] = os.pathsep.join(parts)
	return env


def _available(handle):
	"""How many bytes can be read from a pipe without waiting; -1 when its other end is closed."""
	waiting = wintypes.DWORD(0)
	if not _k32.PeekNamedPipe(handle, None, 0, None, ctypes.byref(waiting), None):
		return -1
	return waiting.value


class _Pipe:
	"""The read end of a child's output, read only as far as there is something, so that nothing ever waits."""

	def __init__(self, stream):
		self.fd = stream.fileno()
		self.handle = msvcrt.get_osfhandle(self.fd)
		self.data = bytearray()
		self.closed = False

	def drain(self, room):
		"""Read what is there, at most `room` bytes. Returns how many bytes came."""
		if self.closed:
			return 0
		came = 0
		while room > 0:
			waiting = _available(self.handle)
			if waiting < 0:
				self.closed = True
				break
			if waiting == 0:
				break
			try:
				piece = os.read(self.fd, min(waiting, room, 65536))
			except OSError:
				self.closed = True
				break
			if not piece:
				self.closed = True
				break
			self.data += piece
			came += len(piece)
			room -= len(piece)
		return came


if host.LINUX:
	from .onlinux.runner import Pipe as _Pipe  # noqa: F811


def _feed(stream, data):
	"""Write a child's input and close it, in a thread of its own, so that a stop is still seen meanwhile."""
	def work():
		try:
			if data:
				stream.write(data)
			stream.close()
		except (OSError, ValueError):
			pass  # the child is gone: whoever waits for it says so
	thread = threading.Thread(target=work, name="visionClaw-ps-input", daemon=True)
	thread.start()
	return thread


def _spawn(args, done, cwd, env, data, cancel, timeout, maxOutput, keepStarted):
	"""Start a child, put it into a job before it is given anything to do, hand it its input, read what it
	writes, and end it when the request is stopped, its time is up or it writes too much. Fills in `done`."""
	started = time.monotonic()
	job = Job()
	if not job.ok:
		job.close()
		done.ended, done.problem = NO_JOB, "Windows gave no job object."
		return done
	try:
		process = subprocess.Popen(
			args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
			cwd=cwd or None, env=env, close_fds=True, **START)
	except OSError as e:
		job.close()
		done.winerror = int(getattr(e, "winerror", 0) or 0)
		done.ended = SECURITY if done.winerror in SECURITY_ERRORS else NO_START
		done.problem = str(e)
		done.seconds = time.monotonic() - started
		debuglog.log("powershell", f"Windows did not start {args[0]}: {e}")
		return done
	out, err = _Pipe(process.stdout), _Pipe(process.stderr)
	try:
		# Into the job first: until its input arrives the child runs only VisionClaw's own starter, which starts
		# nothing, so nothing can be started outside the job.
		if not job.assign(_handleOf(process)):
			done.ended, done.problem = NO_JOB, f"Windows did not put the child into the job (error {ctypes.get_last_error()})."
			process.kill()
			process.wait(GONE)
			return done
		_feed(process.stdin, data)
		deadline = started + max(1.0, float(timeout))
		gone = endedAt = None
		while True:
			room = max(0, maxOutput + 1 - len(out.data) - len(err.data))
			came = out.drain(room)
			came += err.drain(max(0, room - came))
			now = time.monotonic()
			if not done.ended and len(out.data) + len(err.data) > maxOutput:
				done.ended, endedAt = TOO_MUCH, now
				job.end()
			code = process.poll()
			if code is not None:
				gone = gone or now
				if (out.closed and err.closed) or done.ended or (not came and now - gone > GRACE):
					break
			elif done.ended:
				if now - endedAt > GONE:
					break  # Windows did not end it in time; said by whoever reads `exit` as None
			elif cancel is not None and cancel.is_set():
				done.ended, endedAt = STOPPED, now
				job.end()
			elif now > deadline:
				done.ended, endedAt = TIMED_OUT, now
				job.end()
			if not came:
				if cancel is not None and not done.ended:
					cancel.wait(TICK)
				else:
					time.sleep(TICK)
		done.exit = process.poll()
	finally:
		# What the script started and the user was told about lives on; everything else is ended with the job.
		if keepStarted and not done.ended:
			done.left = job.release()
		else:
			job.end()
		job.close()
		for stream in (process.stdin, process.stdout, process.stderr):
			try:
				stream.close()
			except (OSError, ValueError):
				pass
		done.seconds = time.monotonic() - started
	done.out = out.data.decode("utf-8", "replace")
	done.err = err.data.decode("utf-8", "replace")
	return done


def _records(done, marker):
	"""Take VisionClaw's own record lines out of what was written: errors, warnings, what programs wrote to their
	error output, and the end. A line that begins with the marker and is no record of ours is left as text."""
	if not marker:
		return done
	kept = []
	head = marker + " "
	for line in done.out.split("\n"):
		bare = line[:-1] if line.endswith("\r") else line
		if not bare.startswith(head):
			kept.append(line)
			continue
		kind, _space, body = bare[len(head):].partition(" ")
		try:
			found = json.loads(body)
		except ValueError:
			kept.append(line)
			continue
		if not isinstance(found, dict):
			kept.append(line)
		elif kind == "E":
			done.errors.append(found)
		elif kind == "W":
			done.warnings.append(str(found.get("text", "")))
		elif kind == "N":
			done.native.append(str(found.get("text", "")))
		elif kind == "X":
			done.finished = True
			done.stopped = bool(found.get("stopped"))
			done.nativeExit = found.get("native")
		else:
			kept.append(line)
	done.out = "\n".join(kept)
	return done


def _input(program, payload):
	"""What goes to the starter on standard input: ten digits, VisionClaw's program, then the payload as data."""
	if not program.isascii():
		raise ValueError("VisionClaw's own program must be plain ASCII, so that its length is the same everywhere.")
	return f"{len(program):010d}{program}{payload}".encode("utf-8")


def program(text, payload="", cancel=None, timeout=TIMEOUT, cwd=None, env=None, maxOutput=MAX_OUTPUT):
	"""Run one of VisionClaw's own fixed programs with a payload of plain data: the checker's helper, a reading
	of a value. `text` is never a model's and never has anything spliced into it. Returns a Done."""
	done = Done()
	exe = powershellPath()
	if exe is None:
		done.ended, done.problem = NO_START, "Windows PowerShell is not on this computer."
		return done
	args = [exe, "-NoProfile", "-NonInteractive", "-Command", STARTER]
	return _spawn(
		args, done, cwd, childEnvironment() if env is None else env, _input(text, payload), cancel, timeout,
		maxOutput, False)


def run(script, cancel=None, timeout=TIMEOUT, cwd=None, whatIf=False, keepStarted=False, folders=(), way=STDIN,
		maxOutput=MAX_OUTPUT, env=None):
	"""Run a PowerShell script that the checker explained and the user said yes to. Returns a Done.
	cancel: the request's stop. timeout: seconds. cwd: the folder it works in. whatIf: only say what it would do
	(for a script whose every changing command takes that). keepStarted: a program the script starts is to live
	on. folders: VisionClaw's tool folders, added to PATH. way: STDIN, or PLAIN for a script short enough to be
	written out after -Command (the second plain way of D19; it then runs without VisionClaw's program, so its
	errors come as text on standard error)."""
	done = Done()
	done.way = way
	exe = powershellPath()
	if exe is None:
		done.ended, done.problem = NO_START, "Windows PowerShell is not on this computer."
		return done
	env = childEnvironment(folders) if env is None else env
	debuglog.log("powershell", f"Running a script of {len(script)} characters, passed {way}, at most {timeout} s, in {cwd or 'the current folder'}.")
	debuglog.detail("powershell", f"The script as it is run:\n{script}")
	if way == PLAIN:
		if len(script) > PLAIN_MOST:
			done.ended, done.problem = NO_START, "The script is too long to be written out after -Command."
			return done
		_spawn([exe, "-NoProfile", "-NonInteractive", "-Command", script], done, cwd, env, b"", cancel, timeout,
			maxOutput, keepStarted)
	else:
		marker = "VC-" + secrets.token_hex(16)
		settings = json.dumps({"marker": marker, "whatIf": bool(whatIf)})
		_spawn(
			[exe, "-NoProfile", "-NonInteractive", "-Command", STARTER], done, cwd, env,
			_input(RUN_PROGRAM, settings + "\n" + script), cancel, timeout, maxOutput, keepStarted)
		_records(done, marker)
	debuglog.log("powershell", (
		f"The script ended after {done.seconds:.2f} s: exit {done.exit}, {done.ended or 'by itself'}, "
		f"{len(done.errors)} errors, {len(done.warnings)} warnings, {len(done.out)} characters written."))
	return done


def shell(command, cancel=None, timeout=TIMEOUT, cwd=None):
	"""On Linux: run a command as the user typed it, in bash, after the question of whoever calls this. Returns a Done."""
	return native(host.program("bash"), ["-c", command], cancel=cancel, timeout=timeout, cwd=cwd)


def native(path, arguments=(), cancel=None, timeout=TIMEOUT, cwd=None, folders=(), keepStarted=False,
		maxOutput=MAX_OUTPUT, env=None, text=None):
	"""Run a program by its full path with a list of arguments and no shell: nothing is quoted, so nothing can be
	quoted wrongly. text: what it is given on standard input, or None. Returns a Done; `out` and `err` are what
	it wrote, and `exit` its number. The program is put into the job right after it starts."""
	done = Done()
	done.way = "native"
	if not (path and os.path.isabs(path) and os.path.isfile(path)):
		done.ended, done.problem = NO_START, f"There is no program at {path}."
		return done
	env = childEnvironment(folders) if env is None else env
	debuglog.log("powershell", f"Running the program {path} with {len(list(arguments))} arguments, at most {timeout} s.")
	debuglog.detail("powershell", f"Its arguments: {list(arguments)}")
	_spawn(
		[path] + [str(argument) for argument in arguments], done, cwd, env,
		b"" if text is None else str(text).encode("utf-8"), cancel, timeout, maxOutput, keepStarted)
	done.finished = done.exit is not None and not done.ended
	done.nativeExit = done.exit
	return done


class Talking:
	"""A program that is talked to while it runs, over its standard input and output, as Goose is (claw/acp.py): started by
	its full path with a list of arguments and no shell, without a window, in a job that ends it with everything it
	started. stdin and stdout are binary streams. What it writes to its error output is read in a thread of its own and
	only the last of it kept. OSError where Windows does not start it or does not put it into a job."""

	KEPT = 4000

	def __init__(self, path, arguments=(), cwd=None, env=None):
		if not (path and os.path.isabs(path) and os.path.isfile(path)):
			raise OSError(f"There is no program at {path}.")
		self._job = Job()
		if not self._job.ok:
			self._job.close()
			raise OSError("Windows gave no job object.")
		try:
			self.process = subprocess.Popen(
				[path] + [str(argument) for argument in arguments], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
				stderr=subprocess.PIPE, cwd=cwd or None, env=env, close_fds=True, **START)
		except OSError:
			self._job.close()
			raise
		if not self._job.assign(_handleOf(self.process)):
			self.process.kill()
			self._job.close()
			raise OSError("Windows did not put the program into a job.")
		self.stdin, self.stdout = self.process.stdin, self.process.stdout
		self._last = b""
		threading.Thread(target=self._errors, name="visionClaw-talking", daemon=True).start()
		debuglog.log("powershell", f"Started the program {path} {list(arguments)} to talk to it.")

	def _errors(self):
		try:
			while True:
				data = self.process.stderr.read1(4096)
				if not data:
					break
				self._last = (self._last + data)[-self.KEPT:]
		except (OSError, ValueError):
			pass

	def problem(self):
		"""The last line the program wrote to its error output, or ""."""
		lines = [line.strip() for line in self._last.decode("utf-8", "replace").splitlines() if line.strip()]
		return lines[-1] if lines else ""

	def end(self, wait=2.0):
		"""End it: its input is closed, which ends a program that behaves, and after a short wait the job is ended."""
		try:
			self.stdin.close()
		except (OSError, ValueError):
			pass
		try:
			self.process.wait(wait)
		except subprocess.TimeoutExpired:
			pass
		self._job.end()
		self._job.close()
		try:
			self.process.wait(GONE)
		except subprocess.TimeoutExpired:
			pass


# --- A child that is read and stopped without being VisionClaw's to end: the design for an elevated step ---
#
# The owner decided (D5, 2026-11-20) that VisionClaw may start a step as administrator itself after a yes, and
# that no such step runs before it is shown how it is read and how it is stopped. A child with administrator
# rights that is started through Windows' own "run as administrator" does not get VisionClaw's pipes, and a
# program without those rights can neither end it nor put it into a job. So such a child must look after
# itself, and that is what is built and shown here, WITHOUT administrator rights:
#
# - VisionClaw makes two named pipes with a random name nobody can guess: one the child writes to, one
#   VisionClaw writes to. Each can have one instance only and must be the first of its name.
# - The command line is one fixed starter that holds the pipes' name and the SHA-256 of what will be sent. The
#   child connects, reads what is sent, and runs nothing unless the SHA-256 is the one on its command line: what
#   was said yes to is what runs, whoever is on the other end of the pipe.
# - The child puts ITSELF into a job object before it runs anything, so that everything it starts is in that
#   job, and starts a watcher that ends the whole job (itself included) when a byte arrives on the pipe from
#   VisionClaw, when that pipe breaks (VisionClaw is gone), or when the time is up, by its own clock.
#   The job's functions are reached without compiling anything: Add-Type would write program code into the
#   user's temporary folder, where a program without administrator rights could change it.
# - What the script writes comes back over the other pipe in the same form as from an ordinary run.
# - VisionClaw never ends the child itself. To stop it, it writes one byte. That is all it needs to be able to do.
#
# What is NOT built: the start "as administrator" itself (ShellExecuteExW with the verb runas, whose structure
# is to be read on Microsoft Learn first), the pipes' own security descriptor for that case, a way for a
# program started that way to stay open, and the question to the user. ELEVATED_BUILT stays False until then,
# and nothing in VisionClaw starts anything as administrator.
ELEVATED_BUILT = False
# How long the child may take to connect to the pipes, in seconds.
CONNECT_SECONDS = 20.0
# The exit numbers the child's own watcher ends the job with.
EXIT_STOPPED, EXIT_TIME, EXIT_NO_JOB, EXIT_WRONG = 3, 4, 8, 9

_PIPE_ACCESS_INBOUND = 0x00000001
_PIPE_ACCESS_OUTBOUND = 0x00000002
_FILE_FLAG_FIRST_PIPE_INSTANCE = 0x00080000
_PIPE_REJECT_REMOTE_CLIENTS = 0x00000008
_INVALID_HANDLE = wintypes.HANDLE(-1).value

if not host.LINUX:
	_k32.CreateNamedPipeW.restype = wintypes.HANDLE
	_k32.CreateNamedPipeW.argtypes = (
		wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
		ctypes.c_void_p)
	_k32.ReadFile.restype = wintypes.BOOL
	_k32.ReadFile.argtypes = (wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p)
	_k32.WriteFile.restype = wintypes.BOOL
	_k32.WriteFile.argtypes = (wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p)

# The command line of a supervised child. {base} and {sha} are put in by plain code and are hexadecimal digits
# only. It connects to both pipes, reads a length and that many bytes, and stops unless their SHA-256 is {sha}.
SUPERVISED_STARTER = (
	"$b='{base}';$h='{sha}';$c=New-Object IO.Pipes.NamedPipeClientStream('.',($b+'-c'),[IO.Pipes.PipeDirection]::In);"
	"$c.Connect(15000);$o=New-Object IO.Pipes.NamedPipeClientStream('.',($b+'-o'),[IO.Pipes.PipeDirection]::Out);"
	"$o.Connect(15000);$r=New-Object IO.BinaryReader($c);$n=$r.ReadInt32();$d=$r.ReadBytes($n);"
	"$s=[BitConverter]::ToString((New-Object Security.Cryptography.SHA256Managed).ComputeHash($d)).Replace('-','').ToLower();"
	"if($s -ne $h){{exit 9}};$t=[Text.Encoding]::UTF8.GetString($d);$n=[int]$t.Substring(0,10);"
	"$VCPayload=$t.Substring(10+$n);$VCControl=$c;$VCWriter=New-Object IO.StreamWriter($o,(New-Object Text.UTF8Encoding $false));"
	"$VCWriter.AutoFlush=$true;& ([scriptblock]::Create($t.Substring(10,$n)))"
)

# What the supervised child runs before the script: itself into a job, and the watcher. Then RUN_PROGRAM, which
# writes to the pipe where it finds one. The sizes of the job's structure are those of
# JOBOBJECT_EXTENDED_LIMIT_INFORMATION for 64 and for 32 bits (144 and 112 bytes; its LimitFlags are at byte 16).
SUPERVISE_PROGRAM = r"""
$private:vcAssembly = [AppDomain]::CurrentDomain.DefineDynamicAssembly((New-Object Reflection.AssemblyName 'VisionClawJob'), [Reflection.Emit.AssemblyBuilderAccess]::Run)
$private:vcType = $vcAssembly.DefineDynamicModule('VisionClawJob').DefineType('VisionClawJobApi', 'Public,Class')
foreach ($vcDef in @(
	@('CreateJobObjectW', [IntPtr], @([IntPtr], [IntPtr])),
	@('SetInformationJobObject', [bool], @([IntPtr], [int], [IntPtr], [uint32])),
	@('AssignProcessToJobObject', [bool], @([IntPtr], [IntPtr])),
	@('TerminateJobObject', [bool], @([IntPtr], [uint32])),
	@('GetCurrentProcess', [IntPtr], [type[]]@()))) {
	$vcMethod = $vcType.DefinePInvokeMethod($vcDef[0], 'kernel32.dll', 'Public,Static,PinvokeImpl', 'Standard', $vcDef[1], [type[]]$vcDef[2], 'Winapi', 'Unicode')
	$vcMethod.SetImplementationFlags('PreserveSig')
}
$private:vcApi = $vcType.CreateType()
$private:vcJob = $vcApi::CreateJobObjectW([IntPtr]::Zero, [IntPtr]::Zero)
$private:vcSize = 112
if ([IntPtr]::Size -eq 8) { $vcSize = 144 }
$private:vcMem = [Runtime.InteropServices.Marshal]::AllocHGlobal($vcSize)
for ($vcI = 0; $vcI -lt $vcSize; $vcI++) { [Runtime.InteropServices.Marshal]::WriteByte($vcMem, $vcI, 0) }
[Runtime.InteropServices.Marshal]::WriteInt32($vcMem, 16, 0x2000)
$private:vcInJob = ($vcJob -ne [IntPtr]::Zero) -and $vcApi::SetInformationJobObject($vcJob, 9, $vcMem, $vcSize) -and $vcApi::AssignProcessToJobObject($vcJob, $vcApi::GetCurrentProcess())
if (-not $vcInJob) { exit 8 }
$private:vcSeconds = [int](ConvertFrom-Json $VCPayload.Substring(0, $VCPayload.IndexOf([char]10))).seconds
$private:vcWatch = [powershell]::Create()
[void]$vcWatch.AddScript({ param($control, $api, $job, $ms)
	$code = 3
	try {
		$read = $control.ReadAsync((New-Object byte[] 1), 0, 1)
		$clock = [Diagnostics.Stopwatch]::StartNew()
		while (-not $read.Wait(200)) { if ($clock.ElapsedMilliseconds -ge $ms) { $code = 4; break } }
	} catch { $code = 3 }
	[void]$api::TerminateJobObject($job, $code)
}).AddArgument($VCControl).AddArgument($vcApi).AddArgument($vcJob).AddArgument($vcSeconds * 1000)
[void]$vcWatch.BeginInvoke()
Remove-Variable -Name b, h, c, o, r, d, s, VCControl -Scope Global -ErrorAction SilentlyContinue
Remove-Variable -Name vcDef, vcMethod, vcI -ErrorAction SilentlyContinue
$private:vcSupervised = $true
"""


def _namedPipe(name, inbound, room):
	"""One end of a named pipe that this program serves: a handle, or None where Windows refuses. Only one
	instance of the name may exist, and it must be the first."""
	handle = _k32.CreateNamedPipeW(
		"\\\\.\\pipe\\" + name, (_PIPE_ACCESS_INBOUND if inbound else _PIPE_ACCESS_OUTBOUND) | _FILE_FLAG_FIRST_PIPE_INSTANCE,
		_PIPE_REJECT_REMOTE_CLIENTS, 1, room, room, 0, None)
	return None if handle in (None, 0, _INVALID_HANDLE) else handle


def _write(handle, data):
	"""Write to a pipe; False where nobody is at its other end or it is broken."""
	written = wintypes.DWORD(0)
	buffer = ctypes.create_string_buffer(bytes(data), len(data))
	return bool(_k32.WriteFile(handle, buffer, len(data), ctypes.byref(written), None)) and written.value == len(data)


def _read(handle, room):
	"""What can be read from a pipe without waiting, at most `room` bytes: (the bytes, whether the pipe can still
	be read). Before a client has connected and after it has gone, Windows says that nothing can be read."""
	waiting = _available(handle)
	if waiting < 0:
		return b"", False
	if waiting == 0 or room <= 0:
		return b"", True
	size = min(waiting, room, 65536)
	buffer = ctypes.create_string_buffer(size)
	got = wintypes.DWORD(0)
	if not _k32.ReadFile(handle, buffer, size, ctypes.byref(got), None):
		return b"", False
	return buffer.raw[:got.value], True


def supervised(script, cancel=None, timeout=TIMEOUT, cwd=None, whatIf=False, folders=(), env=None,
		maxOutput=MAX_OUTPUT, start=None, sha=None):
	"""Run a script in a child that VisionClaw only talks to: it is read over one named pipe and stopped by a byte
	on another, and it ends itself and everything it started. Returns a Done.
	Without `start`, the child is an ordinary one WITHOUT administrator rights that is given no pipes of
	VisionClaw's and is never ended by VisionClaw: this is how the design is shown. start(arguments, cwd, env)
	is where a start as administrator would be handed in; none is built (ELEVATED_BUILT). sha: for tests only,
	a SHA-256 to put on the command line in place of the right one."""
	import hashlib
	done = Done()
	done.way = "supervised"
	exe = powershellPath()
	if exe is None:
		done.ended, done.problem = NO_START, "Windows PowerShell is not on this computer."
		return done
	started = time.monotonic()
	seconds = max(1, int(timeout))
	marker = "VC-" + secrets.token_hex(16)
	settings = json.dumps({"marker": marker, "whatIf": bool(whatIf), "seconds": seconds})
	payload = _input(SUPERVISE_PROGRAM + RUN_PROGRAM, settings + "\n" + script)
	base = "visionclaw-" + secrets.token_hex(16)
	fromChild = _namedPipe(base + "-o", True, 65536)
	toChild = _namedPipe(base + "-c", False, len(payload) + 4096)
	if fromChild is None or toChild is None:
		for handle in (fromChild, toChild):
			if handle is not None:
				_k32.CloseHandle(handle)
		done.ended, done.problem = NO_START, "Windows gave no named pipe."
		return done
	line = SUPERVISED_STARTER.format(base=base, sha=sha or hashlib.sha256(payload).hexdigest())
	arguments = [exe, "-NoProfile", "-NonInteractive", "-Command", line]
	env = childEnvironment(folders) if env is None else env
	debuglog.log("powershell", f"Running a script of {len(script)} characters in a supervised child, at most {seconds} s.")
	process = None
	try:
		try:
			if start is not None:
				process = start(arguments, cwd, env)
			else:
				process = subprocess.Popen(
					arguments, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
					cwd=cwd or None, env=env, close_fds=True, **START)
		except OSError as e:
			done.winerror = int(getattr(e, "winerror", 0) or 0)
			done.ended = SECURITY if done.winerror in SECURITY_ERRORS else NO_START
			done.problem = str(e)
			return done
		# Hand over what was said yes to, once the child is at the other end.
		header = len(payload).to_bytes(4, "little")
		connect = started + CONNECT_SECONDS
		while not _write(toChild, header + payload):
			if process.poll() is not None or time.monotonic() > connect:
				done.ended, done.exit = NO_START, process.poll()
				done.problem = "The child did not connect to VisionClaw's pipe, so it was given nothing to run."
				return done
			if cancel is not None and cancel.is_set():
				done.ended = STOPPED
				return done  # nothing was handed over: the child gives up by itself when nobody answers
			time.sleep(TICK)
		data = bytearray()
		deadline = time.monotonic() + seconds + 3  # the child's own clock comes first; this one is the second
		asked, gone, open_ = None, None, True
		while True:
			piece, open_ = _read(fromChild, max(0, maxOutput + 1 - len(data))) if open_ or not data else (b"", open_)
			data += piece
			now = time.monotonic()
			if asked is None:
				why = ""
				if len(data) > maxOutput:
					why = TOO_MUCH
				elif cancel is not None and cancel.is_set():
					why = STOPPED
				elif now > deadline:
					why = TIMED_OUT
				if why:
					# One byte, and the child ends itself and everything it started. VisionClaw ends nothing.
					done.ended, asked = why, now
					_write(toChild, b"x")
			code = process.poll()
			if code is not None:
				gone = gone or now
				if not piece and (not open_ or now - gone > GRACE):
					break
			elif asked is not None and now - asked > GONE:
				done.problem = "The child did not end after it was told to."
				break
			if not piece:
				if cancel is not None and asked is None:
					cancel.wait(TICK)
				else:
					time.sleep(TICK)
		done.exit = process.poll()
		done.out = data.decode("utf-8", "replace")
		_records(done, marker)
		# How it ended where VisionClaw did not ask it to: by its own clock, or before it ran anything. A script
		# that reached its end, or that wrote something and left by its own exit, ended by itself.
		if not done.ended and not done.finished:
			if done.exit == EXIT_TIME and time.monotonic() - started >= seconds - 1:
				done.ended = TIMED_OUT
			elif done.exit == EXIT_WRONG and not done.out:
				done.ended, done.problem = NO_START, "The child was handed something other than what was said yes to, and ran nothing."
			elif done.exit == EXIT_NO_JOB and not done.out:
				done.ended, done.problem = NO_JOB, "The child could not put itself into a job, and ran nothing."
		return done
	finally:
		_k32.CloseHandle(fromChild)
		_k32.CloseHandle(toChild)  # a child that is still there sees its pipe break and ends itself
		done.seconds = time.monotonic() - started
		debuglog.log("powershell", (
			f"The supervised child ended after {done.seconds:.2f} s: exit {done.exit}, {done.ended or 'by itself'}, "
			f"{len(done.errors)} errors."))


def uac():
	"""What Windows would do when a program asks for administrator rights on this computer, read from the
	registry values Microsoft's page "User Account Control settings and configuration" names, never assumed:
	{"on": whether User Account Control is on, "admin": the value for administrators, "user": the value for
	other users, "asks": whether an administrator is asked at all}. A value that is missing is Windows' default."""
	if host.LINUX:
		return {"on": True, "admin": 1, "user": 1, "asks": True}
	import winreg
	found = {"EnableLUA": 1, "ConsentPromptBehaviorAdmin": 5, "ConsentPromptBehaviorUser": 3}
	try:
		with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System") as key:
			for name in list(found):
				try:
					found[name] = int(winreg.QueryValueEx(key, name)[0])
				except OSError:
					pass
	except OSError:
		pass
	on = found["EnableLUA"] != 0
	return {
		"on": on, "admin": found["ConsentPromptBehaviorAdmin"], "user": found["ConsentPromptBehaviorUser"],
		"asks": on and found["ConsentPromptBehaviorAdmin"] != 0}


def uacWords(state=None):
	"""For the question about a step as administrator: whether Windows will ask again, in a sentence. On a
	computer where Windows gives administrators the rights without asking, VisionClaw's question is the only one,
	and this says so."""
	if host.LINUX:
		return "The system will then ask for an administrator's password in a window of its own, which only you can answer."
	state = uac() if state is None else state
	if not state["on"] or state["admin"] == 0:
		return (
			"Windows will not ask you again: on this computer it gives administrator rights without a question, so "
			"your answer here is the only one.")
	if state["admin"] in (1, 3):
		return "Windows will then ask for an administrator's name and password in a window of its own, which only you can answer."
	return "Windows will then ask in a window of its own whether to allow it, which only you can answer."
