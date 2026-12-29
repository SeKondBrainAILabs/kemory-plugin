"""Secret redaction for anything a Kemory hook sends off this machine.

One copy, imported by both hooks that egress text: capture.py (session
digests) and prompt_recall.py (the search query, which is the user's raw
prompt). Two copies of a security regex drift, and the drift is silent.

Import with the script directory on sys.path:

    sys.path.insert(0, os.environ["KEMORY_SCRIPT_DIR"])
    from redact import redact
"""

import re

# Redaction must not eat ordinary prose: developer conversations say "token"
# and "secret" constantly, so a keyword only redacts when it is followed by an
# actual assignment and a value long enough to be a credential. The key may be
# quoted (JSON, YAML, a Python dict), and JSON-escaped text puts a backslash
# before each quote. Names that end in "key" are matched too: SECRET...KEY (up to
# 24 characters between, so AWS_SECRET_ACCESS_KEY and JWT_SECRET_SIGNING_KEY),
# PRIVATE_KEY, ACCESS_KEY and ACCOUNT_KEY (an Azure AccountKey=). `secret` alone
# still needs the assignment, so "the secret key is stored in vault" is prose.
# The assignment is ':', '=' or '=>' (PHP arrays, Ruby hashes, Perl's fat
# comma). A JavaScript arrow function whose parameter is a keyword
# (`token => token.trim()`) is redacted too: a missed password is worse.
# Go's ':=' is not one of SECRET's separators: DECLARED, further down, takes it.
_KEYWORD = (
    r'(?:api[_-]?key|api[_-]?token|access[_-]?token|auth[_-]?token|token'
    r'|secret[a-z0-9_-]{0,24}?key|private[_-]?key|access[_-]?key|account[_-]?key'
    r'|secret|password|passwd|pwd)'
)
SECRET = re.compile(
    r'(?i)(' + _KEYWORD + r'\\?["\']?\s*[:=]>?\s*\\?'
    r'(?:"[^"\n]{6,256}"|\'[^\'\n]{6,256}\'|["\']?[^\s"\',;}]{6,})'
    r'|sk-[A-Za-z0-9]{16,}|gh[pousr]_[A-Za-z0-9]{20,}'
    r'|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,}'
    r'|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,})'
)

# A bearer token, in the RFC 6750 alphabet: word characters, '.', '~', '+', '/',
# '-' and '=' padding (standard base64 has '+', '/' and '='). This is its own
# pattern, unioned in redact(), and not a branch of SECRET: with '/' and '=' in
# its class, a branch starting at "Bearer" wins the leftmost match, stops at a
# ':' inside a later value and leaks the rest ('Bearer abcdefgh/token=se:cretvalue'
# became '[REDACTED]:cretvalue'). The class is one run after a fixed literal, so
# the scan is linear and the {8,} stays unbounded: a cap would leak the tail of a
# longer token.
BEARER = re.compile(r'(?i)bearer\s+[\w.~+/=-]{8,}')

# A private key is secret in its body, not its header, so this takes the whole
# block, BEGIN line to END line (PEM, OpenSSH and PGP). It runs as its own pass
# before SECRET: inside SECRET, a keyword such as `password=` starts earlier in
# the text than the BEGIN line, wins the leftmost match and eats only
# "-----BEGIN".
# The lazy scan is capped at 16 KB per BEGIN (a 4096-bit RSA key is about 3.3 KB)
# so a prompt full of unterminated headers cannot stall the synchronous
# prompt-recall hook. With no END line (a truncated paste) it takes the base64
# runs and PEM/PGP header lines that follow, separated by whitespace or a literal
# backslash-r/n from a JSON-escaped key (up to 32 backslashes, see _DEEP_SEP),
# and stops at anything else. The header names are listed on purpose: a general
# `Name:` would eat ordinary lines.
KEY = re.compile(
    r'(?i)-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----'
    r'(?:[\s\S]{0,16384}?-----END [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----'
    r'|(?:(?:\s|\\{1,32}[rn])+(?:[A-Za-z0-9+/=]{16,}'
    r'|(?:Proc-Type|DEK-Info|Version|Comment|Hash|Charset):[^\n]*))*)'
)

