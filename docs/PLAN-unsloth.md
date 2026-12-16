# Unsloth's dynamic quants in VisionClaw

The owner asked on 2026-12-15: "claude must add Unsloth's version of all qwen models into the families and types of models
that visionclaw offers to users. Offer and suggest different quants based on the user's computer architecture type. A
youtube video said that unsloth has unique dynamic quants, and I want users to be able to take advantage of this. all
info is at this website [unsloth.ai/docs/models/qwen4] ... If unsloth offers gemma, add that too." Then: "compile a new
nvda addon with higher build number, push and commit and release to my github."

This plan says what was read, what was decided and why, what was built, and what is still open. Every step is plain code;
no model chooses or writes anything of it.

## 1. What was read (2026-12-15)

Unsloth's own pages, as Markdown (the `.md` form of each page): "Qwen4 35B-A3B: How to Run Locally", "Unsloth Dynamic 3.0
GGUFs" (with Dynamic 3.1 and the older Dynamic 2.0), "Qwen3.5", "Qwen3.6", "Qwen3.8" and "Gemma 4". What they say that
matters here:

- Unsloth's dynamic quants are named `UD-...`: every layer is quantized at its own precision, chosen per model, calibrated
  on Unsloth's own data. They publish KL divergence and accuracy for each quant: on Qwen4 35B A3B, `UD-Q4_K_XL` 95.0 % against
  95.3 % for the full model, mean KLD 0.0375 against 0.0387 for `UD-Q4_K_M`.
- What to start with: "the recommended starting point for the small models is 8-bit and the larger models is Dynamic
  4-bit" (Gemma 4 page); "We recommend using at least 2-bit dynamic quant `UD-Q2_K_XL`" (Qwen3.5, Qwen3.6); for Qwen4 by
  memory (RAM and graphics memory together): 12 GB `UD-IQ2_XXS`, 16 GB `UD-Q3_K_XL`, 24 GB `UD-IQ4_XS`, 32 GB `UD-Q4_K_XL`.
- "1-bit should not be used for agentic use-cases": below `UD-Q2_K_XL` tool calling and answers without thinking break
  down. VisionClaw is agentic: every step is a form a model fills in.
- "To maximize efficiency, especially on Apple Silicon and ARM devices, we now also add Q4_NL, Q5.1, Q5.0, Q4.1, and Q4.0
  formats" (Dynamic 2.0 notes).

Hugging Face's own API (`/api/models/<repo>/revision/<rev>?blobs=true`), for every Unsloth repository VisionClaw uses, at
the revision the catalog pins, and for Unsloth's Qwen3 14B and Qwen2.5 Coder repositories at their newest revision:

- Every Unsloth repository of Qwen3.5 (0.8B, 2B, 4B, 9B, 35B A3B), Qwen3.6 35B A3B, Qwen3-VL 30B A3B, Qwen3-Coder 30B A3B,
  Qwen4 35B A3B, Qwen3 14B and Gemma 4 (E2B, E4B, 12B, 26B A4B, 31B) has the same dynamic ladder: `UD-Q2_K_XL`,
  `UD-Q3_K_XL`, `UD-Q4_K_XL`, `UD-Q5_K_XL`, `UD-Q6_K_XL`, `UD-Q8_K_XL`, all under Apache 2.0.
- Qwen4's quants are each in a folder of their own, in two parts; the second part is the per-layer table ("engram"), the
  same file for every quant up to `UD-Q4_K_XL` (IQ4_NL), a Q5_1 table for the 5-bit quants and a Q8_0 table above.
- Qwen3.5 35B A3B's `UD-Q8_K_XL` is one file of 48.7 GB, larger than the 40 GiB a file may be (`catalog.checkEntry`).
- **Unsloth's Qwen2.5 Coder repositories have no dynamic quants**: only the standard Q2_K to Q8_0, from 2024. So the
  Qwen2.5 Coder models stay as they are, from the Qwen team's own repositories.

llama.cpp's own source at the tag of the engine that comes with VisionClaw, b13030 (`ggml/src/ggml-cpu/repack.cpp`,
`ggml_repack_get_optimal_repack_type`): on the processor, the engine repacks Q4_0, Q4_K and IQ4_NL for x64 processors with
AVX2, and Q4_0, Q4_K, Q5_K, Q6_K, IQ4_NL and Q8_0 for ARM processors with dotprod or i8mm. So with VisionClaw's engine the
K quants Unsloth's dynamic quants are made of are read the fast way on an ARM processor too: **the kind of processor
(x64 or ARM64) does not call for another quant**. Unsloth's note about Q4_0 for ARM is older than that repacking. What
changes the best quant is where the model runs (a dedicated graphics card, a graphics chip built into the processor, the
processor alone) and how much memory each has.

## 2. What is offered: the ladder

Every model VisionClaw offers from Unsloth gets six more quants beside Q4_K_M and Q6_K, smallest first:

