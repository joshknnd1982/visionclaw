# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The processor's facts read from what Windows writes (claw/processor.py), on made-up processors, and the options the
engine is started with from them and from where the model runs (claw/backend.py: engineArgs, threadArgs)."""
import struct

import harness  # noqa: F401
from visionClaw.claw import backend, engines, processor
Device = backend.Device

failures = []


def check(ok, what):
	if not ok:
		failures.append(what)
		print("FAIL:", what)


def core(efficiency, threads):
	"""One SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX for a core, laid out as Microsoft Learn says."""
	mask = (1 << threads) - 1
	body = struct.pack("<BBHH16sH", 1 if threads > 1 else 0, efficiency, 0, 0, b"\0" * 16, 1)
	group = struct.pack("<QH6s", mask, 0, b"\0" * 6)
	record = body + group
	return struct.pack("<II", processor.RELATION_PROCESSOR_CORE, 8 + len(record)) + record


# A processor of one kind: 8 cores with two threads each (the owner's AMD Ryzen 7 260).
plain = processor.parse(b"".join(core(0, 2) for _ in range(8)))
check(plain == processor.Cpu(8, 8, 16, 16), plain)
check(not processor.hybrid(plain), "one kind of core is no hybrid")
# A hybrid processor: 6 performance cores with two threads, 8 efficiency cores with one (as a Core i7 of 14 cores).
mixed = processor.parse(b"".join([core(1, 2)] * 6 + [core(0, 1)] * 8))
check(mixed == processor.Cpu(14, 6, 20, 12), mixed)
check(processor.hybrid(mixed), "two kinds of core")
check("6 performance cores and 8 efficiency cores" in processor.text(mixed), processor.text(mixed))
check(processor.parse(b"") is None and processor.parse(b"\x05\x00") is None, "nothing read is no processor")
# A record of another relationship is passed over.
other = struct.pack("<II", 2, 16) + b"\0" * 8
check(processor.parse(other + core(0, 2)) == processor.Cpu(1, 1, 2, 2), "another relationship passed over")
# The real one, read once; a fault reading it is None, never an error.
real = processor.facts()
check(real is None or (real.cores >= 1 and real.fast >= 1 and real.logical >= real.cores), real)

# --- The options the engine is started with ---

card = backend.Backend(backend.DEDICATED, Device("Vulkan0", "A card", 8192, 8000, True))
cpuOnly = backend.Backend(backend.CPU, None)
# On the card whole, the processor does almost nothing: the engine's own choice stands.
check(backend.threadArgs(mixed, backend.WHOLE) == [], "whole on the card: no thread options")
# Wherever the processor computes, a hybrid processor gets its performance cores for writing.
for where in (backend.SPLIT, backend.PROCESSOR):
	args = backend.threadArgs(mixed, where)
	check(args == ["-t", "6", "-tb", "10"], (where, args))
	# One kind of core: writing as the engine chooses, reading with every logical processor but one core's two, which
	# are left to NVDA and the user's programs (measured).
	check(backend.threadArgs(plain, where) == ["-tb", "14"], backend.threadArgs(plain, where))
# Cores of one thread each: nothing to add.
single = processor.parse(b"".join(core(0, 1) for _ in range(4)))
check(backend.threadArgs(single, backend.PROCESSOR) == [], backend.threadArgs(single, backend.PROCESSOR))
# Two cores with two threads each: nothing more to read with once room is left.
small = processor.parse(b"".join(core(0, 2) for _ in range(2)))
check(backend.threadArgs(small, backend.PROCESSOR) == [], backend.threadArgs(small, backend.PROCESSOR))
# Nothing read, nothing told.
check(backend.threadArgs(None, backend.PROCESSOR) == [], "no facts, no options")
check(backend.engineArgs(card, False, cpu=mixed) == ["-ngl", "99", "--device", "Vulkan0"], backend.engineArgs(card, False, cpu=mixed))
split = backend.engineArgs(card, True, True, cpu=mixed)
check(split[:6] == ["-ngl", "auto", "--fit", "on", "--device", "Vulkan0"] and "-t" in split, split)
# Shared with the processor, a request is read in batches of SPLIT_BATCH (measured on 2026-12-09); whole on the card
# and on the processor alone, the engine's own batches stand.
check(split[6:10] == ["-b", "4096", "-ub", "4096"], split)
alone = backend.engineArgs(cpuOnly, True, cpu=mixed)
check(alone[:5] == ["-ngl", "0", "--device", "none", "--no-mmproj-offload"] and "-t" in alone, alone)
check("-b" not in alone and "-ub" not in alone, alone)
# Shared with the processor, a batch of fewer than SPLIT_ON_CHIP pieces is worked on the processor (measured on
# 2026-12-15); whole on the card and on the processor alone nothing is set in the engine's environment.
check(backend.engineEnv(card, True) == {"GGML_OP_OFFLOAD_MIN_BATCH": "2048"}, backend.engineEnv(card, True))
check(backend.engineEnv(card, False) == {} and backend.engineEnv(cpuOnly, True) == {} and backend.engineEnv(None, True) == {},
	"nothing set where nothing is shared")
check(backend.SPLIT_ON_CHIP <= backend.SPLIT_BATCH, "a batch can be as large as the fewest pieces the chip helps with")
# Every option given is one the engine must know.
for args in (split, alone, backend.threadArgs(plain, backend.PROCESSOR)):
	check(all(a in engines.FLAGS for a in args if a.startswith("-")), args)

# --- The engine's own warm-up is left out only where its help names the option ---
check(engines.extraArgs({"flags": ["--no-warmup"]}, "") == ["--no-warmup"], "no warm-up where named")
check(engines.extraArgs({"flags": []}, "") == [], "nothing where not named")
check(engines.extraArgs({"flags": ["--no-warmup", engines.VIDEO_FLAG]}, "C:\\ff") == ["--no-warmup", engines.VIDEO_FLAG, "C:\\ff"],
	"both")
check(set(engines.OPTIONAL) <= set(engines.RECORDED) and set(engines.FLAGS) <= set(engines.RECORDED), "what a record keeps")

# --- The engine runs below NVDA and the user's programs ---
import os
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "addon", "globalPlugins", "visionClaw", "engine.py"),
		encoding="utf-8") as f:
	source = f.read()
check("BELOW_NORMAL_PRIORITY_CLASS = 0x00004000" in source and "creationflags=CREATE_NO_WINDOW | BELOW_NORMAL_PRIORITY_CLASS"
	in source, "the engine is started below normal priority")

if failures:
	raise SystemExit(f"{len(failures)} failure(s)")
print("test_processor: all passed. OK")
