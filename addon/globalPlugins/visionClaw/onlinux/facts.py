# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - facts about the computer, read from the kernel's own files (proc(5), sysfs(5)) and nothing else. Every
# reader takes the root folder it reads from, so that the tests can give it made-up files. Nothing here needs Linda.

import glob
import os
import platform
import re
import shutil
import socket
import time

_REAL = ("ext2", "ext3", "ext4", "btrfs", "xfs", "f2fs", "zfs", "bcachefs", "vfat", "exfat", "ntfs", "ntfs3", "fuseblk", "hfsplus", "udf", "jfs")
_ESCAPED = re.compile(r"\\([0-7]{3})")
# PCI vendors of graphics chips, by the number the kernel gives ("The PCI ID Repository", pci-ids.ucw.cz).
_VENDORS = {"0x1002": "AMD", "0x10de": "NVIDIA", "0x8086": "Intel", "0x1af4": "Virtio virtual", "0x15ad": "VMware SVGA",
	"0x1234": "QEMU virtual", "0x1b36": "QXL virtual", "0x80ee": "VirtualBox virtual"}


def _read(path):
	try:
		with open(path, encoding="utf-8", errors="replace") as f:
			return f.read()
	except OSError:
		return ""


def memory(root="/"):
	"""(free bytes, total bytes) of the memory; free is what programs can still get, MemAvailable."""
	values = dict(re.findall(r"^(\w+):\s+(\d+) kB", _read(os.path.join(root, "proc/meminfo")), re.MULTILINE))
	if "MemTotal" not in values:
		raise OSError("The system did not say how much memory there is.")
	return int(values.get("MemAvailable") or values.get("MemFree") or 0) * 1024, int(values["MemTotal"]) * 1024


def upSeconds(root="/"):
	text = _read(os.path.join(root, "proc/uptime"))
	return int(float(text.split()[0])) if text else 0


def processorName(root="/"):
	text = _read(os.path.join(root, "proc/cpuinfo"))
	for key in ("model name", "Hardware", "Model"):
		found = re.search(rf"^{key}\s*:\s*(.+)$", text, re.MULTILINE)
		if found:
			return " ".join(found.group(1).split())
	return ""


def processorCores(root="/"):
	"""(cores, fast cores, logical processors, logical processors of the fast cores), or None. A core is known by its place
	(physical_package_id, core_id); fast cores are those with the highest cpu_capacity, or, on Intel's processors with two
	kinds of core, those the kernel lists in /sys/devices/cpu_core."""
	cores = {}
	for folder in glob.glob(os.path.join(glob.escape(os.path.join(root, "sys/devices/system/cpu")), "cpu[0-9]*")):
		core = _read(os.path.join(folder, "topology/core_id")).strip()
		if not core:
			continue  # switched off
		place = (_read(os.path.join(folder, "topology/physical_package_id")).strip(), core)
		number = int(re.search(r"\d+$", folder).group())
		capacity = _read(os.path.join(folder, "cpu_capacity")).strip()
		cores.setdefault(place, []).append((number, int(capacity) if capacity.isdigit() else 0))
	if not cores:
		return None
	listed = numbers(_read(os.path.join(root, "sys/devices/cpu_core/cpus")))
	if listed:
		fast = [threads for threads in cores.values() if threads[0][0] in listed]
	else:
		top = max(capacity for threads in cores.values() for _number, capacity in threads)
		fast = [threads for threads in cores.values() if max(capacity for _number, capacity in threads) == top]
	return len(cores), len(fast), sum(len(threads) for threads in cores.values()), sum(len(threads) for threads in fast)


def numbers(text):
	"""The numbers of a kernel list such as "0-3,8"."""
	found = set()
	for part in (text or "").strip().split(","):
		first, dash, last = part.partition("-")
		if first.isdigit() and (not dash or last.isdigit()):
			found.update(range(int(first), int(last if dash else first) + 1))
	return found


