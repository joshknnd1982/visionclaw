---
name: Choosing a model
description: For which of VisionClaw's models fits what the user wants to do, and whether to switch: VisionClaw suggests, from this computer, what was measured and how requests went here, and the user decides, or lets VisionClaw pick for each request.
when: which model, what model should, switch model, smaller model, bigger model, larger model, faster model, different model, best model, model for, recommend a model, suggest a model, q4_k_m, q6_k, which quant, pick the model, picks the model, which model does each job
uses: model_advice, visionclaw_models
log: errors
lands: stay
type: tools
---

Suggest; switch no model yourself. If the user let VisionClaw pick the model for each job, say so, what it picked last and why, and that the setting Which model does each job brings back their own choice. Else say which model fits what the user wants on this computer, then why in a few words: the graphics card, what was measured and when, how requests went here. Say what was not measured, and praise nothing beyond it. End with the models window, NVDA+Alt+M, which asks before any download or removal.
