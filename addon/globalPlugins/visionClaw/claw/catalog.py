# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the models VisionClaw can use, which of them are on this computer, and downloading them.
# Every download is pinned to one revision and checked against its SHA-256. No NVDA dependencies.
#
# Which models are offered: the ones built in below, and those of a list the user can have fetched from
# VisionClaw's own page on GitHub (LIST_URL), so that newer Qwen models can be offered without a new version
# of the add-on. The list is only fetched when the user asks for it and says yes. Every model in it is checked
# as strictly as the built-in ones are written: only Qwen models, only from Hugging Face, only from known
# publishers, pinned to one revision, with the size and SHA-256 of every file, which the download verifies.
#
# Every built-in model is offered in two quants, and the user chooses (the owner, 2026-11-18: "user has final
# say"): Q4_K_M, smaller and faster, and Q6_K, larger and closer to the model as it was trained. Each quant is an
# entry of its own, so that an older VisionClaw can read the published list; the two entries of a model share
# its folder, and with it the vision projector file, which is downloaded once.
# Every model VisionClaw offers from Unsloth is also offered in Unsloth's dynamic quants, UD-Q2_K_XL to UD-Q8_K_XL (the
# owner, 2026-12-15: "I want users to be able to take advantage of this"; docs/PLAN-unsloth.md), from the data
# tools/read_unsloth_quants.py writes into claw/unsloth.py. Which quant is suggested follows where the model runs on this
# computer and how much memory there is (fitcheck.suggestQuant).
# Abliterations other publishers made into Unsloth's dynamic quants are offered too (the owner, 2026-12-15: "You must also
# offer these abliterated ud-quant dynamic models, visionclaw should also look for abliterated ud-quant dynamic quant gemma
# models and offer those too"): read by the same tool into claw/unsloth.py (ABLITERATED), from DYNAMIC_ABLITERATED_PUBLISHERS
# only, and looked for by "Look for newer models" on those publishers' own lists (docs/PLAN-unsloth.md, section 6).

import json
import os
import re
import time

from .. import net
from . import gguf, janasbuilds, safewrite, unsloth

VISION, CODER = "vision", "coder"
_HF = "https://huggingface.co/{repo}/resolve/{rev}/{name}"


def _file(repo, rev, name, size, sha256, kind="model", folder="", onDemand=False):
	"""A file of a model: stored on the disk under its own name, read from its folder of the repository, if it has one.
	onDemand: a part that holds only a table the engine reads from the disk as it needs it, never kept in memory."""
	path = f"{folder}/{name}" if folder else name
	found = {"kind": kind, "name": name, "size": size, "sha256": sha256, "url": _HF.format(repo=repo, rev=rev, name=path)}
	if onDemand:
		found["onDemand"] = True
	return found


def _inMemory(files, kind=None):
	"""The bytes of these files that stay in memory while the model runs: a part read from the disk as it is needed
	(onDemand) is left out."""
	return sum(f["size"] for f in files if not f.get("onDemand") and (kind is None or f["kind"] == kind))


_Q35_08B = ("unsloth/Qwen3.5-0.8B-GGUF", "6ab461498e2023f6e3c1baea90a8f0fe38ab64d0")
_Q35_2B = ("unsloth/Qwen3.5-2B-GGUF", "f6d5376be1edb4d416d56da11e5397a961aca8ae")
_Q35_4B = ("unsloth/Qwen3.5-4B-GGUF", "e87f176479d0855a907a41277aca2f8ee7a09523")
_Q35_9B = ("unsloth/Qwen3.5-9B-GGUF", "3885219b6810b007914f3a7950a8d1b469d598a5")
_C05 = ("Qwen/Qwen2.5-Coder-0.5B-Instruct-GGUF", "ebb2015119c907b064c512bf053e945850b5875f")
_C15 = ("Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF", "f86cb2c1fa58255f8052cc32aeede1b7482d4361")
_C7 = ("Qwen/Qwen2.5-Coder-7B-Instruct-GGUF", "13fb94bfda8c8cf22497dc57b78f391a9acb426a")
# Qwen3 14B, the model for hard cases (the owner, 2026-11-19: "capped at 9b parameter models, with edge cases using a
# 14b parameter model"). Read from Hugging Face's API on 2026-11-19: no Qwen model of 10 to 16 billion parameters sees
# pictures (Qwen3.5, 3.6 and 3.8 go from 9B to 27B; Qwen3-VL from 8B to 32B), so the model for hard cases reads and
# writes text only: what NVDA and Windows report about a control, and add-ons. Qwen's own conversion, one file per quant.
_Q3_14B = ("Qwen/Qwen3-14B-GGUF", "530227a7d994db8eca5ab5ced2fb692b614357fd")

# Added on 2026-11-21 (the owner: "add more models for the user to choose from at q4_k_m and q6_k quant choices; both
# standard and abliterated or uncensored if they exist. Add some modern qwen mixture of expert mmoe models 3.5 and 3.6
# series"). Every revision, size and SHA-256 was read from Hugging Face's API (/api/models/<repo>?blobs=true) that day,
# and every licence there is Apache 2.0. The comment after each repository is its architecture and its parameters in
# all, as Hugging Face reads them from the file; the bundled engine (build 11435) knows every one of these
# architectures (read from its llama.dll the same day).
# Mixture of experts: Qwen3.5 35B A3B, Qwen3.6 35B A3B, Qwen3-VL 30B A3B Instruct and Qwen3-Coder 30B A3B Instruct, from
# Unsloth's conversions. Unsloth publishes Qwen3.6 35B A3B only in its dynamic quants, UD-Q4_K_M and UD-Q6_K: Q4_K_M and
# Q6_K with some layers kept larger. The Qwen team's own Qwen3-VL conversion has no Q6_K, so Unsloth's is used.
# Abliterated: huihui-ai's abliterations, in which the model's habit of refusing was taken out, converted by mradermacher;
# one for every built-in model where both quants exist. Qwen3 14B is huihui-ai's second version (v2).
# Each: ((repository, revision), Q4_K_M file, Q6_K file, vision projector file or None), a file as (name, size, SHA-256).
_ADDED = {
	"qwen3.5-35b-a3b": (("unsloth/Qwen3.5-35B-A3B-GGUF", "bc014a17be43adabd7066b7a86075ff935c6a4e2"),  # qwen35moe, 34660610688 parameters
		("Qwen3.5-35B-A3B-Q4_K_M.gguf", 22016023168, "3b46d1066bc91cc2d613e3bc22ce691dd77e6f0d33c9060690d24ce6de494375"),
		("Qwen3.5-35B-A3B-Q6_K.gguf", 28852861568, "56ddab06cc049b66fee8cff294c0b0e5e848f3381ed0da1a3a16a7bd80e8280a"),
		("mmproj-F16.gguf", 899283648, "a516ab92e8240da4734d68352bdfba84c16e830ee40010b8fac80d69c77272ff")),
	"qwen3.6-35b-a3b": (("unsloth/Qwen3.6-35B-A3B-GGUF", "a483e9e6cbd595906af30beda3187c2663a1118c"),  # qwen35moe, 34660610688 parameters
		("Qwen3.6-35B-A3B-UD-Q4_K_M.gguf", 22134528992, "ac0e2c1189e055faa36eff361580e79c5bd6f8e76bffb4ce547f167d53e31a61"),
		("Qwen3.6-35B-A3B-UD-Q6_K.gguf", 29308320736, "4fe53b148b46f9b88830e2a3055c5b15c3a4d1e3ddc9a1384a108d8b9d59f043"),
		("mmproj-F16.gguf", 899283680, "8971ee4f331ff0a4c609374f32984b3d4e6dc086c0aa35f1d637fad1829e887f")),
	"qwen3-vl-30b-a3b": (("unsloth/Qwen3-VL-30B-A3B-Instruct-GGUF", "0af19e7479857aa7f3246466a4ad16c7e7299639"),  # qwen3vlmoe, 30532122624 parameters
		("Qwen3-VL-30B-A3B-Instruct-Q4_K_M.gguf", 18556688096, "7ea0a652b4bda1c1911a93a79a7cd98b92011dfea078e87328285294b2b4ab44"),
		("Qwen3-VL-30B-A3B-Instruct-Q6_K.gguf", 25092533984, "b451503c305bf6af2dd891edde8d33acc02dc82ae664a783ecc2642c1bcbe11c"),
		("mmproj-F16.gguf", 1083500224, "9f248089357599a08a23af40cb5ce0030de14a2e119b7ef57f66cb339bd20819")),
	"qwen3-coder-30b-a3b": (("unsloth/Qwen3-Coder-30B-A3B-Instruct-GGUF", "b17cb02dd882d5b6ab62fc777ad2995f19668350"),  # qwen3moe, 30532122624 parameters
		("Qwen3-Coder-30B-A3B-Instruct-Q4_K_M.gguf", 18556689568, "fadc3e5f8d42bf7e894a785b05082e47daee4df26680389817e2093056f088ad"),
		("Qwen3-Coder-30B-A3B-Instruct-Q6_K.gguf", 25092535456, "100b5121d09553fb1af3b873b21fb3ec3da5c306fc5cb09bd338c48e21b10875"),
		None),
	"qwen3.5-0.8b-abliterated": (("mradermacher/Huihui-Qwen3.5-0.8B-abliterated-GGUF", "a8afb4737641a05ee0d02b0cef43ac3b6404db28"),  # qwen35, 752393024 parameters
		("Huihui-Qwen3.5-0.8B-abliterated.Q4_K_M.gguf", 527503840, "411e0f945a5d57c63f33bcb5bfa4d5c2711d1ce28cb7635201ac0c311a7dfdf0"),
		("Huihui-Qwen3.5-0.8B-abliterated.Q6_K.gguf", 629744608, "631e126473dcd1452145cb4c203f873b3c3b3eb02e10f198fc1e2471ff225693"),
		("Huihui-Qwen3.5-0.8B-abliterated.mmproj-f16.gguf", 204987168, "97f83d38af8508f8ea48b6fe10f120773b5a8760616a5c43f0f2d049ed4b3c90")),
	"qwen3.5-2b-abliterated": (("mradermacher/Huihui-Qwen3.5-2B-abliterated-GGUF", "7f5aee7d2dc4df18bd67eab85ea81e0bc2e98a2c"),  # qwen35, 1881825088 parameters
		("Huihui-Qwen3.5-2B-abliterated.Q4_K_M.gguf", 1270809024, "aa25eea787afe56a097268f7ed3460cb623e1901d2e89cd2b654cabb42f80636"),
		("Huihui-Qwen3.5-2B-abliterated.Q6_K.gguf", 1556391360, "7774b240ec1e14990baa58ca844019778d130953b6db8c905b6b230961e3d96c"),
		("Huihui-Qwen3.5-2B-abliterated.mmproj-f16.gguf", 668227200, "ca72dabcfb10c4954d533dd73e1365f790df0b9fe4941d9030b6a0d2c46abb7c")),
	"qwen3.5-4b-abliterated": (("mradermacher/Huihui-Qwen3.5-4B-abliterated-GGUF", "9d3aebb998fcf084086a3d1c60c31035fcfbf8e1"),  # qwen35, 4205751296 parameters
		("Huihui-Qwen3.5-4B-abliterated.Q4_K_M.gguf", 2707514688, "423f10b6ec2d99c3378143d7cd3b80eb4887b3ed92103103ac59173b404f4f7c"),
		("Huihui-Qwen3.5-4B-abliterated.Q6_K.gguf", 3464056128, "8deb9dcea61455b5c2ca5523e08c41c5c5d884c6180e4536dd85f6b51c37c7c6"),
		("Huihui-Qwen3.5-4B-abliterated.mmproj-f16.gguf", 672423552, "f14643c11f1e8244c59bca670e2a4c843be4234aa6bb88d0647dae7297798686")),
	"qwen3.5-9b-abliterated": (("mradermacher/Huihui-Qwen3.5-9B-abliterated-GGUF", "419ca34f424adbd9276c09e0271cb6b718e8da1d"),  # qwen35, 8953803264 parameters
		("Huihui-Qwen3.5-9B-abliterated.Q4_K_M.gguf", 5627045248, "ea1858ef4dc4b648b8dbb44612962a0333e945060dd0545ac0f28d7c4416e4b3"),
		("Huihui-Qwen3.5-9B-abliterated.Q6_K.gguf", 7359260032, "c57ef5dc56ead87f054e808c14e4edbd4be60b3a32717cc38ea54e90dc296d2c"),
		("Huihui-Qwen3.5-9B-abliterated.mmproj-f16.gguf", 918166016, "56f07ff42fc9ab24fc06a93dce5a48fb2dbe08bff1a1c6e519d50af450820148")),
	"qwen3.5-35b-a3b-abliterated": (("mradermacher/Huihui-Qwen3.5-35B-A3B-abliterated-GGUF", "c7e3d847d132643fbde5fab97a08a48c578043ec"),  # qwen35moe, 34660610688 parameters
		("Huihui-Qwen3.5-35B-A3B-abliterated.Q4_K_M.gguf", 21169118016, "f3321b73521fbab3b95c2b05d8ea940042933527d8056f7d1f6c3bf569011cea"),
		("Huihui-Qwen3.5-35B-A3B-abliterated.Q6_K.gguf", 28514153280, "53183100bbeac453ae52bd81b126953ced67b217406e1cdabf620c54da883cbe"),
		("Huihui-Qwen3.5-35B-A3B-abliterated.mmproj-f16.gguf", 899283616, "5d16c59baba77510779993dba610cc771280dfd7301f1d348ecdf50cb6171326")),
	"qwen3.6-35b-a3b-abliterated": (("mradermacher/Huihui-Qwen3.6-35B-A3B-abliterated-GGUF", "0693fc2b47f66380f4b568b01e05195d22edd3a2"),  # qwen35moe, 34660610688 parameters
		("Huihui-Qwen3.6-35B-A3B-abliterated.Q4_K_M.gguf", 21166758784, "fbaa4eb3e2365abffd495c5efa7df88c2b2a5088ba32cd2895973d130991e92b"),
		("Huihui-Qwen3.6-35B-A3B-abliterated.Q6_K.gguf", 28514153344, "420f7a99363f9ac98b532aef0897096b0a68704180a6b8b680ee121bb76720ee"),
		("Huihui-Qwen3.6-35B-A3B-abliterated.mmproj-f16.gguf", 899283616, "284a01871fea0abae77672967576d53717cf7fa465ba3eb9d6deb98521f943a6")),
	"qwen3-vl-30b-a3b-abliterated": (("mradermacher/Huihui-Qwen3-VL-30B-A3B-Instruct-abliterated-GGUF", "142f6bfe954151b2142e8dd7609dc11dcf63ec22"),  # qwen3vlmoe, 30532122624 parameters
		("Huihui-Qwen3-VL-30B-A3B-Instruct-abliterated.Q4_K_M.gguf", 18556688128, "157808caa031a7bb70451730afb8229c2c51bbfe573fa1e6f5cf64eccfca9f74"),
		("Huihui-Qwen3-VL-30B-A3B-Instruct-abliterated.Q6_K.gguf", 25092534016, "80a66cef6bfde542c24f32405249a5d9213a1bb3611e2b77a182b5ae5575e99f"),
		("Huihui-Qwen3-VL-30B-A3B-Instruct-abliterated.mmproj-f16.gguf", 1083500032, "4bfd655851a5609b29201154e0bd4fe5f9274073766b8ab35b3a8acba0dd77a7")),
	"qwen3-coder-30b-a3b-abliterated": (("mradermacher/Huihui-Qwen3-Coder-30B-A3B-Instruct-abliterated-GGUF", "d7da518983e85529d7e7de7c9ef3901bcf9d8f51"),  # qwen3moe, 30532122624 parameters
		("Huihui-Qwen3-Coder-30B-A3B-Instruct-abliterated.Q4_K_M.gguf", 18556689600, "78e46edeaa74d5557bcbb8a5da2d134fb448c4a5dcbee5ce12022484bde0705d"),
		("Huihui-Qwen3-Coder-30B-A3B-Instruct-abliterated.Q6_K.gguf", 25092535488, "e003c747b938efe3239ccd1a49913f633313ea4a6c4498f83d6a3b35175ab4d8"),
		None),
	"qwen2.5-coder-0.5b-abliterated": (("mradermacher/Qwen2.5-Coder-0.5B-Instruct-abliterated-GGUF", "ba00c047b5580dc71ff76af2321f753f0c882e15"),  # qwen2, 494032768 parameters
		("Qwen2.5-Coder-0.5B-Instruct-abliterated.Q4_K_M.gguf", 397808608, "382f58d920bdb6c59ca25c581be4138f47b5e6d906a5d41f58ce85253a455e73"),
		("Qwen2.5-Coder-0.5B-Instruct-abliterated.Q6_K.gguf", 505737184, "59acebf7e6ddda16613ab206534e4ec0d8044fc3d5a921bf45c0b36292037912"),
		None),
	"qwen2.5-coder-1.5b-abliterated": (("mradermacher/Qwen2.5-Coder-1.5B-Instruct-abliterated-GGUF", "502d1522271c6c09b28543ea9226a0c28637927c"),  # qwen2, 1777088000 parameters
		("Qwen2.5-Coder-1.5B-Instruct-abliterated.Q4_K_M.gguf", 1117321856, "bd511369c915b7732992dc24e416af0d52cf6735639c0c996557635cad3e7a73"),
		("Qwen2.5-Coder-1.5B-Instruct-abliterated.Q6_K.gguf", 1464179840, "edaec50fc0562f795c0a408f1604f9dc856d05978edd97c6afd58ac539b13ada"),
		None),
	"qwen2.5-coder-7b-abliterated": (("mradermacher/Qwen2.5-Coder-7B-Instruct-abliterated-GGUF", "f9a10af6d18b4c26072b8e3ca8e64dd76139f6f7"),  # qwen2, 7615616512 parameters
		("Qwen2.5-Coder-7B-Instruct-abliterated.Q4_K_M.gguf", 4683074560, "faa3bca10192d6186d8f0aed88232f28d1db3c0508444df8c79688de7e858458"),
		("Qwen2.5-Coder-7B-Instruct-abliterated.Q6_K.gguf", 6254199808, "da8df8b79c7832531e1625599ffe3c50b7cfc28d8006a3d44762b3c0610fcf01"),
		None),
	"qwen3-14b-abliterated": (("mradermacher/Huihui-Qwen3-14B-abliterated-v2-GGUF", "daac977bbc287a398b4e46e190149142bb46c184"),  # qwen3, 14768307200 parameters
		("Huihui-Qwen3-14B-abliterated-v2.Q4_K_M.gguf", 9001749792, "66effa781874858e2d2efefa8d6d1d5b7c16f808fe018fe67c57f9014c18668f"),
		("Huihui-Qwen3-14B-abliterated-v2.Q6_K.gguf", 12121934112, "689193a7b56d598eb3929d5a9324bb0deef708c60b3f0f254a077172b5f69473"),
		None),
}

