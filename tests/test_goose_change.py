# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The part "change" of tests/test_goose_tools.py on its own: a change of a program that is there is made, also where the model looks for a file that is not there; and what the
user hears where it is never made. Nothing is downloaded, no real Goose runs, and no window comes up where the user works."""
import os
import runpy

os.environ["VC_PART"] = "change"
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_goose_tools.py"), run_name="__main__")
