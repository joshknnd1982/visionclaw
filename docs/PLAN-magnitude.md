# Plan: Magnitude as a second engine beside llama.cpp (2026-12-16)

**Status: left out, at the owner's word on 2026-12-22 ("Leave it out")**, after phase M0 was measured on 2026-12-21. Nothing of it is
built and nothing of it is on his computer. It is taken up again only when he asks for it. The plan and `tests/live_magnitude.py`
stay, so that a later version can be measured the same way; the plain code of M1, H1 and H2 was taken out again and can be read in
commit 08d3e1e (`git show 08d3e1e:addon/globalPlugins/visionClaw/claw/magnitude.py`). As written on 2026-12-16: nothing is built, nothing
was downloaded or run, and nothing of Magnitude is on the owner's computer. The rule on the engine says: "Never add it, or another engine, without the owner's yes." This plan is what the
owner says yes or no to, phase by phase. Phase M0 needs his yes before anything is downloaded. The owner forked Magnitude
the same day (`joshknnd1982/magnitude`); the part "The owner's fork" says what the fork is for, and its phases F0 to F6.
Later that day he asked that every user of VisionClaw be able to choose Magnitude, on any computer, with Magnitude adapting
to the hardware it finds there; the part "Every computer VisionClaw runs on" says how, with its phases H1 to H6, and holds
his answers to O8 to O11.

**2026-12-21: another engine plan comes first.** Asked which of the two engine plans is carried out first, the owner chose
"Janas first (Recommended)" (JQ9 of `docs/PLAN-janas-lookatmyquant.md`). This plan stays as it is. The work the two share,
one way to talk to any engine (M2) and the combo box that switches the engine (M3), is built there for more than two
engines; when this plan is carried out it adds "Magnitude" as a choice and does not build that part again.

**2026-12-21, evening: begun at the owner's word** ("implement the features into visionclaw, found in" this plan). His answers
that day: **O1 "Yes, then delete it"** (the engine downloaded once, measured, deleted) and **O2 "Qwen 4 only"** (no model is
downloaded; Qwen4 35B A3B UD-Q4_K_XL is the only chat model on his disk). What was done, and what was found:

- **The engine was downloaded and checked, and has not run a model yet.** Version 0.3.47 (published that day, source commit
  174521b4), `magnitude-icn-base-windows-x64-msvc.tar.gz`, 188,457,681 bytes, SHA-256
  62e0acf2d7b36d8fcf3a732281e389e86fb7e44e6c51be52c8631a7156c7e0da, the same from GitHub and in `magnitude-release.json`.
  It holds eight files: the engine (362 MB, signed), three Microsoft runtime DLLs, the planner's inputs, two NVRTC DLLs and
  NVIDIA's licence. `version --json` and `doctor` work on his Windows; `doctor` says only that the engine loaded, so what it
  sees of the chips is asked of `/api/v1/hardware` instead. Another session was measuring Janas with nearly all the memory
  and the card, so nothing was started.
- **Read in the source, and not as this plan said**: the engine's own chat address is `/v1/chat/completions` (the
  `/inference/v1/...` address belongs to the service around it), `/health` answers without the key, and `installation.json`
  is not in the archive: VisionClaw writes it, `{"schemaVersion": 1, "nativeBuild": ...}` with the build `version --json` says.
- **It raises its worker to normal priority itself** (`inference/service/server/src/priority.rs`), against rule 6. VisionClaw
  must hold it down: a job object with `JOB_OBJECT_LIMIT_PRIORITY_CLASS` (Microsoft Learn: processes in it cannot change their
  priority class). `tests/live_magnitude.py` does so and reads the priority back; not yet run.
- **NVRTC (O3)**: the licence in the download lists `nvrtc.dll` and `nvrtc-builtins.dll`, with their version numbers, among the
  files that may be distributed with an application, under its conditions (section 1.1.2: an application with functions of its
  own, only that application uses them, terms consistent with NVIDIA's; section 1.2 forbids passing the SDK on alone or bringing
  it under an open-source licence). This is what the text says, not legal advice; the owner decides before a release carries it.
- **Built, and taken out again on 2026-12-22**: `claw/magnitude.py` (M1, and the plain code of H1 and H2: what may be downloaded, only from the fork and only a
  release tagged `visionclaw-...`; the archive; the start; the environment; the three configuration files; the ways to run on
  a computer; the sentences) with `tests/test_magnitude.py`, and `tests/live_magnitude.py` for M0. **Nothing in the add-on uses
  it**: no setting, no word and no button reaches it. Reading the CUDA level and the Vulkan version of a computer is not built.
- **Measured the same evening**, see the next part.

**2026-12-21, late: what M0 found, and the decision gate** (every figure: `docs/STATUS.md`, "Magnitude measured"). With Qwen4 35B A3B on
the owner's computer:

- **It went online by itself**, to huggingface.co, with only a local folder of models. The rule stopped the plan there; the owner chose
  "Block it and measure". Its web requests can be sent to a port of VisionClaw's own that refuses them, and then nothing was seen to leave
  the computer. It has no switch of its own for it, so the fork would need one (a new part of F0).
- **It is not clearly faster than llama.cpp**, "the one reason to add it": 1.4 seconds sooner at the first word of a long request, about equal
  at everyday lengths, a little slower at small forms and long answers, and 44 to 97 seconds to get ready where llama.cpp takes 22; six and
  a half minutes the first time. It leaves more memory free (3.4 GB against 0.9).
- **It works**: forms 77 of 78, pictures, thinking, stopping, its key, below normal priority in a job object, nothing kept of a request.
- **It runs Qwen4 on the built-in Radeon chip, where llama.cpp did not start it**, but slower than llama.cpp on the processor alone.
- **Recommended to the owner: do not go on now**, keep this plan and the measuring script, and measure again when a later version is
  faster or can be kept offline by a switch. **His answer on 2026-12-22: "Leave it out".**
- The shared part (M2, M3) was built that evening by the Janas session: `claw/enginekinds.py`, the setting `engineKind`. If the plan goes on,
  Magnitude adds a `Kind`, a line in `enginekinds.KINDS`, its choice in `settings.ENGINE_KINDS` and a case in `tests/test_enginekinds.py`.

## What was asked

The owner, 2026-12-16: "audit this repo. https://github.com/magnitudedev/magnitude ... tell me if this AI inference
engine would be a good fit for visionclaw alongside with llamacpp ... if this inference engine would be a good fit for
visionclaw. make a markdown plan to implement it so we can implement at a later time."

Later the same day: "user must be able to switch between llamacpp and magnitude with a combo box" (M3), and: "I just
forked magnitude now. https://github.com/joshknnd1982/magnitude I want magnitude to be modded, so that it will work with
the abliterated models. and to ensure that when the time comes, it will work fully with multimodal audio and video and
vision models too." (the part "The owner's fork"). And: "all claude development will take place on my own machine,
after claude code git clones it to my pc. Claude must focus only on models running on my machine with magnitude. testing
on other machines must be left up to other people and is out of my hands." (the part "Where the work is done"), and:
"my fork must also work with vulkan too ... most people have igpus." (the same part). And: "I want magnitude to work on any
user's computer, by adapting to the user's computer based on found hardware. Claude must mod magnitude further, so any
user, can choose and use it.", and: "I want everyone who downloads visionclaw to be able to use magnitude if they choose to
do so." (the part "Every computer VisionClaw runs on").

## What Magnitude is

Read on 2026-12-16 on GitHub, through GitHub's API: the repository `magnitudedev/magnitude` at `main`, its documentation
(`docs/`, `inference/docs/`), the source of its server (`inference/service/`, `inference/engine/serving/`,
`inference/engine/chat/`, `inference/engine/families/`), and its newest release `@magnitudedev/cli@0.3.35` (published
2026-12-16, source commit `8d91b1eb6fbf563e664e143a8bee4782c6f2ed47`). Nothing of it was run.

