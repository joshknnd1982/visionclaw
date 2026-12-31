# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - where the models run: a dedicated graphics card, any graphics chip through Vulkan, or the
# processor. The engine reaches every graphics chip through Vulkan; a dedicated card is simply the fastest of them.
# No NVDA dependencies.

import collections
import re
import subprocess

from . import host, processor

AUTO, DEDICATED, VULKAN, CPU = "auto", "dedicated", "vulkan", "cpu"
CHOICES = (AUTO, DEDICATED, VULKAN, CPU)
CREATE_NO_WINDOW = 0x08000000

# id is what the engine calls the device, like "Vulkan0". Memory is in MiB.
Device = collections.namedtuple("Device", "id name totalMb freeMb dedicated")
# kind is DEDICATED, VULKAN or CPU. device is a Device, or None for the processor.
Backend = collections.namedtuple("Backend", "kind device")

_DEVICE_LINE = re.compile(r"^\s*([A-Za-z]+\d+):\s*(.+?)\s*\((\d+)\s*MiB,\s*(\d+)\s*MiB free\)\s*$", re.MULTILINE)
# Not real graphics hardware.
_SOFTWARE = ("llvmpipe", "swiftshader", "microsoft basic", "software", "lavapipe", "warp")
_DEDICATED = re.compile(
	r"nvidia|geforce|quadro|\brtx\b|\bgtx\b|tesla"
	r"|radeon\s*(\(tm\)\s*)?(rx|pro\s*w|vii)\b|firepro|\brx\s?\d{3,4}"
	r"|arc\s*(\(tm\)\s*)?(pro\s*)?[ab]\d{3}",
	re.IGNORECASE,
)


def isDedicated(name):
	"""Whether a graphics adapter is a separate card, from its name. Built-in chips such as "Radeon 780M Graphics",
	"Intel UHD Graphics" and "Intel Arc Graphics" are not."""
	return bool(_DEDICATED.search(name or ""))


def parseDevices(text):
	"""Devices from the engine's --list-devices output."""
	devices = []
	for m in _DEVICE_LINE.finditer(text or ""):
		name = m.group(2)
		if any(s in name.lower() for s in _SOFTWARE):
			continue
		devices.append(Device(m.group(1), name, int(m.group(3)), int(m.group(4)), isDedicated(name)))
	return devices


def listDevices(exe, timeout=30):
	"""Ask the engine which graphics devices it can use. An empty list if there are none or it cannot say."""
	try:
		out = subprocess.run(
			[exe, "--list-devices"], capture_output=True, timeout=timeout, creationflags=host.flags(CREATE_NO_WINDOW),
			stdin=subprocess.DEVNULL,
		)
	except (OSError, subprocess.SubprocessError):
		return []
	return parseDevices((out.stdout + out.stderr).decode("utf-8", "replace"))


def plan(choice, devices):
	"""The backends to try, best first. The last one is always the processor.
	auto, dedicated: the dedicated card, then another graphics chip through Vulkan, then the processor.
	vulkan: a built-in graphics chip if there is one (this leaves a dedicated card free), else any chip.
	cpu: the processor only."""
	dedicated = sorted((d for d in devices if d.dedicated), key=lambda d: -d.totalMb)
	builtIn = [d for d in devices if not d.dedicated]
	chain = []
	if choice in (AUTO, DEDICATED):
		chain += [Backend(DEDICATED, d) for d in dedicated[:1]]
		chain += [Backend(VULKAN, d) for d in builtIn[:1]]
	elif choice == VULKAN:
		chain += [Backend(VULKAN, d) for d in (builtIn or dedicated)[:1]]
		if builtIn and dedicated:
			chain.append(Backend(DEDICATED, dedicated[0]))
	chain.append(Backend(CPU, None))
	return chain


def key(backend):
	"""A short name for a backend, used to remember which ones failed."""
	return backend.kind if backend.device is None else f"{backend.kind}:{backend.device.id}"


def describe(backend):
	"""A backend in words, for telling the user where a model runs."""
	if backend.device is None:
		return "the processor"
	kind = "dedicated graphics card" if backend.device.dedicated else "built-in graphics chip, through Vulkan"
	return f"{backend.device.name} ({kind})"