# Gemma 4 by Google, added on 2026-12-04. Asked whether Gemma models may be in the catalog, the owner chose "Small ones and
# the MoE": Gemma 4 E2B, E4B and the 26B mixture of experts, in both quants, from Unsloth, never suggested until measured;
# the 12B and 31B dense models left out that day (added on 2026-12-12 at his word, below). Read that day from Hugging Face's API (/api/models/<repo>?blobs=true): every
# revision, size and SHA-256; the licence Apache 2.0 on Google's own pages (google/gemma-4-E2B-it) and on every repository
# here, and in each file's own head (general.license), which also names the architecture gemma4; both the engine that
# comes with VisionClaw (build 11435) and the one downloaded on the owner's computer (b12686) name gemma4 in their
# llama.dll. Its chat template switches thinking with enable_thinking, off unless asked, as Qwen's does. E2B and E4B are
# 4.6 and 7.5 billion parameters in all, of which about 2 and 4 billion work for each word (Google's "effective"
# parameters); the 26B A4B is a mixture of experts, 128 experts of which 8 work at a time. Unsloth publishes the 26B A4B
# only in its dynamic quants, UD-Q4_K_M and UD-Q6_K: Q4_K_M and Q6_K with some layers kept larger. Every projector here
# also has a part for sound, which VisionClaw does not use. The abliterated twins are huihui-ai's, converted by
# mradermacher (for E2B its second version, v2), Apache 2.0 like the rest, as the catalog's rule on twins asks.
_ADDED.update({
	"gemma-4-e2b": (("unsloth/gemma-4-E2B-it-GGUF", "0314792d7f1f7e229411f620751375812bb9faf2"),  # gemma4, 4.6B parameters
		("gemma-4-E2B-it-Q4_K_M.gguf", 3106738272, "740185b21d22ceb83a11c3aa62ad5842ef32c70f6096d756bbee85a1e4ec34b8"),
		("gemma-4-E2B-it-Q6_K.gguf", 4501721184, "f7b8980ecc1c115898fd8d9a3d421d90becbac984194a44b478669c26815843d"),
		("mmproj-F16.gguf", 985654080, "140be8d7849741f88c50757d529b84373ee8e27052cc2236855b537f4a8215fa")),
	"gemma-4-e4b": (("unsloth/gemma-4-E4B-it-GGUF", "bfc15c382204943c3a8fff0c750b94ae2364d7a3"),  # gemma4, 7.5B parameters
		("gemma-4-E4B-it-Q4_K_M.gguf", 4977171584, "85a896a047553e842f25297ee5b031d64ff30147d9c4af17b1e4b394cd1fab87"),
		("gemma-4-E4B-it-Q6_K.gguf", 7074929792, "fd83f3ef44d22e00ff0f638753dde9a66a83e8ccf79c11024f47d383c489531b"),
		("mmproj-F16.gguf", 990372672, "ddf46c21d7078e95338cfc22306b19b276a29a5ad089023449dd54d4b6170a51")),
	"gemma-4-26b-a4b": (("unsloth/gemma-4-26B-A4B-it-GGUF", "c099eb48e663fd284577b04978a94ffccb261841"),  # gemma4, 26B-A4B
		("gemma-4-26B-A4B-it-UD-Q4_K_M.gguf", 16947541728, "f2c28b3dc4776931ac6f879e11f203dec637ea0f14267a86ec8f6165f63f293f"),
		("gemma-4-26B-A4B-it-UD-Q6_K.gguf", 23172478688, "76bf3eee49cca5b076b34a4b575ecd505dabc470512b46f1207b4f9da08385f0"),
		("mmproj-F16.gguf", 1193058784, "418a6d8723067cd712235facbbc5cba6c8fbbd413fc1292d2aace5a027d5a42f")),
	"gemma-4-e2b-abliterated": (("mradermacher/Huihui-gemma-4-E2B-it-abliterated-v2-GGUF", "7ca5971a886557c8393d77a649403c5ece3c2b10"),
		("Huihui-gemma-4-E2B-it-abliterated-v2.Q4_K_M.gguf", 3427874400, "558d20ce7b8bff777c28bb0b15a547d19d1917378de127fdd853e461c5502c74"),
		("Huihui-gemma-4-E2B-it-abliterated-v2.Q6_K.gguf", 3845340768, "d58c9604501caf56d272f5abc848b18d05970b3ccad3b019eb32df072f1871c0"),
		("Huihui-gemma-4-E2B-it-abliterated-v2.mmproj-f16.gguf", 985654176, "d392de84bc5502f3d1dfd8b4a611cd12750b200ec06868d7e82c37b81d2078c5")),
	"gemma-4-e4b-abliterated": (("mradermacher/Huihui-gemma-4-E4B-it-abliterated-GGUF", "580a4a13e9633a0f123befcfab222cfcd9a36b77"),
		("Huihui-gemma-4-E4B-it-abliterated.Q4_K_M.gguf", 5335286272, "d793116ec11cacac0228e7c907a40e9765969d76dd45708f0f638df008718f87"),
		("Huihui-gemma-4-E4B-it-abliterated.Q6_K.gguf", 6217257472, "12705d3bdb5130df172b1e47c327fcefba32f9e4314efd48084ae5ce5b9244a1"),
		("Huihui-gemma-4-E4B-it-abliterated.mmproj-f16.gguf", 990372672, "4bb860a6935408ae23494e2dd39cf43e3169b795af2e33988b6177957c36c7ee")),
	"gemma-4-26b-a4b-abliterated": (("mradermacher/Huihui-gemma-4-26B-A4B-it-abliterated-GGUF", "ae1e276a2bb2c319c50eecd1efd03dc42315f6e1"),
		("Huihui-gemma-4-26B-A4B-it-abliterated.Q4_K_M.gguf", 16796011680, "eb75eb4b4bdf22168eb7b05fda8be80071e0bcc9f0e7f9e25768857442a9053f"),
		("Huihui-gemma-4-26B-A4B-it-abliterated.Q6_K.gguf", 22638395040, "c685e591246810010ccf44c0bb4c68a7f586252490c35a58ac2440a01d617f61"),
		("Huihui-gemma-4-26B-A4B-it-abliterated.mmproj-f16.gguf", 1193058848, "8ef0d43ca26d7a553b579e28c827e6c86bde96cf0b7b95bc0441c1edde95057f")),
})
# Gemma 4 12B and 31B, the two dense sizes between E4B and the 26B A4B and above it, added on 2026-12-12 at the owner's
# word: "search the internet for gemma 4 models that are not in the list, and adds them so the user can download and use
# them in visionclaw. I think we may be missing some 12b models and other sizes between the 4b and 26b and 31b models",
# and "also include instruction tuned gemma 4 models". That is his yes to offer Gemma 4's dense models above the 9B of the
# everyday Qwen models; they are never suggested, and a model too heavy for the computer is asked about (fitcheck). Read
# that day from Hugging Face's API: Google's own list (author=google, search=gemma-4) names five sizes, E2B, E4B, 12B
# (published 2026-05-23, "Gemma 4 12B Unified"), 26B A4B and 31B, each with a base model and an instruction-tuned one (-it);
# only the -it models are offered, because a base model does not follow requests. Unsloth's conversions of
# google/gemma-4-12B-it and google/gemma-4-31B-it (/api/models/<repo>?blobs=true: revision, size and SHA-256 of every file,
# Apache 2.0, architecture gemma4, 11,907,350,576 and 30,697,345,596 parameters), and huihui-ai's abliterations converted
# by mradermacher (for the 31B its second version, v2). The head of every projector was read that day with a range request
# (claw/gguf.py): the 12B's (projector types gemma4uv and gemma4ua, encoder-free) has a part for pictures and one for sound,
# the 31B's (gemma4v) a part for pictures only, as Google's model card says. The engine that comes with VisionClaw
# (b13030) and the owner's downloaded one (b13019) name gemma4, gemma4uv and gemma4ua in their llama.dll and mtmd.dll.
# Left out that day: Google's and Unsloth's QAT conversions (quantization-aware trained, Q4_0 only, no Q6_K, so no choice
# of quant), the NVFP4, MLX and bnb-4bit files (not GGUF for llama.cpp), the -assistant drafting models, and the
# fine-tunes and other uncensored versions of others (another source needs the owner's yes).
_ADDED.update({
	"gemma-4-12b": (("unsloth/gemma-4-12b-it-GGUF", "fc034cfff751157913579611efad8462ac1be606"),  # gemma4, 11.9B parameters
		("gemma-4-12b-it-Q4_K_M.gguf", 7121861440, "0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42"),
		("gemma-4-12b-it-Q6_K.gguf", 9786022720, "6f394336500bb5409bd68c31aa9d75097b5e6104f6cf30c82a09a7b64df41faf"),
		("mmproj-F16.gguf", 175115840, "91f086971e56d7a7d8d39e271873fccdb49541bd259d6e02c401a4f1cb7a219e")),
	"gemma-4-31b": (("unsloth/gemma-4-31B-it-GGUF", "c1ac76e99d5513b141e8adde7288b85c3f9c32ec"),  # gemma4, 30.7B parameters
		("gemma-4-31B-it-Q4_K_M.gguf", 18323733440, "38bd64c852c4b460434cc7162fa9bdcf242faf86502581a754cb72956bb17f84"),
		("gemma-4-31B-it-Q6_K.gguf", 25201486784, "4660692bca96f1d9d19c550641088789c8c0c25bb07965a1e2798e3cb16885fb"),
		("mmproj-F16.gguf", 1198957024, "6edcca228213c28d3567a35d22f849eea52d8360875093851959adf5d2f270eb")),
	"gemma-4-12b-abliterated": (("mradermacher/Huihui-gemma-4-12B-it-abliterated-GGUF", "f28c4a14112582b38d1afb0710ffbb94904aaac8"),
		("Huihui-gemma-4-12B-it-abliterated.Q4_K_M.gguf", 7381382720, "46fce9e43ba9d625317e95513c6a47d126196a300536b54391c88e6d1ad9573a"),
		("Huihui-gemma-4-12B-it-abliterated.Q6_K.gguf", 9786021440, "c055863d22c08835c3064204a2567f091244555b790dc06b05d01f89f4607774"),
		("Huihui-gemma-4-12B-it-abliterated.mmproj-f16.gguf", 122031616, "ad9909a32d3aeada004787fb58bc57405fca2c025dc1ef0d25fce5634b0c61f8")),
	"gemma-4-31b-abliterated": (("mradermacher/Huihui-gemma-4-31B-it-abliterated-v2-GGUF", "84c1e2370d29d328e98bbe562e2f288f2e4b2d1a"),
		("Huihui-gemma-4-31B-it-abliterated-v2.Q4_K_M.gguf", 18687058336, "38e9124a84b6cac1c2b36d3114b086ac448a9c7d85c167d6951580a1ba8f4130"),
		("Huihui-gemma-4-31B-it-abliterated-v2.Q6_K.gguf", 25201480096, "efaa7df3ab571046303c28665bccc5d6ced83be7dc45c1b6f6d8c65baea12fc3"),
		("Huihui-gemma-4-31B-it-abliterated-v2.mmproj-f16.gguf", 1198957120, "b21362bc92671a16a3f56c37dd5d2e60f70f0017f76bc3a066e5c11ecf973893")),
})
# Qwen4 35B A3B, the first model of Qwen 4, added on 2026-12-06 (the owner: "I want visionclaw to offer qwen 3 models, qwen
# 4 models, future qwen 5, 6, 7, 8, 9, 10, etcetera models and so on."). Read that day from Hugging Face's API: the lists
# of the Qwen team and of Unsloth, newest first (search=Qwen), and /api/models/unsloth/Qwen4-35B-A3B-GGUF?blobs=true.
# The Qwen team published Qwen/Qwen4-35B-A3B on 2026-12-03 under Apache 2.0 (it sees pictures) and no GGUF of it;
# Unsloth's conversion names Qwen/Qwen4-35B-A3B as its base model, is under Apache 2.0, of the architecture qwen4exp,
# and keeps each quant in a folder of its own, split into two parts, in its dynamic quants only (UD-Q4_K_M, UD-Q6_K:
# Q4_K_M and Q6_K with some layers kept larger). Its file holds 56,376,690,560 parameters in all, more than its name
# says, as a Gemma E-model's does; that it works with about 3 billion at a time is its makers' word (A3B). It is the only
# Qwen 4 model: there is no small dense one yet. No abliterated twin: huihui-ai had published no abliteration of it and
# mradermacher no conversion of one that day (mradermacher's other uncensored versions are not huihui-ai's; another source
# needs the owner's yes). Not measured with VisionClaw, so never suggested (SUGGESTED_MOE). The engine that comes with
# VisionClaw since 1.23.3, llama.cpp b13030, names qwen4exp in its llama.dll (read the same day).
# The second part of each quant holds only the model's per-layer table (per_layer_token_embd, 128 by 160,003,584 values;
# Unsloth's engram/README.md in that repository, read on 2026-12-09; UD-IQ4_XS, UD-Q4_K_M and UD-Q4_K_XL share that part
# byte for byte). The engine reads its rows from the disk as it needs them and does not keep it in memory: --lazy-mode,
# whose default "auto" does so for every tensor over 4 GiB, read in the help of b13030 the same day; turned off on the
# owner's computer on 2026-12-06, the first answer took 53.9 s (docs/STATUS.md). So that part is onDemand, and the memory
# figures leave it out (docs/PLAN-qwen4.md).
_QWEN4_35B = ("unsloth/Qwen4-35B-A3B-GGUF", "85a51187d937d87d799be9a10fa30732ee31432c")  # qwen4exp, 56376690560 parameters
_QWEN4_35B_Q4 = [
	_file(*_QWEN4_35B, "Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf", 23664328800,
		"e726deb276e49404c7f4c9f9b095755f658504fc7a2debd81c23f50be45f7d76", folder="UD-Q4_K_M"),
	_file(*_QWEN4_35B, "Qwen4-35B-A3B-UD-Q4_K_M-00002-of-00002.gguf", 11520258240,
		"419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4", folder="UD-Q4_K_M", onDemand=True),
]
_QWEN4_35B_Q6 = [
	_file(*_QWEN4_35B, "Qwen4-35B-A3B-UD-Q6_K-00001-of-00002.gguf", 29186981984,
		"51a62faf719e54096d462a20aa7cb8061213bc5a875c6ba59697461ad3cf52f4", folder="UD-Q6_K"),
	_file(*_QWEN4_35B, "Qwen4-35B-A3B-UD-Q6_K-00002-of-00002.gguf", 21760487616,
		"537fac733dd303202d4d13e517fd27eb0726b4e6452a45ae6540fa5db067ba0e", folder="UD-Q6_K", onDemand=True),
]
_QWEN4_35B_PROJECTOR = _file(*_QWEN4_35B, "mmproj-F16.gguf", 899283200,
	"3805de49141d2695d7d399ec67766b9f9d9b5f7b00050c1f3e78b3793be77ac6", "mmproj")

# The families of models besides Qwen, each with the owner's yes: an entry of one says so (its family), is never suggested
# or picked by VisionClaw until it is measured and said yes to (suggestable, modelpick), is not in the published list (an
# older VisionClaw takes only Qwen models), and a fetched list can never add one (checkEntry).
GEMMA = "gemma"
OTHER_FAMILIES = (GEMMA,)


def _moeFile(key, at, kind="model"):
	"""One file of an added model: at 1 for its Q4_K_M file, 2 for its Q6_K file, 3 for its vision projector."""
	(repo, rev), *files = _ADDED[key]
	return _file(repo, rev, *files[at - 1], kind)

_Q35_2B_MODEL = _file(*_Q35_2B, "Qwen3.5-2B-Q4_K_M.gguf", 1280835840,
	"aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223")
_Q35_4B_MODEL = _file(*_Q35_4B, "Qwen3.5-4B-Q4_K_M.gguf", 2740937888,
	"00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4")
_Q35_9B_MODEL = _file(*_Q35_9B, "Qwen3.5-9B-Q4_K_M.gguf", 5680522464,
	"03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8")

# The quants a model is offered in. Q4_K_M is smaller and faster; Q6_K is larger, slower, and closer to the model
# as it was trained, which matters most for exact names in code. The user chooses either for any model.
Q4, Q6 = "Q4_K_M", "Q6_K"
# Unsloth's dynamic quants (claw/unsloth.py, docs/PLAN-unsloth.md): every layer kept at a precision of its own, chosen for
# each model. Read on Unsloth's own pages on 2026-12-15: "the recommended starting point for the small models is 8-bit and
# the larger models is Dynamic 4-bit", "We recommend using at least 2-bit dynamic quant UD-Q2_K_XL", and 1-bit "should not
# be used for agentic use-cases", which VisionClaw is; so the ladder starts at UD-Q2_K_XL.
DYNAMIC = unsloth.LADDER
# Every quant, smallest first: the order of the list of quants in the models window.
QUANTS = ("UD-Q2_K_XL", "UD-Q3_K_XL", Q4, "UD-Q4_K_XL", "UD-Q5_K_XL", Q6, "UD-Q6_K_XL", "UD-Q8_K_XL")
assert set(DYNAMIC) <= set(QUANTS), "a dynamic quant of claw/unsloth.py has no place in QUANTS"
# The quant an older setting without a quant means, and the one VisionClaw was measured with.
DEFAULT_QUANT = Q4
# The quant suggested first for a model, where measuring showed one other than DEFAULT_QUANT clearly better:
# {id of the model's Q4_K_M entry: quant}. Only a suggestion: every quant of every model is always offered.
SUGGESTED_QUANTS = {}