| Fact | What was read | Where |
|---|---|---|
| A local inference engine written in Rust, with its own kernel language and compiler (Seismic) and kernels for Vulkan, CUDA, Metal and the processor | "the Rust engine, the Seismic kernel language and compiler, native kernels for Metal, CUDA, Vulkan and CPU" | `AGENTS.md`, `inference/README.md` |
| Licence Apache 2.0, the same as the Qwen models | GitHub's licence field, `LICENSE` | repository |
| Young and fast-moving: created 2026-06-12; a release almost every day (0.3.28 to 0.3.35 between 2026-12-11 and 2026-12-16) | GitHub's API | releases |
| Windows x64 and ARM64: the processor (x86-64-v2 or newer), CUDA on NVIDIA cards of compute capability 8.0 (RTX 30) and newer, Vulkan 1.3 for the rest (AMD, Intel, older NVIDIA) | the table "Summary" and the Vulkan floor | `inference/docs/compatibility.md` |
| **Its makers have no Windows computer to test on**: Windows is checked by cross-compiling only | "The rig has no Windows host, so code that calls the OS ... is checked for Windows by cross-compiling" | `inference/AGENTS.md` |
| What it is for: a mixture-of-experts model larger than the graphics card, with the experts it uses most on the card, the next in memory, the rest read from the SSD and fetched ahead of time; kernels tuned on the user's own chip; speculative decoding with a small drafter model | README, FAQ | `README.md`, `docs/models.mdx`, `inference/docs/tuning.md` |
| Model families it runs (GGUF architectures): `qwen35` and `qwen35moe` (Qwen3.5 0.8B to 9B, Qwen3.5 and Qwen3.6 35B A3B), `qwen4exp` (Qwen4 35B A3B), `gemma4`, `llama`, and others VisionClaw does not offer | `FAMILIES` and each family's `FAMILY_IDS` | `inference/engine/families/registry/src/lib.rs`, `families/qwen35/src/lib.rs`, `families/qwen4exp/src/lib.rs`, `families/gemma4/src/lib.rs` |
| It does **not** run `qwen2` (Qwen2.5 Coder 0.5B, 1.5B, 7B), `qwen3` (Qwen3 14B, the model for hard cases), `qwen3moe` (Qwen3-Coder 30B A3B) or `qwen3vlmoe` (Qwen3-VL 30B A3B), nor the speech model Qwen3-ASR | no family claims these names | the same files |
| Pictures: the projector files of Qwen3.5 (`qwen3vl_merger`) and Gemma 4 are read; a picture is sent as a base64 data address, never a web address, at most 8 MB | `IMAGE_PLACEHOLDER`, `media.rs` | `families/qwen35/src/family.rs`, `inference/engine/serving/src/media.rs` |
| Sound and video are not taken in | no audio part in the request | `inference/engine/serving/src/chat.rs` |
| It reads the quants VisionClaw downloads: its own test files hold the heads of Q4_K_M, Q6_K, UD-Q4_K_XL and UD-Q6_K_XL files of Qwen3.5 and Qwen3.6 | file names of the test headers | `inference/engine/fixtures/assessment/headers/` |
| An OpenAI-compatible server: `POST /inference/v1/chat/completions`, `GET /health`, streaming as server-sent events | the API reference | `docs/api/endpoints.mdx` |
| Forms are enforced: `response_format` with a JSON schema, by llguidance (`anyOf`, `oneOf`, `pattern` and the rest of JSON Schema admitted; a schema it cannot enforce is refused, not ignored) | "Token constraints use llguidance"; `schema.rs` | `inference/docs/engine/chat.md`, `inference/engine/chat/src/schema.rs` |
| The request takes what VisionClaw sends today: `temperature` (0 to 2), `top_p`, `top_k`, `min_p`, `seed`, `max_tokens`, `enable_thinking`, `thinking_budget_tokens`, `chat_template_kwargs`, `cache_prompt`, `timings_per_token`, `logit_bias` (only -100); thoughts come back apart as `reasoning_content`; the engine's timings come back | `ChatCompletionRequest`, `sampling.rs` | `inference/engine/serving/src/chat.rs`, `sampling.rs` |
| **No DRY setting against repeating.** A field it does not know (`dry_multiplier` and the others of `engine.ANTI_LOOP`) is not refused on the request; it is left unused, without a word | the request structure has no `deny_unknown_fields`; no `dry_` field | `chat.rs` |
| The engine program is `magnitude-inference serve`, started with an address (`--bind`, default `127.0.0.1:8080`), `--exit-on-stdin-eof` (it ends when its parent closes its input), a private key (`MAGNITUDE_ICN_AUTH_TOKEN`), and folders of the caller's choosing (`--model-store`, `--cache-root`, `--local-models-config`, `--devices-config`, `--memory-limits-config`, `--installation`) | `Command::Serve` | `inference/service/server/src/main.rs`, `parent_control.rs` |
| Published on GitHub with a SHA-256 for every file. The engine alone is `magnitude-icn-base-windows-x64-msvc.tar.gz` (178,695,656 bytes) and `...-windows-arm64-msvc.tar.gz` (157,612,507 bytes); `magnitude-release.json` names every file with its size and SHA-256 | the release's assets and their digests | release `@magnitudedev/cli@0.3.35` |
| Its telemetry (OpenTelemetry) goes out only where an environment variable names a place (`MAGNITUDE_OTEL`, `MAGNITUDE_OTEL_ENDPOINT`, `OTEL_EXPORTER_OTLP_*`); `MAGNITUDE_OTEL=1` means a collector on this computer (`127.0.0.1:27686`) | `otlp_endpoints` | `inference/service/server/src/telemetry.rs` |
| A model added from Hugging Face is checked for an update every 6 hours, in the background; a model in a local folder is not | `CHECK_INTERVAL` | `inference/service/models/src/upstream_updates.rs` |
| The CLI and the desktop app update themselves ("updates itself while `magnitude serve` runs"; `autoDownloadUpdates`) | Windows install page, configuration file | `docs/installation/windows.mdx`, `docs/reference/configuration-file.mdx` |
| The first load of a model tunes its kernels on this chip, for up to 60 seconds; the results are kept in its cache | "The serving allowance is 60 seconds for the load's tuning work" | `inference/docs/tuning.md` |
| A model is served with at least 32K of context where its full context does not fit; a hidden option for evaluation sets another | `docs/hardware.mdx`; `--context-tokens` (hidden) | `main.rs` |
| It makes its own plan of what goes on the card, in memory and on the SSD, and unloads a model after an hour without requests (`--model-idle-timeout-minutes`, `never` possible) | hardware page, `main.rs` | `docs/hardware.mdx` |

## Verdict: a good fit as a second engine, for the models it runs; not a replacement

**Why it fits.** It is local, Apache 2.0, a single program VisionClaw can start, watch and end as it starts
`vcengine.exe`, on Windows with Vulkan, CUDA and the processor. Its server takes nearly the same request as llama.cpp's,
forms included, and gives thoughts and timings back the same way. It runs the families VisionClaw uses most: Qwen3.5,
Qwen3.6, Qwen4 and Gemma 4, with pictures. And what it is built for is VisionClaw's weakest case today: a mixture of
experts larger than the card, such as Qwen4 35B A3B on the owner's 8 GB card, where llama.cpp writes about 21 pieces a
second and reads a long request slowly (`docs/PLAN-qwen4.md`, `docs/STATUS.md`). It is unlike PolyStrata, which the owner
left out on 2026-12-15: no Python server, no CUDA from pip, not NVIDIA and AMD only, and a grammar decoder of its own.