# A PuTTY .ppk file has no BEGIN line and its secret is the Private-Lines body.
# The file states the body's length, so this pass takes the header, the next N
# lines whatever their prefix (indent, '> ', '- ', '// ', line numbers), and the
# Private-MAC (Private-Hash in v1) line if it follows. A line break is CR, LF,
# CRLF or a backslash-r/n escaped with up to 32 backslashes (JSON nested in
# JSON, see _DEEP_SEP). Up to 8 blank lines (spaces or tabs only) after a break
# are part of it, so a double-spaced paste does not spend the count on blank
# lines and leave the last body lines and the MAC in clear. The public lines,
# Comment and Argon2 headers are not secret and stay.
# Each search starts where the last stopped, so every character is scanned once
# and a prompt full of headers cannot stall the synchronous recall hook.
# Limits:
# - a header that is missing or states fewer lines than the body leaks the rest;
# - lines joined by anything else (such as <br>) are one line;
# - a blank line that holds a prefix ('>' in a quoted reply) is a line;
# - a paste cut off mid-body, or prose saying 'Private-Lines: N', loses the rest
#   of that line and the next N lines (or the rest of the text).
_PPK_EOL = r'(?:\r?\n|(?:\\{1,32}r)?\\{1,32}n|\\{1,32}r|\r)'
_PPK_BREAKS = _PPK_EOL + r'(?:[ \t]{0,64}' + _PPK_EOL + r'){0,8}'
PPK_HEADER = re.compile(r'(?i)Private-Lines:[ \t]*(\d{1,3})\b')
PPK_BREAK = re.compile(_PPK_BREAKS)
PPK_MAC = re.compile(
    r'(?i)' + _PPK_BREAKS + r'[^\r\n]{0,64}?Private-(?:MAC|Hash):[ \t]*[0-9a-f]{0,128}'
)

# The end of an escape: \n, \r, \t or \uXXXX from JSON, or a percent-escape
# (%3D, %3d). Its last character can be a letter, so \b or (?<![a-z]) alone
# refuses a name that follows it.
_AFTER_ESCAPE = r'(?<=\\[nrt])|(?<=\\u[0-9A-Fa-f]{4})|(?<=%[0-9A-Fa-f]{2})'

# Anthropic and OpenAI project and service keys have dashes and underscores
# after sk-, where SECRET's sk- branch stops. This is its own pattern and
# redact() takes the union of both patterns' matches: as a branch inside
# SECRET it won the leftmost match and swallowed a following password=/token=,
# JWT or PEM header, leaking the value. The \b keeps words like task-... and
# disk-... from matching; the key still matches right after an escape.
SK_DASHED = re.compile(r'(?i)(?:\b|' + _AFTER_ESCAPE + r')sk-[A-Za-z0-9_-]{16,}')

# Vendor key shapes with a fixed prefix. Each is its own pattern, unioned in
# redact(), and not a branch of SECRET: SECRET is case-insensitive, and a branch
# there wins the leftmost match and swallows a following password=/token=
# value (see SK_DASHED). All four are case-sensitive: the vendors issue these
# prefixes in this case only, so matching any case catches no real key and would
# redact long glued uppercase constants such as RK_LIVE_ followed by 20+ letters.
#
# A GitHub fine-grained personal access token. The two length rules keep
# GITHUB_PAT_... names and github_pat_expiry_warning_threshold out.
GITHUB_PAT = re.compile(r'github_pat_[A-Za-z0-9]{16,}_[A-Za-z0-9]{32,}')

# A Stripe secret or restricted key, live or test. No lowercase letter may sit
# right before it, so risk_test_... and task_test_... identifiers stay. The key
# still matches right after an escape (see _AFTER_ESCAPE).
STRIPE_KEY = re.compile(
    r'(?:(?<![a-z])|' + _AFTER_ESCAPE + r')'
    r'[sr]k_(?:live|test)_[A-Za-z0-9]{20,}'
)

# A Google API key: AIza and 35 more characters.
GOOGLE_API_KEY = re.compile(r'AIza[0-9A-Za-z_-]{35}')

# A GitLab personal access token. Other GitLab token prefixes are not covered.
GITLAB_PAT = re.compile(r'glpat-[A-Za-z0-9_.-]{20,}')

