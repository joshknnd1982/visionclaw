# Copyright (C) 2026 Athiban Vijay
# Modified for VisionClaw, 2026, by Josh Kennedy.
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - checks the computer at setup, so slow computers hear about it before the big download.

import ctypes
from ctypes import wintypes

import addonHandler

from .claw import host

addonHandler.initTranslation()

# VisionClaw uses about 3 GB while it is ready.
MIN_MEMORY_GB = 8
# Display adapters that cannot run the vision data.
_NO_GPU = ("microsoft basic", "remote display", "remotefx", "virtual", "vmware svga", "hyper-v", "citrix", "parsec")


class _MemoryStatus(ctypes.Structure):
	_fields_ = [
		("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
		("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
		("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
		("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
		("ullAvailExtendedVirtual", ctypes.c_ulonglong),
	]


class _DisplayDevice(ctypes.Structure):
	_fields_ = [
		("cb", wintypes.DWORD), ("DeviceName", wintypes.WCHAR * 32), ("DeviceString", wintypes.WCHAR * 128),
		("StateFlags", wintypes.DWORD), ("DeviceID", wintypes.WCHAR * 128), ("DeviceKey", wintypes.WCHAR * 128),
	]


def _memoryStatus():
	status = _MemoryStatus()
	status.dwLength = ctypes.sizeof(status)
	if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
		return None
	return status


def memoryGb():
	if host.LINUX:
		return _memory(1)
	status = _memoryStatus()
	return status.ullTotalPhys / 1024 ** 3 if status else None


def freeMemoryGb():
	"""Memory other programs can still get, in gigabytes, or None if Windows does not say."""
	if host.LINUX:
		return _memory(0)
	status = _memoryStatus()
	return status.ullAvailPhys / 1024 ** 3 if status else None


def _memory(which):
	"""The free (0) or the whole (1) memory on Linux, in gigabytes, or None."""
	from .onlinux import facts
	try:
		return facts.memory()[which] / 1024 ** 3
	except OSError:
		return None


def graphicsAdapters():
	if host.LINUX:
		from .onlinux import facts
		return facts.graphics()
	names = []
	device = _DisplayDevice()
	device.cb = ctypes.sizeof(device)
	i = 0
	while ctypes.windll.user32.EnumDisplayDevicesW(None, i, ctypes.byref(device), 0):
		if device.DeviceString and device.DeviceString not in names:
			names.append(device.DeviceString)
		i += 1
	return names


# Whether a drive is an SSD or a hard disk, as Windows tells it: IOCTL_STORAGE_QUERY_PROPERTY with
# StorageDeviceSeekPenaltyProperty and PropertyStandardQuery gives DEVICE_SEEK_PENALTY_DESCRIPTOR, whose IncursSeekPenalty
# is true for a disk that turns. Read on 2026-11-21 from the Windows SDK's winioctl.h (10.0.26100.0) on the owner's
# computer: IOCTL_STORAGE_QUERY_PROPERTY is CTL_CODE(FILE_DEVICE_MASS_STORAGE 0x2d, 0x0500, METHOD_BUFFERED 0,
# FILE_ANY_ACCESS 0), so 0x2D1400; StorageDeviceSeekPenaltyProperty is 7 in STORAGE_PROPERTY_ID, PropertyStandardQuery 0;
# STORAGE_PROPERTY_QUERY is {PropertyId, QueryType, BYTE AdditionalParameters[1]}; DEVICE_SEEK_PENALTY_DESCRIPTOR is
# {DWORD Version, DWORD Size, BOOLEAN IncursSeekPenalty}; and from Microsoft Learn's pages on IOCTL_STORAGE_QUERY_PROPERTY
# and DEVICE_SEEK_PENALTY_DESCRIPTOR. The volume is opened with no access at all (CreateFileW with 0), which is enough
# to ask about the device and needs no administrator rights. Only read; nothing is changed.
_IOCTL_STORAGE_QUERY_PROPERTY = 0x2D1400
_STORAGE_DEVICE_SEEK_PENALTY_PROPERTY = 7
_PROPERTY_STANDARD_QUERY = 0
_FILE_SHARE_READ_WRITE = 0x1 | 0x2
_OPEN_EXISTING = 3


class _StoragePropertyQuery(ctypes.Structure):
	_fields_ = [("PropertyId", wintypes.DWORD), ("QueryType", wintypes.DWORD), ("AdditionalParameters", ctypes.c_ubyte * 1)]


class _SeekPenalty(ctypes.Structure):
	_fields_ = [("Version", wintypes.DWORD), ("Size", wintypes.DWORD), ("IncursSeekPenalty", ctypes.c_ubyte)]


def _driveKind(drive):
	""""hdd" for a drive that turns, "ssd" for one that does not, None where Windows does not say (a network drive)."""
	if not drive or len(drive) != 2 or drive[1] != ":":
		return None
	kernel = ctypes.windll.kernel32
	kernel.CreateFileW.restype = wintypes.HANDLE
	kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
		wintypes.DWORD, wintypes.HANDLE]
	handle = kernel.CreateFileW(f"\\\\.\\{drive}", 0, _FILE_SHARE_READ_WRITE, None, _OPEN_EXISTING, 0, None)
	if not handle or handle == ctypes.c_void_p(-1).value:
		return None
	try:
		query = _StoragePropertyQuery(_STORAGE_DEVICE_SEEK_PENALTY_PROPERTY, _PROPERTY_STANDARD_QUERY)
		answer = _SeekPenalty()
		returned = wintypes.DWORD(0)
		if not kernel.DeviceIoControl(wintypes.HANDLE(handle), _IOCTL_STORAGE_QUERY_PROPERTY, ctypes.byref(query),
				ctypes.sizeof(query), ctypes.byref(answer), ctypes.sizeof(answer), ctypes.byref(returned), None):
			return None
		if returned.value < ctypes.sizeof(answer) - 3:
			return None
		return "hdd" if answer.IncursSeekPenalty else "ssd"
	finally:
		kernel.CloseHandle(wintypes.HANDLE(handle))


def diskFacts(path):
	"""(free bytes, "ssd", "hdd" or None, the drive like "C:") of the drive that holds path, which need not exist yet.
	Anything that cannot be found out is None or ""."""
	import os
	import shutil
	path = os.path.abspath(path or ".")
	drive = os.path.splitdrive(path)[0]
	here = path
	while here and not os.path.exists(here) and os.path.dirname(here) != here:
		here = os.path.dirname(here)
	try:
		free = shutil.disk_usage(here).free
	except OSError:
		free = None
	if host.LINUX:
		from .onlinux import facts
		return free, facts.driveKind(here), ""
	try:
		kind = _driveKind(drive)
	except (OSError, AttributeError, ValueError):
		kind = None
	return free, kind, drive if len(drive) == 2 else ""


def hasUsableGpu(adapters):
	return any(not any(bad in name.lower() for bad in _NO_GPU) for name in adapters)


def warnings(memory=None, adapters=None):
	"""Plain-language warnings about this computer, or an empty list if it should be fine."""
	try:
		memory = memoryGb() if memory is None else memory
		adapters = graphicsAdapters() if adapters is None else adapters
	except Exception:
		return []
	found = []
	if memory is not None and memory < MIN_MEMORY_GB - 0.5:
		found.append(_(
			# Translators: Warning at setup. {gb} is the computer's memory in gigabytes.
			"This computer has {gb} GB of memory. VisionClaw uses about 3 GB while it is ready, "
			"so it may be slow, and other programs may slow down. You can turn off "
			"\"Get ready when NVDA starts\" in VisionClaw settings to save memory."
		).format(gb=round(memory)))
	if not hasUsableGpu(adapters):
		found.append(_(
			# Translators: Warning at setup when no graphics chip was found.
			"No graphics chip was found that VisionClaw can use, so descriptions will run on the processor "
			"and may take 5 to 15 seconds."
		))
	return found