**Why llama.cpp stays.** Magnitude runs neither Qwen2.5 Coder, nor Qwen3 14B, nor Qwen3-VL, nor Qwen3-Coder, nor the
speech model; it has no DRY setting, which VisionClaw gives llama.cpp against a model stuck repeating (`engine.ANTI_LOOP`); its makers have not run it on Windows; and it
is six months old and changes every day. So llama.cpp stays the engine of every model, and Magnitude is offered per model,
as the user's choice, only for the families it runs, and suggested only where it was measured better here.

**What is not known until it is measured on the owner's computer**: whether it starts there at all, whether it is faster
than llama.cpp b13030 or b13344 on the same files, whether its forms give the same answers on VisionClaw's sets, how much
memory and time its first load takes, and whether it stays off the internet with local models only. Phase M0 finds out,
and the owner decides after it whether to go on.

## Rules it must keep (the owner's rules in `CLAUDE.md`, applied to it)

1. **User choice** (rule 5): the user switches between llama.cpp and Magnitude with a combo box (the owner, 2026-12-16:
   "user must be able to switch between llamacpp and magnitude with a combo box"; M3 says how it works). llama.cpp is its
   default; Magnitude is never forced, never hidden, and suggested only after measuring and the owner's yes. It is offered
   to every user, on every computer VisionClaw runs on (the part "Every computer VisionClaw runs on").
2. **Local only**: a new exception under "Local only", which only the owner can give. Proposed wording: only when the user
   asks, after a question that names the file, its size and where it is from; only GitHub's releases of the owner's fork
   `joshknnd1982/magnitude` once it publishes its own (the fork's rule 6; until then, for M0 only, upstream's
   `magnitudedev/magnitude`); only the file `magnitude-icn-base-windows-<x64|arm64>-msvc.tar.gz` of one release, with the
   size and SHA-256 GitHub gives (checked also against the release's `magnitude-release.json`); never the CLI, the desktop
   app or `install.ps1`; never at start-up unless the user chose the daily look, as for llama.cpp.
3. **Nothing goes online from the engine.** VisionClaw gives it only its own models folder as a local root, never a model
   "added from Hugging Face", never a Hugging Face sign-in; it starts the engine with every `OTEL_*` and `MAGNITUDE_OTEL*`
   variable taken out of the child's environment; it never starts the CLI, so nothing updates itself. Phase M0 checks with
   the computer's own list of connections that nothing goes out; if anything does, the plan stops there.
4. **Everything in the add-on's data folder** (the portable rule): the engine in `data/engine/magnitude/<version>`, its
   kernel cache in `data/engine/magnitude/cache` (disposable, as its makers say), its configuration files written by
   VisionClaw into `data/engine/magnitude/config`; never `%USERPROFILE%\.magnitude`, which belongs to a Magnitude the user
   may have installed himself and is never touched.
5. **Plain code decides, from facts read here** (rule 7): which engine may run a model is read from the engine's own report
   of a model file (its inspection through its API, or `doctor`), never from a list written from memory; how long to wait
   for a first load (the 60 seconds of tuning) comes from `claw/pace.py` and is said by `claw/busy.py`.
6. **The engine never takes the machine**: below normal priority, as `vcengine.exe`; its threads and memory limits set by
   VisionClaw (`--memory-limits-config`, the worker's `--threads`) from `claw/processor.py` and `claw/fitcheck.py`, so that
   NVDA's speech and the other engine keep their room. Measured, not guessed.
7. **Every request can be stopped**; a stop closes the stream, which ends the request in the engine (its disconnect
   cancels generation, `chat.md`). Checked in M0.
8. **Never cut off speech and braille, never break NVDA**: the engine is a child process outside NVDA, as llama.cpp is.
9. **Tests never download or run it**: stand-ins for GitHub, the engine's program and its server, as
   `tests/test_engine_update.py` does for llama.cpp.
10. **One model is never called two**, and the user hears which engine runs a model only in plain words ("Magnitude",
    "llama.cpp"), from plain code.

## Questions for the owner before M0

- **O1. May VisionClaw's developer session download Magnitude's engine once to this computer to measure it?** The file is
  `magnitude-icn-base-windows-x64-msvc.tar.gz`, 178.7 MB, from GitHub's release of `magnitudedev/magnitude`, checked by its
  SHA-256; unpacked into a scratch folder, run from a terminal outside NVDA, deleted after measuring unless he says keep it.
- **O2. Which models to measure with**: the proposal is Qwen4 35B A3B UD-Q4_K_XL (the shared case), Qwen3.5 9B Q4_K_M
  (whole on the card) and the smallest Qwen3.5 on the disk, all already on the computer, so nothing else is downloaded.
  The 9B on the disk is the abliterated one (`docs/PLAN-universal.md`), so M0 also checks an abliterated model (A1); a
  Gemma 4 model and its abliterated twin are added where they are on the disk.
- **O3. NVIDIA's NVRTC** comes inside the engine (to compile CUDA kernels on the user's computer) under NVIDIA's own
  licence: read the licence files in the download in M0 and put them to the owner before anything is shipped. Where it
  may not be passed on, Claude finds another way (O9, answered 2026-12-16).
- **O4. A choice per model as well?** The combo box switches every model Magnitude can run. If the owner also wants to
  keep some of those models in llama.cpp (for example the 9B in llama.cpp and Qwen4 in Magnitude), each model gets its own
  choice on top of the combo box. Not built unless he asks.
- **O5. Where the fork is built** (F0). **Answered 2026-12-16: on the owner's computer**, from a clone Claude Code makes
  there (the part "Where the work is done"). Still asked at that moment: his yes to installing Rust, Bun, Visual Studio's
  C++ build tools and `uv`, each named with its size.
- **O6. May the fork's sound and video work be offered to Magnitude's makers as pull requests?** Each would carry a
  description he writes or approves, as their CONTRIBUTING.md asks. If they take it, the fork carries less of its own.
- **O7. What comes first after F1**: sound for Gemma 4 (F2), video (F3), or Qwen3-VL and the other families Magnitude lacks
  (F4).
- **O8 to O11 were answered on 2026-12-16**, in the part "Every computer VisionClaw runs on": the fork widens the floors and
  says what to expect; where NVIDIA does not allow passing NVRTC on, Claude finds another way; nothing is paid for, so the
  releases stay unsigned; other NVDA users may try test builds, which go out as full releases marked Latest.

## Phases

Each phase ends with its tests passing, `docs/STATUS.md` saying what was run and how, and the owner told what is next.

### M0. Measure it on the owner's computer, from a terminal (needs O1 and O2)

Nothing in VisionClaw changes in this phase; one live script `tests/live_magnitude.py` is written, which starts the engine
from a scratch folder and talks to it.

- Download the file once with the owner's yes, check its size and SHA-256, list what is in it, read every licence file.
- `magnitude-inference version --json` and `doctor`: what it sees of the RTX 5060 Laptop (CUDA, `sm_120`), the AMD chip
  (Vulkan) and the processor.
- Start `serve` with `--exit-on-stdin-eof`, a private key, `--bind 127.0.0.1:<free port>`, the cache and model store in the
  scratch folder, a local-models configuration that names only the folder of VisionClaw's models. Look at the computer's
  connections (`Get-NetTCPConnection` for its process) the whole time: nothing may go out.
- For each model of O2 against llama.cpp b13344 with VisionClaw's own options, one model on the card at a time (never while
  another session measures on the card): the time to load, the first-load tuning time and the second load, words a second,
  the wait for the first word of a long request (2,235 pieces, as in `docs/PLAN-qwen4.md`), memory and graphics memory.
