# The next prompt

Written on 2026-12-12 in the evening by the session "Gemma 4 models and thinking modes", which added Gemma 4 12B and 31B,
the setting "Gemma 4's own thinking" and what each model takes in, released them in 1.23.9 and, at Josh's word, installed
1.23.9 in his NVDA. It takes the place of the prompts the session "Visionclaw universal agent capabilities" left here that
afternoon; prompts (A) and (B) are theirs, brought up to 1.23.9. Where this file disagrees with `docs/WHERE-WE-ARE.md`,
that file wins; a session that changes where we are updates both.

There are three prompts, one for each line of work. Josh chooses which session he starts.

## (A) The general way, continued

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
is installed in my NVDA since 2026-12-12, and no request has been run on it there yet.
Leave the Phase 10 walk-through alone: I do it myself in another session. Download nothing, build nothing and install nothing in my
NVDA without my yes. Run all tests before each commit, commit only your own files, push; a test build goes to GitHub
as a pre-release (CLAUDE.md, Releasing, point 6). At the end, record where we are in docs/WHERE-WE-ARE.md and
docs/PLAN-universal.md, tell me what to do next and give me the next prompt in the chat.
```

## (B) The walk-through inside NVDA, which Josh does himself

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
choices; (5) removing an app helper by name: first I make one in Notepad ("give this program a hotkey that clicks File"), then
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

## (C) Gemma 4 measured: its thinking modes and what it takes in, with a real model

Recommended: Claude Fable 5.2, thinking effort high (never max).

```
Read CLAUDE.md in full (above all the rules "Every Gemma 4 model Google publishes is offered", "Gemma 4's own thinking is
the user's choice" and "Whether each model is multimodal"), then docs/WHERE-WE-ARE.md and the last section of
docs/STATUS.md. VisionClaw 1.23.9 offers all five sizes of Gemma 4 (E2B, E4B, 12B, 26B A4B, 31B), has the setting
"Gemma 4's own thinking" (follow, off, short, long) and says for each model whether it is multimodal, checked in the head
of its projector file; none of it has met a real Gemma model. First search Hugging Face again for Gemma 4 models that
are not in the catalog, as the rule says, and tell me what you found. Then ask my yes before downloading anything: I
would like the smallest and the largest Gemma 4 that fit my computer measured. With my yes, measure outside NVDA:
whether llama.cpp b13030 hands Gemma's thoughts over apart (reasoning_content) or VisionClaw's ThoughtFilter has to take
them out; how much slower each thinking mode makes an answer; whether the routing and answer sets get better or worse
with thinking on (tests/eval_all.py, on a frozen copy); and whether "which models do you use" reads the projector file
right. Say what was not measured. Download nothing, build nothing and install nothing in my NVDA without my yes. Run all
tests before each commit, commit only your own files, push; a test build goes to GitHub as a pre-release (CLAUDE.md,
Releasing, point 6). At the end, record where we are in docs/WHERE-WE-ARE.md and docs/STATUS.md, update next_prompt.md,
tell me what to do next and give me the next prompt in the chat.
```
