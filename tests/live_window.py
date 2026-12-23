# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The window VisionClaw puts around a program that writes text (claw/window.cs.txt), for real: small programs are compiled with Windows' own
C# compiler, wrapped, started, typed into and closed, and what a screen reader is told is written down: the focus, and the event for a live
region with the words it is about. Everything runs on a Windows desktop of its own, so that no window shows and the focus of the user's own
windows stays where it is. Nothing is installed or downloaded. Not part of run_all.py.

	python -u tests/live_window.py [program ...]"""
import ctypes
import os
import shutil
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes as w

DESKTOP = "VisionClawWindowTest"
PROGRAMS = {
	"Garden": (False, 'Console.WriteLine("Days until spring: 87"); Console.WriteLine("Spring will start on March 20, 2027"); Console.WriteLine("Grüße, 日本, 🎲 end");'),
	"Asker": (True, 'Console.Write("What is your name? "); string n = Console.ReadLine(); Console.WriteLine("Hello " + n + ", nice to meet you."); Console.Write("A number: "); Console.WriteLine("Twice that is " + 2 * int.Parse(Console.ReadLine()));'),
	"Keys": (True, 'Console.WriteLine("Press a key, x ends."); while (true) { ConsoleKeyInfo k = Console.ReadKey(true); if (k.KeyChar == \'x\') break; Console.WriteLine("You pressed " + k.Key); }'),
	"Long": (False, 'for (int i = 1; i <= 3000; i++) Console.WriteLine("Line " + i); Console.WriteLine(new string(\'a\', 900));'),
	"Clears": (False, 'Console.WriteLine("Old words"); System.Threading.Thread.Sleep(900); Console.Clear(); Console.WriteLine("New words"); System.Threading.Thread.Sleep(900); Console.Write("10 percent"); System.Threading.Thread.Sleep(600); Console.Write("\\r20 percent"); System.Threading.Thread.Sleep(600); Console.WriteLine();'),
	"Slow": (False, 'for (int i = 1; i <= 4; i++) { Console.WriteLine("Second " + i); System.Threading.Thread.Sleep(1000); }'),
	"Broken": (False, 'Console.WriteLine("Before it"); Environment.Exit(3);'),
	"Silent": (False, ''),
	"Keeps": (False, 'System.IO.File.AppendAllText("scores.txt", "7"); Console.WriteLine("Kept in " + Environment.CurrentDirectory + ", from " + string.Join("|", Environment.GetCommandLineArgs(), 1, Environment.GetCommandLineArgs().Length - 1));'),
}
TYPES = {"Asker": ["Josh", "21"], "Keys": ["a", "ARROW", "x"]}


def outer():
	user32, kernel32 = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
	user32.CreateDesktopW.restype = w.HANDLE
	desktop = user32.CreateDesktopW(DESKTOP, None, None, 0, 0x10000000, None)
	assert desktop, ctypes.get_last_error()
	out = os.path.join(tempfile.gettempdir(), "vc-live-window.txt")

	class Startup(ctypes.Structure):
		_fields_ = [("cb", w.DWORD), ("r", w.LPWSTR), ("desk", w.LPWSTR), ("title", w.LPWSTR), ("x", w.DWORD * 7), ("flags", w.DWORD), ("show", w.WORD), ("cb2", w.WORD), ("r2", ctypes.c_void_p), ("i", w.HANDLE), ("o", w.HANDLE), ("e", w.HANDLE)]

	class Process(ctypes.Structure):
		_fields_ = [("p", w.HANDLE), ("t", w.HANDLE), ("pid", w.DWORD), ("tid", w.DWORD)]
	start, process = Startup(), Process()
	start.cb, start.desk = ctypes.sizeof(Startup), DESKTOP
	command = ctypes.create_unicode_buffer(subprocess.list2cmdline([sys.executable, os.path.abspath(__file__), "--inside", out, *sys.argv[1:]]))
	assert kernel32.CreateProcessW(None, command, None, None, False, 0x08000000, None, None, ctypes.byref(start), ctypes.byref(process)), ctypes.get_last_error()
	kernel32.WaitForSingleObject(process.p, 150000)
	number = w.DWORD()
	kernel32.GetExitCodeProcess(process.p, ctypes.byref(number))
	kernel32.TerminateProcess(process.p, 1)
	with open(out, encoding="utf-8") as f:
		print(f.read())
	os.remove(out)
	return number.value


def inside(names):
	import comtypes
	from comtypes.client import GetModule
	import harness  # noqa: F401
	from visionClaw.claw import building
	IAccessible = GetModule("oleacc.dll").IAccessible
	oleacc, user32 = ctypes.OleDLL("oleacc"), ctypes.WinDLL("user32")
	comtypes.CoInitialize()
	heard, began = [], [0.0]

	class Variant(ctypes.Structure):
		_fields_ = [("vt", ctypes.c_ushort), ("a", ctypes.c_ushort * 3), ("value", ctypes.c_longlong), ("b", ctypes.c_longlong)]

	@ctypes.WINFUNCTYPE(None, w.HANDLE, w.DWORD, w.HWND, w.LONG, w.LONG, w.DWORD, w.DWORD)
	def on(_hook, event, window, thing, child, _thread, _time):
		try:
			found, which = ctypes.POINTER(IAccessible)(), Variant()
			oleacc.AccessibleObjectFromEvent(window, thing, child, ctypes.byref(found), ctypes.byref(which))
			at = time.monotonic() - began[0]
			if event == 0x8019:
				heard.append((at, "said", found.accName(0)))
			else:
				value = ""
				kind = ctypes.create_unicode_buffer(100)
				user32.GetClassNameW(window, kind, 100)
				if "EDIT" in kind.value.upper():
					# What NVDA says of a field that gets the focus: the line the cursor is in.
					begin = ctypes.c_int()
					user32.SendMessageW(window, 0xB0, ctypes.byref(begin), 0)
					text = textOf(window)
					value = text[text.rfind("\n", 0, begin.value) + 1:].split("\r")[0]
				heard.append((at, "focus", found.accName(0), found.accRole(0), value))
		except Exception as e:
			heard.append((0, "?", hex(event), str(e)[:80]))

	user32.SetWinEventHook.argtypes = [w.UINT, w.UINT, w.HMODULE, ctypes.c_void_p, w.DWORD, w.DWORD, w.UINT]
	for event in (0x8019, 0x8005):
		assert user32.SetWinEventHook(event, event, None, on, 0, 0, 0)
	user32.SendMessageW.argtypes = [w.HWND, w.UINT, ctypes.c_void_p, ctypes.c_void_p]
	user32.PostMessageW.argtypes = [w.HWND, w.UINT, ctypes.c_void_p, ctypes.c_void_p]

	def textOf(window):
		size = user32.SendMessageW(window, 0x0E, 0, 0) + 1
		text = ctypes.create_unicode_buffer(size)
		user32.SendMessageW(window, 0x0D, size, ctypes.cast(text, ctypes.c_void_p))
		return text.value

	def wait(seconds, until=lambda: False):
		message, end = w.MSG(), time.monotonic() + seconds
		while time.monotonic() < end and not until():
			while user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 1):
				user32.DispatchMessageW(ctypes.byref(message))
			time.sleep(0.01)

	def windows(process):
		found = []

		@ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
		def each(window, _more):
			owner = w.DWORD()
			user32.GetWindowThreadProcessId(window, ctypes.byref(owner))
			if owner.value == process and user32.IsWindowVisible(window):
				found.append(window)
			return True
		user32.EnumWindows(each, 0)
		return found

	def fields(window):
		found = []

		@ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
		def each(child, _more):
			kind = ctypes.create_unicode_buffer(100)
			user32.GetClassNameW(child, kind, 100)
			found.append((child, kind.value, bool(user32.IsWindowVisible(child))))
			return True
		user32.EnumChildWindows(window, each, 0)
		return found

	csc = os.path.join(os.environ["SystemRoot"], "Microsoft.NET", "Framework64", "v4.0.30319", "csc.exe")
	home = tempfile.mkdtemp(prefix="vc-live-window-")
	bad = 0
	try:
		if not names or "speech" in names:
			bad += speech(csc, home, building, windows, wait, IAccessible, oleacc, user32)
			bad += pythonSpeech(home, windows, wait, IAccessible, oleacc, user32)
		for name in [name for name in names if name in PROGRAMS] or ([] if "speech" in names else PROGRAMS):
			typed, body = PROGRAMS[name]
			source, inner, out = (os.path.join(home, name + end) for end in (".cs", " inner.exe", ".exe"))
			with open(source, "w", encoding="utf-8-sig") as f:
				f.write("using System; class P { static void Main() { " + body + " } }")
			assert subprocess.run([csc, "/nologo", "/out:" + inner, source], capture_output=True).returncode == 0
			made = os.path.join(home, name + " window.cs")
			with open(made, "w", encoding="utf-8-sig") as f:
				f.write(building.windowSource(name, typed, name == "Keys"))
			began[0] = time.monotonic()
			done = subprocess.run([building.windowSteps(csc, made, out)[0].program, *building.windowSteps(csc, made, out)[0].args], capture_output=True, text=True)
			assert done.returncode == 0, done.stdout
			building.wrap(out, inner)
			print(f"== {name}: the window compiled in {time.monotonic() - began[0]:.1f} s, wrapped: {building.wrapped(out)}")
			plain = subprocess.run([out], capture_output=True, input=b"Josh\n21\n" if name == "Asker" else b"", timeout=30) if name not in ("Keys", "Clears", "Slow", "Long") else None
			if plain:
				print("   into a pipe:", plain.returncode, plain.stdout.decode("utf-8", "replace")[:200].replace("\r\n", " / "))
			heard.clear()
			began[0] = time.monotonic()
			# "nvda": started the way VisionClaw starts a program (goosetools.inWindow), with nothing to read and its output handed nowhere.
			child = subprocess.Popen([out] + (["one two", 'a"b\\'] if name == "Keeps" else []), **({
				"creationflags": 0x08000000, "stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.PIPE} if "nvda" in names else {}))
			wait(8, lambda: windows(child.pid))
			top = windows(child.pid)
			print(f"   the window came after {time.monotonic() - began[0]:.1f} s")
			if not top:
				bad += 1
				child.kill()
				continue
			wait(1.5)
			for words in TYPES.get(name, []):
				field = [item for item, kind, there in fields(top[0]) if "EDIT" in kind.upper() and there]
				answer = next(item for item in field if not user32.GetWindowLongW(item, -16) & 4)
				if words == "ARROW":
					user32.PostMessageW(answer, 0x100, 0x26, 0)
				elif name == "Keys":
					user32.PostMessageW(answer, 0x102, ord(words), 0)
				else:
					text = ctypes.create_unicode_buffer(words)
					user32.SendMessageW(answer, 0x0C, 0, ctypes.cast(text, ctypes.c_void_p))
					user32.PostMessageW(answer, 0x100, 0x0D, 0)
				wait(1.0)
			wait(5 if name in ("Clears", "Slow") else 1.5)
			for at, *what in heard:
				print(f"   {at:5.1f} s", *what)
			for item, kind, there in fields(top[0]):
				if "EDIT" in kind.upper() and user32.GetWindowLongW(item, -16) & 4:
					text = textOf(item)
					print("   in the text field:", repr(text if len(text) < 700 else text[:60] + " ... " + text[-260:]))
			user32.PostMessageW(top[0], 0x10, 0, 0)
			wait(4, lambda: child.poll() is not None)
			print("   closed, and ended with", child.poll())
			if child.poll() is None:
				bad += 1
				child.kill()
		left = [item for item in os.listdir(tempfile.gettempdir()) if " running " in item]
		print("left in the temporary folder:", left)
		bad += bool(left)
	finally:
		shutil.rmtree(home, ignore_errors=True)
	return bad


SPEECH = """
class P
{
	[STAThread] static void Main(string[] given)
	{
		Console.OutputEncoding = System.Text.Encoding.UTF8;
		Speech.Program = "VisionClaw live test";
		Type voice = typeof(Speech).GetNestedType("Voice", BindingFlags.NonPublic);
		foreach (object one in (System.Collections.IEnumerable)typeof(Speech).GetMethod("Known", BindingFlags.Static | BindingFlags.NonPublic).Invoke(null, null))
			Console.WriteLine(voice.GetField("Engine").GetValue(one) + "\t" + voice.GetField("Name").GetValue(one) + "\t" + voice.GetField("Variant").GetValue(one));
		Console.WriteLine("that is all"); Console.Out.Flush();
		Form form = new Form(); form.Text = "Owner"; form.Shown += delegate { Speech.Settings(form); form.Close(); };
		Application.Run(form);
	}
}"""


def pythonSpeech(home, windows, wait, IAccessible, oleacc, user32):
	"""The same window as Python programs have it (claw/speech.py.txt): every control with its name."""
	from visionClaw.claw import accessible, languages
	with open(os.path.join(home, "speech.py"), "w", encoding="utf-8") as f:
		f.write(accessible.speechFile(languages.PYTHON, True)[1])
	child = subprocess.Popen([sys.executable, "-c", "import wx; app = wx.App(); import speech; speech.settings(None)"], cwd=home, creationflags=0x08000000)
	print("== speech.py:")
	return controls(child, windows, wait, IAccessible, oleacc, user32)


def speech(csc, home, building, windows, wait, IAccessible, oleacc, user32):
	"""The voices of this computer sorted into engine, voice and variant, and every control of the settings as a screen reader is told of it.
	Nothing is spoken and nothing is kept."""
	import collections
	source, out = os.path.join(home, "speech.cs"), os.path.join(home, "speech.exe")
	with open(source, "w", encoding="utf-8-sig") as f:
		f.write(building._own("speech.cs.txt") + SPEECH)
	done = subprocess.run([csc, "/nologo", "/platform:x86", "/out:" + out, "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll", source], capture_output=True, text=True)
	assert done.returncode == 0, done.stdout
	child = subprocess.Popen([out], stdout=subprocess.PIPE, creationflags=0x08000000)
	engines = collections.defaultdict(lambda: collections.defaultdict(list))
	for line in iter(lambda: child.stdout.readline().decode("utf-8").rstrip("\r\n"), "that is all"):
		engine, name, variant = line.lstrip("\ufeff").split("\t")
		engines[engine][name].append(variant)
	print("== speech:", sum(len(found) for names in engines.values() for found in names.values()), "voices of", len(engines), "engines")
	for engine, names in engines.items():
		print("  ", engine + ":", "; ".join(f"{name} ({', '.join(found)})" if found != ["standard"] else name for name, found in list(names.items())[:6]), "..." if len(names) > 6 else "")
	return controls(child, windows, wait, IAccessible, oleacc, user32)


def controls(child, windows, wait, IAccessible, oleacc, user32):
	"""What Tab stops at in the window of settings, as MSAA tells a screen reader. Returns how many are not as they must be."""
	began = time.monotonic()
	theirs = lambda: [window for window in windows(child.pid) if title(user32, window).startswith("Speech settings")]  # noqa: E731
	wait(15, theirs)
	print(f"   its window came after {time.monotonic() - began:.1f} s")
	wait(0.5)
	dialog = theirs()[0]
	print("   the window:", title(user32, dialog))
	found = []

	@ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
	def each(child, _more):
		if user32.GetWindowLongW(child, -16) & 0x10000:  # WS_TABSTOP: what Tab stops at
			thing = ctypes.POINTER(IAccessible)()
			oleacc.AccessibleObjectFromWindow(child, 0xFFFFFFFC, ctypes.byref(IAccessible._iid_), ctypes.byref(thing))
			value = None
			try:
				value = thing.accValue(0)
			except Exception:
				pass
			found.append((thing.accName(0), thing.accRole(0), value))
		return True
	user32.EnumChildWindows(dialog, each, 0)
	for name, role, value in found:
		print(f"   {name!r}, role {role}, {value!r}")
	child.kill()
	return sum(1 for name, _role, _value in found if not name) + (len(found) != 10)


def title(user32, window):
	text = ctypes.create_unicode_buffer(300)
	user32.GetWindowTextW(window, text, 300)
	return text.value


if __name__ == "__main__":
	if sys.argv[1:2] == ["--inside"]:
		sys.stdout = sys.stderr = open(sys.argv[2], "w", encoding="utf-8", buffering=1)
		sys.exit(inside(sys.argv[3:]))
	sys.exit(outer())
