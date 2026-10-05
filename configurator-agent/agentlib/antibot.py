"""Anti-bot challenge solver — stdlib only.

Some shared/free hostings (openresty edge, e.g. freedev.app) put EVERY
non-browser client behind a JavaScript cookie challenge: instead of the real
answer they return a small HTML page that computes a `__test` cookie via
slowAES and reloads. Browsers pass automatically; API clients get HTML where
they expected JSON (classic `Expecting value: line 1 column 1 (char 0)`).

The challenge is fully deterministic, so we can solve it natively:
    cookie = hex( AES-128-CBC-decrypt(c, key=a, iv=b) )   # raw, no unpad
where a/b/c are 32-hex-digit strings embedded in the challenge HTML.
The values rotate over time, so we always parse them from the FRESH page.

This module is intentionally dependency-free and duplicated between
configurator-app/cfglib and configurator-agent/agentlib (the agent ships as
a self-contained zip). Keep both copies in sync.
"""
import re

BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")

_COOKIE_NAME = "__test"
_VAL_RE = re.compile(r'toNumbers\(\s*"([0-9a-fA-F]{32})"\s*\)')

# ---------------------------------------------------------------- pure AES --
_SBOX = [
    0x63, 0x7c, 0x77, 0x7b, 0xf2, 0x6b, 0x6f, 0xc5, 0x30, 0x01, 0x67, 0x2b, 0xfe, 0xd7, 0xab, 0x76,
    0xca, 0x82, 0xc9, 0x7d, 0xfa, 0x59, 0x47, 0xf0, 0xad, 0xd4, 0xa2, 0xaf, 0x9c, 0xa4, 0x72, 0xc0,
    0xb7, 0xfd, 0x93, 0x26, 0x36, 0x3f, 0xf7, 0xcc, 0x34, 0xa5, 0xe5, 0xf1, 0x71, 0xd8, 0x31, 0x15,
    0x04, 0xc7, 0x23, 0xc3, 0x18, 0x96, 0x05, 0x9a, 0x07, 0x12, 0x80, 0xe2, 0xeb, 0x27, 0xb2, 0x75,
    0x09, 0x83, 0x2c, 0x1a, 0x1b, 0x6e, 0x5a, 0xa0, 0x52, 0x3b, 0xd6, 0xb3, 0x29, 0xe3, 0x2f, 0x84,
    0x53, 0xd1, 0x00, 0xed, 0x20, 0xfc, 0xb1, 0x5b, 0x6a, 0xcb, 0xbe, 0x39, 0x4a, 0x4c, 0x58, 0xcf,
    0xd0, 0xef, 0xaa, 0xfb, 0x43, 0x4d, 0x33, 0x85, 0x45, 0xf9, 0x02, 0x7f, 0x50, 0x3c, 0x9f, 0xa8,
    0x51, 0xa3, 0x40, 0x8f, 0x92, 0x9d, 0x38, 0xf5, 0xbc, 0xb6, 0xda, 0x21, 0x10, 0xff, 0xf3, 0xd2,
    0xcd, 0x0c, 0x13, 0xec, 0x5f, 0x97, 0x44, 0x17, 0xc4, 0xa7, 0x7e, 0x3d, 0x64, 0x5d, 0x19, 0x73,
    0x60, 0x81, 0x4f, 0xdc, 0x22, 0x2a, 0x90, 0x88, 0x46, 0xee, 0xb8, 0x14, 0xde, 0x5e, 0x0b, 0xdb,
    0xe0, 0x32, 0x3a, 0x0a, 0x49, 0x06, 0x24, 0x5c, 0xc2, 0xd3, 0xac, 0x62, 0x91, 0x95, 0xe4, 0x79,
    0xe7, 0xc8, 0x37, 0x6d, 0x8d, 0xd5, 0x4e, 0xa9, 0x6c, 0x56, 0xf4, 0xea, 0x65, 0x7a, 0xae, 0x08,
    0xba, 0x78, 0x25, 0x2e, 0x1c, 0xa6, 0xb4, 0xc6, 0xe8, 0xdd, 0x74, 0x1f, 0x4b, 0xbd, 0x8b, 0x8a,
    0x70, 0x3e, 0xb5, 0x66, 0x48, 0x03, 0xf6, 0x0e, 0x61, 0x35, 0x57, 0xb9, 0x86, 0xc1, 0x1d, 0x9e,
    0xe1, 0xf8, 0x98, 0x11, 0x69, 0xd9, 0x8e, 0x94, 0x9b, 0x1e, 0x87, 0xe9, 0xce, 0x55, 0x28, 0xdf,
    0x8c, 0xa1, 0x89, 0x0d, 0xbf, 0xe6, 0x42, 0x68, 0x41, 0x99, 0x2d, 0x0f, 0xb0, 0x54, 0xbb, 0x16,
]
_RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36]