- The same through Vulkan (the owner's rule that the fork works with Vulkan): on the graphics chip built into the AMD
  processor, and on the RTX 5060 through Vulkan, for the models that fit there, beside llama.cpp's Vulkan build, which is
  the one VisionClaw runs today. Whether Magnitude takes the built-in chip at all is read first (`doctor`, its Vulkan
  floor in `inference/docs/compatibility.md`); if it does not, that is said and goes into the decision gate.
- VisionClaw's forms: every schema `claw/llm.py` and the tools send, through a stand-in of `engine.LLM` that talks to
  Magnitude (a test-only switch, no change to the add-on): is each admitted, enforced, and answered. A Gemma 4 model's forms
  with `thinking_budget_tokens: 0`, if a Gemma model is on the disk.
- A picture described (`data:image/jpeg`), a stream stopped half way, thoughts in `reasoning_content`.
- With the owner's yes for the time it takes: every routing and answer set (`tests/eval_all.py`) with Qwen4 35B A3B on
  both engines, from a frozen copy, compared request by request; the loss of DRY shows here.
- **Decision gate**: the numbers go to `docs/STATUS.md` ("Magnitude measured") and to the owner. He decides whether to go
  on, and for which models. Where it is not faster, or not as right, or goes online, the plan ends here and says why.

### M1. The engine as plain code (`claw/magnitude.py`), no NVDA imports

- What may be downloaded: the release list read from GitHub's API like `engines.RELEASES_URL`; only the one file name;
  size and SHA-256 from GitHub and from `magnitude-release.json`, both, or refused; fixed hosts (those of `engines.HOSTS`,
  read again on the day for where GitHub redirects a release file), checked after a redirect as
  `net.download(hosts=)` does.
- What is kept of the archive (the program, its DLLs, NVRTC, its licences, `installation.json` or what `--installation`
  needs, read in M0), and a refusal of an archive laid out otherwise.
- How it is started (`engineArgs` for Magnitude), the environment it gets (without `OTEL_*`), the configuration files
  VisionClaw writes (local models, devices, memory limits), and which engine is used for a model.
- Every sentence the user hears about it, in both forms of `policy.roleName` where a role is named.
- `tests/test_magnitude.py`: the release list, the files, the archive, the arguments, the environment, the sentences, with
  stand-ins; a case that fails where the CLI, the desktop app or another repository would be downloaded.

### M2. One way to talk to either engine (`engine.py`)

- The process part of `engine.Engine` made to serve both kinds: start, `/health` (with the key), the chat address
  (`/v1/chat/completions` for llama.cpp, `/inference/v1/chat/completions` for Magnitude), the key in the request's header,
  stop and cancel. The engine stays in VisionClaw's job object, which ends it and the worker processes it starts
  (`inference-worker`) when NVDA closes; its standard input is a pipe VisionClaw keeps open (`--exit-on-stdin-eof`), where
  llama.cpp gets none.
- What is sent: the same body, less what Magnitude does not take (`ANTI_LOOP`'s `dry_*`), plus nothing new. Where DRY is
  missing, `engine.RepeatGuard` still leaves out sentences said twice; whether a repetition penalty in its place helps is
  measured in M0, never assumed.
- What comes back: `reasoning_content`, `timings` mapped to what `claw/speed.py` and `claw/pace.py` read.
- Tested with a stand-in server that answers as Magnitude's code says it answers (`chat.rs`), stream and no stream.

### M3. Which engine runs which model, the user's choice (`catalog.py`, `runtime.py`, `dialogs.py`, `settings.py`)

- A model's facts gain "engines it can run on": llama.cpp for all; Magnitude only where the engine in use, asked about the
  model's file, takes it (its inspection), kept beside the model like `knownArchitecture`, never from memory.
- **The combo box that switches the engine** (the owner, 2026-12-16: "user must be able to switch between llamacpp and
  magnitude with a combo box"). One setting, `engineKind`, with two choices, "llama.cpp" (the default) and "Magnitude":
  - **Where**: a combo box in VisionClaw's settings panel, next to the graphics choice, made as every combo box there is
    (`helper.addLabeledControl(label, wx.Choice, choices=...)`, as "Gemma 4's own thinking" is), so NVDA says it as a combo
    box and the arrow keys change it; the same combo box in the models window, where the models are chosen, both showing
    the one setting. Its label (proposed: "Engine the models run in:") and its choices go into both help files.
  - **What each choice says**: "llama.cpp" and "Magnitude", and where Magnitude is not on the computer, "Magnitude (not
    downloaded yet; choosing it asks to download it)". Where it was measured here (M0, M6), what it measured; else that
    it was not measured on this computer.
  - **Choosing Magnitude when it is not on the computer**: when the settings are saved, M4's question to download it is
    asked. Nothing is downloaded without a yes; with a no, the combo box goes back to llama.cpp, and that is said.
  - **Models Magnitude cannot run stay in llama.cpp**: Qwen2.5 Coder, Qwen3 14B, Qwen3-VL, Qwen3-Coder and the speech
    model. When Magnitude is chosen, one sentence names each chosen model that will still run in llama.cpp, and why; the
    answer to "which models do you use" (`model_info`) and NVDA+Alt+P name the engine of each model.
  - **When the switch takes effect**: never in the middle of a request. After the request that is running, the models are
    unloaded from the one engine and loaded in the other; a model's first load in Magnitude says it is tuning itself (M5).
  - **Where Magnitude cannot start a model**, the user is asked: "Magnitude could not start <model>. Run it in llama.cpp
    this time?" The setting is not changed by itself (the rule on the engine: a model that does not start is said, never
    switched by itself); with a no, the request ends with that sentence and the words that switch back.
  - **In words too**: "switch to Magnitude", "use llama.cpp again" do what the combo box does, read by plain code
    (`engines.wish`, a sixth job kept as narrow as the five there); the change goes on the list of changes, so "undo that"
    puts the combo box back.
  - **Only these two choices** until measuring and the owner's yes allow more: an "Automatic" choice (Magnitude for the
    models where it measured better here) is added only after M6 and his yes; a choice per model on top of the combo box
    only if he asks for it (O4).
  - **Tests**: the settings panel with the real wxPython and stand-ins for NVDA's gui, as `tests/test_skills_window.py`
    does: the two choices, llama.cpp first and chosen at first, the value saved, the question when Magnitude is not here,
    the setting put back on a no.
- `runtime` starts the chosen engine for each job; two models on two engines side by side (`_placeBeside`) with Magnitude's
  memory limits set so that both fit, as `fitcheck` counts them; one model for both jobs runs once, on one engine.
- `fitcheck` says what Magnitude says of where the model would run (card, memory, SSD) as Magnitude's own estimate.
- `modelpick` and `advice` never choose Magnitude until it was measured and the owner said yes, as for a mixture of experts.

### M4. Getting it, updating it, removing it (`magnitudeupdate.py`, on NVDA's side)

Built after `engineupdate.py`, the same rules: only when the user asks ("get the Magnitude engine", "update the Magnitude
engine", "remove the Magnitude engine", a button in the models window), a question that names the file, its size, where it
is from, its licence and that its makers have not tested it on Windows; the download as a job that can be stopped; tested
with the user's own model before it is used (one small question in VisionClaw's form, and a picture for a model that sees);
an older Magnitude deleted once the new one works; a build that fails not used and not offered again; "undo that" and
"switch back to llama.cpp" set the combo box back to llama.cpp; removing Magnitude sets it back too, and says so. The daily look is the user's choice and off by default.

### M5. First load and its tuning, said to the user

