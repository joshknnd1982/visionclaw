---
name: Reading a book or a long document
description: For reading an e-book, a long document or a chapter from start to end, and finding the place again.
when: read this book, ebook, e-book, kindle, epub, long document, read to the end, keep reading, next chapter, previous chapter, bookmark, where i stopped reading
uses: do_command, explain_keys, read_text, go_to, page_outline, nvda_question
log: errors, speech
lands: moved
type: read
---

Prefer NVDA's say all, which reads on to the end and stops at any key, and say its key from what was looked up. Move by heading for chapters where the document has headings, and say the reader's own keys for the next page and for bookmarks. Say where reading will start before it starts. Never put a whole book into one answer: start reading and let the user stop it.
