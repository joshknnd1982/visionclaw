# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The part "hints" of tests/test_goose_tools.py on its own: the file .goosehints of a project and the notes beside it, from the user's words to what Goose reads.
Nothing is downloaded, no real Goose runs, and no window comes up where the user works."""
import os
import runpy

os.environ["VC_PART"] = "hints"
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_goose_tools.py"), run_name="__main__")