# The Q6_K files, read from Hugging Face's API at the same pinned revisions on 2026-11-18. The 4B and 9B files
# are shared by the vision entry and the entry used for coding, like their Q4_K_M files.
_Q6_FILES = {
	"qwen3.5-0.8b": _file(*_Q35_08B, "Qwen3.5-0.8B-Q6_K.gguf", 639029504,
		"8408c5c222111cec253682b49eece2a02ed641ded68490001ec4ee160e71098e"),
	"qwen3.5-2b": _file(*_Q35_2B, "Qwen3.5-2B-Q6_K.gguf", 1574961408,
		"fc90339420b4298887aafb307a4291c55440b730133bbffe6ba9630503dcb548"),
	"qwen3.5-4b": _file(*_Q35_4B, "Qwen3.5-4B-Q6_K.gguf", 3525956768,
		"fdedd781c9ce676ab66b018ca247ff78e8a33c98098a822c1e2d5075e7718f66"),
	"qwen3.5-9b": _file(*_Q35_9B, "Qwen3.5-9B-Q6_K.gguf", 7458301152,
		"91898433cf5ce0a8f45516a4cc3e9343b6e01d052d01f684309098c66a326c59"),
	"qwen2.5-coder-0.5b": _file(*_C05, "qwen2.5-coder-0.5b-instruct-q6_k.gguf", 650379136,
		"c2adc7ad8b1733efd153af0f6c0364fd8fffce020a4ddf64fb8846b800c4a4e6"),
	"qwen2.5-coder-1.5b": _file(*_C15, "qwen2.5-coder-1.5b-instruct-q6_k.gguf", 1464178752,
		"9b05dce8089197c866b9f76e1db45de8617cda98d9d06059958cb8ad32c56dfa"),
	"qwen2.5-coder-7b": _file(*_C7, "qwen2.5-coder-7b-instruct-q6_k.gguf", 6254198784,
		"46291ddea1bfb608fe63d9a1907eea6918bda87a7626593edc4bf97c5fd73f9d"),
	# Read on 2026-11-19 at the same revision as its Q4_K_M file.
	"qwen3-14b": _file(*_Q3_14B, "Qwen3-14B-Q6_K.gguf", 12121937248,
		"ec1f1d1421d7636a23e17645cac6fda39ee4b5f1f11e42eb09238089705ef699"),
}
for _key in ("qwen3.5-35b-a3b", "qwen3.6-35b-a3b", "qwen3-vl-30b-a3b", "qwen3-coder-30b-a3b", "gemma-4-e2b", "gemma-4-e4b",
		"gemma-4-12b", "gemma-4-26b-a4b", "gemma-4-31b"):
	_Q6_FILES[_key] = _file(*_ADDED[_key][0], *_ADDED[_key][2])
for _key in ("gemma-4-e2b", "gemma-4-e4b", "gemma-4-12b", "gemma-4-26b-a4b", "gemma-4-31b"):
	_Q6_FILES[_key + "-coder"] = _Q6_FILES[_key]
# A quant in parts: every part, in order (_inQuant takes a list).
_Q6_FILES["qwen4-35b-a3b"] = _Q6_FILES["qwen4-35b-a3b-coder"] = _QWEN4_35B_Q6
_Q6_FILES["qwen3.5-35b-a3b-coder"] = _Q6_FILES["qwen3.5-35b-a3b"]
_Q6_FILES["qwen3.6-35b-a3b-coder"] = _Q6_FILES["qwen3.6-35b-a3b"]
_Q6_FILES["qwen3.5-4b-coder"] = _Q6_FILES["qwen3.5-4b"]
_Q6_FILES["qwen3.5-9b-coder"] = _Q6_FILES["qwen3.5-9b"]

# Every model is always offered, whatever the computer and whichever graphics option is chosen: the user decides.
# The computer only decides which model is suggested first.
# dir: the folder the files are kept in. Two entries with the same dir share their files, so Qwen3.5 4B is
#   downloaded once even when it is used for both vision and coding.
# thinking: the model has its own thinking mode that can be switched on and off.
# memoryGb: about how much memory it uses while loaded. maxContext: the largest context VisionClaw gives it.
# suggest: False for a model that is offered but never suggested first, because it is very small.
# edge: True for a model kept for hard cases: larger than VisionClaw's everyday models, offered always, never suggested
#   for everyday use, and used for one step when the chosen models could not do a hard job, after the user says yes
#   (claw/hardcase.py). It may not fit on the graphics card; then it is split between the card and the processor.
# quant: which quant its weights file is (QUANTS). The entries of one model in other quants follow it.
# moe: True for a mixture-of-experts model: totalB billion parameters in all, of which only about activeB billion work for
#   each word, so that it is about as fast as a small model and needs the memory of a large one. Larger than the
#   graphics card, the engine keeps its experts on the processor and the rest on the card (backend.splits).
# abliterated: True for a model whose habit of refusing was taken out (huihui-ai's abliteration), published by one of
#   ABLITERATED_PUBLISHERS. Listed right after the model it comes from, and like it in everything else.
# found: the day a model was found on Hugging Face's own lists by the button "Look for newer models" (findMoe), for a
#   model VisionClaw's makers have not tried. Built-in models have no found.
# Mixture-of-experts, abliterated and found models are offered, never suggested or picked by VisionClaw (suggestable).
# family: GEMMA for Gemma 4 by Google (OTHER_FAMILIES); no family for a Qwen model.
# The models of one role are listed from the smallest to the largest, the Qwen models first and then the Gemma models.
_Q4_ENTRIES = [
	{
		"id": "qwen3.5-0.8b", "quant": Q4, "dir": "qwen3.5-0.8b", "role": VISION, "name": "Qwen3.5 0.8B", "small": True,
		"suggest": False, "thinking": True, "memoryGb": 1.4, "maxContext": 16384, "licence": "Apache 2.0",
		"source": _Q35_08B[0],
		"files": [
			_file(*_Q35_08B, "Qwen3.5-0.8B-Q4_K_M.gguf", 532517120,
				"bd258782e35f7f458f8aced1adc053e6e92e89bc735ba3be89d38a06121dc517"),
			_file(*_Q35_08B, "mmproj-F16.gguf", 204987232,
				"56e4c6cfe73b0c82e3e82bc518d7591997e61d81f723fc41a586f4fa69ea2453", "mmproj"),
		],
	},
	{
		"id": "qwen3.5-2b", "quant": Q4, "dir": "qwen3.5-2b", "role": VISION, "name": "Qwen3.5 2B", "small": True,
		"thinking": True, "memoryGb": 2.6, "maxContext": 16384, "licence": "Apache 2.0", "source": _Q35_2B[0],
		"files": [
			_Q35_2B_MODEL,
			_file(*_Q35_2B, "mmproj-F16.gguf", 668227264,
				"7035e9cb8d7c6a9681d07eef9a364783e86ea4cd73faab2eabb4f43a101830c7", "mmproj"),
		],
	},
	{
		"id": "qwen3.5-4b", "quant": Q4, "dir": "qwen3.5-4b", "role": VISION, "name": "Qwen3.5 4B", "small": False,
		"thinking": True, "memoryGb": 4.4, "maxContext": 16384, "licence": "Apache 2.0", "source": _Q35_4B[0],
		"files": [
			_Q35_4B_MODEL,
			_file(*_Q35_4B, "mmproj-F16.gguf", 672423616,
				"cd88edcf8d031894960bb0c9c5b9b7e1fea6ebee02b9f7ce925a00d12891f864", "mmproj"),
		],
	},
	{
		"id": "qwen3.5-9b", "quant": Q4, "dir": "qwen3.5-9b", "role": VISION, "name": "Qwen3.5 9B", "small": False,
		"thinking": True, "memoryGb": 7.6, "maxContext": 16384, "licence": "Apache 2.0", "source": _Q35_9B[0],
		"files": [
			_Q35_9B_MODEL,
			_file(*_Q35_9B, "mmproj-F16.gguf", 918166080,
				"f70dc3509053962b0d0d3ee8a7eacebf5d60aa560cad78254ae8698516ae029f", "mmproj"),
		],
	},
	# The mixture-of-experts models that see pictures. memoryGb: the files and about 1 GB more for the context and the
	# engine's working memory (2 GB for Qwen3-VL, which keeps more of each word); a rough figure, not measured.
	{
		"id": "qwen3-vl-30b-a3b", "quant": Q4, "dir": "qwen3-vl-30b-a3b", "role": VISION, "name": "Qwen3-VL 30B A3B Instruct",
		"small": False, "moe": True, "activeB": 3.0, "totalB": 30.0, "thinking": False, "memoryGb": 20.3,
		"maxContext": 16384, "licence": "Apache 2.0", "source": _ADDED["qwen3-vl-30b-a3b"][0][0],
		"files": [_moeFile("qwen3-vl-30b-a3b", 1), _moeFile("qwen3-vl-30b-a3b", 3, "mmproj")],
	},
	{
		"id": "qwen3.5-35b-a3b", "quant": Q4, "dir": "qwen3.5-35b-a3b", "role": VISION, "name": "Qwen3.5 35B A3B",
		"small": False, "moe": True, "activeB": 3.0, "totalB": 35.0, "thinking": True, "memoryGb": 22.3,
		"maxContext": 16384, "licence": "Apache 2.0", "source": _ADDED["qwen3.5-35b-a3b"][0][0],
		"files": [_moeFile("qwen3.5-35b-a3b", 1), _moeFile("qwen3.5-35b-a3b", 3, "mmproj")],
	},
	{
		"id": "qwen3.6-35b-a3b", "quant": Q4, "dir": "qwen3.6-35b-a3b", "role": VISION, "name": "Qwen3.6 35B A3B",
		"small": False, "moe": True, "activeB": 3.0, "totalB": 35.0, "thinking": True, "memoryGb": 22.5,
		"maxContext": 16384, "licence": "Apache 2.0", "source": _ADDED["qwen3.6-35b-a3b"][0][0],
		"files": [_moeFile("qwen3.6-35b-a3b", 1), _moeFile("qwen3.6-35b-a3b", 3, "mmproj")],
	},
	# Qwen4 35B A3B: two parts for each quant. totalB is what its file holds in all (56.4 billion), not the 35 of its name;
	# memoryGb: what stays in memory, not the second part, which the engine reads from the disk as it needs it (onDemand).
	# Measured on 2026-12-09 on the owner's computer (31 GB, RTX 5060 Laptop of 8 GB; b13030, a context of 8,192, after
	# long requests): the engine held 20.3 GB of memory (its working set, of which 7.9 GB its own, the rest the first
	# part's pages it had read) and 5.9 GB of the card, 26.2 GB in all, where the first part and the projector are 22.9 GB.
	# Without the projector (used for coding), 0.8 GB less.
	{
		"id": "qwen4-35b-a3b", "quant": Q4, "dir": "qwen4-35b-a3b", "role": VISION, "name": "Qwen4 35B A3B",
		"small": False, "moe": True, "activeB": 3.0, "totalB": 56.4, "thinking": True, "memoryGb": 26.2,
		"maxContext": 16384, "licence": "Apache 2.0", "source": _QWEN4_35B[0],
		"files": _QWEN4_35B_Q4 + [_QWEN4_35B_PROJECTOR],
	},
	# Gemma 4 that sees pictures. memoryGb: the files and about 1 GB more for the context and the engine's working memory;
	# a rough figure, not measured.
	{
		"id": "gemma-4-e2b", "quant": Q4, "dir": "gemma-4-e2b", "role": VISION, "name": "Gemma 4 E2B", "small": True,
		"thinking": True, "memoryGb": 4.8, "maxContext": 16384, "licence": "Apache 2.0", "family": GEMMA,
		"source": _ADDED["gemma-4-e2b"][0][0], "files": [_moeFile("gemma-4-e2b", 1), _moeFile("gemma-4-e2b", 3, "mmproj")],
	},
	{
		"id": "gemma-4-e4b", "quant": Q4, "dir": "gemma-4-e4b", "role": VISION, "name": "Gemma 4 E4B", "small": False,
		"thinking": True, "memoryGb": 6.6, "maxContext": 16384, "licence": "Apache 2.0", "family": GEMMA,
		"source": _ADDED["gemma-4-e4b"][0][0], "files": [_moeFile("gemma-4-e4b", 1), _moeFile("gemma-4-e4b", 3, "mmproj")],
	},
	# Gemma 4 12B and 31B (2026-12-12): memoryGb the files and about 1 GB more (1.5 GB for the 31B, which keeps more of
	# each word); a rough figure, not measured.
	{
		"id": "gemma-4-12b", "quant": Q4, "dir": "gemma-4-12b", "role": VISION, "name": "Gemma 4 12B", "small": False,
		"thinking": True, "memoryGb": 7.8, "maxContext": 16384, "licence": "Apache 2.0", "family": GEMMA,
		"source": _ADDED["gemma-4-12b"][0][0], "files": [_moeFile("gemma-4-12b", 1), _moeFile("gemma-4-12b", 3, "mmproj")],
	},
	{
		"id": "gemma-4-26b-a4b", "quant": Q4, "dir": "gemma-4-26b-a4b", "role": VISION, "name": "Gemma 4 26B A4B",
		"small": False, "moe": True, "activeB": 4.0, "totalB": 26.0, "thinking": True, "memoryGb": 17.9,
		"maxContext": 16384, "licence": "Apache 2.0", "family": GEMMA, "source": _ADDED["gemma-4-26b-a4b"][0][0],
		"files": [_moeFile("gemma-4-26b-a4b", 1), _moeFile("gemma-4-26b-a4b", 3, "mmproj")],
	},
	{
		"id": "gemma-4-31b", "quant": Q4, "dir": "gemma-4-31b", "role": VISION, "name": "Gemma 4 31B", "small": False,
		"thinking": True, "memoryGb": 19.7, "maxContext": 16384, "licence": "Apache 2.0", "family": GEMMA,
		"source": _ADDED["gemma-4-31b"][0][0], "files": [_moeFile("gemma-4-31b", 1), _moeFile("gemma-4-31b", 3, "mmproj")],
	},
	{
		"id": "qwen2.5-coder-0.5b", "quant": Q4, "dir": "qwen2.5-coder-0.5b", "role": CODER, "name": "Qwen2.5 Coder 0.5B",
		"small": True, "suggest": False, "thinking": False, "memoryGb": 1.0, "maxContext": 32768,
		"licence": "Apache 2.0", "source": _C05[0],
		"files": [
			_file(*_C05, "qwen2.5-coder-0.5b-instruct-q4_k_m.gguf", 491400064,
				"1d9614638d18024d0fbb36575a15f1302a3adf044df10345688ec4f6e1c4ff32"),
		],
	},
	{
		"id": "qwen2.5-coder-1.5b", "quant": Q4, "dir": "qwen2.5-coder-1.5b", "role": CODER, "name": "Qwen2.5 Coder 1.5B",
		"small": True, "thinking": False, "memoryGb": 1.8, "maxContext": 32768, "licence": "Apache 2.0",
		"source": _C15[0],
		"files": [
			_file(*_C15, "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf", 1117320768,
				"cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046"),
		],
	},
	{
		"id": "qwen3.5-4b-coder", "quant": Q4, "dir": "qwen3.5-4b", "role": CODER, "name": "Qwen3.5 4B, used for coding",
		"small": False, "thinking": True, "memoryGb": 3.8, "maxContext": 32768, "licence": "Apache 2.0",
		"source": _Q35_4B[0], "files": [_Q35_4B_MODEL],
	},
	{
		"id": "qwen2.5-coder-7b", "quant": Q4, "dir": "qwen2.5-coder-7b", "role": CODER, "name": "Qwen2.5 Coder 7B",
		"small": False, "thinking": False, "memoryGb": 5.8, "maxContext": 32768, "licence": "Apache 2.0",
		"source": _C7[0],
		"files": [
			_file(*_C7, "qwen2.5-coder-7b-instruct-q4_k_m.gguf", 4683073536,
				"509287f78cb4d4cf6b3843734733b914b2c158e43e22a7f4bf5e963800894d3c"),
		],
	},
	{
		"id": "qwen3.5-9b-coder", "quant": Q4, "dir": "qwen3.5-9b", "role": CODER, "name": "Qwen3.5 9B, used for coding",
		"small": False, "thinking": True, "memoryGb": 7.0, "maxContext": 32768, "licence": "Apache 2.0",
		"source": _Q35_9B[0], "files": [_Q35_9B_MODEL],
	},
	{
		# memoryGb: the file (8.4 GB), what 8192 tokens of context take (40 layers, 8 key and value heads of 128:
		# 1.25 GB) and the engine's working memory.
		"id": "qwen3-14b", "quant": Q4, "dir": "qwen3-14b", "role": CODER, "name": "Qwen3 14B", "small": False,
		"edge": True, "thinking": True, "memoryGb": 10.4, "maxContext": 32768, "licence": "Apache 2.0",
		"source": _Q3_14B[0],
		"files": [
			_file(*_Q3_14B, "Qwen3-14B-Q4_K_M.gguf", 9001752960,
				"500a8806e85ee9c83f3ae08420295592451379b4f8cf2d0f41c15dffeb6b81f0"),
		],
	},
	# The mixture-of-experts models for coding. memoryGb: the file and about 1.5 GB for 8192 tokens of context and the
	# engine's working memory; a rough figure, not measured.
	{
		"id": "qwen3-coder-30b-a3b", "quant": Q4, "dir": "qwen3-coder-30b-a3b", "role": CODER,
		"name": "Qwen3-Coder 30B A3B Instruct", "small": False, "moe": True, "activeB": 3.0, "totalB": 30.0,
		"thinking": False, "memoryGb": 18.8, "maxContext": 32768, "licence": "Apache 2.0",
		"source": _ADDED["qwen3-coder-30b-a3b"][0][0], "files": [_moeFile("qwen3-coder-30b-a3b", 1)],
	},
	{
		"id": "qwen3.5-35b-a3b-coder", "quant": Q4, "dir": "qwen3.5-35b-a3b", "role": CODER,
		"name": "Qwen3.5 35B A3B, used for coding", "small": False, "moe": True, "activeB": 3.0, "totalB": 35.0,
		"thinking": True, "memoryGb": 21.5, "maxContext": 32768, "licence": "Apache 2.0",
		"source": _ADDED["qwen3.5-35b-a3b"][0][0], "files": [_moeFile("qwen3.5-35b-a3b", 1)],
	},
	{
		"id": "qwen3.6-35b-a3b-coder", "quant": Q4, "dir": "qwen3.6-35b-a3b", "role": CODER,
		"name": "Qwen3.6 35B A3B, used for coding", "small": False, "moe": True, "activeB": 3.0, "totalB": 35.0,
		"thinking": True, "memoryGb": 21.6, "maxContext": 32768, "licence": "Apache 2.0",
		"source": _ADDED["qwen3.6-35b-a3b"][0][0], "files": [_moeFile("qwen3.6-35b-a3b", 1)],
	},
	{
		"id": "qwen4-35b-a3b-coder", "quant": Q4, "dir": "qwen4-35b-a3b", "role": CODER,
		"name": "Qwen4 35B A3B, used for coding", "small": False, "moe": True, "activeB": 3.0, "totalB": 56.4,
		"thinking": True, "memoryGb": 25.4, "maxContext": 32768, "licence": "Apache 2.0",
		"source": _QWEN4_35B[0], "files": list(_QWEN4_35B_Q4),
	},
	# Gemma 4 used for coding: the same files as the entries that see pictures, without the projector. memoryGb: the file and
	# about 1 GB (1.5 GB for the mixture of experts) for the context and the engine's working memory; not measured.
	{
		"id": "gemma-4-e2b-coder", "quant": Q4, "dir": "gemma-4-e2b", "role": CODER, "name": "Gemma 4 E2B, used for coding",
		"small": True, "thinking": True, "memoryGb": 3.9, "maxContext": 32768, "licence": "Apache 2.0", "family": GEMMA,
		"source": _ADDED["gemma-4-e2b"][0][0], "files": [_moeFile("gemma-4-e2b", 1)],
	},
	{
		"id": "gemma-4-e4b-coder", "quant": Q4, "dir": "gemma-4-e4b", "role": CODER, "name": "Gemma 4 E4B, used for coding",
		"small": False, "thinking": True, "memoryGb": 5.6, "maxContext": 32768, "licence": "Apache 2.0", "family": GEMMA,
		"source": _ADDED["gemma-4-e4b"][0][0], "files": [_moeFile("gemma-4-e4b", 1)],
	},
	{
		"id": "gemma-4-12b-coder", "quant": Q4, "dir": "gemma-4-12b", "role": CODER, "name": "Gemma 4 12B, used for coding",
		"small": False, "thinking": True, "memoryGb": 7.6, "maxContext": 32768, "licence": "Apache 2.0", "family": GEMMA,
		"source": _ADDED["gemma-4-12b"][0][0], "files": [_moeFile("gemma-4-12b", 1)],
	},
	{
		"id": "gemma-4-26b-a4b-coder", "quant": Q4, "dir": "gemma-4-26b-a4b", "role": CODER,
		"name": "Gemma 4 26B A4B, used for coding", "small": False, "moe": True, "activeB": 4.0, "totalB": 26.0,
		"thinking": True, "memoryGb": 17.3, "maxContext": 32768, "licence": "Apache 2.0", "family": GEMMA,
		"source": _ADDED["gemma-4-26b-a4b"][0][0], "files": [_moeFile("gemma-4-26b-a4b", 1)],
	},
	{
		"id": "gemma-4-31b-coder", "quant": Q4, "dir": "gemma-4-31b", "role": CODER, "name": "Gemma 4 31B, used for coding",
		"small": False, "thinking": True, "memoryGb": 18.6, "maxContext": 32768, "licence": "Apache 2.0", "family": GEMMA,
		"source": _ADDED["gemma-4-31b"][0][0], "files": [_moeFile("gemma-4-31b", 1)],
	},
]