| Quant | In words |
| --- | --- |
| UD-Q2_K_XL | Unsloth Dynamic 2-bit: the smallest Unsloth suggests for this kind of work |
| UD-Q3_K_XL | Unsloth Dynamic 3-bit: small, for little memory |
| Q4_K_M | standard 4-bit, as before; the quant VisionClaw was measured with |
| UD-Q4_K_XL | Unsloth Dynamic 4-bit: about as small, more exact by Unsloth's measurements |
| UD-Q5_K_XL | Unsloth Dynamic 5-bit |
| Q6_K | standard 6-bit, as before |
| UD-Q6_K_XL | Unsloth Dynamic 6-bit |
| UD-Q8_K_XL | Unsloth Dynamic 8-bit: nearly the model as it was trained, the largest |

Left out, and why: 1-bit and the i-quants below `UD-Q2_K_XL` (Unsloth: not for agentic use); Q4_0, Q4_1, IQ4_NL for ARM
(the engine repacks the K quants on ARM too, section 1); IQ4_XS, Q4_K_S, Q5_K_M and the other standard quants (no gain the
ladder does not already give, and a list of 20 quants is hard to hear through); MXFP4_MOE and NVFP4 (formats for other
engines and cards); BF16 (too large); the MTP drafting files (not used, docs/PLAN-qwen4.md); Qwen3.5 35B A3B's `UD-Q8_K_XL`
(a file over 40 GiB). The abliterated twins stay in Q4_K_M and Q6_K: mradermacher publishes no dynamic quants.

Kept as before: `catalog.QUANTS` names every quant and orders the list; `DEFAULT_QUANT` is still Q4_K_M, which every older
setting means; each quant is an entry of its own in the model's folder, so the projector is shared and downloaded once; a
stored quant is `catalog.storeKey`, and the quant no longer used can be offered for removal.

## 3. What is suggested: by where the model runs and how much memory there is

`fitcheck.suggestQuant(kinds, here)`, plain code, used by the models window's quant lists. Every quant is still offered; the
suggestion is marked, with its reason in words, and never forced. The ladder it tries, from Unsloth's own advice:

- a small model (`small` in the catalog: Qwen3.5 0.8B and 2B, Gemma 4 E2B): `UD-Q8_K_XL`, then `UD-Q6_K_XL`, then the
  ladder below (Unsloth: "the recommended starting point for the small models is 8-bit");
- any other model: `UD-Q4_K_XL`, then `UD-Q3_K_XL`, then `UD-Q2_K_XL` (Unsloth: Dynamic 4-bit, and at least `UD-Q2_K_XL`).

The first of these that runs well here is suggested (`fitcheck.place`, `memoryOk`, as the runtime decides where a model runs):

- on a dedicated graphics card, a dense model whole on the card, so that it does not share its work with the processor,
  which is many times slower; a mixture of experts, which shares its work by design, where it fits the card and the
  memory together;
- on a graphics chip built into the processor or on the processor alone, where it fits the memory with room for Windows
  and NVDA beside it.

Where none of them is whole on the card, the first that fits the memory; where none fits at all, the smallest, which the
question before a heavy model then asks about (`fitcheck.check`). A model that has no dynamic quants (Qwen2.5 Coder, the
abliterated twins, a model of a fetched list) keeps the suggestion it always had (`catalog.suggestedQuant`). Without the
computer's facts (`here` None) the suggestion is the old one too.

The kind of processor is read (`engineupdate.machine`), and changes nothing here (section 1): said in the plan, not in the
window. **What was measured**: Unsloth measured these quants; VisionClaw has not measured them on its own sets yet. Every
label and the help say that.

Model picking ("VisionClaw picks", `claw/modelpick.py`) only picks among downloaded files and keeps its order: the one
loaded, the one chosen, else Q4_K_M; a downloaded quant of Unsloth's is used where it is the only one of the model there.
The model for hard cases keeps Q4_K_M first in its list (`hardcase.candidates`).

## 4. Built

- `tools/read_unsloth_quants.py`: reads the API at the pinned revisions and writes `claw/unsloth.py`, the data (repository,
  revision, and for each quant every file with its folder, size, SHA-256 and whether it is read from the disk as needed).
  Never edited by hand.
