# Security Policy

## Reporting a vulnerability

Please report security issues privately to **security@sekondbrain.ai** rather
than opening a public issue. We aim to acknowledge within 3 business days.

## Scope notes for this plugin

**Session capture is on by default and opt-out.** Unless you set
`KEMORY_AUTO_CAPTURE=0`, the plugin sends a bounded digest of your own
prompts to the Kemory instance you have configured. Review
[plugin/README.md](plugin/README.md) and [PRIVACY.md](PRIVACY.md) for what
that covers, and set the variable to `0` if you do not want it.

**Redaction is best-effort.** `plugin/scripts/redact.py` strips common secret
shapes from both the session digest and the prompt-recall query (bearer tokens,
the credential in `Authorization: Basic`, `Proxy-Authorization: Basic`,
`Authorization: Token` and `Proxy-Authorization: Token` headers,
`api_key=`/`password=` assignments, including quoted
keys such as `"api_key": "..."`, `sk-` keys (including `sk-ant-` and
`sk-proj-`), `gh*_`, GitHub fine-grained tokens (`github_pat_`), Stripe secret
and restricted keys (`sk_live_`, `rk_live_`, `sk_test_`, `rk_test_`), Google API
keys (`AIza`), GitLab personal access tokens (`glpat-`),
AWS access key ids, `SECRET…KEY=` assignments such as `AWS_SECRET_ACCESS_KEY=`,
`PRIVATE_KEY=`, `ACCESS_KEY=` and `AccountKey=`, upper-case names with a
suffix such as `SECRET_KEY_BASE=`, `DB_PASSWORD_PROD=` and `PASSWORD2=`, the
password in
`scheme://user:pass@host` URLs, the text of XML elements whose names end in
such a keyword, such as `<password>...</password>` or
`<apiToken>...</apiToken>`, and the password in `-u`/`--user user:password`
arguments, including `-U` and `--proxy-user`) before upload, and replaces whole PEM, OpenSSH
and PGP private-key blocks, from the BEGIN line to the END line, and the
private part of PuTTY `.ppk` keys, from the `Private-Lines` header through the
`Private-MAC` line (a `.ppk` file has no BEGIN line). Secrets in JSON nested
inside JSON strings (a pasted log line), where backslash escapes stand for the
quotes and line breaks, are covered too. What is not covered there, and is sent
in clear: more than 32 backslashes in a row before a quote or line break, which
JSON nested more than four further levels can reach; quotes written as
`\u0022`; a password that itself contains a double quote; a secret whose own
`/` is written `\/`; an XML closing tag whose `/` is written `\/`; an escaped
tab or line break (a typed-out `\t` or `\n`) between a scheme word and what
follows it, as in `Bearer\n<token>`, `Authorization:\tBasic <credential>` and
`Basic\t<credential>`; a typed-out `\t` between `-u` and its argument; and a
`<![CDATA[...]]>` section that an escaped line break or tab separates from its
element's opening tag. This is
pattern-matching, not a guarantee — a novel or unusual secret format can pass
through, and so can a URL password that contains an unencoded `/`, `?` or `#`,
a lower-case suffixed name (`db_password_prod:`), a name with more than 6 suffix
parts, and a digit-only value after a suffixed TOKEN name (`TOKEN_PIN_X=123456`).
So can the credential in a Basic or Token `Authorization` header written another
way, such as separate name and value fields
(`{"key": "Authorization", "value": "..."}`, as Postman and HAR exports write
it), Markdown marks around the header name, a prefixed or backtick string
(`f"..."`, `b"..."`), a value on the next line, or a value quoted apart from its
scheme. A Token value with no digit, `=` or inner `:`
also passes through unless an upper-case letter comes somewhere after a
lower-case one: only lower-case letters, only upper-case letters and capitals
first (`ABCdef`) are not caught.
After `-u` and the other flags above, these can pass through too: a key used as
the user name with an empty password (`-u mykey:`), an all-digit pair
(`-u 1234:5678`), a password shaped like a placeholder or variable (`{...}`,
`<...>`, `${...`, `$(...`, `$UPPER_CASE`), and a user name or password with
unusual quoting or backslash escapes.
If you work with sensitive material, leave capture disabled.

**Local state.** The files the plugin writes under `~/.kemory/`, and what each
holds, are listed in the Local files section of [PRIVACY.md](PRIVACY.md).

**Credentials.** The hooks resolve them in this order: `KEMORY_API_KEY`, then
`KEMORY_TOKEN`, then `~/.kemory/credentials-${KEMORY_ENV:-prod}`, then
`~/.kemory/credentials`. `KEMORY_URL` picks the instance and defaults to hosted
Kemory. `/kemory:login` writes `~/.kemory/credentials-<env>`, and the hooks
rewrite the credential file they read when they refresh an expired OAuth token.
The file holds an access token and a refresh token, is replaced atomically with
mode 0600, and is never logged or sent anywhere except in the refresh request
to the identity provider named in the file. The plugin refuses to send
credentials to a URL that is not `http://` or `https://`.
