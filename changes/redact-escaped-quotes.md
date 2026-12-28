### Fixed
- **A quoted password, passphrase or token that contains an escaped quote is redacted in full.**
  The part after the quote (`{"password": "ab\"cdef..."}`), and sometimes the whole
  value, was sent with session captures and prompt-recall searches. If you pasted such
  a value into a prompt before this release, change that password or token. The Cursor
  plugin is not covered: it captures through the Kemory CLI, which has its own redaction.
