### Fixed
- **An unexpected token-refresh reply no longer makes the plugin look signed out or lose the new refresh token.** A reply with no usable access token now reports the sign-in as expired, and one with an unreadable lifetime still saves the new tokens.