def quantSuffix(quant):
	"""What a quant adds to the id of a model's entry in it: "q6k" for Q6_K, "udq4kxl" for UD-Q4_K_XL."""
	return re.sub(r"[^a-z0-9]", "", str(quant or "").lower())


def isDynamic(entry_or_quant):
	"""Whether a quant, or the quant of an entry, is one of Unsloth's dynamic quants that VisionClaw names so (UD-...)."""
	quant = entry_or_quant if isinstance(entry_or_quant, str) else quantOf(entry_or_quant)
	return str(quant or "").upper().startswith("UD-")


def _inQuant(entry, quant, modelFile, source=None):
	"""The entry of a model in another quant: the same folder and projector, another weights file (or every part of one,
	as a list), more memory. source: the repository of the new file, where it is not the entry's own (Qwen3 14B's dynamic
	quants are Unsloth's, its Q4_K_M the Qwen team's)."""
	new = list(modelFile) if isinstance(modelFile, (list, tuple)) else [modelFile]
	old = _inMemory(entry["files"], "model")
	head, sep, tail = entry["name"].partition(", ")
	made = dict(
		entry, id=f"{entry['id']}-{quantSuffix(quant)}", quant=quant, name=f"{head} {quant}{sep}{tail}",
		memoryGb=round(entry["memoryGb"] + (_inMemory(new) - old) / 2 ** 30 + 0.05, 1),
		files=new + [f for f in entry["files"] if f["kind"] != "model"])
	if source:
		made["source"] = source
	return made


def _dynamicEntries(entry):
	"""The entries of a built-in model in Unsloth's dynamic quants (claw/unsloth.py), in the order of QUANTS, or [] where
	there are none for its folder (Qwen2.5 Coder). An abliterated twin has those another publisher made of the same
	abliteration (unsloth.ABLITERATED: groxaxo's of huihui-ai's Gemma 4 31B), with the twin's own projector, a file of the
	folder the twin's quants share."""
	if entry.get("abliterated") is True:
		found = unsloth.ABLITERATED.get(entry["dir"])
		found = found and (found[0], found[1], found[3])
	else:
		found = unsloth.QUANTS.get(entry["dir"])
	if not found:
		return []
	repo, rev, quants = found
	made = []
	for quant in QUANTS:
		if quant not in quants or not isDynamic(quant):
			continue
		files = [_file(repo, rev, name, size, sha, folder=folder, onDemand=onDemand)
			for folder, name, size, sha, onDemand in quants[quant]]
		made.append(_inQuant(entry, quant, files, source=repo))
	return made


def _abliterated(entry):
	"""The abliterated twin of a built-in model, in Q4_K_M, or None where there is none (_ADDED): the same model with its
	habit of refusing taken out, in a folder of its own, like the model it comes from in everything else."""
	key = f"{entry['dir']}-abliterated"
	if key not in _ADDED:
		return None
	files = [_moeFile(key, 1)]
	if any(f["kind"] == "mmproj" for f in entry["files"]):
		files.append(_moeFile(key, 3, "mmproj"))
	ident = entry["id"]
	ident = f"{ident[:-6]}-abliterated-coder" if ident.endswith("-coder") else f"{ident}-abliterated"
	head, sep, tail = entry["name"].partition(", ")
	grown = (_inMemory(files) - _inMemory(entry["files"])) / 2 ** 30
	return dict(entry, id=ident, dir=key, name=f"{head} abliterated{sep}{tail}", abliterated=True,
		source=_ADDED[key][0][0], memoryGb=round(entry["memoryGb"] + grown, 1), files=files)


def _abliteratedBy(entry):
	"""The abliterations other publishers made of a built-in model in Unsloth's dynamic quants (unsloth.ABLITERATED, a folder
	named <the model's folder>-abliterated-<publisher>), each a model of its own in a folder of its own, for the same job as
	entry (a Q4_K_M entry), in every quant there is of it, in the order of QUANTS; [] where there is none. A model that sees
	pictures gets the projector of the same repository, and none without one. Its first entry is its first quant, which
	need not be Q4_K_M (gbuzhf's Qwen4 35B A3B is UD-Q4_K_XL only)."""
	made = []
	for folder, (repo, rev, projector, quants) in unsloth.ABLITERATED.items():
		if not folder.startswith(f"{entry['dir']}-abliterated-"):
			continue
		publisher = repo.split("/")[0]
		# Q4_K_M first where there is one, as every model's first entry is (models); then the others, smallest first.
		order = sorted((quant for quant in QUANTS if quant in quants), key=lambda quant: quant != Q4)
		extra = []
		if any(f["kind"] == "mmproj" for f in entry["files"]):
			if projector is None:
				continue
			extra = [_file(repo, rev, *projector, "mmproj")]
		weights = {quant: [_file(repo, rev, name, size, sha, folder=sub, onDemand=onDemand)
			for sub, name, size, sha, onDemand in quants[quant]] for quant in order}
		ident = entry["id"]
		ident = (f"{ident[:-6]}-abliterated-{publisher.lower()}-coder" if ident.endswith("-coder")
			else f"{ident}-abliterated-{publisher.lower()}")
		head, sep, tail = entry["name"].partition(", ")
		# The base each quant is made from: its Q4_K_M where there is one, else its first quant, which is then no entry of
		# its own under the name Q4_K_M.
		first = weights.get(Q4) or weights[order[0]]
		grown = (_inMemory(first) - _inMemory(entry["files"], "model")) / 2 ** 30
		base = dict(entry, id=ident, dir=folder, name=f"{head} abliterated by {publisher}{sep}{tail}", abliterated=True,
			source=repo, quant=Q4, memoryGb=round(entry["memoryGb"] + grown, 1), files=first + extra)
		made += [base if quant == Q4 else _inQuant(base, quant, weights[quant]) for quant in order]
	return made


CATALOG = []
for _entry in _Q4_ENTRIES:
	for _one, _six in ((_entry, _Q6_FILES[_entry["id"]]), (_abliterated(_entry), None)):
		if _one is None:
			continue
		CATALOG.append(_one)
		CATALOG.append(_inQuant(_one, Q6, _six or _moeFile(_one["dir"], 2)))
		# Unsloth's dynamic quants of the same model, after its Q4_K_M and Q6_K, so that the first entry of a model is still
		# its Q4_K_M (models, recommend).
		CATALOG.extend(_dynamicEntries(_one))
	# The abliterations other publishers made in Unsloth's dynamic quants, after the model and its twin.
	CATALOG.extend(_abliteratedBy(_entry))
del _entry, _one, _six, _key

# VisionMate's vision data (Qwen3-VL 2B), if that add-on downloaded it on this computer. It is used where it is.
VISIONMATE_ID = "visionmate-data"
_VISIONMATE = {
	"id": VISIONMATE_ID, "dir": None, "role": VISION,
	"name": "Qwen3-VL 2B (already on this computer, from VisionMate)",
	"small": True, "thinking": False, "memoryGb": 2.6, "maxContext": 16384, "licence": "Apache 2.0",
	"source": "VisionMate", "files": [],
}


# --- The list of offered models that the user can have fetched ---

# VisionClaw's own page. Nothing but this one file is ever read from it.
LIST_URL = "https://raw.githubusercontent.com/joshknnd1982/visionclaw/main/models.json"
LIST_FORMAT = 1
# When the list in this version was last brought up to date with what the Qwen team has published.
LIST_UPDATED = "2026-12-06"
LIST_BYTES = 400000
MAX_OFFERED = 40
# The most found models kept (findMoe, keepFound), each whole: a model has sixteen entries at most (two roles, Q4_K_M, Q6_K
# and six of Unsloth's dynamic quants). Counted by entries (8 * 16 + 8 in 1.24.0), a look that added dynamic quants to the
# models found before took the oldest models' entries away; so whole models are kept, the newest first.
MAX_FOUND_MODELS = 40
MAX_FOUND = MAX_FOUND_MODELS * 16
# Who may publish the files: the Qwen team itself, and Unsloth, whose conversions the built-in models use.
PUBLISHERS = ("Qwen", "unsloth")
# Who may publish an abliterated model, and only that: mradermacher, whose conversions of huihui-ai's abliterations the
# built-in abliterated models use (the owner, 2026-11-21: "both standard and abliterated or uncensored if they exist").
ABLITERATED_PUBLISHERS = ("mradermacher",)
# Who may publish an abliterated model made into Unsloth's dynamic quants (the owner, 2026-12-15: "You must also offer these
# abliterated ud-quant dynamic models, visionclaw should also look for abliterated ud-quant dynamic quant gemma models and
# offer those too"): gbuzhf and Qwara, whose Qwen4 35B A3B he named, and groxaxo, the one publisher of an abliterated Gemma 4
# in Unsloth's dynamic quants whose page states a licence (read on Hugging Face that day). Only abliterated models, as for
# mradermacher; another publisher needs the owner's yes.
DYNAMIC_ABLITERATED_PUBLISHERS = ("gbuzhf", "Qwara", "groxaxo")
# The version of VisionClaw that knows mixture-of-experts and abliterated entries; an older one is told it needs a newer
# VisionClaw (minVersion in the published list).
MOE_VERSION = "1.23.0"
# The version of VisionClaw that reads a model kept in a folder of its repository or split into parts, and whose engine
# knows qwen4exp (llama.cpp b13030 came with it); an older one cannot read such an entry and leaves it out.
PARTS_VERSION = "1.23.3"
_DAY =re.compile(r"^\d{4}-\d{2}-\d{2}$")
LICENCE = "Apache 2.0"
_ID = re.compile(r"^qwen[a-z0-9.-]{1,60}$")
_FILE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,100}\.gguf$")
# A file's address: at most one folder of the repository before its name, a folder without dots (Unsloth keeps each quant
# of a large model in a folder of its own: UD-Q4_K_M/Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf, read 2026-12-06).
_FILE_URL = re.compile(
	r"^https://huggingface\.co/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/resolve/([0-9a-f]{40})/"
	r"(?:[A-Za-z0-9][A-Za-z0-9_-]{0,40}/)?([A-Za-z0-9._-]+)$")
# A model split into parts, as llama.cpp's own gguf-split names them: given the first part, the engine reads the others
# from the same folder. A quant in parts is offered only with every part, in order, each with its size and SHA-256.
_PART = re.compile(r"^(?P<head>.+)-(?P<at>\d{5})-of-(?P<of>\d{5})\.gguf$")
MAX_PARTS = 8
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_VERSION = re.compile(r"^\d+(\.\d+){0,3}$")
# A quant's name as the file names it: Q4_K_M, or one of Unsloth's dynamic quants, UD-Q4_K_XL.
_QUANT = re.compile(r"^(?:UD-)?[A-Z][A-Z0-9_]{1,11}$")


def _namesQuant(fileName, quant):
	"""Whether a file's name says it is in this quant, as a part of the name of its own: Q6_K is not Q6_K_XL."""
	return re.search(rf"(^|[-_.]){re.escape(quant)}([-.]|$)", fileName.upper()) is not None


def quantOf(entry):
	"""The quant of a model's weights file: what its entry says, else what the file's name says, else ""."""
	if not entry:
		return ""
	if entry.get("quant"):
		return entry["quant"]
	for f in entry.get("files", ()):
		if f["kind"] == "model":
			for quant in QUANTS:
				if _namesQuant(f["name"], quant):
					return quant
	return ""


def isEdge(entry):
	"""Whether a model is kept for hard cases (the entry's edge), and so never suggested or picked for everyday use."""
	return bool(entry) and entry.get("edge") is True


def isMoe(entry):
	"""Whether a model is a mixture of experts: many parameters in all, a few at a time."""
	return bool(entry) and entry.get("moe") is True


def isAbliterated(entry):
	"""Whether a model is one whose habit of refusing was taken out."""
	return bool(entry) and entry.get("abliterated") is True


def isFound(entry):
	"""Whether a model was found on Hugging Face's own lists, and so has not been tried by VisionClaw's makers."""
	return bool(entry) and bool(entry.get("found"))


# What a model takes in. The owner said on 2026-12-12: "verify to the user in visionclaw whether each model chosen is
# multimodal or not and what multimodal features it supports. this is useful for future visionclaw features."
TEXT, PICTURES, SOUND, VIDEO = "text", "pictures", "sound", "video"
INPUTS = (TEXT, PICTURES, SOUND, VIDEO)
# What each model takes in by its makers' own words, by the start of its folder (dir), an abliterated twin like the model
# it comes from. Read on 2026-12-12 in the model cards on Hugging Face: Google's Gemma 4 card (google/gemma-4-12B-it:
# "text and image input (with audio supported on E2B, E4B, and 12B)", video "by processing sequences of frames"), the
# Qwen team's cards of Qwen3.5 (0.8B and 9B), Qwen3.6 35B A3B and Qwen4 35B A3B (pictures and video), Qwen3-VL (pictures
# and video), and Qwen2.5 Coder, Qwen3 14B and Qwen3-Coder, which read text. The same day the head of every built-in
# projector file was read on Hugging Face with a range request (claw/gguf.py) and agreed: every Qwen projector has a part
# for pictures (qwen3vl_merger), Gemma 4 E2B's, E4B's and 12B's a part for pictures and one for sound, the 26B A4B's and
# 31B's a part for pictures only. A model of a new kind gets its row only from its makers' own card, never from memory.
_MAKERS_INPUTS = (
	("gemma-4-e2b", (TEXT, PICTURES, SOUND, VIDEO)),
	("gemma-4-e4b", (TEXT, PICTURES, SOUND, VIDEO)),
	("gemma-4-12b", (TEXT, PICTURES, SOUND, VIDEO)),
	("gemma-4-26b-a4b", (TEXT, PICTURES, VIDEO)),
	("gemma-4-31b", (TEXT, PICTURES, VIDEO)),
	("qwen3.5-", (TEXT, PICTURES, VIDEO)),
	("qwen3.6-", (TEXT, PICTURES, VIDEO)),
	("qwen3-vl-", (TEXT, PICTURES, VIDEO)),
	("qwen4-", (TEXT, PICTURES, VIDEO)),
	("qwen2.5-coder-", (TEXT,)),
	("qwen3-coder-", (TEXT,)),
	("qwen3-14b", (TEXT,)),
)
# The keys of a projector file's own head that say what it has a part for (llama.cpp's clip format, read in the files'
# heads on 2026-12-12).
PROJECTOR_KEYS = {PICTURES: "clip.has_vision_encoder", SOUND: "clip.has_audio_encoder"}


def makersInputs(entry):
	"""What a model takes in by its makers' own words (a tuple of INPUTS), or None where VisionClaw has not read them (a
	model found on Hugging Face or of a fetched list that is of no kind in the table)."""
	if not entry:
		return None
	if entry.get("id") == VISIONMATE_ID:
		return (TEXT, PICTURES, VIDEO)  # Qwen3-VL 2B
	if isFound(entry):
		return None
	folder = str(entry.get("dir") or "")
	for start, inputs in _MAKERS_INPUTS:
		if folder.startswith(start):
			return inputs
	return None


def loadedInputs(entry):
	"""What VisionClaw gives this entry of a model: text, and pictures where it is loaded with its projector file. Sound
	and video are not given to the main models yet (asking by voice has a speech model of its own, claw/voice.py)."""
	if not entry:
		return ()
	if entry.get("id") == VISIONMATE_ID or any(f["kind"] == "mmproj" for f in entry.get("files", ())):
		return (TEXT, PICTURES)
	return (TEXT,)


def isMultimodal(entry):
	"""Whether a model takes in more than text, by its makers' words or, where they were not read, by its projector file."""
	inputs = makersInputs(entry)
	if inputs is None:
		return PICTURES in loadedInputs(entry)
	return any(kind != TEXT for kind in inputs)


def projectorInputs(facts):
	"""What a projector file's own head says it has a part for, from gguf.facts of the file, as a tuple of INPUTS; None
	where the head could not be read (no file, or no keys)."""
	if not facts or not any(key in facts for key in PROJECTOR_KEYS.values()):
		return None
	return tuple(kind for kind, key in PROJECTOR_KEYS.items() if facts.get(key) is True)


def _listed(kinds):
	kinds = list(kinds)
	return kinds[0] if len(kinds) == 1 else ", ".join(kinds[:-1]) + " and " + kinds[-1]


