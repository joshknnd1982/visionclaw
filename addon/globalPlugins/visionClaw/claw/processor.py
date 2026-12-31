# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The processor of this computer as the engine needs to know it: how many cores, how many logical processors, and
whether some cores are slower efficiency cores. Plain code, no NVDA imports.

What Windows says, read on Microsoft Learn on 2026-12-06:
- GetLogicalProcessorInformationEx(RelationProcessorCore, buffer, length) fills the buffer with one
  SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX for each core: Relationship (DWORD), Size (DWORD), then the
  PROCESSOR_RELATIONSHIP: Flags (BYTE), EfficiencyClass (BYTE), RelativePerformance (WORD), RelativeEfficiency (WORD),
  Reserved (16 bytes), GroupCount (WORD, always 1 for a core), GroupMask (GROUP_AFFINITY: KAFFINITY Mask, WORD Group,
  three WORDs reserved). ("PROCESSOR_RELATIONSHIP structure (winnt.h)"; the older header names the two WORDs Reserved, so
  the places are the same.)
- EfficiencyClass: "A core with a higher value for the efficiency class has intrinsically greater performance and less
  efficiency than a core with a lower value ... only nonzero on systems with a heterogeneous set of cores."

What llama.cpp does with it, read in common/common.cpp on GitHub (master) on 2026-12-06: where -t is not given it uses
common_cpu_get_num_math(), which on Windows is the number of cores, efficiency cores counted; only on Linux does it
leave out efficiency cores on a hybrid processor ("efficiency cores harm lockstep threading") and the second thread of a
core ("hyperthreading isn't useful for linear algebra"). So VisionClaw tells the engine the number of performance cores
on Windows where the processor has two kinds of core (claw/backend.py, threadArgs), as llama.cpp does on Linux."""

import ctypes
import struct
import threading
from collections import namedtuple

from . import host

RELATION_PROCESSOR_CORE = 0
ERROR_INSUFFICIENT_BUFFER = 122

# cores: physical cores, efficiency cores counted. fast: cores of the highest efficiency class (all of them on a processor
# with one kind of core). logical: logical processors, the second thread of a core counted. fastLogical: the logical
# processors of the fast cores.
Cpu = namedtuple("Cpu", "cores fast logical fastLogical")

_lock = threading.Lock()
_cached = []


def parse(buffer):
	"""The processor's facts from what GetLogicalProcessorInformationEx(RelationProcessorCore) wrote, or None where the
	buffer holds no core."""
	cores = []
	offset = 0
	data = bytes(buffer or b"")
	while offset + 8 <= len(data):
		relationship, size = struct.unpack_from("<II", data, offset)
		if size < 8 or offset + size > len(data):
			break
		if relationship == RELATION_PROCESSOR_CORE and size >= 48:
			efficiency = data[offset + 9]
			groups = struct.unpack_from("<H", data, offset + 30)[0]
			threads = 0
			for g in range(max(1, groups)):
				place = offset + 32 + g * 16
				if place + 8 > offset + size:
					break
				threads += bin(struct.unpack_from("<Q", data, place)[0]).count("1")
			cores.append((efficiency, max(1, threads)))
		offset += size
	if not cores:
		return None
	top = max(c for c, _t in cores)
	fast = [t for c, t in cores if c == top]
	return Cpu(len(cores), len(fast), sum(t for _c, t in cores), sum(fast))


def _read():
	if host.LINUX:
		from ..onlinux import facts as system
		found = system.processorCores()
		return Cpu(*found) if found else None
	try:
		kernel = ctypes.WinDLL("kernel32", use_last_error=True)
	except (AttributeError, OSError):
		return None
	call = kernel.GetLogicalProcessorInformationEx
	call.argtypes = (ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32))
	call.restype = ctypes.c_int
	length = ctypes.c_uint32(0)
	if not call(RELATION_PROCESSOR_CORE, None, ctypes.byref(length)) and ctypes.get_last_error() != ERROR_INSUFFICIENT_BUFFER:
		return None
	if not length.value:
		return None
	buffer = ctypes.create_string_buffer(length.value)
	if not call(RELATION_PROCESSOR_CORE, buffer, ctypes.byref(length)):
		return None
	return parse(buffer.raw[:length.value])


def facts():
	"""This computer's processor, read once while NVDA runs, or None where Windows did not say."""
	with _lock:
		if not _cached:
			try:
				_cached.append(_read())
			except Exception:
				_cached.append(None)
		return _cached[0]


def hybrid(cpu):
	"""Whether the processor has efficiency cores beside its performance cores."""
	return bool(cpu) and 0 < cpu.fast < cpu.cores


def text(cpu):
	"""The processor in words, for the log and for what the user is told."""
	if not cpu:
		return "the processor's cores could not be read"
	words = f"{cpu.cores} cores, {cpu.logical} logical processors"
	if hybrid(cpu):
		words += f", of them {cpu.fast} performance cores and {cpu.cores - cpu.fast} efficiency cores"
	return words
