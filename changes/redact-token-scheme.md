### Fixed
- **The value in an `Authorization: Token` header is now redacted, as used by Django REST Framework and GitHub's classic tokens.** It was sent in clear in session digests and recall searches, so rotate any such token you pasted before this release. The Cursor plugin redacts through the Kemory CLI, which this release does not change.
