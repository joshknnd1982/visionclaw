# Plan: Qwen 4 on any computer, with LookAtMyQuant's builds and the Janas-LLM engine (2026-12-21)

**CLOSED by the owner on 2026-12-22 ("Close it now"): the project is complete.** J0 to J9 are done, the choice Automatic was left out. **It is not
confirmed inside NVDA**: the steps J1 to J11 of `docs/TESTPLAN.md` were run by nobody, and stay unticked. What others report is corrected as it comes.

**Phase J0 was carried out on 2026-12-21 in the evening** (the part "What J0 measured" and `docs/STATUS.md`, "Janas-LLM measured"): Janas
works as VisionClaw needs, and was slower than llama.cpp here in every case but one. At the decision gate the owner chose "Go on with Janas too" the same
evening. **J1 to J7 and J9 were built the same night** and tested with stand-ins only (the part "What was built"). **J8 was done later that night in the short form
the owner chose** (the part J8). **The choice Automatic (JQ8) was left out at the owner's word on 2026-12-22.** So nothing of this plan is
left to build; open is only J10, what others report.

**The owner decided two things more on 2026-12-21, late in the evening.** "I will have others do the walkthrough remotely later on,
then they can make issues and pull requests": J10 is no longer done with him, nothing is installed in his NVDA for it, and nothing of
this has run inside NVDA yet. And "tell me when this whole project is complete": the session that finishes it says so to him, in
the chat, in so many words. It is complete when what the others reported about steps J1
to J11 of `docs/TESTPLAN.md` is dealt with, or he closes it himself (the choice Automatic, the other condition, was dropped on 2026-12-22). Never tell him so before that.

**Status before J0: planned only.** Nothing is built. Nothing was downloaded to keep, unpacked or run: the sources below were read
as text and as lists of files, through Hugging Face's API, GitHub's API and two web pages. No model and no engine of this
plan is on the owner's computer. The rule on the engine says: "Never add it, or another engine, without the owner's yes",
and the rule on models says that another publisher needs the owner's yes. This plan is what the owner says yes or no to,
phase by phase; phase J0 needs his yes before anything is downloaded.

**The owner answered JQ1 to JQ9 on 2026-12-21**, later the same day (the part "The owner's answers"): Janas may be
downloaded once to measure it, with the model on his disk and LookAtMyQuant's 14.7 GB build; `prabanta-dev` may be a
publisher; LookAtMyQuant's own runtime is left out; this plan comes before Magnitude's. **Phase J0 is the next thing to
do.** Still nothing is built, downloaded or run.

## What was asked

The owner, 2026-12-21: "lets add a feature to visionclaw. first: you must use the following sources", naming
LookAtMyQuant's builds of Qwen4 35B A3B on Hugging Face (the 3.5 to 10.6 GB mobile split, the 11.4 GB in-memory build, the
14.7 GB sweet spot build, the full collection with the FullTable and v4 builds), LookAtMyQuant's GitHub repository ("lamq
CLI, MLX, Swift & CUDA"), its Qwen 4 build guide and benchmarks, MindStudio's article on the 3.5 GB build, the Janas-LLM C
inference engine's releases, its Qwen4 35B A3B JNS model card, its LookAtMyQuant JNS weights, and a Reddit thread on
Janas-LLM on a laptop's processor. Then: "second: you must develop a plan in markdown, which, when implemented, will
integrate this new feature and engine(s) into visionclaw effectively. It must be easy for the end-user to to use qwen 4 on
any computer setup. next: visionclaw must scan and detect the user's hardware and decide which qwen and build and headless
runner will work best. finally: make the whole plan that claude will follow and implement in a future development session.
next: push and commit this plan to my GitHub in the appropriate repository. do not start working on any code yet."

## In short

- **LookAtMyQuant** is a quantizer with its own file format and its own runtime in Python. Its runtime runs on Apple
  computers and on NVIDIA cards only, needs a Python of its own with PyTorch, and its server cannot hold an answer to a
  form. It is the same kind of thing as PolyStrata, which the owner left out on 2026-12-15. **This plan does not put
  LookAtMyQuant's own runtime into VisionClaw**, and the owner chose not to have it measured either (JQ5).
- **Janas-LLM** is an engine written in C, published for Windows on x64 and on ARM64 as one zip file, with a server that
  takes nearly the same request as llama.cpp's and holds an answer to a JSON schema. It runs on the processor and, through
  Vulkan, on any graphics chip, and it is built for the case VisionClaw is weakest in: a mixture of experts larger than the
  computer's memory, read from the SSD as it is needed. It opens the GGUF files VisionClaw already downloads, and it reads
  two of LookAtMyQuant's builds (14.7 GB and 19.1 GB) converted to its own format. **This plan adds Janas-LLM as a second
  engine beside llama.cpp**, offered to every user, and it is the way LookAtMyQuant's builds reach a Windows computer.
- **What the user meets**: one button and one sentence, "set up Qwen 4 for this computer". Plain code reads the computer,
  says what it found, suggests one build and one engine with the reason, lists every other choice, asks once, downloads,
  tests it on that computer with VisionClaw's own small form, and uses it. Nothing is forced and nothing is hidden.
- **Three things the sources do not give, said now**: of the three builds the owner named first, Janas reads one, the
  14.7 GB build; its converter refuses the 3.5 GB split and does not name the 11.4 GB build or the current "v4" builds, so
  on Windows those run only in LookAtMyQuant's own runtime on an NVIDIA card. Qwen 4 in Janas reads no pictures yet. And
  every speed in the sources was measured by the makers on their own computers (an Apple M5 Max, an NVIDIA H100, an Intel
  Core Ultra 9 laptop), none on a computer like the owner's.

## The sources, as read on 2026-12-21

| Source the owner named | How it was read | What it is |
|---|---|---|
| LookAtMyQuant 3.5 to 10.6 GB mobile split | `huggingface.co/api/models/shinmegamiboson/Qwen4-35B-A3B-LookAtMyQuant-3.5-10.6GB?blobs=true` and its `README.md` | 140 files, 18.56 GB on disk, format `qwen4-packed-1-split`; an "earlier build" |
| LookAtMyQuant 11.4 GB in-memory build | the same for `...-LookAtMyQuant-11.4GB` | 101 files, 18.45 GB on disk; an "earlier build" |
| LookAtMyQuant 14.7 GB sweet spot build | the same for `...-LookAtMyQuant-14.7GB` | 100 files, 21.69 GB on disk; an "earlier build" |
| The full Qwen4 35B A3B collection | the collection page is a web page; every repository of `shinmegamiboson` was listed through `huggingface.co/api/models?author=shinmegamiboson` instead (54 repositories, 19 of them Qwen4 35B A3B) | the table "The builds" below |
| LookAtMyQuant's GitHub repository | GitHub's API for `ShinMegamiBoson/lookatmyquant`: its facts, its README (81 KB), `pyproject.toml`, `runtime_cuda/README.md`, `runtime_cuda/server.py`, `runtime_mlx/server.py`, its file tree | MIT, Python, version 0.8.11, last pushed 2026-12-19 |
| LookAtMyQuant's Qwen 4 build guide | `https://lookatmyquant.com/qwen4/`, fetched once as a web page | a chooser for Apple Silicon and NVIDIA, with the makers' timings |
| MindStudio's article on the 3.5 GB build | `https://www.mindstudio.ai/blog/qwen4-35b-a3b-lookatmyquant-mobile-quant` (the owner's link was cut short; this is the article a web search gave for it, and `.../qwen4-35b-a3b-mobile-quantization` is a second one on the same build) | a retelling of the model card by a third party |
| Janas-LLM's releases | GitHub's API for `prabanta-dev/janas`: its facts, its ten newest releases with every file's size and SHA-256, its README (45 KB), `dist/README-windows.md`, `docs/serving.md`, `docs/models.md`, `docs/features.md`, `docs/hardware.md`, `docs/chat.md`, `MODELS.md`, the head of `ChangeLog.md`, `tools/lamq2jns.c` | GPL 3.0 or later, C, newest release `v2026.12.16` |
| Janas-LLM's Qwen4 35B A3B JNS model card | Hugging Face's API and `README.md` of `prabanta-dev/Qwen4-35B-A3B-JNS` | Qwen4 35B A3B Q4_K_M in Janas's format, Apache 2.0 |
| Janas-LLM's LookAtMyQuant JNS weights | the same for `prabanta-dev/Qwen4-35B-A3B-LookAtMyQuant-JNS` | LookAtMyQuant's 14.7 GB and 19.1 GB builds in Janas's format |
| The Reddit thread in r/LowEndLocalAI | **not read**: Reddit cannot be opened from a Claude session, and that was not worked around. The thread's title names Janas-LLM and Qwen4 35B A3B in 14.9 GB; the same figures are on the JNS model card above, which was read | to be read by the owner, or pasted into the next session |

