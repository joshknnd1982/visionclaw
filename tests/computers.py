# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Made-up computers for the scan and the set-up of Qwen 4 (tests/test_scan.py, tests/test_bestfit.py). Written on
2026-12-21 before claw/bestfit.py was."""
import harness  # noqa: F401
from visionClaw.claw import backend, fitcheck
from visionClaw.claw.processor import Cpu
from visionClaw.claw.scan import Scan

GB = 2 ** 30
WIN11 = (10, 0, 26200)


def card(name, gb):
	return backend.Device("Vulkan0", name, int(gb * 1024), int(gb * 1024 * 0.92), True)


def chip(name, gb):
	return backend.Device("Vulkan0", name, int(gb * 1024), int(gb * 1024 * 0.9), False)


def computer(ram, devices=(), kind="ssd", bus="nvme", speed=3000, free=400, arch="x64", windows=WIN11, features=("AVX2",),
		battery=False, cpu=Cpu(8, 8, 16, 16), freeGb=None, choice="auto"):
	"""(fitcheck.Machine, scan.Scan). freeGb: memory free now; about what a computer of that size has with NVDA open."""
	here = fitcheck.machine(ram, list(devices), choice, free * GB, kind, "C:")
	return here, Scan(bus=bus, readMBps=speed, arch=arch, features=features, windows=windows, onBattery=battery, cpu=cpu,
		freeGb=max(1.0, ram - 6.2) if freeGb is None else freeGb)


OWNER = computer(31.3, [card("NVIDIA GeForce RTX 5060 Laptop GPU", 7.96), chip("AMD Radeon 780M Graphics", 15)])
BIGCARD = computer(63.8, [card("NVIDIA GeForce RTX 4090", 24)], speed=6500)
LAPTOP16 = computer(15.8, [chip("Intel(R) Iris(R) Xe Graphics", 7.8)], speed=2900)
LAPTOP16_SATA = computer(15.8, [chip("Intel(R) UHD Graphics", 7.8)], bus="sata", speed=480)
OLD8 = computer(7.9, [], kind="hdd", bus="sata", speed=95, features=(), windows=(10, 0, 19045), cpu=Cpu(2, 2, 4, 4))
PLAIN32 = computer(31.8, [], speed=2400)
ARM16 = computer(15.6, [chip("Qualcomm(R) Adreno(TM) X1-85 GPU", 7.7)], arch="arm64", features=("ARM dot product",),
	cpu=Cpu(12, 8, 12, 8))
ARC16 = computer(15.9, [card("Intel(R) Arc(TM) A580 Graphics", 8)])
USB16 = computer(15.8, [], bus="usb", speed=380)
OLDWINDOWS16 = computer(15.8, [], windows=(10, 0, 17763))

# What the set-up must suggest first on each: (the model's id, the engine). Written before claw/bestfit.py, from what was
# measured on 2026-12-21 (docs/STATUS.md, "Janas-LLM measured") and the rules on quants. SMALLER: not Qwen 4 but a smaller Qwen.
SMALLER = "smaller"
Q4, Q4KM = "qwen4-35b-a3b-udq4kxl", "qwen4-35b-a3b"
DEVELOPMENT = (
	("the owner's", OWNER, (Q4, "llama")), ("a 24 GB card", BIGCARD, (Q4, "llama")), ("16 GB, NVMe", LAPTOP16, (Q4KM, "janas")),
	("16 GB, SATA", LAPTOP16_SATA, SMALLER), ("8 GB, hard disk", OLD8, SMALLER), ("32 GB, no card", PLAIN32, (Q4, "llama")),
	("16 GB, ARM", ARM16, (Q4KM, "janas")), ("16 GB, an 8 GB card", ARC16, (Q4, "llama")), ("16 GB, USB drive", USB16, SMALLER),
	("16 GB, Windows of 2018", OLDWINDOWS16, SMALLER))
HELD_OUT = (
	("24 GB, no card", computer(23.7, [chip("AMD Radeon 780M Graphics", 11)]), (Q4, "llama")),
	("12 GB, NVMe", computer(11.8, []), SMALLER),
	("16 GB, a 4 GB card", computer(15.8, [card("NVIDIA GeForce GTX 1650", 4)]), SMALLER),
	("64 GB, hard disk", computer(63.8, [], kind="hdd", bus="sata", speed=140), SMALLER),
	("32 GB, SATA SSD", computer(31.8, [], bus="sata", speed=510), (Q4, "llama")),
	("32 GB, ARM", computer(31.6, [chip("Qualcomm(R) Adreno(TM) X1-85 GPU", 15)], arch="arm64"), (Q4, "llama")),
	("16 GB, a card the user turned off", computer(15.9, [card("NVIDIA GeForce RTX 3070", 8)], choice="cpu"), (Q4KM, "janas")),
	("16 GB on battery", computer(15.8, [], battery=True), (Q4KM, "janas")),
	("48 GB, a 12 GB card", computer(47.8, [card("NVIDIA GeForce RTX 3060", 12)]), (Q4, "llama")),
	("memory not known", computer(None, [], freeGb=0), (Q4, "llama")),
	("16 GB, a fast drive of a kind not said", computer(15.8, [], bus="", speed=2800), (Q4KM, "janas")),
	("16 GB, a slow NVMe", computer(15.8, [], speed=700), SMALLER),
	("8 GB, an 8 GB card", computer(7.8, [card("NVIDIA GeForce RTX 3070", 8)]), SMALLER),
	("16 GB, an older 32-bit kind of processor", computer(15.8, [], arch=""), SMALLER))