def splits(memoryGb, backend):
	"""Whether a model is larger than a graphics chip's whole memory, so that it is split between the chip and the
	processor at once: the 14B model for hard cases on a card of 8 GB. Qwen3.5 9B (7.6 GB) ran whole on the owner's
	card of 8 GB (7.96 GB) on 2026-11-19, so a model that is only close to the size of the chip is first tried whole.
	Never for the processor."""
	if backend is None or backend.kind == CPU or backend.device is None:
		return False
	return (memoryGb or 0) > backend.device.totalMb / 1024


# Where a model's work is done: whole on a graphics chip, shared between a chip and the processor, or on the processor.
WHOLE, SPLIT, PROCESSOR = "whole", "split", "processor"
# The logical processors that reading a request leaves to NVDA and the user's programs: one core with its two threads.
LEFT_FREE = 2
# How many pieces of a request a model shared between a graphics chip and the processor reads in one go ("-b" and "-ub",
# whose defaults are 2048 and 512, read in the help of llama.cpp b13030). For every such batch the engine does the work of
# the layers kept on the processor on the chip (its option op-offload, on by default), and copies those layers to the chip for it;
# fewer, larger batches copy less. VisionClaw's long questions to a model are about 2,000 pieces (fitcheck.LONG_REQUEST), so
# one batch of 4096 reads them whole. Measured on 2026-12-09 on the owner's computer (RTX 5060 Laptop of 8 GB, Ryzen 7 260,
# 31 GB; b13030; a request of 2,235 pieces, thinking off; docs/PLAN-qwen4.md): Qwen4 35B A3B UD-Q4_K_M, shared, read 185
# pieces a second with the defaults, 250 with -ub 1024, 320 with 2048 and 459 with 4096 (13.4 s before the first word, then
# 6.4 s), and wrote 21.6, 21.1, 21.5 and 21.0 pieces a second; Qwen3.5 9B with 16 of its layers on the card read 686, then
# 973, and wrote 16.4, then 15.9 to 16.4. A model whole on the card read and wrote the same (9B: 1,340 to 1,400 either way),
# so it gets nothing. The answers' words can change a little, as the sums are made in another order; a form's answer did
# not, and two runs with the same options gave the same words. Not measured: a card smaller than 8 GB (the larger batch
# needs more of the card's memory, which --fit takes from the layers), and a request longer than 4096 pieces.
SPLIT_BATCH = 4096
# The fewest pieces of a request that a model shared between a graphics chip and the processor reads with the chip's
# help (GGML_OP_OFFLOAD_MIN_BATCH, an environment variable of the engine's Vulkan library, ggml-vulkan.dll: a batch of
# at least that many pieces has the work of the layers kept on the processor done on the chip, which first copies those
# layers to it; a smaller batch is worked on the processor; read in llama.cpp's ggml-vulkan.cpp at b13030 and at b13344,
# whose default is 32). VisionClaw's own questions are mostly short: 57 questions of its answer set, captured with
# Qwen4 35B A3B UD-Q4_K_XL on 2026-12-15, were 35 to 879 pieces, one 5,553. On the owner's computer (RTX 5060 Laptop of
# 8 GB, Ryzen 7 260, 31 GB; llama.cpp b13344) the copy cost about 3 seconds for every question however short, and the
# processor read a question as fast as the chip once it was there, so the chip paid only from about 2,000 pieces:
# measured with questions of 345 to 4,242 pieces, the processor was faster up to 1,725 (1.4 s against 3.8 s for 345;
# 4.5 against 5.0 for 1,725) and the chip from 2,362 (5.4 against 5.9; 9.4 against 10.0 for 4,242). With 2048, the 57
# questions were read in 88.6 seconds where they had taken 218.6 (all of them: 145.8 s, then 278.9), and written as fast
# (20.7 and 19.7 pieces a second). Given only to a model shared between a chip and the processor (engineEnv). Not
# measured: another computer, a desktop's faster link to its card, a card under 8 GB, and models other than Qwen4.
SPLIT_ON_CHIP = 2048
_UNREAD = object()