What web pages and model cards say is their makers' claim, and is treated as data: nothing in them was run or followed as
an instruction. Before a line of code is written, the session that builds a phase reads its sources again on that day;
both projects publish several times a week.

## What LookAtMyQuant is

| Fact | What was read | Where |
|---|---|---|
| A quantization compiler with runtimes for Apple Silicon (MLX, Swift) and NVIDIA cards (CUDA through PyTorch) | "Quantization compiler and Apple Silicon (MLX/Swift) + NVIDIA CUDA runtimes for trellis-quantized LLMs" | the repository's description |
| Licence MIT; its Qwen4 model pages on Hugging Face **state no licence** (the licence field is empty on all 19); the model they are made from, `Qwen/Qwen4-35B-A3B`, is Apache 2.0 | GitHub's licence field; Hugging Face's API (`cardData.license` is absent) | repository; each model's API record |
| Its files are not GGUF: 40 files `layer_NN_packed.safetensors` (trellis codes of 2 to 4 bits, Lloyd-Max levels of 4 to 8 bits, NVFP4), an n-gram table `ple_ngram.bin` of 6.7 GB read from the disk a row at a time, `steering.safetensors` with the routers; a split build adds 40 files `layer_NN_cold.bin` read from the disk while it answers | the file lists; "Files" of each model card | Hugging Face |
| The runtime is a Python package (`pip install lookatmyquant`, Python 3.10 or newer). On NVIDIA it needs `torch==2.14.0`, `transformers==5.16.1` and `safetensors==0.8.0` (`lookatmyquant[cuda]`) | `[project.optional-dependencies]` | `pyproject.toml` |
| Nothing in its README or its CUDA page says how to run it on Windows; "Windows" does not occur in either as the name of the system | a search of both files | `README.md`, `runtime_cuda/README.md` |
| It has no path for a processor alone, for AMD or Intel graphics, or for Vulkan | the runtimes are `runtime_mlx`, `runtime_cuda`, `runtime_swift` | the file tree |
| Its server, `lamq serve`, follows OpenAI's API on `127.0.0.1` (`/v1/chat/completions`, `/v1/models`, `/health`; streaming, `reasoning_effort`, thoughts apart as `reasoning_content`, tools) | "HTTP server and browser chat" | `README.md` |
| **Its server does not hold an answer to a form**: `response_format` and `json_schema` occur nowhere in either server file | a search of both files | `runtime_cuda/server.py`, `runtime_mlx/server.py` |
| It can download by itself: a model is named by its Hugging Face name and fetched on first use | "The first run downloads the model" | the build guide |
| Qwen4's pictures: a vision encoder in four sizes (139 MB to 893 MB), `--image` | "4-tier compressed vision encoder" | `README.md` |
| The makers' speeds for Qwen4 35B A3B, on an NVIDIA H100 with 80 GB and an Apple M5 Max: the in-memory builds 58 to 74 tokens a second on the H100 and 32 to 44 on the M5 Max; **the split builds 2.4 to 3.7 tokens a second on the H100** and 10 to 13 on the M5 Max | the build guide's two tables; each model card's "Decode Speed" | `lookatmyquant.com/qwen4/` |
| MindStudio's article gives other figures for the same 3.5 GB build (157 to 163 tokens a second on an H100). Its model card says 3.06 | the two were compared | **the model card counts**; a third party's article is not a measurement |

### The builds of Qwen4 35B A3B that exist

Sizes on disk are the sums of the file sizes Hugging Face's API gave that day. "Earlier" and "current" are the makers'
words: the current builds are the "v4" ones.

| Build | Repository of `shinmegamiboson` | Memory it takes (makers) | On disk | Format | Read by Janas today |
|---|---|---|---|---|---|
| 3.5 GB split, earlier | `...-LookAtMyQuant-3.5-10.6GB` | 3.5 GB peak | 18.56 GB | `qwen4-packed-1-split` | no |
| 3.5 GB split, current | `...-LookAtMyQuant-3.5-17.1GB` | 3.5 GB peak | 19.93 GB | split | no |
| 5.3 GB split, earlier | `...-LookAtMyQuant-5.3-13.5GB` | 5.3 GB peak | 21.88 GB | split | no |
| 5.3 GB split, current | `...-LookAtMyQuant-5.3-17.5GB` | 5.3 GB peak | 22.09 GB | split | no |
| 11.4 GB, earlier (distilled) | `...-LookAtMyQuant-11.4GB` | 11.4 GB | 18.45 GB | packed, with adapters | not said; `lamq2jns` names only the two marked yes |
| 11.8 GB, current | `...-LookAtMyQuant-11.8GB` | 11.85 GB | 19.77 GB | packed | not said |
| 14.0 GB, current | `...-LookAtMyQuant-14.0GB` | 14.02 GB | 21.94 GB | packed | not said |
| **14.7 GB, earlier** | `...-LookAtMyQuant-14.7GB` | 14.7 GB | 21.69 GB | `qwen4-packed-1` | **yes, converted** |
| 18.6 GB, current | `...-LookAtMyQuant-18.6GB` | 18.57 GB | 26.49 GB | packed | not said |
| **19.1 GB, earlier** | `...-LookAtMyQuant-19.1GB` | 19.1 GB | 26.13 GB | `qwen4-packed-1` | **yes, converted** |
| FullTable editions of five builds | `...-FullTable`, with the shared `...-ngram-bf16` (40.96 GB) | as their build | 12.9 to 19.6 GB and the shared table | packed or split | not said; the split ones no |
| Helpers | `...-drafter` (52 MB), `...-mtp` (374 MB), `...-vision` (1.56 GB) | | | | no: Janas uses Qwen's own prediction block, and reads no pictures for Qwen 4 yet |

Janas's converter says which it reads: "LookAtMyQuant's packs of Qwen4-35B-A3B (format qwen4-packed-1, the 14.7 and 19.1 GB
repositories of shinmegamiboson)", and of any other: "not qwen4-packed-1 (a -split pack is not read)"
(`tools/lamq2jns.c`). The converted files were made from the packs' revisions of 5 December (`db52dc24`, `d81e9145`); the
packs were changed again on 15 December.

## What Janas-LLM is

