### Fixed
- **Secrets held in XML elements such as `<password>...</password>` are now redacted.** Before this release, a password or token pasted this way (as in a Maven `settings.xml`) was sent to your Kemory instance in clear in session digests and recall searches: rotate any such secret you pasted.