# An upper-case env-style name with a keyword and then a suffix: SECRET_KEY_BASE=,
# GITHUB_TOKEN_RO=, DB_PASSWORD_PROD=, PASSWORD2=. SECRET needs the keyword
# right before the separator, so a suffix let the value through. This is its own
# pattern, unioned in redact(), not a branch of SECRET, which is
# case-insensitive and would also take config such as token_count: 123456.
#
# It is case-sensitive because of the env-var convention: lower-case suffixed
# names (token_count, db_password_prod) are config or prose and are not matched.
# Only TOKEN names skip a value of digits alone (counts and limits such as
# TOKEN_COUNT=123456); password, secret and key names do not, so
# DB_PASSWORD_PROD=12345678 is redacted, and so is SECRET_TOKEN_COUNT=123456,
# by its SECRET keyword. Names with more than 6 suffix parts are not matched:
# every quantifier is capped so the synchronous prompt-recall hook stays fast.
# The separator and value tail are SECRET's; DEEP_SUFFIXED takes _DEEP_SEP.
_SUFFIX = r'(?:[0-9]{1,4}(?:_[A-Z0-9]{1,16}){0,6}|(?:_[A-Z0-9]{1,16}){1,6})'
_SEP = r'\\?["\']?\s*[:=]>?\s*\\?'
_VALUE = r'(?:"[^"\n]{6,256}"|\'[^\'\n]{6,256}\'|["\']?[^\s"\',;}]{6,})'
# The separator of JSON nested inside JSON strings: each level adds backslashes
# before a quote, and a line break or tab shows as \n, \r or \t. The cap is 32
# because a quote has 1, 3, 7, 15 and 31 backslashes at levels 0 to 4 when the
# logged text has its own quotes. DEEP_SECRET and DEEP_SUFFIXED are their own
# patterns, unioned in redact(): widened inside SECRET, the separator let an
# escaped name earlier on a line swallow a later password= and leak its value.
_DEEP_SPACE = r'(?:\s|\\{1,32}[nrt])'
_DEEP_WS = _DEEP_SPACE + r'{0,256}'
_DEEP_SEP = (
    r'\\{0,32}["\']?' + _DEEP_WS + r'[:=]>?' + _DEEP_WS + r'\\{0,32}'
)


def _suffixed(sep, value=_VALUE):
    return re.compile(
        r'(?:API_?TOKEN|ACCESS_?TOKEN|AUTH_?TOKEN|TOKEN)' + _SUFFIX + sep
        + r'(?![0-9]{1,64}(?![^\s"\',;}]))' + value
        + r'|(?:API_?KEY|PRIVATE_?KEY|ACCESS_?KEY|ACCOUNT_?KEY|SECRET|PASSWORD'
        r'|PASSWD|PWD)' + _SUFFIX + sep + value
    )


SUFFIXED = _suffixed(_SEP)
DEEP_SUFFIXED = _suffixed(_DEEP_SEP)
DEEP_SECRET = re.compile(r'(?i)' + _KEYWORD + _DEEP_SEP + _VALUE)

# Go's short variable declaration, password := "...". These are their own
# patterns, unioned in redact(), because ':=' added to the separators above
# loses redactions: in token := &oauth2.Token{AccessToken: "..."} the match
# would start at the outer name, take 'AccessToken:' and leave the value. One
# set covers plain text and JSON nested in JSON (see _DEEP_SEP).
#
# The value may sit inside a []byte(...), [N]byte(...), []rune(...) or
# string(...) conversion, two deep. Other calls are not matched.
_GO_CALLS = (
    r'(?:(?:\[[0-9]{0,8}\](?:byte|rune)|string)\('
    + _DEEP_SPACE + r'{0,16}){1,2}'
)
_GO_CONVERSION = r'(?:' + _GO_CALLS + r'\\{0,32})?'
_DECL_SEP = (
    r'\\{0,32}["\']?' + _DEEP_WS + r':=' + _DEEP_WS + r'\\{0,32}'
    + _GO_CONVERSION
)
# A one-line backtick string goes whole when its opening backtick follows
# whitespace or '(', or is followed by a character that starts a value
# (password:=`x y`). That keeps out the Markdown `token :=`, then `x`, where the
# backtick after ':=' closes a code span and a comma or space follows it.
_GO_VALUE = (
    r'(?:(?:(?<=[\s(])`|`(?=[\w$@#%&^+=~]))[^`\n]{6,256}`|' + _VALUE + r')'
)
DECLARED = re.compile(r'(?i)' + _KEYWORD + _DECL_SEP + _GO_VALUE)
SUFFIXED_DECLARED = _suffixed(_DECL_SEP, _GO_VALUE)

# A passphrase, and an upper-case PASS name (DB_PASS=, SMTP_PASS2=, PASS=).
# Each is its own pattern, unioned in redact(), and not a keyword of SECRET:
# there 'passphrase: password: <value>' takes 'password:' as the value and leaks
# what follows.
#
# PASSPHRASE matches any case. An unquoted phrase is several words, so it runs
# past spaces, to the first ',', ';', '}', unpaired double quote or line end. It
# steps over a double-quoted part, or it would swallow a later
# GPG_PASSPHRASE="..." name and leak the value. It does not step over a
# single-quoted one, because an apostrophe is common in a phrase (my dog's
# dinner), so passphrase: see GPG_PASSPHRASE='correct horse, battery staple'
# keeps the part from the comma on. The separator may cross a line break, so a
# line ending in 'passphrase:' also hides the next line up to its first comma.
#
# PASS_NAME is case-sensitive: 'pass' is an ordinary word. BYPASS, COMPASS and
# XPASS are left alone, and so are names glued to the first two (STANDBYPASS=).
# An unquoted 'PASS:' and a quoted "PASS": with an unquoted value are left alone,
# as test runners and code print them (case "PASS": return). The bare name takes
# [ \t] and (?!=) so that 'PASS' above a line of '=====' is not an assignment.
# Neither pattern has a _DEEP_SEP form for JSON nested in JSON.
_PHRASE_NAME = r'pass[ _-]?phrase(?-i:' + _SUFFIX + r')?'
_PASS = r'(?<!BY)(?<!COM)(?<!\bX)PASS'
PASSPHRASE = re.compile(
    r'(?i)' + _PHRASE_NAME + _SEP
    + r'(?:[^\s"\',;}=\\](?:[^\n",;}]|"[^"\n]{0,256}"){5,}|' + _VALUE + r')'
)
PASS_NAME = re.compile(
    _PASS + r'(?:'
    r'(?:' + _SUFFIX + r'|(?<=[A-Z0-9_]PASS))' + _SEP
    + r'|\\?["\']?[ \t]*=(?!=)>?[ \t]*\\?'
    r'|\\?["\'][ \t]*:[ \t]*(?=\\?["\'])\\?'
    r')' + _VALUE
)

