# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - what else is read about this computer for the set-up "find the best fit for this computer"
# (docs/PLAN-janas-lookatmyquant.md, J3), beside what hardware.py, processor.py and backend.py read: how the drive of the
# models is connected and how fast it reads, the processor's instructions a model engine uses, Windows' version, and
# whether the computer is on battery. Only read, on this computer, and sent nowhere. A fact that could not be read is None
# or "". No NVDA dependencies.
#
# Read on Microsoft Learn on 2026-12-21, and in the Windows SDK's headers (10.0.26100.0) on the owner's computer:
# - "STORAGE_DEVICE_DESCRIPTOR structure (winioctl.h)": Version, Size (DWORD), DeviceType, DeviceTypeModifier,
#   RemovableMedia, CommandQueueing (BYTE), four DWORD offsets, then BusType, so at byte 28. It comes back from
#   IOCTL_STORAGE_QUERY_PROPERTY with StorageDeviceProperty, 0 in STORAGE_PROPERTY_ID, and PropertyStandardQuery, 0.
# - "STORAGE_BUS_TYPE enumeration (winioctl.h)" and the header's order: 7 USB, 8 RAID, 11 SATA, 3 ATA, 12 SD, 13 MMC,
#   16 Storage Spaces, 17 NVMe, 19 UFS.
# - "File buffering": a file opened with FILE_FLAG_NO_BUFFERING (0x20000000) is read past Windows' cache; sizes, places
#   and the buffer must be multiples of the sector size, and VirtualAlloc gives memory on whole pages.
# - "IsProcessorFeaturePresent function": 40 AVX2, 41 AVX512F (both told since Windows 10, version 2004), 43 the ARM v8.2
#   dot product (since Windows 11). Zero also means that Windows cannot tell; no number for AVX-VNNI exists there, so that
#   one is not known. A program that runs emulated on ARM is told the emulated processor's.
# - "SYSTEM_POWER_STATUS structure (winbase.h)": ACLineStatus 0 on battery, 1 plugged in, 255 not known.

import collections
import ctypes
import os
import sys
import time
from ctypes import wintypes

from . import host

BUSES = {3: "sata", 7: "usb", 8: "raid", 11: "sata", 12: "sd", 13: "sd", 16: "raid", 17: "nvme", 19: "ufs"}
FEATURES = ((40, "AVX2"), (41, "AVX-512"), (43, "ARM dot product"))
# How much of a model file is read to time the drive, a piece at a time from places spread over the file, and for how
# long at the most. A piece is about what an engine reads for one expert.
PIECE = 4 * 2 ** 20
MOST_SECONDS = 2.0
MOST_BYTES = 1536 * 2 ** 20
LEAST_BYTES = 32 * 2 ** 20
_IOCTL_STORAGE_QUERY_PROPERTY = 0x2D1400
_GENERIC_READ, _SHARE_ALL, _OPEN_EXISTING, _NO_BUFFERING = 0x80000000, 0x7, 3, 0x20000000
_MEM_COMMIT_RESERVE, _MEM_RELEASE, _PAGE_READWRITE = 0x3000, 0x8000, 0x4

# bus: how the drive is connected ("nvme", "sata", "usb", "raid", "sd", "ufs"), "" where Windows did not say; readMBps: how
# fast it read just now; features: the processor's instructions of FEATURES; windows: (major, minor, build).
Scan = collections.namedtuple("Scan", "bus readMBps arch features windows onBattery cpu freeGb",
	defaults=("", None, "", (), None, None, None, None))


def _kernel():
	kernel = ctypes.WinDLL("kernel32", use_last_error=True)
	kernel.CreateFileW.restype = wintypes.HANDLE
	kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
		wintypes.DWORD, wintypes.HANDLE]
	kernel.CloseHandle.argtypes = [wintypes.HANDLE]
	kernel.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p,
		wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
	kernel.VirtualAlloc.restype = ctypes.c_void_p
	kernel.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]
	kernel.VirtualFree.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD]
	kernel.ReadFile.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
	kernel.SetFilePointerEx.argtypes = [wintypes.HANDLE, ctypes.c_longlong, ctypes.c_void_p, wintypes.DWORD]
	return kernel


