# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""What else is read about a computer for the set-up (claw/scan.py): made-up computers said in words, and this computer
read for real, reading only."""
import os
import sys
import tempfile

import computers
import owntemp  # noqa: F401  (this test's temporary files go when it ends)
from visionClaw.claw import scan

text = " ".join(scan.lines(*computers.LAPTOP16))
assert "Memory: 16 GB, 10 GB of it free now." in text and "Processor for x64: 8 cores." in text
assert "an NVMe SSD, the fast kind" in text and "it read 2,900 megabytes a second just now" in text and "400 GB free" in text
assert "a chip built into the processor, which shares the computer's memory" in text and "Windows 11, build 26200." in text
text = " ".join(scan.lines(*computers.OLD8))
assert "a hard disk" in text and "no chip a model can use" in text and "Windows 10, build 19045." in text
assert "8 of them fast ones and 4 slower ones that save power" in " ".join(scan.lines(*computers.ARM16))
assert "Processor for ARM" in " ".join(scan.lines(*computers.ARM16))
assert "an SSD connected by SATA" in " ".join(scan.lines(*computers.LAPTOP16_SATA))
assert "an SSD connected by USB" in " ".join(scan.lines(*computers.USB16))
assert "battery" in " ".join(scan.lines(*computers.computer(15.8, battery=True)))
# Facts that could not be read are left out, never guessed.
here, _known = computers.PLAIN32
text = " ".join(scan.lines(here._replace(ramGb=None, diskKind=None, diskFree=None, drive=""), scan.Scan()))
assert "None" not in text and "Windows did not say" in text and "Memory" not in text and "Windows 1" not in text
for made in (computers.OWNER, computers.BIGCARD, computers.ARC16, computers.OLDWINDOWS16):
	for line in scan.lines(*made):
		assert line.endswith(".") and "None" not in line, line

assert scan.busName(17) == "nvme" and scan.busName(11) == "sata" and scan.busName(7) == "usb" and scan.busName(99) == ""
assert scan.bus("") == "" and scan.bus("\\\\server\\share") == ""
assert scan.readSpeed("C:\\there\\is\\no\\such.gguf") is None

if sys.platform == "win32":
	drive = os.path.splitdrive(os.path.abspath(__file__))[0]
	found = scan.read(drive, "", "x64")
	assert found.windows[0] == 10 and found.windows[2] >= 10240 and found.onBattery in (True, False, None)
	assert found.bus in set(scan.BUSES.values()) | {""} and found.readMBps is None
	with tempfile.TemporaryDirectory() as folder:
		path = os.path.join(folder, "part.gguf")
		with open(path, "wb") as f:
			f.write(b"x" * 100)
		assert scan.readSpeed(path) is None, "a file this small says nothing"
		with open(path, "wb") as f:
			for number in range(40):
				f.write(os.urandom(2 ** 20))
		assert scan.readSpeed(path) > 5
		assert scan.readSpeed(path, cancelled=lambda: True) is None
		os.remove(path)  # nothing holds it open
print("test_scan: all passed. OK")