def graphics(root="/"):
	"""The names of the graphics chips, as far as the kernel says: the maker, and the driver's name."""
	found = []
	for card in sorted(glob.glob(os.path.join(glob.escape(os.path.join(root, "sys/class/drm")), "card[0-9]*"))):
		if "-" in os.path.basename(card):
			continue  # a connector of the card
		vendor = _read(os.path.join(card, "device/vendor")).strip().lower()
		driver = re.search(r"^DRIVER=(.+)$", _read(os.path.join(card, "device/uevent")), re.MULTILINE)
		name = " ".join(part for part in (_VENDORS.get(vendor, ""), "graphics", f"({driver.group(1)})" if driver else "") if part)
		if (vendor or driver) and name not in found:
			found.append(name)
	return found


def mounts(root="/"):
	"""The drives that are mounted: (folder, device, kind of file system), each device once, the shortest folder of it.
	Network drives, and what the kernel only shows as files, are left out."""
	found = {}
	for line in _read(os.path.join(root, "proc/mounts")).splitlines():
		parts = [_ESCAPED.sub(lambda code: chr(int(code.group(1), 8)), part) for part in line.split(" ")]
		if len(parts) < 3 or parts[2] not in _REAL or parts[1].startswith(("/nix/store", "/boot", "/efi", "/snap", "/var/lib/docker")):
			continue
		device, folder, kind = parts[:3]
		if device not in found or len(folder) < len(found[device][0]):
			found[device] = (folder, device, kind)
	return sorted(found.values())


def drives():
	"""(the folder a drive is at, its label, free bytes, total bytes) of each drive."""
	labels = {}
	for link in glob.glob("/dev/disk/by-label/*"):
		name = re.sub(r"\\x([0-9a-fA-F]{2})", lambda code: chr(int(code.group(1), 16)), os.path.basename(link))
		labels[os.path.realpath(link)] = name
	found = []
	for folder, device, _kind in mounts():
		try:
			usage = shutil.disk_usage(folder)
		except OSError:
			continue
		if usage.total:
			found.append((folder, labels.get(os.path.realpath(device), ""), usage.free, usage.total))
	return found


def driveKind(path, root="/"):
	""""hdd" for a drive that turns, "ssd" for one that does not, None where the kernel does not say."""
	try:
		number = os.stat(path).st_dev
	except OSError:
		return None
	block = os.path.realpath(os.path.join(root, f"sys/dev/block/{os.major(number)}:{os.minor(number)}"))
	for folder in (block, os.path.dirname(block)):  # a partition's drive is the folder above it
		says = _read(os.path.join(folder, "queue/rotational")).strip()
		if says:
			return "hdd" if says == "1" else "ssd"
	return None


def onMains(root="/"):
	"""True where the computer is plugged in or has no battery, False on its battery, None where nobody says."""
	battery = None
	for folder in glob.glob(os.path.join(glob.escape(os.path.join(root, "sys/class/power_supply")), "*")):
		kind = _read(os.path.join(folder, "type")).strip()
		if kind in ("Mains", "USB") and _read(os.path.join(folder, "online")).strip() == "1":
			return True
		if kind == "Battery" and _read(os.path.join(folder, "scope")).strip() != "Device":
			battery = _read(os.path.join(folder, "status")).strip()
	if battery is None:
		return True if os.path.isdir(os.path.join(root, "sys/class")) else None
	return battery != "Discharging"


def times(root="/"):
	"""(how long all processors were idle, how long there was in all), in the kernel's ticks, or None."""
	parts = _read(os.path.join(root, "proc/stat")).split("\n", 1)[0].split()
	if len(parts) < 6 or parts[0] != "cpu":
		return None
	# user nice system idle iowait irq softirq steal; guest time is in user already.
	values = [int(value) for value in parts[1:9]]
	return values[3] + values[4], sum(values)


def connected(root="/"):
	"""Whether a network card other than the computer's own loop has a route out. Nothing is sent."""
	for line in _read(os.path.join(root, "proc/net/route")).splitlines()[1:]:
		parts = line.split()
		if len(parts) > 3 and parts[0] != "lo" and parts[1] == "00000000":
			return True
	return any(line.split()[0] == "0" * 32 and line.split()[-1] != "lo" and line.split()[1] == "00"
		for line in _read(os.path.join(root, "proc/net/ipv6_route")).splitlines() if len(line.split()) > 9)


