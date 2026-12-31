# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Runs VisionClaw's own tests (tests/run_all.py) on Linux, a share of them at a time:

  python3 linux/tests/run_existing.py 1/3

Those that are about Windows itself are not run there; WINDOWS_ONLY names each with its reason. One of them that has become
able to pass on Linux is not found by this script; --all runs them too, and says how each of them went.
"""
import os
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TESTS = os.path.join(ROOT, "tests")
sys.path.insert(0, TESTS)
import owntemp  # noqa: E402
import run_all  # noqa: E402

_alone = threading.Lock()

SECONDS = 900
_POWERSHELL = "It is about Windows PowerShell and scripts for it."
_WORDS = "It checks sentences and keys word for word as they are on Windows; on Linux they name Linda and its keys."
_GOOSE = (
	"It begins with downloading VisionClaw's own Goose for Windows. On Linux Goose comes as a package: test_visionclaw_goose.py works with "
	"the real one.")
_TOOLS = "It is about programs for Windows that VisionClaw downloads or finds there with winget."
_JANAS = "It is about the Janas engine, which is made only for Windows."
_OPEN = "A file that is open cannot be deleted on Windows; on Linux it can."
_FONTS = "The pictures it looks at are drawn with Windows' own fonts."
# Each was read before it was put here: what fails is what the test expects of Windows, not something VisionClaw should do on Linux.
WINDOWS_ONLY = {
	"test_psabilities.py": _POWERSHELL, "test_psdescribe.py": _POWERSHELL, "test_psforms.py": _POWERSHELL, "test_psloop.py": _POWERSHELL,
	"test_psrun.py": _POWERSHELL, "test_usecases.py": _POWERSHELL, "test_toolpacks.py": _POWERSHELL, "test_pocket.py": _POWERSHELL,
	"test_aboutself.py": _WORDS, "test_accessible.py": _WORDS, "test_computer.py": _WORDS, "test_everyday_skills.py": _WORDS, "test_gamepad.py": _WORDS,
	"test_languages.py": _WORDS, "test_libraries.py": _WORDS, "test_nvdalog.py": _WORDS, "test_places.py": _WORDS, "test_planning.py": _WORDS,
	"test_runtime.py": _WORDS, "test_skills_window.py": _WORDS,
	"test_goose.py": "The commands and paths it judges are those of PowerShell and cmd. What is judged on Linux is in test_layer.py.",
	"test_goose_attached.py": _GOOSE, "test_goose_change.py": _GOOSE, "test_goose_commands.py": _GOOSE, "test_goose_found.py": _GOOSE,
	"test_goose_hints.py": _GOOSE, "test_goose_library.py": _GOOSE, "test_goose_newer.py": _GOOSE, "test_goose_place.py": _GOOSE,
	"test_goose_purpose.py": _GOOSE, "test_goose_rounds.py": _GOOSE, "test_goose_talk.py": _GOOSE, "test_goose_tested.py": _GOOSE,
	"test_goose_timer.py": _GOOSE, "test_goose_tools.py": _GOOSE,
	"test_goosehints.py": "A file's name in capitals is the same file on Windows, and another one on Linux.",
	"test_attached.py": "A file's name in capitals is the same file on Windows, and another one on Linux.",
	"test_anytool.py": _TOOLS, "test_building.py": _TOOLS, "test_gitjobs.py": _TOOLS, "test_takeapart.py": _TOOLS,
	"test_native.py": "It is about the helpers, which are small Windows programs, and Microsoft's compiler.",
	"test_proving.py": "The programs it tries play sounds and open windows with Windows' own modules.",
	"test_trystart.py": "The programs it tries play sounds and open windows with Windows' own modules.",
	"test_diskspace.py": "What fills a drive on Windows and may be cleaned there. On Linux: test_layer.py, roomReport.",
	"test_engine_update.py": "It is about the engine that comes with the add-on for Windows and its updates. On Linux: test_layer.py.",
	"test_enginekinds.py": _JANAS, "test_janas_runtime.py": _JANAS,
	"test_pace.py": "The paths of its models are those of Windows.",
	"test_guides.py": _OPEN, "test_training.py": _OPEN,
	"test_ten.py": _FONTS, "test_ten_tools.py": _FONTS,
	"test_nvda_stdlib.py": "It is about the modules NVDA's own build for Windows brings. Linda has the whole library of Python.",
	"test_nvda_stub.py": "It has VisionClaw work in stand-ins for NVDA and Windows. On Linux it works in Linda itself: test_visionclaw.py and the others.",
	"test_ocr_alive.py": "It is about Windows' own text recognition. On Linux: test_visionclaw_actions.py, textInAPicture.",
	"test_voice.py": "It is about recording through Windows' own interface. On Linux: test_visionclaw_actions.py, volume.",
}


def attempt(name):
	folder, started = tempfile.mkdtemp(prefix=owntemp.PREFIX), time.monotonic()
	try:
		done = subprocess.run([sys.executable, os.path.join(TESTS, name)], cwd=TESTS, capture_output=True, text=True, errors="replace",
			env=dict(owntemp.environment(folder), PYTHONDONTWRITEBYTECODE="1"), timeout=SECONDS)  # Linda is started with -B too
		return done.returncode == 0 and done.stdout.strip().endswith("OK"), done.stdout, done.stderr, time.monotonic() - started
	except subprocess.TimeoutExpired as e:
		return False, str(e.stdout or ""), f"It ran longer than {SECONDS} s.", SECONDS
	finally:
		owntemp.removeTree(folder)


def one(name):
	"""Passed at once, or alone: several programs with windows that start at the same moment on one small display can fail to."""
	found = attempt(name)
	if not found[0]:
		with _alone:
			again = attempt(name)
		if again[0]:
			print(f"{name} failed beside the others and passed when it was run again:\n{found[2][-1200:]}", flush=True)
			return again
	return found


def main():
	share, of = (int(part) for part in sys.argv[1].split("/"))
	unknown = sorted(set(WINDOWS_ONLY) - set(run_all.TESTS))
	if unknown:
		sys.exit(f"Tests that are not there any more: {unknown}")
	names = [name for number, name in enumerate(run_all.TESTS) if number % of == share - 1 and ("--all" in sys.argv or name not in WINDOWS_ONLY)]
	failed = []
	with ThreadPoolExecutor(os.cpu_count() or 2) as pool:
		for name, (ok, out, err, seconds) in zip(names, pool.map(one, names)):
			print(f"{'passed' if ok else 'FAILED'}  {name}  {seconds:.0f} s", flush=True)
			if not ok:
				failed.append(name)
				print(out[-1200:], err[-2500:], flush=True)
	left = [name for number, name in enumerate(run_all.TESTS) if number % of == share - 1 and name not in names]
	print(f"{len(names) - len(failed)} passed, {len(failed)} failed, {len(left)} not run because they are about Windows.")
	for name in left:
		print(f"  not run: {name}: {WINDOWS_ONLY[name]}")
	if failed:
		sys.exit("Failed: " + ", ".join(failed))


if __name__ == "__main__":
	main()
