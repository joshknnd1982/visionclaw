# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The real Goose with a project's .goosehints and the notes beside it (claw/goosehints.py). Outside NVDA, in a folder of the script's own that is deleted.

  python -u tests/live_goosehints.py                          a scripted model, about ten seconds: whether Goose puts the user's hints, the notes, the hints
                                                              for every project and VisionClaw's file beside somebody else's before the model, at every step
  python -u tests/live_goosehints.py MODEL.gguf ENGINE [holds] [with|without] [TASK ...]   a real model on the processor alone (no graphics card) writes the first version of small
                                                              programs, once without the notes and once with them; plain code says what is still wrong with each
                                                              after what VisionClaw mends the moment a file is written. holds: it writes from its first step on, as Qwen3 14B is asked to. Two to four minutes for each

Goose works with settings of its own under that folder (GOOSE_PATH_ROOT), in the mode that asks before every tool; only writing inside the project and commands that
only look are allowed. A program with a window is started where nobody sees it (claw/trystart.py). It needs Goose on this computer."""
import contextlib
import http.server
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

import harness  # noqa: F401
from visionClaw import psrun
from visionClaw.claw import accessible, codeplan, goose, goosehints, gooserun, goosetask, languages, modelrelay, pscheck, pyorder, reading, trystart

TASKS = {
	# name: (what the user asks, the files that are there already)
	"miles": ("write a program with a window in Python that turns miles into kilometres and keeps the last ten results", {}),
	"tea": ("write a tea timer with a window in Python: I type the minutes, it counts down, and it beeps at the end", {}),
	"shopping": ("add a button that takes the chosen item off the list, and keep the list for the next time", {"shopping.py": (
		"import wx\n\n\nclass Shopping(wx.Frame):\n\tdef __init__(self):\n\t\tsuper().__init__(None, title=\"Shopping list\")\n\t\tpanel = wx.Panel(self)\n\t\tsizer = wx.BoxSizer(wx.VERTICAL)\n"
		"\t\tsizer.Add(wx.StaticText(panel, label=\"&New item\"))\n\t\tself.item = wx.TextCtrl(panel)\n\t\tsizer.Add(self.item, 0, wx.EXPAND)\n\t\tadd = wx.Button(panel, label=\"&Add\")\n\t\tsizer.Add(add)\n"
		"\t\tsizer.Add(wx.StaticText(panel, label=\"&List\"))\n\t\tself.list = wx.ListBox(panel)\n\t\tsizer.Add(self.list, 1, wx.EXPAND)\n\t\tpanel.SetSizer(sizer)\n\t\tadd.Bind(wx.EVT_BUTTON, self.onAdd)\n\n"
		"\tdef onAdd(self, event):\n\t\ttext = self.item.GetValue().strip()\n\t\tif text:\n\t\t\tself.list.Append(text)\n\t\t\tself.list.SetSelection(self.list.GetCount() - 1)\n\t\t\tself.item.Clear()\n\t\t\tself.list.SetFocus()\n\n\n"
		"if __name__ == \"__main__\":\n\tapp = wx.App()\n\tShopping().Show()\n\tapp.MainLoop()\n")}),
	# These two were written after the notes were corrected from what the first four showed, and before anything was run on them.
	"tip": ("write a tip calculator with a window in Python: I type the bill, choose the percent from a list, and hear the tip and the total", {}),
	"words": ("write a program with a window in Python that counts the words and letters of a text I paste, and shows the five longest words", {}),
	"quiz": ("write a quiz in Python for the command line with five questions about birds, which keeps the best score", {}),
}
systems = []


class Scripted(http.server.BaseHTTPRequestHandler):
	"""An engine that keeps what it is told, looks at the folder once, and is done."""

	def log_message(self, *args):
		pass

	def do_POST(self):
		body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
		systems.append("\n".join(str(message.get("content")) for message in body["messages"] if message.get("role") == "system"))
		looked = any(message.get("role") == "tool" for message in body["messages"])
		delta, end = ({"content": "Done."}, "stop") if looked else (
			{"tool_calls": [{"index": 0, "id": "c1", "type": "function", "function": {"name": "tree", "arguments": json.dumps({"path": "."})}}]}, "tool_calls")
		self.send_response(200)
		self.send_header("Content-Type", "text/event-stream")
		self.end_headers()
		for piece, reason in ((dict(delta, role="assistant"), None), ({}, end)):
			self.wfile.write(("data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": 1, "model": "m", "choices": [{"index": 0, "delta": piece, "finish_reason": reason}]}) + "\n\n").encode())
		self.wfile.write(b"data: [DONE]\n\n")


def tidy(function, path, _info):
	os.chmod(path, stat.S_IWRITE)
	function(path)


def put(folder, name, text):
	with open(os.path.join(folder, name), "w", encoding="utf-8", newline="\n") as f:
		f.write(text)


def python():
	return (tuple(json.loads(subprocess.run([sys.executable, "-c", goosehints.PYTHON_FACTS], capture_output=True, text=True, timeout=60).stdout)), "python")


def wrong(folder, base):
	"""What plain code finds in a first version, as it is once VisionClaw mended what it mends the moment a file is written: a list of a few words each."""
	names = [name for name in os.listdir(folder) if name.endswith(".py")]
	if not names:
		return ["no program was written"]
	found = []
	for name in names:
		text = accessible.read(os.path.join(folder, name))
		try:
			compile(text, name, "exec")
		except SyntaxError as e:
			found.append(f"no valid Python: {e.msg}, line {e.lineno}")
			continue
		found += [f"undefined: {item}" for item in codeplan.undefinedNames(text)] + [f"stops: {item}" for item in pyorder.stops(text)]
	found += [f"{item.kind}: {item.text[:150]}" for item in accessible.problems(folder)]
	for program in gooserun.find(folder)[:1]:
		if not any(item.startswith("no valid") for item in found) and trystart.mayTry(folder, program):
			target = os.path.join(base, "try")
			shutil.rmtree(target, ignore_errors=True)
			trystart.copy(folder, target)
			put(base, "vc_try.py", trystart.launcher())
			done = psrun.native(sys.executable, [os.path.join(base, "vc_try.py"), os.path.join(target, os.path.relpath(program.path, folder))], timeout=20, cwd=target, env=dict(psrun.childEnvironment(), VISIONCLAW_TRY="1"))
			fault = trystart.wrong(done.err, done.exit, target)
			if fault:
				found.append("when it is used: " + " ".join(fault.split())[-260:])
	return found


def main():
	sys.stdout.reconfigure(errors="replace")
	base = tempfile.mkdtemp(prefix="visionclaw-goosehints-")
	child = server = relay = None
	must, read = [""], []
	real = len(sys.argv) > 2
	try:
		if real:
			port = 18941
			child = subprocess.Popen([os.path.join(sys.argv[2], "vcengine.exe"), "-m", sys.argv[1], "--host", "127.0.0.1", "--port", str(port), "-c", "16384", "--device", "none", "--jinja", "--no-warmup", "-np", "1", "-t", "7"],
				stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW)
			for _try in range(240):
				try:
					if urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2).status == 200:
						break
				except OSError:
					time.sleep(0.5)
		else:
			server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Scripted)
			threading.Thread(target=server.serve_forever, daemon=True).start()
			port = server.server_address[1]

		def change(body):
			made = goose.question(dict(body, temperature=0), False)
			if must[0] and body.get("tools"):
				made, must[0] = goose.onlyTool(made, must[0]), ""
			read.append(len(json.dumps(made)))
			return goose.longest(made, 0, 16384)

		relay = modelrelay.Relay(lambda cancel: contextlib.nullcontext(("127.0.0.1", port)), "live", change=change)
		config = goose.configFolder({"GOOSE_PATH_ROOT": base})
		os.makedirs(os.path.dirname(goose.providerPath(config)))
		put(os.path.dirname(goose.providerPath(config)), os.path.basename(goose.providerPath(config)), goose.providerText(relay.port, "live", "test", 16384))
		plain = goose.environment(dict(psrun.childEnvironment(), GOOSE_PATH_ROOT=base), "test", goose.POWERSHELL)

		def go(folder, what, enough=None):
			env = dict(plain, **goosehints.environment(folder))
			where = pscheck.Where(cwd=folder, home=os.path.expanduser("~"), own=[folder], env=env)

			def check(command):
				"""What a command does, read by PowerShell's own parser, so that the model may read its files as in VisionClaw."""
				try:
					return pscheck.check(command, psrun.program, where)[1]
				except pscheck.CheckFailed:
					return None

			run = goosetask.Run(
				folder, lambda: psrun.Talking(goose.program(), ["acp"], cwd=folder, env=env),
				# A command that only looks passes without a question; everything that would be asked about gets a no, so that nothing is run.
				lambda question, labels: labels.index(goosetask.LABELS[goosetask.NO]), say=lambda text: print("    " + text[:260], flush=True),
				check=check, looksToo=True, enough=enough, wrote=lambda given: goose.mend(folder, given))
			relay.stuck = run.stuck
			return run.go(what, None, goose.sessionMeta(title="hints"), "", timeout=900.0)

		if not real:
			folder = os.path.join(base, "projects", "Garden")
			os.makedirs(os.path.join(folder, ".git"))
			put(folder, "AGENTS.md", goose.agentsText("Garden", "", goose.POWERSHELL))
			goosehints.writeEverywhere(config)
			given = goosehints.notes("add a game", "", {}, (), python(), "Windows 11", {"python": {"The module playsound is not on this computer.": [1, 1]}}, [goosehints.entry("2026-12-24", "write a dice game", ["dice.py"])], fresh=False)
			print("  notes:", goosehints.write(folder, "Garden", given, 6000))
			put(folder, ".goosehints", goosehints.withHint(accessible.read(os.path.join(folder, ".goosehints")), "Always use metric units.", "Garden"))
			out = go(folder, "look around")
			assert out.finished and out.used == {"tree": 1} and len(systems) == 2, (out.reason, out.detail, out.used, len(systems))
			for system in systems:
				for wanted in ("These are my global goose hints.", "uses the screen reader NVDA", "# Hints for Goose: Garden", "- Always use metric units.", "--- Content from .goosenotes/commands.md ---", "Windows PowerShell 5.1",
						"wxPython", "The module playsound is not on this computer.", "write a dice game. It made dice.py.", "## Accessibility comes first"):
					assert system.count(wanted) == 1, (wanted, system.count(wanted), system)
				assert system.index("global goose hints") < system.index("# Hints for Goose: Garden") < system.index("## Accessibility comes first") and "@.goosenotes" not in system
			print(f"  what stands before the model at every step: {len(systems[0])} characters, the same both times: {systems[0] == systems[1]}")
			assert systems[0] == systems[1]
			theirs = os.path.join(base, "projects", "Theirs")
			os.makedirs(os.path.join(theirs, ".git"))
			put(theirs, ".goosehints", "Use tabs, said a stranger.\n")
			goosehints.write(theirs, "Theirs", given, 6000)
			systems.clear()
			go(theirs, "look around")
			assert "Use tabs, said a stranger." in systems[0] and "# Hints for Goose: Theirs" in systems[0] and "# Games" in systems[0], systems[0]
			print("ALL AS WANTED: Goose reads the user's hints, every note, and VisionClaw's file beside somebody else's, at every step.")
			return

		wanted, holds, table = [name for name in sys.argv[3:] if name in TASKS] or list(TASKS), "holds" in sys.argv[3:], []
		for name in wanted:
			words, files = TASKS[name]
			for arm in [arm for arm in ("without", "with") if arm in sys.argv[3:] or not {"without", "with"} & set(sys.argv[3:])]:
				folder = os.path.join(base, "projects", f"{name} {arm}")
				os.makedirs(os.path.join(folder, ".git"))
				put(folder, "AGENTS.md", goose.agentsText(name, words, goose.POWERSHELL))
				for one, text in files.items():
					put(folder, one, text)
				if arm == "with":
					goosehints.write(folder, name, goosehints.notes(words, languages.PYTHON, dict(files), (), python(), "Windows 11", fresh=not files, console="command line" in words), reading.GOOSE_NOTES)
				console = "command line" in words
				task = "\n\n".join((words, accessible.says(languages.PYTHON, True, console=console), languages.kit(languages.PYTHON, "Python", lambda program: sys.executable).says))
				if holds and not files:
					task, must[0] = task + "\n\n" + goose.WRITE_IT, goose.WRITE
				read.clear()
				print(f"{name}, {arm} the notes:", flush=True)
				started = time.monotonic()
				out = go(folder, task, lambda tool, given, done, said: done and tool == goose.WRITE and (not files or True))
				took = time.monotonic() - started
				faults = ["nothing was changed"] if files and all(accessible.read(os.path.join(folder, one)) == text for one, text in files.items()) else wrong(folder, base)
				table.append((name, arm, len(faults), round(took), len(read), sum(read)))
				print(f"  {out.reason} {out.detail} after {took:.0f} s; used {out.used}; {len(read)} questions; wrong: {len(faults)}", flush=True)
				for fault in faults:
					print("    - " + fault, flush=True)
				keep = os.environ.get("VC_KEEP")
				if keep:
					shutil.copytree(folder, os.path.join(keep, f"{name} {arm}"), dirs_exist_ok=True, ignore=shutil.ignore_patterns(".git"))
		print("\ntask, notes, things wrong, seconds, questions, characters read:")
		for row in table:
			print("  " + ", ".join(str(item) for item in row))
	finally:
		if relay is not None:
			relay.close()
		if server is not None:
			server.shutdown()
		if child is not None:
			child.terminate()
			child.wait()
		shutil.rmtree(base, onerror=tidy)


if __name__ == "__main__":
	main()