def _xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))


def _expand_key(key):
    nk = len(key) // 4
    rounds = nk + 6
    words = [list(key[4 * i:4 * i + 4]) for i in range(nk)]
    for i in range(nk, 4 * (rounds + 1)):
        t = list(words[i - 1])
        if i % nk == 0:
            t = t[1:] + t[:1]
            t = [_SBOX[b] for b in t]
            t[0] ^= _RCON[i // nk - 1]
        elif nk > 6 and i % nk == 4:
            t = [_SBOX[b] for b in t]
        words.append([words[i - nk][j] ^ t[j] for j in range(4)])
    return rounds, [sum(words[4 * r:4 * r + 4], []) for r in range(rounds + 1)]


def _inv_substitute(state):
    inv = [0] * 256
    for i, v in enumerate(_SBOX):
        inv[v] = i
    return bytes(inv[b] for b in state)


def _inv_shift_rows(state):
    out = bytearray(16)
    for c in range(4):
        for r in range(4):
            out[c * 4 + r] = state[((c - r) % 4) * 4 + r]
    return bytes(out)


def _mul(a, b):
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        hi = a & 0x80
        a = (a << 1) & 0xFF
        if hi:
            a ^= 0x1B
        b >>= 1
    return p


def _inv_mix_column(col):
    return bytes((
        _mul(col[0], 14) ^ _mul(col[1], 11) ^ _mul(col[2], 13) ^ _mul(col[3], 9),
        _mul(col[0], 9) ^ _mul(col[1], 14) ^ _mul(col[2], 11) ^ _mul(col[3], 13),
        _mul(col[0], 13) ^ _mul(col[1], 9) ^ _mul(col[2], 14) ^ _mul(col[3], 11),
        _mul(col[0], 11) ^ _mul(col[1], 13) ^ _mul(col[2], 9) ^ _mul(col[3], 14),
    ))


def _aes_decrypt_block(block, round_keys):
    state = _xor(block, bytes(round_keys[-1]))
    for rnd in range(len(round_keys) - 2, -1, -1):
        state = _inv_shift_rows(state)
        state = _inv_substitute(state)
        state = _xor(state, bytes(round_keys[rnd]))
        if rnd > 0:
            state = b"".join(_inv_mix_column(state[4 * c:4 * c + 4]) for c in range(4))
    return state


def aes_cbc_decrypt_raw(data, key, iv):
    """AES-128-CBC decrypt WITHOUT padding removal (slowAES-compatible)."""
    _, round_keys = _expand_key(bytes(key))
    out = bytearray()
    prev = bytes(iv)
    for i in range(0, len(data), 16):
        blk = data[i:i + 16]
        out += _xor(_aes_decrypt_block(blk, round_keys), prev)
        prev = blk
    return bytes(out)


# -------------------------------------------------------------- challenge --
def is_challenge(text):
    """True if the response body is the openresty __test JS challenge page."""
    if not text:
        return False
    hits = text.count("toNumbers(")
    return hits >= 3 and "__test" in text and "slowAES" in text


def solve_challenge(text):
    """Return the `__test` cookie VALUE (hex str) for a challenge page, else None."""
    vals = _VAL_RE.findall(text or "")
    if len(vals) != 3:
        return None
    try:
        a, b, c = (bytes.fromhex(v) for v in vals)
    except ValueError:
        return None
    if len(a) != 16 or len(b) != 16 or len(c) != 16:
        return None
    return "".join("%02x" % x for x in aes_cbc_decrypt_raw(c, a, b))


class AntiBot(object):
    """Per-client state: remembers the solved cookie per host."""

    def __init__(self, logger=None):
        self.log = logger
        self.cookies = {}  # host -> "__test=<hex>"

    @staticmethod
    def is_challenge(text):
        return is_challenge(text)

    @staticmethod
    def solve_challenge(text):
        return solve_challenge(text)

    def cookie_for(self, url):
        from urllib.parse import urlsplit
        return self.cookies.get(urlsplit(url).netloc, "")

    def remember(self, url, value):
        from urllib.parse import urlsplit
        host = urlsplit(url).netloc
        self.cookies[host] = "{}={}".format(_COOKIE_NAME, value)
        if self.log:
            try:
                self.log.info("antibot: __test challenge solved for %s", host)
            except Exception:  # noqa: BLE001
                pass

    def inspect_and_solve(self, text, url):
        """If `text` is a challenge page: solve it, remember the cookie, return True."""
        if not is_challenge(text):
            return False
        value = solve_challenge(text)
        if value:
            self.remember(url, value)
        return True
