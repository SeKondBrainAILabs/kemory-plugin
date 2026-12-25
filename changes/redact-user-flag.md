### Fixed
- **Passwords in `-u user:password` arguments are now redacted.** The password after `-u`, `-U`, `--user` or `--proxy-user` is replaced before the recall query or the session digest is sent. Text after a colon in other commands' `-u` values, such as `docker exec -u node:node`, is replaced too.
