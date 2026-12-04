# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""What each model on this computer is given to read, and how much context this computer holds for it
(claw/reading.py, claw/gguf.py; docs/PLAN-small-steps.md, part S2). Reading only: the head of each model file is read,
the engine lists the graphics chips, and Windows says how much memory is free. No engine is started and no model is
loaded or asked.

	python tests/live_reading.py MODELSFOLDER

For each model on the disk, as the catalog has it: its file's facts (architecture, layers, attention heads), what one
token of context takes, the most context a question to it may need here with the graphics setting on Automatic, and how
much of each kind of text it is given.
"""
import ctypes
import os
import sys
from ctypes import wintypes

import harness
from visionClaw.claw import backend, catalog, gguf, reading, runtime
from visionClaw.claw.catalog import CODER, VISION


def freeGb():
	class Status(ctypes.Structure):
		_fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD)] + [
			(name, ctypes.c_ulonglong) for name in ("total", "avail", "totalPage", "availPage", "totalVirtual", "availVirtual",
				"availExtended")]
	status = Status()
	status.dwLength = ctypes.sizeof(status)
	ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
	return status.avail / 2 ** 30


def main():
	if len(sys.argv) < 2:
		sys.exit(__doc__)
	folder = sys.argv[1]
	cat = catalog.Catalog(folder, None)
	devices = backend.listDevices(os.path.join(harness.ENGINE_DIR, "vcengine.exe"))
	print("Graphics chips the engine lists:", "; ".join(f"{d.name}, {d.totalMb} MB" for d in devices) or "none")
	print(f"Memory Windows has free now: {freeGb():.1f} GB")
	installed = [e for e in catalog.CATALOG if cat.isInstalled(e)]
	for entry in installed:
		path = cat.paths(entry)[0]
		facts = gguf.facts(path)
		architecture = facts.get("general.architecture", "?")
		kv = reading.kvBytes(facts)
		chosen = {"backend": "auto", "visionModel": entry["id"] if entry["role"] == VISION else None,
			"coderModel": entry["id"] if entry["role"] == CODER else None}
		rt = runtime.ModelRuntime(harness.ENGINE_DIR, cat, lambda: chosen, freeGb)
		rt.devices = lambda refresh=False: devices
		role = entry["role"]
		ceiling = rt.contextCeiling(role)
		r = reading.Reader(entry, ceiling)
		print(f"\n{entry['id']} ({entry.get('quant', 'Q4_K_M')}, {role}): {os.path.basename(path)}")
		print(f"  architecture {architecture}, {gguf.number(facts, 'block_count')} layers, attention every "
			f"{gguf.number(facts, 'full_attention_interval', 1)} layers, {gguf.number(facts, 'attention.head_count_kv')} key "
			f"and value heads; {kv} bytes a token of context")
		print(f"  most context here: {ceiling} (catalog: {entry.get('maxContext')}); kind: {r.tier}; given more: {r.more()}")
		print("  amounts: " + ", ".join(f"{kind} {r.amount(kind)}" for kind in reading.MEASURED))


if __name__ == "__main__":
	main()