- The first load of a model on Magnitude tunes for up to 60 seconds: `busy.py` says so at the first status update ("The
  Magnitude engine is tuning itself to this computer for this model; this happens once"), from plain code.
- `--model-idle-timeout-minutes never`: VisionClaw loads and unloads, as it does with llama.cpp.
- The cache is swept only by VisionClaw's own folder rules; "remove the Magnitude engine" takes it with it.

### M6. Measured on the sets (rule 7)

The smallest and the largest model on the disk that Magnitude runs, on both engines, every routing and answer set, the
live scripts that matter (`live_codeplan.py`, `live_universal.py`, `live_speed.py`), one frozen copy, compared request by
request. What is suggested follows only what was measured, with the owner's yes. Rows in `advice.MEASURED` and
`fitcheck.MEASURED` with the engine named.

### M7. Help, notes, rule

Both help files (`README.md`, then `python tools/write_help_html.py`): what the Magnitude engine is, how to get it, the
combo box that switches between llama.cpp and Magnitude (its label is one `tests/test_help.py` requires), what it cannot run, how to remove it, that its makers have not tested it on Windows. `claw/knowledge` notes with a
gate. The changelog's points with the words to say. The rule in `CLAUDE.md`, written only after the owner's yes, in his
words.

### M8. Inside NVDA with the owner

Installed only with his yes; the walk-through of `docs/TESTPLAN.md` gets a section for the second engine.

## The owner's fork, and what it must do (added 2026-12-16)

The owner, 2026-12-16: "I just forked magnitude now. https://github.com/joshknnd1982/magnitude I want magnitude to be
modded, so that it will work with the abliterated models. and to ensure that when the time comes, it will work fully with
multimodal audio and video and vision models too."

**The fork as read that day**, through GitHub's API: `joshknnd1982/magnitude`, public, Apache 2.0, made 2026-12-16 at
21:30 UTC, identical to upstream's `main` (nothing ahead, nothing behind). How upstream builds a Windows release
(`.github/workflows/release-build.yml`, `packages/release/src/targets.ts`): on Blacksmith's paid machines
(`blacksmith-16vcpu-windows-2025`), unsigned unless its Windows signing is turned on (Azure), with NVIDIA's NVRTC fetched
from NVIDIA's own redistributable site during the build. Upstream takes outside work as issues and pull requests with a
description a person wrote (`CONTRIBUTING.md`).

### Where the work is done: the owner's computer, and only what runs on it

The owner, 2026-12-16: "all claude development will take place on my own machine, after claude code git clones it to my
pc. Claude must focus only on models running on my machine with magnitude. testing on other machines must be left up to
other people and is out of my hands."

- **The clone.** Claude Code clones the fork to the owner's computer once, `git clone
  https://github.com/joshknnd1982/magnitude`, into a folder of its own beside VisionClaw's (proposed:
  `C:\Users\joshk\magnitude`), never inside VisionClaw's repository, and works on the branch `visionclaw` (the fork's rule
  2). Every change is written, built, tested and measured there, and pushed from there to the fork.
- **Built there.** Building needs Rust (the version upstream pins in `rust-toolchain.toml`), Bun and Visual Studio's C++
  build tools, and Magnitude's measuring tool `mrig` needs `uv`. Each is installed only with the owner's yes at that moment,
  after a question that names it, its size and how to remove it. NVIDIA's NVRTC is fetched by the build, as upstream's
  build does. The build's `target` folder can grow to many gigabytes (measured at the first build and said); it is cleaned
  with `cargo clean` once a release is made, so that the computer is not cluttered.
- **Only this computer's hardware, through both of its ways to a graphics chip**: Windows 11 x64; CUDA on the RTX 5060
  Laptop GPU; **Vulkan**, on the graphics chip built into the AMD processor and on the RTX 5060 as well; and the processor.
  The owner, 2026-12-16: "my fork must also work with vulkan too ... most people have igpus." So every part the fork adds
  (F1 to F4) is built, tested and tuned for Vulkan as well as for CUDA and the processor, and the built-in chip is where
  Vulkan is tried first, because it is what most people have. A built-in chip shares the computer's memory: how much
  Magnitude takes there, and that NVDA, the other engine and the computer keep their room, is measured on this computer,
  never assumed. Which chip Magnitude uses follows VisionClaw's own graphics choice (Automatic, the dedicated card, Vulkan,
  the processor), handed to it through `--devices-config`.
- **Other computers are tested by other people.** Intel's built-in chips, other AMD and NVIDIA cards and Windows on ARM
  run what the fork builds for them (the part "Every computer VisionClaw runs on"), untested by Claude: that is said, never
  claimed to work, and VisionClaw's own test on each user's computer (H5) finds out there whether it works. Metal, Linux
  and macOS are not built for: NVDA runs on Windows only. A new part of the fork that cannot be built for a kind of Windows
  computer says so plainly when it is asked for there ("not built for this kind of computer"), and never fails silently.
- **Only the models on this computer.** F1 to F4 are tried with the models on the owner's disk. Nothing is downloaded to
  test the fork without his yes, and a model, size or family that is not on the disk is said to be untested.
- **Upstream's checks that need machines the owner does not have** (`mrig`'s hosts, upstream's release matrix of machines)
  are left out. Every report says what was run instead: the fork's own tests on this computer and VisionClaw's live
  scripts.
- **The fork's releases are built on this computer** and published to the fork's GitHub releases from here with `gh`:
  Windows x64 and Windows on ARM64 (H6), unsigned, with each file's size and SHA-256. No GitHub machine builds anything
  (F0).
- **This narrows where the work is tested, not who may use it.** VisionClaw adapts to each user's computer (rule 7 of
  `CLAUDE.md`) and offers Magnitude to every user (the part "Every computer VisionClaw runs on"). On another computer, the
  combo box's note says that Magnitude and the fork's own parts were tested by Claude only on the owner's computer, and
  what VisionClaw's own test found on this one (H5).

### Abliterated models: what Magnitude does today, and what the fork adds

**Nothing in Magnitude's code refuses an abliterated model or treats it differently.** A model is taken by its
architecture (`qwen35`, `qwen35moe`, `qwen4exp`, `gemma4`), and an abliterated twin has its model's architecture. Its own
tests use such files: the heads of `Qwen3.5-2B-Uncensored-Abliterix-SOM.i1-Q4_K_M`, `Qwen3.5-9B-heretic-Q4_K_M` and
`Gemma-4-E2B-Uncensored-HauhauCS-Aggressive-Q2_K_P` (`inference/engine/fixtures/assessment/headers/`), and repositories
such as `mradermacher/Qwen3.5-4B-Heretic-i1-GGUF` and `HauhauCS/Qwen3.6-35B-A3B-Uncensored-GGUF`
(`inference/service/models/src/candidate_files.rs`, `custom_models.rs`). Its chat code adds no filter, moderation or
refusal of its own (`inference/engine/serving/src/chat.rs`). So the fork does not have to unlock them. It has to keep them
working, and fit VisionClaw's own way of keeping them:

- **A1. Each of VisionClaw's abliterated twins is tried in M0 and F1**: huihui-ai's from mradermacher, and the UD quants of
  gbuzhf, Qwara and groxaxo (`catalog.DYNAMIC_ABLITERATED_PUBLISHERS`), as far as they are on the disk; nothing is
  downloaded for it without the owner's yes.
- **A2. The right projector for each file.** VisionClaw keeps the quants of one model in one folder with one projector, and
  some twins of other publishers in their twin's folder (`byOthers` in `claw/catalog.py`). Upstream's scan of a folder takes a lone
  projector and needs a declared path where there are several (`catalog/README.md`, `candidate_files.rs`). VisionClaw does
  not leave it to a scan: it names each model's exact file, parts and projector in the configuration it gives the engine
  (`--local-models-config`). Where the engine's format cannot say that, the fork adds it. M0 says which.
- **A3. Drafters and abliterated models.** A drafter Magnitude pairs with a model was trained on the original model. With
  an abliterated model the abliterated model checks every guess, so the answer is its own; only the speed may be lower.
  Measured in F1; where it is slower, no drafter.
