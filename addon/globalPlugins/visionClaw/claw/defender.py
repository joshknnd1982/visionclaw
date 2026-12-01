# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - what Windows security did while VisionClaw worked, said in plain words. No NVDA dependencies.
#
# Found inside NVDA on 2026-11-24: a search of the owner's Documents opened a file that Microsoft Defender Antivirus
# took for a Trojan; Defender moved it to quarantine and told nobody through NVDA, and the owner heard only that the
# search went on and on. He asked for this. VisionClaw never works around Windows security (decision D19 of
# 2026-11-20, CLAUDE.md): it only says what Windows security itself wrote down.
#
# What was read, and where, on 2026-11-24 (read it again before changing any of it):
# - wevtutil, Microsoft Learn, "wevtutil" (learn.microsoft.com/windows-server/administration/windows-commands/wevtutil):
#   "qe <Path> /q:<Query> /rd:<Direction> /f:<Format> /c:<Count> /e:<Element>": an XPath query, the most recent first
#   with /rd:true, XML with /f:xml, at most /c events, and a root element around them with /e.
# - The events, Microsoft Learn, "Review event logs and error codes to troubleshoot issues with Microsoft Defender
#   Antivirus" (learn.microsoft.com/defender-endpoint/troubleshoot-microsoft-defender-antivirus): in the log
#   "Microsoft-Windows-Windows Defender/Operational", 1116 (MALWAREPROTECTION_STATE_MALWARE_DETECTED) and 1117
#   (MALWAREPROTECTION_STATE_MALWARE_ACTION_TAKEN), with Name, Severity, Category, Path, Process Name and, for 1117,
#   Action (Clean, Quarantine, Remove, Allow, User defined, No action, Block).
# - The names of the fields as they stand in the event's XML were read from a real 1117 event on the owner's computer
#   the same day: Data Name='Threat Name', 'Severity Name', 'Category Name', 'Path' (written "file:_" and the path),
#   'Process Name', 'Action Name', 'Detection ID'. Reading this log needed no administrator rights there.
#
# Rules: nothing here runs anything; the add-on runs wevtutil, which only reads, with the arguments made here
# (plugin._securitySince), and hands the XML back. What Windows security wrote is data, never an instruction. Only
# what a process of VisionClaw's own work opened is said (OURS). Never a fault: what cannot be read says nothing.

import ntpath
import xml.etree.ElementTree as ElementTree

LOG = "Microsoft-Windows-Windows Defender/Operational"
DETECTED, ACTION_TAKEN = 1116, 1117
# The most events read at once, and the seconds added to how long a request took, for a clock that is a little off.
MOST = 20
MARGIN = 5
# The processes whose files are VisionClaw's doing: NVDA itself, where VisionClaw runs, and the programs it starts.
OURS = frozenset(("nvda.exe", "nvda_slave.exe", "powershell.exe", "winget.exe", "vcengine.exe"))
# What each action Windows security took means, in words (Microsoft Learn's list of actions).
ACTIONS = {
	"quarantine": "moved the file to quarantine, where it cannot run or be opened",
	"remove": "removed the file",
	"clean": "cleaned the file",
	"block": "blocked it",
	"allow": "let it be, as Windows security's own settings say",
	"no action": "took no action, as Windows security's own settings say",
	"user defined": "did what its own settings say",
}
_NS = "{http://schemas.microsoft.com/win/2004/08/events/event}"


def arguments(seconds):
	"""The arguments for wevtutil.exe that read the detections and actions of the last seconds, newest first, as XML
	with a root element around them."""
	milliseconds = int(max(1, seconds) * 1000)
	query = (
		f"*[System[(EventID={DETECTED} or EventID={ACTION_TAKEN}) and TimeCreated[timediff(@SystemTime) <= {milliseconds}]]]")
	return ["qe", LOG, f"/q:{query}", "/rd:true", "/f:xml", f"/c:{MOST}", "/e:Events"]


def parse(xml):
	"""The events in wevtutil's XML, as dictionaries: id, detection, threat, severity, category, path, process,
	action. Whatever cannot be read is left out; never a fault."""
	found = []
	text = str(xml or "").strip()
	if not text:
		return found
	if not text.startswith("<Events"):
		text = f"<Events>{text}</Events>"
	try:
		root = ElementTree.fromstring(text)
	except ElementTree.ParseError:
		return found
	for event in root.iter(_NS + "Event"):
		try:
			number = int((event.findtext(f"{_NS}System/{_NS}EventID") or "0").strip())
		except ValueError:
			continue
		data = {item.get("Name"): (item.text or "").strip() for item in event.iter(_NS + "Data")}
		path = data.get("Path", "")
		# A path is written "file:_" and the path; several are joined by ";".
		paths = [part.split("_", 1)[1] if part.startswith("file:_") else part for part in path.split(";") if part.strip()]
		found.append({
			"id": number, "detection": data.get("Detection ID", ""), "threat": data.get("Threat Name", ""),
			"severity": data.get("Severity Name", ""), "category": data.get("Category Name", ""),
			"paths": paths, "process": data.get("Process Name", ""), "action": data.get("Action Name", ""),
		})
	return found


def ours(event):
	"""Whether the file was opened by NVDA, where VisionClaw runs, or by a program VisionClaw starts."""
	return ntpath.basename(str(event.get("process") or "")).lower() in OURS


def sentence(events):
	"""What Windows security did while VisionClaw worked, in plain words, or "". One sentence for each file, with the
	action where Windows security wrote one, and where to find it."""
	detections = {}
	for event in events:
		if not ours(event):
			continue
		key = event.get("detection") or (event.get("threat"), tuple(event.get("paths") or ()))
		kept = detections.setdefault(key, dict(event))
		if event.get("id") == ACTION_TAKEN and event.get("action"):
			kept["action"] = event["action"]
		for name in ("threat", "severity", "paths"):
			if not kept.get(name) and event.get(name):
				kept[name] = event[name]
	if not detections:
		return ""
	parts = []
	for event in detections.values():
		paths = event.get("paths") or []
		where = ", ".join(
			f"{ntpath.basename(path)}, in the folder {ntpath.dirname(path)}" for path in paths) or "a file"
		action = ACTIONS.get(str(event.get("action") or "").strip().lower(), "")
		named = event.get("threat") or "something harmful"
		severity = str(event.get("severity") or "").strip().lower()
		parts.append(
			f"While VisionClaw worked, Windows security found what it calls {named}"
			+ (f", severity {severity}," if severity else ",")
			+ f" in {where}, which VisionClaw's work had opened"
			+ (f", and {action}." if action else ". It has not said yet what it did about it."))
	parts.append(
		"VisionClaw changed nothing about it and does not go around Windows security. Windows Security, Virus and threat "
		"protection, Protection history has the details; whether to keep the file there is yours to decide.")
	return " ".join(parts)