- `claw/catalog.py`: the ladder (`QUANTS`, `DYNAMIC`, `isDynamic`, `quantSuffix`), an entry for every quant of `unsloth.py`
  beside each Q4_K_M entry of the same folder (for a model and its entry "used for coding"), with its own source (Qwen3
  14B's dynamic quants come from Unsloth's repository though its Q4_K_M is the Qwen team's), ids like
  `qwen3.5-9b-udq4kxl`, names like "Qwen3.5 9B UD-Q4_K_XL", the memory figure grown by the file's size; `checkEntry`
  takes a quant named `UD-...`; `baseId` takes any quant off an id. The published list (`models.json`) carries only Q4_K_M
  and Q6_K: an older VisionClaw cannot read a `UD-` quant and would count it as refused.
- Models found by "Look for newer models" get the same dynamic ladder from Unsloth's repository where every file is there
  (`foundEntries`); `MAX_FOUND` grows with it.
- `claw/fitcheck.py`: `suggestQuant`, `suggestWords`.
- `dialogs.py`: the quant list says each quant in words (`quantWords`), the suggested one with its reason; the welcome text
  says what the dynamic quants are.
- The help (README.md, readme.html), the changelog, CLAUDE.md's rule on quants.
- Tests: `tests/test_unsloth.py` (the data, the entries, the ids, the suggestion on made-up computers, the published list,
  found models), and the counts of the older tests brought up to date.

## 5. Open

- **Measure** `UD-Q4_K_XL` against Q4_K_M with VisionClaw's own sets (`tests/live_quants.py`, `tests/eval_all.py`), on the
  smallest and the largest model on the disk, with the owner's yes to each download; until then the labels say the gain is
  Unsloth's measurement. Measure the speed of a dynamic quant for `fitcheck.MEASURED` the same way.
- **Larger Qwen models Unsloth publishes**: Qwen3.6 27B, Qwen3.8 27B (dense, above the everyday 9B) and the larger mixtures
  of experts are not added: the owner decides about each (CLAUDE.md, "The everyday models are 9B or smaller").
- **Qwen4's newer revision** with the MTP layer of 7 December needs another revision pinned for every quant (docs/PLAN-qwen4.md).
- **Two quants of Qwen4 keep the same per-layer table twice** on the disk (the second parts up to `UD-Q4_K_XL` are one file
  under several names). Sharing it would save 11.5 GB for each extra quant; not built.
- Nothing of this has run inside NVDA, and no dynamic quant was downloaded or run.

## 6. Abliterated models in Unsloth's dynamic quants (1.24.2, 2026-12-15)

The owner, the same day: "You must also offer these abliterated ud-quant dynamic models, visionclaw should also look for
abliterated ud-quant dynamic quant gemma models and offer those too", naming two repositories on Hugging Face. Unsloth makes
no dynamic quant of an abliterated model; other publishers make them from Unsloth's files. Read on Hugging Face's API that
day, and the head of every file VisionClaw offers read with a range request:

| Repository, revision | What it is | Offered |
|---|---|---|
| `gbuzhf/Qwen4-35B-A3B-UD-Q4_K_XL-abliterated-GGUF`, `25b28d1` | Unsloth's UD-Q4_K_XL of Qwen4 35B A3B with OpenUncensored's edit in 78 tensors; Apache 2.0; the second part (the per-layer table) and the projector are Unsloth's files, the same SHA-256 | UD-Q4_K_XL, as "Qwen4 35B A3B abliterated by gbuzhf"; the API calls its architecture `qwen4exp-ablit`, read from a small file of directions; the model file's head says `qwen4exp` |
| `Qwara/Qwen4-35B-A3B-Unsloth-abliterated-GGUF`, `987ba30` | OrcaRouter's edit put into Unsloth's files; Apache 2.0; projector Unsloth's | UD-Q4_K_M (offered as Q4_K_M, as Unsloth's own Qwen4 Q4_K_M is) and UD-Q3_K_XL, as "Qwen4 35B A3B abliterated by Qwara"; UD-IQ1_S, UD-IQ3_S and UD-IQ3_XXS left out (not in `QUANTS`) |
| `groxaxo/Huihui-gemma-4-31B-it-abliterated-v2-GGUF`, `fec18d4` | huihui-ai's Gemma 4 31B abliterated v2, the model of VisionClaw's twin, in Unsloth's six dynamic quants; Apache 2.0; projector in BF16 only | UD-Q2_K_XL to UD-Q8_K_XL, in the twin's folder `gemma-4-31b-abliterated`, sharing mradermacher's F16 projector (the same projector type, `gemma4v`) |

Left out, and named to the owner: groxaxo's Gemma 4 26B A4B and deewu0809's copy of it (no licence on the page), the QAT and
Heretic versions (RemySkye, ZeroWw and others), `huihui-ai/Huihui-Qwen4-35B-A3B-abliterated-GGUF` (huihui-ai's own UD quants,
not asked for) and `SC117/Qwen4-35B-A3B-abliterated-UD-GGUF` with its many copies. gbuzhf's IQ4_XS, high-precision and ISTA
files, and the patched engine and scripts in its repository, are not used.

Built (`tools/read_unsloth_quants.py` `ABLITERATED_REPOS`, `claw/unsloth.py` `ABLITERATED`, `claw/catalog.py`
`_abliteratedBy`, `_dynamicEntries`, `DYNAMIC_ABLITERATED_PUBLISHERS`, `byOthers`, `abliteratedByName`,
`_byOthersEntries`, `dialogs.py`): 18 entries, each model in the vision list and in the coder list "used for coding"; never
suggested, not in `models.json`; three more lists for "Look for newer models", one per publisher, filtered to "abliterated"
and Apache 2.0, read on 2026-12-15: they hold the three models built in and five that plain code refuses by their names
(Inkling, Occamy, a Qwen3.6 MACaQ, a Ternary Bonsai, a Heretic version). Tests: `tests/test_unsloth.py`, `test_parts.py`,
`test_moremodels.py`. Nothing was downloaded or run, and none of it has run inside NVDA.