- **A4. A test in the fork with the heads of VisionClaw's abliterated files** (heads only, read with a range request as
  VisionClaw reads them, never whole models), so that an upstream change that would refuse them fails the fork's tests
  before any release of the fork.
- **A5. VisionClaw's own rule stays**: the model the user chose answers, with no filter, warning or refusal added by
  VisionClaw or by the fork (the chat's rule against policing, `docs/PLAN-chatbot.md`, 4.6).

### Sound, video and more vision models: what is missing today

- **Sound: none.** Gemma 4 E2B, E4B and 12B have a sound part in their projector file, and Magnitude skips it: "Audio
  components that share the projector file are not interpreted" (`inference/engine/families/gemma4/src/projector.rs`).
  The request takes no sound (`chat.rs`). llama.cpp reads pictures and sound itself (its `mtmd.dll`, the tenth exception
  under "Local only"), so llama.cpp is the reference to compare with.
- **Video: none.** A picture is one frame: "exact merge-aligned single-frame grids" (`inference/docs/engine/inputs.md`).
  Qwen's vision tower is built for frames in pairs over time (the time axis of its patch order, `engine/models.md`), but
  Magnitude takes one frame. llama.cpp hands video to FFmpeg, which VisionClaw keeps for it.
- **Vision families: Qwen3.5, Qwen3.6, Qwen4 and Gemma 4 only.** Qwen3-VL (`qwen3vl`, `qwen3vlmoe`) is not read.

### The fork's rules

1. **Added, not rewritten.** What VisionClaw needs goes into new family crates, new input kinds and new request fields,
   each registered where upstream registers its own ("A new family is registered here and nowhere else",
   `inference/engine/families/registry/src/lib.rs`), so that taking upstream's next release stays easy. A file of
   upstream's is changed only where there is no other way; each such file carries a line "Modified for VisionClaw" with the
   day, as the Apache License asks of a changed file (section 4), and a NOTICE file in the fork lists them.
2. **Branches.** The fork's `main` stays a copy of upstream's `main`, synced, never committed to. VisionClaw's work is on a
   branch `visionclaw`, which takes upstream's release tag VisionClaw wants by a merge, never by rewriting history.
   Releases are tagged `visionclaw-<upstream version>-<n>`.
3. **Upstream's standards and VisionClaw's.** Upstream's (its `AGENTS.md`: the widest fix, one owner for each job,
   correctness before speed) for the backends of the owner's computer (CUDA, Vulkan and the processor; the part "Where the work is
   done"), and VisionClaw's: measured on the owner's computer with the smallest and the largest model on the disk, what was
   not measured said, honest reports. The engine is Rust; VisionClaw's own side stays Python.
4. **Sound and video only as data VisionClaw sends.** In memory, from the user's own file or microphone, after
   VisionClaw's own rules for them; the engine fetches nothing. Upstream refuses a picture's web address; the fork refuses
   one for sound and video too.
5. **Upstream first where it helps everyone.** Sound for Gemma 4 and video for Qwen help every user of Magnitude: offered
   to its makers as pull requests where the owner says yes (O6). What they take, the fork no longer carries.
6. **VisionClaw downloads the fork's releases.** Once the fork publishes its own, rule 2 above names
   `github.com/joshknnd1982/magnitude`, the one engine file of a release, its size and SHA-256 from GitHub. Upstream's file
   is used only for M0.

### Phases of the fork (after M0, each only with the owner's yes)

- **F0. Build the fork unchanged, on the owner's computer.** The clone made (the part "Where the work is done"), the
  tools installed after his yes, upstream's Windows x64 build run here (`packages/release/scripts/build/windows.ps1`, read
  first for what it needs), unsigned, NVRTC fetched as upstream fetches it, every step for other systems and for signing
  (Apple, Docker, Linux, Azure) left out; Windows on ARM64 kept and built here (H6). The release files published to the
  fork's releases from here. *Done when* the fork's own x64 release file starts on the owner's computer and answers as
  upstream's did in M0, the ARM64 file is built and published with its size and SHA-256 (and said not to have been run),
  VisionClaw can read the fork's release list, and the build folder was cleaned.
- **F1. Abliterated models**: A1 to A4. *Done when* every abliterated twin on the disk answers the same small form and
  picture on both engines, its drafter measured.
- **F2. Sound for Gemma 4 E2B, E4B and 12B.** The kinds of the sound part read from each file's head first (the 12B's
  projector is `gemma4ua` beside `gemma4uv`; read E2B's and E4B's before writing a line); the front end that turns sound
  into what the encoder reads, as the model's own processor says it; the encoder as programs of the engine, built and
  tested for CUDA, Vulkan and the processor; the sound's place in the prompt from the model's own template; the request's `input_audio` part
  (OpenAI's form, base64), with limits on length and bytes, and a stop that ends it. Checked against llama.cpp on the same
  sound and the same model. *Done when* a short recording is answered as llama.cpp answers it, on the RTX 5060 through CUDA, on the
  built-in chip through Vulkan, and on the processor.
- **F3. Video.** First as frames: VisionClaw cuts frames with its own FFmpeg (the tenth exception) and the engine takes them
  as one sequence, each frame with its time. Then the model's own video path: Qwen's two frames to a patch and the time
  axis of its positions, Gemma 4's form, each read from the model's own processor first. A `video` part with a data
  address, limits, a stop. *Done when* a short clip is described as llama.cpp describes it, on the same three.
- **F4. More vision models, and the families Magnitude lacks, only where the owner wants them (O7):** Qwen3-VL (`qwen3vl`,
  `qwen3vlmoe`), and for one engine for everything VisionClaw offers: `qwen2` (Qwen2.5 Coder), `qwen3` (Qwen3 14B),
  `qwen3moe` (Qwen3-Coder 30B A3B), the speech model Qwen3-ASR. Each a family crate of its own, checked against llama.cpp.
- **F5. New generations.** When a new Qwen or Gemma comes out (the rule that every generation is looked for), the fork takes
  it from upstream where upstream adds it, else adds its family; what the engine in use can read is asked of the engine,
  never written from memory, so that the combo box's note says which engine runs it.
- **F6. VisionClaw knows what each engine gives each model.** Beside what the makers say a model takes in
  (`catalog.makersInputs`), what each engine gives it: "sound: llama.cpp yes, Magnitude yes or no". The models window and
  `model_info` say it; the combo box's note says where switching would lose a kind of input.

**On VisionClaw's side**, sound and video for the main models are a feature of their own (what is sent, when, from where,
and what is kept: today VisionClaw gives them text and pictures only). The fork makes the engine ready; using it is planned
when the owner asks for that feature, and then both engines must give the same input or the combo box's note says which
does not.

**How big this is, honestly.** Magnitude is about 60 MB of Rust with its own kernel language (Seismic), and its makers
write each kernel for Metal, CUDA, Vulkan and the processor. Working on the owner's computer alone (the part "Where the work
is done") takes away Metal, Linux and macOS, the testing on other people's computers, every build for other systems, and
the release machinery. Making it work for every user (the part "Every computer VisionClaw runs on") adds back the ARM64
build, the facts and choices on VisionClaw's side, VisionClaw's own test on each user's computer, and the fork's
corrections where a kind of computer needs one; it adds no testing on other people's computers, which they do. Vulkan stays (the owner's rule: most people have a built-in chip), so the fork writes and
tunes its Vulkan paths too, tried on the built-in chip and on the RTX 5060 through Vulkan. It does not make the model code smaller: an encoder is written once as programs
of the engine ("ordinary programs", `inference/docs/engine/inputs.md`), whatever the backends, and so are its front end,
its place in the prompt and its request fields. F0 and F1 are small. F2 and F3 stay the large ones, written by Claude
sessions and tried by the owner, over several sessions. Upstream publishes almost every day, so the fork has to take
upstream's releases regularly; rules 1, 2 and 5 keep that work small, and nothing in VisionClaw depends on the fork until its
release passed VisionClaw's own test with the owner's models.