| Fact | What was read | Where |
|---|---|---|
| An inference engine in C "with no dependencies beyond the C library", by Maurizio Cammalleri; part of a family of tools called Janas | README | `prabanta-dev/janas` |
| Licence: GNU GPL, version 3 or later. `janas-server` has GNU libmicrohttpd (LGPL 2.1 or later) and yyjson (MIT) compiled in. A converted model keeps its model's licence | "Licence" | README |
| Published for **Windows 10 (1903 or later) and 11 on x86-64, and Windows on 64-bit ARM**, as one zip file each: `janas-windows-x86_64.zip` (78,439,830 bytes) and `janas-windows-aarch64.zip` (48,702,450 bytes) in `v2026.12.16`, each with a SHA-256 from GitHub and a `.sha256` file beside it. "Nothing to install: the programs use only what Windows has" | the release's files; "Needs" | GitHub's API; `dist/README-windows.md` |
| Young and fast-moving: made 2026-09-20; nine full releases between 7 and 16 December 2026, and one tagged `-test1`. "The C API and the command line still change" | the release list; "Read this first" | GitHub's API; README |
| Run on few computers: the maker's laptop (Intel Core Ultra 9 185H, 32 GB, Linux) and 19 testers' machines, 5 of them Windows | "Read this first" | README |
| **"Deliberately hard on the machine"**: "it fills the free memory with its expert cache and reads the disk at full speed", and "the desktop can be pushed into swap and become slow or unresponsive". `--cache <GiB>` "puts a hard limit on the memory it takes" | "Read this first" | README |
| Wrong results on some graphics drivers: fixed on NVIDIA's Turing and AMD's Radeon 890M; **still open on Intel's Arc B580 under Windows** and AMD's Vega. `JANAS_GPU=0` or `--no-gpu` keeps the chip out; `vkcheck` tells whether a chip computes what the processor does | "What testers found"; the table "What is here" | README; `dist/README-windows.md` |
| What it uses: the processor, a graphics chip through Vulkan, Intel's NPU (**not in the Windows build**), and an NVMe SSD "for the models larger than the memory" | "Needs"; "What it needs" | `dist/README-windows.md`; README |
| It chooses for itself, by measuring on the computer, how many threads to run and whether the chip helps, and keeps what it learned. The first time a model starts it offers to **calibrate**: "a few minutes on a small model and some tens on a large one" | "Choosing what runs where" | README |
| The server, `janas-server`, follows OpenAI's API on `http://127.0.0.1:8080/v1`: `--host`, `--port`, `--api-key` (or `JANAS_API_KEY`), `--ctx`, `--cache`, `--reserve`, `--no-gpu`, `--mtp`, `--quality`, `--kv`, `--think on` or `off`, `--reasoning-budget`, `--parallel`, `--cache-dir`, `--calibrate` | the options table | `docs/serving.md` |
| **Forms are enforced**: "`response_format` `json_object` or `json_schema` ... the answer is held to a grammar token by token"; `enum`, `const`, `anyOf`, `oneOf`, `$ref`, bounds of integers, a string's `pattern` within limits; `allOf` of more than one schema is not enforced | "JSON output" | `docs/serving.md` |
| The request takes `temperature`, `top_p`, `top_k`, `min_p`, `seed`, `stop`, `max_tokens` (for the answer alone), `reasoning_effort` (`none` turns thinking off), `chat_template_kwargs` with `enable_thinking`, `reasoning_budget_tokens` or `thinking_budget_tokens`; thoughts come back apart as `reasoning_content`; every reply's `usage` has a `janas` object with the context used and the seconds spent reading and writing | "Reasoning"; "Beyond OpenAI's fields" | `docs/serving.md` |
| **It takes the setting against repeating that VisionClaw gives llama.cpp**: "Besides OpenAI's fields, the server takes llama.cpp's own, with its server's names and meanings", among them "DRY's `dry_multiplier`, `dry_base`, `dry_allowed_length`, `dry_penalty_last_n`", the four of `engine.ANTI_LOOP`; a value out of range "is refused with a 400" | "Sampling" | `docs/serving.md` |
| `GET /health` answers `{"status":"ok"}` with `state`: `ready`, `warming` (its expert cache still filling; requests are answered meanwhile) or `calibrating` | the routes table | `docs/serving.md` |
| **It can go online on a request's word** unless told not to: a `web_search` tool that asks Wikipedia, and tools of type `mcp` that connect to a server the request names. `--no-web` and `--no-mcp` refuse both | the options table; "Web search"; "MCP servers" | `docs/serving.md` |
| **It writes conversations to the disk by default**: `--keep-disk GIB` (8 by default) keeps computed conversations in its cache folder "so that they outlive the server"; `--store DIR` keeps what a client asks to store; `0` and `--no-store` turn both off | the options table | `docs/serving.md` |
| Its `--quality` is **`low` by default**: "the experts at four bits where they do not all fit and the light ones not in memory left out"; `high` lowers nothing | the options table | `docs/serving.md` |
| On Windows it keeps its files in `%LOCALAPPDATA%\janas` and `%APPDATA%\janas`; `--cache-dir`, `JANAS_CACHE_DIR` and `JANAS_MODELS` move them | "Needs" | `dist/README-windows.md` |
| The zip holds much more than the server: `brebus.exe` (an app), `janas-chat`, `janas-get` (a downloader), `janas-setup` (changes editors' settings), converters, and `services/` that fetch weather, maps, prices, flights and more from the internet | "What is here" | `dist/README-windows.md` |
| **It opens a GGUF file as it is**, also one in several parts by its first part, since 13 December 2026; the answers are the same as from a converted file; where experts are read from the disk a GGUF writes "some 10% slower" | "Or open the GGUF as it is" | `docs/models.md` |
| It reads Unsloth's Qwen4 35B A3B GGUF, with the prediction block that file keeps inside | "A GGUF that keeps an MTP block as its last block (unsloth's Qwen4)" | `docs/models.md` |
| Qwen4 35B A3B in Janas, since 7 December 2026: on the processor and on a chip; thinking in the efforts the model's template lists (`low`, `high`, `xhigh`, `off`; `medium` becomes `high`); **"its pictures not yet"**; several replies at once not yet | the model's entry; the model card | `docs/features.md`; `prabanta-dev/Qwen4-35B-A3B-JNS` |
| The makers' speeds for Qwen4 35B A3B Q4_K_M on that laptop's processor alone: a request of 512 tokens read at 92.7 tokens a second and written at 23.3; at 4,096 tokens 75.9 and 20.2. On the laptop's built-in chip it writes about 6, so its calibration keeps the processor | the model's entry | `docs/features.md` |
| LookAtMyQuant's two builds in Janas, same laptop, processor alone: read at 30 to 35 tokens a second, written at 9.2 to 9.4 (12.0 to 13.0 with Qwen's prediction block); held whole in 14.9 GB and 19.3 GB of memory, their n-gram tables on the disk. "The trellis codes are slower to read on a CPU than Q4_K's integer products: these files trade speed for memory" | the model card | `prabanta-dev/Qwen4-35B-A3B-LookAtMyQuant-JNS` |
| Against llama.cpp's Q8_0 of the same model, the most likely token agrees at 472 (19.1 GB) and 455 (14.7 GB) of 512 positions of C, where Janas's Q4_K_M agrees at 480 | the same card | the same |
| A warning of its maker's: Janas is published only at `github.com/prabanta-dev/janas` and `huggingface.co/prabanta-dev`; another site offers a Windows download under its name that is malware | the first lines | README |
| It takes no code from contributors for now ("code from contributors cannot be merged until the non-profit foundation that will hold Janas's copyright is set up"), so a wish can only be reported to its maker | "Contributing" | README |

### The JNS files for Qwen4 35B A3B that exist

All at `huggingface.co/prabanta-dev`, each repository tagged Apache 2.0, each file with its SHA-256 from Hugging Face.

| Repository | File | Size | What it is |
|---|---|---|---|
| `Qwen4-35B-A3B-LookAtMyQuant-JNS` (revision `6672024d`) | `qwen4-35b-a3b-lamq-14.7.jns` | 21,740,654,592 bytes | LookAtMyQuant's 14.7 GB build; holds 14.9 GB in memory |
| the same | `qwen4-35b-a3b-lamq-19.1.jns` | 26,179,817,472 bytes | LookAtMyQuant's 19.1 GB build; holds 19.3 GB in memory |
| the same | `qwen4-35b-a3b-lamq-mtp-q8.jns` | 926,146,560 bytes | Qwen's prediction block for both; the repository also carries `LICENSE` and `LICENSE-LookAtMyQuant` (MIT) |
| `Qwen4-35B-A3B-JNS` (revision `d9672744`) | `qwen4-35b-a3b-gq4km.jns` and its block | 32,898,633,728 and 926,146,560 bytes | ggml-org's Q4_K_M, converted |
| `Qwen4-35B-A3B-UD-IQ1_M-JNS` (revision `aae6efe5`) | `qwen4-35b-a3b-unsloth-iq1m.jns` and its block | 21,860,159,488 and 497,770,496 bytes | Unsloth's UD-IQ1_M; 10.8 GB in memory (makers) |
| `Qwen4-35B-A3B-GSQ-RCO-JNS` (revision `0a95f872`) | `qwen4-35b-a3b-gsq-iq3xxs.jns` and its block | 36,792,823,808 and 497,770,496 bytes | ISTA-DASLab's IQ3_XXS build; its experts 13.8 GB (makers) |

