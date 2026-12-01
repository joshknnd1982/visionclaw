---
name: A web page control built from plain parts
description: For menus, drop-downs, tabs, sliders, carousels and buttons on a web page that look like controls but tell NVDA nothing or take no keys.
when: custom dropdown, custom drop-down, custom menu, clickable div, fake button, not a real button, does not open with enter, doesn't open with enter, arrow keys do nothing, cannot expand, can't expand, carousel, accordion, tabs do not work, tabs don't work, slider on the page
uses: check_access, fix_access, add_fix, explore_page, click, page_outline
log: errors, objects
lands: told
type: accessibility
app type: browser
---

Inspect the page first: the inspection says what the page's code tells NVDA about each part. Try the page's own keys in focus mode, NVDA+space, before the mouse. Prefer a lasting fix for the website: a name for a part, a key that presses it, a key that jumps to it, a key that reads it. Hang a fix only on what the page's code keeps the same. Press nothing that buys, sends or deletes unless the user asked. Say what each fix does and its key.
