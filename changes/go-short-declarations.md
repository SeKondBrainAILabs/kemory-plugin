### Fixed
- **Values assigned with Go's `:=`, such as `password := "..."`, are now redacted.** They were sent in clear in the session digest and the recall search, so change any credential you pasted that way before this release. SECURITY.md lists the shapes that can still be sent.
