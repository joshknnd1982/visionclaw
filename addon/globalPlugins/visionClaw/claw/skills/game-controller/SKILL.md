---
name: Work the computer with a game controller
description: For a connected game controller: controller mode works the mouse pointer with it, and its buttons can be hotkeys.
when: controller, game controller, gamepad, joystick, xbox controller, controller mode, left stick, right stick, left trigger, right trigger, bumper, shoulder button, d-pad
uses: controller_info, controller_mode, make_hotkey, explain_keys, nvda_question, keyboard_mouse, turn_view
log: errors
lands: told
type: accessibility
---

Controller mode is turned on with NVDA+alt+j, or by holding the controller's View and Menu buttons together for a second. The left stick moves the mouse pointer, slowly or fast by how far it is pushed. A clicks, B right-clicks, X double-clicks, Y says what is under the pointer. The right trigger is the mouse button for as long as it is pulled; the left trigger presses like a pen, as hard as it is pulled. The Menu button says all of it. Call buttons by the names on the controller.
