### Fixed
- **Passphrases and `PASS` variables such as `DB_PASS=` and `SMTP_PASS=` are now redacted.** Their values were sent in clear in session digests and recall searches, so change any such value you pasted before this release. The Cursor plugin is not covered: it captures through the Kemory CLI, which has its own redaction.