def inputsText(entry, checked=None, name=None):
	"""Whether a model is multimodal and what it takes in, in sentences for the user: by its makers' words, what its
	projector file on this computer says (checked: projectorInputs of it, None where it was not read here), and what
	VisionClaw gives it. Plain code from the catalog and the file; no model is asked."""
	if not entry:
		return ""
	name = name or modelName(entry).split(", used for")[0]
	makers, loaded = makersInputs(entry), loadedInputs(entry)
	if isJns(entry):
		return (f"{name} is in the format of the Janas-LLM engine, which gives it text only; pictures go to another model, in "
			"llama.cpp.")
	lines = []
	if makers is None:
		if PICTURES in loaded:
			lines.append(f"{name} has a picture file, so it takes in pictures; what else it takes in was not read.")
		else:
			lines.append(f"{name} has no picture file, so VisionClaw gives it text only; whether its makers made it "
				"multimodal was not read.")
	elif makers == (TEXT,):
		return f"{name} is not multimodal: it reads and writes text only." + (" While it plans, pictures go to another model." if isPlanner(entry) else "")
	else:
		lines.append(f"{name} is multimodal: by its makers' own words it takes in {_listed(makers)}"
			+ ("; a video is read as pictures in a row." if VIDEO in makers else "."))
	if PICTURES not in loaded:
		if makers is not None:
			lines.append("Used for coding, it is loaded without its picture file, so here it reads text only.")
		return " ".join(lines)
	if checked is None:
		lines.append("Its picture file was not found whole on this computer, so this was not checked here.")
	elif not checked:
		lines.append("Its picture file on this computer says it has no part for pictures or sound.")
	else:
		lines.append("Its picture file on this computer was checked: it has a part for "
			+ " and a part for ".join(checked) + ".")
		if makers is not None and SOUND in makers and SOUND not in checked:
			lines.append("Its makers say it takes in sound, but this file has no part for sound.")
		elif makers is not None and SOUND in checked and SOUND not in makers:
			lines.append("Its makers do not say it takes in sound, but this file has a part for sound.")
	unused = [kind for kind in (makers or ()) if kind not in loaded]
	lines.append("VisionClaw gives it text and pictures" + (
		f"; {_listed(unused)} {'is' if len(unused) == 1 else 'are'} not used yet." if unused else "."))
	return " ".join(lines)


# The mixtures of experts VisionClaw suggests, by the id of the model's vision entry, on a computer that can hold them
# (canHold). Only a model that was measured, and only with the owner's yes: Qwen3.5 35B A3B, measured on 2026-11-21 on
# every routing and answer set (1,143 of 1,220 right where Qwen3.5 9B was right on 1,131, asking the user 7 times where
# the 9B asked 3, about four times as long; docs/STATUS.md). Asked whether VisionClaw should suggest it on computers that
# can hold it, the owner said: "Suggest it".
SUGGESTED_MOE = ("qwen3.5-35b-a3b",)
# What Windows, NVDA and the programs that are open need beside a model, and what a graphics card keeps for itself and
# the screen, in GB: the same figures as claw/fitcheck.py.
HOLD_SPARE_GB, HOLD_CARD_SPARE_GB = 3.0, 1.0


def baseId(entry):
	"""The id of a model's entry without its quant (an entry or an id): qwen3.5-9b-coder-udq4kxl is qwen3.5-9b-coder."""
	ident = str(entry.get("id", "") if isinstance(entry, dict) else entry or "")
	for quant in QUANTS:
		end = f"-{quantSuffix(quant)}"
		if quant != DEFAULT_QUANT and ident.endswith(end):
			return ident[:-len(end)]
	return ident


def _modelOf(entry):
	"""The id of a model's vision entry in Q4_K_M, from any of its entries: qwen3.5-35b-a3b-coder-q6k is qwen3.5-35b-a3b."""
	ident = baseId(entry or {})
	if ident.endswith("-coder"):
		ident = ident[:-len("-coder")]
	return ident


def isOtherFamily(entry):
	"""Whether a model is of another family than Qwen (OTHER_FAMILIES): never suggested or picked by VisionClaw until it
	is measured and said yes to."""
	return bool(entry) and entry.get("family") in OTHER_FAMILIES


def suggestable(entry):
	"""Whether VisionClaw may suggest a model by itself: not for hard cases, nothing abliterated, nothing found and nothing
	of another family, and of the mixtures of experts only those measured and said yes to (SUGGESTED_MOE). The user can
	always choose any of them."""
	if not entry or isEdge(entry) or isAbliterated(entry) or isFound(entry) or isOtherFamily(entry) or isJns(entry):
		return False
	return not isMoe(entry) or _modelOf(entry) in SUGGESTED_MOE


def canHold(entry, memoryGb, dedicatedMb):
	"""Whether this computer can hold a mixture of experts that is suggested: a dedicated graphics card, on which it was
	measured (without one, it reads a request far more slowly), and the computer's memory and the card's together with room
	for Windows and NVDA beside it, for the model with its vision projector, as one model for both jobs."""
	if not dedicatedMb or not memoryGb:
		return False
	need = max((e["memoryGb"] for e in CATALOG if e["dir"] == entry.get("dir") and quantOf(e) == quantOf(entry)),
		default=entry.get("memoryGb", 99))
	return memoryGb - HOLD_SPARE_GB + max(0.0, dedicatedMb / 1024 - HOLD_CARD_SPARE_GB) >= need


def _modelKey(entry):
	return (entry["role"], entry["dir"] or entry["id"])


def variants(entries, entry):
	"""The entries of one model for one role, one for each quant it is offered in, in the order of QUANTS."""
	if entry is None:
		return []
	found = [e for e in entries if e is not None and _modelKey(e) == _modelKey(entry)]
	order = lambda e: QUANTS.index(quantOf(e)) if quantOf(e) in QUANTS else len(QUANTS)  # noqa: E731
	return sorted(found, key=order) or [entry]


def variant(entries, entry, quant):
	"""The entry of the same model in this quant, or None."""
	return next((e for e in variants(entries, entry) if quantOf(e) == quant), None)


def models(entries):
	"""Every model once, in the order of the list, whatever quants it is offered in: the first entry of each."""
	found, seen = [], set()
	for entry in entries:
		key = None if entry is None else _modelKey(entry)
		if key not in seen:
			seen.add(key)
			found.append(entry)
	return found


def modelName(entry):
	"""A model's name without its quant, as the user chooses the model."""
	quant = quantOf(entry)
	return entry["name"].replace(f" {quant}", "") if quant else entry["name"]


def displayName(entry):
	"""A model's name with its quant, as it is said when one file of it is meant: Qwen3.5 2B Q6_K."""
	quant, name = quantOf(entry), entry["name"]
	if not quant or quant in name:
		return name
	head, sep, tail = name.partition(", ")
	return f"{head} {quant}{sep}{tail}"


def suggestedQuant(entry):
	"""The quant suggested first for a model: DEFAULT_QUANT, unless measuring showed another clearly better."""
	if entry is None:
		return DEFAULT_QUANT
	first = variant(CATALOG, entry, DEFAULT_QUANT)
	return SUGGESTED_QUANTS.get(first["id"] if first else "", DEFAULT_QUANT)


def storeKey(entry):
	"""What a model's files on the disk are known by: its folder, with the quant for any but DEFAULT_QUANT."""
	if not entry.get("dir"):
		return entry["id"]
	quant = quantOf(entry)
	return entry["dir"] if quant in ("", DEFAULT_QUANT) else f"{entry['dir']}@{quant}"


def entrySize(entry):
	return sum(f["size"] for f in entry["files"])


def versionTuple(text):
	"""A version like "0.4.0" as numbers that can be compared. Anything else counts as the lowest."""
	text = str(text or "").strip()
	return tuple(int(part) for part in text.split(".")) if _VERSION.match(text) else ()


def _need(ok, why):
	if not ok:
		raise ValueError(why)


def _wholeModel(names):
	"""Whether these are the files of one model: one file, or every part of one split model, from the first, in order."""
	if len(names) == 1:
		# One file, unless its name says it is one part of several.
		part = _PART.match(names[0])
		return part is None or int(part.group("of")) == 1
	if not 2 <= len(names) <= MAX_PARTS:
		return False
	parts = [_PART.match(n) for n in names]
	if not all(parts) or len({(p.group("head"), p.group("of")) for p in parts}) != 1:
		return False
	return int(parts[0].group("of")) == len(names) and [int(p.group("at")) for p in parts] == list(range(1, len(names) + 1))


def checkEntry(raw):
	"""A model from a fetched list, as an entry like the built-in ones, with only what an entry may hold.
	Raises ValueError if anything about it is not as it must be. The rules are those the built-in entries
	follow: a Qwen model under the Apache 2.0 licence, every file a .gguf from Hugging Face, from a known
	publisher, pinned to one revision, with its size and SHA-256."""
	_need(isinstance(raw, dict), "not an entry")
	if "engine" in raw or any(str(f.get("name", "")).lower().endswith(".jns") for f in raw.get("files") or () if isinstance(f, dict)):
		return _checkJns(raw)
	ident, folder = raw.get("id"), raw.get("dir")
	# A model of another family (Gemma) as it is built in, or as "Look for newer models" found it on Hugging Face's own
	# lists (found, from that family's own publishers); a fetched list can never add one (readList).
	family = raw.get("family")
	builtIn = family in OTHER_FAMILIES and any(e["id"] == ident and e.get("family") == family for e in CATALOG)
	foundHere = (family in OTHER_FAMILIES and isinstance(raw.get("found"), str) and _DAY.match(raw["found"]) is not None
		and isinstance(raw.get("source"), str) and raw["source"].split("/")[0] in (FAMILY_PUBLISHERS[family]
		+ (ABLITERATED_PUBLISHERS + DYNAMIC_ABLITERATED_PUBLISHERS if raw.get("abliterated") is True else ())))
	_need(family is None or builtIn or foundHere, "a model of another family is only offered built in or found")
	pattern = _ID if family is None else re.compile(rf"^{re.escape(family)}[a-z0-9.-]{{1,60}}$")
	_need(isinstance(ident, str) and pattern.match(ident), "the id is not a Qwen model's")
	_need(isinstance(folder, str) and pattern.match(folder), "the folder name is not allowed")
	_need(raw.get("role") in (VISION, CODER), "the role is unknown")
	name = raw.get("name")
	_need(isinstance(name, str) and 3 <= len(name) <= 80 and name.isprintable() and (family or "qwen") in name.lower(),
		"the name is not allowed")
	_need(raw.get("licence") == LICENCE, "the licence is not Apache 2.0")
	source = raw.get("source")
	abliterated = raw.get("abliterated") is True
	_need(raw.get("abliterated") in (None, False, True), "abliterated is not yes or no")
	publishers = ABLITERATED_PUBLISHERS + DYNAMIC_ABLITERATED_PUBLISHERS if abliterated else PUBLISHERS
	_need(isinstance(source, str) and source.count("/") == 1 and source.split("/")[0] in publishers, "the publisher is not known")
	moe = raw.get("moe") is True
	_need(raw.get("moe") in (None, False, True), "moe is not yes or no")
	active, total = raw.get("activeB"), raw.get("totalB")
	if moe:
		_need(isinstance(active, (int, float)) and not isinstance(active, bool) and 0.1 <= active <= 64, "the active parameters are not allowed")
		_need(isinstance(total, (int, float)) and not isinstance(total, bool) and active < total <= 1000, "the parameters in all are not allowed")
	foundOn = raw.get("found", "")
	_need(foundOn == "" or (isinstance(foundOn, str) and _DAY.match(foundOn)), "the day it was found is not a day")
	memory, context = raw.get("memoryGb"), raw.get("maxContext")
	_need(isinstance(memory, (int, float)) and not isinstance(memory, bool) and 0.3 <= memory <= 64, "the memory figure is not allowed")
	_need(isinstance(context, int) and not isinstance(context, bool) and 2048 <= context <= 131072, "the context size is not allowed")
	needs = raw.get("minVersion", "")
	_need(needs == "" or (isinstance(needs, str) and _VERSION.match(needs)), "the version it needs is not a version")
	quant = raw.get("quant", "")
	_need(quant == "" or (isinstance(quant, str) and _QUANT.match(quant)), "the quant is not a quant's name")
	files = raw.get("files")
	_need(isinstance(files, list) and 1 <= len(files) <= MAX_PARTS + 1, "the files are missing")
	clean = []
	for f in files:
		_need(isinstance(f, dict) and f.get("kind") in ("model", "mmproj"), "a file's kind is unknown")
		fileName, size, sha, url = f.get("name"), f.get("size"), f.get("sha256"), f.get("url")
		_need(isinstance(fileName, str) and _FILE_NAME.match(fileName), "a file's name is not allowed")
		# "ablit": gbuzhf names its files so (Qwen4-35B-A3B-UD-Q4_K_XL-ablit-00001-of-00002.gguf).
		_need(not abliterated or f["kind"] != "model" or "ablit" in fileName.lower(), "an abliterated model's file is not named so")
		_need(isinstance(size, int) and not isinstance(size, bool) and 50 * 2 ** 20 <= size <= 40 * 2 ** 30, "a file's size is not allowed")
		_need(isinstance(sha, str) and _SHA256.match(sha), "a file has no SHA-256")
		found = _FILE_URL.match(url) if isinstance(url, str) else None
		_need(found is not None, "a file's address is not a pinned Hugging Face address")
		_need(f"{found.group(1)}/{found.group(2)}" == source and found.group(4) == fileName, "a file's address does not fit the entry")
		clean.append({"kind": f["kind"], "name": fileName, "size": size, "sha256": sha, "url": url})
		if f.get("onDemand") is True and f["kind"] == "model":
			clean[-1]["onDemand"] = True
	kinds = [f["kind"] for f in clean]
	_need(_wholeModel([f["name"] for f in clean if f["kind"] == "model"]),
		"the model must be one file, or all the parts of one model, in order")
	_need(len({f["name"] for f in clean}) == len(clean), "a file is named twice")
	_need(raw["role"] == CODER or kinds.count("mmproj") == 1, "a vision model needs its projector file")
	_need(kinds.count("mmproj") == (1 if raw["role"] == VISION else 0), "the projector file does not fit the role")
	_need(not quant or any(_namesQuant(f["name"], quant) for f in clean if f["kind"] == "model"),
		"the quant is not the model file's")
	entry = {
		"id": ident, "dir": folder, "role": raw["role"], "name": name, "small": bool(raw.get("small")),
		"thinking": bool(raw.get("thinking")), "memoryGb": float(memory), "maxContext": context, "licence": LICENCE,
		"source": source, "files": clean,
	}
	if raw.get("suggest") is False:
		entry["suggest"] = False
	if family is not None:
		entry["family"] = family
	if raw.get("edge") is True:
		entry["edge"] = True
	if moe:
		entry.update(moe=True, activeB=float(active), totalB=float(total))
	if abliterated:
		entry["abliterated"] = True
	if foundOn:
		entry["found"] = foundOn
	if needs:
		entry["minVersion"] = needs
	if quant:
		entry["quant"] = quant
	return entry


def _fits(entry, others):
	"""Whether an entry can share its folder with the entries that already use it: a file of the same name
	must be the same file."""
	for other in others:
		if other["dir"] != entry["dir"]:
			continue
		for f in entry["files"]:
			for g in other["files"]:
				if f["name"] == g["name"] and (f["size"], f["sha256"]) != (g["size"], g["sha256"]):
					return False
	return True


def readList(data, version=""):
	"""The models of a fetched list that may be offered beside the built-in ones, as
	(entries, how many need a newer VisionClaw, how many were refused, the date the list gives).
	version is this VisionClaw's. A model that is built in is left out without a word. Raises ValueError if the
	list as a whole cannot be read."""
	_need(isinstance(data, dict) and data.get("format") == LIST_FORMAT and isinstance(data.get("models"), list),
		"The list is not in a form this version of VisionClaw can read.")
	builtIn = {entry["id"] for entry in CATALOG}
	entries, tooNew, refused = [], 0, 0
	for raw in data["models"][:200]:
		try:
			entry = checkEntry(raw)
		except ValueError:
			refused += 1
			continue
		if entry["id"] in builtIn or any(entry["id"] == e["id"] for e in entries):
			continue
		if entry.get("family") is not None:
			# A model of another family only as it is built in or as the user's own look found it: never from the list.
			refused += 1
			continue
		if not _fits(entry, CATALOG + entries) or len(entries) >= MAX_OFFERED:
			refused += 1
		elif versionTuple(entry.get("minVersion")) > versionTuple(version):
			tooNew += 1
		else:
			entries.append(entry)
	updated = data.get("updated")
	return entries, tooNew, refused, updated if isinstance(updated, str) and len(updated) <= 20 and updated.isprintable() else ""


# --- New mixture-of-experts models on Hugging Face's own lists ---
# The owner, 2026-11-21: "have visionclaw look for new qwen mmoe models too so when a new one comes out, user can easily
# download it right from visionclaw." Read only when the user presses "Look for newer models" and says yes (the eighth
# exception under "Local only" in CLAUDE.md). Nothing but these addresses is ever read, and what comes back is data: an
# entry is made of it only where checkEntry passes it like any other.

