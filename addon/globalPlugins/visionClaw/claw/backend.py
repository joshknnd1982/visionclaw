# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - where the models run: a dedicated graphics card, any graphics chip through Vulkan, or the
# processor. The engine reaches every graphics chip through Vulkan; a dedicated card is simply the fastest of them.
# No NVDA dependencies.

import collections
import re
import subprocess

from . import processor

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
			[exe, "--list-devices"], capture_output=True, timeout=timeout, creationflags=CREATE_NO_WINDOW,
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
_UNREAD = object()


def threadArgs(cpu, where):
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
	args = ["-t", str(cpu.fast)] if processor.hybrid(cpu) else []
	reading = cpu.fastLogical - LEFT_FREE
	if reading > cpu.fast:
		args += ["-tb", str(reading)]
	return args


def engineArgs(backend, hasProjector, split=False, cpu=_UNREAD):
	"""Engine arguments that put the model on this backend. split: the model is larger than the chip; then the
	engine itself puts as many of its layers on the chip as fit and the rest on the processor ("-ngl auto", with
	its "--fit" on, read from the bundled engine's own help on 2026-11-19). A model that fits is put on the chip
	whole, as before. Where the processor computes, its cores are told too (threadArgs). cpu: the processor's facts,
	read from this computer where none are given."""
	if cpu is _UNREAD:
		cpu = processor.facts()
	if backend.kind == CPU:
		return (["-ngl", "0", "--device", "none"] + (["--no-mmproj-offload"] if hasProjector else [])
			+ threadArgs(cpu, PROCESSOR))
	if split:
		return ["-ngl", "auto", "--fit", "on", "--device", backend.device.id] + threadArgs(cpu, SPLIT)
	return ["-ngl", "99", "--device", backend.device.id]
