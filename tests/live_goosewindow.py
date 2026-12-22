# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The real window of Goose Desktop read the way NVDA reads it, and claw/goosewindow.py tried on it. Outside NVDA.

  python -u tests/live_goosewindow.py [--write]

Goose is started on a Windows desktop of its own (CreateDesktop), so that no window shows and the focus of the user's
desktop is not touched, with every setting of its own in a folder this script makes and deletes. Its model is a stand-in in
this script, on this computer: no model is loaded, and nothing Goose is asked to do is allowed. The page is worked through
Electron's own debugging port, which listens on this computer only, and read through IAccessible2 with NVDA's own
IAccessible2 library. --write keeps what was read in tests/goosewindow.json, for tests/test_goosewindow.py.
Goose itself asks models.dev for a list of models and GitHub for a newer version when it starts; nothing else goes online.
It needs Goose and NVDA on this computer, and takes about a minute. Read every line it prints.
"""
import base64
import ctypes
import glob
import http.server
import json
import os
import shutil
import socket
import struct
import sys
import tempfile
import threading
import time
import urllib.request
from ctypes import wintypes as w

import harness  # noqa: F401
from visionClaw.claw import goose
from visionClaw.claw import goosewindow as W

DESKTOP, HERE = "VisionClawGoose", os.path.dirname(os.path.abspath(__file__))
L, P = ctypes.c_long, ctypes.POINTER
user32, kernel32 = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)


class Page:
	"""Goose's page through Electron's debugging port: presses, keys and text, as a hand would give them."""

	def __init__(self, port):
		with urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=5) as answer:
			target = next(t for t in json.load(answer) if t["type"] == "page")
		path = target["webSocketDebuggerUrl"].split(str(port), 1)[1]
		self.socket = socket.create_connection(("127.0.0.1", port), timeout=30)
		key = base64.b64encode(os.urandom(16)).decode()
		self.socket.sendall((
			f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
			f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
		head = b""
		while not head.endswith(b"\r\n\r\n"):
			head += self._take(1)
		self.number = 0

	def _take(self, size):
		found = b""
		while len(found) < size:
			part = self.socket.recv(size - len(found))
			if not part:
				raise EOFError("Goose closed its page")
			found += part
		return found

	def _message(self):
		found = b""
		while True:
			first, size = self._take(2)
			size &= 127
			if size == 126:
				size = struct.unpack(">H", self._take(2))[0]
			elif size == 127:
				size = struct.unpack(">Q", self._take(8))[0]
			part = self._take(size)
			if first & 15 in (0, 1, 2):
				found += part
				if first & 128:
					return json.loads(found)

	def call(self, method, **params):
		self.number += 1
		text = json.dumps({"id": self.number, "method": method, "params": params}).encode()
		mask = os.urandom(4)
		size = bytes([128 | len(text)]) if len(text) < 126 else bytes([254]) + struct.pack(">H", len(text))
		self.socket.sendall(b"\x81" + size + mask + bytes(sign ^ mask[at % 4] for at, sign in enumerate(text)))
		while True:
			answer = self._message()
			if answer.get("id") == self.number:
				if "error" in answer:
					raise RuntimeError(answer["error"])
				return answer["result"]

	def js(self, text):
		found = self.call("Runtime.evaluate", expression=text, returnByValue=True)
		if "exceptionDetails" in found:
			raise RuntimeError(found["exceptionDetails"])
		return found["result"].get("value")

	def press(self, element, wait=1.0):
		"""Press the element a piece of script gives."""
		at = self.js("(()=>{const e=" + element + ";if(!e)return null;e.scrollIntoView({block:'center'});const r=e.getBoundingClientRect();"
			"return [r.x+r.width/2,r.y+r.height/2]})()")
		if at:
			for kind in ("mousePressed", "mouseReleased"):
				self.call("Input.dispatchMouseEvent", type=kind, x=at[0], y=at[1], button="left", clickCount=1)
			time.sleep(wait)
		return bool(at)

	def button(self, text, wait=1.0):
		return self.press("[...document.querySelectorAll('button,[role=tab]')].filter(e=>(e.innerText||'').trim()==" + json.dumps(text) + ").pop()", wait)

	def key(self, name, code, wait=0.5):
		for kind in ("keyDown", "keyUp"):
			self.call("Input.dispatchKeyEvent", type=kind, key=name, code=name, windowsVirtualKeyCode=code)
		time.sleep(wait)

	def type(self, text):
		self.js("document.getElementById('dynamic-textarea').focus()")
		self.call("Input.insertText", text=text)

	def say(self, text, wait):
		self.type(text)
		time.sleep(0.3)
		self.key("Enter", 13, wait)

	def go(self, route, wait=1.0):
		self.js(f"location.hash='#/{route}'")
		time.sleep(wait)


# --- The stand-in for the model ---

class Model(http.server.BaseHTTPRequestHandler):
	def log_message(self, *args):
		pass

	def do_GET(self):
		body = json.dumps({"object": "list", "data": [{"id": "made-up", "object": "model"}]}).encode()
		self.send_response(200)
		self.send_header("Content-Type", "application/json")
		self.send_header("Content-Length", str(len(body)))
		self.end_headers()
		self.wfile.write(body)

	def do_POST(self):
		body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
		asked = next((m["content"] for m in reversed(body["messages"]) if m["role"] == "user"), "")
		asked = asked if isinstance(asked, str) else " ".join(part.get("text", "") for part in asked)
		after, number = body["messages"][-1]["role"] == "tool", os.urandom(4).hex()
		self.send_response(200)
		self.send_header("Content-Type", "text/event-stream")
		self.end_headers()

		def send(delta, end=None):
			self.wfile.write(("data: " + json.dumps({"id": number, "object": "chat.completion.chunk", "model": "made-up", "created": 1,
				"choices": [{"index": 0, "delta": delta, "finish_reason": end}]}) + "\n\n").encode())
			self.wfile.flush()
		try:
			if "SLOW" in asked and not after:
				for count in range(120):
					send({"role": "assistant", "content": f"Line {count}.\n\n"})
					time.sleep(0.5)
				send({}, "stop")
			elif "TOOL" in asked and not after:
				shell = next(t["function"]["name"] for t in body.get("tools", []) if t["function"]["name"].endswith("shell"))
				send({"role": "assistant", "content": "I will look at the folder."})
				send({"tool_calls": [{"index": 0, "id": "call_1", "type": "function", "function": {"name": shell, "arguments": json.dumps({"command": "echo hello"})}}]})
				send({}, "tool_calls")
			else:
				send({"role": "assistant", "content": "## A heading\n\nHere is **the** answer.\n\n- one\n- two\n\n```python\nprint('hi')\n```\n\nThat is all."})
				send({}, "stop")
			self.wfile.write(b"data: [DONE]\n\n")
		except OSError:
			pass


# --- Goose on a desktop of its own ---

class _Startup(ctypes.Structure):
	_fields_ = [("cb", w.DWORD), ("reserved", w.LPWSTR), ("desktop", w.LPWSTR), ("title", w.LPWSTR)] + [
		(name, w.DWORD) for name in ("x", "y", "width", "height", "columns", "rows", "fill", "flags")] + [
		("show", w.WORD), ("size2", w.WORD), ("more", w.LPVOID), ("input", w.HANDLE), ("output", w.HANDLE), ("error", w.HANDLE)]


class _Process(ctypes.Structure):
	_fields_ = [("process", w.HANDLE), ("thread", w.HANDLE), ("pid", w.DWORD), ("tid", w.DWORD)]


class _Limits(ctypes.Structure):
	_fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("flags", w.DWORD), ("c", ctypes.c_size_t), ("d", ctypes.c_size_t), ("e", w.DWORD),
		("f", ctypes.c_size_t), ("g", w.DWORD), ("h", w.DWORD), ("io", ctypes.c_uint64 * 6), ("m", ctypes.c_size_t * 4)]


def freePort():
	with socket.socket() as found:
		found.bind(("127.0.0.1", 0))
		return found.getsockname()[1]


def startGoose(folder, modelPort, setUp):
	"""(the process, its job, its debugging port). Everything ends with the job."""
	data, port = os.path.join(folder, "window"), freePort()
	os.makedirs(data)
	env = dict(os.environ, GOOSE_PATH_ROOT=folder)
	if setUp:
		config = os.path.join(folder, "config")
		os.makedirs(os.path.join(config, "custom_providers"))
		with open(goose.providerPath(config), "w", encoding="utf-8") as f:
			f.write(goose.providerText(modelPort, "k" * 32, "made-up", 32000))
		with open(os.path.join(config, "config.yaml"), "w", encoding="utf-8") as f:
			f.write(goose.withSettings("", "made-up")[0])
	env = goose.environment(env, "made-up")
	if not setUp:
		env.pop("GOOSE_PROVIDER"), env.pop("GOOSE_MODEL")
	block = ctypes.create_unicode_buffer("\0".join(f"{name}={value}" for name, value in sorted(env.items(), key=lambda pair: pair[0].upper())) + "\0\0")
	start, made = _Startup(cb=ctypes.sizeof(_Startup), desktop="WinSta0\\" + DESKTOP), _Process()
	command = f'"{goose.desktop()}" --user-data-dir="{data}" --remote-debugging-port={port} --force-renderer-accessibility'
	kernel32.CreateJobObjectW.restype = w.HANDLE
	job = kernel32.CreateJobObjectW(None, None)
	limits = _Limits(flags=0x2000)  # all of it ends when the job is closed
	kernel32.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD]
	assert kernel32.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)), ctypes.get_last_error()
	assert kernel32.CreateProcessW(None, ctypes.create_unicode_buffer(command), None, None, False, 0x404, block, folder,
		ctypes.byref(start), ctypes.byref(made)), ctypes.get_last_error()
	kernel32.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
	assert kernel32.AssignProcessToJobObject(job, made.process), ctypes.get_last_error()
	kernel32.ResumeThread(w.HANDLE(made.thread))
	return made, job, port


def endGoose(started):
	kernel32.TerminateJobObject(w.HANDLE(started[1]), 0)
	kernel32.WaitForSingleObject(w.HANDLE(started[0].process), 5000)


# --- Its window through IAccessible2, as NVDA has it ---

def reader():
	"""A function that gives the window's document as a node of claw/goosewindow.py."""
	import comtypes
	import comtypes.client
	from comtypes import BSTR, COMMETHOD, GUID, HRESULT, IServiceProvider, IUnknown
	comtypes.client.GetModule("oleacc.dll")
	from comtypes.gen.Accessibility import IAccessible

	def out(name, kind, *more):
		return COMMETHOD([], HRESULT, name, *more, (["out"], P(kind)))

	class IA2(IAccessible):  # IAccessible2.idl, in its order
		_iid_ = GUID("{E89F726E-C4F4-4c19-BB19-B647D7FA8478}")
		_idlflags_ = []
		_methods_ = [
			out("nRelations", L), out("relation", P(IUnknown), (["in"], L)),
			COMMETHOD([], HRESULT, "relations", (["in"], L), (["in"], ctypes.c_void_p), (["in"], P(L))), out("role", L),
			COMMETHOD([], HRESULT, "scrollTo", (["in"], L)), COMMETHOD([], HRESULT, "scrollToPoint", (["in"], L), (["in"], L), (["in"], L)),
			COMMETHOD([], HRESULT, "groupPosition", (["out"], P(L)), (["out"], P(L)), (["out"], P(L))), out("ia2states", L),
			out("extendedRole", BSTR), out("localizedExtendedRole", BSTR), out("nExtendedStates", L),
			COMMETHOD([], HRESULT, "extendedStates", (["in"], L), (["in"], ctypes.c_void_p), (["in"], P(L))),
			COMMETHOD([], HRESULT, "localizedExtendedStates", (["in"], L), (["in"], ctypes.c_void_p), (["in"], P(L))),
			out("uniqueID", L), out("windowHandle", w.HWND), out("indexInParent", L), COMMETHOD([], HRESULT, "locale", (["in"], ctypes.c_void_p)),
			out("attributes", BSTR)]
	library = ctypes.WinDLL(sorted(glob.glob(r"C:\Program Files*\NVDA\lib\*\x64\IAccessible2proxy.dll"))[-1])
	factory, cookie, number, ole = P(IUnknown)(), w.DWORD(), GUID.create_new(), ctypes.oledll.ole32
	assert not library.DllGetClassObject(ctypes.byref(IA2._iid_), ctypes.byref(IUnknown._iid_), ctypes.byref(factory))
	ole.CoRegisterClassObject(ctypes.byref(number), factory, 1, 1, ctypes.byref(cookie))
	ole.CoRegisterPSClsid(ctypes.byref(IA2._iid_), ctypes.byref(number))  # for this process only

	def second(acc):
		return acc.QueryInterface(IServiceProvider).QueryService(IAccessible._iid_, IA2)

	def children(acc):
		return W.comChildren(acc, IAccessible)

	def parent(acc):
		return W.comParent(acc, IAccessible)

	def page():
		found, kind = [], ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)

		def inner(handle, _more):
			name = ctypes.create_unicode_buffer(100)
			user32.GetClassNameW(w.HWND(handle), name, 100)
			if name.value == "Chrome_RenderWidgetHostHWND":
				found.append(handle)
			return True

		def outer(handle, _more):
			if user32.IsWindowVisible(w.HWND(handle)):
				user32.EnumChildWindows(w.HWND(handle), kind(inner), 0)
			return True
		user32.EnumDesktopWindows.argtypes = [w.HANDLE, kind, w.LPARAM]
		user32.EnumDesktopWindows(page.desktop, kind(outer), 0)
		acc = P(IAccessible)()
		ctypes.oledll.oleacc.AccessibleObjectFromWindow(w.HWND(found[0]), L(-4), ctypes.byref(IAccessible._iid_), ctypes.byref(acc))
		return W.ComNode(acc, (children, parent, second))
	return page


