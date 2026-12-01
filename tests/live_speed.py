# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""How fast a real model writes on this computer, started the way VisionClaw starts it (claw/runtime.py: the graphics
setting, a model larger than the card shared with the processor), next to what claw/fitcheck.py guesses for it.

	python -u tests/live_speed.py MODELSFOLDER MODELID [MODELID ...]

Each model is loaded, timed while loading, and asked four everyday things with thinking off: an answer worded for the
ear, one small form, a description of a drawn window (for a model that sees), and a longer answer. The engine's own
timings are read for each: how many pieces of the request it read a second, how many pieces it wrote a second, and the
words of the answer a second. Nothing is changed on the computer; the engine is stopped at the end. Run it with nothing
else heavy running, and run it twice: the first load of a large model reads it from the drive. A run beside another
engine, such as an evaluation, is said to be not clean: the graphics card is shared."""
import ctypes
import http.client
import subprocess
import json
import os
import statistics
import sys
import time
from ctypes import wintypes

from PIL import Image, ImageDraw

import harness
from live_orchestrator import OneModelCatalog
from visionClaw.claw import backend, catalog, fitcheck, prompts, runtime
from visionClaw.claw.catalog import CODER, VISION
from visionClaw.engine import imageMessages, prepareImage

CONTEXT = 8192


def ramGb():
	class Status(ctypes.Structure):
		_fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD)] + [
			(name, ctypes.c_ulonglong) for name in ("total", "avail", "totalPage", "availPage", "totalVirtual", "availVirtual",
				"availExtended")]
	status = Status()
	status.dwLength = ctypes.sizeof(status)
	ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
	return status.total / 2 ** 30


def engines():
	"""The process ids of every engine running on this computer: a run beside another one shares the graphics card, and
	its speed says nothing about the model."""
	try:
		out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq vcengine.exe", "/FO", "CSV", "/NH"], capture_output=True,
			text=True, timeout=30).stdout
	except (OSError, subprocess.SubprocessError):
		return None
	return {int(line.split('","')[1]) for line in out.splitlines() if line.startswith('"vcengine.exe"')}


def window():
	image = Image.new("RGB", (520, 220), (240, 240, 240))
	draw = ImageDraw.Draw(image)
	draw.rectangle((0, 0, 520, 30), fill=(255, 255, 255))
	draw.text((10, 9), "Notepad", fill=(0, 0, 0))
	draw.text((30, 60), "Do you want to save changes to Shopping list.txt?", fill=(0, 40, 140))
	for i, (label, focused) in enumerate((("Save", True), ("Don't Save", False), ("Cancel", False))):
		x = 170 + i * 115
		draw.rectangle((x, 160, x + 100, 190), fill=(225, 238, 252) if focused else (253, 253, 253),
			outline=(0, 120, 215) if focused else (170, 170, 170), width=3 if focused else 1)
		draw.text((x + 20, 170), label, fill=(0, 0, 0))
	return image


FORM = {"type": "json_schema", "json_schema": {"name": "choice", "strict": True, "schema": {
	"type": "object", "additionalProperties": False, "required": ["job"],
	"properties": {"job": {"type": "string", "enum": [
		"change_setting", "run_command", "look_up", "describe", "click_item", "open_thing", "read_place", "about_focus",
		"write_addon", "explain_keys", "scroll_view", "version_info"]}}}}}


def asks(role):
	"""(what, messages, at most this many pieces, extra request fields) for a model of this role."""
	found = [
		("answer", [{"role": "system", "content": prompts.speaking("answer")}, {"role": "user", "content": (
			"How do I hear the title of the window I am in with NVDA, and what happens when I press that key twice?")}],
			200, {}),
		("form", [{"role": "system", "content": "Choose the job that does what the user asked."},
			{"role": "user", "content": "The user asked: make NVDA speak a little faster."}], 40, {"response_format": FORM}),
		("long answer", [{"role": "system", "content": prompts.speaking("answer")}, {"role": "user", "content": (
			"Explain step by step how a blind person reads a long web page with NVDA's browse mode: headings, landmarks, "
			"links, lists and tables, and how to get into a field to type.")}], 400, {}),
	]
	if role == VISION:
		found.insert(2, ("picture", imageMessages(prepareImage(window(), 768), (
			"Describe this window for a blind user: what it asks, its buttons, and which one has the focus."),
			prompts.seeing()), 200, {}))
	return found


def timed(port, messages, maxTokens, extra):
	"""One request, not streamed, with the engine's own timings."""
	body = {"messages": messages, "max_tokens": maxTokens, "temperature": 0, "stream": False, "cache_prompt": False,
		"chat_template_kwargs": {"enable_thinking": False}}
	body.update(extra)
	conn = http.client.HTTPConnection("127.0.0.1", port, timeout=1800)
	start = time.monotonic()
	conn.request("POST", "/v1/chat/completions", body=json.dumps(body).encode("utf-8"),
		headers={"Content-Type": "application/json"})
	answer = json.loads(conn.getresponse().read())
	seconds = time.monotonic() - start
	conn.close()
	text = answer["choices"][0]["message"].get("content") or ""
	t = answer.get("timings") or {}
	words = len(text.split())
	return {"seconds": seconds, "text": text, "words": words, "readN": t.get("prompt_n", 0),
		"readPerSecond": t.get("prompt_per_second", 0.0), "wroteN": t.get("predicted_n", 0),
		"wrotePerSecond": t.get("predicted_per_second", 0.0),
		"wordsPerSecond": words / (t["predicted_ms"] / 1000) if t.get("predicted_ms") else 0.0}