# A quoted value that holds a backslash escape: _VALUE and SECRET's quoted
# branches end a value at the first quote, so "ab\"cdef..." leaked what follows
# the escaped one. Here an escape is part of the value, in plain text ("...") and
# in JSON-escaped text (\"...\", where an inner quote is \\\"). These are their
# own patterns, unioned in redact(): in place of SECRET's quoted branches the
# rule swallowed the assignment after a value that ends in a backslash
# (password="C:\dir\" token="...").
#
# Each value has two forms: up to its closing quote, or, with none in reach, one
# run up to whitespace or a delimiter (uncapped, like SECRET's unquoted branch).
# - The cap counts pieces. A \uXXXX escape is one piece, so a character is at most
#   two (an emoji's surrogate pair, a newline as \\n) and 512 covers 256 characters.
# - Every piece has exactly one reading. An optional tail, or \u as its own piece,
#   would let a run of escapes split in many ways, and a missing closing quote would
#   then take exponential time in the synchronous prompt-recall hook.
# _ASSIGN is _SEP without its last backslash, which here belongs to the quote.
_ASSIGN = r'\\?["\']?\s*[:=]>?\s*'
_HEX4 = r'u[0-9A-Fa-f]{4}'


def _escaped_value(q: str) -> str:
    plain = r'[^\\\n' + q + r']'
    bare = r'[^\s"\',;}\\]'
    # Plain text: a backslash and the character after it are one piece.
    char = plain + r'|\\(?:' + _HEX4 + r'|(?!' + _HEX4 + r')[^\n])'
    # JSON-escaped text: \\ takes the \\ or \" after it, so \" alone is the close.
    pair = r'\\\\(?:\\[\\' + q + r']|' + _HEX4 + r'|(?!\\[\\' + q + r']|' + _HEX4 + r'))'
    single = r'\\(?:' + _HEX4 + r'|(?!' + _HEX4 + r')[^\s\\' + q + r'])'
    return (
        q + r'(?:(?:' + char + r'){6,512}' + q
        + r'|(?:' + bare + r'|\\\S){6,})'
        + r'|\\' + q + r'(?:(?:' + plain + r'|' + pair + r'|' + single + r'){6,512}\\' + q
        + r'|(?:' + bare + r'|' + pair + r'|' + single + r'){6,})'
    )


# names: a pattern for a name and its separator, up to the value's opening quote.
def _escaped_quoted(names: str) -> re.Pattern:
    return re.compile(
        names + r'(?:' + _escaped_value('"') + r'|' + _escaped_value("'") + r')'
    )


# SECRET's and SUFFIXED's names, then PASSPHRASE's, then PASS_NAME's. They are
# separate patterns so that a match running from one value on to a later name
# cannot hide that name's own match.
_ESCAPED_NAMES = (
    r'(?:(?i:' + _KEYWORD + r')'
    r'|(?:API_?TOKEN|ACCESS_?TOKEN|AUTH_?TOKEN|TOKEN|API_?KEY|PRIVATE_?KEY'
    r'|ACCESS_?KEY|ACCOUNT_?KEY|SECRET|PASSWORD|PASSWD|PWD)' + _SUFFIX + r')'
)
ESCAPED_QUOTED = _escaped_quoted(_ESCAPED_NAMES + _ASSIGN)
ESCAPED_PASSPHRASE = _escaped_quoted(
    r'(?i:pass[ _-]?phrase)' + _SUFFIX + r'?' + _ASSIGN
)
ESCAPED_PASS_NAME = _escaped_quoted(
    r'(?<!BY)(?<!COM)(?<!\bX)PASS(?:'
    r'(?:' + _SUFFIX + r'|(?<=[A-Z0-9_]PASS))' + _ASSIGN
    + r'|\\?["\']?[ \t]*=(?!=)>?[ \t]*'
    r'|\\?["\'][ \t]*:[ \t]*)'
)