_HF_API = "https://huggingface.co/api/models"
# (publisher, address) of each list read, newest first: the Qwen team's GGUF files, Unsloth's GGUF files of Qwen models,
# and mradermacher's GGUF files of huihui-ai's abliterated Qwen models.
HF_LISTINGS = (
	("Qwen", _HF_API + "?author=Qwen&filter=gguf&sort=createdAt&direction=-1&limit=100"),
	("unsloth", _HF_API + "?author=unsloth&search=Qwen&filter=gguf&sort=createdAt&direction=-1&limit=100"),
	("mradermacher", _HF_API + "?author=mradermacher&search=Huihui-Qwen&filter=gguf&sort=createdAt&direction=-1&limit=100"),
	# Gemma by Google, every generation (the owner, 2026-12-06: "same goes for future gemma models"): Unsloth's GGUF files
	# and mradermacher's of huihui-ai's abliterations, only those Hugging Face lists under Apache 2.0. Read that day: Gemma 4
	# is under Apache 2.0, Gemma 1 to 3 and 3n under Google's own Gemma terms, which VisionClaw does not offer; without
	# this filter the older generations would be read and refused at every look, before a new one.
	("unsloth", _HF_API + "?author=unsloth&search=gemma&filter=gguf&filter=license:apache-2.0&sort=createdAt&direction=-1&limit=100"),
	("mradermacher", _HF_API + "?author=mradermacher&search=Huihui-gemma&filter=gguf&filter=license:apache-2.0&sort=createdAt"
		"&direction=-1&limit=100"),
	# Abliterations made into Unsloth's dynamic quants, Qwen and Gemma of any generation, by the publishers the owner said yes
	# to on 2026-12-15 (DYNAMIC_ABLITERATED_PUBLISHERS), only those Hugging Face lists under Apache 2.0.
	*((publisher, _HF_API + f"?author={publisher}&search=abliterated&filter=gguf&filter=license:apache-2.0&sort=createdAt"
		"&direction=-1&limit=100") for publisher in DYNAMIC_ABLITERATED_PUBLISHERS),
)
# The facts of one repository: its revision, licence, architecture and every file with its size and SHA-256.
HF_REPO = _HF_API + "/{repo}?blobs=true"
# At most this many repositories are read for one look; looking again reads the next ones.
HF_MAX_REPOS = 8
# At most this many more are read for one look for Unsloth's dynamic quants of models offered without them (withoutDynamic):
# a budget of its own, so that new models and these do not wait for each other. Found inside NVDA on 2026-12-15: every model
# found before 1.24.0 kept only Q4_K_M and Q6_K, because a look skips a model offered already.
HF_MAX_DYNAMIC = 12
# A model read for its dynamic quants and found to have none (Unsloth publishes none of it, or no page of it) is read for them
# again only after this many days, so that a look does not spend its reads on the same pages every time.
DYNAMIC_AGAIN_DAYS = 30
HF_LIST_BYTES = 2000000
HF_REPO_BYTES = 2000000
# The largest found mixture of experts, in billions of parameters in all, read from its name: its Q6_K, about 0.83 bytes a
# parameter (Qwen3.5 35B A3B: 28.9 GB), stays one file of at most 40 GiB (checkEntry).
MOE_MAX_TOTAL_B = 48
# The mixture-of-experts architectures the bundled engine knows, read from its llama.dll (build 11435) on 2026-11-21.
# A found model of another architecture needs a newer engine, and so a newer VisionClaw. Bring this up to date when a
# newer engine is bundled, from its llama.dll, never from memory. qwen4exp: read in the llama.dll of llama.cpp b13030,
# the engine that comes with VisionClaw since 1.23.3, on 2026-12-06 (tests/test_moremodels.py holds the list against that file).
ENGINE_ARCHITECTURES = ("qwen2moe", "qwen3moe", "qwen3next", "qwen35moe", "qwen3vlmoe", "qwen4exp")
# Whether the engine in use knows an architecture that is not in the list above: set by the add-on to a function that
# reads the llama.dll of the engine in use in the same way (claw/engines.knows, engineupdate.py), so that a newer build
# of llama.cpp downloaded here lets a newer kind of model be offered without a newer VisionClaw. None: the list counts.
engineKnows = None


def knownArchitecture(name):
	"""Whether the engine in use can run a model of this architecture: one of the list, or one its llama.dll names."""
	if name in ENGINE_ARCHITECTURES:
		return True
	try:
		return bool(engineKnows is not None and engineKnows(name))
	except Exception:
		return False
# Architectures whose models have their own thinking, switched on and off like Qwen3.5's. Of qwen3moe, a model without
# Instruct or Coder in its name is one of these too (Qwen3 30B A3B); one with them never thinks.
_THINKING_ARCHITECTURES = ("qwen35moe",)
# A Qwen mixture of experts: Qwen<version>[-<kind>...]-<total>B-A<active>B[-Instruct[-<date>]], for huihui-ai's
# abliteration with Huihui- before it and -abliterated after it. A model that always thinks ("-Thinking") is left out:
# VisionClaw asks most of its small questions with thinking off, and such a model cannot answer them so.
_MOE_NAME = re.compile(
	r"^(?P<huihui>Huihui-)?(?P<base>Qwen\d+(?:\.\d+)?(?:-[A-Za-z]+)*-(?P<total>\d+(?:\.\d+)?)B-A(?P<active>\d+(?:\.\d+)?)B"
	r"(?:-Instruct(?:-\d{4})?)?)(?P<abl>-abliterated(?:-v\d+)?)?-GGUF$")
# A dense Qwen model of any generation (the owner, 2026-12-06: "qwen 3 models, qwen 4 models, future qwen 5, 6, 7, 8, 9, 10,
# etcetera"): Qwen<version>[-VL|-Coder]-<size>B[-Instruct[-<date>]], the same for huihui-ai's abliteration. Only those
# kinds: an embedding model, a reranker, a base model or one that always thinks is no model to work the computer with.
_DENSE_NAME = re.compile(
	r"^(?P<huihui>Huihui-)?(?P<base>Qwen\d+(?:\.\d+)?(?:-(?:VL|Coder))?-(?P<total>\d+(?:\.\d+)?)B"
	r"(?:-Instruct(?:-\d{4})?)?)(?P<abl>-abliterated(?:-v\d+)?)?-GGUF$")
# The largest dense model the search offers: the everyday models are 9B or smaller (CLAUDE.md); a larger one found is
# named to the user (tooLarge) and not offered, and the owner decides about it.
DENSE_MAX_B = 9
# A dense model this small or smaller is small (like Qwen3.5 0.8B and 2B).
SMALL_MAX_B = 2
# A Gemma model of any generation, instruction-tuned (-it): gemma-<generation>-<size>-it, where the size is E<n>B (a model
# that works like an n-billion one and holds more, Gemma 4 E4B: 7.5 billion in all, read from its GGUF), <n>B or <n>M,
# or <total>B-A<active>B for a mixture of experts; for huihui-ai's abliteration Huihui- before it and -abliterated after
# it. A base model (no -it), a QAT conversion, a model others fine-tuned and mradermacher's i1 files are left out. Read
# from Hugging Face's lists on 2026-12-06 ("unsloth/gemma-4-E2B-it-GGUF", "unsloth/gemma-4-12b-it-GGUF",
# "mradermacher/Huihui-gemma-4-E2B-it-abliterated-v2-GGUF"); no generation number is the last one.
_GEMMA_NAME = re.compile(
	r"^(?P<huihui>Huihui-)?(?P<base>gemma-(?P<gen>\d+(?:\.\d+)?[a-z]?)-(?:E(?P<eff>\d+(?:\.\d+)?)B|(?P<total>\d+(?:\.\d+)?)"
	r"(?P<unit>[BbMm])(?:-A(?P<active>\d+(?:\.\d+)?)B)?)-it)(?P<abl>-abliterated(?:-v\d+)?)?-GGUF$")
# The publishers of each other family's models (OTHER_FAMILIES): only Unsloth publishes Gemma's own models here, and only
# mradermacher their abliterations (ABLITERATED_PUBLISHERS).
FAMILY_PUBLISHERS = {GEMMA: ("unsloth",)}
# Whose models an other family's are, for the conversion check (a model's base_model).
FAMILY_MAKERS = {GEMMA: "google"}
_F16 = re.compile(r"(^|[-_.])f16([-.]|$)")
_FOLDER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,40}$")
_REVISION = re.compile(r"^[0-9a-f]{40}$")


class NeedsNewer(Exception):
	"""A found model of an architecture the bundled engine does not know."""


class TooLarge(Exception):
	"""A found dense model whose own file says it is larger than DENSE_MAX_B, though its name did not: its name in words."""


def moeName(repo):
	"""(the key a found model is known by, its name in words, billions in all, billions at a time, abliterated) of a
	repository that holds a Qwen mixture of experts as GGUF files, or None. The Qwen team and Unsloth publish standard
	models only, mradermacher abliterated ones of huihui-ai only."""
	owner, _sep, name = str(repo or "").partition("/")
	found = _MOE_NAME.match(name)
	if not found:
		return None
	abliterated = bool(found.group("abl"))
	if owner in PUBLISHERS:
		if abliterated or found.group("huihui"):
			return None
	elif owner not in ABLITERATED_PUBLISHERS or not (abliterated and found.group("huihui")):
		return None
	total, active, base = float(found.group("total")), float(found.group("active")), found.group("base")
	if total > MOE_MAX_TOTAL_B or active >= total:
		return None
	head, _sep, rest = base.partition(f"-{found.group('total')}B-")
	words = f"{head} {found.group('total')}B {rest.replace('-', ' ')}" + (" abliterated" if abliterated else "")
	return base.lower() + ("-abliterated" if abliterated else ""), words, total, active, abliterated


def denseName(repo):
	"""(the key a found model is known by, its name in words, billions of parameters, abliterated) of a repository that
	holds a dense Qwen model of any generation as GGUF files, or None. The same publishers as moeName."""
	owner, _sep, name = str(repo or "").partition("/")
	found = _DENSE_NAME.match(name)
	if not found:
		return None
	abliterated = bool(found.group("abl"))
	if owner in PUBLISHERS:
		if abliterated or found.group("huihui"):
			return None
	elif owner not in ABLITERATED_PUBLISHERS or not (abliterated and found.group("huihui")):
		return None
	total, base = float(found.group("total")), found.group("base")
	if total <= 0:
		return None
	head, _sep, rest = base.partition(f"-{found.group('total')}B")
	words = " ".join(part for part in (head, f"{found.group('total')}B", rest.strip("-").replace("-", " ")) if part)
	return base.lower() + ("-abliterated" if abliterated else ""), words + (" abliterated" if abliterated else ""), total, abliterated


def gemmaName(repo):
	"""(key, name in words, billions, billions at a time or None, abliterated, mixture of experts) of a repository that
	holds a Gemma model of any generation as GGUF files, or None. For a model named E<n>B the billions are the n of its
	name; its file says how many it holds in all (foundEntries). Unsloth publishes the standard models, mradermacher
	huihui-ai's abliterated ones."""
	owner, _sep, name = str(repo or "").partition("/")
	found = _GEMMA_NAME.match(name)
	if not found:
		return None
	abliterated = bool(found.group("abl"))
	if owner in FAMILY_PUBLISHERS[GEMMA]:
		if abliterated or found.group("huihui"):
			return None
	elif owner not in ABLITERATED_PUBLISHERS or not (abliterated and found.group("huihui")):
		return None
	gen = found.group("gen")
	if found.group("eff"):
		total, active, size = float(found.group("eff")), None, f"E{found.group('eff')}B"
	else:
		total = float(found.group("total")) / (1000 if found.group("unit") in "Mm" else 1)
		active = float(found.group("active")) if found.group("active") else None
		size = f"{found.group('total')}{found.group('unit').upper()}" + (f" A{found.group('active')}B" if active else "")
		if active is not None and (total > MOE_MAX_TOTAL_B or active >= total):
			return None
	if total <= 0:
		return None
	words = f"Gemma {gen} {size}" + (" abliterated" if abliterated else "")
	return found.group("base").lower() + ("-abliterated" if abliterated else ""), words, total, active, abliterated, active is not None


# An abliteration made into Unsloth's dynamic quants by one of DYNAMIC_ABLITERATED_PUBLISHERS: [Huihui-]<a Qwen or Gemma
# model's name>[-UD-<quant>][-Unsloth]-abliterated|-ablit[-v<n>]-GGUF, read on Hugging Face on 2026-12-15
# ("gbuzhf/Qwen4-35B-A3B-UD-Q4_K_XL-abliterated-GGUF", "Qwara/Qwen4-35B-A3B-Unsloth-abliterated-GGUF",
# "groxaxo/Huihui-gemma-4-31B-it-abliterated-v2-GGUF"). The model's name is read as moeName, denseName and gemmaName read it.
_BY_OTHERS_NAME = re.compile(
	r"^(?P<huihui>Huihui-)?(?P<model>[A-Za-z0-9.-]+?)(?:-UD-[A-Z0-9_]+)?(?:-Unsloth)?-(?:abliterated|ablit)(?:-v\d+)?-GGUF$")


def abliteratedByName(repo):
	"""(key, name in words, billions in all, billions at a time or None, True, mixture of experts, family) of a repository of
	one of DYNAMIC_ABLITERATED_PUBLISHERS that holds an abliterated Qwen or Gemma model in Unsloth's dynamic quants, or None.
	The key and the name say whose abliteration it is: qwen4-35b-a3b-abliterated-gbuzhf, "Qwen4 35B A3B abliterated by
	gbuzhf"."""
	owner, _sep, name = str(repo or "").partition("/")
	found = _BY_OTHERS_NAME.match(name)
	if owner not in DYNAMIC_ABLITERATED_PUBLISHERS or not found:
		return None
	model = f"unsloth/{found.group('model')}-GGUF"
	named = moeName(model)
	if named is not None:
		key, words, total, active, _ab = named
		read = (key, words, total, active, True, None)
	elif denseName(model) is not None:
		key, words, total, _ab = denseName(model)
		read = (key, words, total, None, False, None)
	elif gemmaName(model) is not None:
		key, words, total, active, _ab, moe = gemmaName(model)
		read = (key, words, total, active, moe, GEMMA)
	else:
		return None
	key, words, total, active, moe, family = read
	return f"{key}-abliterated-{owner.lower()}", f"{words} abliterated by {owner}", total, active, True, moe, family


def foundName(repo):
	"""(key, name in words, billions in all, billions at a time or None, abliterated, mixture of experts, family) of a
	repository that holds a Qwen model of any generation, a mixture of experts or a dense one, or a Gemma model of any
	generation, or None. family is None for Qwen, GEMMA for Gemma."""
	named = moeName(repo)
	if named is not None:
		return named + (True, None)
	named = denseName(repo)
	if named is not None:
		key, words, total, abliterated = named
		return key, words, total, None, abliterated, False, None
	named = gemmaName(repo)
	if named is not None:
		return named + (GEMMA,)
	return abliteratedByName(repo)


def _ggufFiles(info, repo, rev):
	"""The GGUF files of a repository, at its top or in one folder of it, as {path in the repository: file entry}, only
	those with a size and a SHA-256. A file is stored under its own name, whatever folder it was read from."""
	found = {}
	for s in info.get("siblings") or ():
		path = s.get("rfilename") if isinstance(s, dict) else None
		lfs = s.get("lfs") if isinstance(s, dict) else None
		if not isinstance(path, str) or not isinstance(lfs, dict) or path.count("/") > 1:
			continue
		folder, _sep, name = path.rpartition("/")
		if not _FILE_NAME.match(name) or (folder and not _FOLDER.match(folder)):
			continue
		size, sha = lfs.get("size", s.get("size")), lfs.get("sha256")
		if isinstance(size, int) and not isinstance(size, bool) and isinstance(sha, str) and _SHA256.match(sha):
			found[path] = _file(repo, rev, name, size, sha, folder=folder)
	return found


def _quantFile(files, quant):
	"""The files of a quant, as a list: its plain file before Unsloth's dynamic one, and one file before a model split
	into parts, which is taken only with every part of it, in order (_wholeModel)."""
	single, split = [], {}
	for path, f in files.items():
		if not _namesQuant(f["name"], quant) or "mmproj" in f["name"].lower():
			continue
		part = _PART.match(f["name"])
		if part is None:
			single.append(path)
		else:
			split.setdefault((path.rpartition("/")[0], part.group("head"), part.group("of")), []).append(path)
	choices = [(False, "UD-" in p.upper(), len(p), p, [files[p]]) for p in single]
	for (_folder, head, _of), paths in split.items():
		parts = [files[p] for p in sorted(paths, key=lambda p: files[p]["name"])]
		if _wholeModel([f["name"] for f in parts]):
			choices.append((True, "UD-" in head.upper(), len(head), head, parts))
	if not choices:
		raise ValueError(f"it has no {quant} file, or not every part of one")
	return min(choices, key=lambda c: c[:4])[4]


def foundEntries(info, today):
	"""The entries of one found repository (its facts from HF_REPO), each checked by checkEntry: a model that sees
	pictures as a vision entry and an entry "used for coding" of the same file, a model of text as a coder entry; each in
	Q4_K_M and Q6_K. Raises ValueError where it may not be offered, NeedsNewer where the engine does not know it."""
	_need(isinstance(info, dict), "the facts are not a repository's")
	repo, rev = info.get("id"), info.get("sha")
	named = foundName(repo)
	_need(named is not None, "it is no Qwen or Gemma model of a known publisher")
	key, words, total, active, abliterated, moe, family = named
	byOthers = repo.split("/")[0] in DYNAMIC_ABLITERATED_PUBLISHERS
	_need(moe or total <= DENSE_MAX_B, f"it is larger than {DENSE_MAX_B}B")
	_need(isinstance(rev, str) and _REVISION.match(rev) is not None, "it has no revision")
	card = info.get("cardData") if isinstance(info.get("cardData"), dict) else {}
	licence = card.get("license")
	_need(licence == "apache-2.0" or licence == ["apache-2.0"], "its licence is not Apache 2.0")
	bases = card.get("base_model")
	bases = [b.lower() for b in ([bases] if isinstance(bases, str) else bases if isinstance(bases, list) else []) if isinstance(b, str)]
	if byOthers:
		# An abliteration of the maker's own model: made from Unsloth's conversion of it, from the model itself, or from
		# huihui-ai's abliteration of it; never of a model others made from it.
		model = key[:-len(f"-abliterated-{repo.split('/')[0].lower()}")]
		maker = FAMILY_MAKERS.get(family, "qwen")
		_need(any(b in (f"unsloth/{model}-gguf", f"{maker}/{model}") or b.startswith(f"huihui-ai/huihui-{model}-abliterated")
			for b in bases), "it is not an abliteration of its maker's own model")
	elif abliterated:
		_need(any(b.startswith("huihui-ai/") for b in bases), "it is not huihui-ai's abliteration")
	elif family is not None:
		# Unsloth's conversion of the maker's own model (Google's, for Gemma), never of a model others made from one.
		_need(f"{FAMILY_MAKERS[family]}/{key}" in bases, "it is not a conversion of its maker's own model")
	elif not repo.startswith("Qwen/"):
		# Unsloth's conversion of the Qwen team's own model, never of a model others made from one (a pruned one, say).
		_need(f"qwen/{key}" in bases, "it is not a conversion of the Qwen team's own model")
	gguf = info.get("gguf") if isinstance(info.get("gguf"), dict) else {}
	# A Gemma model named E<n>B holds more than n billion parameters: its own file says how many (gguf "total", read on
	# Hugging Face's API on 2026-12-06: Gemma 4 E4B 7,518,069,290). Above the everyday models' 9B it is named, not offered.
	inAll = gguf.get("total")
	if not moe and isinstance(inAll, int) and not isinstance(inAll, bool) and inAll > DENSE_MAX_B * 10 ** 9:
		raise TooLarge(words)
	if not knownArchitecture(gguf.get("architecture")):
		raise NeedsNewer(str(gguf.get("architecture")))
	files = _ggufFiles(info, repo, rev)
	if byOthers:
		return _byOthersEntries(info, files, named, today)
	four, six = _quantFile(files, Q4), _quantFile(files, Q6)
	# The projector at the top of the repository before one in a folder.
	projectors = sorted((n for n in files if "mmproj" in n.lower() and _F16.search(files[n]["name"].lower())),
		key=lambda n: ("/" in n, n))
	# A Qwen model thinks unless it is an Instruct or a Coder model: Qwen3, Qwen3.5 and Qwen4 switch their thinking on and
	# off (an architecture of a newer generation is taken to do the same; VisionClaw then switches it off for its small
	# questions), and Qwen3's Instruct models never think.
	thinking = gguf["architecture"] in _THINKING_ARCHITECTURES or ("instruct" not in key and "coder" not in key)
	# Gemma 4 switches its thinking on and off (the built-in entries); a newer generation is taken to do the same.
	thinking = thinking or family == GEMMA
	if moe:
		common = {"quant": Q4, "dir": key, "small": False, "moe": True, "activeB": active, "totalB": total,
			"thinking": thinking, "licence": LICENCE, "source": repo, "found": today}
		spare = 1.5
	else:
		common = {"quant": Q4, "dir": key, "small": total <= SMALL_MAX_B, "thinking": thinking, "licence": LICENCE,
			"source": repo, "found": today}
		spare = 1.0
	if abliterated:
		common["abliterated"] = True
	if family is not None:
		common["family"] = family
	gb = sum(f["size"] for f in four) / 2 ** 30
	# Unsloth's dynamic quants of the same model, where every file of one is there (docs/PLAN-unsloth.md); a quant that is
	# not there whole is left out, as the abliterated conversions have none.
	dynamic = []
	if repo.split("/")[0] in PUBLISHERS:
		for quant in DYNAMIC:
			try:
				dynamic.append((quant, _quantFile(files, quant)))
			except ValueError:
				continue
	made = []
	if projectors:
		projector = dict(files[projectors[0]], kind="mmproj")
		vision = dict(common, id=key, role=VISION, name=words, maxContext=16384, files=four + [projector],
			memoryGb=round(gb + projector["size"] / 2 ** 30 + spare, 1))
		coder = dict(common, id=f"{key}-coder", role=CODER, name=f"{words}, used for coding", maxContext=32768,
			files=list(four), memoryGb=round(gb + spare, 1))
		made += [vision, _inQuant(vision, Q6, six), coder, _inQuant(coder, Q6, six)]
		made += [_inQuant(entry, quant, found) for entry in (vision, coder) for quant, found in dynamic]
	else:
		coder = dict(common, id=key, role=CODER, name=words, maxContext=32768, files=list(four), memoryGb=round(gb + spare, 1))
		made += [coder, _inQuant(coder, Q6, six)]
		made += [_inQuant(coder, quant, found) for quant, found in dynamic]
	return [checkEntry(entry) for entry in made]


