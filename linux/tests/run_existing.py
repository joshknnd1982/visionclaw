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
WINDOWS_ONLY = {
}


def one(name):
	folder, started = tempfile.mkdtemp(prefix=owntemp.PREFIX), time.monotonic()
	try:
		done = subprocess.run([sys.executable, os.path.join(TESTS, name)], cwd=TESTS, capture_output=True, text=True, errors="replace",
			env=owntemp.environment(folder), timeout=SECONDS)
		return done.returncode == 0 and done.stdout.strip().endswith("OK"), done.stdout, done.stderr, time.monotonic() - started
	except subprocess.TimeoutExpired as e:
		return False, str(e.stdout or ""), f"It ran longer than {SECONDS} s.", SECONDS
	finally:
		owntemp.removeTree(folder)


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
