# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The part "place" of tests/test_goose_tools.py on its own: a model that writes a program into a folder it made up, what it is told of a refusal, and what the user
hears where no program came of it. Nothing is downloaded, no real Goose runs, and no window comes up where the user works."""
import os
import runpy

os.environ["VC_PART"] = "place"
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_goose_tools.py"), run_name="__main__")