# The same names before Go's ':=' (see DECLARED). ':=' cannot be read as the
# other things a bare 'PASS' stands for, so one separator serves every shape.
PASSPHRASE_DECLARED = re.compile(r'(?i)' + _PHRASE_NAME + _DECL_SEP + _GO_VALUE)
PASS_DECLARED = re.compile(
    _PASS + r'(?:' + _SUFFIX + r')?' + _DECL_SEP + _GO_VALUE
)

# The ESCAPED_* patterns before ':='. Separate again: with ':=' in _ASSIGN,
# token := "see password="ab\"..." would match at 'token', end at the inner
# name's quote and leave the value. As in _ASSIGN, the backslashes before the
# value belong to its quote, so this separator stops short of them.
_ESCAPED_DECL_SEP = (
    r'\\?["\']?' + _DEEP_WS + r':=' + _DEEP_WS + r'(?:' + _GO_CALLS + r')?'
)
ESCAPED_DECLARED = _escaped_quoted(_ESCAPED_NAMES + _ESCAPED_DECL_SEP)
ESCAPED_PASSPHRASE_DECLARED = _escaped_quoted(
    r'(?i:' + _PHRASE_NAME + r')' + _ESCAPED_DECL_SEP
)
ESCAPED_PASS_DECLARED = _escaped_quoted(
    _PASS + r'(?:' + _SUFFIX + r')?' + _ESCAPED_DECL_SEP
)

# The first line of a YAML block value: a name, ':', a '|' or '>' marker, then
# an indented line. These are their own patterns, unioned in redact(), because a
# marker added to the separators above would let one match swallow a later name
# and leak its value. Only that line is redacted, and it is read in a lookahead,
# so a name on it ('token: |' under 'password: |') is still found. A space or tab
# must follow ':', as YAML requires, and '=' is not accepted: it would reach
# shell pipes. Not matched: later lines of the block, a first line under 6
# characters, a tag or anchor before the marker, a prefix before the value
# (diff '+', quote '>'), the marker on its own line and a lone CR as the line
# break (SECURITY.md has the full list). Every quantifier before the value is
# bounded.
_BLOCK_NAMES = (
    r'(?:' + _ESCAPED_NAMES + r'|(?i:' + _PHRASE_NAME + r')|'
    + _PASS + r'(?:' + _SUFFIX + r')?)'
)
_BLOCK_KEY = _BLOCK_NAMES + r'\\{0,32}["\']?[ \t]{0,16}:[ \t]{1,64}'
YAML_BLOCK = re.compile(
    _BLOCK_KEY + r'[|>](?:[+-][1-9]?|[1-9][+-]?)?'
    r'(?:[ \t]{1,64}#[^\r\n]{0,256}|[ \t]{0,64})'
    r'(?:\r?\n[ \t]{0,256}){0,8}\r?\n[ \t]{1,256}(?=([^\s][^\r\n]{5,}))'
)

# The same in JSON text, one or more strings deep, where the line break is a
# backslash-n with b backslashes. Go and .NET write '>' as \u003e, and .NET
# writes '+' as \u002B. The value ends at a line break with the same
# backslashes, or at a quote, \n or \r with fewer. Any other escape with fewer
# backslashes (\u0026, \/) is part of the value: an outer encoder wrote it. A
# comment takes a run of backslashes only with a next character other than r or
# n, or it would run over the escaped line break. In the value, an escaped
# backslash is 2b backslashes and one piece, so 'abc\de' is six. What is left of
# a run is one more piece, and takes a quote with it but not another character.
_DEEP_SIGN = r'(?:[+-]|\\{1,32}u002[bB])'
_DEEP_CHAR = (
    r'(?P=b){2}'
    r'|(?!(?P=b)[rn])(?P=b)\\{0,31}(?:"|(?=[^"\\\r\n]))'
    r'|(?!(?P=b))\\{1,32}[^"\\rn\r\n]'
)
DEEP_YAML_BLOCK = re.compile(
    _BLOCK_KEY + r'(?:[|>]|\\{1,32}u003[eE])'
    r'(?:' + _DEEP_SIGN + r'[1-9]?|[1-9]' + _DEEP_SIGN + r'?)?'
    r'(?:[ \t]{1,64}#(?:[^\\\r\n]|\\{1,64}[^\\rn\r\n]){0,256}|[ \t]{0,64})'
    r'(?P<b>\\{1,32})(?:r(?P=b))?n'
    r'(?:[ \t]{0,256}(?P=b)(?:r(?P=b))?n){0,8}[ \t]{1,256}'
    r'(?=(?P<v>(?:[^"\\\s]|' + _DEEP_CHAR + r')'
    r'(?:[^"\\\r\n]|' + _DEEP_CHAR + r'){5,}))'
)