## Every computer VisionClaw runs on: Magnitude for every user who chooses it (added 2026-12-16)

The owner, 2026-12-16: "I want magnitude to work on any user's computer, by adapting to the user's computer based on found
hardware. Claude must mod magnitude further, so any user, can choose and use it.", and: "I want everyone who downloads
visionclaw to be able to use magnitude if they choose to do so."

**What changes, and what does not.**

- **Built for every computer, tested on the owner's.** The part "Where the work is done" still says where the work is done
  and tested: on the owner's computer, with the models on his disk; other computers are tested by other people. What
  changes is what is built for: every computer VisionClaw runs on, which is every Windows computer NVDA runs on, x64 and
  ARM64, as VisionClaw's llama.cpp engine already is (`engines.ARCHES`). Metal, Linux and macOS stay out: NVDA runs on
  Windows only.
- **Offered to everyone.** The combo box offers Magnitude to every user, on every computer (rule 5 of `CLAUDE.md`: never
  hidden because of the computer). Where it cannot run on a computer, or runs worse than llama.cpp there, the combo box's
  note says so for that computer in plain words, and choosing it is asked about, never refused in silence. llama.cpp stays
  the default.
- **Never claimed where it was not run.** A computer Claude did not run Magnitude on is never said to work. VisionClaw tests
  Magnitude on each user's own computer, with that user's own model, before it is used there (H5): whether it works there
  is found out there, not assumed.
- **Models Magnitude cannot run yet** stay in llama.cpp for every user, said in one sentence as in M3; F4 is what closes
  that gap.

**What Magnitude adapts by itself today** (read in the audit; checked in M0): it makes its own plan of what goes on the
card, in memory and on the SSD (`docs/hardware.mdx`), and tunes its kernels on the user's own chip at a model's first load
(`inference/docs/tuning.md`). Its floors (`inference/docs/compatibility.md`): a processor of x86-64-v2 or newer on x64;
CUDA only on NVIDIA cards of compute capability 8.0 (RTX 30) and newer; Vulkan 1.3 for every other graphics chip, older
NVIDIA cards included. So the engine adapts already. What is missing: VisionClaw handing it the facts of each computer and
the user's own choices, a release for ARM64 from the fork, and the corrections that hardware its makers and the owner do
not have will need.

**The rules of this part.**

1. **Plain code reads the computer**, never a model, and never a number for one computer (rule 7 of `CLAUDE.md`). The
   facts: the processor's kind (x64 or ARM64) and level, its cores and efficiency cores, the memory, each graphics chip
   with its maker, its memory (its own, or shared with the processor), its Vulkan version, its CUDA level and its driver
   version, and the drive of the models (SSD or hard disk, free room). They come from `hardware.py`, `claw/processor.py`
   and `claw/backend.py`, and from Windows' own functions read on Microsoft Learn on the day, never from memory; and they
   are held against what Magnitude's own `doctor` says it sees. Where the two differ, Magnitude's word counts for Magnitude
   and the difference goes to VisionClaw's log.
2. **Every choice is made from those facts**: which chips and in which order (`--devices-config`), the memory limits
   (`--memory-limits-config`), the threads, the context, whether a drafter is used, and how long the first load is waited
   for (`claw/pace.py`). They follow the user's graphics setting (Automatic, the dedicated card, Vulkan, the processor) as
   llama.cpp's start does.
3. **The next way when a start fails**, as `backend.py` does for llama.cpp: CUDA, then Vulkan on the dedicated card, then
   Vulkan on the built-in chip, then the processor, each only where the computer has it. Only then is the user asked about
   llama.cpp for this time (M3); the engine is never switched by itself.
4. **What worked on this computer is kept as data**, in `data/engine/magnitude/config`, never as code; what failed on
   which chip with which driver is remembered, and tried again after a new driver, a new chip or a newer Magnitude.
5. **NVDA and the computer keep their room**: below normal priority; memory limits that leave room for Windows, NVDA and
   the other engine, counted as `fitcheck` counts; on a built-in chip the memory is one pool and is counted once.
6. **Nothing goes online for any of it.** The computer is read on the computer, nothing about it is sent anywhere, and
   the result of VisionClaw's own test (H5) is kept in the user's own log, which the user may send to the owner themself.
7. **The floors are widened, and what to expect is said** (O8, the owner's answer): the fork widens what Magnitude runs on
   (H4), and on a widened path the user is told what to expect before choosing (H3). Where a computer is below even the
   widened floor, the combo box says what is missing there; it is never hidden.

**Phases.** H1 to H3 and H5 are VisionClaw's side and are built with M1 to M4, so that no user gets Magnitude before it
adapts to their computer. H4 is the fork's, after F1. H6 widens F0.

- **H1. The computer's facts** (`claw/magnitude.py`, `hardware.py`): rule 1, as plain data. Tested with made-up computers
  written before the test is run, as `tests/test_modelpick.py` does: a desktop with an RTX 40 card, an older GTX card that
  only Vulkan reaches, an AMD card, an Intel Arc card, a laptop with only an Intel or AMD built-in chip, a laptop with a
  built-in chip and a card, Windows on ARM, 8 GB of memory, models on a hard disk, a computer below a floor. *Done when*
  each made-up computer gets the facts and the order of ways written down for it beforehand.
- **H2. The engine's configuration from the facts**: rules 2 to 5, the three files and the arguments, the next way after
  a failed start, what worked kept and what failed remembered. Tested with a stand-in engine that fails on a chosen chip.
- **H3. What the user hears before choosing**: `fitcheck` with Magnitude: where the model would run on this computer, a
  rough speed guess said as one, the wait for the first load's tuning, and the combo box's note for this computer. Measured
  figures replace the guess only on a computer like the one measured (`fitcheck.MEASURED`), as for llama.cpp. On a path the
  fork widened (O8), what to expect is said before Magnitude is chosen and when it first runs a model: which path this
  computer gets, the speed guess, the wait before the first word, and that llama.cpp may be faster there.
- **H4. The fork made to run on more computers**, each change only where reading the code or a report shows a gap, built
  and tested on the owner's computer as far as it can be there:
  - **Windows paths**: VisionClaw's data folder is under the user's own folder, whose name may hold spaces and letters of
    any language and may be long; the fork's tests use such paths.
  - **The kernel cache** keyed by the chip and its driver, so that a new driver tunes again instead of failing; read first
    how upstream keys it.
  - **Tuning on a slow chip**: the first load's 60 seconds said, never left hanging, ended with the request when it is
    stopped.
  - **A built-in chip**, whose memory is the computer's memory: Magnitude's own plan counts it once; read and measured on
    the owner's AMD chip.
  - **A hard disk**: no expert read from a hard disk during an answer unless that was measured to be bearable; `fitcheck`
    then says the model must fit the memory.
  - **A plain refusal**: where Magnitude cannot use a chip (Vulkan below 1.3, a driver too old), it says so in a form
    VisionClaw reads and says in plain words, never a crash and never silence.
  - **Windows' own protection**: whether an unsigned engine is stopped (Smart App Control, Microsoft Defender, other
    security software) is read on Microsoft Learn on the day, tried on the owner's computer as far as it can be, and said
    in plain words where it happens, as decision D19 says for PowerShell; never worked around (O10).
  - **The floors themselves** (O8, answered: "the fork should widen it"): a processor path below x86-64-v2 and a Vulkan
    path below 1.3, each only as wide as the computers NVDA supports need, read first; tested on the owner's computer by
    forcing the path there, and said not to have been run on a computer that really needs it.
  - **CUDA without NVRTC** (O9, answered: "claude must find another way"), only where NVIDIA's licence does not allow
    passing NVRTC on: kernels compiled ahead of time on the owner's computer, else NVIDIA cards through Vulkan.