def _open(kernel, name, access, flags=0):
	handle = kernel.CreateFileW(name, access, _SHARE_ALL, None, _OPEN_EXISTING, flags, None)
	return None if not handle or handle == ctypes.c_void_p(-1).value else handle


def busName(number):
	return BUSES.get(number, "")


def bus(drive):
	"""How a drive ("C:") is connected, or "" where Windows does not say, as for a network drive."""
	if not drive or len(drive) != 2 or drive[1] != ":":
		return ""
	kernel = _kernel()
	handle = _open(kernel, f"\\\\.\\{drive}", 0)
	if handle is None:
		return ""
	try:
		query, answer, returned = (ctypes.c_ubyte * 12)(), (ctypes.c_ubyte * 1024)(), wintypes.DWORD(0)
		if not kernel.DeviceIoControl(handle, _IOCTL_STORAGE_QUERY_PROPERTY, query, len(query), answer, len(answer),
				ctypes.byref(returned), None) or returned.value < 32:
			return ""
		return busName(int.from_bytes(bytes(answer[28:32]), "little"))
	finally:
		kernel.CloseHandle(handle)


def readSpeed(path, cancelled=lambda: False, clock=time.perf_counter):
	"""How many megabytes a second the drive reads of a file that is there, past Windows' cache, or None where the file is
	too small, could not be read, or the user stopped. Only reads; two seconds at the most and one piece more."""
	try:
		size = os.path.getsize(path)
	except OSError:
		return None
	pieces = min(MOST_BYTES, size) // PIECE
	if pieces * PIECE < LEAST_BYTES:
		return None
	kernel = _kernel()
	handle = _open(kernel, path, _GENERIC_READ, _NO_BUFFERING)
	if handle is None:
		return None
	buffer = kernel.VirtualAlloc(None, PIECE, _MEM_COMMIT_RESERVE, _PAGE_READWRITE)
	try:
		if not buffer:
			return None
		got, read, begun = wintypes.DWORD(0), 0, clock()
		# The places go over the whole file in a fixed order that never reads two neighbours after each other.
		inFile, step = size // PIECE, 0
		for number in range(pieces):
			if cancelled():
				return None
			step = (step + int(inFile * 0.618)) % inFile
			if not kernel.SetFilePointerEx(handle, step * PIECE, None, 0) or not kernel.ReadFile(
					handle, buffer, PIECE, ctypes.byref(got), None) or not got.value:
				return None
			read += got.value
			if clock() - begun >= MOST_SECONDS:
				break
		seconds = clock() - begun
		return read / 1e6 / seconds if read >= LEAST_BYTES and seconds > 0 else None
	finally:
		if buffer:
			kernel.VirtualFree(buffer, 0, _MEM_RELEASE)
		kernel.CloseHandle(handle)


def features():
	kernel = _kernel()
	return tuple(name for number, name in FEATURES if kernel.IsProcessorFeaturePresent(number))


class _Power(ctypes.Structure):
	_fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte), ("BatteryLifePercent", ctypes.c_ubyte),
		("SystemStatusFlag", ctypes.c_ubyte), ("BatteryLifeTime", wintypes.DWORD), ("BatteryFullLifeTime", wintypes.DWORD)]


def onBattery():
	"""Whether the computer runs on its battery; None where Windows does not know."""
	power = _Power()
	if not _kernel().GetSystemPowerStatus(ctypes.byref(power)):
		return None
	return {0: True, 1: False}.get(power.ACLineStatus)


def windows():
	"""Windows' version as (major, minor, build), from Python's own sys.getwindowsversion: the newer of what Windows tells
	the program (an older version for a program that does not say it knows Windows 10) and platform_version, read from
	kernel32.dll (an older build where Windows was updated without a new kernel32; both seen on 2026-12-21)."""
	version = sys.getwindowsversion()
	return max(tuple(version[:3]), tuple(getattr(version, "platform_version", None) or version[:3]))