# The password in scheme://user:password@host. Only group 1 is redacted, so the
# user and host stay readable: Python's lookbehind must be fixed-width, and a
# .sub pass with this pattern would eat the whole URL, so redact() takes
# m.span(1) instead. The user runs to the first ':' and may contain '@'
# (user@server:pass@host). The greedy password class ends at the last @ before
# a '/', '?' or '#' (urllib's rule), so a password containing '@' is fully
# redacted. The scheme is capped at 32 characters: uncapped, the scan ran to
# the end of the text from every word start (10-16 s on 'a.' * 20000 in the
# synchronous prompt-recall hook).
URL_PASSWORD = re.compile(
    r'(?i)\b[a-z][a-z0-9+.-]{0,31}://[^\s:/]{0,256}:([^\s/?#]{1,256})@'
)

# An Authorization header up to its scheme word, shared by AUTH_BASIC and
# AUTH_TOKEN so both accept the same spellings.
# (?<![a-z]) instead of \b lets HTTP_AUTHORIZATION and PROXY_AUTHORIZATION
# (WSGI/CGI env, Django request.META, PHP $_SERVER) match, and the name also
# matches right after an escape. A quote may have up to 32 backslashes before it
# (JSON nested in JSON, see _DEEP_SEP). The separator accepts
# ':', '=', '=>' (Ruby/PHP), an optional ']' after a quoted subscript
# (headers['Authorization'] =), ',' after a quoted name (Java
# setRequestProperty) and whitespace before a quote (nginx proxy_set_header,
# Apache RequestHeader). ':=' (Go) is accepted too: only the credential group is
# redacted here, so it needs no pattern of its own. Whitespace is [ \t] so a
# match never crosses a line.
_AUTH_HEADER = (
    r'(?i)(?:(?<![a-z])|' + _AFTER_ESCAPE + r')authorization'
    r'(?:\\{0,32}["\']?\]?[ \t]{0,16}(?::=|[:=]>?)|\\{0,32}["\'][ \t]{0,16},|[ \t]{1,16}(?=\\{0,32}["\']))'
    r'[ \t]{0,16}\\{0,32}["\']?'
)

# The credential in an Authorization: Basic header (base64 of user:password).
# It is its own pattern, not a branch of SECRET: a branch there would win the
# leftmost match and swallow a following keyword match. Only group 1, the
# credential, is redacted, so the header name and scheme stay readable.
# The lookahead requires a digit, one of + / = : @ ! # % & *, or a lowercase
# letter followed later by an uppercase one (case-sensitive), so words such as
# 'header', 'Authentication' and 'YOUR_CREDENTIALS_HERE' stay, while base64 with
# no digit or padding is still caught. Both lookahead branches use classes that
# cannot backtrack into each other, so the scan is linear. The credential stops
# at whitespace, a quote, a backslash, ',' or ';', and may not start with $, <
# or {, so 'Basic $CREDS', 'Basic <credentials>' and f"Basic {token}" stay.
# Every quantifier is bounded: redact() runs on the whole raw prompt in the
# synchronous prompt-recall hook.
AUTH_BASIC = re.compile(
    _AUTH_HEADER + r'basic[ \t]{1,16}'
    r'(?=[^\s"\'\\,;]{0,511}[0-9+/=:@!#%&*]'
    r'|(?-i:[^\s"\'\\,;a-z]{0,511}[a-z][^\s"\'\\,;A-Z]{0,510}[A-Z]))'
    r'([^\s"\'\\,;$<{][^\s"\'\\,;]{5,511})'
)

# The credential in an Authorization: Token header (Django REST Framework,
# GitHub's classic tokens). Only group 1 is redacted, as for AUTH_BASIC, and the
# value may not start with $, < or {. The shape rule is narrower than Basic's,
# because 'token' starts ordinary sentences: a digit, '=', a ':' with more after
# it, or a lowercase letter followed later by an uppercase one, so
# 'token expired:' and 'token missing/invalid' stay. The final {5,} is uncapped:
# a 512 cap leaves the tail of a longer token in clear. It is one greedy run at
# the end of the pattern, so the scan stays linear; every other quantifier is
# bounded.
AUTH_TOKEN = re.compile(
    _AUTH_HEADER + r'token[ \t]{1,16}'
    r'(?=[^\s"\'\\,;]{0,511}(?:[0-9=]|:[^\s"\'\\,;])'
    r'|(?-i:[^\s"\'\\,;a-z]{0,511}[a-z][^\s"\'\\,;A-Z]{0,510}[A-Z]))'
    r'([^\s"\'\\,;$<{][^\s"\'\\,;]{5,})'
)

