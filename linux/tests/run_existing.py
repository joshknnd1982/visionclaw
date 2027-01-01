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
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TESTS = os.path.join(ROOT, "tests")
sys.path.insert(0, TESTS)
import owntemp  # noqa: E402
import run_all  # noqa: E402

SECONDS = 900
_POWERSHELL = "It is about Windows PowerShell and scripts for it. What VisionClaw does by itself on Linux: test_abilities.py."
_WORDS = "It checks sentences and keys word for word as they are on Windows; on Linux they name Linda and its keys."
_GOOSE = (
	"It begins with downloading VisionClaw's own Goose for Windows. On Linux Goose comes as a package: test_visionclaw_goose.py works with "
	"the real one.")
_TOOLS = "It is about winget and programs for Windows. On Linux tools come through Nix: test_layer.py and test_nix.py."
_JANAS = "It has the Janas engine downloaded and unpacked for Windows. On Linux it comes in the package: test_layer.py starts the real one."
_OPEN = "A file that is open cannot be deleted on Windows; on Linux it can."
_FONTS = "The pictures it looks at are drawn with Windows' own fonts."
# Each was read before it was put here: what fails is what the test expects of Windows, not something VisionClaw should do on Linux.
WINDOWS_ONLY = {
	"test_psabilities.py": _POWERSHELL, "test_psdescribe.py": _POWERSHELL, "test_psforms.py": _POWERSHELL, "test_psloop.py": _POWERSHELL,
	"test_psrun.py": _POWERSHELL, "test_usecases.py": _POWERSHELL, "test_toolpacks.py": _POWERSHELL, "test_pocket.py": _POWERSHELL,
	"test_psalike.py": "It names the commands of PowerShell and the programs of Windows that do a tool's job. Those of Linux: test_abilities.py, Alike.",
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
	"test_anytool.py": _TOOLS, "test_tools_window.py": _TOOLS, "test_gittool.py": _TOOLS, "test_building.py": _TOOLS, "test_gitjobs.py": _TOOLS, "test_takeapart.py": _TOOLS,
	"test_native.py": "It is about the helpers as small Windows programs, and Microsoft's compiler. On Linux: test_helpers.py and test_visionclaw_tools.py.",
	"test_proving.py": "The programs it tries play sounds and open windows with Windows' own modules. On Linux: test_programs.py.",
	"test_trystart.py": "The programs it tries play sounds and open windows with Windows' own modules.",
	"test_diskspace.py": "What fills a drive on Windows and may be cleaned there. On Linux: test_layer.py, roomReport.",
	"test_engine_update.py": "It is about the engine that comes with the add-on for Windows and its updates. On Linux: test_layer.py.",
	"test_enginekinds.py": _JANAS, "test_janas.py": _JANAS, "test_janas_runtime.py": _JANAS, "test_janas_update.py": _JANAS,
	"test_pace.py": "The paths of its models are those of Windows.",
	"test_guides.py": _OPEN, "test_training.py": _OPEN,
	"test_ten.py": _FONTS, "test_ten_tools.py": _FONTS,
	"test_nvda_stdlib.py": "It is about the modules NVDA's own build for Windows brings. Linda has the whole library of Python.",
	"test_nvda_stub.py": "It has VisionClaw work in stand-ins for NVDA and Windows. On Linux it works in Linda itself: test_visionclaw.py and the others.",
	"test_ocr_alive.py": "It is about Windows' own text recognition. On Linux: test_visionclaw_actions.py, textInAPicture.",
	"test_voice.py": "It is about recording through Windows' own interface. On Linux: test_visionclaw_actions.py, volume.",
}