def _safe(call, other=None):
	try:
		return call()
	except Exception:
		return other


def read(drive, modelFile="", arch="", cpu=None, freeGb=None, cancelled=lambda: False):
	"""Everything above in one record. drive: of the models ("C:"); modelFile: a model file that is there, to time the drive
	with, or ""."""
	if host.LINUX:
		from ..onlinux import facts
		plugged = _safe(facts.onMains)
		return Scan(
			bus=_safe(lambda: facts.driveBus(modelFile or os.path.expanduser("~")), ""),
			readMBps=_safe(lambda: facts.readSpeed(modelFile, cancelled)) if modelFile else None, arch=arch or "", features=_safe(facts.features, ()),
			windows=None, onBattery=None if plugged is None else not plugged, cpu=cpu, freeGb=freeGb)
	return Scan(
		bus=_safe(lambda: bus(drive), ""), readMBps=_safe(lambda: readSpeed(modelFile, cancelled)) if modelFile else None,
		arch=arch or "", features=_safe(features, ()), windows=_safe(windows), onBattery=_safe(onBattery), cpu=cpu, freeGb=freeGb)


# --- In words ---

_BUS_WORDS = {"nvme": "an NVMe SSD, the fast kind", "usb": "connected by USB", "sd": "a memory card", "ufs": "built-in flash storage",
	"raid": "several drives joined by Windows or its controller"}


def driveText(bus, kind):
	"""What kind of drive it is, in words. kind: "ssd", "hdd" or None (hardware.diskFacts)."""
	if bus == "sata":
		return {"ssd": "an SSD connected by SATA", "hdd": "a hard disk"}.get(kind, "a drive connected by SATA")
	if kind == "hdd":
		return "a hard disk" + (" connected by USB" if bus == "usb" else "")
	if bus == "usb":
		return ("an SSD " if kind == "ssd" else "a drive ") + "connected by USB"
	return _BUS_WORDS.get(bus) or {"ssd": "an SSD"}.get(kind, "a drive whose kind Windows did not say")


def lines(here, scan):
	"""What was found about this computer beside fitcheck.machineText, a line to a fact, for the read-only box of the
	set-up. here: fitcheck.Machine."""
	found = []
	if here.ramGb:
		found.append(f"Memory: {here.ramGb:.0f} GB" + (f", {scan.freeGb:.0f} GB of it free now." if scan.freeGb is not None else "."))
	kind = {"x64": "for x64", "arm64": "for ARM"}.get(scan.arch, "")
	cpu = scan.cpu
	if cpu or kind:
		text = "Processor" + (f" {kind}" if kind else "")
		if cpu:
			text += f": {cpu.cores} cores" + (
				f", {cpu.fast} of them fast ones and {cpu.cores - cpu.fast} slower ones that save power" if cpu.fast < cpu.cores else "")
		found.append(text + ".")
	for device in here.devices:
		found.append(f"Graphics: {device.name}, " + ("a card with memory of its own" if device.dedicated else
			"a chip built into the processor, which shares the computer's memory") + f", {device.totalMb / 1024:.0f} GB.")
	if not here.devices:
		found.append("Graphics: no chip a model can use, so models run on the processor.")
	text = f"Models are kept on drive {here.drive}, " if here.drive else "Models are kept on "
	text += driveText(scan.bus, here.diskKind)
	if here.diskFree is not None:
		text += f", with {here.diskFree / 2 ** 30:.0f} GB free"
	found.append(text + (f"; it read {scan.readMBps:,.0f} megabytes a second just now." if scan.readMBps else "."))
	if scan.windows:
		found.append(f"Windows {11 if scan.windows[2] >= 22000 else 10}, build {scan.windows[2]}.")
	if scan.onBattery:
		found.append("The computer runs on its battery; models answer more slowly then.")
	return found