def _byOthersEntries(info, files, named, today):
	"""The entries of an abliteration one of DYNAMIC_ABLITERATED_PUBLISHERS made into Unsloth's dynamic quants (foundEntries
	read and checked its facts): every quant of QUANTS of which every file is there and named as abliterated, at least one;
	a model that sees pictures (a projector in F16) for both jobs, else for coding."""
	repo, gguf = info["id"], info.get("gguf") if isinstance(info.get("gguf"), dict) else {}
	key, words, total, active, _abliterated, moe, family = named
	files = {path: f for path, f in files.items() if "mmproj" in f["name"].lower() or "ablit" in f["name"].lower()}
	quants = []
	for quant in QUANTS:
		try:
			quants.append((quant, _quantFile(files, quant)))
		except ValueError:
			continue
	_need(quants, "it has no quant VisionClaw offers")
	quants.sort(key=lambda found: found[0] != Q4)
	# The base each quant is made from: its Q4_K_M where there is one, else its first quant (no entry under the name Q4_K_M).
	first = dict(quants).get(Q4) or quants[0][1]
	projectors = sorted((n for n in files if "mmproj" in n.lower() and _F16.search(files[n]["name"].lower())),
		key=lambda n: ("/" in n, n))
	thinking = (gguf.get("architecture") in _THINKING_ARCHITECTURES or family == GEMMA
		or ("instruct" not in key and "coder" not in key))
	common = {"quant": Q4, "dir": key, "small": not moe and total <= SMALL_MAX_B, "thinking": thinking, "licence": LICENCE,
		"source": repo, "found": today, "abliterated": True}
	if moe:
		common.update(moe=True, activeB=active, totalB=total)
	if family is not None:
		common["family"] = family
	gb, spare = sum(f["size"] for f in first) / 2 ** 30, 1.5 if moe else 1.0
	bases = []
	if projectors:
		projector = dict(files[projectors[0]], kind="mmproj")
		bases.append(dict(common, id=key, role=VISION, name=words, maxContext=16384, files=first + [projector],
			memoryGb=round(gb + projector["size"] / 2 ** 30 + spare, 1)))
		bases.append(dict(common, id=f"{key}-coder", role=CODER, name=f"{words}, used for coding", maxContext=32768,
			files=list(first), memoryGb=round(gb + spare, 1)))
	else:
		bases.append(dict(common, id=key, role=CODER, name=words, maxContext=32768, files=list(first),
			memoryGb=round(gb + spare, 1)))
	# The first quant is the base each other is made from; it is an entry of its own only where it is Q4_K_M.
	made = [base if quant == Q4 else _inQuant(base, quant, found) for base in bases for quant, found in quants]
	return [checkEntry(entry) for entry in made]


def unslothRepo(source):
	"""Unsloth's repository of the same model as a found model's own (source): its own where it is Unsloth's, else Unsloth's
	of the same name (Qwen/Qwen3-8B-GGUF is unsloth/Qwen3-8B-GGUF), or None for a publisher of whom Unsloth converts nothing
	(mradermacher's abliterations)."""
	owner, _sep, name = str(source or "").partition("/")
	if owner == "unsloth" and name:
		return source
	if owner == "Qwen" and name:
		return f"unsloth/{name}"
	return None


def _daysBetween(before, after):
	"""How many days lie between two days written YYYY-MM-DD, or None where one is no such day."""
	try:
		return round((time.mktime(time.strptime(after, "%Y-%m-%d")) - time.mktime(time.strptime(before, "%Y-%m-%d"))) / 86400)
	except (TypeError, ValueError, OverflowError):
		return None


def withoutDynamic(known, checked=None, today=None):
	"""The models offered only as found ones (not built in, not abliterated) of which no entry is in one of Unsloth's dynamic
	quants, the most recently found first, as [(key, Unsloth's repository of the model, its entries)]. A model found before
	VisionClaw read dynamic quants (1.24.0), or found on the Qwen team's own page, which publishes none, is one. A model read
	for them on a day of checked ({key: day}) fewer than DYNAMIC_AGAIN_DAYS ago is left out."""
	today = today or time.strftime("%Y-%m-%d")
	checked = checked if isinstance(checked, dict) else {}
	byFolder = {}
	for entry in known:
		if isinstance(entry, dict) and entry.get("dir"):
			byFolder.setdefault(entry["dir"], []).append(entry)
	stale = []
	for key, entries in byFolder.items():
		if not all(isFound(e) for e in entries) or any(isAbliterated(e) or isDynamic(e) for e in entries):
			continue
		repo = unslothRepo(entries[0].get("source"))
		if repo is None or any(e.get("source") not in (entries[0].get("source"), repo) for e in entries):
			continue
		days = _daysBetween(checked.get(key), today)
		if days is not None and 0 <= days < DYNAMIC_AGAIN_DAYS:
			continue
		stale.append((max(e["found"] for e in entries), key, repo, entries))
	stale.sort(key=lambda s: s[0], reverse=True)
	return [(key, repo, entries) for _day, key, repo, entries in stale]


def dynamicEntries(own, info, today):
	"""Unsloth's dynamic quants of a model offered without them (own: its entries), from the facts of Unsloth's repository of
	the same model (info), with every check a found model has (foundEntries: the publisher, the licence, a conversion of the
	maker's own model, the architecture, every file whole). Only for the roles the model has here. Where that repository is
	the model's own, a dynamic quant keeps the projector of the model's own entries, a file of the same name that may be on
	this computer already. Raises what foundEntries raises, and ValueError where the facts are of another model."""
	made = foundEntries(info, today)
	key = own[0]["dir"]
	_need(all(entry["dir"] == key for entry in made), "it is another model")
	roles = {entry["role"] for entry in own}
	sameRepo = all(entry.get("source") == info.get("id") for entry in own)
	projectors = {f["name"]: f for entry in own for f in entry["files"] if f["kind"] == "mmproj"} if sameRepo else {}
	added = []
	for entry in made:
		if not isDynamic(entry) or entry["role"] not in roles:
			continue
		files = [dict(projectors[f["name"]]) if f["kind"] == "mmproj" and f["name"] in projectors else f for f in entry["files"]]
		added.append(checkEntry(dict(entry, files=files)))
	return added


def keepFound(entries):
	"""The found entries to keep on the disk: every entry of the MAX_FOUND_MODELS models found or added to most recently (the
	last in the list), each model whole, in the order they came, and at most MAX_FOUND."""
	newest = []
	for entry in reversed(entries):
		folder = entry.get("dir") if isinstance(entry, dict) else None
		if folder and folder not in newest:
			newest.append(folder)
	kept = set(newest[:MAX_FOUND_MODELS])
	return [entry for entry in entries if isinstance(entry, dict) and entry.get("dir") in kept][-MAX_FOUND:]


def standardOf(entries, entry):
	"""The entry of the model an abliterated model was made from, for the same role, among entries (any quant of it), or
	None: Qwen3.5 9B for Qwen3.5 9B abliterated, Qwen4 35B A3B for Qwen4 35B A3B abliterated by gbuzhf."""
	found = re.match(r"^(?P<folder>.+)-abliterated(?:-[a-z0-9]+)?$", str(entry.get("dir", ""))) if isAbliterated(entry) else None
	if found is None:
		return None
	folder = found.group("folder")
	return next((e for e in entries if e is not None and e["dir"] == folder and e["role"] == entry["role"]
		and not isAbliterated(e)), None)


def _notThere(error):
	"""Whether a page Hugging Face was asked for is not there (it answers so for a repository that does not exist), not merely
	out of reach for a moment."""
	return getattr(error, "code", None) in (401, 404)


def findMoe(fetch, known, today=None, checked=None):
	"""Look on Hugging Face's own lists (HF_LISTINGS) for Qwen models of any generation not offered yet, mixtures of experts
	and dense ones, newest first, the Qwen team's own conversion before Unsloth's, and read at most HF_MAX_REPOS of them.
	Only ever called when the user asked and said yes. fetch(url) returns Python data. known: the entries offered now.
	Then Unsloth's dynamic quants of models offered without them (withoutDynamic; checked: {key: the day each was last read
	for them}), at most HF_MAX_DYNAMIC repositories more.
	Returns a dictionary: entries (the new entries), names (their models, once each), tooNew (how many need a newer
	engine), tooLarge (the names of dense models larger than DENSE_MAX_B, which are not read and not offered), refused (how
	many could not be offered, with why in reasons), more (whether there were more than could be read this time), read
	(the addresses), dynamic (the names of models offered before that now have Unsloth's dynamic quants too), checked
	({key: today} of every model read for them, whatever was found). Raises OSError if Hugging Face cannot be reached,
	ValueError if a list cannot be read."""
	today = today or time.strftime("%Y-%m-%d")
	known = list(known)
	knownKeys = {named[0] for named in (foundName(e.get("source")) for e in known) if named}
	knownIds = {e.get("id") for e in known}
	candidates, read, tooLarge = {}, [], []
	for order, (_publisher, url) in enumerate(HF_LISTINGS):
		read.append(url)
		listing = fetch(url)
		_need(isinstance(listing, list), "Hugging Face's list is not in a form VisionClaw can read.")
		for item in listing[:200]:
			repo = item.get("id") if isinstance(item, dict) else None
			named = foundName(repo)
			if named is None or named[0] in knownKeys or named[0] in knownIds:
				continue
			if not named[5] and named[2] > DENSE_MAX_B:
				if named[1] not in tooLarge:
					tooLarge.append(named[1])
				continue
			when = item.get("createdAt") if isinstance(item.get("createdAt"), str) else ""
			candidates.setdefault(named[0], []).append((order, when, repo))
	keys = sorted(candidates, key=lambda k: max(when for _o, when, _r in candidates[k]), reverse=True)
	entries, names, tooNew, refused, reasons, reads, more = [], [], 0, 0, [], 0, False
	for key in keys:
		if reads >= HF_MAX_REPOS:
			more = True
			break
		done = False
		for _order, _when, repo in sorted(candidates[key]):
			if reads >= HF_MAX_REPOS:
				more = True
				break
			reads += 1
			url = HF_REPO.format(repo=repo)
			read.append(url)
			try:
				made = foundEntries(fetch(url), today)
			except NeedsNewer:
				tooNew += 1
				done = True
				break
			except TooLarge as e:
				if str(e) not in tooLarge:
					tooLarge.append(str(e))
				done = True
				break
			except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
				reasons.append(f"{repo}: {e}")
				continue
			if not _fits(made[0], CATALOG + known + entries):
				reasons.append(f"{repo}: a file of the same name is another file")
				continue
			entries += made
			names.append(modelName(made[0]))
			done = True
			break
		if not done and not more:
			refused += 1
	# Unsloth's dynamic quants of models offered without them: found before 1.24.0, or on the Qwen team's own page, which
	# publishes none (docs/PLAN-unsloth.md); a model found just now on the Qwen team's page is one too.
	dynamicNames, checkedNow, dynamicReads = [], {}, 0
	for key, repo, own in withoutDynamic(known + entries, checked, today):
		if dynamicReads >= HF_MAX_DYNAMIC:
			more = True
			break
		dynamicReads += 1
		url = HF_REPO.format(repo=repo)
		read.append(url)
		try:
			facts = fetch(url)
		except OSError as e:
			reasons.append(f"{repo}: {e}")
			if _notThere(e):
				checkedNow[key] = today
			continue
		checkedNow[key] = today
		try:
			added = dynamicEntries(own, facts, today)
		except (NeedsNewer, TooLarge, ValueError, KeyError, TypeError, AttributeError) as e:
			reasons.append(f"{repo}: no dynamic quants offered: {e}")
			continue
		kept = [entry for entry in added if _fits(entry, CATALOG + known + entries)]
		if len(kept) < len(added):
			reasons.append(f"{repo}: a file of the same name is another file")
		if kept:
			entries += kept
			dynamicNames.append(modelName(own[0]).partition(", ")[0])
	return {"entries": entries, "names": names, "tooNew": tooNew, "tooLarge": tooLarge, "refused": refused,
		"reasons": reasons, "more": more, "read": read, "dynamic": dynamicNames, "checked": checkedNow}


def readFound(raw, known):
	"""The found entries kept on the disk, checked again like fresh ones: each must pass checkEntry, say the day it was
	found, and not be offered already."""
	entries, ids = [], {e["id"] for e in known}
	for item in raw if isinstance(raw, list) else ():
		try:
			entry = checkEntry(item)
		except ValueError:
			continue
		if entry.get("found") and entry["id"] not in ids and len(entries) < MAX_FOUND and _fits(entry, list(known) + entries):
			ids.add(entry["id"])
			entries.append(entry)
	return entries


# Models in Janas's own format (.jns), run by the Janas-LLM engine and by no other (docs/PLAN-janas-lookatmyquant.md, J4).
# The owner said yes on 2026-12-21 to files of prabanta-dev alone, to the two builds quantized with LookAtMyQuant, marked as
# not measured and never suggested, and to no Q4_K_M in this format. They read text only: a picture goes to a model in
# llama.cpp (claw/runtime.py). Built in and nowhere else: not in models.json, and no fetched list can add one (checkEntry).
JANAS = "janas"
JANAS_PUBLISHERS = ("prabanta-dev",)
_JNS_NAME = re.compile(r"^[a-z0-9][a-z0-9._-]{1,100}\.jns$")
# What each build holds in memory by its makers' page, in GB, with about 1 GB for the block and the work; and how much of it
# are the experts, whose share in memory VisionClaw limits (claw/janas.py, cacheGb).
_JNS_MEMORY = {"14.7 GB": (15.9, 12.3), "19.1 GB": (20.3, 16.7)}


def _jnsEntries():
	repo, rev = janasbuilds.REPO, janasbuilds.REVISION
	block = _file(repo, rev, *janasbuilds.BLOCK, kind="block")
	made = []
	for build, facts in janasbuilds.BUILDS.items():
		memory, experts = _JNS_MEMORY[build]
		ident = "qwen4-35b-a3b-lamq-" + quantSuffix(build)
		common = {
			"quant": build, "dir": "qwen4-35b-a3b-lamq-jns", "small": False, "thinking": True, "moe": True,
			"activeB": 3.0, "totalB": 56.4, "memoryGb": memory, "expertsGb": experts, "maxContext": 32768, "licence": LICENCE,
			"source": repo, "engine": JANAS, "files": [_file(repo, rev, *facts), block]}
		made.append(dict(common, id=ident, role=VISION, name="Qwen4 35B A3B by LookAtMyQuant"))
		made.append(dict(common, id=ident + "-coder", role=CODER, name="Qwen4 35B A3B by LookAtMyQuant, used for coding"))
	return made


def isJns(entry):
	"""Whether a model is in Janas's own format, which only the Janas-LLM engine reads, and reads text only."""
	return bool(entry) and entry.get("engine") == JANAS


# How much of a mixture of experts' model files that stay in memory are the experts, where the file was not read yet: 20.4 of
# 23.0 GB in Qwen4 35B A3B UD-Q4_K_XL, read in its file (gguf.expertBytes) on 2026-12-21.
EXPERTS_SHARE = 0.89


def expertsGb(entry, expertBytes=None):
	"""(GB of experts, GB of everything else that stays in memory) of a mixture of experts, without its picture file: what
	Janas-LLM keeps as much of in memory as it is given room for. expertBytes: gguf.expertBytes of its file, where read."""
	if entry.get("expertsGb"):
		return entry["expertsGb"], max(0.0, entry["memoryGb"] - entry["expertsGb"])
	whole = _inMemory(entry["files"], "model") / 2 ** 30
	experts = min(whole, expertBytes / 2 ** 30) if expertBytes else whole * EXPERTS_SHARE
	return experts, whole - experts


JNS = _jnsEntries()