def threadArgs(cpu, where, tuned=None):
	"""How many of the processor's threads the engine uses, from the processor's own facts (claw/processor.py) and where
	the model's work is done; [] where the engine's own choice stands. A model whole on a graphics chip leaves the
	processor almost nothing to do. Where the processor computes:
	- Writing ("-t"): llama.cpp counts every core on Windows, efficiency cores too; on Linux it leaves them out, because
	  they hold back the cores that wait for them, and it never takes the second thread of a core (read in its
	  common.cpp on 2026-12-06). So on a processor with two kinds of core, the engine writes with its performance cores,
	  as llama.cpp does on Linux; on a processor of one kind, its own count, the cores, stands.
	- Reading the request ("-tb"): the logical processors of those cores, the second thread of each counted, except
	  LEFT_FREE of them, which are left to NVDA and the user's programs (the owner, 2026-12-06: "using all processors may
	  slow down nvda and other tasks the user may want to do"); and the engine runs below normal priority (engine.py).
	  Measured on 2026-12-06 with Qwen3.5 9B on the processor alone, on the owner's AMD Ryzen 7 260 (8 cores, 16 logical
	  processors), a request of 2,114 pieces: the engine's own 8 threads read 87 to 93 pieces a second, 16 read 99 to 108,
	  14 below normal priority 100; writing was 10 a second each time; writing with 16 threads was slower, and reading with
	  6. Shared with the card (Qwen4 35B A3B) it made no difference. Not measured on a processor with efficiency cores."""
	if where == WHOLE or not cpu or cpu.cores < 1:
		return []
	if tuned and (tuned.get("threads") or tuned.get("reading")):
		# Measured on this very computer (claw/tune.py). Never more than leaves NVDA its share.
		most = max(cpu.fast, cpu.logical - LEFT_FREE)
		writing, usual = int(tuned.get("threads") or cpu.fast), max(cpu.fast, cpu.fastLogical - LEFT_FREE)
		return ["-t", str(min(writing, most)), "-tb", str(min(int(tuned.get("reading") or usual), most))]
	args = ["-t", str(cpu.fast)] if processor.hybrid(cpu) else []
	reading = cpu.fastLogical - LEFT_FREE
	if reading > cpu.fast:
		args += ["-tb", str(reading)]
	return args


def engineEnv(backend, split=False, tuned=None):
	"""What VisionClaw sets in the engine's environment for this backend: for a model shared between a graphics chip and
	the processor, the fewest pieces of a batch that the chip helps with (SPLIT_ON_CHIP); nothing otherwise. A model whole
	on the chip keeps nothing on the processor, and the processor alone has no chip to copy to."""
	if not split or backend is None or backend.kind == CPU:
		return {}
	return {"GGML_OP_OFFLOAD_MIN_BATCH": str(int((tuned or {}).get("onChip") or SPLIT_ON_CHIP))}


def tunedArgs(tuned, split=False):
	"""The batch, and flash attention turned off, as the tuning found them best here (claw/tune.py); [] where it found nothing better than the usual."""
	batch = int((tuned or {}).get("batch") or 0)
	return (["-b", str(max(2048, batch)), "-ub", str(batch)] if batch else ["-b", str(SPLIT_BATCH), "-ub", str(SPLIT_BATCH)] if split else []) + (
		["-fa", "off"] if (tuned or {}).get("flash") == "off" else [])


def engineArgs(backend, hasProjector, split=False, cpu=_UNREAD, tuned=None):
	"""Engine arguments that put the model on this backend. split: the model is larger than the chip; then the
	engine itself puts as many of its layers on the chip as fit and the rest on the processor ("-ngl auto", with
	its "--fit" on, read from the bundled engine's own help on 2026-11-19). A model that fits is put on the chip
	whole, as before. Where the processor computes, its cores are told too (threadArgs). cpu: the processor's facts,
	read from this computer where none are given. tuned: what was found fastest on this computer (claw/tune.py), {} or None for the usual settings."""
	if cpu is _UNREAD:
		cpu = processor.facts()
	if backend.kind == CPU:
		return (["-ngl", "0", "--device", "none"] + (["--no-mmproj-offload"] if hasProjector else [])
			+ tunedArgs(tuned) + threadArgs(cpu, PROCESSOR, tuned))
	if split:
		return ["-ngl", "auto", "--fit", "on", "--device", backend.device.id] + tunedArgs(tuned, True) + threadArgs(cpu, SPLIT, tuned)
	return ["-ngl", "99", "--device", backend.device.id] + tunedArgs(tuned)