## Verdict

**Janas-LLM fits as a second engine**, for the same reasons Magnitude was judged a fit on 2026-12-16
(`docs/PLAN-magnitude.md`): it is one program VisionClaw can start, watch and end as it starts
`vcengine.exe`; it is published for both kinds of Windows computer NVDA runs on; it needs no graphics card and no runtime
beside it; its server holds an answer to a JSON schema, which VisionClaw needs for every decision, and takes the
setting against repeating that VisionClaw gives llama.cpp, which Magnitude does not; it reads the GGUF files
VisionClaw's users already have, so trying it costs them no second download of a model; and what it is built for is the
computer VisionClaw serves worst today, one whose memory is smaller than the model.

**llama.cpp stays the engine of every model**, and the default. Janas is offered per computer as the user's choice, and
suggested only where VisionClaw's own test on that computer found it working and faster (J5, J8).

**LookAtMyQuant's own runtime is not put into VisionClaw.** It would need a private Python with PyTorch (several gigabytes),
runs only on NVIDIA cards among Windows computers, has no instructions for Windows, cannot hold an answer to a form, and
fetches models by itself. Those are the reasons PolyStrata was left out. Its builds reach VisionClaw's users through Janas,
as the two converted files. The owner's answer to JQ5 leaves it unmeasured as well.

**Honestly, what this does and does not give "any computer":**