def address():
	"""This computer's address on the network, or "". A datagram socket that is given an address to send to asks only the
	kernel which card would be used; nothing is sent."""
	with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as asked:
		try:
			asked.connect(("192.0.2.1", 9))  # an address kept for documentation (RFC 5737)
			found = asked.getsockname()[0]
		except OSError:
			return ""
	return "" if found.startswith("127.") or found == "0.0.0.0" else found


def system(root="/"):
	"""The name and version of the distribution, as "Sona Linux 26.05"."""
	values = dict(re.findall(r'^(\w+)="?(.*?)"?$', _read(os.path.join(root, "etc/os-release")), re.MULTILINE))
	return values.get("PRETTY_NAME") or values.get("NAME") or "Linux"


def kernel():
	return platform.release()


def programFile(pid):
	try:
		return os.readlink(f"/proc/{int(pid)}/exe")
	except (OSError, ValueError):
		return ""


# --- For the set-up that finds the best model (claw/scan.py) ---

def _block(path, root="/"):
	"""The kernel's folder of the drive a path is on: /sys/dev/block/MAJOR:MINOR, as a real path, or ""."""
	number = os.stat(path).st_dev
	found = os.path.realpath(os.path.join(root, f"sys/dev/block/{os.major(number)}:{os.minor(number)}"))
	return found if os.path.isdir(found) else ""


def driveBus(path):
	"""How the drive of a path is connected, in claw/scan.py's words, read from the way the kernel names its place, or ""."""
	place = _block(path)
	for part, name in (("/nvme", "nvme"), ("/usb", "usb"), ("/mmc", "sd"), ("/ufs", "ufs"), ("/ata", "sata"), ("/md", "raid")):
		if part in place:
			return name
	return ""


def readSpeed(path, cancelled=lambda: False):
	"""How many megabytes a second the drive reads of a file, at most two seconds long, or None. What the kernel keeps in
	memory of the file is given back first (posix_fadvise, POSIX_FADV_DONTNEED), so that the drive is timed and not it."""
	from ..claw import scan
	size = os.path.getsize(path)
	pieces = min(scan.MOST_BYTES, size) // scan.PIECE
	if pieces * scan.PIECE < scan.LEAST_BYTES:
		return None
	opened = os.open(path, os.O_RDONLY)
	try:
		os.posix_fadvise(opened, 0, 0, os.POSIX_FADV_DONTNEED)
		os.posix_fadvise(opened, 0, 0, os.POSIX_FADV_RANDOM)
		inFile, step, read, begun = size // scan.PIECE, 0, 0, time.perf_counter()
		for _number in range(pieces):
			if cancelled():
				return None
			step = (step + int(inFile * 0.618)) % inFile
			read += len(os.pread(opened, scan.PIECE, step * scan.PIECE))
			if time.perf_counter() - begun >= scan.MOST_SECONDS:
				break
		seconds = time.perf_counter() - begun
		return read / 1e6 / seconds if read >= scan.LEAST_BYTES and seconds > 0 else None
	finally:
		os.close(opened)


def features(root="/"):
	"""The processor's instructions a model engine uses, by claw/scan.py's names."""
	found = re.search(r"^(?:flags|Features)\s*:\s*(.+)$", _read(os.path.join(root, "proc/cpuinfo")), re.MULTILINE)
	flags = set(found.group(1).split()) if found else set()
	return tuple(name for flag, name in (("avx2", "AVX2"), ("avx512f", "AVX-512"), ("asimddp", "ARM dot product")) if flag in flags)


def fileSystem(folder):
	"""The name of the file system a folder is on, as "ext4", or "" where the kernel does not say."""
	folder, best = os.path.realpath(folder), ("", "")
	for line in _read("/proc/mounts").splitlines():
		parts = line.split(" ")
		if len(parts) > 2 and (folder + "/").startswith(parts[1].rstrip("/") + "/") and len(parts[1]) >= len(best[0]):
			best = (parts[1], parts[2])
	return best[1]
