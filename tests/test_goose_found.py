# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The part "found" of tests/test_goose_tools.py on its own: a program, command or project found however the user calls it, a program in a file with a wrong name, and one that was never built.
Nothing is downloaded, no real Goose runs, and no window comes up where the user works."""
import os
import runpy

os.environ["VC_PART"] = "found"
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_goose_tools.py"), run_name="__main__")
