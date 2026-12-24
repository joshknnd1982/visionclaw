# Web pages

- Style and script stand in the page's own file. Load nothing from another address, also no fonts or libraries: the page has to work without the internet.
- Single letters are no keys for a page: the screen reader keeps them for itself while the page is read. Give everything a button.
- After a button, put the result into the element with role="status", which is in the page from the start and empty at first.
- What the page keeps goes into localStorage as JSON, read inside a try.
- A button inside a form has type="button" unless it sends the form.