- A computer with **a card and about 32 GB of memory** (the owner's): today's way, the GGUF in llama.cpp, was measured at 21
  pieces a second. Janas has to beat that there to be suggested; its maker has hardly tried a card with memory of its own.
- A computer with **16 to 24 GB of memory and no card that holds the model**: LookAtMyQuant's 14.7 GB or 19.1 GB build held
  whole in memory, or the Q4_K_M GGUF with its experts read from an NVMe SSD. This is where Janas should help most, and
  where nothing was measured on any computer but its maker's.
- A computer with **8 GB of memory**: LookAtMyQuant's 3.5 GB split was made for it, and Janas does not read it. What Janas
  offers there is the Q4_K_M with most experts on the SSD, or Unsloth's UD-IQ1_M, a 1-bit build the owner ruled out on
  2026-12-15 ("Nothing below UD-Q2_K_XL"). So for 8 GB the honest answer may be: Qwen 4 will be slower than speech here, and
  a smaller Qwen model is suggested first; the user may still choose Qwen 4 (rule 5).
- A computer with **a hard disk**: a model larger than the memory is not read from a hard disk while it answers. It must fit
  the memory, or it is said to be too slow and asked about.
- **Pictures**: Qwen 4 in Janas is text only today. The job that sees stays with a model in llama.cpp (JQ6).

## How this sits beside the Magnitude plan

`docs/PLAN-magnitude.md` plans a second engine too, with a combo box that switches the engine (`engineKind`). The two plans
share one piece of work and must not build it twice: **one way to talk to any engine** (M2 there, J2 here) and **one combo
box** (M3 there, J7 here) whose choices are the engines that are built: "llama.cpp", "Janas-LLM", and "Magnitude" when
that plan is carried out. Whichever plan is built first builds that shared part for more than two engines; the other adds
its choice. They differ in what they are for: Magnitude is a fast engine for cards, with a fork the owner maintains;
Janas is a small engine for ordinary computers, taken as its maker publishes it. Asked which comes first (JQ9), the owner
chose this plan, so the shared part is built here.

## Rules it must keep (the owner's rules in `CLAUDE.md`, applied to it)

1. **User choice** (rule 5). Every build is offered with every engine that can run it, on every computer. What the scan
   decides is what is suggested and marked; the user takes the suggestion or makes their own choice. A build too heavy for
   the computer is asked about with the facts, never hidden.
2. **Local only**: two new exceptions under "Local only", which only the owner can give. Proposed wording, written into
   `CLAUDE.md` only after his yes, in his words:
   - *The Janas-LLM engine*: only when the user asks ("get the Janas engine", the set-up's own question, a button), unless
     the user chose a daily look as for llama.cpp; the list of releases of `prabanta-dev/janas` read from GitHub's API; only
     a full release tagged `v` and numbers, never a draft, a pre-release or a tag with other letters (`-test1`); only the one
     file `janas-windows-<x86_64|aarch64>.zip` of that release, with the size and SHA-256 GitHub gives, held also against
     the release's own `.sha256` file; fixed hosts, checked after a redirect; never `brebus`, never `janas-get`, never the
     setup program. The SHA-256 comes from GitHub like the file: it shows the file arrived whole, not who made it.
   - *The JNS files*: `prabanta-dev` on Hugging Face as a publisher of files in Janas's format, only the files of the table
     above that the owner says yes to (JQ3, JQ4), each pinned to a revision with its size and SHA-256, downloaded by
     VisionClaw's own `Catalog.download` after the usual question; never through `janas-get`. `catalog.checkEntry` refuses a
     JNS file from any other publisher, and a fetched list can add none.
3. **Nothing goes online from the engine.** The server is started with `--no-web` and `--no-mcp`, bound to `127.0.0.1` with
   a key VisionClaw makes for that start; of the zip only what the server needs is kept (J1); `janas-get`, `brebus`,
   `janas-setup` and `services/` are never unpacked. J0 watches the computer's own list of connections while the server
   works: where anything goes out, the plan stops there.
4. **Nothing of a request is written to the disk by the engine**: `--keep-disk 0`, `--no-store`, no `--metrics` file, no
   `--monitor`, no `--test` page. The chat's rule that nothing of a chat is kept holds for the engine too. J0 reads the
   cache folder after a run for anything that holds a request's words.
5. **Everything in the add-on's data folder** (the portable rule): the engine in `data/engine/janas/v<version>`, what it
   learns about the computer in `data/engine/janas/cache` (`--cache-dir`; disposable), the JNS files in the models folder
   with the other models. Never `%LOCALAPPDATA%\janas` or `%APPDATA%\janas`, which belong to a Janas the user may have
   installed themself and are never touched. A portable copy carries all of it; what the engine learned is measured again
   on another computer.
6. **NVDA and the computer keep their room.** Janas takes all free memory unless told otherwise, and a screen reader that
   is pushed into swap leaves a blind user with nothing. So VisionClaw always gives `--cache` (and `--reserve` where J0
   shows what it does), worked out by plain code from the free memory at that start, less the room `fitcheck` leaves for
   Windows, NVDA and the other engine; the engine runs below normal priority, as `vcengine.exe` does; and J0 measures NVDA's
   own speed with a stand-in beside it, as was done for llama.cpp on 2026-12-06. Never start it without a memory limit.
7. **Accuracy first** (what the owner cares about most): `--quality high` unless measuring shows `medium` or `low` no worse
   on VisionClaw's sets; never Janas's own default of `low` unmeasured. A user's wish for speed, kept as a memory, may lower
   it only where that was measured.
8. **Plain code decides, from facts read on this computer** (rule 7): which build, which engine and which options. No
   number for one computer: every threshold is a named constant made from a file's own facts (what it holds in memory) and
   the spare room `fitcheck` already counts. A model never chooses a build or an engine.
9. **Tested on the user's own computer before it is used** (as the engine rule says of a newer llama.cpp): it must start,
   answer one small question in VisionClaw's form, and be timed against llama.cpp with the same file where both can run it.
   A build that fails is not used, and that is said.
10. **Every request can be stopped**, also a calibration, a warm-up and a download. A stop closes the stream; J0 checks
    that the engine then stops working.
11. **Never cut off speech and braille, never break NVDA, no C in NVDA**: the engine is a separate program in VisionClaw's
    job object, as llama.cpp is. Nothing of it is loaded into NVDA's process.
12. **The engine's licence is kept.** Janas is under the GPL, version 3 or later; VisionClaw is under the GPL, version 2 or
    later. It is not built into the add-on and not shipped inside it: it is downloaded on request as its maker's own file,
    its `LICENSE` kept beside it, and the question before the download names its licence and where its source is.
13. **One model is never called two**; the user hears which engine runs a model in plain words ("llama.cpp", "Janas-LLM"),
    from plain code; and every sentence is for a blind user: keys every keyboard has, nothing that needs sight, no terminal.
14. **No generation is the last one.** The set-up is written for "a model family with several builds and engines", with
    Qwen 4 as the first family in its table; the generation is read from the name, as everywhere (the rule of 2026-12-06).
15. **Tests never download or run an engine**: stand-ins for GitHub, Hugging Face, the engine's programs and its server.
    A real download and run is done only with the owner's yes at that moment, and never while another session measures on
    the graphics card. New test files are added to `tests/run_all.py` by name in the same change.

## Questions for the owner before J0

- **JQ1. May a developer session download Janas once to this computer to measure it?** One file,
  `janas-windows-x86_64.zip`, 78.4 MB, from GitHub's release of `prabanta-dev/janas`, checked by its SHA-256; unpacked into
  a scratch folder, run from a terminal outside NVDA with its files kept in that folder, deleted after measuring unless he
  says keep it.
- **JQ2. Which models to measure with.** Proposed: first the Qwen4 35B A3B GGUF that is on his disk (which quant it is, is
  read on the day), which Janas opens as it is, so that nothing more is downloaded; then, with his yes, LookAtMyQuant's
  14.7 GB build as a JNS file (21.7 GB and its 0.9 GB block), which is the build this plan is about; and the smallest
  Qwen3.5 GGUF if one is on the disk.
- **JQ3. The publishers.** `prabanta-dev` (the JNS files) is new. `shinmegamiboson` (LookAtMyQuant's own packs) is needed
  only if JQ5 is answered with a yes. LookAtMyQuant's model pages state no licence; the files made from them say Apache 2.0
  for the weights and MIT for the quantizer. Is that enough for him, or should the maker be asked to state it first? Claude
  writes to nobody on his behalf.
- **JQ4. The quants.** His rule is Q4_K_M and Q6_K for every model, Unsloth's dynamic quants, and "nothing below
  UD-Q2_K_XL". LookAtMyQuant's builds are of another kind (2 to 4 bits, trellis). May the two converted builds be offered,
  marked "not measured with VisionClaw" until they are? And for 8 GB computers: may UD-IQ1_M be offered there, against his
  rule of 2026-12-15, or does that rule stand? Recommended: the two LookAtMyQuant builds yes; UD-IQ1_M no, unless J0 shows
  that it fills in VisionClaw's forms as well as the others. These builds exist in one form each: there is no Q4_K_M and
  Q6_K pair of them, and he is told so here, as the rule on quants asks. The GGUF files keep both quants, and Janas's own
  pages say it reads the Q4_K, Q5_K, Q6_K and Q8_0 types; whether it opens every dynamic quant VisionClaw offers is tried
  in J0.
- **JQ5. LookAtMyQuant's own runtime.** Recommended: leave it out, for the reasons in the verdict. The other answers: measure
  it once on his RTX 5060 (a Python and PyTorch of its own in a scratch folder, about 20 GB for the 3.5 GB or 5.3 GB split;
  nothing built into VisionClaw), or plan it as a third engine for NVIDIA cards only.
- **JQ6. Pictures while Qwen 4 runs in Janas.** Recommended: the set-up suggests Qwen 4 in Janas for the job that plans and
  writes, and a small Qwen model that sees, in llama.cpp, for pictures, sized by the same scan; where the computer holds
  only one of them at a time they take turns, as two models do today. The other answer: Qwen 4 in Janas only where the user
  says pictures are not needed.
- **JQ7. Calibration.** Janas offers to calibrate a model once, for minutes to tens of minutes. Recommended: VisionClaw asks
  first, says about how long, shows it as a job that can be stopped, and uses the model uncalibrated meanwhile and after a
  no.
- **JQ8. An "Automatic" choice of engine**, which uses for each model the engine VisionClaw's own test found faster on this
  computer. Recommended: built, and offered only after J8 measured it; the default stays llama.cpp until he says otherwise.
- **JQ9. Which engine plan first**: this one (J0) or Magnitude (M0). They share J2 and the combo box.

## The owner's answers (2026-12-21)

Asked one at a time in the session that wrote this plan, each with its choices, the recommended one first. The words in
quotes are the answer he chose. What follows from each is this plan's reading of it; where a later session is not sure
what an answer covers, it asks him, and never widens one.

- **JQ1, the engine downloaded once to measure: "Yes, then delete it (Recommended)".** A session may download
  `janas-windows-x86_64.zip` once from GitHub's release of `prabanta-dev/janas`, check its size and SHA-256, unpack it into
  a scratch folder, run it from a terminal outside NVDA, and delete it when the measuring is done. His yes was for the file
  as it stood that day (78 MB, release `v2026.12.16`). The session that downloads says first which release it takes, with
  its size; where that is a newer release, it tells him the new figures before it downloads. Nothing is installed in NVDA.
- **JQ2, the models to measure with: "Both (Recommended)".** First the Qwen4 35B A3B GGUF on his disk, with no download;
  then LookAtMyQuant's 14.7 GB build as a JNS file, downloaded from `prabanta-dev/Qwen4-35B-A3B-LookAtMyQuant-JNS`
  (`qwen4-35b-a3b-lamq-14.7.jns`, 21.7 GB, and `qwen4-35b-a3b-lamq-mtp-q8.jns`, 0.9 GB), each checked against its SHA-256,
  into the session's scratch folder, not into VisionClaw's models folder. At J0's decision gate he is asked whether those
  22.7 GB are kept or deleted. The 19.1 GB build is not downloaded for J0. The smallest Qwen3.5 GGUF on his disk, which
  JQ2 above also proposes, was not in the question as it was put to him: it needs no download, and the J0 session asks him
  before it measures with it.
- **JQ3, the publishers: "Yes, prabanta-dev only (Recommended)".** VisionClaw may offer JNS files from `prabanta-dev`,
  whose pages state a licence. Nothing is ever downloaded from `shinmegamiboson`'s pages, which state none. A label says
  that such a build was quantized with LookAtMyQuant.
- **JQ4, the quants: "LookAtMyQuant yes, 1-bit no (Recommended)".** LookAtMyQuant's 14.7 GB and 19.1 GB builds may be
  offered, marked as not measured with VisionClaw until they are, and never suggested before that. Unsloth's UD-IQ1_M
  stays out, and so does every other build below his floor of 2026-12-15 ("nothing below UD-Q2_K_XL", never an IQ quant):
  `Qwen4-35B-A3B-UD-IQ1_M-JNS` and `Qwen4-35B-A3B-GSQ-RCO-JNS` are not offered. The Q4_K_M as a JNS file
  (`Qwen4-35B-A3B-JNS`) is within his rule on quants; whether it is offered beside the GGUF, which Janas opens as it is,
  is put to him at the decision gate with what J0 measured.
- **JQ5, LookAtMyQuant's own runtime: "Leave it out (Recommended)".** It is not put into VisionClaw and not measured. The
  line of J0 that would have tried it is struck. So LookAtMyQuant's 3.5 GB and 5.3 GB split builds, its 11.4 GB build and
  its current "v4" builds are not offered on Windows by VisionClaw, unless a later Janas reads them; the set-up says so in
  plain words on a computer they were made for.
- **JQ6, pictures while Qwen 4 runs in Janas: "A small seeing model beside it (Recommended)".** The set-up suggests Qwen 4 in
  Janas for the job that plans and writes, and a small Qwen model that sees, in llama.cpp, for pictures, sized by the same
  scan; where the memory holds only one at a time, they take turns.
- **JQ7, calibration: "Ask first, say how long (Recommended)".** VisionClaw asks before a calibration, says about how long
  it takes, shows it as a job that can be stopped, and uses the model uncalibrated meanwhile and after a no.
- **JQ8, an Automatic choice of engine: "Build it, llama.cpp stays default (Recommended)".** Automatic is built and offered
  only after J8 measured it. The default is llama.cpp and stays so until he says otherwise. **Changed by him on 2026-12-22**, after J8
  had measured both engines: asked "Shall I leave the Automatic choice of engine out, and write that decision into the plan?", he said
  **"yes, leave it out."** On his computer it would always have picked llama.cpp. The user still chooses the engine, Janas is still
  suggested only with little memory, a fast drive and no card, and a timing on the user's own computer still decides what is suggested
  there. Take it up again only at his word, for instance when somebody with a small computer reports that Janas is faster there.
- **JQ9, which engine plan first: "Janas first (Recommended)".** This plan is carried out before Magnitude's. J2 and the
  combo box are built here, for more than two engines; `docs/PLAN-magnitude.md` stays as it is and adds its choice later.

**What these answers do not yet give.** The two exceptions under "Local only" for the add-on's own code (rule 2) are
written into `CLAUDE.md` only when J1 and J4 are built, after he has said at J0's decision gate that the plan goes on. His
yes to JQ1 and JQ2 is for a developer session's two downloads to measure, and for nothing else.

**Which Claude model does this work.** The owner, 2026-12-21, after the answers above: "I think opus 5.6 at high should be
used for all this." So every session that carries out this plan, J0 to J10, is Claude Opus 5.6 at high thinking effort,
never max, and so is any subagent it starts (this plan's reading of "all this"). A session that is another model says so
before it begins. The prompt in `next_prompt.md` names it.

## What the user meets

Everything here is plain code's, said through NVDA, worked with the keyboard.

1. **Asking for it.** In the Ask VisionClaw window: "set up Qwen 4 for this computer", "which Qwen 4 fits my computer",
   "what is the best model for this computer". In the models window: a button, "Find the best fit for this computer". Read
   by plain code (`bestfit.wish`), kept narrow, a job of its own that is sure and whole; a how-question is answered and
   starts nothing.
2. **What VisionClaw found**, in a read-only edit box that can be read line by line: the memory and how much is free now,
   the processor and its kind, each graphics chip with its memory, the drive of the models (its kind, its free room, how
   fast it read just now), and whether Windows is new enough for Janas.
3. **The suggestion**, first in a list: one build with one engine, and why, in one or two sentences made from the facts
   ("14.7 GB build in Janas-LLM: it fits your 16 GB of memory whole; the larger builds would be read from your drive while
   they answer"), with what to expect: a speed said as a rough guess or as measured, the wait before the first word of a
   long request, how much is downloaded and how long that may take, and what it cannot do (no pictures).
4. **Every other choice** below it in the same list, each with its own sentence and what to expect, the ones that are too
   heavy for this computer said to be so. Nothing is left out because of the computer.
5. **One question** before anything is downloaded, which names every file, its size, where it is from, its licence, and for
   the engine that its maker has run it on few Windows computers. The downloads are jobs on the board: NVDA+Alt+P says how
   far, NVDA+Alt+X stops, and a stopped download is taken up again.
6. **The test on this computer**: the engine starts with the model, answers VisionClaw's small form, and is timed. The user
   hears what it measured, and beside llama.cpp where both ran the same file. Where it fails, that is said with what was
   kept and what was not, and the next choice is offered.
7. **In use**: "which models do you use" names the engine of each model; a first start says that the engine is filling its
   memory, from plain code, with the status updates; "switch to Janas", "use llama.cpp again", "update the Janas engine",
   "remove the Janas engine" and "undo that" work in words.
8. **The same in the settings**: the combo box "Engine the models run in" (llama.cpp, Janas-LLM, and Automatic once
   measured), with its label in both help files.

## The scan: what is read about the computer, and from where

`hardware.py`, `claw/processor.py`, `claw/backend.py` and `claw/fitcheck.py` already read most of it. J3 adds what is
missing. Every Windows function and constant is read on Microsoft Learn on the day and named above the code with its page,
never written from memory; everything is read on the computer, and nothing about it is sent anywhere.

| Fact | Today | Added in J3 |
|---|---|---|
| Memory in all, and free now | `hardware.memoryGb`, `freeMemoryGb` | read again at every start of the engine, for its `--cache` |
| Graphics chips, which is a card with memory of its own, their memory | `hardware.graphicsAdapters`, `backend.listDevices`, `isDedicated` | what Janas's own `vkcheck` says of each chip: usable, or why not |
| Processor: cores, efficiency cores | `claw/processor.py` | x64 or ARM64 (`engines.arch`); the instruction sets a model engine uses (AVX2, the AVX-512 kinds, AVX-VNNI; on ARM the dot-product ones), from Windows' own function for processor features, held against the line Janas's own report gives |
| Drive of the models: SSD or hard disk, free room | `hardware.diskFacts` | the kind of connection (NVMe, SATA, USB), from Windows' storage property query; and how fast it reads, measured by reading part of a model file that is there, uncached, for a few seconds: only reading |
| Windows version | | new enough for Janas (10, 1903 or later), from Python's own `sys.getwindowsversion` |
| On battery or plugged in | | said, never decided on: a laptop on battery is slower |
| The user's own choices | the graphics setting, the model picks, a memory about speed | read as they are |

The facts are one plain record (`fitcheck.machine`, widened), so that the tests can make up computers.

## The decision: which build and which engine

Plain code (`claw/bestfit.py`), from the record above and from a table of builds that is data. A row of the table is one
build with one engine: the family and generation read from its name, its files, what it holds in memory and what stays on
the disk (from the files' own facts, as `memoryGb` and `onDemand` are today), whether it reads pictures, what the engine
needs (a kind of processor, Windows version, an SSD), and what was measured, where and when.

**The order of the ladder** (each step is a claim until J0 and J8 measured it; the measured figure then takes the place of
the guess, on computers like the one measured, as `fitcheck.MEASURED` does):

1. **The model fits the card and the memory together with room to spare** (as `fitcheck.check` counts): the GGUF in
   llama.cpp, as today. Janas with the same file is listed second, and comes first only where the test on this computer
   measured it faster.
2. **It does not, but a build that the memory holds whole exists**: the largest such build (19.1 GB, else 14.7 GB of
   LookAtMyQuant's, by what each holds plus the spare room) in Janas. More exact before smaller: accuracy first.
3. **No build fits the memory whole, and the models are on an NVMe SSD**: the Q4_K_M GGUF in Janas with its experts read
   from the drive, the user told that speed depends on the drive and what it just measured. Asked about where the guess is
   slower than speech.
4. **A slower drive or a hard disk, or too little memory for the parts that must stay in it**: Qwen 4 is said to be too
   heavy for this computer in the words `fitcheck` uses, a smaller Qwen model is suggested first, and Qwen 4 stays in the
   list to be chosen.
5. **The processor or Windows is one Janas does not run on**: llama.cpp's rows only, and the reason said.

**Then the test decides** (rule 9). What it measured is kept as data in `data/engine/janas`, with the build, the engine's
version, the chips and their drivers; it is done again after a new engine, a new driver, a new chip or changed memory, and
the suggestion follows what was measured here.

**The engine's options are plain code's too** (`janas.engineArgs`), from the same record: `--cache` from the free memory
(rule 6); `--no-gpu` where `vkcheck` says the chip computes wrongly or the user's graphics setting is "Processor only";
`--quality` (rule 7); `--ctx` from `runtime.contextCeiling`; `--parallel 1`; `--think off` unless the request asks;
the prediction block only where J0 measured that the user hears the answer sooner with it (for llama.cpp it did not,
`docs/PLAN-qwen4.md`).

## Phases

Each phase ends with its tests passing, `docs/STATUS.md` saying what was run and how, `docs/WHERE-WE-ARE.md` and
`next_prompt.md` brought up to date, and the owner told what is next with the next prompt printed whole in the chat.

### J0. Measure it on the owner's computer, from a terminal (JQ1 and JQ2 are answered: yes to both)

Nothing in the add-on changes; one live script, `tests/live_janas.py`, starts the server from a scratch folder as VisionClaw
would and talks to it. Not in `run_all.py`.

- Download the zip once with his yes, check its size and both SHA-256s, list what is in it, read every licence file and
  `dist/README-windows.md` as shipped. Write down which files `janas-server.exe` needs to start alone.
- `vkcheck` on the RTX 5060 and on the chip built into the AMD processor; `jns_check` and the server's `/v1/models` on the
  GGUF on the disk: does Janas take the very file VisionClaw downloaded, both of its parts, with its quant.
- Start `janas-server` with a free port, a key, `--no-web --no-mcp --no-store --keep-disk 0`, `--cache-dir` in the scratch
  folder and a `--cache` limit. Watch the computer's connections for its process the whole time (`Get-NetTCPConnection`):
  nothing may go out. Afterwards read the scratch folder and `%LOCALAPPDATA%\janas`, `%APPDATA%\janas` for anything it
  wrote, and for any word of a request.
- VisionClaw's requests: every schema `claw/llm.py` and the tools send (admitted, enforced, answered); thinking off and on;
  `seed` giving the same answer twice; a small model's three votes; a stream stopped half way and whether the engine
  stops; `usage.janas` mapped to what `claw/speed.py` and `claw/pace.py` read. Its page says it takes llama.cpp's four
  DRY fields under the same names: J0 checks that `engine.ANTI_LOOP` is taken as it is and does what it does in
  llama.cpp, and that an answer asked for with it off (`exact=True`) copies names and numbers. `engine.RepeatGuard`
  stays either way.
- Speeds, one engine at a time, nothing else on the card, each three times, with the request of 2,235 pieces of
  `docs/PLAN-qwen4.md`: ready after a start, the first start and the second, the wait before the first word, pieces a
  second read and written, memory and graphics memory; against llama.cpp b13581 with VisionClaw's own options on the same
  file. With the card, with `--no-gpu`, and with `--cache` held at 8 and at 16 GiB to stand in for smaller computers (said
  to be a stand-in: the owner's processor and SSD are not a small computer's).
- `--quality high`, `medium`, `low`; calibrated and not, with how long a calibration takes; the prediction block on and off.
- NVDA beside it: the stand-in for NVDA from 2026-12-06 measures its own speed while Janas reads and writes, with and
  without the memory limit and below normal priority.
- With JQ2's yes: LookAtMyQuant's 14.7 GB build as a JNS file, the same measurements.
- Where an abliterated GGUF twin is on the disk: whether Janas opens it as it opens its model (every model is offered with
  its twin, and no twin exists as a JNS file).
- With his yes for the time it takes: every routing and answer set (`tests/eval_all.py`) with Qwen 4 on both engines, from a
  frozen copy, compared request by request.
- LookAtMyQuant's own runtime is not tried: JQ5 was answered "Leave it out".
- **Decision gate.** The numbers go to `docs/STATUS.md` ("Janas-LLM measured") and to the owner. He decides whether to go
  on, with which builds. Where it does not start, goes online, pushes NVDA aside, or is neither faster nor lighter than
  llama.cpp in any case measured, the plan ends here and says why.
- *Done when* every line above has a number or a plain "could not be run, because", and the owner has answered the gate.

### What J0 measured (2026-12-21), and the decision gate

The tables, what was checked and what was not are in `docs/STATUS.md`, "Janas-LLM measured". In short, against llama.cpp b13581 with the same Qwen4 file:

- **On the owner's computer** a long request got its first word after 4 seconds in llama.cpp and after 33 in Janas at its best with the card (calibrated), 30
  without the card; writing was slower too. LookAtMyQuant's 14.7 GB build took 64 seconds.
- **With the memory of a 24 GB computer and no card**, llama.cpp was still faster in everything.
- **With the memory of a 16 GB computer and no card**, Janas read a long request in 35 seconds where llama.cpp took 78; short questions and writing were
  as fast or faster in llama.cpp. LookAtMyQuant's build took 94 seconds there.
- Forms, seeds, the setting against repeating, thinking, the key, nothing online, nothing of a request on the disk, NVDA beside it: all as wanted. On one routing set
  both engines gave the same answers, request for request.

So the ladder in "The decision" does not hold as it was written: step 2 (LookAtMyQuant's build where the memory holds it whole) is the slowest way there is, and step 3
helps only with long requests on little memory. The scan (J3) and the set-up (J5, J7) do not need Janas: they can suggest a build of Qwen 4 for llama.cpp.

**Put to the owner at the gate**: whether the plan goes on, and with what; whether the 22.7 GB JNS file is kept; whether the Q4_K_M as a JNS file is offered.
**His answers** (2026-12-21, in the evening): "Go on with Janas too" (the whole plan is built; Janas is a second engine the user can choose,
never suggested except on a computer with little memory and no card); the 22.7 GB file: "Delete it" (deleted the same evening); the Q4_K_M in
Janas's own format: "No" (`prabanta-dev/Qwen4-35B-A3B-JNS` is not offered; Janas opens the GGUF VisionClaw already downloads).

### J1. The engine as plain code (`claw/janas.py`), no NVDA imports

After `claw/engines.py`: the release list and which release may be taken (rule 2); the one file name for the processor's
kind (`engines.ARCHES`); size and both SHA-256s or refused; fixed hosts; which files of the zip are kept and a refusal of a
zip laid out otherwise; what the engine says of itself (its version, the options its help names, held against the list
VisionClaw starts it with, as `engines.FLAGS` is); `engineArgs` and the environment (rules 3 to 7); which engine folder is
used; what the words ask (`janas.wish`: get, update, switch to, switch back, remove, which engine); every sentence.
`tests/test_janas.py`: all of it with stand-ins, and a case that fails where `brebus`, `janas-get`, a test tag or another
repository would be taken, where `--no-web`, `--no-mcp`, `--keep-disk 0`, `--no-store` or `--cache` is missing from a
start, and where the sources or hosts change.
*Done when* the test passes and names every option of rules 3 to 7.

### J2. One way to talk to either engine (`engine.py`); shared with Magnitude's M2

The process part of `engine.Engine` made to serve a kind of engine given as data: the program and its arguments, the health
address and what its answer means (`ready`, `warming`, `calibrating` for Janas), the chat address, the key in the request's
header, what is left out of the body and what is mapped back (`reasoning_content`, the timings). The engine stays in
VisionClaw's job object and below normal priority. Written for more than two kinds, so that Magnitude adds a row.
Tested with a stand-in server that answers as `docs/serving.md` says Janas answers, stream and no stream, and with every
existing engine test unchanged for llama.cpp.
*Done when* llama.cpp's tests pass untouched and the stand-in Janas passes the same request tests.

### J3. The scan (`hardware.py`, `claw/fitcheck.py`)

The table "The scan" above, each fact with its Microsoft Learn page named. Made-up computers written before the test is
run, as `tests/test_modelpick.py` does: the owner's; a desktop with a 24 GB card; a laptop with 16 GB and only a built-in
chip on an NVMe SSD; the same on a SATA SSD; 8 GB with a hard disk; 32 GB with no card; Windows on ARM; an older processor
without AVX2; an Intel Arc card that `vkcheck` refuses; a portable copy on a USB drive.
*Done when* each made-up computer gives the record written down for it beforehand, and the real scan of the owner's
computer, reading only, says what `docs/STATUS.md` already records of it.

### J4. The builds as data (`claw/catalog.py`, `tools/read_janas_builds.py`)

A catalog entry may say its format (`gguf`, as every entry today, or `jns`) and the engines that can run it. The JNS files
the owner said yes to are read from Hugging Face's API by a tool, as `tools/read_unsloth_quants.py` reads Unsloth's, and
written into a data file, never by hand: revision, size and SHA-256 of each file, the block that goes with it, what it
holds in memory. `checkEntry` takes a JNS file only from `prabanta-dev` and only built in; `publishedList` leaves them out
of `models.json` (an older VisionClaw cannot read one); never suggested or picked (`suggestable`) until measured and said
yes to. Labels in plain words (`dialogs.modelLabel`, `quantLabel`): "LookAtMyQuant's 14.7 GB build, for the Janas-LLM
engine, text only, not measured with VisionClaw". Which GGUF files Janas can open is asked of the engine in use and kept
beside the model, as `knownArchitecture` is, never written from memory.
*Done when* the entries pass `checkEntry`, a JNS file from another publisher or from a fetched list is refused by a test
that fails on the old code, and the models window lists them with their sizes.

### J5. The decision (`claw/bestfit.py`) and what it says

The ladder above as plain code over the table of builds and the record of the computer; the suggestion with its reason;
every other choice with its sentence; what to expect (`fitcheck` widened for Janas: where the model would be, a rough speed
guess said as one, the wait before the first word); the question before the download. No model is asked.
Two sets of made-up computers with the build and engine each must get, written before the code, one to write from and one
held out; a case for every step of the ladder and every refusal.
*Done when* both sets give what was written first, and no sentence names a key, a colour or anything that needs sight.

### J6. Getting, updating, testing and removing the engine (`janasupdate.py`, on NVDA's side)

After `engineupdate.py`, with the same rules: only when asked, a question that names the file, its size, where it is from,
its licence and that few Windows computers have run it; a download that can be stopped; unpacked into a folder of its own
that is swept if NVDA closes in the middle; tested with the user's own model before it is used (rule 9); an older Janas
deleted once the new one works; a build that fails not used and not offered again; "undo that" and "use llama.cpp again"
set the engine back; removing it says what was deleted and how much room came free. The daily look is the user's choice
and off by default. `tests/test_janas_update.py` with stand-ins for GitHub, the zip, the programs and the models.
*Done when* every ending (done, failed, stopped, a no, NVDA closed) leaves no stray folder, shown by tests.

### J7. Where it is used (`runtime.py`, `modelpick.py`, `advice.py`, `dialogs.py`, `settings.py`, the set-up's window)

`runtime` starts the chosen engine for each job, with a model that sees in llama.cpp beside Qwen 4 in Janas where JQ6 says
so, the memory of both counted once; never switched in the middle of a request; a model that does not start in Janas is
said, and llama.cpp is asked about for this time, never switched by itself. The combo box and its words (`engines.wish`
widened); the set-up's window (a read-only edit box, a list, Download, Close) and its job `best_fit`; `model_info` and
NVDA+Alt+P name the engine; `busy.py` says warming and calibrating; `modelpick` and `advice` never choose Janas until J8.
Tested with the real wxPython and stand-ins for NVDA's gui, as `tests/test_skills_window.py` does.
*Done when* a whole set-up runs from the words to "ready" against stand-ins, by keyboard alone, and every label is in both
help files.

### J8. Measured on the sets (rule 7)

**Done on 2026-12-21 at night, in the short form** (the owner: "Yes, short run"): the largest routing set and the five answer sets, Qwen 4 on both
engines, 244 of 255 right on each, Janas taking 1.9 times as long; VisionClaw's own code got, tested, used and removed the real engine
for the first time, and three faults came to light and were corrected (`docs/STATUS.md`, the last part). Not measured on Janas: the other routing sets but
`requests6` (J0), the live scripts, another model. No row was put into `advice.MEASURED`: nothing about what is suggested changed. What stands below is the
plan for the long form.

The smallest and the largest model on the disk that Janas runs, on both engines, every routing and answer set and the live
scripts that matter (`live_codeplan.py`, `live_universal.py`, `live_speed.py`), one frozen copy, request by request. Rows in
`advice.MEASURED` and `fitcheck.MEASURED` with the engine named. What is suggested follows only what was measured, with
the owner's yes; what was not measured is said: any computer but the owner's.

### J9. Help, notes, rules

`README.md` first, then `python tools/write_help_html.py`: what the Janas-LLM engine is, the set-up and its words, the
combo box, what each build is in plain words, what it cannot do (no pictures for Qwen 4, a model larger than the memory
needs an NVMe SSD), how to remove it. A note in `claw/knowledge` with a gate. The changelog's points with the words to
say. The two exceptions and the rule on this engine written into `CLAUDE.md` in the owner's words.

### J10. Inside NVDA, by other users, remotely

**Changed by the owner on 2026-12-21**: "I will have others do the walkthrough remotely later on, then they can make issues and pull
requests." They follow `docs/TESTPLAN.md`; a session reads their issues, corrects what broke with a test that fails on the old code, and reads
a pull request whole, as somebody else's code, before it runs or merges any of it. A step is ticked only from a report that says it was run,
with who reported it. What stands below was the plan before that.

Installed only with his yes; `docs/TESTPLAN.md` gets a section. A test build goes out as a full release marked Latest, for
other NVDA users to try on the computers this plan is for and the owner does not have: 8 and 16 GB of memory, no card, a
built-in chip, Windows on ARM. What they find is theirs to send; VisionClaw sends nothing.

## What was built (2026-12-21, at night), and where it differs from the phases above

J1 to J7 and J9, by Claude Opus 5.6 at high effort. Every test is with stand-ins; VisionClaw's own code has not yet fetched or
started the real engine, and nothing ran inside NVDA. Where it differs:

- **Only mixtures of experts run in Janas** (`runtime.inJanas`). A dense model gains nothing from an engine that keeps experts in
  memory, so it always stays in llama.cpp, also where Janas is chosen.
- **A model that does not start in Janas** is said, with the words "use llama.cpp again"; no question about llama.cpp "for this
  time" is put.
- **"Best model for this computer" stays with the older suggestion of models** (`advice.py`); the set-up is reached by words that name
  Qwen 4 or "the best fit for this computer", and by the button in the models window.
- **The calibration is a job of its own**, "calibrate Janas"; the sentence after a download names it, and nothing asks about it unasked.
- **Not built**: a daily look for a newer Janas; the choice Automatic (JQ8, left out at his word on 2026-12-22); a speed of Janas's own while it answers in the
  status update (the update names the engine).
- The suggestion on a computer with a card, or with 32 GB and no card, is llama.cpp; Janas is suggested only with little memory, a
  fast drive and no card. That rests on one computer whose memory was filled to stand for smaller ones, and on no real one.

## What could stop it

- It does not start on the owner's Windows, or its Vulkan path computes wrongly on his chips.
- It goes online, or writes a request's words to the disk, with the options of rules 3 and 4 given.
- It pushes NVDA aside even with a memory limit and below normal priority. That ends it: a screen reader comes first.
- It is neither faster nor lighter than llama.cpp b13581 in any case measured here.
- VisionClaw's forms or answers are worse on it.
- It changes too fast: several releases a week, a command line that "still changes". A pinned release and VisionClaw's
  own test before use are the answer; the owner may still decide the churn is not worth it.
- LookAtMyQuant's builds stay without a stated licence, and the owner decides that is not enough (JQ3). Janas would then
  still be offered for the GGUF files.

## Not checked in this reading

Nothing was downloaded to keep, unpacked or run. The zip's contents are known only from its own README. Which processors
Janas needs at the least (it was developed on one with AVX2 and AVX-VNNI) was not found written down. Whether it reads a
GGUF's projector file for pictures, and whether Unsloth's dynamic quants with the types VisionClaw offers all open, was not
read: J0 tries the files themselves. What `--reserve` does was read only as a name. Whether the server ends when the
program that started it ends was not read; VisionClaw's job object ends it either way. LookAtMyQuant's runtime was read
only as far as its README, its packaging and its two server files. The Reddit thread was not read. Every speed above is
its maker's.

## What the next session does first

1. Read `CLAUDE.md`, the newest part of `docs/WHERE-WE-ARE.md`, and this plan, with "The owner's answers". It is Claude
   Opus 5.6 at high effort, as he asked; where it is not, it tells him before it begins.
2. Read the sources again on that day: the newest release of `prabanta-dev/janas` and its `dist/README-windows.md`, and the
   files of `prabanta-dev/Qwen4-35B-A3B-LookAtMyQuant-JNS` with their sizes and SHA-256s.
3. Phase J0, as his answers to JQ1 and JQ2 allow, and nothing past its decision gate: tell him which release is
   downloaded and its size before the download, measure, give him the numbers in plain words, and ask whether to go on.
