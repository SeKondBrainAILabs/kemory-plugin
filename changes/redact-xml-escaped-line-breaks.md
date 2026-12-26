### Fixed
- **Passwords in XML elements are now redacted when the XML was pasted inside a JSON string.** Before this release, a typed-out `\n` or `\t` in the tags or around a CDATA section, or a closing tag written `<\/password>` in nested JSON, let the password reach your Kemory instance in clear in session digests and recall searches: change any password you pasted this way.
