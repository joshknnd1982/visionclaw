# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The part "tested" of tests/test_goose_tools.py on its own: every program and every change tested before the user gets it, from the words to the answer (programtests.py). The programs are real and small and run
in copies, with the Python of this computer; the model and Goose are scripted. Nothing is downloaded and no window comes up where the user works."""
import os
import runpy

os.environ["VC_PART"] = "tested"
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_goose_tools.py"), run_name="__main__")
