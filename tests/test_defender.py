# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""What Windows security did while VisionClaw worked, said in plain words (claw/defender.py), and at the end of a
request, also one that was stopped (claw/orchestrator.py). Found inside NVDA on 2026-11-24: a search opened a file
that Microsoft Defender took for a Trojan and moved to quarantine, and nothing told the user; he heard only that the
search went on and on, and stopped it.

The events are made up in the form of a real 1117 event read on the owner's computer that day. Nothing here reads
the real log: the add-on's securitySince does, with wevtutil, and that is stood in for.

  python tests/test_defender.py
"""
import os
import tempfile

import harness  # noqa: F401
from visionClaw.claw import defender, orchestrator, tools
from visionClaw.claw import task as taskModule

import json  # noqa: E402

from visionClaw.claw.catalog import CODER, VISION  # noqa: E402

DATA = tempfile.mkdtemp(prefix="visionclaw-defender-")
GOOD = {"setting": "speech.rate", "value": "70"}


class FakeRuntime:
	"""A stand-in for the models, as in tests/test_curator.py: it chooses changing a setting and fills in the form."""

	def hasModel(self, role):
		return True

	def entry(self, role):
		return {"thinking": False, "id": "qwen-stand-in-9b" if role == VISION else "coder-stand-in-1.5b"}

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		if cancel is not None and cancel.is_set():
			return None
		system = messages[0]["content"]
		if system.startswith("You choose how VisionClaw"):
			return json.dumps({"choice": "change_setting"})
		if system.startswith("You are VisionClaw, an assistant inside the NVDA screen reader, helping"):
			return json.dumps(GOOD)
		raise AssertionError("unexpected prompt: " + system[:60])


def makeOrchestrator(setIt=None):
	reg = tools.Registry()

	def setting(task, setting, value):
		return f"Speech rate was 50 and is now {value}."
	reg.add(tools.Tool("find_setting", "find an NVDA setting by words",
		lambda task, words: "speech.rate: speech: rate. Now: 50. Allowed: a number from 0 to 100.",
		{"words": {"type": "string", "description": "keywords", "auto": True}}, looks=True, title="Finding the setting"))
	reg.add(tools.Tool("set_setting", "change an NVDA setting", setIt or setting, {
		"setting": {"type": "string", "description": "the id from find_setting"},
		"value": {"type": "string", "description": "the new value"}}, changes=True, before="find_setting", title="Changing the setting"))
	reg.add(tools.Tool(tools.ANSWER, "tell the user the result", lambda task: ""))
	orch = orchestrator.Orchestrator(FakeRuntime(), reg, lambda question, options: None, lambda: "Program: notepad.")
	orch.workFolder = os.path.join(DATA, "work")
	orch.program = lambda: "notepad"
	orch.facts = lambda: {"web": False}
	return orch

NS = "http://schemas.microsoft.com/win/2004/08/events/event"


def event(number, process=r"C:\Program Files\NVDA\nvda.exe", action="Quarantine",
		path=r"file:_C:\Users\someone\Documents\DECTalk\addon.nvda-addon", detection="{78DDE295}"):
	data = {
		"Detection ID": detection, "Threat ID": "2147927547", "Threat Name": "Trojan:Win32/Example!rfn",
		"Severity Name": "Severe", "Category Name": "Trojan", "Source Name": "Real-Time Protection",
		"Process Name": process, "Path": path,
	}
	if number == defender.ACTION_TAKEN:
		data["Action Name"] = action
	fields = "".join(f"<Data Name='{name}'>{value}</Data>" for name, value in data.items())
	return (f"<Event xmlns='{NS}'><System><Provider Name='Microsoft-Windows-Windows Defender'/><EventID>{number}</EventID>"
		f"<TimeCreated SystemTime='2026-11-24T14:48:16.38Z'/></System><EventData>{fields}</EventData></Event>")


def main():
	# --- The question to wevtutil, as Microsoft Learn writes its options ---
	args = defender.arguments(86)
	assert args[:2] == ["qe", defender.LOG] and "/rd:true" in args and "/f:xml" in args and "/e:Events" in args, args
	assert any(arg.startswith("/q:") and "EventID=1116 or EventID=1117" in arg and "<= 86000" in arg for arg in args), args
	assert f"/c:{defender.MOST}" in args

	# --- What Windows security wrote, read and said ---
	xml = "<Events>" + event(defender.ACTION_TAKEN) + event(defender.DETECTED) + "</Events>"
	found = defender.parse(xml)
	assert [item["id"] for item in found] == [1117, 1116], found
	assert found[0]["paths"] == [r"C:\Users\someone\Documents\DECTalk\addon.nvda-addon"] and found[0]["action"] == "Quarantine"
	said = defender.sentence(found)
	assert "Windows security found what it calls Trojan:Win32/Example!rfn, severity severe," in said, said
	assert r"addon.nvda-addon, in the folder C:\Users\someone\Documents\DECTalk" in said, said
	assert "moved the file to quarantine" in said and said.count("Windows security found") == 1, "one sentence for one file"
	assert "does not go around Windows security" in said and "Protection history" in said, said
	# Without the root element, as wevtutil writes it without /e, it is read all the same.
	assert defender.parse(event(defender.DETECTED))[0]["threat"] == "Trojan:Win32/Example!rfn"
	# Only a detection by not yet an action: said so.
	assert "has not said yet what it did" in defender.sentence(defender.parse(event(defender.DETECTED)))
	# A file another program opened is not VisionClaw's doing, and nothing is said.
	assert defender.sentence(defender.parse(event(defender.ACTION_TAKEN, process=r"C:\Windows\explorer.exe"))) == ""
	assert defender.sentence(defender.parse(event(defender.ACTION_TAKEN, process=r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe")))
	# Nothing to read, or something that is no XML: nothing is said, and nothing fails.
	assert defender.parse("") == [] and defender.parse("<oops") == [] and defender.sentence([]) == ""

	# --- At the end of a request: added to its answer ---
	asked = []
	orch = makeOrchestrator()
	orch.security = lambda seconds: asked.append(seconds) or "While VisionClaw worked, Windows security found it."
	task = taskModule.Task("Please set the speech rate to 70 percent")
	orch.run(task)
	assert task.state == taskModule.DONE and task.answer.rstrip().endswith("While VisionClaw worked, Windows security found it."), task.answer
	assert len(asked) == 1 and asked[0] >= defender.MARGIN, asked

	# --- A request that was stopped: said on its own, since there is no answer to add it to ---
	def stopHere(task, setting, value):
		task.cancel.set()
		raise taskModule.Cancelled()
	orch = makeOrchestrator(stopHere)
	orch.security = lambda seconds: "While VisionClaw worked, Windows security found it."
	task = taskModule.Task("Please set the speech rate to 70 percent")
	orch.run(task)
	heard = [(kind, text) for _seconds, kind, text in task.log]
	assert task.state == taskModule.CANCELLED, task.state
	assert (taskModule.ERROR, "While VisionClaw worked, Windows security found it.") in heard, heard

	# --- Nothing is asked where no step ran, and a fault in reading is no fault of the request ---
	orch = makeOrchestrator()

	def broken(seconds):
		raise OSError("no log")
	orch.security = broken
	task = taskModule.Task("Please set the speech rate to 70 percent")
	orch.run(task)
	assert task.state == taskModule.DONE and "Windows security" not in task.answer, task.answer
	print("  what Windows security did to a file VisionClaw's work opened: read from its own log, said with the answer or on its own")
	print("OK")


if __name__ == "__main__":
	import shutil
	try:
		main()
	finally:
		shutil.rmtree(DATA, ignore_errors=True)