# The larger model for hard cases, chosen for planning as well (the owner, 2026-12-22: "visionclaw is not letting me choose qwen
# 3 14b as a vision model"). It reads text only, so while it plans, a picture goes to a model that sees (claw/runtime.py, eyes), as
# with a model in Janas-LLM. The same files as its entry for coding: chosen for both jobs it is loaded once. Not measured for
# planning, never suggested, never used unless the user chose it, and not in models.json, whose readers want a projector.
PLANNER = "-planner"


def _plannerEntries():
	return [dict(entry, id=baseId(entry) + PLANNER + entry["id"][len(baseId(entry)):], role=VISION, planner=True, name=f"{entry['name']}, used for planning")
		for entry in CATALOG if isEdge(entry)]


def isPlanner(entry):
	"""Whether this is a model that reads text only, offered for planning beside a model that sees pictures."""
	return bool(entry) and entry.get("planner") is True


PLANNERS = _plannerEntries()


def withJns():
	"""The built-in models with those in Janas's own format, each right after Qwen4 35B A3B and its abliterations."""
	last = {role: max((i for i, e in enumerate(CATALOG) if e["role"] == role and e["dir"].startswith("qwen4-35b-a3b")),
		default=len(CATALOG) - 1) for role in (VISION, CODER)}
	return [one for i, e in enumerate(CATALOG) for one in [e] + [j for j in JNS if last[j["role"]] == i]]


def _checkJns(raw):
	"""A model in Janas's own format, only as it is built in, with every file from the one publisher the owner said yes to,
	at a pinned revision, with its size and SHA-256. Raises ValueError."""
	_need(any(raw == entry for entry in JNS), "a model in Janas's own format is only offered built in")
	_need(raw["source"].split("/")[0] in JANAS_PUBLISHERS, "the publisher is not known")
	for f in raw["files"]:
		found = _FILE_URL.match(f["url"])
		_need(_JNS_NAME.match(f["name"]) and found is not None and f"{found.group(1)}/{found.group(2)}" == raw["source"]
			and found.group(4) == f["name"], "a file's address does not fit the entry")
		_need(50 * 2 ** 20 <= f["size"] <= 40 * 2 ** 30 and _SHA256.match(f["sha256"]), "a file's size or SHA-256 is not allowed")
	return dict(raw)


def publishedList():
	"""The list as it is published on VisionClaw's page: every built-in model, so that an older VisionClaw is
	offered the models a newer one has built in. models.json in the repository must be exactly this. A mixture of experts
	and an abliterated model need MOE_VERSION: an older VisionClaw says that it needs a newer one, instead of offering a
	model it knows nothing about (an older one refuses mradermacher anyway). A model in parts needs PARTS_VERSION."""
	def needs(entry):
		if len([f for f in entry["files"] if f["kind"] == "model"]) > 1:
			return {"minVersion": PARTS_VERSION}
		return {"minVersion": MOE_VERSION} if isMoe(entry) or isAbliterated(entry) else {}
	# Unsloth's dynamic quants are left out: an older VisionClaw cannot read a quant named UD-... and would count it as
	# refused; this version has them built in. So are the abliterations of DYNAMIC_ABLITERATED_PUBLISHERS, whom an older
	# VisionClaw does not know.
	return {"format": LIST_FORMAT, "updated": LIST_UPDATED, "models": [
		dict(entry, **needs(entry)) for entry in CATALOG if not isOtherFamily(entry) and not isDynamic(entry)
		and not byOthers(entry)]}


def byOthers(entry):
	"""The publisher of an abliteration made into Unsloth's dynamic quants by one of DYNAMIC_ABLITERATED_PUBLISHERS (gbuzhf,
	Qwara, groxaxo), or "": an entry whose weights are that publisher's."""
	owner = str((entry or {}).get("source") or "").split("/")[0]
	return owner if isAbliterated(entry) and owner in DYNAMIC_ABLITERATED_PUBLISHERS else ""


class Catalog:
	"""modelsDir holds one folder per downloaded model. visionMateDir is VisionMate's data folder, or None."""

	def __init__(self, modelsDir, visionMateDir=None):
		self.modelsDir = modelsDir
		self._visionMateDir = visionMateDir
		self._offered = None

	def _listPath(self):
		return os.path.join(self.modelsDir, "offered.json")

	def _saved(self):
		try:
			with open(self._listPath(), encoding="utf-8") as f:
				saved = json.load(f)
			return saved if isinstance(saved, dict) else {}
		except (OSError, ValueError):
			return {}

	def _keep(self, saved):
		os.makedirs(self.modelsDir, exist_ok=True)
		with safewrite.atomic(self._listPath(), encoding="utf-8") as f:
			json.dump(saved, f, indent=1)
		# What was just kept is read back and checked at once, and held from then on like a list read at the start.
		self._offered = None
		self.offered()

	def offered(self):
		"""The models from the list that was last fetched, then those found on Hugging Face's lists, beyond the
		built-in ones. What is saved is checked again each time it is read, like a fresh list."""
		if self._offered is None:
			listed = []
			saved = self._saved()
			try:
				listed = readList(saved, saved.get("forVersion", ""))[0]
			except (ValueError, AttributeError):
				pass
			self._offered = listed + readFound(saved.get("found"), CATALOG + listed)
		return self._offered

	def all(self):
		"""Every model that can be offered: the built-in ones, then those of the fetched list."""
		return withJns() + PLANNERS + self.offered()

	def look(self, version="", fetch=None):
		"""Fetch the list of offered models from VisionClaw's page and keep it. Only ever called when the user
		asked for it. fetch(url) returns the list as Python data. Returns a dictionary: new (the names of models
		not offered before), tooNew and refused (how many), updated (the list's date).
		Raises OSError if the page cannot be reached, ValueError if the list cannot be read."""
		if fetch is None:
			fetch = lambda url: net.fetchJson(url, limit=LIST_BYTES)  # noqa: E731
		data = fetch(LIST_URL)
		entries, tooNew, refused, updated = readList(data, version)
		before = {entry["id"] for entry in self.offered()}
		saved = self._saved()
		found = saved.get("found", [])
		self._keep({"format": LIST_FORMAT, "updated": updated, "forVersion": str(version), "models": entries,
			"found": found if isinstance(found, list) else [], "dynamicRead": self._dynamicRead(saved)})
		return {
			"new": [entry["name"] for entry in entries if entry["id"] not in before], "tooNew": tooNew,
			"refused": refused, "updated": updated,
		}

	def lookMoe(self, fetch=None, today=None):
		"""Look on Hugging Face's own lists for Qwen models of any generation not offered yet (findMoe), and keep what
		was found beside the fetched list. Only ever called when the user asked for it and said yes. Returns what
		findMoe returns. Raises OSError if Hugging Face cannot be reached, ValueError if a list cannot be read; then
		nothing is changed."""
		if fetch is None:
			lists = {url for _publisher, url in HF_LISTINGS}
			fetch = lambda url: net.fetchJson(url, limit=HF_LIST_BYTES if url in lists else HF_REPO_BYTES)  # noqa: E731
		saved = self._saved()
		read = self._dynamicRead(saved)
		result = findMoe(fetch, self.all(), today, read)
		if result["entries"] or result["checked"]:
			kept = saved.get("found") if isinstance(saved.get("found"), list) else []
			saved["found"] = keepFound(kept + result["entries"])
			read.update(result["checked"])
			# Only the days of models still kept: the list stays as small as what is offered.
			folders = {entry.get("dir") for entry in saved["found"] if isinstance(entry, dict)}
			saved["dynamicRead"] = {key: day for key, day in read.items() if key in folders}
			self._keep(saved)
		return result

	@staticmethod
	def _dynamicRead(saved):
		"""The days models offered without Unsloth's dynamic quants were last read for them, as kept: {key: YYYY-MM-DD}, only
		what is of that form."""
		read = saved.get("dynamicRead") if isinstance(saved, dict) else None
		return {key: day for key, day in (read.items() if isinstance(read, dict) else ())
			if isinstance(key, str) and isinstance(day, str) and _DAY.match(day)}

	def _visionMatePaths(self):
		if not self._visionMateDir:
			return None
		core = os.path.join(self._visionMateDir, "core.bin")
		vision = os.path.join(self._visionMateDir, "vision.bin")
		return (core, vision) if os.path.isfile(core) and os.path.isfile(vision) else None

	def entries(self, role=None):
		"""Every model that can be chosen, the ones to download first."""
		found = [e for e in self.all() if role in (None, e["role"])]
		if role in (None, VISION) and self._visionMatePaths():
			found.append(_VISIONMATE)
		return found

	def get(self, modelId):
		for entry in self.entries():
			if entry["id"] == modelId:
				return entry
		return None

	def _path(self, entry, f):
		return os.path.join(self.modelsDir, entry["dir"], f["name"])

	def _has(self, entry, f):
		try:
			return os.path.getsize(self._path(entry, f)) == f["size"]
		except OSError:
			return False

	def isInstalled(self, entry):
		if entry["id"] == VISIONMATE_ID:
			return self._visionMatePaths() is not None
		return all(self._has(entry, f) for f in entry["files"])

	def installed(self, role):
		return [e for e in self.entries(role) if self.isInstalled(e)]

	def selected(self, role, preferredId=None):
		"""The model to use for a role: the user's choice if it is installed, else the first installed one."""
		installed = self.installed(role)
		for entry in installed:
			if entry["id"] == preferredId:
				return entry
		# A model that needs an engine of its own, or that sees nothing, is never used unless the user chose it.
		installed = [entry for entry in installed if not isJns(entry) and not isPlanner(entry)]
		return installed[0] if installed else None

	def paths(self, entry):
		"""(model file, vision projector file or None)."""
		if entry["id"] == VISIONMATE_ID:
			return self._visionMatePaths()
		model = mmproj = None
		for f in entry["files"]:
			if f["kind"] == "mmproj":
				mmproj = self._path(entry, f)
			elif model is None:
				# A model in parts is started from its first part; the engine reads the others from the same folder.
				model = self._path(entry, f)
		return model, mmproj

	def checkedInputs(self, entry):
		"""What the projector file of this model on this computer says it has a part for (projectorInputs), read from the
		head of the file (claw/gguf.py); for an entry used for coding, the projector of the same model in the same folder.
		None where no projector of it is whole on the disk. Never raises."""
		try:
			if entry["id"] == VISIONMATE_ID:
				return None
			mates = [entry] + [e for e in self.all() if e.get("dir") == entry.get("dir") and e is not entry]
			for mate in mates:
				for f in mate["files"]:
					if f["kind"] == "mmproj" and self._has(mate, f):
						return projectorInputs(gguf.facts(self._path(mate, f)))
		except Exception:
			return None
		return None

	def allPaths(self, entry):
		"""Every file of an installed model on the disk: every part of its weights, and its projector."""
		if entry["id"] == VISIONMATE_ID:
			return [p for p in (self._visionMatePaths() or ()) if p]
		return [self._path(entry, f) for f in entry["files"]]

	def fileSize(self, entry):
		"""Bytes on disk of an installed model."""
		return sum(os.path.getsize(p) for p in self.allPaths(entry))

	def missingBytes(self, entry):
		"""How much is left to download, counting what an interrupted download already got."""
		left = 0
		for f in entry["files"]:
			if self._has(entry, f):
				continue
			try:
				left += max(0, f["size"] - os.path.getsize(self._path(entry, f) + ".part"))
			except OSError:
				left += f["size"]
		return left

	def download(self, entry, onProgress=None, cancel=None):
		"""Download what is missing of a model. Calls onProgress(doneBytes, totalBytes) over all its files.
		Raises net.Cancelled, OSError, or ValueError if a file arrives damaged."""
		os.makedirs(os.path.join(self.modelsDir, entry["dir"]), exist_ok=True)
		total = entrySize(entry)
		before = 0
		for f in entry["files"]:
			if not self._has(entry, f):
				def progress(done, _total, before=before):
					if onProgress is not None:
						onProgress(before + done, total)
				net.download(f["url"], self._path(entry, f), f["size"], f["sha256"], progress, cancel)
			before += f["size"]
			if onProgress is not None:
				onProgress(before, total)

	def _rows(self):
		"""The models that can be on the disk: one for each folder and quant, as dictionaries with key, dir,
		entries, own (the names of the files only this quant uses) and shared (the files every quant of the folder
		uses, such as the vision projector)."""
		everything = self.all()
		folders = []
		for entry in everything:
			if entry["dir"] not in folders:
				folders.append(entry["dir"])
		rows = []
		for folder in folders:
			groups = []
			for entry in everything:
				if entry["dir"] != folder:
					continue
				group = next((g for g in groups if g[0] == quantOf(entry)), None)
				if group is None:
					groups.append((quantOf(entry), [entry]))
				else:
					group[1].append(entry)
			names = [{f["name"] for e in members for f in e["files"]} for _q, members in groups]
			shared = set.intersection(*names) if len(names) > 1 else set()
			for (quant, members), owned in zip(groups, names):
				rows.append({
					"key": storeKey(members[0]), "dir": folder, "entries": members,
					"own": sorted(owned - shared), "shared": sorted(shared),
				})
		return rows

	def _onDisk(self, folder, names):
		"""(bytes, whether any of it is an unfinished download) of these files of a folder."""
		size, partial = 0, False
		for name in names:
			for path, unfinished in ((os.path.join(self.modelsDir, folder, name), False),
					(os.path.join(self.modelsDir, folder, name + ".part"), True)):
				try:
					size += os.path.getsize(path)
					partial = partial or unfinished
				except OSError:
					pass
		return size, partial

	def stored(self):
		"""The models on this computer's disk, one for each folder and quant, as dictionaries:
		key (what to pass to removeStored), name, bytes, roles (what it can be used for now), ids (the catalog
		entries that are complete), and partial (a download that was not finished).
		One file can serve two roles: Qwen3.5 4B with its projector is a vision model and a coder model. A file
		the quants of a folder share, the vision projector, is counted with the first of them on the disk."""
		found = []
		byFolder = {}
		for row in self._rows():
			byFolder.setdefault(row["dir"], []).append((row,) + self._onDisk(row["dir"], row["own"]))
		for folder, rows in byFolder.items():
			sharedSize, sharedPartial = self._onDisk(folder, rows[0][0]["shared"])
			present = [r for r in rows if r[1]] or (rows[:1] if sharedSize else [])
			for at, (row, size, partial) in enumerate(present):
				if at == 0:
					size, partial = size + sharedSize, partial or sharedPartial
				complete = [e for e in row["entries"] if self.isInstalled(e)]
				found.append({
					"key": row["key"], "name": displayName(row["entries"][0]), "bytes": size,
					"roles": sorted({e["role"] for e in complete}, reverse=True), "ids": [e["id"] for e in complete],
					"partial": partial or not complete,
				})
		paths = self._visionMatePaths()
		if paths:
			found.append({
				"key": VISIONMATE_ID, "name": "Qwen3-VL 2B, VisionMate's vision data",
				"bytes": sum(os.path.getsize(p) for p in paths), "roles": [VISION], "ids": [VISIONMATE_ID],
				"partial": False,
			})
		return found

	def freedBy(self, keys):
		"""How many bytes removing these stored models would free: a shared file only when no quant of its
		folder is left."""
		keys = set(keys)
		freed = sum(m["bytes"] for m in self.stored() if m["key"] == VISIONMATE_ID and m["key"] in keys)
		byFolder = {}
		for row in self._rows():
			byFolder.setdefault(row["dir"], []).append(row)
		for folder, rows in byFolder.items():
			if not any(r["key"] in keys for r in rows):
				continue
			freed += sum(self._onDisk(folder, r["own"])[0] for r in rows if r["key"] in keys)
			if not any(self._onDisk(folder, r["own"])[0] for r in rows if r["key"] not in keys):
				freed += self._onDisk(folder, rows[0]["shared"])[0]
		return freed

	def removeStored(self, key):
		"""Delete one stored model: the files of its quant, and the files its folder's quants share once no other
		quant is left. Returns the bytes freed. Raises OSError if a file cannot be deleted, for example because
		an engine still has it open."""
		if key == VISIONMATE_ID:
			paths = list(self._visionMatePaths() or ()) + [os.path.join(self._visionMateDir or "", "data.json")]
			folder = None
		else:
			rows = self._rows()
			row = next((r for r in rows if r["key"] == key), None)
			if row is None:
				return 0
			folder = os.path.join(self.modelsDir, row["dir"])
			names = list(row["own"])
			others = [r for r in rows if r["dir"] == row["dir"] and r["key"] != key]
			if not any(self._onDisk(row["dir"], r["own"])[0] for r in others):
				names += row["shared"]
			paths = [os.path.join(folder, n + end) for n in names for end in ("", ".part")]
		freed = 0
		for path in paths:
			try:
				size = os.path.getsize(path)
			except OSError:
				continue
			os.remove(path)
			freed += size
		if folder:
			try:
				os.rmdir(folder)
			except OSError:
				pass  # something else is in the folder; it is left alone
		return freed

	def remove(self, entry):
		"""Delete a downloaded model, keeping any file another installed model shares."""
		if entry["id"] == VISIONMATE_ID:
			return
		shared = set()
		for other in self.all():
			if other is not entry and other["dir"] == entry["dir"] and self.isInstalled(other):
				shared.update(f["name"] for f in other["files"])
		for f in entry["files"]:
			if f["name"] in shared:
				continue
			for path in (self._path(entry, f), self._path(entry, f) + ".part"):
				try:
					os.remove(path)
				except OSError:
					pass


def recommend(role, memoryGb=None, dedicatedMb=0):
	"""The catalog id to offer first: a measured mixture of experts where this computer can hold it (SUGGESTED_MOE,
	canHold), for both jobs, so that one model is loaded; else the larger model only where it clearly fits; in the
	suggested quant. Only built-in models are suggested, since those are the ones that were tried, and never the very
	smallest."""
	for ident in SUGGESTED_MOE:
		moe = next((e for e in CATALOG if _modelOf(e) == ident and e["role"] == role and quantOf(e) == DEFAULT_QUANT
			and suggestable(e)), None)
		if moe is not None and canHold(moe, memoryGb, dedicatedMb):
			return (variant(CATALOG, moe, suggestedQuant(moe)) or moe)["id"]
	roomy = (dedicatedMb or 0) >= 11000 or (memoryGb or 0) >= 30
	choices = [e for e in CATALOG if e["role"] == role and e.get("suggest", True) and suggestable(e)
		and not isMoe(e) and quantOf(e) == DEFAULT_QUANT]
	chosen = next((e for e in choices if e["small"] != roomy), choices[0])
	# The quant too is only a suggestion: Q4_K_M, unless measuring showed another clearly better for this model.
	return (variant(CATALOG, chosen, suggestedQuant(chosen)) or chosen)["id"]