_ON_WINDOWS = "The computers it is about run Windows. On Linux the package says whether the Janas engine is there."
_NAMES = "Its sentences name programs of Windows; the programs of Linux are in test_layer.py, Programs."
# Where one line or two of a test are about Windows and the rest is not: {test: (what it says, what is checked here, ..., why)}.
DIFFERENT = {
	"test_intent.py": (
		'"adb pull /sdcard/a.jpg", "adb shell wm size"):', '"adb shell wm size"):',
		"/sdcard/a.jpg may be a file of this computer on Linux, outside the project folder, so VisionClaw asks about it."),
	"test_updates.py": (
		"You have 0.7.0. It is a download of 31 MB. What is new", "You have 0.7.0. What is new",
		'"0.7.0").endswith("It is a download of 31 MB.")', '"0.7.0").endswith("You have 0.7.0.")',
		"On Linux the package brings the new version, so no size of a download is said."),
	"test_engines.py": (
		'check("update the engine" in offers.overview({}) and "get FFmpeg for video" in offers.overview({"ffmpeg": False}), "the overview names both")',
		'check("update the engine" not in offers.overview({}) and "get FFmpeg" not in offers.overview({"ffmpeg": False}), "the overview names neither")',
		"The engine and FFmpeg come with the package on Linux, so neither is offered as a download."),
	"test_goosewindow.py": (
		"	spec.loader.exec_module(made)\n", "	here, sys.platform = sys.platform, 'win32'\n	spec.loader.exec_module(made)\n	sys.platform = here\n",
		"The keys and the speech are tried with stand-ins for NVDA's objects. With Linda's own: test_visionclaw_goosewindow.py."),
	"test_lookup.py": (
		"from visionClaw.claw import lookup, orchestrator, planner, policy, ranking, tools\n", (
			"from visionClaw.claw import host, lookup, orchestrator, planner, policy, ranking, tools\nlookup.ORIGINS.update({lookup.NVDA: 'NVDA', lookup.SYSTEM: 'Windows'})\n"
			"host.note = lambda path: open(path, encoding='utf-8').read()\nlookup.NOTES.update({name: (lookup.SYSTEM, 'Windows') for name in ('windows-keyboard', 'windows-accessibility', 'app-explorer')})\n"),
		"The search itself is tried, with the notes of Windows. Those of Linux, which say \"From Linda\" and \"From Sona\", are in test_abilities.py, Notes."),
	"test_learn.py": (
		"from visionClaw.claw import learn, lookup, orchestrator, planner, policy, tools\n", "from visionClaw.claw import learn, lookup, orchestrator, planner, policy, tools\nlookup.ORIGINS[lookup.SYSTEM] = 'Windows'\n",
		"There an answer from the system's notes begins with \"From Sona\" or \"From the system\"."),
	"test_portable_window.py": (
		"# Into a portable NVDA: none there, and NVDA's own window is offered; an installed NVDA is refused.\n",
		"from visionClaw.claw import host  # noqa: E402\nhost.LINUX = False\n",
		"Linda has no portable copy of its own. The folder to carry around that VisionClaw makes there is in test_carried.py and test_visionclaw_portable.py."),
	"test_chatfront.py": (
		"from visionClaw import frontreader  # noqa: E402\n", "from visionClaw import frontreader  # noqa: E402\nfrontreader.host = types.SimpleNamespace(LINUX=False)\n",
		"A Writer document is read there through LibreOffice itself: test_writer.py and test_visionclaw_writer.py."),
	"test_chatsound.py": (
		'open(os.path.join(ffmpegDir, "ffmpeg.exe"), "wb").close()', 'open(os.path.join(ffmpegDir, "ffmpeg"), "wb").close()',
		'ran[-1][0].endswith("ffmpeg.exe")', 'ran[-1][0].endswith("ffmpeg")', "FFmpeg's program is called that there."),
	"test_codeplan.py": (
		"from visionClaw.claw.tools import ToolError\n", "from visionClaw.claw.tools import ToolError\ncodeplan.APP_NAMES.update({'notepad': 'notepad', 'file explorer': 'explorer', 'word': 'winword', 'microsoft word': 'winword', 'ms word': 'winword', 'excel': 'excel'})\n", _NAMES),
	"test_profiles.py": (
		"from visionClaw.claw import planner, profiles, router\n",
		"from visionClaw.claw import planner, profiles, router\nprofiles.ALIASES.update({'word': 'winword', 'microsoft word': 'winword', 'notepad': 'notepad', 'file explorer': 'explorer', 'excel': 'excel'})\n", _NAMES),
	"test_scope.py": (
		"check(len(rows) == len(scope.APPS) >= 40,", "check(len(rows) == len(scope.APPS) - len(set(appnames.KINDS) - {line.split('|')[1].strip().lower() for line in rows}) >= 40,",
		"import harness  # noqa: F401\n", "import harness  # noqa: F401\nfrom visionClaw.onlinux import appnames\n", _NAMES),
	"test_bestfit.py": (
		"from visionClaw.claw import bestfit, catalog, janas\n",
		"from visionClaw.claw import bestfit, catalog, janas\nimport types\nbestfit.host = types.SimpleNamespace(LINUX=False)\n", _ON_WINDOWS),
	"test_bestfit_window.py": (
		"from visionClaw.claw import catalog  # noqa: E402\n",
		"from visionClaw.claw import bestfit, catalog  # noqa: E402\nbestfit.host = types.SimpleNamespace(LINUX=False)\n", _ON_WINDOWS),
}


def lines(name):
	"""The file that is run: the test itself, or a copy beside it with those lines as they are on Linux."""
	path = os.path.join(TESTS, name)
	if name not in DIFFERENT:
		return path
	*changes, why = DIFFERENT[name]
	with open(path, encoding="utf-8") as f:
		text = f.read()
	for said, here in zip(changes[::2], changes[1::2]):
		if text.count(said) != 1:
			raise ValueError(f"{name} does not say once: {said}")
		text = text.replace(said, here)
	changed = os.path.join(TESTS, f"linux_{name}")
	with open(changed, "w", encoding="utf-8", newline="\n") as f:
		f.write(text)
	print(f"{name}: {len(changes) // 2} of its lines as on Linux: {why}", flush=True)
	return changed


def one(name):
	folder, started, path = tempfile.mkdtemp(prefix=owntemp.PREFIX), time.monotonic(), lines(name)
	try:
		done = subprocess.run([sys.executable, path], cwd=TESTS, capture_output=True, text=True, errors="replace",
			env=dict(owntemp.environment(folder), PYTHONDONTWRITEBYTECODE="1"), timeout=SECONDS)  # Linda is started with -B too
		return done.returncode == 0 and done.stdout.strip().endswith("OK"), done.stdout, done.stderr, time.monotonic() - started
	except subprocess.TimeoutExpired as e:
		return False, str(e.stdout or ""), f"It ran longer than {SECONDS} s.", SECONDS
	finally:
		owntemp.removeTree(folder)
		if name in DIFFERENT:
			os.remove(path)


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
