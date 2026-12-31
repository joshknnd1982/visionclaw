# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - the pages of a PDF made pictures with poppler's pdftoppm, in the place of Windows' own PDF
# renderer (claw/documents/render.py). It takes the same payload and answers in the same lines, so that what reads them
# checks them the same way: only pictures in the folder that was made for them are taken.

import json
import os

from .. import psrun
from ..claw import host

MISSING = "the program pdftoppm of poppler is not on this computer"


def render(payload, cancel, seconds):
	"""(what it wrote, "" or a sentence where it did not run to its end), as chatfiles.renderRunner gives it."""
	asked = json.loads(payload)
	program = host.program("pdftoppm")
	if not program:
		return json.dumps({"error": MISSING}), ""
	lines = []
	for number in asked["pages"]:
		start = os.path.join(asked["folder"], f"page-{int(number)}")
		done = psrun.native(program, ["-png", "-singlefile", "-f", str(int(number)), "-l", str(int(number)), "-scale-to-x", str(int(asked["width"])), "-scale-to-y", "-1",
			"--", asked["path"], start], cancel=cancel, timeout=seconds, cwd=asked["folder"])
		if done.ended == psrun.STOPPED:
			return "\n".join(lines), "it was stopped"
		if done.ended == psrun.TIMED_OUT:
			return "\n".join(lines), f"it took more than {seconds} seconds"
		if os.path.isfile(start + ".png"):
			lines.append(json.dumps({"page": int(number), "file": start + ".png"}))
		elif done.err:
			lines.append(json.dumps({"error": done.err.strip().splitlines()[-1][:300]}))
	return "\n".join(lines), ""
