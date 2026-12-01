# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the orchestration policy: how much each model may think and write, and how hard to try, chosen
# for each request from what kind of request it is and from the user's reasoning setting.
# The context size itself is chosen per model call, in llm.py, from the length of that call.
# No NVDA dependencies.

import collections

from .catalog import CODER, VISION
from .llm import HIGH, LEVELS, LOW, MEDIUM, OFF

AUTO = "auto"
REASONING_CHOICES = (AUTO,) + LEVELS
SIMPLE, MODERATE, COMPLEX = "simple", "moderate", "complex"

# Who does what. The vision model is the general-purpose one, so it plans and fills in tool forms; the coder
# model reviews the plan, gives hints when a step is stuck, checks the result, and writes all code.
LEAD, OTHER = VISION, CODER
ROLE_NAMES = {VISION: "vision model", CODER: "coder model"}

Params = collections.namedtuple("Params", (
	"reasoning",     # off, low, medium, high
	"maxSteps",      # most steps in a plan
	"planTokens",    # most tokens for writing a plan
	"formTokens",    # most tokens for filling in one tool form
	"answerTokens",  # most tokens for the final answer
	"codeTokens",    # most tokens for a generated add-on
	"retries",       # tries to fix a failed step before asking for help
	"replans",       # times the rest of the plan may be rewritten after looking
	"codeRepairs",   # tries to fix generated code that fails its checks
	"codeReviews",   # times the other model reviews generated code
	"verify",        # whether the other model checks the result at the end
	"oneByOne",      # ask for one field at a time and answer with quotes: for the very smallest models
	"oneModel",      # one model does both jobs: nothing is called an agreement between two models
	"maxRounds",     # most rounds one tool may go through by itself, each fed what the round before found
	"maxLinks",      # most links in a chain of skills
	"chain",         # the plan is a chain of skills: it may have more steps than a plan of this level has otherwise
))
# How many rounds and links at most, where nothing else says: the plan's first numbers (docs/skillschain.md), for
# what is built on them later. Nothing uses them yet.
MAX_ROUNDS = 6
MAX_LINKS = 10
# A chain's plan: a few steps for each link, whatever the level of the request.
CHAIN_STEPS = 2 * MAX_LINKS
Params.__new__.__defaults__ = (False, False, MAX_ROUNDS, MAX_LINKS, False)
STEPWISE_CHOICES = (AUTO, "always", "never")


def roleName(role, oneModel=False):
	"""What a model is called when the user is told about it. When one model does both jobs it is "the model":
	"the vision model" and "the coder model" would sound like two."""
	return "model" if oneModel else ROLE_NAMES[role]


def isOneModel(runtime):
	"""Whether this runtime has one model doing both jobs. A runtime that cannot say has two."""
	try:
		return bool(runtime.oneModel())
	except Exception:
		return False


def stepwise(choice, entry):
	"""Whether the model that fills in the forms is asked one small question at a time. choice: the user's
	setting; Automatic means: for a very small model. entry: that model's entry in the catalog."""
	if choice == "always":
		return True
	if choice == "never":
		return False
	return bool(entry) and entry.get("suggest") is False

# A small model's choice among a few answers is asked of it more than once, and the answer most of them gave is
# taken (llm.LLM.json): one greedy answer, the rest written with a little chance in them. Only forms with one field
# whose answers are fixed (a choice of recipe, an id, on or off) are voted on. VOTING turns it off for measuring
# (tests/eval_votes.py). Measured on 2026-11-19 on the AMD Radeon 780M, choosing the job with Qwen2.5 Coder 1.5B as
# the second model: Qwen3.5 2B, set 1, 130 of 137 right with or without, request for request, 33 percent slower; set 3,
# 59 of 65 right and 1 question to the user instead of 58 and 2, 40 percent slower; Qwen3.5 0.8B with five answers,
# set 3, 56 of 65 either way, 75 percent slower. So the smallest models give three answers too, as the fourth and
# fifth changed nothing. Choosing the job is mostly decided by plain code; forms filled in by a small model were not
# measured.
VOTING = True
VOTES_SMALL = 3     # a small model that is suggested (catalog "small")
VOTES_TINY = 3      # a model that is never suggested (catalog "suggest": False)


def votes(entry):
	"""How many answers a model gives to one choice: 1 for a model that is not small."""
	if not VOTING or not entry:
		return 1
	if entry.get("suggest") is False:
		return VOTES_TINY
	return VOTES_SMALL if entry.get("small") else 1


_AUTO_LEVEL = {SIMPLE: OFF, MODERATE: LOW, COMPLEX: MEDIUM}
_BY_LEVEL = {
	#        plan form answer code retries replans repairs reviews verify
	OFF:    (380, 180, 220, 1000, 1, 0, 2, 0, False),
	LOW:    (480, 220, 280, 1300, 2, 1, 2, 1, True),
	MEDIUM: (640, 280, 380, 1700, 2, 2, 3, 1, True),
	HIGH:   (860, 340, 520, 2300, 3, 2, 4, 2, True),
}
_MAX_STEPS = {SIMPLE: 4, MODERATE: 6, COMPLEX: 8}


def level(triage, userReasoning=AUTO):
	"""The reasoning level for a request. The user's choice wins; otherwise harder requests get more."""
	if userReasoning in LEVELS:
		return userReasoning
	chosen = _AUTO_LEVEL.get(triage.get("complexity"), LOW)
	if triage.get("needs_code") and chosen != HIGH:
		chosen = LEVELS[LEVELS.index(chosen) + 1]  # code is where small models need the most care
	return chosen


def select(triage, userReasoning=AUTO):
	"""The limits for a request. triage: {"complexity", "needs_code"}, and "chain" where the plan is a chain of
	skills, which may have more steps; every other limit is that of its level, chain or not."""
	chosen = level(triage, userReasoning)
	plan, form, answer, code, retries, replans, repairs, reviews, verify = _BY_LEVEL[chosen]
	steps = _MAX_STEPS.get(triage.get("complexity"), 6)
	chain = bool(triage.get("chain"))
	return Params(
		chosen, max(steps, CHAIN_STEPS) if chain else steps, plan, form, answer, code, retries, replans, repairs,
		reviews, verify, chain=chain,
	)


__all__ = ["AUTO", "REASONING_CHOICES", "STEPWISE_CHOICES", "stepwise", "votes", "VOTING", "LEAD", "OTHER", "ROLE_NAMES", "roleName", "isOneModel", "Params", "level", "select",
	"SIMPLE", "MODERATE", "COMPLEX", "OFF", "LOW", "MEDIUM", "HIGH", "MAX_ROUNDS", "MAX_LINKS", "CHAIN_STEPS"]