def kept(node):
	attrs = {key: value for key, value in node.attrs.items() if key in ("tag", "class", "id", "xml-roles", "name-from", "live") and value}
	text = "".join(key + ":" + value.replace("\\", "\\\\").replace(":", "\\:").replace(";", "\\;") + ";" for key, value in attrs.items())
	value = "" if node.role == W.DOCUMENT else node.value
	return [node.role, node.raw.replace(os.path.expanduser("~"), "C:\\Users\\me"), value, node.states, text, [kept(child) for child in node.children]]


def main():
	if not goose.desktop():
		print("Goose is not on this computer.")
		return 1
	user32.CreateDesktopW.restype = w.HANDLE
	user32.CreateDesktopW.argtypes = [w.LPCWSTR, w.LPVOID, w.LPVOID, w.DWORD, w.DWORD, w.LPVOID]
	desktop = user32.CreateDesktopW(DESKTOP, None, None, 0, 0x10000000, None)
	user32.SetThreadDesktop.argtypes = [w.HANDLE]
	assert desktop and user32.SetThreadDesktop(desktop), ctypes.get_last_error()  # before anything of COM in this thread
	read = reader()
	read.desktop = desktop
	server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Model)
	threading.Thread(target=server.serve_forever, daemon=True).start()
	folder, started, windows, wrong, times = tempfile.mkdtemp(prefix="vc-goosewindow-"), None, {}, [], []

	clock = W.Watch()

	def check(what, right, more=""):
		print(("right: " if right else "WRONG: ") + what + (f" ({more})" if more != "" else ""))
		if not right:
			wrong.append(what)

	def see(name):
		began = time.perf_counter()
		clock.news(W.Look(read(), whole=False))
		first = time.perf_counter() - began
		began = time.perf_counter()
		clock.news(W.Look(read(), whole=False))  # the same again, as most looks are
		times.append((time.perf_counter() - began, name, first))
		look, root = W.Look(read()), read()
		windows[name] = kept(root)
		for part in W._walk(root, 5000):
			if part.role in W.ENTRIES + W.TOGGLES + (W.BUTTON, W.MENUBUTTON) and not part.name and not W.nameOf(part)[0]:
				check(f"a name for every control of {name}", False, part.klass[:60])
		return look

	def open_(setUp, home):
		nonlocal started
		started = startGoose(os.path.join(folder, home), server.server_port, setUp)
		for _count in range(60):
			time.sleep(0.5)
			try:
				page = Page(started[2])
				if page.js("document.querySelectorAll('h1,textarea').length"):
					time.sleep(1)
					return page
			except (OSError, StopIteration):
				pass
		raise RuntimeError("Goose's window did not come")
	try:
		open_(False, "new")
		look = see("first")
		areas = [W.areaName(part) for part in W._walk(look.root, 2000) if W.clickRole(part.klass)]
		check("the first screen's two choices are found", len(areas) == 2, areas)
		endGoose(started)
		page = open_(True, "home")
		look = see("home")
		check("the message box is found and named", look.box is not None and W.nameOf(look.box)[0] == "Message to Goose")
		watch = W.Watch()
		watch.news(look)
		page.say("Tell me something", 3)
		look = see("answer")
		print("   said:", watch.news(look))
		check("the answer is read whole", W.readBack(look, 0) == "Goose: A heading\nHere is the answer.\none\ntwo\nCode: print('hi')\nThat is all.", repr(W.readBack(look, 0)))
		page.say("TOOL please", 3)
		look = see("permission")
		print("   said:", watch.news(look))
		question = look.question()
		check("the question is found", question is not None and [a.name for a in question[1]] == ["Allow Once", "Always Allow", "Deny"])
		question[1][0].focus()
		time.sleep(0.5)
		check("the focus goes to its first answer", page.js("document.activeElement.innerText") == "Allow Once", page.js("document.activeElement.outerHTML.slice(0,60)"))
		question[1][-1].press()  # Deny: nothing Goose wanted is done
		time.sleep(2.5)
		look = see("denied")
		print("   said:", watch.news(look))
		check("Deny was taken", look.question() is None and not look.busy)
		page.say("SLOW please", 2.5)
		look = see("running")
		print("   said:", watch.news(look))
		check("Goose is seen at work", look.busy and look.stop is not None, W.stateText(look))
		look.stop.press()
		time.sleep(1.5)
		look = see("stopped")
		print("   said:", watch.news(look))
		check("the stop is taken", not look.busy)
		page.type("/")
		time.sleep(1)
		look = see("list")
		first = W.suggestion(look.suggestions) if look.suggestions is not None else ""
		page.key("ArrowDown", 40)
		look = see("list2")
		check("the list that / opens is said as it moves", bool(first) and W.suggestion(look.suggestions) not in ("", first), first)
		page.key("Escape", 27)
		page.key("Backspace", 8)
		page.press("[...document.querySelectorAll('button')].filter(b=>b.querySelector('.lucide-bug'))[0]")
		look = see("diagnostics")
		check("a window drawn over the page is seen", look.overlay is not None and W.overlayTitle(look.overlay) == "Report a Problem")
		W.firstControl(look.overlay).focus()
		time.sleep(0.4)
		check("the focus goes into it", page.js("document.activeElement.innerText") == "Cancel")
		page.button("Cancel")
		page.press("[...document.querySelectorAll('button')].filter(b=>b.innerText.trim()=='6')[0]")
		see("extensionsMenu")
		page.key("Escape", 27)
		page.go("sessions", 1.5)
		look = see("sessions")
		rows = look.chats
		check("the sidebar's chats are found", len(rows) == 1, [W.chatName(row) for row in rows])
		rows[0].press()
		time.sleep(1.5)
		check("a chat of the sidebar opens with a press", page.js("location.hash").startswith("#/pair"), page.js("location.hash"))
		page.go("sessions")
		page.press("document.querySelector('button[title=\"Edit session name\"]')")
		see("rename")
		page.button("Cancel")
		for route in ("recipes", "skills", "apps", "schedules", "extensions", "configure-providers"):
			page.go(route)
			see(route)
			if route in ("recipes", "schedules"):
				page.button("Create Recipe" if route == "recipes" else "Create Schedule")
				see(route + "New")
				page.button("Close" if route == "recipes" else "Cancel")
			elif route == "extensions":
				page.button("Add custom extension")
				see("extensionNew")
				page.key("Escape", 27)
		page.go("settings", 1.2)
		for tab in page.js("[...document.querySelectorAll('[role=tab]')].map(e=>e.innerText)"):
			page.button(tab, 0.8)
			see("settings" + tab.replace(" ", ""))
			if tab == "Models":
				page.button("Switch models")
				see("switchModels")
				page.key("Escape", 27)
		times.sort()
		print(f"A look takes {times[len(times) // 2][0] * 1000:.0f} ms in the middle, at most {times[-1][0] * 1000:.0f} ({times[-1][1]}), then "
			f"{times[-2][0] * 1000:.0f} ({times[-2][1]}); right after a change at most {max(t[2] for t in times) * 1000:.0f}. {len(windows)} windows read.")
		print("   ", ", ".join(f"{name} {steady * 1000:.0f}" for steady, name, _first in times[-10:]))
	finally:
		if started:
			endGoose(started)
		server.shutdown()
		time.sleep(0.5)
		shutil.rmtree(folder, ignore_errors=True)
	if "--write" in sys.argv:
		with open(os.path.join(HERE, "goosewindow.json"), "w", encoding="utf-8", newline="\n") as f:
			json.dump(windows, f, ensure_ascii=False, separators=(",", ":"))
	print("All right." if not wrong else f"{len(wrong)} wrong: " + "; ".join(sorted(set(wrong))))
	return bool(wrong)


if __name__ == "__main__":
	sys.exit(main())
