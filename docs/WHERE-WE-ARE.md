# Where we are (pick-up file for a new Claude session)

Written 2026-12-03 by the session that made it. **Read this after `CLAUDE.md`, before anything else.** It exists so
that a new session, with no memory of the old ones, knows which phase and session we are in and what to do first.
It is a snapshot: where it disagrees with `git log` or the files it names, the files win, and the next session
corrects this file (see "Keeping this file true" at the end).

## In one paragraph

VisionClaw (NVDA add-on, owner Josh Kennedy, GitHub `joshknnd1982/visionclaw`) is at **version 1.23.2**, pushed and
released (GitHub "Latest", 2026-12-01). The big plan in `docs/skillschain.md` has Phases 0 to 9 done and built; the
last one, **Phase 10 ("inside NVDA with the owner, then the release"), is half done**: the release part was made early,
at the owner's word, as 1.23.0 to 1.23.2, while the walk-through inside NVDA is still going and has open and failed
items. **We are in the Phase 10 walk-through session, continuing.** Phase 10 is called 7.10 in `CLAUDE.md`, and the
older item **3.5 ("Test inside NVDA")** is the same job for the older features. Neither is ticked, and the project
must never be called complete while they are open.

## The two numbering systems

- `CLAUDE.md`, "Phases and sessions": Phases 1 to 7 as a checklist (items such as 3.5, 3.74, 4.2, 5.2, 7.10).
- `docs/skillschain.md` section 5: the plan's own Phases 0 to 10. Its Phase N is `CLAUDE.md` item 7.N.
  Both say the same thing about where we are: Phase 10 / 7.10 is the only plan phase not ticked.

Open in `CLAUDE.md` besides 7.10 and 3.5: 3.74 (learn a window; built, not ticked), 4.2, 5.2, 5.3, 6.1 (CUDA),
6.3 (SmallClaw bridge), 6.4 (translations, store submission).

## What is true now (checked 2026-12-03)

- Git: branch `main`, equal to `origin/main` at `6b4b1f7` ("VisionClaw 1.23.2: loads in NVDA again (no symtable)").
  Tags `v1.23.0`, `v1.23.1`, `v1.23.2` are pushed; releases exist for all three. `addon/manifest.ini` says 1.23.2.
- **Uncommitted work in the working folder** (five files; the fixes of the owner's Pinball Star walk-through on
  2026-12-01, found after build 18 and not in any release):
  - `claw/landing.py`: a window that has the focus itself is named once ("You are in the window "Pinball Star" of
    pinball.", not twice).
  - `claw/windowlearn.py`: `partSaid`, a part whose name was read nowhere is said as "a button whose name could not be
    read", not as "button." with nothing after it.
  - `tests/test_placing.py`, `tests/test_windowlearn.py`: a case for each, written to fail on the old code.
  - `docs/TESTPLAN.md`: the rerun of that item written down.
  Not checked by this session: that `python tests/run_all.py` passes with them. Run it before committing.
- Not fixed on purpose, written in `docs/TESTPLAN.md`: the question to the model still gives the overlay's "edit field"
  marks as "Words read in it by plain code"; changing it changes what a model reads and needs measuring first.
- `docs/STATUS.md` is long (about 6,850 lines) and its **head is stale** ("Updated 2026-11-23, version 1.22.0"). Its
  newest sections are at the end (the last is "VisionClaw did not load in NVDA: symtable (1.23.2, 2026-12-01)"); its
  section "Next session" (around line 5521) still describes the state before the release.
- The walk-through plan is `docs/TESTPLAN.md`. From its heading "Phase 10 of the plan" to the end: 40 items ticked and
  12 open (a count of `- [x]` and `- [ ]` lines on 2026-12-03). The sections before it, for the older features
  (about 520 items by the same count), have mostly not been walked item by item: that is item 3.5.

## The open items of the Phase 10 walk-through (each is a line `- [ ]` in `docs/TESTPLAN.md`)

Failed inside NVDA, fixed in the code since, **to be run again on a new build** (the owner's yes first):

1. A choice in a combo box by its name ("set the encoding to UTF-16 LE in this program", Notepad's Save as). Failed twice
   on 2026-11-25 and 2026-12-01; the fix for the 2026-12-01 failure (the focus is on an item of the box's drop-down
   list) has not been run in NVDA.
2. A dialog whose pages are a list or tree of categories (NVDA's own settings): "go to the Privacy and Security page" and
   "turn on font name in this program". Failed on build 18 on 2026-12-01; findings 53 and 54 were fixed the same day and
   not run again.

Not run yet:

3. The real Microsoft Coreutils install and its removal: only if the owner says yes at that moment; he answers
   Windows' own question himself.
4. A habit learned by itself (the same answer three times on two days).
5. A model too heavy for this computer: the facts and the question.
6. A skill with steps runs them only when the words ask for the thing itself.
7. The portable copy: the one-file copy with progress and Cancel, and the copy into a portable NVDA.
8. A size combo box on a shopping page ("choose the Large size").
9. In Notepad: "what's in the File menu", "read me the Edit menu".
10. A PowerShell request that needs the model for hard cases (Qwen3 14B is not on the owner's disk).
11. Two different models disagreeing about a request (not run by the owner's choice: it needs a measurement first; his
    NVDA has VisionClaw pick one model for both jobs).

Read each item's own text in `docs/TESTPLAN.md` for what to say or press; do not work from this list alone.

## What the next session does, in this order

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
7. **Release only when he asks.** Follow `CLAUDE.md` "Releasing" (bump the version and the changelog, each point saying the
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
- The NVDA add-on store submission was rejected (issue 13093: the README read like a brochure). The documents were
  rewritten on 2026-11-25. NV Access will close the rejected submission and the owner must resubmit, "a while" from
  now. The comment to post is in the memory file `visionclaw-store-resubmission.md`, if the memory still exists. Do not
  resubmit or comment without his word.
- The two wider kinds of native helper are designed in `docs/skillschain/10b-wider-kinds-of-helper.md` and are built only
  after the owner has read it and said yes.

## The prompt to paste into a new session

Choose the model **Claude Fable 5.2** with thinking effort **high** (Claude Opus 5.5 at high if Fable is not to be had).
Never max effort. Open the session in the folder `C:\Users\joshk\VisionMate`, not a worktree.

> Read C:\Users\joshk\VisionMate\CLAUDE.md in full, then C:\Users\joshk\VisionMate\docs\WHERE-WE-ARE.md, then do what
> "What the next session does" in that file says. Check the state with git before you trust the file. Ask me before you
> build or install anything in my NVDA, before every item you have me try, and before any commit, push or release. At the
> end tell me what you found, update docs\WHERE-WE-ARE.md, and print the next prompt whole in the chat, with a
> recommended Claude model and thinking effort, never max.

## Keeping this file true

Every session that changes where we are (an item ticked, a build installed, a commit, a release, a phase finished)
updates the sections "In one paragraph", "What is true now" and "The open items" before it ends, and says the date. The
file stays small: it points to `docs/TESTPLAN.md`, `docs/STATUS.md` and `docs/skillschain.md` for detail and never
copies them. Where the file and the git history disagree, correct the file.