# The text of an XML element whose name ends in a SECRET keyword (Maven
# settings.xml, Tomcat and .NET configs), where no ':' or '=' follows the
# keyword. Its own pattern, not a branch of SECRET, and only group 1, the text,
# is redacted, so the tags stay readable. A closing tag with such a name must
# follow, so prose that mentions <password> stays. For XML inside JSON strings,
# whitespace in the tags and around CDATA may be an escaped line break or tab,
# and the closing '/' may have up to 32 backslashes before it (see _DEEP_SEP).
# Not matched: a plain value under 6 or over 16384 characters; CDATA under 6 or
# over 1000 characters; an element with no closing tag; a value next to a child
# element or comment (<password><value>..</value></password>); HTML-escaped tags
# (&lt;password&gt;); a '<' inside an attribute, or attributes over 512
# characters; a name held in an attribute or sibling element
# (<add key="DbPassword" value=".."/>).
# Every quantifier is bounded. No whitespace run goes before the plain value:
# whitespace matches both, so a long run of spaces would be quadratic.
_XML_NAME = r'[\w.:-]{0,64}' + _KEYWORD
XML_ELEMENT = re.compile(
    r'(?i)<' + _XML_NAME + r'(?:' + _DEEP_SPACE + r'[^<>]{0,512})?>'
    r'(' + _DEEP_SPACE + r'{0,64}<!\[CDATA\[[\s\S]{6,1000}?\]\]>'
    + _DEEP_SPACE + r'{0,64}|[^<]{6,16384})'
    r'(?=<\\{0,32}/' + _XML_NAME + _DEEP_SPACE + r'{0,64}>)'
)

# The password in a user:password argument of -u, -U, --user or --proxy-user
# (curl and the like), on any command: aliases, $CURL and prose leak it too.
# The flag ends a short cluster (-sSu), takes spaces, '=' or list commas before
# the value, or has it glued on (-uadmin:pw). Only the password is redacted:
# redact() takes the one group that matched, chosen by how the value is quoted
# (JSON-escaped quote, double, single, or none before the user name). A quote
# glued to the flag must be followed by a user name character, or the closing
# quote of "-u" would read as an opening one and take the prose after it.
# Left alone: uid:gid numbers, and in place of the password a '//' (URL) or a
# reference ($(...), ${...}, a whole $UPPER_CASE, <name>, {name}). It is its
# own pattern, not a branch of SECRET: a branch there would win the leftmost
# match and leak a later secret. The flags are case-sensitive, and every
# quantifier is bounded: redact() runs on the whole raw prompt in the
# synchronous prompt-recall hook.
#
# DEEP_USER_FLAG is the same pattern for JSON nested in JSON (see _DEEP_SEP):
# up to 32 backslashes before the argument's quotes, and escaped line breaks in
# a list. redact() takes the union, so USER_FLAG's matches stay as they are.
#
# Any command's -u counts, so the text after the first ':' also goes from
# harmless values such as docker's -u node:node or rsync -avu host:/path.
# Best-effort, these still pass: a key as the user name with an empty password,
# an all-digit pair, a password shaped like one of the references above or
# starting with '//', unusual quoting or backslash escapes, other joins (a
# line break, a space after '='), a value glued to a cluster, more than 8
# letters before the u, a user name over 256 characters and the part of a
# password past 4096.
_ARG_END = r'(?![^\s"\'`\\])'


# esc: the backslashes an escaped double quote must have; opt: the ones a quote
# may have; gap: the space after a comma in an argument list.
def _user_flag(esc, opt, gap):
    not_ref = (
        r'(?!//|' + opt + r'["\']?(?:\$[({]'
        r'|(?:\$[A-Z_][A-Z0-9_]{0,63}|<[^<>\s]{1,64}>|\{[^{}\s]{1,64}\})'
        + _ARG_END + r'))'
    )
    return re.compile(
        # The flag, not the tail of a longer word; it may follow a literal \n.
        r'(?:(?<![\w-])|(?<=\\[nrt]))'
        r'(?:(?:-[A-Za-z0-9]{0,8}[uU]|--(?:proxy-)?user)'
        r'(?:[ \t]{1,16}|=|' + opt + r'["\'][ \t]{0,16},' + gap
        + r'(?=' + opt + r'["\'])'
        r'|(?=' + opt + r'["\'][\w$.@%+-]))'
        r'|-[uU](?=[A-Za-z0-9$:]))'
        r'(?!' + opt + r'["\']?[0-9]{1,10}:[0-9]{1,10}' + _ARG_END + r')'
        # user:password inside one pair of quotes.
        r'(?:' + esc + r'"[^":\n]{0,256}:' + not_ref + r'([^"\n]{1,4096})'
        r'|"[^":\n]{0,256}:' + not_ref + r'((?:\\.|[^"\\\n]){1,4096})'
        r"|\\?'[^':\n]{0,256}:" + not_ref + r"([^'\n]{1,4096})"
        # No quote around the pair; the user name, the password or both may have
        # their own. The \"...\" form comes before \\. here, or \\. takes the
        # opening \" and a JSON-escaped quoted password loses only its first
        # word. The password's own \" keeps one backslash at any depth: \\.
        # takes the others in pairs.
        r'|(?:' + esc + r'"[^":\n]{0,256}' + esc + r'"'
        r'|"[^":\n]{0,256}"|\'[^\':\n]{0,256}\')?'
        r'[^\s:"\'`]{0,256}:' + not_ref
        + r'((?:\\"[^"\n]{1,4096}\\"|"(?:\\.|[^"\\\n]){1,4096}"'
        r'|\'[^\'\n]{1,4096}\'|\\.|[^\s"\'`\\]){1,4096}))'
    )


