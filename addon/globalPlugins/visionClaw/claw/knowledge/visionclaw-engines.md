# VisionClaw's notes on the Janas engine, on tuning the engine, and on which Qwen 4 fits a computer

Written on 2026-12-21 from VisionClaw's own code (claw/janas.py, claw/bestfit.py, janasupdate.py). These notes are asked only when a question names Janas, LookAtMyQuant, tuning the engine or the best fit for this computer.

## What the Janas engine is

Janas-LLM is a second engine that can run a model on this computer, beside llama.cpp, which runs every model unless you choose otherwise. It keeps the parts of a mixture of experts that are used most in memory and reads the others from the drive. It is free software by Maurizio Cammalleri, under the GNU General Public License, version 3 or later, and it is not part of VisionClaw.

## Who the Janas engine is for

It can help on a computer with about 16 GB of memory, a fast drive and no graphics card of its own. On the computer it was measured on, which has a graphics card, llama.cpp was much faster. It runs mixtures of experts only, such as Qwen4 35B A3B, and it reads text only.

## How to get the Janas engine

Say: get the Janas engine. VisionClaw asks before it goes online and asks again before the download. It checks the file, tests the engine with a model that is here, times it beside llama.cpp and says both times. Your models still run in llama.cpp afterwards.

## How to use the Janas engine, and how to go back to llama.cpp

Say: switch to Janas. VisionClaw asks first and says which model looks at pictures then. To go back, say: use llama.cpp again. The settings have the same choice, called Engine the models run in.

## What happens to pictures while a model runs in Janas

Janas reads no pictures. A question about a picture goes to another model that sees, in llama.cpp. The settings have a list for it, called Model for pictures while the vision model reads text only.

## How to calibrate the Janas engine

Say: calibrate Janas. It measures how your model runs fastest here, which takes about 5 to 15 minutes. VisionClaw asks first, NVDA+Alt+P says how far it is, and NVDA+Alt+X stops it. Without it the model works as it is.

## How to tune the engine for this computer, and what tuning does

Say: tune the engine. VisionClaw tries which settings of its engine are fastest with your model here, in the background, for 5 to 15 minutes, and uses them from then on, for Goose too. It also does this after an update of the engine, and by itself while you are away from the keyboard. Where the computer was busy meanwhile, it keeps nothing and tries again later.

## How to stop the tuning, or use the engine's usual settings again

NVDA+Alt+X stops the tuning. Say: use the engine's usual settings, to go back to them. In the settings, Tune the engine for this computer has the choice Only when I ask, in words.

## How to remove the Janas engine

Say: remove Janas. VisionClaw asks first, deletes the engine and what it kept, and your models run in llama.cpp.

## Which Qwen 4 fits this computer best

Say: set up Qwen 4 for this computer, or press Find the best fit for this computer in the models window, NVDA+Alt+M. A window says what VisionClaw found about your computer and what it suggests, and lists every other choice. Nothing is downloaded until you choose one and answer a question.

## What the LookAtMyQuant builds are

They are two smaller builds of Qwen4 35B A3B, 14.7 and 19.1 GB, quantized with the LookAtMyQuant tool and converted for the Janas engine by its maker. They run in the Janas engine only and read text only. VisionClaw has not measured how good their answers are, so it never suggests them.
