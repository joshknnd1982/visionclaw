# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Tries VisionClaw's abilities that only look for real, on this computer, through the real flow (claw/psflow.py)
and the real runner: each is rendered with sample values, checked by PowerShell's own parser, run, and its rows are
put into words. Also asks the running PowerShell about itself (claw/psfacts.py).

THIS RUNS REAL POWERSHELL, AND ONLY WHAT IS PROVEN TO ONLY LOOK: every script is handed to the flow as one that may
only look, so a script the checker does not prove to only look is refused and not run. No ability that changes
something is tried. Files are read only in a folder this script makes and removes. Not in run_all.py.

  python -u tests/live_abilities.py            every ability that only looks
  python -u tests/live_abilities.py time-zone  only those whose names hold one of the words given
"""
import os
import shutil
import sys
import tempfile
import threading
import time

import harness  # noqa: F401
from visionClaw import psrun
from visionClaw.claw import psabilities, pscheck, psfacts, psflow, pskeep
from test_psabilities import sample  # noqa: E402  (the same sample values as the parsing test)

BASE = tempfile.mkdtemp(prefix="visionclaw-live-abilities-")
DOCS = os.path.join(BASE, "Documents")


class Task:
	def __init__(self):
		self.request, self.cancel = "", threading.Event()


def main():
	sys.stdout.reconfigure(errors="replace")
	if psrun.powershellPath() is None:
		sys.exit("Windows PowerShell is not on this computer.")
	only = [word.lower() for word in sys.argv[1:]]
	for folder in (os.path.join(DOCS, "notes"), os.path.join(BASE, "data")):
		os.makedirs(folder)
	for name, text in (("old.txt", "same\nonly old\ncafé\n"), ("new.txt", "same\nonly new\n"), ("report.txt", "one budget\ntwo\n"),
			("package.json", '{"name": "demo", "version": "1.2.3"}'), (os.path.join("notes", "plan.txt"), "it's a \"budget\" $HOME line\nnothing\n")):
		with open(os.path.join(DOCS, name), "w", encoding="utf-8") as f:
			f.write(text)
	keep = pskeep.Keep(os.path.join(BASE, "data", pskeep.FOLDER))
	where = pscheck.Where(cwd=DOCS, home=BASE, own=[DOCS], work=keep.workFolder(), data=os.path.join(BASE, "data"),
		addon=os.path.join(BASE, "addon"), nvda=[os.path.join(os.environ.get("APPDATA", BASE), "nvda")], env=psrun.childEnvironment())
	asked = []
	flow = psflow.Flow(keep, lambda: where, psrun.run, psrun.program, lambda question, labels: asked.append(question) or len(labels) - 1,
		lambda question: False, timeout=lambda: 60, mode=lambda: psflow.CHANGES)
	abilities = psabilities.Abilities()
	import test_psabilities
	test_psabilities.DOCS = DOCS
	# The facts of this computer that an ability's field may be given (psabilities.computerFacts): NVDA's real
	# configuration folder and the VisionClaw that is installed there, read only; the program "in front" is File
	# Explorer, which always runs. VC_CONTAINS gives the word for a field that narrows a list.
	config = os.path.join(os.environ.get("APPDATA", BASE), "nvda")
	own = os.path.join(config, "addons", "visionClaw")
	test_psabilities.HERE = dict(psabilities.computerFacts(config, os.path.join(own, "data"), own), app=os.environ.get("VC_APP", "explorer"))
	narrow = os.environ.get("VC_CONTAINS", "")
	worked = failed = 0
	try:
		for ability in abilities.sources():
			if not ability.powershell or not ability.looks or (only and not any(word in ability.slug for word in only)):
				continue
			values = sample(ability)
			if narrow:
				values.update({name: narrow for name, param in ability.params.items() if param.kind == "contains" and not param.here})
			links = [psabilities.Link(ability, values)]
			script = psabilities.render(links)
			started = time.time()
			outcome = flow.attempt(Task(), script, f"(trying {ability.slug})", lookOnly=True)
			seconds = time.time() - started
			if not outcome.ran:
				failed += 1
				print(f"NOT RUN  {ability.slug}: {outcome.text[:300]}")
				continue
			done = outcome.done
			rows = psabilities.rowsOf(done.out) if ability.shows else None
			words = psabilities.said(links, rows, done.out if rows is None else "")
			errors = "; ".join(str(error.get("message", ""))[:160] for error in done.errors)
			ok = done.worked
			worked += ok
			failed += not ok
			columns = "" if not rows else " missing columns: " + ", ".join(name for name in ability.shows if name not in rows[0]) if any(name not in rows[0] for name in ability.shows) else ""
			print(f"{'ok      ' if ok else 'ERROR   '}{ability.slug} ({seconds:.1f} s, {len(rows) if rows is not None else len(done.out.splitlines())} {'rows' if rows is not None else 'lines'}){columns}")
			for line in words.splitlines()[:3]:
				print("           " + line[:200])
			if errors:
				print("           PowerShell reported: " + errors)
		print(f"\n{worked} abilities that only look ran and reported no error; {failed} did not. The user was asked {len(asked)} times (none: each was proven to only look).")
		# What PowerShell says about itself.
		facts = psfacts.Facts(os.path.join(BASE, "data", pskeep.FOLDER), psrun.program)
		started = time.time()
		print("\n" + facts.versionText())
		found = facts.load()
		print(f"Facts gathered in {time.time() - started:.1f} s: {len(found['commands'])} commands, {len(found['aliases'])} short names, {len(found['programs'])} programs; "
			f"the file is {os.path.getsize(facts.path) // 1024} KB.")
		for text in (facts.policyText(), facts.hereText("grep"), facts.hereText("findstr"), facts.aliasText("ls"),
				facts.commandText("Get-ChildItem"), facts.commandsText("service").splitlines()[0]):
			print(text[:600])
	finally:
		shutil.rmtree(BASE, ignore_errors=True)


if __name__ == "__main__":
	main()
