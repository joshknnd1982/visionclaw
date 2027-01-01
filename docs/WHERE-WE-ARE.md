# Where we are (pick-up file for a new Claude session)

Written 2026-12-03 by the session that made it; brought up to date on 2026-12-05 at night (`press_keys` and `set_setting` declare their check before the step; `test-2026-12-05e` is installed in the owner's NVDA, nothing run on it yet) and on 2026-12-06 at about 09:30 (every generation of Qwen looked for; `test-2026-12-06a` is **installed** in the owner's NVDA and started; the owner removed his downloaded Qwen models on purpose; see "Qwen 4 and later" below), and on 2026-12-06 at about
10:00 (Qwen4 35B A3B found inside NVDA; every generation of Gemma looked for; finding 61; `test-2026-12-06b` installed;
the owner asked for a real release), and at about 10:00 the same day (**1.23.3 released**), and at 10:25 (**1.23.4 released** and installed: downloads
over four connections at once, the update check logged; finding 62), and at 10:30 (the session that made the
`press_keys` and `set_setting` checks ended; the owner's model download was found finished and whole; see "Checked on
2026-12-06 at 10:30" below), and at 11:15 (Qwen4 35B A3B built in and in `models.json`; `run_command` and `open_thing`
declare their check before the step; `test-2026-12-06c` published and **not installed**; the owner reported nothing; see
"Checked on 2026-12-06 at 11:15" below), and at 12:35 (**1.23.5 released and installed** by the session "Llama.cpp
command-line optimization": the engine's options measured and chosen by the computer; see "Checked on 2026-12-06 at
12:35" below), and on 2026-12-08 at 09:50 (the first request on 1.23.5 inside NVDA went as built; "1 model" and the
log line for removed models corrected, in no build yet; see "Checked on 2026-12-08 at 09:50" below), and at about
14:10 (Look for newer models passed inside NVDA; `open_thing` failed inside NVDA and was fixed; today's date passed;
`drag_item` and `work_control` off `NOT_YET`; all committed and in no build yet; see "Checked on 2026-12-08 at about
14:10" below), and at about 18:40 (test builds `test-2026-12-08a` and `-08b` published; **`-08b` is installed**;
`open_thing` failed again on `-08a` and was fixed in `-08b`; `switch_driver` off `NOT_YET`; see "Checked on 2026-12-08
at about 18:40" below), and on 2026-12-09 (Qwen4's memory and the batches of 4096; `test-2026-12-09a` published and
installed; **1.23.6 released and installed** at 21:09, nothing run on it yet; see "Checked on 2026-12-09 at night"
below; the session ended there at the owner's word, so begin with the prompt at the end of this file), and on
2026-12-12 in the morning (`manage_skill` off `NOT_YET`, committed; walk-through item 1 handed to the owner; see
"Checked on 2026-12-12 in the morning"), and at midday (the one general loop, U1, built, measured with two real models
and **released in 1.23.7, which is not installed in the owner's NVDA**; the owner does the walk-through himself later;
see "Checked on 2026-12-12 at midday"), and in the afternoon (the last six tools given their check before a step and
**1.23.8 released, and installed in the owner's NVDA at 13:16** at his word; nothing run on it yet; the same section), and in the evening
(every size of Gemma 4, Gemma 4's own thinking and what each model takes in, **1.23.9 released and installed in the
owner's NVDA** at his word; then Gemma 4 measured against Qwen4, a fault of every Gemma form corrected, and **test build
`test-2026-12-12b` installed at 22:34**; see "Checked on 2026-12-12 in the evening"), and on 2026-12-15 (Unsloth's dynamic quants for every model offered from Unsloth, the quant suggested by the computer, `docs/PLAN-unsloth.md`; **1.24.0 released**, not installed in the owner's NVDA by this session, no dynamic quant downloaded or run; see `docs/STATUS.md`, "Unsloth's dynamic quants"), and later that day (the owner found no dynamic quants for the models Look for newer models had found before; **1.24.1 released** with the fix; see `docs/STATUS.md`, "Dynamic quants for models found before"), and later still (at the owner's word, abliterated models in Unsloth's dynamic quants from gbuzhf, Qwara and groxaxo, offered and looked for, and a short question of a model shared between the card and the processor read on the processor, measured with Qwen4 UD-Q4_K_XL (`docs/STATUS.md`, "The engine for models shared between the card and the processor"); PolyStrata and Strata read and left out at the owner's word; **1.24.2 released**, not installed by this session, nothing downloaded or run; see `docs/STATUS.md`, "Abliterated models in Unsloth's dynamic quants", and `docs/PLAN-unsloth.md`, section 6), and in the evening (at the owner's word, the read-only box "Tokens per second of the last answer" in the Ask VisionClaw window, filled in once the answer is complete, from llama.cpp's own timings; **1.25.0 released**, not installed by this session, not run with a real model through VisionClaw or inside NVDA; see `docs/STATUS.md`, "Tokens per second of the last answer"). **Read this after
`CLAUDE.md`, before anything else.** It exists so
that a new session, with no memory of the old ones, knows which phase and session we are in and what to do first.
It is a snapshot: where it disagrees with `git log` or the files it names, the files win, and the next session
corrects this file (see "Keeping this file true" at the end).

## Start here: 1.35.2 is released for Windows and Linux and not installed; 1.35.0 is in the owner's NVDA (2027-01-01)

A session that brought VisionClaw to Sona Linux found three faults that Windows had too, corrected them at his word ("Fix them") and released them at his word ("Publish 1.35.1"). See the last section of `docs/STATUS.md`.

The same session then corrected, at his word ("Fix both"), what a question about shutting down or about a key does: it is answered, and no longer taken for the wish to do it. That is 1.35.2, released at his word ("Publish for Windows") as `v1.35.2`, and for Linux as `linux-v1.35.2`, where VisionClaw also knows Sona Files now.

**From now on every version is published for both**, with a pull request to the Sona Linux team for the Linux one, and he need not be asked again: point 7 of "Releasing" in `CLAUDE.md`.

| What | State |
|---|---|
| Released, marked Latest | 1.35.2 (`v1.35.2`, from commit 83c1d39) |
| Released for Linux | 1.35.2 (`linux-v1.35.2-1`, from commit b5995b3 of `sona-linux`), offered to Sona Manager in pull request 34 of sona-linux/sona-community |
| In the owner's NVDA | 1.35.0, unless he took a newer one himself since (NVDA+Alt+U) |
| Walk in `docs/TESTPLAN.md` | as below; SH1 to SH3 (1.35.1) and SI1 to SI3 (1.35.2) are new, and need 1.35.2 |

- **Corrected for Linux alone** (`linux-v1.35.2-1`), at his word (everything made for Sona is to follow Sona's rules, and what does not is corrected and released again): on Sona "lock the computer" did nothing and VisionClaw said that it had told the computer to lock; "sign out" ended everything at once. Both now go Sona's own way, and VisionClaw looks whether the screen is locked before it says so (`onlinux/computerside.py`). Nothing of it concerns Windows.
- **Do this first**: that session worked in a folder of its own, so the owner's working folder is behind. Run `git pull` there before anything else.
- **The branch `sona-linux`** holds the edition for Linda, the screen reader of Sona Linux, with its own notes in `docs/linda.md`. It is merged from main, never the other way. A full release for Linux is never marked Latest.

Everything else is as the section below says.

## Before that: 1.35.0 is released and in the owner's NVDA; SP1 to SP3 and K1 are next (2026-12-25, 19:18)

The session that built 1.35.0 ended here at the owner's word: "take note of where we are in markdown, then put the next prompt in a markdown file for a new future session." The prompt is the first section of `next_prompt.md`.

| What | State |
|---|---|
| Released, marked Latest | 1.35.0 (`v1.35.0`, from commit 915b991) |
| In the owner's NVDA | 1.35.0, since 19:17, with llama.cpp b13707 |
| Walk in `docs/TESTPLAN.md` | A1 to A4, B2, C1, C2, D1 and D3 passed; **SP1 to SP3 (the drive) and K1 are next** |
| Running in the background | nothing |

- **What 1.35.0 added**: what takes the room on a drive, and old temporary files deleted after a question (`docs/STATUS.md`, its last section). The tests now clean up after themselves (`tests/owntemp.py`). The PyInstaller correction of the session before is in it.
- **His temporary files**: the question about the folders the tests left is answered and done; 12.7 GB deleted on 2026-12-25.
- **The Goose fork** has the skill free-up-disk-space in its source (both branches); no build has it, nor test-what-you-write.
- **Nothing is left only on his computer**: everything is committed and pushed, also both branches of the fork. The session's temporary folder, with its clones of the fork and its scripts, can go.
- **Since the install** (read 19:18): no request has been made to VisionClaw, so SP1 is not tried. NVDA's log has one error, the Add-on Store's own about the add-on Access8Math; none of VisionClaw.

**Waiting for his answer**: may his Goose fork be built so that it has the skill free-up-disk-space (and test-what-you-write)? Asked at the end of the session, not answered. A build needs GitHub's computers or Rust put back; neither was looked into.

## Before that: 1.34.0 released; D3 passed (2026-12-24, 23:25)

The session that built 1.33.1 and 1.34.0 ended here at the owner's word: "write where we are in markdown and I'll continue this in a new session." The prompt for the next session is the first section of `next_prompt.md`.

**Where it stands**

| What | State |
|---|---|
| Released, marked Latest | 1.34.0 (`v1.34.0`, from commit 1295e3e) |
| In the owner's NVDA | 1.34.0, since 23:15, with llama.cpp b13707 |
| Walk in `docs/TESTPLAN.md` | A1 to A4, B2, C1, C2, D1 and D3 passed; **K1 is next** and was not begun |
| Issues and pull requests | none when this session looked, at its beginning |
| Running in the background | nothing of this session's |

**Do this first: there is work in the working folder that is not committed.** It is this session's own, and it is finished as far as its own tests go (`test_uninstall`, `test_building`, `test_goose_tools`, `test_goose_library`, `test_whole`, `test_names` pass; the run of all 208 was stopped at his word after 55 files, before the correction was made):

- The correction: PyInstaller, where VisionClaw installs it, is on the list of what it installed and goes again in words (`builder.py`, `librarytools.py`, `claw/building.py`, `claw/uninstall.py`, `tests/test_goose_tools.py`, `tests/test_uninstall.py`). It is in no build.
- The notes: this file, `docs/STATUS.md`, `docs/TESTPLAN.md`, `next_prompt.md`.
- Tell him that all tests run for about five minutes, at a moment when his model is not at work, run them, and commit and push only where the run's last line says "All tests passed." Never throw these changes away.
- `CLAUDE.md` does not mention PyInstaller on that list yet: add half a sentence to the rule "What VisionClaw installed goes again in one request".

**Waiting for his answer**

- May the folders that VisionClaw's own tests left in Windows' folder for temporary files be deleted? About 13,200 since 2026-11-20, about 14 MB by a sample of 400: `vc-chains-*`, `vc-chatdo-*`, `vc-chains-empty-*`, `vc-recall-*`, `vc-whole-*`, `vc-names-*` and a few more. He was asked twice and has not said yes; **"It worked" was his answer about the libraries, not about this**. After a yes: look through them first, delete only what the tests made,
  and correct the tests that leave them, with a check in `tests/test_cleanup.py`.
- When the window of his holidays program opened, did he hear the first holiday or a number of characters? In the program he has, it should be the number (the fault corrected in 1.34.0); "make my Next US public holidays program accessible" corrects it, and nobody has tried that yet.
- The questions of point (5) in the prompt, one at a time.

**A mistake not to repeat**: commit 6009ca9 was pushed although two test files had failed, because the command did not look at the result. Let the commit command itself look for "All tests passed." in the output, and put no `echo` behind a background run, which hides its exit code.

**What this session did**

- **What VisionClaw installed is removed in one request and with one question** (1.34.0; the rule in CLAUDE.md under "Files are attached to a request"; `docs/STATUS.md`, its last two sections). He asked for it after hearing three requests to make: "visionclaw plus code, plus goose must be made to be very very good making generalizations to help the
  users." **D3 passed inside NVDA** at 23:17: three libraries in one go, and his program opened afterwards.
- **D1 passed inside NVDA with Yes** (22:40 to 22:44, 3 minutes 56 seconds; the owner: "It worked"): the first library installed through VisionClaw, holidays 0.111, the first .exe with one in it, the first example of a real model that was right, and no round for nothing. `docs/STATUS.md`, its last section.
- **Five small things found in its log are corrected in 1.34.0**: above all, a result longer than about 500 characters was heard only as the number of its characters. His list of holidays has that fault: "make my Next US public holidays program accessible" corrects it without a model.

## Before that: 1.33.1 is released and in the owner's NVDA (2026-12-24, 22:35)

- **D1's No passed inside NVDA on 1.33.0. Its Yes did not come to be asked**, and the test of programs went wrong in both runs: `docs/STATUS.md`, the section "D1 on 1.33.0 inside NVDA", has every cause and correction. All of it is in 1.33.1, a full release marked Latest, which is in his NVDA (`docs/STATUS.md`, its last section).
- **Begin with D1 again on 1.33.1**, the same words, now with **Yes, install them**: the question comes before Goose begins. Read in the log: "Tested:", "The model's examples:", "The finished file was tried:". It is the first library really installed through VisionClaw, and the first .exe with one in it.
- **The llama.cpp of 1.33.0, b13707, has worked**: it tuned itself without a fault and carried both requests. The owner set the tuning to "only when I ask" at 19:59 that evening.
- **His folder Projects** was gone from his Documents before D1 (four projects; not by this session, and not restored); it holds "Next US public holidays" and "Next US public holidays 2" since. The first says every date without its year, and it can be corrected with "correct my Next US public holidays program: every date lacks its year".
- **Not measured with a real model**: the two questions of the test that changed (which day it is; a reason of 40 signs before the verdict). The next run inside NVDA shows them.

## Before that: 1.33.0 is released and in the owner's NVDA; the walk goes on with D1 (2026-12-24, 19:35)

- **1.33.0 is released and installed at his word** (2026-12-24, 19:33; `docs/STATUS.md`, its last section): every program and every change tested, and what the walk through 1.32.0 found, corrected. No request has run on it yet. The models now run with llama.cpp b13707, in which no model has run before:
  read the log after his first request; b13696 is there to go back to.

- **Passed inside NVDA on 1.32.0**: A1 to A4, B2, C1, C2, the tuning for llama.cpp b13705 (the usual settings stay the fastest), "update Goose" with the original project. **D1 failed**: the model wrote its program into a folder it made up.
  What was found and corrected is in `docs/STATUS.md` ("The walk through 1.32.0 inside NVDA"); the results stand at each step in `docs/TESTPLAN.md`. All of it is in 1.33.0.
- **New the same evening, at his word: every program and every change is tested** (`docs/PLAN-tests.md`; the rule in CLAUDE.md; `docs/STATUS.md`, "Every program and every change is tested"). It is in 1.33.0. Open: inside NVDA (steps K1 to K3 of `docs/TESTPLAN.md`), a real model's examples, and a build of his fork with its new text and
  skill, which needs his answer: on GitHub's computers, or with Rust put back on his.
- **Next in the walk**: D1 again (a no first, then a yes: the library `holidays`), B1's no, F1, F2, J1 (the first audiogame a real model writes: read the program, run it unseen, tell the owner plainly), H1, H2 with the fork; only with his yes at that
  moment C3, H3, J2; then what is left of G7w (NVDA+Alt+P in the middle, stopping it), G7x, G7r, G7s, G7t (needs an Android phone), G7k, G7l, G7m, G7b (its second half: "rewrite days left.exe in Python"), G8, G9 to G12 with G10 to G10g, G7c2.
- **To ask him, when the walk is done**: measure the fork's second release with his real model (his graphics card), and only then pin it in `goosefork.FORK`; who runs the fork's installer (H4); JAWS's compiler once; libraries for other languages than Python; turning
  issues on for joshknnd1982/goose, where they are off; removing rustup and `%USERPROFILE%\.cargo` (1.2 GB), Rust itself is gone at his word; the folder C:\Users\Public\us_holidays that D1 left, with one file in it.
- **His practice files**, made with his yes: `greeting.py` and `days left.exe` in Documents, folder "VisionClaw practice". He deleted Qwen3.5 9B, Qwen3 14B and his old folder Projects himself: restore none of them.

- **The session that built and installed 1.33.0 ended here at the owner's word** ("record where we are in markdown so I can then begin a new session", 2026-12-24, 19:35). Everything is committed and pushed; nothing is half done. The prompt for the next session is the first section of `next_prompt.md`.
- **Begin the next session with D1, and give the owner exactly this to do**: NVDA+Alt+C, then "write a program in Python with a window that tells me the next US public holidays, use the library holidays", Enter; No the first time at the question about the library, then the same request again with Yes. His setting is
  "Goose writes and runs its commands by itself" (`gooseAsk`: free), so no question comes but the one for the library. On the way he now hears the test of the program (K1 in one go with it). His Documents, folder Projects, holds four projects: Greeting, days left, Step Distance Converter, and "Next US public holidays",
  which is empty since the D1 that failed.
- **No issue and no pull request** was open on joshknnd1982/visionclaw and no pull request on joshknnd1982/goose at 19:35.
- **For whoever works here next**: git has no name set on this computer, so a commit takes both from the last commit (`git -c user.name=... -c user.email=...`); `python tests/run_all.py -j 8` takes three to five minutes and is run in the background, with no file edited that it reads; VisionClaw's log is
  `%APPDATA%\nvda\addons\visionClaw\data\logs\visionclaw.log`, NVDA's is `%TEMP%\nvda.log`; a build is made from a clean copy of the commit (`git archive`) with `addon/engine` and `addon/native` copied beside it, then installed from the published file with `nvda_slave.exe addons_installAddonPackage`, only after his yes.

## Before that: 1.32.0 released: attached files, what a task needs, scripts for other screen readers, audiogames, a newer Goose; none of it tried inside NVDA (2026-12-24, evening)

- **1.32.0 is released** (`docs/PLAN-attach-and-get.md`; the rule "Files are attached to a request" in CLAUDE.md; the seventeenth to twentieth exceptions under "Local only"). It was built at the owner's word
  ("you have my yes for building it right now ahead of time", "when all done, put it on my github as a new full release"). **It was in his NVDA from 2026-12-24, 17:11, until 1.33.0 took its place at 19:33**, installed at his word ("Install 1.32.0") through
  `nvda_slave.exe addons_installAddonPackage`; he answered NVDA's own two questions. Read afterwards: all 824 files of the published build are the very same in NVDA, his data, his Qwen 4 and its projector
  are there, VisionClaw's log says "VisionClaw 1.32.0 started in NVDA 2026.3.3" twice (NVDA starts twice after an install, as at 14:26) with no fault, and NVDA's log has one error, of its own Add-on Store
  about another add-on's scan results. **No request has been run on it yet.** **The models now run with llama.cpp b13705, the engine that came with 1.32.0** (his downloaded b13696 is still in
  `data/engine`): no model has run in b13705 on any computer, so his first request is its first trial; it is not tuned yet, and the tuning starts by itself while he is away, or with "tune the engine".
  **His NVDA is 2026.3.3**; `nvda-source/` and `tests/nvda_stdlib.json` are of 2026.3.1: read the newer source before relying on a name of NVDA's, as the rule on NVDA's source says.
- **What is in it, all tested with plain Python and stand-ins only**: files attached in the Ask window (Control+O, Control+V) and the chat for Goose's coding and for taking a program apart; a tool from a
  project's releases on GitHub; an add-on from NVDA's Add-on Store or GitHub handed to NVDA's own installer; a Python library a program needs, asked once for the task; scripts for JAWS for Windows,
  SandFly and SReader; a game played by ear with VisionClaw's own part for sounds, `gamesound.py`, tried on his computer at volume 0 only; the button "Look for a newer Goose now", from the fork or the
  original project. A fault found by trying: a Goose newer than 1.64.0 names files with Windows' long-path prefix, which VisionClaw now reads.
- **The engine it carries is llama.cpp b13705** (fetched for the release; it passed the tests that read its files; no model was run in it). His own engine is b13696.
- **The tuning ran for real that afternoon** (15:01 to 16:04, `docs/STATUS.md`): three runs; the third kept the usual settings as the fastest (`"way": 2`). What he heard at their ends is still to be asked (G7w).
- **His fork of Goose**: the branch `accessible-1.64.0` (1.64.0 plus his text) and `main` (newer source of the original project plus his text) both got one commit: ask before any install, work on copies of
  the person's files, the system's accessibility interfaces, and three built-in skills (`get-what-a-task-needs`, `screen-reader-scripts`, `audiogames`); a third commit wrote its front page: how to install it,
  step by step. **Its second release, `accessible-1.64.0-2`, is out, Latest**, built from `accessible-1.64.0`: the zip, the command-line program, and an installer, `Goose-Accessible-Setup.exe`, made with
  VisionClaw's own installer maker and tried only as a copy whose places are in a scratch folder. What of it was built, released and tried is at the end of `docs/STATUS.md`. **VisionClaw's set-up still takes the fork's first release**: the second was tried with a scripted model only; measure it with a real model, with his yes for the graphics card,
  before pinning it.
- **A mistake of that session**: rustup installed Rust 1.99.0 (1.5 GB) without a question when the compiler was asked for its version inside the fork's folder. He was told. It is needed to build the
  fork; `rustup toolchain uninstall 1.99.0` removes it.
- **Next**: the walk through the part "Attached files, what a task needs, other screen readers, a newer Goose" of `docs/TESTPLAN.md` (A1 to H3, J1, J2), then G7w's question, G7x, G7r, G7s, G7t, G7k, G7l,
  G7m, G7b, G8, G9 to G12 with G10 to G10g, and G7c2. The prompt is the first section of `next_prompt.md`.
- **Not built, and said**: libraries for other languages than Python; running JAWS's compiler; a tool for macOS or Linux; the fork's desktop window (attach button's name); sound parts for other languages.

## Before that: changes that are always made, Goose from the fork, engines that tune themselves; the walk stands at G7v (2026-12-24, afternoon)

- **Test builds of that day**, each published as Latest: `test-2026-12-24a` to `24c` (installed in his NVDA one after the other, each with his yes), `test-2026-12-24d`, and **`test-2026-12-24e`, in his NVDA since 14:26**: every file as published, his data there, both logs without a fault of VisionClaw's (two errors are not its own: the add-on store's about Access8Math, and NVDA reading a text editor on a web page). Look which one is there before anything else, and ask before you install.
- **His models changed**: he deleted Qwen3.5 9B and Qwen3 14B himself and downloaded **Qwen4 35B A3B UD-Q4_K_M** (13:11 to 13:15), for both jobs, and updated the engine to llama.cpp b13696. His words: "for the next session, I will switch to qwen 4 35 a3b." **He deleted the whole folder Projects on purpose that afternoon** (his words: "purposefullyy deleted"): restore nothing. A step that names an old project ("my walking program", "my Garden program") needs a new one first. VisionClaw leaves out a project whose folder is gone, and makes the folder anew with the next program.
- **Passed inside NVDA that day**: G7q (24a), and "run my walking program" with "run it" and from the chat (24c). **G7u**: hints were kept and used; what went wrong with the program it wrote was corrected (`docs/STATUS.md`).
- **Passed on 24d** (13:52, with Qwen 4, in 1 minute and 57 seconds, no question): "make my walking program say the kilometers too", which had failed on 24c with Qwen3 14B. **Passed on 24e** (14:34 to 14:37): the walking program written anew by Qwen 4 in 1 minute and 48 seconds (G7u), "run my walking program" with both results heard at once, and "start the calculator", so G7u and G7v are done. Two small faults of those minutes are corrected and in no build yet (`docs/STATUS.md`, its end). **Next: G7w, the tuning**, again on `test-2026-12-24e`: on 24d it ran, and its figures were wrong (`docs/STATUS.md`, its end). Run nothing heavy on the computer meanwhile.
- **New in 24d, all of it untried inside NVDA**: a change you ask for is made whatever file name the model looks for; Goose is looked for before every request that needs it and set up from his fork where it is missing (G7x); every new build of the engine is tuned on the user's own computer (G7w). On his computer the tuning starts by itself once he is away from the keyboard for
  three minutes, because Qwen 4 with b13696 was never tuned: afterwards read `data/engine/tuned.json` and VisionClaw's log ("Tuning:"), the first figures of a real computer there are, and write them into `docs/STATUS.md`.
- **Then**: G7r, G7s, G7t with an Android phone, G7k, G7l, G7m, G7b, G8, G9 to G12 with G10 to G10g, and G7c2.
- **Optional, only with his yes**: `python -u tests/live_programs.py MODEL.gguf ENGINE change free` measures six changes of small programs with a real model on the processor alone; with Qwen 4 that needs about 26 GB of memory.

## Before that: hints and notes for Goose's model, 1.31.0 released (2026-12-24)

- **Released on 2026-12-24 at his word** ("it must be released on github as a new full release"): VisionClaw **1.31.0**. New: with every coding task Goose's model gets short notes (`.goosehints`, `.goosenotes`); the user's own hints ("tell Goose to always use metric units"); six more slips of a model corrected by plain code, and controls on a window itself put on a panel, because Tab does not move there; and what `test-2026-12-23e` brought, where the
  keyboard is in a window. `docs/STATUS.md`, its end, has what was read, built, measured and not tried.
- **In his NVDA** (2026.3.3) since 2026-12-24, 09:51, at his word ("then install a new addon on my local machine with this new feature"): 805 of 805 files as released, all 181 files of his data there, both starts without a fault of VisionClaw's. The one error in NVDA's log is the add-on store's own, about Access8Math.
- **Nothing of 1.31.0 ran inside NVDA yet.** The real Goose with a scripted model, and small programs by the real Qwen3.5 9B on the processor alone, were tried outside NVDA.
- **What to do first**: look which version is in his NVDA. Then the walk in `docs/TESTPLAN.md`: "make my countdown timer program accessible" and "run my countdown timer program" (the rest of G7q), then **G7u** (the hints, new), G7r, G7s, G7t if he has an Android phone, then G7k, G7l, G7m, G7b, G8, G9 to G12 with G10 to G10g, and G7c2.
- **Issues and pull requests**: none open on his two repositories that morning.
- **To ask him one day**: whether Go, Java or Node.js may be installed here once, so that the notes on them can be tried.

## Before that: G7q corrected, tools installed by asking; both wait to be tried inside NVDA (2026-12-23, afternoon)

- **In his NVDA**: test build **`test-2026-12-23e`** (1.30.0 with the keyboard corrected) since 2026-12-23, 18:35, with his yes: 790 of 790 files as built, all 181 files of his data there, no fault in either log. Before it 1.30.0, since 17:30. **Released on 2026-12-23 at his word** ("make it a full release on my github"): **1.30.0**, which is test build `test-2026-12-23d` with the new number and what is new.
- **G7q on 1.30.0 went through** (17:39, Qwen3 14B, 5 and a half minutes, no question; `docs/STATUS.md`, its end). The program was not heard yet. Its window opened where nothing can be typed, Start threw the keyboard onto Speech Settings, and Start began anew after Pause: plain code corrects all three since, in test build `test-2026-12-23e`. The program in his folder Projects is as 1.30.0 left it: "make my countdown timer program accessible" corrects its keyboard; that is the next thing he tries.
- **G7q failed on 23c** (14:37 to 16:55, stopped by him): one answer without an end, for two hours and a quarter. Corrected in 23d; `docs/STATUS.md`, its end, has why. He may run it with a Gemma 4 model next: none is on his computer, and Goose was never tried with one. His folder Projects is empty on purpose: restore nothing.
- **Of 23c**: No open issues or pull requests on his two repositories (looked at that day; his fork has issues turned off).
- **G7q was read and corrected before that** (`docs/STATUS.md`, "G7q corrected, and any command-line tool installed by asking"): a new program with a window is written once, its timer counts, and it says what it counts. The real Goose with a scripted model did as wanted. The real Qwen3 14B was not run with it.
- **At his word that day** ("visionclaw plus goose must be able to help the user easily run terminal commands such as android ADB, and install such tools as well, among other useful headless cli tools"): "install adb", "install pandoc", or any other command-line tool winget has, after a question each time ("Any tool in winget (Recommended)");
  commands for an Android phone, with what is wrong said in plain words; commands that wait for typing in a window of their own. **Nothing was installed by this way for real, no phone was connected, and none of it ran inside NVDA.** No phone, adb, scrcpy, jq or pandoc is on his computer.
- **What to do first**: look which version is in his NVDA, and ask before installing. Then the walk in `docs/TESTPLAN.md`: "run my countdown timer program" (the rest of G7q), G7r, G7s, G7t if he has an Android phone, then G7k, G7l, G7m, G7b, G8, G9 to G12 with G10 to G10g, and G7c2.
- **To ask him one day**: whether programs with windows, such as Zoom, may be installed through winget too. His yes was for command-line tools.
- **How to install a build in his NVDA** (only after his yes): list the files of `data` first; `Start-Process 'C:\Program Files\NVDA\nvda_slave.exe' -ArgumentList 'addons_installAddonPackage', '"<file>"'`; he answers NVDA's own three questions; he always starts NVDA twice, so wait for the second start; then compare the files and
  the data, and read both logs. **How to build**: `git archive HEAD` into an empty folder, copy `addon/engine` and `addon/native` of this checkout into it without overwriting (`cp -rn`), `python build.py`.

## Before that: programs that stay open, speech settings, C:\Program Files, accessibility in every coding task (2026-12-23)

- **G7f3 and G7j passed** inside NVDA on `test-2026-12-23b`, installed there since 09:34 that day.
- At his word everything in `docs/STATUS.md`, its end ("A window that stays open ..."), was built and tried **outside NVDA only**.
- **Released on 2026-12-23 at his word**: VisionClaw **1.29.0** (Latest), and in his fork `joshknnd1982/goose` the release `accessible-1.64.0-1`, "Goose 1.64.0, accessibility first" (Latest), built from the branch `accessible-1.64.0`; the same change is on the fork's main.
  The fork's goose.exe is not signed and has no local models of its own. VisionClaw does not use the fork: it installs the official Goose. GitHub's automatic jobs (Actions) are not enabled in the fork, and nothing was sent to the original project.
- **1.29.0 is in his NVDA** since 2026-12-23, 11:47, with his yes: all 788 files as built, his 181 data files there, both logs without a fault of VisionClaw's. **G7o passed there at 11:49** (the window and the installer into C:\Program Files), **G7p at 12:03**; next is G7q (see above). He always starts NVDA twice, so two starts in the logs a few seconds apart are no fault.
- **1.29.1 released the same day at his word** ("publish this on my github as a full release"): finished programs and installers tell Windows their names; NVDA's log had shown that the installer had none. Not in his NVDA unless a later line says so.
- **What to do first**: look which version is in his NVDA, and ask before installing. Then the walk in `docs/TESTPLAN.md`: G7q (new), G7k, G7l, G7m, G7b, G8, G9 to G12 with G10 to G10g, and G7c2.

## Before that: 1.28.0 released: finished programs, installers and add-ons installed in NVDA (2026-12-22, late)

- **1.28.0 is released** (tag `v1.28.0`), at his word ("put it on my github as the next full release"): test build `test-2026-12-22j` with the new number and what is new. **Installed in his NVDA** (2026.3.3) since 21:54 on 2026-12-22, with his yes: 783 of 783 files as released, all 180 files
  of his data there, both starts without an error of VisionClaw's. Nothing was asked of it there yet.

- At his word (his words are in `docs/STATUS.md`, its end): **every coding project ends in the finished program by itself**, with an installer where the words ask, also for Windows 7, Vista and XP; **every add-on VisionClaw writes is
  installed in NVDA** like any other, also for older versions of NVDA; and fewer questions: with his setting a task begins at once.
- The real compilers built, and the installer installed, updated and removed, outside NVDA (C, C++, C#, Rust, Python). **Nothing of it ran inside NVDA, and no real model ran under it.**
- **G7f failed on 1.28.0** at 22:05: after "Write it in Python instead" Qwen3 14B only talked about a game in Go and wrote nothing, and VisionClaw called it finished. Corrected in `test-2026-12-22k` (`docs/STATUS.md`, its end) and **released as 1.28.1** at his word the same night, **installed in his NVDA** since 22:50 with his yes (783 of 783 files as released, all 181 files of his data there, no error of VisionClaw's at the start). **G7f passed there** at 23:01. The log and the file showed what he could not hear: the model's second round only told of improvements, and "Roll Dice" was not spoken. Corrected in `test-2026-12-22l` (**in his NVDA since 23:51** that day, with his yes). **G7f2 ran there** on 2026-12-23 at 07:52: corrected and built, but slowly (703 seconds), and the score was still not spoken. Corrected in `test-2026-12-23a` (`docs/STATUS.md`, its end), **installed in his NVDA since 08:37** on 2026-12-23 with his yes (783 of 783 files as built, all 181 files of his data there, no error of VisionClaw's at the start); **G7f2 and G7g passed there** at 08:42 and 08:43. One field of the game had no name, and VisionClaw's own advice for it led nowhere; corrected in `test-2026-12-23b` (`docs/STATUS.md`, its end), **installed in his NVDA since 09:34** on 2026-12-23 with his yes (783 of 783 files as built, all 181 files of his data there, no error of VisionClaw's at the start), which G7f3 tries.
- **What to do first**: look which version is in his NVDA. Then the walk in `docs/TESTPLAN.md`: G7f3, G7j to G7m, G7b, G8, G9 to G12 with G10 to G10g, and G7c2.
- **PyInstaller**: he was told that this build offers to download it from pypi.org for Python programs, after a question that names it, and was asked for his yes or no; he said to release it and gave no separate word. It is on his computer already.

## Before that: 1.27.1 released; accessibility first in every language; the walk stands before G7f (2026-12-22, night)

- **1.27.1 is released** (tag `v1.27.1`), at his word, with everything below and a crash of NVDA corrected (`docs/STATUS.md`, its end). **Installed in his NVDA** since 20:37 that day, with his yes: every file as released, his data there.

- **G7a passed** inside NVDA on 1.27.0 at 18:54. **G7c and G7d passed** on build h, at 20:05 and 20:08. **G7e failed**: every question typed in the description window did nothing, also in the released 1.27.0 (`intent` was not imported); corrected in build `test-2026-12-22i`, installed in his NVDA since 20:24 that day with his yes, and **G7e passed** there at 20:26. **G7h passed** on 1.27.1 at 20:43. **G7f is next.** Since 1.27.1, in no build yet: an add-on turned on says that VisionClaw runs it and that NVDA's list does not have it, and one saved as a file goes to Documents where Windows has it. New in build i besides: a model that had to start on a slower chip goes back to the graphics card once it is free (`runtime.moveBack`), and no second full stop after a closing quote. The part of G7a about a game that waits for typing comes with G7f.
- **On build g, G7c's second part** answered with a bare command; corrected, and **Qwen3 14B can be chosen for planning** too, with pictures going to Qwen3.5 9B (`docs/STATUS.md`, its end). Both are in test build `test-2026-12-22h`.
  **Installed in his NVDA** since 20:02 that day, with his yes. 
- **Issues and pull requests on GitHub: none** were there that evening, open or closed.
- **Accessibility comes first in every program, whatever its language**, at Josh's word (`CLAUDE.md`, the rule on Goose; `claw/accessible.py`; `docs/PLAN-goose.md`, its last part). Tested with plain Python and a scripted
  Goose. Not tried: a real model under it (needs the graphics card: ask him), and anything of it inside NVDA.
- **The coder he chose is used for Goose** also under "VisionClaw picks". He has set "Which model does each job" to "The models I chose" himself; his coder is Qwen3 14B, his other model Qwen3.5 9B.
- **What a command or a program writes is said as it was written**, with its lines and signs.
- All of it is in test build `test-2026-12-22g`, version 1.27.0. **Installed in his NVDA** (2026.3.3) since 19:38 that day, with his yes: 778 of 778 files as in the release, all 177 files of his data there, and no error of VisionClaw's at the start.

**What to do first**: the prompt at the top of `next_prompt.md`. **Claude Opus 5.6, effort high.**

## The same evening: VisionClaw reads what is meant; 1.27.0 released (2026-12-22)

The session that began the walk at G3 ended up building, at Josh's word, what his questions showed was missing. What he said, what he answered and what is done and open is in
`docs/PLAN-goose.md`, "VisionClaw code: say it in plain words": **read that part first.** What was measured and what was never tried is in `docs/STATUS.md`, "VisionClaw code: said in plain words".

- **1.27.0 is released** as a full release marked Latest (tag `v1.27.0`), with everything since 1.26.0: the Janas engine and the best fit, Goose and its window, programs taken apart, and this evening's work.
- **1.27.0 is installed in his NVDA** (2026.3.3) since 2026-12-22, 17:25, with his yes; he answered NVDA's own question and restarted it himself. Read afterwards: 777 of 777 files the same as in the release, his 177 files
  of data with both models there.
- **G3 and G4 passed** inside NVDA on `test-2026-12-22f`. G7a is next, and G7c to G7i are new.
- **Nothing of this evening ran inside NVDA.** Downloads, Java, JavaScript, Go, Android, compiling by Goose and NVDA add-ons by Goose were tried by nobody, as he wanted: others test them and open issues and pull requests.
- NVDA add-ons go through Goose, and the old writer stays the fallback (his words).
- Of the graphics card he said yes to about 15 minutes for measuring that evening; about 4 were used. Ask again.

**What to do first**: the prompt at the top of `next_prompt.md`. **Claude Opus 5.6, effort high.**

## The walk through goes on from G3 (2026-12-22, from about 15:05)

A new session (Claude Opus 5.6; Josh said to keep it at extra high effort: "Keep extra high") takes him through G3, G4, G7a, G7b and G8 to G12 on
`test-2026-12-22f`. Before G3 was run it found two things by reading the code and corrected them, **in no build yet** (the end of `docs/STATUS.md`): a project made again
where a deleted one was took over the old one's last task, and the question before a new project now says when the folder lies in OneDrive, as his Documents
folder does. On build f he must not say "what did Goose change" or "tell Goose to continue" between G3 and the end of G4.

## The same morning: Goose can run its commands without a question for each (2026-12-22, about 10:00)

At Josh's word a third choice of the setting "While Goose works on a task, ask" (`docs/STATUS.md`, "Goose without a question for each command"). Tested with
plain Python only; step G11b of `docs/TESTPLAN.md` is its first try inside NVDA. It comes with test build `test-2026-12-22c`, which the session just below makes. The walk
through itself is that session's work.

## The same morning: Goose's own window got an app module (2026-12-22)

Josh asked for the accessibility problems of Goose's windows to be found and fixed "as an app module in the visionclaw addon". The running
Goose 1.64.0 was read on a hidden desktop, 31 windows, and `addon/appModules/goose.py` with `claw/goosewindow.py` was built from it: names, browse
mode, answers and questions said by themselves, Alt+0 to Alt+6. Tried on the real Goose outside NVDA and tested with stand-ins; **never run inside
NVDA**. Test build `test-2026-12-22a` is **installed** in his NVDA 2026.3.3 since 08:48 that day (by another session, with his yes; all 764 files
compared, NVDA's log without an error). **Steps G1 and G2 passed inside NVDA that morning**: Goose is set up with VisionClaw, its small test job took 45
seconds. Five faults they showed are corrected, in test build `test-2026-12-22b` (`docs/STATUS.md`, "Goose inside NVDA, G1 and G2"), which is
**installed** in his NVDA since 09:22 that day, with his yes (all 764 files compared, the data there; NVDA's log has one error, of its own add-on store). **G3 passed at 09:26. In G4** Goose's model thought without a limit and he stopped it after 45 minutes; the limit is in `test-2026-12-22c`
(published, `docs/STATUS.md`, "The room for thinking in Goose's work"). He had Garden deleted. It is **installed** in his NVDA since 10:29 that day, with his yes
(all 764 files compared, the data there, no error at the start; NVDA started twice, 20 seconds apart, as at 09:22: a normal exit each time, cause not known). **G3, G4, G5 and G7 passed at 10:36**: his spring program
was made in under five minutes (`docs/STATUS.md`, "Goose's first job that ended"). Three small faults are corrected in the code and in no build yet. He chose the setting
"free" himself. "Run my Garden program" is built at his word (`claw/gooserun.py`), and is in `test-2026-12-22d`, **installed** in his NVDA since 10:59 with his yes. **He deleted the whole folder Projects himself, on
purpose, on 2026-12-22; never restore it.** So the walk begins again with G3, a new project. G6 and G11b passed at 11:05. The tools that take a program apart are built with
his yes to four of them (`docs/STATUS.md`, "A program taken apart") and are in `test-2026-12-22e`, **installed** in his NVDA since 11:31 at his word. He deleted Qwen 4; his
models are Qwen3.5 9B and Qwen3 14B, both Q4_K_M. **Writing a program again was measured with both his models that day, with his yes, and much of it was built anew** (`docs/STATUS.md`,
"A program written again, measured with two models"): it is in `test-2026-12-22f`, published and **installed** in his NVDA since 14:58 that day, with his yes. **Next: G3, G4, G7a, G7b, G8 to G12 with him.** What is found, fixed and left is in `docs/PLAN-goose.md`, "The running window".
What is next: the walk through G1 to G12 with G10 to G10g in his NVDA; its prompt is the first in `next_prompt.md`.

## Before that: no Automatic choice of engine; the Janas plan has nothing left to build (2026-12-22)

After hearing the three engines compared (llama.cpp the best overall on his computer, Magnitude about as fast, Janas slower), the owner said of the choice
Automatic (JQ8 of `docs/PLAN-janas-lookatmyquant.md`): **"yes, leave it out."** llama.cpp stays the default and Janas the user's own choice; no code
changed. **He closed the project the same day ("Close it now") and was told in the chat that it is complete.** Steps J1 to J11 of
`docs/TESTPLAN.md` were run by nobody, so it is not confirmed inside NVDA; there was no issue and no pull request on GitHub. Only what others report is
left, corrected as it comes; the prompt for that is in `next_prompt.md`. Goose's walk through is a line of work of its own, with a session at work on it.

## Before that: the Magnitude engine measured and left out (2026-12-22)

Phase M0 of `docs/PLAN-magnitude.md` was measured on 2026-12-21 with Qwen 4 only: about as fast as llama.cpp on his computer, not clearly faster, slower to get
ready, and it went to huggingface.co by itself until its web requests were refused (the end of `docs/STATUS.md`). Asked whether the plan goes on, the owner said
**"Leave it out"**. The engine is deleted, its unused code is out of the add-on again, and only the plan and `tests/live_magnitude.py` stay. **Nothing of it is
to be done** until he asks for it. What is next is the Janas part just below and Goose's walk through; the Janas prompt is the first in `next_prompt.md`.

## Before that: others walk through the Janas part, remotely (2026-12-21, late in the evening)

The owner's words: "I will have others do the walkthrough remotely later on, then they can make issues and pull requests", and "tell me when
this whole project is complete". So steps J1 to J11 of `docs/TESTPLAN.md` are not done with him, and no build is installed in his NVDA for
them (it holds a 1.26.0 without Janas and without Goose; the newest build on GitHub is `test-2026-12-21e`). **None of the steps has run.**
**J8 is done** in the short form he chose ("Yes, short run"): 244 of 255 right on both engines, Janas 1.9 times slower; the real engine was got, tested,
used and removed by VisionClaw's own code outside NVDA, and three faults were corrected (the end of `docs/STATUS.md`), published in `test-2026-12-21e`.
What is left of `docs/PLAN-janas-lookatmyquant.md`: what the others report (the choice Automatic, open then, was dropped on 2026-12-22). The session that finishes tells him in the chat that
the project is complete; none says it earlier. His words were about the Janas part; ask him before taking Goose's steps G1 to G12 the same way.

## Before that: the Janas-LLM engine and the best fit for Qwen 4 built (2026-12-21, at night)

Built by the session that measured Janas in phase J0 (Claude Opus 5.6, high effort) after the owner's "Go on with Janas
too": phases J1 to J7 and J9 of `docs/PLAN-janas-lookatmyquant.md`. **Tested with stand-ins only**: VisionClaw's own code has never
fetched the real engine, and nothing ran inside NVDA. Published in the test build `test-2026-12-21d`, which holds the Goose bridge
too; it is not installed in his NVDA. llama.cpp stays the engine in use; the real Janas and its 22.7 GB model file of
the measuring were deleted. Read the plan's part "What was built" and the end of `docs/STATUS.md`. **What was next then** (changed since, see above): the steps J1 to J11
of `docs/TESTPLAN.md` in NVDA with him (J10 of the plan), then measuring on the sets (J8), each real download only with his yes. The
prompt is the first in `next_prompt.md`. The Goose bridge, below, waits for its own walk; the Magnitude session has work in the main
folder that is not committed: leave it alone. To add an engine, as Magnitude's plan will: a `Kind` in its module, a line in
`enginekinds.KINDS`, its choice in `settings.ENGINE_KINDS`, and a case in `tests/test_enginekinds.py`.

## The same evening: the bridge to Goose built, and measured outside NVDA (2026-12-21, about 21:30)

Built at the owner's word by the session "VisionClaw feature implementation goose" (Claude Opus 5.6, high effort). Goose 1.64.0
is installed on his computer with his yes; whether it stays is his to say. His model Qwen4 did 8 of 8 small coding tasks right
in the real Goose. **Nothing of it has run inside NVDA.** Read `docs/PLAN-goose.md` ("The owner's answers", "What G1 measured",
"What was built") and the end of `docs/STATUS.md`. **What is next**: he walks through steps G1 to G12 of `docs/TESTPLAN.md` in
NVDA with the test build; what breaks is fixed; then G2, the accessibility fixes in his fork. The prompt is the first in
`next_prompt.md`. The Janas session builds its phases J1 to J9 in the main folder at the same time, and the Magnitude session has
work there that is not committed: leave both alone.

## Before that: a plan for a bridge between VisionClaw and Goose Desktop (2026-12-21, about 15:50)

The owner asked for a Markdown plan, pushed to GitHub, and no code: a bridge between VisionClaw and Goose Desktop (the
open-source AI agent of `aaif-goose/goose`, which he forked as `joshknnd1982/goose`), an audit of Goose Desktop for
accessibility, Git Bash "if needed", and installation and setup done by VisionClaw for a user who cannot read or write
code. The plan is `docs/PLAN-goose.md`; it is item 3.81 in `CLAUDE.md`. **Nothing is built. Goose is not installed on his
computer, and nothing of it was downloaded as a program or run.** The fork's source (identical to upstream at commit
`d7dcf763`, version 1.64.0) was read in a shallow copy in the session's temporary folder, which was deleted afterwards.
What the plan says in short: Goose is driven through the Agent Client Protocol, so VisionClaw can hand it a task, speak
its answer, ask every permission question itself in plain words and stop it; Goose would use VisionClaw's own local
model; Goose's own default approves every tool call by itself, so the setup sets its asking mode and reads it back; its
shell on Windows is `cmd` unless told otherwise, and PowerShell is proposed because VisionClaw can explain a PowerShell
command and not a bash one; Git itself is needed (restore points, undo, publish), bash scripts inside VisionClaw are
not; winget has Goose, for one user without administrator rights. The audit, from the source only: the desktop app's
first screen cannot be worked with the keyboard, a new answer and a permission question are not announced, no key stops
an answer, and many controls have no name; none of it was run under NVDA. **The plan's questions Q1 to Q16 are not
answered.** **Next: phase G0, his answers; then G1, the first time anything of Goose runs (the audit under NVDA with
him, and whether a model on his disk can do this work at all).** The prompt is the first one in `next_prompt.md`. This
is its own line of work beside the Janas plan below; which of the two comes first is the owner's to say.
**The owner chose the model for it the same day: "I think opus 5.6 should be used for all this, at high."** So every
session on the Goose plan, and every subagent it starts, is Claude Opus 5.6 at high effort, never max; the Goose prompt
in `next_prompt.md` says so. He also said: "and ensure the prompts are always in next_prompt.md in case sessions get
deleted." That is now a rule in `CLAUDE.md` ("The prompt is also written into `next_prompt.md`, every time"): every
session writes its next prompt into that file as its first section, as well as printing it in the chat.

## Older: a plan for Qwen 4 on any computer, with Janas-LLM and LookAtMyQuant's builds (2026-12-21, afternoon)

The owner named eleven sources (LookAtMyQuant's builds of Qwen4 35B A3B, its repository and build guide, a MindStudio
article, the Janas-LLM engine, its two model cards, a Reddit thread) and asked for a plan, pushed to GitHub, and no code.
The plan is `docs/PLAN-janas-lookatmyquant.md`. **Nothing is built, and nothing was downloaded to keep, unpacked or run.**
What it says in short: Janas-LLM (C, GPL 3 or later, one zip for Windows x64 and one for ARM64, a server that holds an
answer to a JSON schema, opens VisionClaw's GGUF files as they are) is added as a second engine beside llama.cpp;
LookAtMyQuant's own runtime (Python, PyTorch, NVIDIA or Apple only, no forms) is not put into VisionClaw; a scan of the
computer and a set-up, "set up Qwen 4 for this computer", suggest one build and one engine and list every other. Of
LookAtMyQuant's builds Janas reads two today (14.7 GB and 19.1 GB), not the 3.5 GB split; Qwen 4 in Janas reads no
pictures yet; every speed in the sources is its maker's. The Reddit thread could not be opened from a Claude session and
was not read. It is item 3.80 in `CLAUDE.md`. Another session's plan, `docs/PLAN-goose.md`, lay untracked in the folder
that afternoon and was left alone.

**The owner answered JQ1 to JQ9 in the same session**, one question at a time, and chose the recommended answer each
time; they are in the plan's part "The owner's answers", in his words. In short: Janas may be downloaded once to measure
it and is deleted afterwards; it is measured with the Qwen 4 file on his disk and with LookAtMyQuant's 14.7 GB build as a
JNS file (a download of 22.7 GB into a scratch folder); `prabanta-dev` may be a publisher, `shinmegamiboson` is not;
LookAtMyQuant's two converted builds may be offered and the 1-bit build may not; LookAtMyQuant's own runtime is left out
and not measured; a small model that sees runs beside Qwen 4 in Janas; a calibration is asked about first; an Automatic
choice of engine is built and llama.cpp stays the default; this plan comes before Magnitude's. Still nothing is built,
downloaded or run. **Next: phase J0 (measure Janas on his computer from a terminal, outside NVDA), and nothing past its
decision gate.** The prompt is the one headed "Qwen 4 on any computer" in `next_prompt.md` (the second one there since the
Goose plan's was put before it). **The owner then said: "I think opus 5.6 at high should be used for all this."** So every
session on the Janas plan is Claude Opus 5.6 at high effort, never max, and any subagent it starts too; the prompt says so.

## Older: the VisionClaw chat project is closed (2026-12-21)

The owner said: "just tick off all of those, c1 c76. I will let others come back and fix bugs later. I want to get this project done." So C1 to
C76 are ticked, Phase 9 and `docs/PLAN-chatbot.md` are closed, and 1.26.0 is its release. **The ticks mean that he closed the steps, not that they
were run: nothing of the chat is confirmed inside NVDA by a recorded run**, and nobody may say so because of them. **Next for the chat: only bugs
that others report** (issues and pull requests of joshknnd1982/visionclaw); the prompt is the one headed "The VisionClaw chat is closed" in
`next_prompt.md` (the second one there since the plan above was written). The other open
work of VisionClaw, which is no part of the chat, is unchanged.
**Looked for reports the same day at about 14:45, with that prompt: no issue, comment or pull request was there**, so no code changed.

## Older: 1.26.0 stays as released; other users test the chat (2026-12-21, evening)

The owner said: "publish as is, full release, other users can test and make pull requests later", and that C1 to C76 are skipped for now. The release
was there already: `v1.26.0`, full, Latest, both files; downloaded again through README's install link, it is the file that was built. GitHub
had no issue, comment or pull request. **No step of the walk through was run in this session, none is ticked, and no code changed.** His NVDA has
`test-2026-12-21b`, whose code is that of 1.26.0 (only the engine, the developer guide and the help page are newer in the release).
**Looked again later the same day, with the prompt for testers' reports: still no issue, comment or pull request, so nothing was changed.**
**Next: reports and pull requests, when they come.** The project is not complete until C1 to C76 were really run and what they find
is released. The prompt is the first one in `next_prompt.md`.

## Older: Phase 9 of the VisionClaw chat, 1.26.0 released, the walk through inside NVDA open (2026-12-21)

Measured, before the chat and now, with the only model on the owner's disk (Qwen4 35B A3B) and, with his yes, Qwen3.5 4B in a temporary
folder: nothing got worse. Timed on the card, shared and on the processor alone. A dry run of the walk through with the real Qwen4 found
six faults, all corrected with tests ("Phase 9" at the end of `docs/STATUS.md`). The walk through is written: `docs/TESTPLAN.md`, "The
VisionClaw chat", C1 to C76, with practice files made by `python tools/practice_files.py`. **None of it is ticked and nothing of the chat
is confirmed inside NVDA**: on 2026-12-21 the owner reported C1 to C69 as working, then said that not all were run and that others will
test them later. The test build `test-2026-12-21b` is published and installed in his NVDA, and the practice files are in
Documents\VisionClaw practice. **1.26.0 is released** (2026-12-21, at his word, with llama.cpp build 13581).
What comes next is in the part above.

## Older: Group 8c of the VisionClaw chat is done, with idea 21, search by meaning (2026-12-21)

The embedding model found more than the way without a download, so it was built by the owner's word (`claw/meaning.py`,
`meaningfinder.py`): "get search by meaning" in the chat downloads Qwen3-Embedding 0.6B (610 MB) after a question; questions about attached
files then find passages in other words too, on the processor. Tested with plain Python, the real wxPython and the real models outside
NVDA; **not run inside NVDA**, not released. The model is not on the owner's computer for VisionClaw yet: the copy measured with was in
the session's own temporary folder. `docs/STATUS.md`, "Group 8c, idea 21". **Next: Phase 9 of `docs/PLAN-chatbot.md`**, effort high.

## Older: Group 8c of the VisionClaw chat, idea 20 is built: projects (2026-12-21)

O5 was answered: idea 20 "Yes, build it (Recommended)", idea 21 "B, download and measure" (the embedding model is downloaded, measured,
and built only if it finds more than the chat's own model naming other words; else deleted). The owner also said: high effort from now on,
extra only if needed. Projects are built (`claw/chatprojects.py`, `chatproject.py`, `projectsui.py`; "start a project called Garden",
Alt+J): a text file with his instructions and the places of his files, and the chats he saves in it. Tested with plain Python, the
real wxPython and the real Qwen4 35B A3B outside NVDA; **not run inside NVDA**, not released. `docs/STATUS.md`, "Group 8c, idea 20".

## Older: Group 8b of the VisionClaw chat is done, with idea 19, a private chat (2026-12-21)

The same session built idea 19 after idea 18, the last of Group 8b. The check box "Private chat (nothing of it is kept)", Alt+I, or
"make this a private chat": the chat is never offered to be saved, and when it ends the list of its changes, the copies for "undo
that", PowerShell's history and the place in a book are gone from VisionClaw's folders (`claw/chatprivate.py`, the class
`_PrivateChat` in `chatmore.py`, `debuglog.quiet(private=)`). Tested with plain Python (0 failed), the wording sets (64 of 64; held
out 30 of 30 at its first run), and the same talk held private and ordinary with the real Qwen4 35B A3B outside NVDA, every file of
the data folder read afterwards. **Nothing of Group 8b ran inside NVDA.** Still 1.26.0, not released, no test build, nothing installed
in the owner's NVDA. Next is **Group 8c**, which needs the owner's yes first (question O5: projects, and search by meaning with a
small embedding model); the prompt is the first one in `next_prompt.md`. After it, Phase 9: measuring, the walk through inside NVDA
with the owner, the release.

## Older: Group 8b of the VisionClaw chat, idea 18 is built: the whole chat saved as a document (2026-12-21)

The same session built idea 18 after idea 17. The new Export chat button of the chat, Alt+X, or "save this chat as a Word
document", "export this chat as a web page" saves the whole chat as a Word document, a LibreOffice Writer document or a web page
(`claw/chatexport.py`, the class `_ExportTurn` in `chatmore.py`), with a heading for each message of the user's and the answer
under it, through Phase 7a's turn (asked first, own folders, never over a file, read back, undone). Tested with plain Python
(tests written first; 0 failed), the wording sets (48 of 48; held out 25 of 25 at its first run), and a talk with the real Qwen4
35B A3B outside NVDA whose three documents LibreOffice opened. **Nothing of it ran inside NVDA.** Still 1.26.0, not released, no
test build, nothing installed in the owner's NVDA. Next is idea 19, a private chat; the prompt is the first one in
`next_prompt.md`.

## Older: Group 8b of the VisionClaw chat, idea 17 is built: "are you sure?" (2026-12-21)

The same session built idea 17 after idea 16. "Are you sure?", "is that right?" or "double-check that" after an answer of the
chat looks each sentence of it up again in the file, the pages or the picture it was taken from, and says which are there and
which are not, with the source's own words (`claw/chatsure.py`, the class `_SureTurn` in `chatmore.py`, `Session.basis`). Plain
code decides where it can; the model compares only a sentence in other words. A total or a count is worked out again; an answer
from what the model knows is said to have nothing to check it against. Tested with plain Python (tests written first; 0
failed), the wording sets (70 of 70; held out 40 of 40 at its first run), and the real Qwen4 35B A3B outside NVDA (61 true and
false sentences, the held-out 30 of 30 at its first run; whole conversations 12 of 12). **Nothing of it ran inside NVDA.** Still
1.26.0, not released, no test build, nothing installed in the owner's NVDA. Next is idea 18, a chat exported as a Word or Writer
document or a web page; the prompt is the first one in `next_prompt.md`.

## Older: Group 8b of the VisionClaw chat, idea 16 is built: what you can ask about an attached file (2026-12-21)

The same session built idea 16 after idea 15. After a file is attached to the chat, one sentence gives three examples that fit
what is in it ("what is the total of Amount?", "what does it say about Refunds?", "fill in this form"), once for each kind of
file in a chat; "what can I ask about this file?" says all of them; "stop the suggestions" and a setting turn the sentence off
(`claw/chathints.py`, no model asked). A test types every example for every kind of file through the chat's own route. Tested
with plain Python (tests written first; 0 failed), the stand-in NVDA test, the wording sets by plain code (42 of 42; held out 25
of 25 at its first run, no rule made from it), and the real Qwen4 35B A3B outside NVDA (22 of 22 answers to the examples).
**Nothing of it ran inside NVDA.** Still 1.26.0, not released, no test build, nothing installed in the owner's NVDA. Next is idea
17, "are you sure?"; the prompt is the first one in `next_prompt.md`.

## Older: Group 8b of the VisionClaw chat, idea 15 is built: "Continue in chat" in the other windows (2026-12-21)

The same session built idea 15 after idea 14. In the description window and in the Ask VisionClaw window there is a button,
"Continue in chat" (Alt+U), and typing or saying "continue in the chat" there does the same (`claw/chatfrom.py`,
`Session.carry` in `chattools.py`, `continueInChat` in the plugin). The chat opens with what that window shows at the end of
it: the picture, its description and every question asked about it with the answers, or the last request and its answer. What
was typed and not sent waits in the Message box. Nothing goes on while something is still being written. Tested with plain
Python (tests written first; 0 failed), the real wxPython, the stand-in NVDA test, the wording sets by plain code (58 of 58;
held out 31 of 31 at its first run, no rule made from it), and the real Qwen4 35B A3B outside NVDA (12 of 12 at the second
run, after the first showed that "what is in the sky?" was answered without the picture). **Nothing of it ran inside NVDA.**
Still 1.26.0, not released, no test build, nothing installed in the owner's NVDA. Next is idea 16, follow-up suggestions after
attaching a file; the prompt is the first one in `next_prompt.md`.

## Older: Group 8b of the VisionClaw chat, idea 14 is built: the chat's answer sent to a program (2026-12-17)

The same session built idea 14 after idea 13. Go to the place where the text should go, press NVDA+Alt+Q, ask for the
answer, then say "put that in my email", "type that where I was", "paste your answer into Word", "put the first paragraph in
my email" or "put your previous answer in Notepad" (`claw/chatsend.py`, the turn in `chatmore.py`). Plain code makes the
answer plain text (Markdown's marks out, every word kept), checks that a program the message names is the one that was in
front, switches to it, and VisionClaw's own `type_text` types it through the orchestrator's tools, with its checks and its
read-back; its question, asked every time, begins "The text to type is the chat's last answer, not your own words." and
says the whole text; then back in the chat. It never presses Send. Tested with plain Python (tests written first; 0 failed),
the stand-in NVDA test, the wording sets by plain code (54 of 54; held out 30 of 30 at its first run, no rule made from it),
and the real Qwen4 35B A3B outside NVDA with stand-in windows (**nothing typed into the computer**): its first run found two
faults (VisionClaw's own "Typed ..." turn counted as the last answer; a bold title taken for the first paragraph), both
corrected; the third run 5 of 5. **Also found: `tests/run_all.py` lists tests by name and did not run `test_chatstudy.py` or
`test_chatphotos.py`**; all three new test files are in it now, and what they found was corrected (two wordings recorded,
and idea 7 no longer proofreads the attached document for "proofread the email I'm writing"). **Nothing of it ran inside
NVDA.** Still 1.26.0, not released, no test build, nothing installed in the owner's NVDA. Next is idea 15, "Continue in chat"
buttons in the description and Ask windows; the prompt is the first one in `next_prompt.md`.

## Older: Group 8b of the VisionClaw chat, idea 13 is built: a folder of photos (2026-12-17)

The session that built ideas 8 to 12 built idea 13 next, after asking the owner first whether a caption may be written into
a photo file itself: he answered "No, captions file only", so **no photo file is ever changed**. Type "describe the photos in
my Holiday folder" (or "describe the photos in this folder", "describe my photos", "describe these pictures", "... including
subfolders"): plain code lists the photos (the kinds VisionClaw opens, at most 40; a HEIC file said and left out), says how
long and asks first where it is long, and the chat's model describes each one at a time, with the words NVDA's OCR read in it
and when it was taken from its own facts; never who a person is or where it was taken (`claw/chatphotos.py`, the turn in
`chatmore.py`, `Session.photos`). Then "find the one with the dog": plain code looks in the captions, the OCR words and the
file names, with words that mean the same, and the model chooses among the captions only where plain code finds none, said
as its choice. "Save the captions as a Word document" saves a table through Phase 7a's writer as a new file; asked to put the
captions into the photos, VisionClaw says it never changes a photo and saves a file. Tested with plain Python (tests written
first; 0 failed), the wording sets by plain code (54 of 54; held out 32 of 32 at its first run, but seen on the screen before
it, so spent), and the real Qwen4 35B A3B outside NVDA on two of Windows' own pictures and four drawn ones: 8 of 8 captions
with the words written first; at the first run 7 of 8 searches ("sunset" also found a drawn house with a sun, because "sun"
and "sunset" were one group; now apart), at the second the right photo for 8 of 8. Idea 4's scan reading was found taking
"save the photo captions to a text file" and now leaves captions alone. The photos and the saved captions are in
`C:\Users\joshk\VisionMate\tryout\phase8b13` for the owner to open. **Nothing of it ran inside NVDA.** Still 1.26.0, not
released, no test build, nothing installed in the owner's NVDA. Next was idea 14, sending an answer to a program, now built
(above). Its `tests/test_chatphotos.py` was not in `tests/run_all.py` until idea 14.

## Older: Group 8b of the VisionClaw chat, idea 12 is built: study mode (2026-12-17)

The session that built ideas 8 to 11 built idea 12 next, at the owner's prompt. Attach a document and type "quiz me on this
document" (or "make flash cards from the PDF", "ask me 5 questions about chapter 2", "quiz me on osmosis", "write ten
questions about this document for my students"): plain code makes the questions from the document's own sentences
(definitions, numbers, names, keys, a table's rows) and asks them one at a time (`claw/chatstudy.py`, the turn in
`chatmore.py`, `Session.study`). While a question waits, whatever is typed is the answer, unless it is one of the study's own
words (skip, I don't know, flip, give me a hint, say the question again, where is that, count it as right, how am I doing, stop
the quiz, save the questions) or a question to the chat, which is answered while the quiz waits. Plain code words the
questions it can and judges numbers (also said in words), keys, names and the document's own words; the chat's model only
words a question about a number, a name or a key (held against its sentence) and says whether an answer in other words means
the same, said as the model's. After the quiz: "quiz me on the ones I missed", "save the questions as a Word document" (with
"and my answers" too), through Phase 7a's writer as a new file. Nothing is kept unless saved. Tested with plain Python (tests
written first; 0 failed), the wording sets by plain code (90 of 90; held out 45 of 46 at its first run, no rule made from
it), and the real Qwen4 35B A3B outside NVDA: its first run found a fault of plain code (a definition's words "one" and "two"
taken as numbers), corrected; then every question it worded held, plain code judged every answer as written, and the model
judged 3 of 5 answers in other words as written and the other 2 partly right, with fair reasons. Both saved files opened in
LibreOffice. The documents and the saved questions are in `C:\Users\joshk\VisionMate\tryout\phase8b12` for the owner to
open. **Nothing of it ran inside NVDA.** Still 1.26.0, not released, no test build, nothing installed in the owner's NVDA.
Next was idea 13, a folder of photos, now built (above).

## Older: Group 8b of the VisionClaw chat, idea 11 is built: a document translated into a new file (2026-12-17)

The session that built ideas 8, 9 and 10 built idea 11 next, at the owner's prompt. Attach a document and type "translate
this document into Spanish" (or "translate it into French" right after attaching it, "make a German version of the report",
"translate pages 2 to 4 of the PDF into English", "translate report.docx into Italian as a text file"): VisionClaw asks once,
naming the new file ("Report (Spanish).docx"), where it goes and about how long; the chat's model translates it a part at a
time (each heading, paragraph, item, cell and sheet's name alone); plain code holds every part's numbers (whatever marks a
language writes), keys, addresses, file names and names against the original, asks the model once more where they do not
hold, and keeps the original's words where it wrote no translation (`claw/chattranslate.py`, the turn in `chatmore.py`). The
new file is written with Phase 7a's writer beside the original, never over a file, in the language translated into, with
VisionClaw's note at its top and the parts to check at its end in the user's own language (the writer now keeps a block's own
language); the original is never changed; Escape writes nothing and asking again goes on from where it stopped. No language
named is asked for, typed. Tested with plain Python (tests written first; 0 failed), the wording sets by plain code (69 of 69;
held out 35 of 36 at its first run, no rule made from it), and the real Qwen4 35B A3B outside NVDA: seven documents of seven
kinds, 7 of 7 by plain code's judging once the script's own Markdown check read the file, every number, key, address and name
kept, each office file opened by LibreOffice; reading them found wrong meanings the checks do not catch ("printer" as the
machine in French, a made-up Italian word, German mixing "Sie" and "du"), which the note warns about. The originals and their
translations are in `C:\Users\joshk\VisionMate\tryout\phase8b11` for the owner to open. **Nothing of it ran inside NVDA.**
Still 1.26.0, not released, no test build, nothing installed in the owner's NVDA. Next was idea 12, study mode, now built
(above).

## Older: Group 8b of the VisionClaw chat, idea 10 is built: books, e-mails and zip files (2026-12-17)

The session that built ideas 8 and 9 built idea 10 next, at the owner's prompt. Attach an EPUB book, an e-mail saved as a
file (.eml) or a zip file with Control+O: they are read by plain code like every other kind (`claw/documents/epub.py`,
`mail.py`, `ziplist.py`, every zip through `safezip`). A book: "list the chapters", "read chapter 3", "read the next
chapter", "go back a chapter", "who wrote this book"; its chapters are its own table of contents, else its headings, else
the lines that begin with "Chapter" and a number (`chapters.py`; LibreOffice 26.8.3 exports an EPUB that way). "Where was
I" (O7, "A file of its own"): after every piece read aloud the place is kept in `bookplaces.json` in VisionClaw's data
folder (`claw/bookplaces.py`: the place, the day, the book's name, size and SHA-256, never its words), so "where was I" and
"continue reading" work in any later chat, "continue reading Emma" finds the book in the user's own folders, and "which
books have you kept my place in", "forget my place in this book" and "forget all my places" (asked first) work in words. An
e-mail: "who is this email from", "when was it sent", "list the attachments" (listed, never opened). A zip: "what's in the
zip", "how many files", "is there a PDF in the zip", "the biggest file" (nothing unpacked; "unzip it" says how). Tested with
plain Python (tests written first; 0 failed), the wording sets by plain code (74 of 74; held out 45 of 45 at its first run),
a book LibreOffice exported and a zip Windows made, and the real Qwen4 35B A3B outside NVDA: 21 of 21 messages at the second
run, after three corrections made from reading the first (a question about "the email" was taken for talk; the model copied
the new turns' notes as "(VisionClaw: ...)"; a book without headings placed every answer under its title). The book, the
e-mail and the zip are in `C:\Users\joshk\VisionMate\tryout\phase8b10` for the owner to try; idea 10 writes no office file
(its one file is `bookplaces.json`), so there is nothing to open in LibreOffice. **Nothing of it ran inside NVDA.** Still
1.26.0, not released, no test build, nothing installed in the owner's NVDA. Idea 11 was built next (above).

## Older: Group 8b of the VisionClaw chat, idea 9 is built: recordings transcribed (2026-12-17)

The same session built idea 9 right after idea 8. Attach a sound file or a video with Control+O, or type "transcribe
meeting.mp3": the speech model VisionClaw uses for asking by voice (Qwen3-ASR 0.6B) writes down what is said, a piece of
about a minute at a time cut at a pause, in an engine of its own on the processor (`transcriber.py`); a file that is not a
WAVE file of 16 kHz goes through the FFmpeg VisionClaw keeps, only where it is on the computer already; the transcript is
attached with the time of each part (`claw/chatsound.py`, `Address.time`), always said to be a transcript that may be
wrong; then "read the transcript", "summarize the transcript", "what does the transcript say about the shed?" and "save the
transcript as a Word document" (Phase 7a's save, `chattools._saveTurn(source=)`). Without the speech model or FFmpeg, the
words that get them are said and nothing is downloaded. Tested with plain Python (tests written first; 0 failed), the
wording sets by plain code (50 of 50; held out 29 of 30 at its first run), and for real outside NVDA: Windows' own voices
spoke three made-up texts, Qwen3-ASR transcribed six recordings (WAVE files of two kinds, an MP3 and a video through the
real FFmpeg, one of all three cut in pieces) with 54 of 55 spoken facts at the first run and 55 of 55 after two corrections
made from it (cut at the longest pause; the user's own words for the model), 7 to 9 times faster than they play, and the
real Qwen4 35B A3B answered five questions about the MP3's transcript rightly with their times; the saved transcript opened
in LibreOffice. The recordings and the transcript are in `C:\Users\joshk\VisionMate\tryout\phase8b9` for the owner.
**Nothing of it ran inside NVDA.** Still 1.26.0, not released, no test build, nothing installed in the owner's NVDA. Next is
idea 10, more kinds of file (EPUB with "where was I", e-mail files, the list of what is in a zip). Where it keeps a reader's
place in a book between chats was asked at the end of the session, and the owner answered "A file of its own" (O7 of
`docs/PLAN-chatbot.md`, written into CLAUDE.md's list of lasting stores): one file in VisionClaw's data folder with each
book's place, the day and what tells the book again, never its words. The prompt is the first one in `next_prompt.md`.

## Older: Group 8b of the VisionClaw chat, idea 8 is built: the web page or document in front, discussed (2026-12-17)

The session "VisionClaw chat, Group 8b" (Claude Opus 5.5 at extra effort, no subagent) built idea 8, the first of Group 8b.
Go to a web page, or a Word or LibreOffice Writer document, press NVDA+Alt+Q and type "discuss this page", "summarize this
article", "what does this page say about returns?" or "discuss the document I have open in Word": what was in front when
the chat was opened is read through NVDA a piece at a time on NVDA's main thread (`frontreader.py`), made a document by
plain code (`claw/documents/onscreen.py`: a page from its main part, its menus and banners counted and said; never what is
typed into a one-line field) and attached like a file with no path (`claw/chatfront.py`, `chatmore.py`), so that every
question, summary, part read aloud and list of Phase 2b works on it; "discuss the whole page" and "discuss this page again"
too; an edit, proofreading or an accessibility check of it is refused with a sentence that says to save it and attach the
file. Tested with plain Python (tests written first; 0 failed), the wording sets by plain code (63 of 63; held out 38 of 38
at its first run), and the real Qwen4 35B A3B on a made-up page and Word document standing for what NVDA reads: 11 of 13 at
the first run, 13 of 13 after two corrections made from it (a Word document read through NVDA keeps its pages; a plural of
a word that is there is no made-up name, in `llm.factsNotFound`). **Nothing of it ran inside NVDA**: whether a real browser,
Word and Writer give NVDA's fields as its source says, and whether Writer's text reaches paragraphs off the screen, is the
first thing to try there. Still 1.26.0, not released, no test build, nothing installed in the owner's NVDA. Committed and
pushed with idea 9.

## Older: Group 8a of the VisionClaw chat is done: idea 7, a document proofread (2026-12-17)

The session "VisionClaw chat, Group 8a, idea 7" (Claude Opus 5.5 at extra effort, no subagent) built idea 7, the last of
Group 8a. Attach a document and type "check the spelling in this document", "check the spelling and grammar of this
document" or "is the grammar ok in this essay?" for a list that changes nothing, then "fix them"; or type "proofread this
document", "fix the typos" or "proofread it in a copy". Windows' own spell checker (`winspell.Proofer`, Check and Suggest,
read on Microsoft Learn that day) finds the words it does not know and a word written twice, plain code a lone "i" and a
space before a comma; names, addresses, numbers and code are left alone, and British spellings too (on the owner's
computer Windows answers British English with the American dictionary, so plain code leaves a word whose suggestion is only
its American form). The model proposes changes of grammar one paragraph at a time, each held against the paragraph by plain
code, and chooses among Windows' words for a misspelt one. Each suggestion is asked one at a time with the sentence before
and after (Yes, Skip this one, Stop here, or one of Windows' words); each accepted one is made with Phase 7b's Replace in a
working copy, and at the end the changes are checked together and the original written once with one backup, so that "undo
that" puts all of it back at once, or a new copy "<name> (proofread)" is made (`claw/chatproof.py`, `chatwork.py`,
`edit.commitWhole`). Tested with plain Python (tests written first; 0 failed), the wording sets by plain code (58 of 58;
held out 36 of 36 at its first run), and the real Qwen4 35B A3B with Windows' own spell checker and LibreOffice on six
documents outside NVDA: 6 of 6 at the first run, and again after
five corrections made from reading it (with tests first), the model's grammar 6 of 6 planted mistakes, every file opened by
LibreOffice and undone to the same bytes, nothing of the chat in the log. `run_all.py` 143 of 143. Each document as it was and as proofread is in
`C:\Users\joshk\VisionMate\tryout\phase8a7` for the owner to open. **Nothing of it ran inside NVDA**; still 1.26.0, not
released, no test build, nothing installed in the owner's NVDA. **Group 8a is done**; next is Group 8b, from idea 8: its
prompt is the first one in `next_prompt.md`. Committed and pushed.

## Older: Group 8a of the VisionClaw chat, idea 6 is built: tables put into a spreadsheet (2026-12-17)

The session "VisionClaw chat, Group 8a, the rest" (Claude Opus 5.5 at extra effort, no subagent) was asked for ideas 6 and 7
and built idea 6, whole, then stopped as the prompt allowed. Attach a picture, a PDF or a document and type "put the table
in this picture into a spreadsheet", "convert the scan to an Excel spreadsheet", "pull the second table out of this PDF into
Excel", "turn the table on page 2 into a spreadsheet" or "make a CSV of the table in this scan". One question first (the
kind, the new file, where it goes, how the cells are read and how long); a PDF's own text is read exactly with every word's
place (pypdf's layout code, only read), a picture or a scanned page by NVDA's OCR with its words' places, a document's own
tables as they are; plain code puts them back into rows and columns, checks every cell OCR read (a letter for a digit, a
cell that is no number, an empty cell, decimals, a Total row that does not add up; a Total row that adds up puts a letter
for a digit right), and the model that sees reads only the doubtful cells again, one small picture each, plain code
deciding what is written. A new Excel, Calc or CSV file "<name> (tables)" beside the original, each table on a sheet named
by its heading, a sheet "Cells to check"; read back, on the list of changes; "open it", "undo that"; the answer says how
sure and names each cell to check (`claw/chattables.py`, `claw/documents/tables.py`, `chatwork.py`). Idea 4's rebuild was
corrected with it (a cell's words that run onto a second line stay in their cell; the text's size from the size most words
share, cells counted; a PDF's own text has exact sizes). Tested with plain Python (tests written first; 0 failed), the
wording sets by plain code (60 of 60; held out 32 of 34 at its first run, now spent), and the real Qwen4 35B A3B outside
NVDA with Windows' own OCR and LibreOffice on four files (2 of 4 at the first run, 4 of 4 and all 92 cells as drawn at the
third, after corrections with tests first; the two cells spoiled on purpose read right by the model), every spreadsheet
opened by LibreOffice; idea 4's live script 3 of 3 after the rebuild's changes; `run_all.py` 142 of 142. The files and the
spreadsheets made of them are in `C:\Users\joshk\VisionMate\tryout\phase8a6` for the owner to open. **Nothing of it ran
inside NVDA**; still 1.26.0, not released, no test build, nothing installed in the owner's NVDA. Idea 7 was built next (above). Committed and pushed.

## Older: Group 8a of the VisionClaw chat, idea 5 is built: a form filled in (2026-12-17)

The session "VisionClaw chat, Group 8a, the rest" (Claude Opus 5.5 at extra effort, no subagent) was asked for ideas 5 to 7
and built idea 5, whole, then stopped as the prompt allowed. Attach a PDF form or a Word form and type "fill in this form",
"fill in this form, my email is ann@example.com, tick the newsletter box, title Dr", "fill out the application with what
you remember about me" or "complete the form and put today's date". Plain code reads the form's fields (a PDF's own fields;
a Word form's content controls, old form fields, blanks and empty cells next to a label) and fills them from the message,
then from what the user asked VisionClaw to remember (never for someone else's form), and today's date from the clock
where asked; the model only chooses the field for words that name none, said to be its choice. What is missing is asked for
(all at once, or one at a time, typed or chosen; Escape stops). One question before the copy, every time, with every value
and where it came from; a copy "<name> (filled in)" beside the original, never over a file, checked against the original
(only those fields changed), read back, on the list of changes; "open it", "undo that". Never a signature, a card number, a
password or a security code; a signed PDF, a locked PDF, an XFA form, a Word form with macros or ActiveX controls refused in
words (`claw/chatform.py`, `claw/documents/forms.py`, `chatwork.py`). Tested with plain Python (tests written first; 0
failed), the wording sets by plain code (74 of 74; held out 45 of 48 and 27 of 30 at their first runs, both now spent), and
the real Qwen4 35B A3B outside NVDA on six forms, three of them made by LibreOffice on the owner's computer (5 of 6 at the
first run, the miss "fill in the leave request" corrected with tests first; 6 of 6 at the third), every copy opened by
LibreOffice; `run_all.py` 141 of 141. The forms and their copies are in `C:\Users\joshk\VisionMate\tryout\phase8a5` for the
owner to open. **Nothing of it ran inside NVDA**; still 1.26.0, not released, no test build, nothing installed in the
owner's NVDA. **Ideas 6 and 7 are not built**: their prompt is the first one in `next_prompt.md`. Committed and pushed.

## Older: Group 8a of the VisionClaw chat, idea 4 is built: a scan made into an accessible document (2026-12-17)

The session "VisionClaw chat, Group 8a, the rest" (Claude Opus 5.5 at extra effort, no subagent) was asked for ideas 4 to 7
and built idea 4, whole, then stopped as the prompt allowed. Attach a scanned PDF or a picture of a page and type "make this
scanned PDF accessible", "turn this scan into a Word document", "convert this picture of a letter into a Markdown file" or
"make pages 2 to 4 of this scan into a Word document"; after an accessibility check of a PDF, "fix them" does it too. One
question first (the kind, the new file's name, where it goes, how many pages and about how long); then NVDA's OCR reads each
page with every word's place, the model that sees reads what OCR could not (a drawing, a logo), and plain code puts the
words back into headings with levels, paragraphs (also across pages), lists (bullets OCR missed are measured in the
picture), tables with a header row and two columns in order, leaving out page numbers and lines repeated on every page; a
new Word, Writer or Markdown file is written with Phase 7a's writer beside the original (or in Documents), never over a
file, read back, put on the list of changes ("undo that"), and "open it" opens it; the original is never changed; Escape
stops it and nothing is made (`claw/chatscan.py`, `claw/documents/scan.py`, `chatwork.py`). Tested with plain Python (tests
written first; 0 failed), the wording sets by plain code (53 of 53; held out 33 of 34 at its first run, the one miss going
to saving, which also says no RTF is made; the set is run, so write a new held-out set before changing `chatscan.wish`), and
the real Qwen4 35B A3B outside NVDA with Windows' own OCR on three scans the script draws (2 of 3 at the first run; the two
faults it showed, bullets OCR read none of and a heading a level too low, were corrected with tests first; then 3 of 3,
twice), every Word and Writer file opened by LibreOffice on the owner's computer; `run_all.py` 139 of 139. The scans and the documents made of them
are in `C:\Users\joshk\VisionMate\tryout\phase8a4` for the owner to open. **Nothing of it ran inside NVDA**; still
1.26.0, not released, no test build, nothing installed in the owner's NVDA. **Ideas 5 to 7 are not built**: their prompt is
the first one in `next_prompt.md`. Committed and pushed.

## Older: Group 8a of the VisionClaw chat, idea 3 is built: a document's accessibility checked and fixed (2026-12-16)

The session "VisionClaw chat, Group 8a, the rest" (Claude Opus 5.5 at extra effort) was asked for ideas 3 to 7 and built
idea 3, whole, then stopped as the prompt allowed. Attach a document and type "is this document accessible?", "check if the
pictures have alt text" or "do all the slides have titles?": plain code finds, with no model and changing nothing, lines
that look like headings, heading levels skipped, pictures without alternative text, tables without a header row, slides
without a title or with the same title, a PowerPoint slide read out of order, and a PDF's pages that are only pictures, no
tags, no language and no title, each with its place and, where VisionClaw cannot fix it, what to do in Word, PowerPoint or
LibreOffice, in their own words. Then "fix them", "make an accessible copy" or "add the missing alt text": one question
for the copy ("Report (accessible).docx", beside the original, or in Documents), then each fix asked (Yes, Skip this one,
Stop here), made with 7b's operations on the copy; the model that sees proposes a picture's alternative text, said to be
"probably" that; the original and a PDF are never changed; "undo that" moves the copy to the Recycle Bin
(`claw/chataccess.py`, `chatwork.py`). A fault of 7b's reading was corrected on the way ("add alt text to the pictures that
don't have any"). Tested with plain Python (tests written first; 0 failed), the wording sets by plain code (50 of 50; held
out 32 of 33 at its first run, now spent), the real Qwen4 35B A3B outside NVDA (5 of 5 documents at the third run, after
three faults the first run showed were corrected and the script's judge twice), and every fixed copy opened by LibreOffice
on the owner's computer; `run_all.py` 138 of 139 (the touch timing check of `test_nvda_stub.py` failed beside the loaded
model and passed alone). The documents and their fixed copies are in `C:\Users\joshk\VisionMate\tryout\phase8a3` for the
owner to open. **Nothing of it ran inside NVDA**; still 1.26.0, not released, no test build, nothing installed in the
owner's NVDA. **Ideas 4 to 7 are not built**: their prompt is the first one in `next_prompt.md`. **Idea 5's PDF form is
allowed**: asked at the end of this session "May idea 5 write a filled-in PDF form as a new copy, with the bundled pypdf?",
the owner answered "Yes, PDF forms too" (O6 of `docs/PLAN-chatbot.md`, 2.3): a PDF's own form fields filled in, in a new copy,
with the vendored pypdf, nothing else of a PDF written. Committed and pushed.

## Older: Group 8a of the VisionClaw chat, ideas 1 and 2 are built: a whole folder at once, two documents compared (2026-12-16)

The session "VisionClaw chat, Phase 8a" (Claude Opus 5.5 at extra effort) was asked for all seven ideas of Group 8a and
built the first two, whole, then stopped as the prompt allowed. **A whole folder at once** ("summarize everything in this
folder", "summarize all the files in my Contracts folder", "summarize each of the attached files", "which of these
mentions the lease?", "in my Contracts folder, what is the notice period?"): the folder open in File Explorer when the chat
was opened, a folder found by its name in the user's own folders, one written out, the attached files or the folder read
last; the file list by plain code (at most 40, pictures and other kinds said, lock and hidden files passed over); how many
and about how long said first, a long job asked about; one file at a time with NVDA+Alt+P and Escape; a workbook counted by
plain code, every other summary held against its own file; mentions with no model; a question answered from all the files,
each answer citing its file; a report saved with 7a (`claw/chatfolder.py`, `chatwork.py`, `explorer.folderOf`). **Two
documents compared** ("what changed between these?", "compare report v1.docx with report v2.docx", "how is the revised
draft different from the original?"): which two and which is compared from read by plain code, a named file found in the
user's own folders; the differences by `difflib` with their places (the paragraphs numbered as 7b edits them, a sheet's
cells by address); the model given only the differences and summing them up after "In short", each sentence held against
them; two documents with the same words said with no model (`claw/chatcompare.py`). Tested with plain Python (tests written
first), the wording sets by plain code (held out: 35 of 35 and 22 of 22 at their first runs, no rule made from either), the
real Qwen4 35B A3B outside NVDA (the folder 6 of 6 at the first run; the comparison 5 of 5 at the third run, after the
script's own judge and three small things the first run showed were corrected), and the reports saved as Word, Writer and
Markdown files and opened by LibreOffice on the owner's computer (0 failed; the six are in
`C:\Users\joshk\VisionMate\tryout\phase8a`). **Nothing of it ran inside NVDA**; the folder of File Explorer was never
read for real; no new version (still 1.26.0, not released), no test build, nothing installed in the owner's NVDA. **Ideas 3
to 7 are not built**: their prompt is the first one in `next_prompt.md`. Committed and pushed.

## Older: Phase 7b of the VisionClaw chat is built: editing a document that is there (2026-12-16)

The session "VisionClaw chat, Phase 7b" (Claude Opus 5.5 at extra effort) asked the owner O4 first, and he answered "14 days,
200 MB (Recommended)"; then it built Phase 7b of `docs/PLAN-chatbot.md` and nothing past it: the chat edits a document that
is there, attached or named in the message ("in report.docx, replace 'last year' with '2025'", "make paragraph 2 shorter",
"delete the last paragraph", "make the line 'Introduction' a heading", "set cell B5 to 42", "change the title of slide 2 to
'Our plan'", "add alt text 'Company logo' to the first picture"), in `.docx .xlsx .pptx .odt .ods .odp .txt .md .csv`,
never a PDF, an old format or a file with macros. Plain code reads the operation, the place and the file from the user's own
message (`claw/chatedit.py`), asks which where two places fit, and asks before every change, every time, with "Before: ...
After: ..."; a model writes only the new text of a rewrite, and plain code holds it against the paragraph (words to the user
instead of a paragraph, or a number the paragraph did not have, are asked once more, then refused or named in the question).
The rest of the file stays byte for byte (`claw/documents/edit.py` and its engines, `xmlspans.py` with expat's byte
positions, `rezip.py` copying every other zip entry as packed); a file open in a program, read-only, changed since it was
read or outside the user's own folders is refused; a backup first (14 days, 200 MB, in `documents` of VisionClaw's data),
the file written whole, read back and checked; a changed formula worked out again on opening; "undo that" gives back the
very same bytes, only while the file is as VisionClaw left it; the tool `edit_document` declares `precheck=WORDS` and
`readback=FILE`; nothing of it reaches VisionClaw's log. Tested with plain Python (tests written first), stand-in own
folders, two held-out sets of wordings by plain code (24 of 36 and 33 of 38 at their first runs, both spent), every
operation on files LibreOffice 26.8.3 wrote on the owner's computer (548 checks, 0 failed in the last run, after three
faults it showed were corrected), and the real Qwen4 35B A3B outside NVDA, the only model on the owner's computer: 11 of 11
at the last run, after it showed that a paragraph holding an instruction was answered with a refusal and that the engine's
setting against repeating changed "1,250" into "1,25" (both now held by plain code; the rewrite asked with that setting off).
**Nothing of it ran inside NVDA**, no Word, Excel or PowerPoint is on the owner's computer, no new version (still 1.26.0,
not released), no test build, nothing installed in the owner's NVDA. The owner's part of the plan's "Done when": open the
"after" files in `C:\Users\joshk\VisionMate\tryout\phase7b` with LibreOffice (and Word, Excel and PowerPoint where he
has them), each beside its "before" file, and say whether only the asked changes are there and the file opens cleanly; and
try it on copies of his own files. Committed and pushed. The next phase is 8a (Group 8a of the plan's ideas: working with
files); its prompt is the first one in `next_prompt.md`.

## Older: Phase 7a of the VisionClaw chat is built: making new files (2026-12-16)

The session "VisionClaw chat, Phase 7a" (Claude Opus 5.5 at extra effort) built Phase 7a of `docs/PLAN-chatbot.md` and
nothing past it: the chat's last answer is saved as a new file where the user's own message asks for it ("save that as a
Word document in Documents", "save the table as an Excel workbook", "make that into a PowerPoint presentation"); plain
code reads the kind, the name and the folder (`claw/chatsave.py`), asks with `confirm`, writes only in the user's own
folders, never over a file that is there (a number is added), reads the file back with the Phase 2a reader before it is
said to be saved, and offers "open it"; "undo that" moves it to the Recycle Bin after a question, only while it is as
saved. Ten kinds, `.txt .md .csv .html .docx .odt .xlsx .ods .pptx .odp`, made with Python's own modules by
`claw/documents/write.py`, with real headings, lists and table header rows (Excel's header row named for NVDA as its
`ColumnTitle_` names). No model is asked for a save, and nothing of it reaches VisionClaw's log. Tested with plain Python
(tests written first), stand-in own folders, LibreOffice 26.8.3 on the owner's computer (every kind opened, written out in
its partner format and as PDF, and read back the same, 10 of 10), two held-out sets of wordings by plain code (the first
spent), and the real Qwen4 35B A3B outside NVDA: eleven of its answers saved as asked and read back the same, each also in
all ten kinds (110 of 110 the same), no model asked for any save, nothing of the chat in the log. The real model's run found three faults, each corrected with a
test that failed first: a CSV cell with a semicolon read back as two cells, a table named by a heading under it, and names
beginning "Give me". **Nothing of it ran inside NVDA**, no Word, Excel or PowerPoint is on the owner's computer, no new
version (still 1.26.0, not released), no test build, nothing installed in the owner's NVDA. The owner's part of the plan's
"Done when": open the ten files in `C:\Users\joshk\VisionMate\tryout\phase7a` with LibreOffice (and Word, Excel and
PowerPoint where he has them) and say whether NVDA reads the headings, lists and tables as the answer had them. Committed
and pushed. The next phase is 7b (editing existing documents), which asks the owner O4 first; its prompt is the first one
in `next_prompt.md`.

## Older: Phase 6 of the VisionClaw chat is built: doing things from the chat (2026-12-16)

The session "VisionClaw chat, Phase 6" (Claude Opus 5.5 at extra effort) built Phase 6 of `docs/PLAN-chatbot.md` and
nothing past it: plain code decides which way a message goes (`claw/chatdo.py`: a table or a sum, a picture, the
attached files, something to do or a question about the computer, the internet, talk); a statement about the computer
goes to one small form for the chat's model, and where it is not sure the user is asked "Should I do it, or tell you
how?"; something to do is handed to the existing orchestrator as a request (the plugin's `runChatRequest`), with every
question, check, read-back and undo of the Ask window, its steps and answer in the conversation; a question never changes
anything (`task.onlyLooks`, refused in `tools.Registry.call`); a request that works the window in front is done in the
window that was in front when the chat opened, with "Switching to ..." and "Back in the VisionClaw chat."; nothing of a
chat's request is logged, learned or kept with its words; seven skills of the chat's own (`uses: chat`). Tested with plain
Python, stand-in tools, the real orchestrator with a scripted model (`tests/test_chatdo.py`), three routing sets by plain
code (the two held-out ones are spent) and the real Qwen4 35B A3B against stand-in tools outside NVDA: the small form 20
of 20 and 8 of 8 whole turns, after corrections made from what it showed. **Nothing of it ran inside NVDA**, no real
window was switched to, no real setting changed, no PowerShell script run; no new version (still 1.26.0, not released),
no test build, nothing installed in the owner's NVDA. Committed and pushed. The next phase is 7a (making new files); its
prompt is the first one in `next_prompt.md`. Before it, the owner may want to try the chat inside NVDA from a test build,
which a session makes only at his word.

## Older: Phase 5 of the VisionClaw chat is built: searching the internet (2026-12-16)

The session "VisionClaw chat, Phase 5" (Claude Opus 5.5 at extra effort) wrote the eleventh exception under "Local only"
into `CLAUDE.md` first, then built Phase 5 of `docs/PLAN-chatbot.md` and nothing past it: plain code decides when the
chat searches (the user says so, the question needs what changes, or it is about the world and the model says it would
look it up), with the setting "Search the internet in the chat"; the words sent are the user's own, never a file's text,
a memory, a path or anything that looks personal; the search runs in the user's own browser through NVDA, a robot check,
a sign-in or a consent page is left to the user, up to three result pages are read through NVDA, the chat window comes
back to the front; the answer begins "From the web", names each site, says what was searched for, and "open source 2"
opens a page again (`claw/websearch.py`, `chatweb.py`; `docs/STATUS.md`, "VisionClaw chat, Phase 5"). **O3 was asked and
answered "None: browser only"**: no search service is offered for a key, and the key route is not built. Tested with plain
Python, a stand-in browser, a scripted model, the two search sets (written first; the held-out one, 40 of 40 at its first
run, is spent) and the real Qwen4 35B A3B against made-up pages outside NVDA: 21 of 21 decisions and search words, 7 of 7
answers, after three corrections made from what it showed (the file's name told to the model that proposes the words, a
sentence that the file's text is not sent, and "It" after a colon and Markdown's marks no longer taken for a made-up
name, in `llm.factsNotFound`, which every answer's check uses). The model answered every question about the world from
what it knows. **No real search was made, nothing of it ran inside NVDA**, no new version (still 1.26.0, not released), no
test build, nothing installed in the owner's NVDA. Committed and pushed. The next phase is 6 (doing things from the chat);
its prompt is the first one in `next_prompt.md`. Before it, the owner may want to try the chat, and a search, inside NVDA
from a test build, which a session makes only at his word.

## Older: Phase 4 of the VisionClaw chat is built: spreadsheets and calculations (2026-12-16)

The session "VisionClaw chat, Phase 4" (Claude Opus 5.5 at extra effort) built Phase 4 of `docs/PLAN-chatbot.md` and
nothing past it, on Phases 2a to 3: a table model from Excel and Calc sheets, CSV files and the tables inside documents
(header rows, the kinds of column, money, percentages, dates, the file's own totals; `claw/documents/data.py`); count,
sum, average, median, smallest, largest, conditions, groups, sorting, top N, differences and percent changes, ratios and
lookups, all worked out by Python; what a message asks read by plain code (`claw/chatdata.py`), and only a missing field
left to the model in one small form whose choices are the table's own column names, checked by plain code; every answer
says which cells it used; a cell's formula said as written with the headings of the cells it uses, then explained by the
model and held against those cells; a formula with no value kept said so; and sums in ordinary talk worked out by a
small safe evaluator (`claw/arithmetic.py`), a word problem written as a sum by the model and worked out by VisionClaw
(`docs/STATUS.md`, "VisionClaw chat, Phase 4"). Tested with plain Python, a scripted model, the two table sets (written
first; the held-out one, 28 of 38 at its first run, is spent) and the real Qwen4 35B A3B outside NVDA. With the real model, the development set 73 of 73 and the held-out set 37 of 38 (its one miss is talk, not a table); every number in a table answer, and in a workbook summary, is Python's. No new
version in the manifest (still 1.26.0, not released), no test build, nothing installed in the owner's NVDA, **nothing of
it run inside NVDA**. Committed and pushed. The next phase is 5 (searching the internet), which asks the owner O3 before
its service part; its prompt is the first one in `next_prompt.md`. Before it, the owner may want to try the chat inside
NVDA from a test build, which a session makes only at his word.

## Older: Phase 3 of the VisionClaw chat is built: pictures, scanned pages, charts and equations (2026-12-16)

The session "VisionClaw chat, Phase 3" (Claude Opus 5.5 at extra effort) asked the owner O2 first ("Yes, no question":
VisionClaw's fixed reading program turns PDF pages into pictures without asking each time), then built Phase 3 of
`docs/PLAN-chatbot.md` and nothing past it, on Phases 2a and 2b: picture files and pictures copied to the clipboard are
attached to the chat and asked about one picture at a time, with the words in them read by NVDA's OCR; scanned pages are
read when needed (Windows' own PDF renderer where the page is not one stored picture, NVDA's OCR, and the model that sees
only for what OCR could not read); the pictures inside files are listed with their alternative text and described one at
a time; charts made by an office program are read from their own data, with the highest, the lowest and the trend worked
out by plain code; charts that are only pictures are asked about in parts where the question is about the whole chart;
equations are spoken through NVDA's math speech (MathCAT) where NVDA has it, else in one line, and "read the equation as
a page" opens a page that keeps the MathML; every reading from a picture says it is one, and by what
(`claw/chatpics.py`, `claw/documents/media.py`, `render.py`, `charts.py`, `mathml.py`; `docs/STATUS.md`, "VisionClaw
chat, Phase 3"). Tested with plain Python, the real wxPython, a scripted model, the two picture sets (written first; the
held-out one is spent), and the real Qwen4 35B A3B with Windows' own OCR, Windows' own PDF renderer and NVDA's own
MathCAT and nh3 outside NVDA. It also corrected two faults of the chat that Phase 2b had too: an answer still being
written was sent back to the model as an earlier answer of its own (`chat.Conversation.groups`), and a copied note with
brackets of its own got through (`chatdocs.NoteGuard`). No new version in the manifest (still 1.26.0, not released; its
changelog point no longer says the chat reads no files or pictures), no test build, nothing installed in the owner's
NVDA, **nothing of it run inside NVDA**: whether NVDA's browse mode speaks the equation page's MathML through MathCAT, and
NVDA's own OCR on a real page, are the first things to try there. Committed and pushed. The next phase is 4
(spreadsheets and calculations), which has no question of the plan to ask first; its prompt is the first one in
`next_prompt.md`. Before it, the owner may want to try the chat inside NVDA from a test build, which a session makes only
at his word.

## Older: Phase 2b of the VisionClaw chat is built: documents in the chat (2026-12-16)

The session "VisionClaw chat, Phase 2b" (Claude Opus 5.5 at extra effort) built Phase 2b of `docs/PLAN-chatbot.md` and
nothing past it, on the readers of Phase 2a: files are attached to the chat with Control+O or the button "Attach files",
Control+V of files copied in File Explorer, "attach" and a file's name, or NVDA+Alt+Q on a document in File Explorer or
on the desktop; one sentence says what was attached; a part is read aloud word for word, lists, counts and "where does it
mention" are answered by plain code; a question goes to the model with the passages that fit it, its answer names the
place it came from and is held against the file; summaries are made part by part, say how far they are and can be
stopped; old formats go through LibreOffice by `psrun.native`; a password is asked once and kept nowhere; instructions
inside a file do nothing (`claw/chatdocs.py`, `chatfiles.py`; `docs/STATUS.md`, "VisionClaw chat, Phase 2b"). Tested with
plain Python, the real wxPython, a scripted model, the two document sets (written first; the held-out one is spent) and
the real Qwen4 35B A3B outside NVDA, the only model on the owner's computer. No new version in the manifest (still
1.26.0, not released), no test build, nothing installed in the owner's NVDA, **nothing of it run inside NVDA**.
Committed and pushed. The next phase is 3 (pictures, scanned pages, charts, equations), which asks the owner O2 first;
its prompt is the first one in `next_prompt.md`. Before it, the owner may want to try the chat inside NVDA from a test
build, which a session makes only at his word.

## Older: Phase 2a of the VisionClaw chat is built: reading documents (2026-12-16)

The session "VisionClaw chat, Phase 2a" (Claude Opus 5.5 at extra effort) built Phase 2a of `docs/PLAN-chatbot.md` and
nothing past it: `claw/documents` reads text, Markdown, CSV, code, Word, PowerPoint, Excel, LibreOffice's three kinds,
web pages and PDF from their own contents into Markdown and passages with places (page, slide, sheet and cells,
headings, lines), and the old formats and RTF through LibreOffice in a folder of VisionClaw's own; the library reads the
new kinds through it. **pypdf 7.4.0 is vendored** in `claw/vendor/pypdf`, with the owner's yes of that day for that file
(name, size, SHA-256 and the three changes are in `CLAUDE.md`, in the chat rule). `tests/test_nvda_stdlib.py` now checks
modules inside a package too (NVDA has no `xml.dom`). Tested with plain Python 3.15 and 3.11 32-bit on files the test
builds (`tests/test_documents.py`) and with the LibreOffice round trip on the owner's computer (33 of 33,
`tests/live_documents.py`); `docs/STATUS.md`, "VisionClaw chat, Phase 2a". **The chat cannot attach a file yet: that is
Phase 2b.** No new version in the manifest (still 1.26.0, not released), no test build, nothing installed in the owner's
NVDA, **nothing of it run inside NVDA**. Committed and pushed. The next phase is 2b; its prompt is the first one in
`next_prompt.md`.

## Older: Phase 1 of the VisionClaw chat is built (2026-12-16)

The session "VisionClaw chat, Phase 1" (Claude Opus 5.5 at extra effort) built Phase 1 of `docs/PLAN-chatbot.md` and
nothing past it: the box "Tokens per second of the last answer" in the description window, the window of saved object
names and the chat (`speedui.py`), the request "how fast was the last answer", and the VisionClaw chat, NVDA+Alt+Q
(`chatui.py`, `chattools.py`, `claw/chat.py`, `chatstore.py`, `mdpage.py`). The version in the manifest is 1.26.0; **it
is not released, no test build was made, and nothing was installed in the owner's NVDA**. Tested with plain Python, the
real wxPython, a scripted model, and ten turns with the real Qwen4 35B A3B outside NVDA, the only model on his
computer that day (`docs/STATUS.md`, "VisionClaw chat, Phase 1"). Committed and pushed. **Nothing of it has run inside
NVDA.** The next phase is 2a, reading documents; its prompt is the first one in `next_prompt.md`. Before that, the
owner may want to try the chat inside NVDA from a test build, which a session makes only at his word.

## Older: the VisionClaw chat is planned (2026-12-15, at night)

The owner asked for a general chatbot in VisionClaw, like Claude Cowork, and for a plan first; he then begins a new
session to build it. **The plan is `docs/PLAN-chatbot.md`; nothing of it is built.** Its section 2 holds his decisions,
section 6 the phases (the next one is Phase 1), section 7 the proposed ideas. `CLAUDE.md` has a short rule and item 3.79.
The prompt for the next session is the first one in `next_prompt.md`. The plan, `CLAUDE.md`, this file and
`next_prompt.md` were committed and pushed at his word. No code was changed. His two later rules are in them too:
nothing of a chat is written to VisionClaw's log, and **every session on the chat uses Claude Opus 5.5 at extra effort**.
Added 2026-12-16: when every phase is done, release the new source and add-on on GitHub, then tell him in the chat that
the whole project is complete (the plan, Phase 9).

## In one paragraph

VisionClaw (NVDA add-on, owner Josh Kennedy, GitHub `joshknnd1982/visionclaw`) is at **version 1.23.9** (released
2026-12-12 in the evening at the owner's word "push and commit and release to my github", tag `v1.23.9`, commit
`6b812e3`, GitHub "Latest"; **installed in the owner's NVDA since 2026-12-12 at 14:13, at his word**, and no request has been run on it there yet; it holds everything of
1.23.8, Gemma 4 12B and 31B with their abliterated twins, the setting "Gemma 4's own thinking", and what each model
takes in). Before it came **version 1.23.8** (released the same afternoon at his word "Yes, release 1.23.8", tag
`v1.23.8`, commit `04ee76e`; installed in his NVDA from 13:16 until 1.23.9 took its place; it holds everything of 1.23.7
and the last six checks before a step). Before it came **version 1.23.7**
(released the same day at midday at his word "commit, push and release a new addon, both locally and to my github",
tag `v1.23.7`; never installed in his NVDA; it holds everything of 1.23.6, the one general
loop of `docs/PLAN-universal.md` and the three checks of 2026-12-12). Before it came **version 1.23.6** (released 2026-12-09
at about 21:10 at the owner's word "make it a full release 1.23.6", tag `v1.23.6`, commit `d0de6c4`, GitHub "Latest"; see
the newest "Checked on" section). **1.23.6 was installed in the owner's NVDA from 2026-12-09 at 21:09 until 1.23.8 took its place**, the release's own
file, in place of the test build `test-2026-12-09a`, whose code was the same. 1.23.6 holds everything of 1.23.5, the batches of 4096 for a shared
model, Qwen4's memory counted as it is used, everyday edit words given their key, and five more checks before the step.
1.23.5 holds everything of 1.23.4, the checks before the step of `run_command` and `open_thing`, Qwen4 35B
A3B built in, and the engine's start options measured and chosen by the computer (`docs/STATUS.md`, last section; the rule
in `CLAUDE.md` under the engine rule, "How the engine is started is plain code's"). 1.23.4 (tag `v1.23.4`, commit
`6a1c9fa`) adds downloads over four connections at once and a logged update check (`docs/STATUS.md`, last
section). Before it, 1.23.3 was released the same day (tag `v1.23.3`, commit `1567119`, GitHub "Latest"): everything since 1.23.2 (the test builds
of 2026-12-04 to 2026-12-06) and the engine llama.cpp b13030 (it carried 11435). VisionClaw's own update check, run on
GitHub's real list, offers it to a user of 1.23.2 with its "What is new". `docs/STATUS.md`, section "Release 1.23.3", says
how it was made and tested. 1.23.4 took its place the same day. The big plan in `docs/skillschain.md` has Phases 0 to 9 done and built; the
last one, **Phase 10 ("inside NVDA with the owner, then the release"), is half done**: the release part was made early,
at the owner's word, as 1.23.0 to 1.23.2, while the walk-through inside NVDA is still going and has open and failed
items. **Since 2026-12-12 there are two lines of work.** The newer one, at the owner's word that day, is **one general way of
doing things** (`docs/PLAN-universal.md`, `CLAUDE.md` item 3.77): its first phase, U1, is built, measured outside NVDA
and released in 1.23.7; U2 to U6 are open. The older one is the Phase 10 walk-through: **the owner said on 2026-12-12
that he does it later himself, in a session of its own with Claude Opus 5.5 at extra-high effort**; no other session
carries it on unless he says so. Phase 10 is called 7.10 in `CLAUDE.md`, and the
older item **3.5 ("Test inside NVDA")** is the same job for the older features. Neither is ticked, and the project
must never be called complete while they are open.

## The two numbering systems

- `CLAUDE.md`, "Phases and sessions": Phases 1 to 7 as a checklist (items such as 3.5, 3.74, 4.2, 5.2, 7.10).
- `docs/skillschain.md` section 5: the plan's own Phases 0 to 10. Its Phase N is `CLAUDE.md` item 7.N.
  Both say the same thing about where we are: Phase 10 / 7.10 is the only plan phase not ticked.

Open in `CLAUDE.md` besides 7.10 and 3.5: 3.74 (learn a window; built, not ticked), 4.2, 5.2, 5.3, 6.1 (CUDA),
6.3 (SmallClaw bridge), 6.4 (translations, store submission).

## Checked on 2026-12-12 in the evening (the newest facts; where a line further down disagrees, this section wins)

- **The owner asked for every size of Gemma 4, Gemma 4's own thinking in a combo box, and that VisionClaw says whether
  each model is multimodal** ("this is useful for future visionclaw features"). The three rules are in `CLAUDE.md`
  after the rule "Gemma 4 by Google is offered too"; item 3.78 is ticked. `docs/STATUS.md`, last section, says what was
  built and tested.
- **Hugging Face, read that day**: Google publishes five sizes of Gemma 4 (E2B, E4B, 12B, 26B A4B, 31B); VisionClaw now
  offers all five, instruction-tuned only, in Q4_K_M and Q6_K, each with huihui-ai's abliterated twin from mradermacher:
  108 models in the catalog, 40 of them Gemma. No other size is Google's. None is suggested; none was downloaded or run.
- **The setting "Gemma 4's own thinking"** (VisionClaw's settings, after "How much the models think before acting"):
  follow (the default, as before), off, short, long. **Nothing of it has met a real Gemma answer**: whether the engine
  hands Gemma's thoughts over apart, and how much slower each mode is, is not measured.
- **What each model takes in** is said in the models window ("multimodal: pictures, sound and video", "text only") and
  to "which models do you use" or "is my model multimodal", checked in the head of the model's own projector file where
  it is on the disk. Read on Hugging Face for every built-in projector: Qwen pictures only; Gemma 4 E2B, E4B and 12B
  pictures and sound; 26B A4B and 31B pictures only. Sound and video are not given to the models yet.
- **1.23.9 is released** (tag `v1.23.9`, commit `6b812e3`, GitHub "Latest", SHA-256 `93e423f8...e890b63`, 37,217,426 bytes, 588
  files; the file also in `dist`), with llama.cpp b13030 as before (the owner's "Keep 13030"). **It is installed in the owner's NVDA since 2026-12-12 at 14:13, at his word**: the built file was handed to NVDA's own installer, whose questions he answered himself; VisionClaw's log says "VisionClaw 1.23.9 started" at 14:13:29 with llama.cpp build 13030 and the setting `gemmaThinking` read as follow; the data folder came over; neither log has an error from VisionClaw.
  **No request has been run on 1.23.9 inside NVDA.**
- **Found while reading the release back, and corrected after it at the owner's word ("Yes, fix it")**: the update
  window's "What is new" took every underscore out of a release's notes (`claw/updates.py`, `_newLines`), so 1.23.9 is
  offered as "Q4KM and Q6K". Now only Markdown's own marks are taken out; committed and pushed, **in no build yet**: it
  reaches users with the next release, and the offer of 1.23.9 to a user of 1.23.8 still says "Q4KM". The next release's
  changelog gets the point: "When a newer version is offered, what is new keeps names such as Q4_K_M whole".
- **Gemma 4 measured, at the owner's word, the same evening** (`docs/STATUS.md`, "Gemma 4 measured"): E2B, 12B and
  26B A4B downloaded into VisionClaw's models folder with his yes (29.5 GB), and measured against Qwen4 outside NVDA.
  **A fault found and corrected (831c26d, in no build yet): in 1.23.9 every form a Gemma model is asked fails**, so a
  Gemma model can plan nothing; with the correction the 12B and 26B A4B are as right as Qwen4 on pictures, coding and
  working a task out, Qwen4 writes code 5 to 10 times faster, and thinking makes Gemma 5 to 10 times slower and no more
  right on short questions. On every routing and answer set (18:03 to 22:23): E2B 1,343, the 12B 1,373, the 26B A4B
  1,377 and Qwen4 1,378 of 1,461, the Gemma models asking the user about half as often. The three Gemma models stay in
  his models folder (29.5 GB); none is suggested, which needs his yes. **The fix of 831c26d is in test build
  `test-2026-12-12b`** (built from d159a23, at his word "Yes, a test build"), **installed in his NVDA at 22:34** and
  published as a pre-release; no release has it yet. No Gemma model has been asked anything inside NVDA yet.
- **There are now three kinds of next session** (`next_prompt.md`): (A) the general way, continued; (B) the walk-through,
  which the owner does himself, now with the models window and the Gemma setting as its item 4; (C) Gemma 4 measured,
  which needs his yes before any download.

## Checked on 2026-12-12 at midday (older than the section above; where they disagree, the section above wins)

- **The owner changed the direction on 2026-12-12**: VisionClaw must stop being built one feature at a time and "work
  universally ... get it right the first time around", like a cloud model that works a computer. His words, his two
  choices ("One yes per task", "Not where it can be undone") and the phases are in `docs/PLAN-universal.md`; the rule is
  in `CLAUDE.md` (point 8 at the top, and "One general loop").
- **U1 is built**: a part of a request that no ready-made job fits is worked out in the window in front, one small step
  at a time, each chosen after a look (`claw/universal.py`, `universaltools.py`, the tool `work_out`, the setting
  `workAsk`, which can turn it off). `docs/STATUS.md`, last section, says what was tested and measured: plain Python,
  stand-ins and a scripted model (119 test files pass), and two real models on twenty made-up programs outside NVDA.
  **It has never run inside NVDA or in a real program.**
- **1.23.7 is released** (tag `v1.23.7`, the file also in `dist` on the owner's computer), at his word, **and 1.23.8
  after it the same afternoon** (tag `v1.23.8`, commit `04ee76e`, GitHub "Latest", the file also in `dist`, SHA-256
  `6a9335cb...0a15f`, whole in `docs/STATUS.md`), at his word ("Yes, release 1.23.8"): 1.23.7 and the six checks before a step of the point below. **1.23.8 is installed in his NVDA since 2026-12-12 at 13:16**, at his word ("now download, build and install into my
  nvda"): the released file was downloaded from GitHub and was byte for byte the build, then handed to NVDA's own
  installer (`nvda_slave.exe addons_installAddonPackage`), whose questions he answered himself. Read afterwards: the
  installed manifest says 1.23.8; VisionClaw's log says "VisionClaw 1.23.8 started in NVDA 2026.3.2" at 13:16:44 with
  llama.cpp build 13030 and "the tool that works a task out is registered"; the data folder came over (5 model files,
  the memories); NVDA's log has no line about a plugin or an install task that failed, and VisionClaw's log has no
  error since the restart. **No request has been run on 1.23.8 inside NVDA yet**: the walk-through starts there.
- **The walk-through session ("Visionclaw resume") stopped at the owner's word** and handed over: item 1 ("copy this")
  passed on 1.23.6 and is ticked; item 2 (remove a helper by name) and the items after it were not run. **The owner does
  the walk-through later himself, in a new session with Claude Opus 5.5 at extra-high effort.** Its prompt is the second
  one under "The prompt to paste", and in `next_prompt.md`.
- **`NOT_YET` is empty since the afternoon of 2026-12-12.** Asked what should happen to the six tools left on it, the
  owner chose "Give each its check". `add_skill`, `name_control`, `ps_keep`, `create_helper`, `add_fix` and
  `create_addon` each declare their check before the step now, each with cases that fail on the old code (`CLAUDE.md`,
  the rule "Checked before the step, too"; `docs/STATUS.md`, last section). One fault was found on the way by reading
  the code: an add-on written under a name that exists wrote over the add-on of that name; a name a model chose now
  gets a number instead. 119 test files pass. **Released in 1.23.8.** Nothing of it has run inside NVDA.
- **What the measurements say to do first** (`docs/PLAN-universal.md`, "What the measurements showed"): of 80 tasks done
  in a made-up program, Qwen3.5 9B ended 72 right and Qwen4 35B A3B 68, and neither ever pressed a wrong thing. What is
  left is the model opening a wrong menu or page first. The next step is plain code that looks ahead into menus and
  tabs, so that the model chooses once from the whole map; then U2 and U3.

## Checked on 2026-12-12 in the morning (older than the section above; where they disagree, the section above wins)

- **Nothing was run on 1.23.6 from 2026-12-09 at 21:09 to 2026-12-12 at 07:47**: VisionClaw's log has only NVDA's starts
  and closes and one update check (none newer); NVDA's log's one error is NVDA's own add-on store
  (`VirusTotalScanResults.fromDict`). Every start logs the everyday pick "Qwen4 35B A3B: the smallest model here, as
  none fits the graphics card or the memory well": misleading (Qwen4 is the only model VisionClaw may pick, the 9B being
  abliterated, and it runs shared). **Fixed at the owner's "Yes, fix the wording"** (`modelpick._leastBad`; which model
  is picked did not change; `docs/STATUS.md`, last section). Committed and pushed; in no build yet.
- **`manage_skill` declares its check before the step** (commit `e5ac4b9`, pushed; `docs/STATUS.md`, last section):
  the skill and the action are held against the user's own words. **6 tools are left on `NOT_YET`**: `add_fix`,
  `add_skill`, `create_addon`, `create_helper`, `name_control`, `ps_keep`. `python tests/run_all.py`: 117 test files
  pass. In no build yet.
- **Walk-through item 1 passed at 08:25** (Notepad, a line selected, "copy this": "Press control+c in the program?" with
  nothing before it; the log shows plain code filled in the key); ticked in `docs/TESTPLAN.md`. Its answer said "nothing
  NVDA can see changed": at the owner's "Yes, check it", Control+C and Control+X are now read back from the clipboard
  (`readback.clipText`; `docs/STATUS.md`, last section); committed and pushed, in no build yet.
- **Item 2 handed to the owner**: in Notepad make a helper ("give this program a hotkey that clicks File"), then "remove
  one of your helpers" (the question must begin "Your request does not name"), then "remove the hotkey that clicks
  File" (only "Remove" and the key). **Not reported yet.** VisionClaw had made no add-on or helper on his computer.

## Checked on 2026-12-09 at night (older than the section above; where they disagree, the section above wins)

- **1.23.6 is released** (tag `v1.23.6` on `d0de6c4`, GitHub "Latest", both files: `VisionClaw-1.23.6.nvda-addon` and
  `VisionClaw.nvda-addon`, SHA-256 8548d001...688e3343). Built from a clean copy of `d0de6c4` with `addon/engine` and
  `addon/native` put in; read afterwards: version 1.23.6, engine b13030, no data folder, the five helpers. `updates.newest`,
  given GitHub's list, offers it to a 1.23.5 user with its "New in" text. `python tests/run_all.py`: 117 test files pass.
  **Installed in the owner's NVDA at 21:09**, at his "Install 1.23.6", through `nvda_slave.exe
  addons_installAddonPackage`; he answered NVDA's own questions. Read afterwards: the installed manifest says 1.23.6, the
  engine is b13030, both models came over, VisionClaw 1.23.6 started at 21:09:19 in NVDA 2026.3.2, and neither log has an
  error. **No request has been run on it yet.**
- **Where to begin**: the session of 2026-12-09 stopped here at the owner's word. The next session starts from the prompt
  at the end of this file: the four checks of what is new in 1.23.6 inside NVDA first ("copy this" in Notepad, removing
  a helper by name, Qwen4's first word on a long request, the models window), then the older open items below. Git:
  `main` equal to `origin/main`, nothing left uncommitted by this session; no engine or evaluation is running.
- **The engine stays llama.cpp b13030.** The release step `update_engine.py --fetch` brought b13132; at the owner's "Get
  13132, check it" Qwen4 was timed on it and on b13030 right after: b13132 read a long request about 10 percent slower
  (397 and 425 pieces a second against 463 and 462); asked again, he chose "Keep 13030", and `addon/engine` was put back
  (`docs/STATUS.md`, the last section). llama.cpp's GitHub now marks every new build as a pre-release; `engines.newest`
  takes them, so "update the engine" still finds them.
- **Corrected**: `advice.advise` says a model's measurement only for a model it suggests, so Qwen4's line in
  `advice.MEASURED` is said to no one (Qwen4 is never suggested). This session had told the owner otherwise; the changelog
  does not claim it, and the next prompt no longer asks for it. Saying the measurement of the model in use is his to decide.

## Checked on 2026-12-09 in the evening (older than the section above; where they disagree, the section above wins)

- **Test build `test-2026-12-09a`** is on GitHub as a pre-release (GitHub's Latest is still `v1.23.5`, so the update
  check offers it to no one): version 1.23.5, built at the owner's word ("build the addon, let me test it, commit push
  and release to my github") from a clean copy of `81b48b2`, file `VisionClaw-1.23.5-test-2026-12-09a.nvda-addon`,
  SHA-256 bcd09cfb...05c33bc6, the same as GitHub's digest. It holds everything of `-08b` and `d601e3e` (edit words get
  their key from the notes; `remove_helper` checks before the step) and the Qwen4 work below. **Installed in the owner's
  NVDA at 20:41**, at his "Install it for me", through `nvda_slave.exe addons_installAddonPackage`; he answered NVDA's own
  questions. Read afterwards: the installed files are the build's (`SPLIT_BATCH`, Qwen4 in `advice.MEASURED`, `-ub` in
  `engine.json`), the data folder came over with its models (Qwen3.5 9B abliterated, Qwen4 35B A3B), VisionClaw started at
  20:41:30 in NVDA 2026.3.2 with llama.cpp b13030, and neither log has an error. **No request has been run on it yet.**
  Seen in the log, older than this build (the same since 2026-12-08): with "VisionClaw picks" on, the pick says Qwen4 is
  "the smallest model here, as none fits the graphics card or the memory well", though the 9B on the disk is smaller (it
  is abliterated, so it is never picked); the sentence is misleading, not yet looked into.
  To build it again: `git archive 81b48b2`, copy `addon/engine` and `addon/native` in, `python build.py`, rename.
- A session apart from the walk-through checked Gemini's advice on Qwen4 35B A3B, which the owner pasted
  (`docs/PLAN-qwen4.md`). Not taken: its premise is wrong (every Qwen4 quant keeps the big table in its second file, and
  the engine already reads it from the disk). Built instead: that table is not counted as memory (`catalog` `onDemand`),
  so Qwen4's Q6_K is no longer "may not fit" on his computer; `models.json` written again. Then, at his "Yes, download
  it", Qwen4 35B A3B Q4_K_M was downloaded again (it is on his disk) and measured: a model shared between the card and
  the processor now reads in batches of 4096 (`backend.SPLIT_BATCH`; Qwen4's wait before the first word of a long
  request 13.4 s to 6.4 s); MTP is not used. Committed and pushed. Every routing and answer set was
  run with Qwen4 before and after on frozen copies: 1,376 and 1,378 of 1,461, 5 requests better and 3 worse, so the
  batches stay; `advice.MEASURED` now says Qwen4's numbers (`docs/STATUS.md`, the newest sections). In `test-2026-12-09a`.
- The walk-through state below is unchanged by it.

## Checked on 2026-12-08 in the evening, after 18:42

- Git: `main` equal to `origin/main` after `d601e3e` and the commit that holds this file. `python tests/run_all.py` at
  `d601e3e`: **117 test files pass**. Installed in the owner's NVDA: still `test-2026-12-08b`. **Committed and in no build
  yet**: the edit keys and `remove_helper`'s check below. The next test build holds them; ask the owner before building
  and before installing.
- **`open_thing` passed inside NVDA on `-08b`** (18:42): "Your request does not name Notepad; the model chose it. Open
  Notepad, a tool of Windows?"; he answered no; nothing opened. Ticked in `docs/TESTPLAN.md`.
- **Edit keys, the owner's yes "Yes, build and measure"**: "copy this", "cut that", "paste it", "undo", "redo it",
  "save this", "select all" get their key from `claw/knowledge/windows-keyboard.md` by plain code (`shapes.editKeysSaid`,
  `verify.keyFor`); anything more stays the model's. Measured (`docs/STATUS.md`, "Everyday edit words given their key by
  plain code"): 32 of 32, held out 13 of 24 (no wrong key; now spent), the real 9B 4 to 5 of 8 on the processor alone,
  since NVDA's own engine held the graphics card. **To run on the next build**: Notepad, a line selected, "copy this":
  the usual question "Press control+c in the program?" with nothing before it.
- **`remove_helper` declares its check before the step**; **7 tools are left on `NOT_YET`**: `add_fix`, `add_skill`,
  `create_addon`, `create_helper`, `manage_skill`, `name_control`, `ps_keep`.
- **Asked of the owner and not reported yet**: the click-test page (`tests/pages/click-test.html`, "click the quiet
  button", "click the mouse only button"). Then the models window (NVDA+Alt+M): "1 model", the Gemma models' labels, the
  Qwen4 35B A3B line.

## Checked on 2026-12-08 at about 18:40 (older than the section above; where they disagree, the section above wins)

- Git: `main` equal to `origin/main` after this session's last commit, which holds this file. Commits of this session,
  all pushed: `b494f2e` (`switch_driver` declares its check before the step; `open_thing` checks a thing code filled in)
  and the one after it (the test plan's Notepad results and this file). `python tests/run_all.py` at `b494f2e`: **117 test
  files pass**. No other Claude session was running (`ListAgents`, 17:31).
- **Test builds, both on GitHub as pre-releases** (GitHub's Latest is still `v1.23.5`, so the update check offers neither):
  - `test-2026-12-08a`, built from `daf27be` (SHA-256 8c7098d4...0b014aac): installed at 17:45 at the owner's yes; since
    replaced.
  - `test-2026-12-08b`, built from `b494f2e` (SHA-256 d48d30dd...4069fe5f): **installed in the owner's NVDA at 18:38**, at his
    yes, through `C:\Program Files\NVDA\nvda_slave.exe addons_installAddonPackage "<file>"`. Read afterwards: the
    installed `computertools.py` and `nvdatools.py` hold both fixes below, VisionClaw started at 18:38:14 in NVDA 2026.3.2,
    NVDA's log has no error. **No request has been run on it yet.** The file was built in this session's scratch folder;
    download it from the pre-release, or build it again from `b494f2e` (`git archive`, copy `addon/engine` and
    `addon/native` in, `python build.py`, rename to `VisionClaw-1.23.5-test-2026-12-08b.nvda-addon`).
- **`open_thing` failed again on `-08a`** ("open something I can write a letter in", 17:49): the model searched again with
  "Notepad", and only the usual question came; the owner said yes and Notepad opened. Cause: his "One small question at a
  time" is Always, so where a search finds exactly one thing, code fills in `thing` itself (`shapes.ONLY_ONE`), the agent
  lists it in `task.codeFilled`, and `thingChecked` took a thing code filled in for the user's before it looked at the
  search's words. **Fixed in `b494f2e`** (a case failed on the old code first; `docs/STATUS.md`, section "Inside NVDA,
  2026-12-08: test-2026-12-08a installed; open_thing failed again, fixed again"). **Not run on `-08b` yet: it is the first
  thing to run.** The other checks that trust a field code filled in (`keys`, `value`, `command`, `window`) were read:
  code fills them only from the user's own words, so only `open_thing` had the gap.
- **`switch_driver` declares its check before the step** (`b494f2e`; `docs/STATUS.md`, section "switch_driver declares its
  check before the step"): the one installed synthesizer or braille display the request names is used whatever the model
  wrote; one it does not name is said in the question to be the model's choice. **8 tools are left on `NOT_YET`**:
  `add_fix`, `add_skill`, `create_addon`, `create_helper`, `manage_skill`, `name_control`, `ps_keep`, `remove_helper`. In
  `-08b`; not run inside NVDA (a test of it would switch the owner's synthesizer: ask first, and only with a second
  synthesizer installed).
- **Notepad, on `-08a`, 18:36** (recorded in `docs/TESTPLAN.md`): "copy this" with a line selected: the model chose
  alt+shift+a (it claimed that is NVDA's key for selecting the screen), and the question was "Your request does not name
  alt+shift+a; the model chose it. Press alt+shift+a in the program?": **the check passed**. The owner said yes, because the
  session had told him to expect Control+C and to say yes; nothing changed. **Open**: "copy this" should press Control+C.
  The notes on Windows' keys say so; whether plain code should give the key from the notes for an everyday edit word
  (copy, paste, cut, undo, select all, save) instead of the model is **the owner's to decide**, and it changes how a form
  is filled, so it needs measuring with the real model. "close this": `window_action`, "this" names the window in front,
  the usual question "Close the window *aja - Notepad?"; he said yes and Notepad closed: **passed**, ticked.
- **Lesson for the next session**: never tell the owner in advance to answer Yes to a question you expect; tell him what
  the question should be and to answer No where the expected words do not come, then decide from what he heard.
- Still not run: the click-test page, the models window (the Gemma models' labels, the Qwen4 35B A3B line, "1 model"),
  a `run_command` request whose words do not name the command, and the older items further down.

## Checked on 2026-12-08 at about 14:10 (older than the section above; where they disagree, the section above wins)

- Git: `main` equal to `origin/main` after this session's commit that holds this file. Commits of this session, all
  pushed: `5c4682b` (`drag_item` and `work_control` declare their check before the step), `b23d1aa` (STATUS: which
  drag case ran on the old code), `eb46c74` (Look for newer models passed; a count of one reads as one), `b93bf18`
  (`open_thing` fix; today's date passed). `python tests/run_all.py`: 117 test files pass.
- **Installed in the owner's NVDA: still 1.23.5.** No test build was made or installed in this session. **Committed and
  in no build yet** (the next test build holds them; ask the owner before building and before installing): "1 model",
  removing models logged, the checks before the step of `window_action`, `drag_item` and `work_control`, the singular
  sentences of Look for newer models, and the `open_thing` fix below.
- **Look for newer models passed inside NVDA on 1.23.5** (the owner's paste; he said yes to going online): the question
  named Qwen and Gemma and 5 lists; no new model; Gemma 4 12B and 31B and their abliterated twins named as larger;
  Qwen4 35B A3B no longer listed as found on Hugging Face. Found and fixed: "1 more were left out" (and the other counts
  of one) now read as one (`dialogs.lookResult`, `moeResult`, with a test). Recorded in `docs/STATUS.md` and ticked in
  `docs/TESTPLAN.md` (the Gemma item).
- **`open_thing` failed inside NVDA and was fixed.** "open something I can write a letter in": `find_thing` found
  nothing with the user's words, the model searched again for Notepad, and Notepad was offered with only the usual
  question, because a re-search the model wrote counted as the user's words. Now `find_thing` keeps the words it searched
  with (`task.thingsBy`), and a thing found by words that are not the step's own is asked about ("Your request does not
  name ...; the model chose it."). A case in `tests/test_nvda_stub.py` failed on the old code (run, not only read).
  **Not run inside NVDA again**: do it on the next test build.
- **`run_command`'s question "Your request does not name the NVDA command ..." was not seen inside NVDA.** "How much
  power do I have left?" found the battery command from the words themselves (no question, as built); "run the command
  that says which program I'm in" went to `focus_info`. In a recipe `find_command` searches with the user's words, so
  the question is hard to bring up there; it is left open in `docs/TESTPLAN.md` with why.
- **Today's date passed inside NVDA**: on wikipedia.org "type today's date into the search box" asked with the sentence
  that the date is from this computer's clock and typed "December 8, 2026". Ticked in `docs/TESTPLAN.md`. Wikipedia's
  language box now says HY (Armenian), left so by an earlier run; it was Hausa before. Harmless, but say so if he asks.
- **`NOT_YET` has 9 tools left**: `add_fix`, `add_skill`, `create_addon`, `create_helper`, `manage_skill`,
  `name_control`, `ps_keep`, `remove_helper`, `switch_driver`. `drag_item` (both items, or an item and a direction the
  words name, are used whatever the model wrote; an unnamed item or direction asked about) and `work_control` (a
  control found by a name the words do not name asked about) were taken off with cases in `tests/test_nvda_stub.py`;
  the drag case was run on the old code and failed, the work_control cases were judged to fail by reading only. Neither
  was run inside NVDA.
- **Not run in this session**: the click-test page (the owner said he was ready, then asked to stop here), the Gemma
  models' labels in the models window, the Qwen4 35B A3B line in the list of models, Notepad "copy this" and "close
  this", and the older open items further down.

## Checked on 2026-12-08 at 09:50 (older than the section above; where they disagree, the section above wins)

- Git: `main` equal to `origin/main` after this session's commit that holds this file. `python tests/run_all.py`: 117
  test files pass. No other Claude session is running (`ListAgents`, 09:30); every file is this session's to edit again.
- **Installed in the owner's NVDA: 1.23.5** (started 2026-12-08 at 07:09:53 in **NVDA 2026.3.2**). Nothing was installed
  in this session. **Two small corrections made today are committed and in no build yet**: "1 model" instead of "1
  models" (`dialogs.modelsTotal`), and removing models written to VisionClaw's log (`plugin.removeModels`). They can wait
  for the next build; ask the owner before building and installing one.
- **The first request on 1.23.5 inside NVDA** (the owner's paste, 09:30; `docs/STATUS.md`, last section): "What tiime is
  it?" was read as "What time is it?" and said so; Qwen3.5 9B abliterated loaded in 4.7 s and answered; `run_command`
  ran the command the words name (dateTime) with **no question**, as its check intends; the time was right; 12 seconds
  in all. Ticked in `docs/TESTPLAN.md` (new section "A typed slip, a command the words name, one model in the
  summary"): the slip and the named command. **Still to run**: a command and a thing to open that the model chose and
  the request does not name (the two questions that begin "Your request does not name").
- **Qwen4 35B A3B is no longer on the owner's disk.** His log shows it in use until 07:13 on 2026-12-08 and Qwen3.5 9B
  abliterated chosen again at 07:19; the folder is gone, most likely removed by him in the window of the models on this
  computer. He was told and asked; where he has not answered, do not treat it as a fault. Only Qwen3.5 9B abliterated
  Q4_K_M is on the disk (6.1 GB).
- **His settings, read from the log**: "One small question at a time" Always (so answers quote what was found),
  reasoning High, "Which model does each job" VisionClaw picks. The screen curtain was on during the request, so
  nothing was learned or recalled, as built.
- **Still not reported**: what the models window said while Qwen3.5 9B abliterated downloaded on 2026-12-06 (the download
  item of `docs/TESTPLAN.md` stays unticked for that alone).
- **Next with the owner, one at a time**: "Look for newer models" (NVDA+Alt+M, then Alt+N; expected below), then the two
  questions of `run_command` and `open_thing`, then the older items.
- **`window_action` declares its check before the step since 10:11** (`docs/STATUS.md`, last section; `CLAUDE.md`, the
  bullet "A window, and what is done with it, are held against the user's own words"). **11 tools are left on
  `NOT_YET`**: `add_fix`, `add_skill`, `create_addon`, `create_helper`, `drag_item`, `manage_skill`, `name_control`,
  `ps_keep`, `remove_helper`, `switch_driver`, `work_control`; `drag_item` and `work_control` are good next ones. Like
  the two corrections above, it is committed and in no build yet, and not run inside NVDA.

## Checked on 2026-12-06 at 12:35 (older than the section above; where they disagree, the section above wins)

- **1.23.5 is released and installed.** Tag `v1.23.5` on commit `cb5579a` (`main` equal to `origin/main`), GitHub release
  "VisionClaw 1.23.5", Latest, with `VisionClaw-1.23.5.nvda-addon` and `VisionClaw.nvda-addon` (SHA-256
  6301808c3db1e2f90572cee824f8d0c4b7e57299494ce10794b11768a44e69ca). Built from `ad7dc58` plus the engine session's files
  only; `python tests/run_all.py`: 117 test files pass. The owner installed it through NVDA's own question; VisionClaw
  1.23.5 started at 12:29:07. No request has been run on it yet.
- **What is new in it** (the engine session; `docs/STATUS.md`, last section): the engine always runs below normal priority;
  no warm-up of its own (`--no-warmup`, where the engine's record names it); where the processor computes, threads from
  Windows' facts about the processor (`claw/processor.py`): reading with every logical processor but two, writing with the
  performance cores of a hybrid processor; the models window says the wait before the first word of a long request, and a
  model that would wait over a minute is asked about. Gemini's other options were measured and left out. Measured on the
  owner's computer with Qwen3.5 9B abliterated and Qwen4 35B A3B (16.1 words a second, about 11 s before the first word of
  a long request); not measured: a hybrid processor, a built-in graphics chip, the smallest models, Qwen4's answers.
- **Qwen4 35B A3B Q4_K_M is on the owner's disk** (`data\models\qwen4-35b-a3b`, 34.6 GB, checked), downloaded at his word;
  the models window should list it as on this computer. The chosen model is still Qwen3.5 9B abliterated.
- **The split of files with the engine session has ended**: its release is out. The walk-through session goes on with the
  owner on 1.23.5 (the model answering, Look for newer models, then `run_command` and `open_thing`), and may edit any
  file again; tell the other session first if it is still working.

## Checked on 2026-12-06 at 11:15 (older than the section above; where they disagree, the section above wins)

- Git: `main` equal to `origin/main` after this session's commits (`43c9209`, and the one after it that holds this file).
  `python tests/run_all.py` passed with everything in: 116 test files.
- **Another Claude session is working in this folder** since about 11:10: "Llama.cpp command-line optimization". By its
  own message (not checked with the owner here), the owner asked it to tune llama.cpp's start options for every
  hardware, then install, commit, push and **release**; it will change `engine.py`, `claw/backend.py`, `claw/engines.py`,
  maybe `claw/runtime.py` and `hardware.py`, `tests/test_engines.py`, `CLAUDE.md`, `docs/STATUS.md` and the manifest. It
  was told that the next version, 1.23.5, is its to make, and which changelog points this session's work needs. So
  **check `git log`, the manifest's version and what is installed before trusting the lines below**, and stage only
  your own files.
- **Installed in the owner's NVDA: still 1.23.4.** Nothing was installed in this session. The test build
  `test-2026-12-06c` (version still 1.23.4, built from `43c9209` in a scratch copy) is on GitHub as a pre-release and **is
  not installed**. It holds what 1.23.4 does not: the checks before the step of `run_command` and `open_thing`, and Qwen4
  35B A3B built in. Ask before installing it (`C:\Program Files\NVDA\nvda_slave.exe addons_installAddonPackage "<file>"`;
  download the file from the pre-release, or build it again from `43c9209`).
- **The owner's one report so far** (2026-12-06, about 11:40): Qwen3.5 9B abliterated is shown as chosen in the models
  window. He has not said what the window said while it downloaded, and no request has been asked of the model yet. No
  line of `docs/TESTPLAN.md` is ticked for it, and every other walk-through item below is as it was at 10:30.
- **He said at the same time: coordinate with the other Claude sessions before continuing.** **Agreed with the session
  "Llama.cpp command-line optimization"** (see the next point; proposed at 11:40, its yes came at about 11:49): until its release is out, this
  walk-through session edits only `docs/TESTPLAN.md` and `docs/WHERE-WE-ARE.md`; every code and test file, the manifest,
  the README and help page, `CLAUDE.md` and `docs/STATUS.md` are the other session's; no further tool comes off `NOT_YET`
  until then; the two sessions tell each other before a speed run on the graphics card and before an install in the
  owner's NVDA. Pushing the two documents is fine, committed by path. At its release it brings this file's "In one
  paragraph" and newest "Checked on" section up to date, and says so first.
- **What the other session said at about 11:49** (its own words, not checked here): the graphics card is busy. The owner
  asked it to download and measure Qwen4 35B A3B; the Q4_K_M is downloaded and checked in the installed add-on's
  `data\models\qwen4-35b-a3b` (the owner's yes in its chat), and it is being measured, shared between the card and the
  processor, followed by two short runs of the 9B. **Until it writes "card free", the owner is asked for nothing that
  loads a model**; items that only use the models window may go on. It writes before it asks the owner to install
  1.23.5, about an hour or more after 11:49. The walk-through of `run_command` and `open_thing` is done on 1.23.5, not on
  `test-2026-12-06c`. The owner also asked it, for that release: where Qwen4 is slow here, VisionClaw says so before a
  user chooses it, and the engine does not take every processor from NVDA.
- **"Card free" came at about 12:08**: the other session's measuring is done, and the walk-through may ask the owner for
  requests that load a model again. By its message (not checked here): `addon/manifest.ini` in the working folder now
  says **1.23.5**, not yet released or installed; its changelog carries this session's three points; Qwen4 35B A3B
  Q4_K_M is on the owner's disk and was measured on his computer (16.1 words a second, about 11 seconds before the first
  word of a long request); its section is the last one of `docs/STATUS.md`. It runs every test and builds next, and
  writes before it asks the owner to install 1.23.5. The split of files stands until it says the release is out.
- **Qwen4 35B A3B is built in and in `models.json`** (`docs/STATUS.md`, last section; `CLAUDE.md`, the Qwen rule's last
  bullet). Four entries (both jobs, UD-Q4_K_M 35.2 GB and UD-Q6_K 50.9 GB, two parts each, with its projector), never
  suggested, nothing downloaded. `models.json` is pushed: an installed 1.23.3 or 1.23.4 gets the model from the button
  "Look for newer models"; 1.23.2 and older leave the four entries out and say so. In the owner's NVDA the model was
  already there as a found one; with the new list it is listed once, no longer as found (checked on a copy of his
  `offered.json`, reading only; not seen in his NVDA). Its file holds 56.4 billion parameters, more than its name says,
  and the window says so. **No abliterated twin exists** (huihui-ai has published none): add it when one exists in both
  quants. Found and left for the owner to decide: Qwen AgentWorld 35B A3B (Apache 2.0, text only, no Qwen<number> name).
- **`run_command` and `open_thing` declare their check before the step** (`WORDS`): a command or a thing to open that the
  model chose and the request does not name is asked about whatever the settings say, in a question that begins "Your
  request does not name"; where the request names one found thing word for word, that one is opened. Each with cases
  that failed on the old code. **12 tools are left on `NOT_YET`**: `add_fix`, `add_skill`, `create_addon`,
  `create_helper`, `drag_item`, `manage_skill`, `name_control`, `ps_keep`, `remove_helper`, `switch_driver`,
  `window_action`, `work_control`. `window_action` and `drag_item` are good next ones (each acts on something a model
  chose among what was found). Nothing of the two new checks has run inside NVDA or with a real model.

## Checked on 2026-12-06 at 10:30 (older than the section above; where they disagree, the section above wins)

- Git: `main` equal to `origin/main`, nothing uncommitted, no other Claude session running on this computer.
- **1.23.4 is the build installed** (its manifest says so). Every test build named below (`-04b` to `-06b`) was replaced
  by it, and everything they held is in it: the installed `nvdatools.py` has `keysNote` and `valueChecked`, the checks
  before the step of `press_keys` and `set_setting`. **No test build needs to be installed for the open items.**
- **A model is on the disk again**: Qwen3.5 9B abliterated Q4_K_M (5,627,045,248 bytes, finished at 10:24:19) and its
  projector (918,166,016 bytes, 10:24:33), in `data\models\qwen3.5-9b-abliterated` of the installed add-on. Both have the
  catalog's size and SHA-256 (computed here with sha256sum). So the download that the install of 1.23.4 stopped went on
  and ended within about two minutes of NVDA's start at 10:22:21; that is far faster than the 1.7 MB a second before,
  but **it was not timed, VisionClaw's log has no line about it, and the owner has not said what he heard**. The
  download item of `docs/TESTPLAN.md` is therefore not ticked: ask him what the models window said.
- `nvda.ini` as last saved still names no vision and no coder model (`visionModel = ""`, `coderModel = ""`), with
  `modelPick = auto` ("VisionClaw picks") and `hardModel = none`. NVDA may not have saved since; ask him whether the
  models window shows the model as chosen, and whether a request gets an answer, before anything else is run.
- **What the session that ended at 10:30 did** (it began on 2026-12-05): `press_keys` (`PLACE`) and `set_setting`
  (`WORDS`) declare their check before the step (commits `916a251`, `1308810`; the two sections of `docs/STATUS.md`
  headed "... declares its check before the step (2026-12-05, night)"); 14 tools are left on `NOT_YET`, `run_command`
  and `open_thing` next; `test-2026-12-05e` built, published and installed. **Nothing of those two checks has run
  inside NVDA or with a real model.** The owner did not report on any item in that session: not "type today's date into
  the search box", not the click-test page, not the Gemma models in the models window, not "copy this" and "close
  this". No line of `docs/TESTPLAN.md` was ticked. The Gemma measurement was not started: he has not said yes to the
  downloads.

## What was true on 2026-12-05 (older; test builds and findings)

- Git: branch `main`, equal to `origin/main`. The walk-through's fixes are **committed and pushed**: `e76a8b1`
  ("Walk-through inside NVDA: findings 55 to 59, and the Pinball Star wording") and, after it, finding 60 (see
  `git log`). Tags `v1.23.0`, `v1.23.1`, `v1.23.2` are pushed, with their releases; 1.23.2 is GitHub's "Latest".
  `addon/manifest.ini` still says 1.23.2.
- **The owner's rule since 2026-12-04** (`CLAUDE.md`, "Releasing", point 6): every change and every test build goes to
  GitHub. Commit your own files, push, and publish the test build as a **pre-release** tagged `test-<date><letter>`
  (never `v...`, never Latest, `--target` the full commit SHA), so that VisionClaw's update check never offers it.
- **1.23.2 loads in NVDA**: NVDA's log of 2026-12-03 had no import error for VisionClaw, and VisionClaw's own log
  (`%APPDATA%\nvda\addons\visionClaw\data\logs\visionclaw.log`) said it started.
- **Test builds** (version still 1.23.2, each built in a scratch copy):
  - `test-2026-12-04b` (findings 55 to 59): on GitHub as a pre-release; the owner installed it and ran two items on it.
  - `test-2026-12-04c` (findings 55 to 60): on GitHub as a pre-release.
  - `test-2026-12-04d` (also part S1 of `docs/PLAN-small-steps.md`: other ways, each checked, before the user is asked):
    on GitHub as a pre-release; given to the owner to install.
  - `test-2026-12-04e` (S2, S3 and the first two points of S5, built from `3a7cf12`): on GitHub as a pre-release; not yet
    installed.
  - `test-2026-12-04f` (S1 measured and its first looking way taken by plain code; the rest of S5: deep inspections checked
    again after a fix, a chain's link given other ways, a web click that changed nothing offered with the mouse, typing
    into a page's field from browse mode, the same fault of VisionClaw's own offered once, Gemma 4 in the models window):
    on GitHub as a pre-release. The owner installed it on 2026-12-05 (NVDA 2026.3.2 loads it) and ran "type hello into
    the search box." on wikipedia.org: it failed (the text went into the language list, and Enter was pressed). See the
    last section of `docs/STATUS.md` and the web item of `docs/TESTPLAN.md`.
  - `test-2026-12-05a` (that failure fixed, checked before and after the step: the page's fields named from their
    objects, the field the user's words name, never a list or a button, the focus checked to be in the field, Enter only
    when asked and read back; built from `5d7afc5`): on GitHub as a pre-release, **installed in the owner's NVDA on
    2026-12-05**. "type hello into the search box." passed. "type cats into the search box and search" right after it
    **failed**: hello was still in the field, cats was typed after it, the read-back counted "cats" inside "hellocats" as
    found, Enter was pressed, and Wikipedia searched for hellocats. Fixed in the next build.
  - `test-2026-12-05b` (built from `6625958`): a field that already holds text is asked about every time (the owner's
    choice that day, "Ask every time": Replace it, Add to it, Stop; only his own words, as "replacing what is there",
    choose without the question), replacing is Control+A and checked, and a field's read-back is exact, so that Enter is
    pressed only where the field holds what it must; `fill_field` is kept out of VisionClaw's own windows. On GitHub as a
    pre-release, **installed in the owner's NVDA on 2026-12-05, since replaced by `test-2026-12-06a`**. Both wikipedia.org
    requests **passed** on it (the web item of `docs/TESTPLAN.md` is ticked). Two flaws showed: two questions instead of
    one where the field holds text, and nothing said of the page after Enter; both fixed in `fa38453`.
  - `test-2026-12-05c` (built from `442e2fa`): those two flaws fixed, and the first declared checks before a step (text a
    model wrote that is not in the user's own words is asked about every time; a field found in a window's picture is
    checked before and after the click). On GitHub as a pre-release. **Installed in the owner's NVDA on 2026-12-05 at
    13:26, after his yes, since replaced by `test-2026-12-06a`** (the first try to open NVDA's installer, with
    `Start-Process` on the file, brought up nothing; `nvda_slave.exe addons_installAddonPackage` with the file did). Read
    afterwards: the installed files are the build's, the data folder with its 8 models is there, VisionClaw's own log
    shows it started. **Three requests passed on it** (the owner, 2026-12-05, wikipedia.org in Chrome; the last section
    of `docs/STATUS.md`, and `docs/TESTPLAN.md`): "type hello into the search box.", "type cats into the search box and
    search" (one question, the page named after Enter) and "type today's date into the search box." (the question said
    the model wrote the text). Two findings, fixed in `5595485`: an NVDA error blamed on VisionClaw, which had only
    passed the event on; and the date the model made up (2026-01-01). It does not hold the `click_item` check.
  - `test-2026-12-05d` (built from `5595485`): today's date from the computer's clock, the NVDA error no longer blamed on
    an add-on that passed the event on and said in plain words, and the `click_item` check. On GitHub as a pre-release.
    **Installed in the owner's NVDA on 2026-12-05 at 13:55, after his yes, since replaced by `test-2026-12-06a`**; read
    afterwards: the installed files are the build's, the 8 models are there, VisionClaw's log shows it started. **No
    request has been run on it yet**: nothing new in it is known to work inside NVDA. The file is in this session's scratch folder only until that is
    cleared; download it from the pre-release, or build it again from `5595485` in a scratch copy. To open NVDA's
    installer for a file, start `C:\Program Files\NVDA\nvda_slave.exe addons_installAddonPackage "<file>"`; opening the
    file with `Start-Process` brought up nothing on 2026-12-05.
  - `test-2026-12-05e` (built from `1308810`): everything in `-05d`, and the checks before the step of `press_keys` (keys
    the model chose asked about every time, a key with the NVDA key never pressed into a program, Enter or Space on a
    button that buys asked about, the same control after the question) and of `set_setting` (a model's own `asked` never
    taken for the user's words, on or off as the words say it, a value the words do not say asked about every time). On
    GitHub as a pre-release. **Installed in the owner's NVDA on 2026-12-05 at 15:37, after his yes; since replaced by
    `test-2026-12-06a`** (through `nvda_slave.exe addons_installAddonPackage`); read afterwards: the installed files are the
    build's, the 8 models are there, VisionClaw's log shows it started with llama.cpp build 12686, and NVDA's log has no
    import error. **No request has been run on it yet.** The file is in that session's scratch folder only until it is cleared;
    download it from the pre-release, or build it again from `1308810` in a scratch copy (`git archive HEAD`, copy
    `addon/engine` and `addon/native` in, `python build.py`).
  - **Asked on the night of 2026-12-05, no answer yet**: on `-05e`, on wikipedia.org, "type today's date into the search
    box" (the question must begin "Today's date is taken from this computer's clock, not from the model").
  - **Waiting on the owner** (asked on 2026-12-05, on `test-2026-12-05b`, no answer yet): the item "a click on a web
    page that changed nothing". He opens `C:\Users\joshk\VisionMate\tests\pages\click-test.html` in his browser (Windows+R,
    paste the path, Enter), then in the Ask VisionClaw window (NVDA+Alt+C) says "click the quiet button" (expected: asked
    whether to click it, then asked whether to click it with the mouse, then told that neither way may have done
    anything) and "click the mouse only button" (expected: after the mouse click the picture changed, and the mouse comes
    first on that site from then on). The item is not a line of `docs/TESTPLAN.md` yet: add it when he reports.
  - **On the owner's computer**: wikipedia.org's language list is set to Hausa (the run of 04f typed hello into it), so a
    search there goes to the Hausa Wikipedia. He was told how to set it back to English; check with him before the rerun.
  - The owner said on 2026-12-05 that he will use **Claude Fable 5.2** for the next sessions for a while.
  - **The key that opens the Ask VisionClaw window is NVDA+Alt+C** (NVDA+Alt+F describes the whole screen). Say the right
    one when telling the owner what to press.
  - The owner's NVDA is now **2026.3.2**; `nvda-source/` is still the tag `release-2026.3.1`, and `tests/nvda_stdlib.json`
    was written from 2026.3.1. Clone the newer tag and write the list again when there is time (CLAUDE.md says how).
  - Files in `dist` were found deleted twice on 2026-12-04 (the released file and the test builds; not in the Recycle
    Bin; no other Claude session was running; nothing in VisionClaw or its tests deletes there). Cause not known: ask the
    owner. Upload from the scratch copy, not from `dist`.
- Findings 55 to 60, in short (each has a case in the tests that failed on the old code; details in `docs/TESTPLAN.md`
  and the last sections of `docs/STATUS.md`): NVDA's own settings read from the window itself and a control on another
  page given the focus (55, 56); the exact name wins among equals (57); a combo box's drop-down list said as the combo
  box in its dialog (58, passed inside NVDA); a line of text, a heading, a group or a pane is no control to set, and the
  focus is put on the control first (59, passed inside NVDA but for one sentence); the focus said to be elsewhere when it
  was on the control (60: NVDA's `==` wants the very same class, or the focus came late; `focustools.sameControl` and a
  second look).
  `python tests/run_all.py` passed on 2026-12-05 at `1308810`: 115 test files.
- **The check before a step is declared** (the owner's rule of 2026-12-05; `CLAUDE.md`, "Checked before the step, too";
  the last section of `docs/STATUS.md`): `precheck=` in `claw/tools.py`, as `readback=` is for after the step. Of the 19
  tools that change something and have a field a model fills in, `type_text`, `fill_field`, `click_item`, `press_keys`
  and `set_setting` declare it (the last two since the night of 2026-12-05. `press_keys`: keys the model chose are asked
  about every time, a key with the NVDA key is not pressed into a program, Enter on a button that buys is asked about,
  the same control after the question. `set_setting`: a model's own `asked` is never the user's words, on or off as the
  words say it wins, a value the words do not say is asked about every time. The last two sections of `docs/STATUS.md`).
  **The other 14 are on `tests/test_precheck.py`'s list `NOT_YET`**, each with what its check must hold; one comes off at
  a time, each with a case that fails on the old code. The agent says which fields code filled in from the user's own
  words (`task.codeFilled`); a tool's check uses `nvdatools.modelWrote` and `ownWords` to know whether `asked` is the
  user's or a model's. `run_command` and `open_thing` are good next ones.
- Not fixed on purpose, written in `docs/TESTPLAN.md`: the question to the model still gives the overlay's "edit field"
  marks as "Words read in it by plain code"; changing it changes what a model reads and needs measuring first.
- `docs/STATUS.md` is long (about 6,900 lines) and its **head is stale** ("Updated 2026-11-23, version 1.22.0"). Its
  newest sections are at the end (the last is "Inside NVDA, 2026-12-03: 1.23.2 loads; NVDA's settings pages"); its
  section "Next session" (around line 5521) still describes the state before the release.
- The walk-through plan is `docs/TESTPLAN.md`. From its heading "Phase 10 of the plan" to the end: 44 items ticked and
  10 open (a count of `- [x]` and `- [ ]` lines on 2026-12-04, after finding 58's line was ticked and the equalizer line
  rewritten for finding 59). The sections before it, for the older features (about 520 items by the same count), have mostly not been
  walked item by item: that is item 3.5.

## A second line of work, started 2026-12-04: one small step, checked, then the next

The owner asked the same day, during the walk-through, that every small step be checked before the next, that something
else be tried several times, each checked, before he is asked, and that the context window be taken into account, for
everything VisionClaw does, without touching NVDA's own code. The plan, with his three choices, is
`docs/PLAN-small-steps.md`: **S1 is built and measured** (other ways before asking; `claw/tries.py`,
`orchestrator._tryOther`; measured with Qwen3.5 2B and 9B on three sets of its own, all now spent: more answers right and
the user asked less; where the step that failed only looks, plain code now takes the first looking way; not in NVDA). **S2 and S3 were built the same day** (what a model reads, fit to
the model and the context this computer holds for it: `claw/reading.py`, `claw/gguf.py`, `runtime.contextCeiling`,
`LLM._fitted`; and the audit, which found three things VisionClaw wrote by itself without reading them back, now read
back: `tests/test_reading.py`, `tests/test_written.py`; not run in NVDA). **S4 is done**: every routing and answer set
(1,461 requests) before and after, with Qwen3.5 9B (1,361 both times, nothing better or worse) and with Qwen3.5 2B and
Qwen2.5 Coder 1.5B (1,331 and 1,332, every routing set the same); S1's other ways came into play in none of those requests,
so S1 still needs a set of its own (`docs/STATUS.md`, the last two sections). **S5** (VisionClaw correcting its own
mistakes in more places, which he asked for during S2) is **done**: every point is built with a test that failed on the
old code (the list, and the parts not built, are in the last section of `docs/STATUS.md`). His three answers of
2026-12-04: Gemma "Small ones and the MoE" (E2B, E4B, 26B A4B, both quants, with abliterated twins, never suggested,
**not downloaded or measured**), "Offer it, once per error", and typing in browse mode "Yes, and say so". The weak point
left: on a spent S1 set the 9B lost "what are the headings on this page"; write a fourth S1 set before changing the order
of looking ways.

## The open items of the Phase 10 walk-through (each is a line `- [ ]` in `docs/TESTPLAN.md`)

New on `test-2026-12-04f`, **to be run inside NVDA for the first time** (not yet lines of `docs/TESTPLAN.md`; add them
when they are run): on a web page in browse mode, "type hello into the search box" (asked first, the field put into focus
mode, the answer says how to get back); a click on a web page that changes nothing (asked whether to use the mouse); the
models window lists the Gemma 4 models with "by Google, not yet measured with VisionClaw, not suggested".

Fixed in the code since they were run, **to be run again on a new build** (the owner's yes first):

1. Findings 57, 59 and 60: on NVDA's settings, from the page General, "turn the equalizer down in this program" shows
   ReLoq C's page, puts the focus on "Enable equalizer" and says it is turned on or off, not up or down; "turn on the
   equalizer in this program" turns on "Enable equalizer" with the focus on it, and says nothing about the focus. (On the
   test build `-04b`: "turn on" did it but said "The focus could not be put on it; it is on Enable equalizer check box",
   finding 60, fixed in `-04c`; "turn the equalizer down" was not reported.)

Not run yet:

3. The real Microsoft Coreutils install and its removal: only if the owner says yes at that moment; he answers
   Windows' own question himself.
4. A habit learned by itself (the same answer three times on two days).
5. A model too heavy for this computer: the facts and the question.
6. A skill with steps runs them only when the words ask for the thing itself.
7. The portable copy: the one-file copy with progress and Cancel, and the copy into a portable NVDA.
8. A size combo box on a shopping page ("choose the Large size").
10. A PowerShell request that needs the model for hard cases (Qwen3 14B is not on the owner's disk).
11. Two different models disagreeing about a request (not run by the owner's choice: it needs a measurement first; his
    NVDA has VisionClaw pick one model for both jobs).

Read each item's own text in `docs/TESTPLAN.md` for what to say or press; do not work from this list alone.

## Qwen 4 and later, 2026-12-06

The owner asked that VisionClaw offer Qwen 3, Qwen 4 and every later generation (`CLAUDE.md`, "Every generation of Qwen is
looked for"). Built and pushed the same day: "Look for newer models" now reads any generation, small dense models up to
9B, and quants kept in a folder or split into parts, so that Qwen4 35B A3B is found (`docs/STATUS.md`, last section).
**Run inside NVDA on `test-2026-12-06a` on 2026-12-06: passed** (the test plan's item is ticked; `docs/STATUS.md`, section
"Inside NVDA, 2026-12-06: Qwen 4 found"): Look for newer models added Qwen4 35B A3B (UD-Q4_K_M 35.2 GB, UD-Q6_K 50.9 GB,
two parts each, with its projector, for both jobs), Qwen3-VL 8B Instruct and three abliterated Qwen3-VL models, and named
16 larger models. The one "left out" was finding 61 (an id longer than 44 letters), fixed in `67c8bc4`. Nothing was
downloaded. **Done since** (2026-12-06, late morning): Qwen4 35B A3B is built in and in `models.json`; see the newest
section above.

**Every generation of Gemma, 2026-12-06** (the owner: "same goes for future gemma models"; `CLAUDE.md`, the Gemma rule):
Look for newer models also reads Unsloth's and mradermacher's lists of Gemma models under Apache 2.0, any generation, both
quants, never suggested. Built in `67c8bc4`, tested with plain Python and run once from a terminal against the real lists
(no Gemma newer than the built-in Gemma 4 exists; Gemma 4 12B and 31B named as too large). **Not run inside NVDA yet.**

The test build `test-2026-12-06b` (commit `67c8bc4`, version still 1.23.2) is on GitHub as a pre-release and **is the
build installed now**: installed on 2026-12-06 at 09:40 after the owner's yes, through `nvda_slave.exe
addons_installAddonPackage`; read afterwards: the installed `claw/catalog.py` has `gemmaName`, VisionClaw's log says it
started at 09:40:53, and NVDA's log has no error of VisionClaw's. No request has been run on it yet. Where 1.23.3 was
released and installed since, that build replaces it.

The test build `test-2026-12-06a` (commit `cb5f382`, version still 1.23.2, built in a scratch copy) is on GitHub as a
pre-release, and **it is the build installed now**: installed in the owner's NVDA on 2026-12-06 at about 09:12, after his
yes, through `C:\Program Files\NVDA\nvda_slave.exe addons_installAddonPackage "<file>"`. Read afterwards: the installed
`claw/catalog.py` is the build's (it has `_wholeModel`), VisionClaw's log says "VisionClaw 1.23.2 started in NVDA
2026.3.2" at 09:12:23 with llama.cpp build 13019, and NVDA's log has no error of VisionClaw's (its one error is NVDA's own
add-on store, `VirusTotalScanResults.fromDict`). **No request has been run on it yet.** The file is in that session's
scratch folder only until it is cleared; download it from the pre-release, or build it again from `cb5f382` in a scratch
copy (`git archive HEAD`, copy `addon/engine` and `addon/native` in, `python build.py`).

**The owner removed his downloaded models on purpose** (he said so on 2026-12-06, "I removed the models on purpose").
Since 09:12 on 2026-12-06 `data\models` in the installed add-on holds no model, the settings say no vision and no coder
model (`visionModel` and `coderModel` are empty), and only the speech model Qwen3-ASR 0.6B is left in `data\speech`. Do
not treat it as a fault and do not look for the models. Any request that needs a model will say there is none until he
chooses and downloads one in the models window (NVDA+Alt+M); a download is his to choose. "Look for newer models" needs
no model on the disk: it only reads the lists.

## What the next session does, in this order

**As of 2026-12-12 in the evening there are three kinds of next session, and the owner chooses which he starts.**
**(C) Gemma 4, continued** (measured the same evening, see the newest section): a build with 831c26d after the owner's
yes, the Gemma models' real speed in `fitcheck.MEASURED`, the thinking modes on the answer sets, then his decision whether
a Gemma model is suggested. (A) and (B) stand as below; (B) now begins on 1.23.9, where a Gemma model fails every form.
**(A) The general way, continued** (`docs/PLAN-universal.md`): close the known gaps the measurements showed (plain code
looks ahead into menus and tabs; a wrong page is backed out of), each measured on a sixth set written before it is run;
then U2 (the goal check after every ready-made job; other tools as the loop's steps) and U3 (a remedy offered by the
kind of place and made after a yes). **(B) The walk-through**, which he does
himself in a session with Claude Opus 5.5 at extra-high effort: first the loop on 1.23.9 in real programs (Notepad, a
settings dialog, a web form, a store app, a game), then the older open items below. Where both run at the same time,
whoever changes `claw/universal.py` or `universaltools.py` tells the other session first. Everything below this
paragraph is older and belongs to (B).

**As of 2026-12-08 at about 18:40: `test-2026-12-08b` is installed; no build or install is needed to begin. On it, one at
a time, never telling the owner in advance to answer Yes: (1) "open something I can write a letter in" (NVDA+Alt+C): the
question must begin "Your request does not name" and name the program the model chose; he answers No and nothing opens;
tick the item in `docs/TESTPLAN.md` only on that; (2) ask the owner whether plain code should give the key from the notes
on Windows' keys for "copy this" and the other everyday edit words (see the newest section); build it only on his yes,
with a measurement; (3) the click-test page `tests/pages/click-test.html` ("click the quiet button", "click the mouse only
button"); (4) the models window (NVDA+Alt+M): "1 model" in the window of the models on this computer, the Gemma models'
labels, the Qwen4 35B A3B line; (5) the older items below. Between his reports, take the next tool off `NOT_YET` (8 left).
The section "As of 14:10" just below is done but for (3), (4) and (5).**

**As of 2026-12-08 at about 14:10: first ask the owner's yes to build and publish the test build `test-2026-12-08a`
(pre-release, from a scratch copy, point 6 of "Releasing") and, with a second yes, to install it. Then, on it, one at a
time: (1) "open something I can write a letter in" again (now a question that begins "Your request does not name
Notepad"; answer no); (2) the click-test page `tests/pages/click-test.html` ("click the quiet button", "click the mouse
only button"); (3) the models window (NVDA+Alt+M): the Gemma models' labels and the Qwen4 35B A3B line; (4) Notepad with
text selected, "copy this" and "close this"; (5) a `run_command` request the words do not name, if one can be found;
(6) the older items below. Between his reports, take the next tool off `NOT_YET` (9 left).**

**As of 2026-12-08 at 09:50: 1.23.5 is installed, which holds the checks of `run_command` and `open_thing` (no test
build is needed for them). Step (a) below is done as far as it can be: the model is chosen and answered "what time is
it"; only what the window said during the download is not reported. Start with "Look for newer models", then the two
questions that begin "Your request does not name", then the older items. Qwen4 35B A3B is no longer on his disk.**

**Nothing below was run in the session that ended on 2026-12-06 at 11:15: the owner had not reported. It all still
stands, with two changes: 12 tools are left on `NOT_YET` (`window_action` and `drag_item` next), and the checks of
`run_command` and `open_thing` are only in `test-2026-12-06c`, which is installed only after his yes. When he runs
"Look for newer models", Qwen4 35B A3B should now be listed once and not as found on Hugging Face.**

**First, before everything below**: 1.23.4 is installed. (a) The owner's download of Qwen3.5 9B abliterated Q4_K_M was
stopped by the install with 1.43 GB of it kept (about 1.7 MB a second over one connection, 09:46 to 10:00). **Found
finished and whole at 10:30** (see "Checked on 2026-12-06 at 10:30"): ask him what the models window said while it
downloaded and whether the model is now chosen there; record it in `docs/STATUS.md` and tick the download item of
`docs/TESTPLAN.md` only on what he reports. Then one plain request ("what time is it") to see that the model answers.
(b) Finding 62 (the update offered by NVDA+Alt+U brought up no install question) cannot be run again until a version
newer than 1.23.4 is released; then VisionClaw's log says where it stops. Then, on the build installed (see "Qwen 4 and later"): ask the owner to open the models window (NVDA+Alt+M), press Look for
newer models (Alt+N) and tell you what the question and the window say. Expected: the question names "new Qwen and Gemma
models of every generation" and 5 lists; no new Qwen or Gemma model; Gemma 4 12B and 31B and their abliterated twins among
the larger models named. Record it in `docs/STATUS.md` and tick the Gemma item of `docs/TESTPLAN.md`. He has since downloaded Qwen3.5 9B abliterated Q4_K_M himself; another model only if he asks for one, and a download
only on his yes. Then the older items below.

**Then**, all on 1.23.4, which holds everything the test builds held (no install needed): "type today's date into the search box" on wikipedia.org (the question must begin
"Today's date is taken from this computer's clock, not from the model", and the date typed is today's, written out);
then the click-test page, then the Gemma models in the models window (NVDA+Alt+M; he was asked for
both on 2026-12-05 and had not reported), then the open items below. Also, in Notepad with text selected, "copy this" (the usual question, then Control+C) and "close this" (a
question that begins "Your request does not name" and names the key the model chose; answer no). Between his reports,
take the next tool off `NOT_YET` (12 left; `window_action` and `drag_item` next). The Gemma measurement (E2B and 26B A4B in Q4_K_M against Qwen3.5 2B and 9B, every set,
`tests/eval_all.py` from a frozen copy) only after his yes to the downloads; nothing about suggestions changes without
his yes. Then the steps below.

1. Read `CLAUDE.md` in full, this file, the section "Next session" and the last section of `docs/STATUS.md`, then
   `docs/skillschain.md` section 9 and `docs/skillschain/09-phases-tests-release.md` (Phase 10).
2. Run `git status` and `git log --oneline -5`. List the other sessions (`ListAgents`) and ask the owner which are still
   working in this folder. Work in `C:\Users\joshk\VisionMate` itself, not a worktree; run nothing that throws away
   uncommitted changes (`git checkout --`, `git reset --hard`, `git stash drop`, `git clean`).
3. Run `python tests/run_all.py` and write the count down. (`tests/test_nvda_stub.py` fails by the clock for about two
   minutes after 09:05 and after 09:20: not yours to look for.) If something fails, find out whether the five
   uncommitted files caused it.
4. **Ask the owner in chat** before building and installing a new build in his NVDA (NVDA asks its own question too).
   Build with `python build.py` from a clean copy. Then walk him through items 1 and 2 above first, one item at a time:
   say exactly what to say or press, wait for what he reports, tick by a real run or list as not run.
5. Fix what breaks, each fix with a test that fails on the old code; rebuild only with his yes. Never install, enable,
   disable or reload an add-on, and never restart NVDA, without asking him first.
6. Then the other open items, as far as he wants (item 3 only on his yes at that moment).
7. **Every change and test build goes to GitHub as it is made** (point 6 of "Releasing" in `CLAUDE.md`). **A real
   release (a new version) only when he asks.** Follow `CLAUDE.md` "Releasing" (bump the version and the changelog, each point saying the
   words to say or the keys to press; `python tools/write_help.py`; `python tools/write_help_html.py`;
   `python tools/update_shipped_guides.py`; `python tools/update_engine.py --fetch`; `python tests/run_all.py`;
   `python build.py`; show him the file list; commit, tag, push, release). Use `gh ... --repo joshknnd1982/visionclaw`
   (gh defaults to the upstream VisionMate here); never push the `visionmate-` tags; stage only your own files.
8. Tick Phase 10 / 7.10 only when its "Done when" line is true (every item ticked by a real run or listed as not run;
   help, README and changelog right; build from a clean copy). Item 3.5 stays open until the older sections are walked
   too, or the owner says otherwise.

## Rules that bite when resuming (the full ones are in `CLAUDE.md`)

- The user is blind and uses NVDA. Everything is keyboard, speech and braille. Tell him what to say or press, in plain
  words, keys as NVDA names them.
- Say what was tested and how. "Compiles" and "tests pass" are not "works in NVDA".
- Nothing of NVDA itself is changed; no C++ touches NVDA. `nvda-source/` (tag `release-2026.3.1`) is for reading only.
- Tests never move the real mouse, type, install, remove or run a changing script.
- Only Python's standard library that NVDA ships may be imported (`tests/test_nvda_stdlib.py`); 1.23.0 and 1.23.1 did not
  load for that reason.
- Several sessions may edit this checkout at once: stage only your own files.
- Write a patch script with the Write tool, never in a shell heredoc (`CLAUDE.md` says so): on 2026-12-05 a heredoc
  wrote a regular expression's backslash-b into a file as a backspace character. Do not use `git stash` either.
- The NVDA add-on store submission was rejected (issue 13093: the README read like a brochure). The documents were
  rewritten on 2026-11-25. NV Access will close the rejected submission and the owner must resubmit, "a while" from
  now. The comment to post is in the memory file `visionclaw-store-resubmission.md`, if the memory still exists. Do not
  resubmit or comment without his word.
- The two wider kinds of native helper are designed in `docs/skillschain/10b-wider-kinds-of-helper.md` and are built only
  after the owner has read it and said yes.

## The prompt to paste into a new session

There are three, one for each line of work. The owner chooses which session he starts. All three are also in
`next_prompt.md`, and are the same there.

**(A) The general way, continued.**

Recommended: Claude Fable 5.2, thinking effort high (never max).

```
Read CLAUDE.md in full, then docs/WHERE-WE-ARE.md, then docs/PLAN-universal.md, then the last section of docs/STATUS.md.
We are making VisionClaw universal: one general loop (look, one small step, check, look again) instead of one feature
at a time. U1 is built and released in 1.23.7 (claw/universal.py, universaltools.py, the tool work_out); it was measured
with Qwen3.5 9B and Qwen4 35B A3B on made-up programs and has never run inside NVDA or in a real program. Do next, in
this order: (1) close the known gaps that docs/PLAN-universal.md lists under "What the measurements showed": let plain
code look ahead into the menus and tabs of a window that certainly only open, so that a model chooses once from the
whole map, and let a wrong page be backed out of; measure each on a sixth set written before it is run, with the
smallest and the largest model on my disk; (2) build U2 of the plan: after every ready-made job, check that what I
asked for is really there and let the loop take over where it is not, and let the loop use VisionClaw's other tools as
steps; (3) then U3: when the general way breaks, offer the remedy that fits the kind of place and make it after my
yes. The newest release is 1.23.9 (all five sizes of Gemma 4, Gemma's own thinking modes, what each model takes in);
1.23.8 before it gave the last six tools their check before a step (CLAUDE.md, "Checked before the step, too"). 1.23.9
is installed in my NVDA since 2026-12-12, and no request has been run on it there yet. In 1.23.9 a Gemma model fails
every form; corrected in 831c26d, which is in test build test-2026-12-12b, installed in my NVDA since 22:34 that day.
Leave the Phase 10 walk-through alone: I do it myself in another session. Download nothing, build nothing and install nothing in my
NVDA without my yes. Run all tests before each commit, commit only your own files, push; a test build goes to GitHub
as a pre-release (CLAUDE.md, Releasing, point 6). At the end, record where we are in docs/WHERE-WE-ARE.md and
docs/PLAN-universal.md, tell me what to do next and give me the next prompt in the chat.
```

**(B) The walk-through inside NVDA, which Josh does himself.**

His choice of 2026-12-12: Claude Opus 5.5, thinking effort extra high.

```
Read CLAUDE.md in full, then docs/WHERE-WE-ARE.md, then the last sections of docs/STATUS.md and docs/PLAN-universal.md.
We are in the Phase 10 walk-through inside NVDA. VisionClaw 1.23.9 is released and installed in my NVDA since
2026-12-12; no request has been run on it yet. Check that my NVDA still has it; ask my yes before installing anything else. First tell me how working a task out step by
step changes what I hear before VisionClaw acts: one yes per task, "not that one", and the setting that turns it off.
Then walk me through these, one at a time, saying what the question or answer should be but never telling me in
advance to answer yes: (1) in Notepad, "turn on word wrap", then "save this as report.txt", then "make the long lines
fold at the edge of this window"; after each, read VisionClaw's log (the lines "universal") and tell me what it did;
(2) the same kind of request in a settings dialog, on a web form, in a store app and in a game; (3) in Notepad with a
line selected, "copy this": the answer should say that the clipboard holds the selected text, with how many words;
(4) the models window (NVDA+Alt+M): every model says "multimodal: ..." or "text only"; then ask "which models do you
use" and "is my model multimodal"; and in VisionClaw's settings the combo box "Gemma 4's own thinking" with its four
choices (test-2026-12-12b is installed, with the fix of 831c26d: a Gemma model can plan there; on 1.23.9 every form fails); (5) removing an app helper by name: first I make one in Notepad ("give this program a hotkey that clicks File"), then
"remove one of your helpers" (the question must begin "Your request does not name"), then "remove the hotkey that
clicks File" (only the usual question); (6) the six checks new in 1.23.8 (docs/TESTPLAN.md, "The last six checks before a step"):
"name this button" without a name, "keep that script" without a name, a hotkey asked for without a key, an add-on
asked for without a name; (7) the other open items of docs/TESTPLAN.md and docs/WHERE-WE-ARE.md.
Download nothing, build nothing and install nothing in my NVDA without my yes. Fix what breaks, each fix with a test
that fails on the old code; before changing claw/universal.py or universaltools.py, look whether another session is
working on them and tell it. Run all tests before each commit, commit only your own files, push; a test build goes to
GitHub as a pre-release (CLAUDE.md, Releasing, point 6). At the end, record where we are in docs/WHERE-WE-ARE.md, tell
me what to do next and give me the next prompt in the chat.
```

**(C) Gemma 4, continued: what today's measurements leave to do.**

Recommended: Claude Fable 5.2, thinking effort high (never max).

```
Read CLAUDE.md in full (above all the rules "Gemma 4 by Google is offered too", "Gemma 4's own thinking is the user's
choice" and "Whether each model is multimodal"), then docs/WHERE-WE-ARE.md and the section "Gemma 4 measured" of
docs/STATUS.md. On 2026-12-12 Gemma 4 E2B, 12B and 26B A4B were measured against Qwen4 35B A3B outside NVDA: the 12B and
26B A4B were as right as Qwen4 on every set and asked me half as often, and a fault was corrected on the way (831c26d:
every form failed for a Gemma model in 1.23.9). The three Gemma models are in my VisionClaw models folder. Do next, in this
order: (1) check that my NVDA still has test build test-2026-12-12b (it has the fix); if not, tell me, and build
nothing without my yes;
(2) run tests/live_speed.py for the three Gemma models and put what it measures into fitcheck.MEASURED, so that the models
window says their real speed here; (3) measure Gemma's thinking modes (off, short, long) on the answer sets with the 12B,
on a frozen copy, and say whether any mode is worth its time; (4) then ask me whether VisionClaw should suggest a Gemma
model, and for which jobs. Download nothing more, build nothing and install nothing in my NVDA without my yes. Run all
tests before each commit, commit only your own files, push; a test build goes to GitHub as a pre-release (CLAUDE.md,
Releasing, point 6). At the end, record where we are in docs/WHERE-WE-ARE.md and docs/STATUS.md, update next_prompt.md,
tell me what to do next and give me the next prompt in the chat.
```

## Keeping this file true

Every session that changes where we are (an item ticked, a build installed, a commit, a release, a phase finished)
updates the sections "In one paragraph", "What is true now" and "The open items" before it ends, and says the date. The
file stays small: it points to `docs/TESTPLAN.md`, `docs/STATUS.md` and `docs/skillschain.md` for detail and never
copies them. Where the file and the git history disagree, correct the file.