USER_FLAG = _user_flag(r'\\', r'\\?', r'\s{0,16}')
DEEP_USER_FLAG = _user_flag(r'\\{1,32}', r'\\{0,32}', _DEEP_SPACE + r'{0,16}')

PLACEHOLDER = "[REDACTED]"


def _redact_ppk(text: str) -> str:
    """Replace each PuTTY key's Private-Lines header, body and MAC line."""
    out = []
    pos = 0
    while True:
        m = PPK_HEADER.search(text, pos)
        if not m:
            break
        end = m.end()
        for _ in range(int(m.group(1))):
            b = PPK_BREAK.search(text, end)
            if not b:
                end = len(text)
                break
            nb = PPK_BREAK.search(text, b.end())
            end = nb.start() if nb else len(text)
        mac = PPK_MAC.match(text, end)
        if mac:
            end = mac.end()
        out.append(text[pos:m.start()])
        out.append(PLACEHOLDER)
        pos = end
    out.append(text[pos:])
    return "".join(out)


def redact(text: str) -> str:
    """Replace credential-shaped substrings with a placeholder."""
    # Private-key blocks go first, as their own passes: PEM-style blocks (see
    # KEY), then PuTTY .ppk bodies (see _redact_ppk). Then the union of the
    # matches of SECRET, DEEP_SECRET, BEARER, SK_DASHED, SUFFIXED, DEEP_SUFFIXED,
    # PASSPHRASE, PASS_NAME, DECLARED, SUFFIXED_DECLARED, PASSPHRASE_DECLARED,
    # PASS_DECLARED, the six ESCAPED_* quoted-value patterns and the four
    # vendor key patterns, URL_PASSWORD's password group, the credential groups
    # of AUTH_BASIC and AUTH_TOKEN, XML_ELEMENT's text group, the value line of
    # YAML_BLOCK and DEEP_YAML_BLOCK and the password group of USER_FLAG and
    # DEEP_USER_FLAG.
    # When only SECRET matches, this equals
    # SECRET.sub(PLACEHOLDER, _redact_ppk(KEY.sub(PLACEHOLDER, text))).
    text = _redact_ppk(KEY.sub(PLACEHOLDER, text))
    spans = sorted(
        [
            m.span()
            for pattern in (
                SECRET, DEEP_SECRET, BEARER, SK_DASHED, SUFFIXED, DEEP_SUFFIXED,
                PASSPHRASE, PASS_NAME, DECLARED, SUFFIXED_DECLARED,
                PASSPHRASE_DECLARED, PASS_DECLARED, ESCAPED_QUOTED,
                ESCAPED_PASSPHRASE, ESCAPED_PASS_NAME, ESCAPED_DECLARED,
                ESCAPED_PASSPHRASE_DECLARED, ESCAPED_PASS_DECLARED, GITHUB_PAT,
                STRIPE_KEY, GOOGLE_API_KEY, GITLAB_PAT,
            )
            for m in pattern.finditer(text)
        ]
        + [m.span(1) for m in URL_PASSWORD.finditer(text)]
        + [m.span(1) for m in AUTH_BASIC.finditer(text)]
        + [m.span(1) for m in AUTH_TOKEN.finditer(text)]
        + [m.span(1) for m in XML_ELEMENT.finditer(text)]
        + [m.span(1) for m in YAML_BLOCK.finditer(text)]
        + [m.span("v") for m in DEEP_YAML_BLOCK.finditer(text)]
        + [
            m.span(m.lastindex)
            for pattern in (USER_FLAG, DEEP_USER_FLAG)
            for m in pattern.finditer(text)
        ]
    )
    merged = []
    for start, end in spans:
        if merged and start < merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    out = []
    pos = 0
    for start, end in merged:
        out.append(text[pos:start])
        out.append(PLACEHOLDER)
        pos = end
    out.append(text[pos:])
    return "".join(out)
