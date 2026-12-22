# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the models in Janas's own format (.jns) that VisionClaw offers for the Janas-LLM engine, as data.
# Written by tools/read_janas_builds.py from Hugging Face's API; never edited by hand.

READ = "2026-12-21"
REPO, REVISION = "prabanta-dev/Qwen4-35B-A3B-LookAtMyQuant-JNS", "6672024d878dfddc272d66352fec015af3209e6e"
# {the build as the user hears it: (file name, size in bytes, SHA-256)}
BUILDS = {
	"14.7 GB": ("qwen4-35b-a3b-lamq-14.7.jns", 21740654592, "1bc63923a14e4c12e236c8627009b9855aa07bc96538882e1d08bb8d35fa901b"),
	"19.1 GB": ("qwen4-35b-a3b-lamq-19.1.jns", 26179817472, "0c3a6711529b34478751dab409e8cf41ebb913fe7dbd2082bfd60aaa547ab09a"),
}
# Qwen's own prediction block, which goes with every build and lies beside it.
BLOCK = ("qwen4-35b-a3b-lamq-mtp-q8.jns", 926146560, "03a192fc68b4f222f50a3fe57b1835b94953f7fe51978946a4d3dcb16b55bf11")
