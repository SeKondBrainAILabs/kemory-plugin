### Fixed
- **An unexpected token-refresh reply no longer makes the plugin look signed out or lose the new refresh token.** A reply with no usable access token now reports the sign-in as expired, and one with an unreadable lifetime still saves the new tokens.
- **A credential folder that cannot be written to no longer makes the plugin look signed out.** The refreshed sign-in could not be saved, and the hooks then found no credential at all. They now use the refreshed token for that run.
