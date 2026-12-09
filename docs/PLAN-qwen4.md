# Plan: Qwen4 35B A3B at its best on the owner's computer (2026-12-09)

## What was asked

The owner pasted an answer by Gemini about running Qwen4 35B A3B on his computer (RTX 5060 Laptop GPU of 8 GB, 31 GB of
memory, an SSD) and asked: check it; where there is a better way that does not make the model worse, plan it here first
and do it; where there is no better way, build Gemini's suggestion; where the suggestion is a bad idea and VisionClaw is
already set up best for everyone, stop and say so.

## Gemini's claims, checked one by one

Read on 2026-12-09: the help of the engine that comes with VisionClaw (llama.cpp b13030, `addon/engine/vcengine.exe
--help`); Hugging Face's API for `unsloth/Qwen4-35B-A3B-GGUF` (`?blobs=true`, its commits); Unsloth's `engram/README.md`
and `MTP/README.md` in that repository (revision 3260a77d); `docs/STATUS.md`, "Engine options, measured" (2026-12-06).

| Gemini said | What is true | Where it was read |
|---|---|---|
| The model has a large n-gram table ("Engram") of about 20 billion values | True: `per_layer_token_embd.weight`, 128 by 160,003,584, 20.5 billion values. That is why the file holds 56.4 billion parameters and not 35 | Unsloth's engram README |
| A Q4_K_M file is about 37.3 GB and overflows 8 GB of graphics memory and 32 GB of memory | Wrong. UD-Q4_K_M is 35.2 GB in two parts, and it ran on this computer on 2026-12-06: ready in 25 s, 16.1 words a second | Hugging Face's API; `fitcheck.MEASURED` |
| Use UD-IQ4_XS or UD-Q4_K_XL, which "split and stream" the table from the SSD | Wrong premise. Every quant of that repository keeps the table in its second file, and UD-IQ4_XS, UD-Q4_K_M and UD-Q4_K_XL have **the very same second file** (SHA-256 419b9385...). The streaming is the engine's, not the quant's: llama.cpp's `--lazy-mode auto` reads "the rows of such tensors from disk on demand instead of keeping them resident" for tensors over 4 GiB, and it is the default, which VisionClaw uses. Turning it off on this computer made the first answer take 53.9 s | Hugging Face's API; the engine's help; STATUS 2026-12-06 |
| With the table on the SSD, only 21 to 25 GB stays in memory | True, and it is already so with VisionClaw's quant: the first part of UD-Q4_K_M is 23.7 GB (UD-IQ4_XS 20.5 GB, UD-Q4_K_XL 24.7 GB) | Hugging Face's API |
| IQ4_XS or Q4_K_XL is the quant to take | IQ4_XS is a coarser quant than Q4_K_M: smaller, and a little worse. Q4_K_XL is 1 GB larger in memory and a little better. Neither changes where the table lives. The owner's rule is Q4_K_M and Q6_K for every model | Hugging Face's API; `CLAUDE.md` rule 5 |
| Turn thinking off for quick decisions | Already so: VisionClaw asks its small questions with thinking off | `CLAUDE.md`; `claw/policy.py` |
| Pin the attention to the card and the table to the SSD with special options | Already so: `--fit` and the lazy mode do it. Unsloth's own example adds `-ot per_layer_token_embd=CPU`; on this computer that option made the engine fail to start ("ErrorOutOfDeviceMemory") | STATUS 2026-12-06 |
| Multi-token prediction (MTP) writes 15 to 20 percent faster | Possible, and not measured here. Every quant has an MTP layer built in, and the engine has `--spec-type draft-mtp`. Unsloth measured 1.31 times as fast with the layer of 4 December and 1.51 times with the layer of 7 December, on a data-centre card with the whole model on it. On this computer the experts sit on the processor, where checking several guessed words at once reads more experts; there it may gain less or lose. It is lossless by design: the model itself checks every guessed word | Unsloth's MTP README; the engine's help |
| 3.8 billion parameters work at a time | Its makers say 3 billion (A3B) | the model's name |

## Verdict on Gemini's suggestion

