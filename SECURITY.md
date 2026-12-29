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
suffix such as `SECRET_KEY_BASE=`, `DB_PASSWORD_PROD=` and `PASSWORD2=`,
passphrase assignments, including an unquoted phrase of several words,
upper-case `PASS` names such as `DB_PASS=`, `SMTP_PASS2=` and `PASS=` (but not
names ending in `BYPASS` or `COMPASS`, or `XPASS`), the
password in
`scheme://user:pass@host` URLs, the text of XML elements whose names end in
such a keyword, such as `<password>...</password>` or
`<apiToken>...</apiToken>`, and the password in `-u`/`--user user:password`
arguments, including `-U` and `--proxy-user`) before upload, and replaces whole PEM, OpenSSH
and PGP private-key blocks, from the BEGIN line to the END line, and the
private part of PuTTY `.ppk` keys, from the `Private-Lines` header through the
`Private-MAC` line (a `.ppk` file has no BEGIN line). Go `:=` declarations of
the names above are covered, including a literal in `[]byte(...)`,
`[]rune(...)` or `string(...)` and a one-line backtick string. What is not
covered after `:=`, and can be sent in full: a literal wrapped in any other call
(`token := aws.String("...")`) or in plain parentheses (`password := ("...")`),
a string joined to another (`"abc" + "..."`, where the joined part stays in
clear, as it does after `=`), several names declared at once
(`user, password := "admin", "..."`), and a backtick string that spans lines or
is longer than 256 characters; with no space after `:=`, also a backtick string
that starts with a character such as `!` or `*` and holds a space, comma, quote,
`;` or `}`. After `=` or `:`, a backtick string that holds a space, comma,
quote, `;` or `}` can be sent in full too, and so can a literal inside a
conversion or call (`password = []byte("...")`). Secrets in JSON nested
inside JSON strings (a pasted log line), where backslash escapes stand for the
quotes and line breaks, are covered too. A quoted value that itself contains a
double quote (written `\"`) is covered in plain JSON and in JSON inside one
string. What is not covered there, and is sent
in clear: more than 32 backslashes in a row before a quote or line break, which
JSON nested more than four further levels can reach; quotes written as
`\u0022`; the rest of such a value, from its double quote on, in JSON two or more
strings deep, where a quoted part of the log message counts as one
(`{"log": "body=\"{...}\""}`); a secret whose own `/` is written `\/`; an escaped
tab or line break (a typed-out `\t` or `\n`) between a scheme word and what
follows it, as in `Bearer\n<token>`, `Authorization:\tBasic <credential>` and
`Basic\t<credential>`; and a typed-out `\t` between `-u` and its argument. This is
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
unusual quoting or backslash escapes, such as a double quote inside a
double-quoted `user:password` when the command is in a JSON string.
For passphrases and `PASS` names, these can pass through: lower- and mixed-case
`PASS` names (`db_pass`, `dbPass`) and a passphrase name with a lower-case
suffix (`passphrase_prod`); an unquoted `PASS:` key, and a quoted `"PASS":` key
with an unquoted value; an unquoted passphrase from its first `,`, `;`, `}` or
unpaired `"` on, and all of it when fewer than 6 characters come before that;
and a value that does not directly follow the name and `:`, `=`, `=>` or `:=`
(`--passphrase <value>`, `ENV DB_PASS <value>`,
`os.environ["DB_PASS"] = "<value>"`, `define('DB_PASS', '<value>')`,
`Enter pass phrase for server.key: <value>`, or a Kubernetes name/value pair).
They are also not covered as XML elements (`<passphrase>...</passphrase>`), and
only partly in nested JSON: a key or quoted value two or more JSON strings deep,
or a typed-out `\n` or `\t` between the name and the value, can pass through.
For every other name, an unquoted value can pass through from its first space,
`,`, `;`, `}` or quote on, and all of it when fewer than 6 characters come
before that (`DB_PASS=p@s,sw0rd123`).

The first line of a YAML block value (`password: |` or `>` above an indented
line) is replaced whole, spaces and punctuation included, for the names above,
`PASS:` too, also inside JSON strings; the limits above on unquoted values do not
apply to that line. What is not covered, and can be sent in clear: the later
lines of the block, and all of it when the first line has fewer than 6
characters; a tag or anchor before the marker (`!!str |`, `&pw |`); a prefix
before the value (a diff's `+`, a quoted reply's `>`, a line number); the marker
on its own line under the name; a marker comment over 256 characters, more than 8
blank lines, or more spaces than the pattern allows (16 before `:`, 64 before or
after the marker, 256 of indent or on a blank line); and a line break that is a
lone CR. In JSON text these are not covered either: an escaped tab next to the
marker or on a blank line under it; a value line indented with a tab; a marker
comment holding a typed `\n` or `\r`, or
ending in a backslash when the line break is CRLF or a blank line follows; a line
break written `\u000a`; quotes around the name written `\u0022` or `\u0027`; a
6-character first line with two backslashes in a row; in a single-quoted string,
the rest of the value from a raw `"` on; five strings deep, the rest of a value
from three backslashes in a row on (six deep, from two); and anything seven or
more strings deep.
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
