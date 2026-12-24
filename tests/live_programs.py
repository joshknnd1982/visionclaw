# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Whether a new program with a window that Goose's model writes does what was asked for, with the requests of tests/eval/programs-mean.json. Outside NVDA, in a folder of the
script's own that is deleted; the real Goose, a real model on the processor alone (no graphics card).

  python -u tests/live_programs.py MODEL.gguf ENGINE [plain|brief] [only] [warm] [dev|held] [ID ...]

  python -u tests/live_programs.py MODEL.gguf ENGINE change [free] [ID ...]

change: a program that is there is changed as a person asks for it ("make it say the kilometers too"), with the requests of tests/eval/programs-change.json: the model is handed the program and writes it
from its first step (goosetools.py, changing); free: it has the program beside its task and goes its own way, as a model does that is not held to writing. About a minute and a half each.

plain: Goose is handed the user's words, as until 1.31.0. brief: the model is asked first, in one small form, what the program is given and what it tells (claw/purpose.py), and Goose
is handed that too. only: nothing is written, the forms are shown and judged. warm: the model chooses its words at 0.8, the engine's own, as until 1.31.0, and not at goose.FILE_TEMPERATURE. Two to four minutes for each program.

Each program is started where nobody sees it (a desktop of its own), its fields are filled as the file says, its buttons are pressed, and every text it shows then, also in a message
box, is held against what it has to tell. What was found is printed, and with VC_KEEP=FOLDER the programs are kept."""
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

import harness  # noqa: F401
from live_goosehints import put, python, tidy, wrong
from visionClaw import psrun
from visionClaw.claw import accessible, goose, goosehints, gooserun, goosetask, languages, modelrelay, reading, trystart

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = 19000 + os.getpid() % 900
# Put before the launcher of claw/trystart.py's place of its own: fills the fields, presses each button, and writes every text that is there afterwards.
DRIVE = '''import ctypes, json, os, re, runpy, sys, threading
from ctypes import wintypes
user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.CreateDesktopW.restype = wintypes.HANDLE
user32.CreateDesktopW.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
user32.SetThreadDesktop.argtypes = [wintypes.HANDLE]
if not user32.SetThreadDesktop(user32.CreateDesktopW("VisionClawDrive%d" % os.getpid(), None, None, 0, 0x10000000, None)):
	os._exit(5)
late = threading.Timer(12, lambda: os._exit(6))
late.daemon = True
late.start()
import wx, wx.adv
types, seen = json.loads(sys.argv[2]), []
def shown(message="", caption="", *a, **k):
	seen.append(str(message))
	return wx.ID_OK
wx.MessageBox = shown
class Box(wx.MessageDialog):
	def __init__(self, parent, message="", *a, **k):
		super().__init__(parent, str(message))
		self.said = str(message)
	def ShowModal(self):
		seen.append(self.said)
		return wx.ID_OK
wx.MessageDialog = Box
def everything(window):
	for child in window.GetChildren():
		yield child
		yield from everything(child)
def now():
	return [item for top in wx.GetTopLevelWindows() for item in everything(top)]
def texts():
	out, label = [], ""
	for item in now():
		if isinstance(item, wx.TextCtrl) and not item.IsEditable():
			out.append(label + " " + item.GetValue())
		elif isinstance(item, (wx.StaticText, wx.StaticBox)):
			out.append(item.GetLabel())
		label = item.GetLabel() if isinstance(item, wx.StaticText) else label if isinstance(item, (wx.Panel, wx.Gauge)) else ""
		if isinstance(item, wx.ListBox):
			out += item.GetStrings()
	return out
def fill():
	label = ""
	for item in now():
		if isinstance(item, wx.StaticText):
			label = item.GetLabel()
		elif isinstance(item, (wx.TextCtrl, wx.SpinCtrl, wx.SpinCtrlDouble)) and (not isinstance(item, wx.TextCtrl) or item.IsEditable()) and item.GetParent() is not None and not isinstance(item.GetParent(), (wx.SpinCtrl, wx.ComboBox)):
			value = next(value for words, value in types if re.search(words, label, re.I))
			try:
				item.SetValue(value)
			except TypeError:
				item.SetValue(float(value) if "." in value else int(value))
			label = ""
def go():
	report = {"before": texts(), "buttons": [], "fields": [item.GetLabel() for item in now() if isinstance(item, wx.StaticText)]}
	fill()
	for button in [item for item in now() if isinstance(item, wx.Button)]:
		report["buttons"].append(button.GetLabelText())
		if re.search(r"clear|reset|close|exit|quit|delete|remove|open|browse|load|save", button.GetLabelText(), re.I):
			continue
		event = wx.CommandEvent(wx.wxEVT_BUTTON, button.GetId())
		event.SetEventObject(button)
		button.GetEventHandler().ProcessEvent(event)
	report["after"] = [text for text in texts() if text not in report["before"]] + seen
	print("REPORT " + json.dumps(report), flush=True)
	os._exit(0)
real = wx.App.MainLoop
def loop(app, *a, **k):
	wx.CallLater(500, go)
	return real(app, *a, **k)
wx.App.MainLoop = loop
path = sys.argv[1]
sys.argv = [path]
sys.path[0] = os.path.dirname(path)
os.chdir(sys.path[0])
runpy.run_path(path, run_name="__main__")
'''


def tried(folder, base, program):
	"""What a program shows once it was given something: the report, or the error it stopped with."""
	target = os.path.join(base, "drive")
	shutil.rmtree(target, ignore_errors=True)
	trystart.copy(folder, target)
	put(base, "vc_drive.py", DRIVE)
	found = gooserun.find(folder)
	if not found:
		return {"error": "no program was written"}
	done = psrun.native(sys.executable, [os.path.join(base, "vc_drive.py"), os.path.join(target, os.path.relpath(found[0].path, folder)), json.dumps(program["types"])], timeout=25, cwd=target, env=dict(psrun.childEnvironment(), VISIONCLAW_TRY="1", PYTHONIOENCODING="utf-8"))
	said = re.search(r"^REPORT (.*)$", str(done.out or ""), re.MULTILINE)
	return json.loads(said.group(1)) if said else {"error": " ".join(str(done.err or f"ended with {done.exit}").split())[-300:]}


def fits(groups, said):
	return all(any(word in " ".join(said).lower() for word in group) for group in groups)


def asker(port):
	"""ask(system, user, schema, room): one small form of the engine, as claw/llm.py asks it."""
	def ask(system, user, schema, room=300):
		body = {"model": "m", "temperature": 0, "max_tokens": room, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}], "chat_template_kwargs": {"enable_thinking": False},
			"response_format": {"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": schema}}}
		request = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
		with urllib.request.urlopen(request, timeout=600) as answer:
			return json.loads(json.loads(answer.read())["choices"][0]["message"]["content"])
	return ask


def main():
	sys.stdout.reconfigure(errors="replace")
	words = sys.argv[3:]
	change_, free = "change" in words, "free" in words
	with open(os.path.join(HERE, "eval", "programs-change.json" if change_ else "programs-mean.json"), encoding="utf-8") as f:
		programs = [item for item in json.load(f)["programs"] if (item["id"] in words or not [one for one in words if one not in ("plain", "brief", "only", "warm", "dev", "held", "change", "free")]) and (item.get("set") in words or not {"dev", "held"} & set(words))]
	briefly, only = "plain" not in words and not change_, "only" in words
	if briefly:
		from visionClaw.claw import purpose
	base = tempfile.mkdtemp(prefix="visionclaw-programs-")
	child = relay = None
	must, path, table = [""], [""], []
	try:
		child = subprocess.Popen([os.path.join(sys.argv[2], "vcengine.exe"), "-m", sys.argv[1], "--host", "127.0.0.1", "--port", str(PORT), "-c", "12288", "--device", "none", "--jinja", "--no-warmup", "-np", "1", "-t", "7"],
			stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW)
		for _try in range(240):
			try:
				if urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=2).status == 200:
					break
			except OSError:
				time.sleep(0.5)
		ask = asker(PORT)

		def change(body):
			made = goose.question(dict(body, temperature=0.8) if "warm" in words else body, False)
			if must[0] and body.get("tools"):
				made, must[0] = goose.onlyTool(made, must[0], path[0] or goose.firstFiles("python")), ""
			return goose.longest(made, 0, 12288)

		relay = modelrelay.Relay(lambda cancel: contextlib.nullcontext(("127.0.0.1", PORT)), "live", change=change)
		config = goose.configFolder({"GOOSE_PATH_ROOT": base})
		os.makedirs(os.path.dirname(goose.providerPath(config)))
		put(os.path.dirname(goose.providerPath(config)), os.path.basename(goose.providerPath(config)), goose.providerText(relay.port, "live", "test", 12288))
		plain = goose.environment(dict(psrun.childEnvironment(), GOOSE_PATH_ROOT=base), "test", goose.POWERSHELL)
		for program in programs:
			what, name = program["request"], program["id"]
			print(f"\n{name}: {what}", flush=True)
			made = None
			if briefly:
				started = time.monotonic()
				made = purpose.of(what, ask)
				good = made is not None and fits(program["gives"], made.gives) and fits(program["tells"], made.tells)
				print(f"  the brief ({time.monotonic() - started:.0f} s, {'fits' if good else 'DOES NOT FIT'}): {made.said() if made else None}\n    {made and made.how!r}, name {made and made.title!r}", flush=True)
				if only:
					table.append((name, good))
					continue
			folder = os.path.join(base, "projects", name)
			os.makedirs(os.path.join(folder, ".git"))
			put(folder, "AGENTS.md", goose.agentsText(name, what, goose.POWERSHELL))
			there = {program["file"]: program["program"]} if change_ else {}
			for one, text in there.items():
				put(folder, one, text)
				path[0] = one
			goosehints.write(folder, name, goosehints.notes(what, languages.PYTHON, there, (), python(), "Windows 11", fresh=not there), reading.GOOSE_NOTES)
			task = "\n\n".join(part for part in (
				what, made.forModel() if made else "", accessible.says(languages.PYTHON, True, window=accessible.aloud(what)), languages.kit(languages.PYTHON, "Python", lambda program: sys.executable).says,
				goose.WRITE_IT if not there else goose.isNow(there) if free else goose.writeAgain(path[0], there[path[0]])) if part)
			must[0] = "" if free else goose.WRITE
			run = goosetask.Run(
				folder, lambda: psrun.Talking(goose.program(), ["acp"], cwd=folder, env=dict(plain, **goosehints.environment(folder))),
				lambda question, labels: (print("    ASKED: " + question[:300], flush=True), labels.index(goosetask.LABELS[goosetask.NO]))[1], say=lambda text: print("    " + text[:260], flush=True),
				enough=lambda tool, given, done, said: done and tool == goose.WRITE and not free, wrote=lambda given: goose.mend(folder, given))
			relay.stuck = run.stuck
			started = time.monotonic()
			out = run.go(task, None, goose.sessionMeta(title="programs"), "", timeout=900.0)
			took = time.monotonic() - started
			report = tried(folder, base, program)
			after = report.get("after") or []
			does = any(re.search(program["hears"], text, re.IGNORECASE) for text in after) and (not program.get("still") or any(re.search(program["still"], text, re.IGNORECASE) for text in after))
			if there and not goose.wholeVersion(path[0], there[path[0]], accessible.read(os.path.join(folder, path[0]))):
				print("    not a whole version of it: VisionClaw would put the file back", flush=True)
			print(f"  {out.reason} {out.detail} after {took:.0f} s. {'DOES WHAT WAS ASKED' if does else 'DOES NOT DO IT'}", flush=True)
			print(f"    fields {report.get('fields')}, buttons {report.get('buttons')}\n    then it shows {after} {report.get('error', '')}", flush=True)
			for fault in wrong(folder, base):
				print("    - " + fault, flush=True)
			table.append((name, does, round(took)))
			if os.environ.get("VC_KEEP"):
				shutil.copytree(folder, os.path.join(os.environ["VC_KEEP"], name + (" brief" if made else " plain")), dirs_exist_ok=True, ignore=shutil.ignore_patterns(".git"))
		print(f"\n{sum(1 for row in table if row[1])} of {len(table)}: " + ", ".join(f"{row[0]} {'yes' if row[1] else 'NO'}" for row in table))
	finally:
		if relay is not None:
			relay.close()
		if child is not None:
			child.terminate()
			child.wait()
		shutil.rmtree(base, onerror=tidy)


if __name__ == "__main__":
	main()