**Do not take it.** Its main advice, another quant so that the table stays on the SSD, rests on a wrong premise:
VisionClaw's quant and engine already keep the table on the SSD, and that was measured on this computer. IQ4_XS would
make the model a little worse for nothing. The thinking and the placement are already as it says.

## The better way: what Gemini missed

**VisionClaw counts the table as memory, and it is not.** The catalog gives Qwen4 35B A3B Q4_K_M 34.6 GB "while it
runs" and Q6_K 49.3 GB. In memory are only the first part, the projector and the working memory: about 23.9 GB and 29.1
GB. The wrong count has three effects:

- On this computer, Q6_K, the more exact quant (its weights in Q6_K and its table in Q8_0 instead of IQ4_NL), is said
  "may not fit the memory" and asked about as heavy, though what stays in memory (about 29 GB) fits 31 GB of memory and
  8 GB of graphics memory with room beside it. So the user's own choice of the better quant is discouraged with a wrong
  fact.
- On other computers (24 or 32 GB of memory), Q4_K_M is said not to fit where it would.
- The runtime, the advice and VisionClaw's own pick read the same figure.

Correcting it makes nothing worse: it is a fact of the file and of the engine, read in both, and it is the same rule as
every other model's figure (what is in memory, and about 1 GB more).

**Two engine options that may make it faster, without making it worse, to be measured first** (the rule "Every option is
read in the engine's own help first and measured before it is used"):

- A larger physical batch (`-ub`) for a mixture of experts shared between the card and the processor. The engine copies
  the experts it keeps on the processor to the card for every batch of a long request; fewer, larger batches mean fewer
  copies. This is the slow part here: about 11 seconds before the first word of a long request. Not in Gemini's list.
- MTP (`--spec-type draft-mtp`), with the layer built into the file. Only the writing, which is already 16 words a
  second, more than five times speech.

## Steps, one small thing at a time

1. **Count only what stays in memory** (built now, no download). A part of a model's file that holds only a table the
   engine reads from the disk as it needs it is marked as such in the catalog (`onDemand`), read from the facts above.
   The memory figure of an entry leaves it out, also for the other quant (`_inQuant`), and the list `models.json` carries
   the new figures. A case in `tests/test_moremodels.py` fails on the old code first. Loading time and the download size
   stay as they are (the download is the whole file; the loading was measured, 25 s).
   *Done when:* the four Qwen4 entries say about 23.9, 23.0, 29.1 and 28.2 GB; Q6_K is no longer "may not fit" on a
   computer like this one; `python tests/run_all.py` passes.
2. **Measure the two options** (needs the owner's yes at that moment: the model was removed from this computer on
   2026-12-08, and measuring means downloading it again, about 35 GB; never while another session measures on the card).
   With `tests/live_speed.py` and the engine's own timings, as on 2026-12-06: as now; `-ub 1024`, `-ub 2048`; MTP with 1, 2
   and 3 guessed words; on Qwen4 35B A3B and on Qwen3.5 9B (the smallest on the disk). Also: whether the engine still
   follows VisionClaw's JSON forms with MTP on, and whether answers stay the same with thinking off and greedy choice.
3. **Keep only what measured better**, chosen by plain code from where the model runs (shared, on the card, on the
   processor) and from what the file has (an MTP layer, read from the head of the GGUF file), never a number for one
   computer; each option in `engines.OPTIONAL` where not every engine has it. Measure the routing and answer sets before
   and after with `tests/eval_all.py`.
4. **Newer files only if MTP is kept.** Unsloth replaced the MTP layer on 7 December (same sizes, another SHA-256 of the
   first part). If step 3 keeps MTP, pin the newer revision (the rule on bringing the catalog up to date).

## What is not done, and why

- **IQ4_XS, Q4_K_XL and the other quants**: the owner's rule is Q4_K_M and Q6_K; IQ4_XS is worse; neither changes where
  the table lives.
- **A more exact table with Q4_K_M** (the engine's `--ple` with Unsloth's Q8_0 table file): it is the same as choosing
  Q6_K's table, and Q6_K is already offered; another kind of file needs the owner's yes.
- **`-ot per_layer_token_embd=CPU`**: it failed to start on this computer.
- **Gemini's other benchmarks and sources**: not checked; nothing of VisionClaw rests on them.