def measure(folder, ident, here):
	cat = OneModelCatalog(folder, None)
	entry = cat.get(ident)
	if entry is None or not cat.isInstalled(entry):
		print(f"{ident}: not on this computer")
		return None
	role = entry["role"]
	chosen = {"backend": "auto", "visionModel": ident if role == VISION else "", "coderModel": ident if role == CODER else ""}
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, cat, lambda: chosen)
	fit = fitcheck.check(entry, here)
	print(f"\n=== {catalog.displayName(entry)}: fitcheck guesses {fitcheck.speedText(fit.words)}, "
		f"{fitcheck.whereText(fit)}", flush=True)
	before = engines()
	if before:
		print(f"WARNING: other engines are running ({sorted(before)}): this run shares the graphics card with them", flush=True)
	start = time.monotonic()
	engine = rt.ensure(role, CONTEXT)
	loaded = time.monotonic() - start
	own = (engines() or set()) - (before or set())
	print(f"loaded in {loaded:.1f} s. {rt.whereText()}", flush=True)
	rows = []
	try:
		for what, messages, maxTokens, extra in asks(role):
			row = timed(engine._port, messages, maxTokens, extra)
			row["what"] = what
			rows.append(row)
			print(f"  {what}: read {row['readN']} pieces at {row['readPerSecond']:.0f} a second; wrote {row['wroteN']} at "
				f"{row['wrotePerSecond']:.1f} a second, {row['wordsPerSecond']:.1f} words a second; {row['seconds']:.1f} s "
				f"in all", flush=True)
			print("     ", " ".join(row["text"].split())[:300], flush=True)
			others = (engines() or set()) - own
			if others:
				row["shared"] = sorted(others)
				print(f"     WARNING: other engines ran beside it: {sorted(others)}", flush=True)
	finally:
		rt.stop()
	steady = [r for r in rows if r["wroteN"] >= 60]
	words = statistics.median(r["wordsPerSecond"] for r in steady) if steady else 0.0
	pieces = statistics.median(r["wrotePerSecond"] for r in steady) if steady else 0.0
	clean = not before and not any(r.get("shared") for r in rows)
	print(f"RESULT {ident}: {words:.1f} words a second ({pieces:.1f} pieces), loaded in {loaded:.0f} s; "
		f"fitcheck guessed {fit.words[0]:.1f} to {fit.words[1]:.1f} words a second; "
		+ ("clean: no other engine ran" if clean else "NOT CLEAN: another engine shared the card"), flush=True)
	return {"id": ident, "clean": clean, "wordsPerSecond": words, "piecesPerSecond": pieces, "loadSeconds": loaded,
		"guess": list(fit.words), "rows": [{k: v for k, v in r.items() if k != "text"} for r in rows]}


def main():
	sys.stdout.reconfigure(errors="replace")
	if len(sys.argv) < 3:
		sys.exit(__doc__)
	folder, ids = sys.argv[1], sys.argv[2:]
	prompts.configure()
	probe = runtime.ModelRuntime(harness.ENGINE_DIR, OneModelCatalog(folder, None), lambda: {"backend": "auto"})
	here = fitcheck.machine(ramGb(), probe.devices(), backend.AUTO)
	print(fitcheck.machineText(here))
	results = [r for r in (measure(folder, ident, here) for ident in ids) if r]
	out = os.path.join(harness.ROOT, "tests", "eval", f"results-speed-{time.strftime('%Y%m%d-%H%M')}.json")
	with open(out, "w", encoding="utf-8") as f:
		json.dump({"machine": fitcheck.machineText(here), "results": results}, f, indent=1)
	print("written:", out)


if __name__ == "__main__":
	main()