- **H5. VisionClaw's own test on every user's computer**: M4's test, made the gate for each computer. Before Magnitude runs
  a model on a computer it starts, answers one small question in VisionClaw's form, describes a small picture where the
  model sees, and is timed against llama.cpp with the same file on the same computer. Where it fails or is slower, that is
  said, the combo box's note says it for this computer, and llama.cpp runs that model; the user may still choose Magnitude
  (rule 5). Done again after a new Magnitude, a new driver or a new chip. Nothing is sent; the result is in the user's own
  log.
- **H6. Releases for every computer**: F0 builds Windows x64 and Windows on ARM64 on the owner's computer, the ARM64 file
  with Visual Studio's ARM64 build tools, installed only with his yes; read first whether upstream's ARM64 build can be
  made on an x64 computer, and where it cannot, the owner decides. VisionClaw downloads the file for the user's processor,
  as `engines.ARCHES` chooses llama.cpp's. Read in F0 whether the release can be split so that a computer without an NVIDIA
  card does not download NVRTC, or, where NVIDIA's licence does not allow passing it on (O9), the CUDA kernels made ahead
  of time. Every release is unsigned and nothing is bought for it (O10). Each release's notes say what was run where: x64
  on the owner's computer, ARM64 not run by Claude. Test builds go out as full releases marked Latest, for other NVDA users
  to try (O11), with their own tags, which VisionClaw never downloads as the engine.

**The owner's answers** (asked and answered on 2026-12-16; they join O1 to O7)

- **O8. The floors.** Asked: below x86-64-v2 and below Vulkan 1.3 Magnitude does not run as its makers built it (an NVIDIA
  card below CUDA level 8.0 goes through Vulkan); should the fork widen what Magnitude runs on, or should the combo box just
  say what is missing? **Answered: "the fork should widen it and tell the user what to expect when running models with
  magnitude."** So:
  - **The fork widens the floors** (H4, "The floors"): first read which Windows versions NVDA supports and what they ask of
    a processor and a graphics chip, so that the widening reaches the computers NVDA users have and no further; then a
    processor path below x86-64-v2 on x64, and a Vulkan path for chips below Vulkan 1.3, each only as wide as those
    computers need. Each path is a set of kernels of its own, built into the fork's release and tested on the owner's
    computer by forcing it there (the processor path runs on his processor too; the Vulkan path is run on his chips with
    only the older Vulkan's features), and said not to have been run on a computer that really needs it.
  - **The user is told what to expect** (H3): on a widened path, before Magnitude is chosen and when it first runs a model,
    plain code says what kind of path this computer gets, a rough speed guess said as one, the wait before the first word,
    the first load's tuning, and that llama.cpp may be faster there; VisionClaw's own test (H5) then says what it measured.
  - Where a computer is below even the widened floor, the combo box says what is missing there (rule 7).
- **O9. NVRTC for every user.** Asked: Magnitude's CUDA support needs NVIDIA's NVRTC; if NVIDIA's licence does not let it be
  passed on to every user, another way is needed. **Answered: "If nvidia doesn't let us do that, then claude must find
  another way."** So:
  - **First, read NVIDIA's licence** for NVRTC in the download (M0, O3) and put what it says to the owner. Where it allows
    passing NVRTC on, it goes into the fork's release with its licence, and only to computers with an NVIDIA card (H6).
  - **Where it does not, Claude finds another way**, tried in this order, each measured on the owner's RTX 5060 against
    NVRTC: the fork's CUDA kernels compiled ahead of time on the owner's computer, for each CUDA level Magnitude supports,
    so that no compiler from NVIDIA is needed on a user's computer (read first how Seismic compiles and tunes for CUDA, and
    what tuning on the user's own chip is lost); else NVIDIA cards run through Vulkan, which needs nothing from NVIDIA and
    is always there. NVRTC downloaded from NVIDIA by VisionClaw after a question would be a new source under "Local only",
    so it is offered only if the owner says yes to that source.
- **O10. Signing.** Asked: pay each year for a code-signing certificate, or leave the engine unsigned? **Answered: "no I do
  not want to pay anything."** So the fork's releases stay unsigned, as VisionClaw's llama.cpp engine is used today, and
  nothing is bought. What Windows does with an unsigned engine is found out and said in plain words where it happens (H4,
  "Windows' own protection"), never worked around. A signing service that costs nothing for open-source projects (such as
  the SignPath Foundation's, to be read on the day) would be an outside service: it is applied for only if the owner says
  yes to it, never by Claude on his behalf.
- **O11. Testers.** Asked: may other NVDA users try test builds on their computers? **Answered: "yes."** And the same day:
  **"test builds should go out as full releases, marked latest. this is easier for blind people to download from github
  that way."** So test builds of the fork, and of VisionClaw with Magnitude, are published as **full GitHub releases,
  marked Latest** (`gh release create ... --latest`, never `--prerelease`), each with notes in plain words: that it is a
  test build, what is in it, what ran on which computer, and a plain request that a tester sends their own VisionClaw log
  themselves if something fails. VisionClaw sends nothing. Where the test builds are announced is the owner's: Claude posts
  nothing on his behalf. What keeps that safe, read in the code on 2026-12-16:
  - **VisionClaw's own update check is not changed by it.** `claw/updates.py` reads the whole list of releases, not the one
    GitHub calls Latest, and offers only a tag of `v` and the version in numbers (`updates._TAG`). A test build's tag never
    begins with `v` (`test-<date><letter>`), so installed copies are never offered one by themselves; a tester downloads it.
  - **The download link in the help keeps working.** README.md's install link is
    `releases/latest/download/VisionClaw.nvda-addon`, so a test build marked Latest also carries the copy named
    `VisionClaw.nvda-addon` beside `VisionClaw-<version>-test-<date><letter>.nvda-addon`; without it that link would find
    nothing for everyone. The link then gives the newest build, test builds included.
  - **The fork's test builds are never taken as the engine to download.** VisionClaw reads the fork's whole list of
    releases, as it does for llama.cpp, and takes only a release tagged `visionclaw-<upstream version>-<n>` that passed its
    own checks; a test build of the fork has a tag of its own (`test-<date><letter>`) and is downloaded by a tester by hand.
  - The next full release marked Latest takes the place of a test build as Latest; nothing else changes.

## What could stop it

- It does not start on the owner's Windows, or not on his card (its makers have no Windows host).
- It cannot be made to run well on kinds of computers many users have (a built-in chip below Vulkan 1.3, Windows on ARM),
  even with the fork's widened paths (O8); then the combo box says so on those computers, and llama.cpp runs their models.
- It goes online with local models only (rule "Local only"); then it is not offered.
- It is not faster than llama.cpp b13344 for Qwen4 35B A3B on an 8 GB card, which is the one reason to add it.
- VisionClaw's forms or answers are worse on it (no DRY, another grammar decoder).
- It changes too fast: a release almost every day; a pinned version and VisionClaw's own test before use are the answer,
  and the owner may still decide the churn is not worth it.
- NVRTC's licence does not allow passing it on inside VisionClaw's portable copy; then Claude finds another way (O9), and
  NVIDIA cards run through Vulkan at the least.

## Not checked in this audit

Nothing was downloaded, unpacked or run. Speeds are the makers' own claims, on Macs, an RTX 3090, an RTX 5090 and a DGX
Spark. Whether the archive needs anything from `%USERPROFILE%\.magnitude` or the CLI to start was not read (the
`--installation` file's form). The Responses and Anthropic routes were not read. The Gemma 4 thinking channel's handling
was read only as far as `reasoning_content`. Whether `n` above 1, `logprobs` or the engine's own `/tokenize` exist did not
matter here: VisionClaw does not use them for llama.cpp's server either.
