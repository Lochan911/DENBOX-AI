"""Removes secrets and personal details from text that may leave this Mac (diagnostic reports) or be kept for a long time
(the event journal). DNA V6: VIS-04-T03, VIS-14-T03, FLEX-15-R01.

What is removed: access tokens and API keys in their known shapes (Hugging Face, OpenAI, Anthropic, GitHub, Slack, AWS,
Google, Stripe, JSON web tokens), bearer tokens, private key blocks, passwords and keys written as name=value or name: value,
passwords inside web addresses, secret query parameters, e-mail addresses, and home-folder, temporary-folder and disk names
in paths. What is kept: everything else, including checksums, model names, version numbers and speeds, so the report stays
useful. Redaction is a safety net, not a licence to log secrets: the app still never writes chats or tokens on purpose.
"""
import pathlib, re

MARK = '[removed]'

_TOKENS = re.compile('|'.join([
    r'hf_[A-Za-z0-9]{20,}',                                 # Hugging Face
    r'sk-ant-[A-Za-z0-9_-]{10,}',                           # Anthropic
    r'sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{16,}',            # OpenAI and similar
    r'(?:sk|rk|pk)_(?:live|test)_[A-Za-z0-9]{10,}',         # Stripe
    r'gh[pousr]_[A-Za-z0-9]{20,}', r'github_pat_[A-Za-z0-9_]{20,}',
    r'xox[baprs]-[A-Za-z0-9-]{10,}',                         # Slack
    r'(?:AKIA|ASIA)[0-9A-Z]{16}',                            # AWS access key id
    r'AIza[0-9A-Za-z_-]{30,}',                               # Google
    r'eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}(?:\.[A-Za-z0-9_-]+)?',   # JSON web token
]))
_PEM = re.compile(r'-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)', re.S)
_BEARER = re.compile(r'(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{8,}')
_URL_AUTH = re.compile(r'(?i)\b([a-z][a-z0-9+.-]*://)[^/\s:@]+:[^/\s@]+@')
_QUERY = re.compile(r'(?i)([?&](?:token|access_token|api_key|apikey|key|sig|signature|password|secret)=)[^&#\s]+')
_NAMED = re.compile(r'(?i)(?<![A-Za-z0-9_])((?:api[_-]?key|access[_-]?key|secret[_-]?key|private[_-]?key|client[_-]?secret|access[_-]?token|auth[_-]?token|token|secret|password|passwd|pwd|passphrase|seed[_-]?phrase|mnemonic)["\']?\s*[=:]\s*)(["\']?)[^\s"\',;}]{4,}')
_EMAIL = re.compile(r'(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}')
_USERS = re.compile(r'/Users/(?!Shared/)[^/\s:"\']+')
_TEMP = re.compile(r'/(?:private/)?var/folders/[^/\s]+/[^/\s]+')
_VOLUMES = re.compile(r'/Volumes/[^/\s:"\']+')


def redact(text, home=None):
    """The text with secrets and personal details replaced. `home`: this user's home folder (default: the real one)."""
    s = str(text)
    s = _PEM.sub(MARK, s)
    s = _URL_AUTH.sub(lambda m: m.group(1) + MARK + '@', s)
    s = _QUERY.sub(lambda m: m.group(1) + MARK, s)
    s = _BEARER.sub(lambda m: m.group(1) + ' ' + MARK, s)
    s = _TOKENS.sub(MARK, s)
    s = _NAMED.sub(lambda m: m.group(1) + m.group(2) + MARK, s)
    s = _EMAIL.sub('[e-mail removed]', s)
    home = str(home or pathlib.Path.home())
    if len(home) > 1: s = s.replace(home, '~')
    s = _USERS.sub('/Users/[user]', s)
    s = _TEMP.sub('[temporary folder]', s)
    s = _VOLUMES.sub('/Volumes/[disk]', s)
    return s
