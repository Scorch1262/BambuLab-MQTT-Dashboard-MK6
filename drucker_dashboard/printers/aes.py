"""AES-128-CBC entschluesseln (FIPS-197), ohne Zusatzpaket.

Wird nur fuer die Anmeldedaten des Anycubic-LAN-Modus gebraucht (wenige hundert Byte).
"""


def _xtime(a):
    return ((a << 1) ^ (0x1B if a & 0x80 else 0)) & 0xFF


def _mul(a, b):
    result = 0
    while b:
        if b & 1:
            result ^= a
        a, b = _xtime(a), b >> 1
    return result


def _make_sbox():
    sbox = [0] * 256
    inverse = [0] + [next(b for b in range(1, 256) if _mul(a, b) == 1) for a in range(1, 256)]
    for value in range(256):
        x = inverse[value]
        out = 0x63
        for shift in range(5):
            out ^= ((x << shift) | (x >> (8 - shift))) & 0xFF
        sbox[value] = out
    return sbox


_SBOX = _make_sbox()
_INV_SBOX = [0] * 256
for _i, _v in enumerate(_SBOX):
    _INV_SBOX[_v] = _i
_M9, _M11, _M13, _M14 = ([_mul(x, f) for x in range(256)] for f in (9, 11, 13, 14))


def _expand_key(key):
    words = [list(key[i : i + 4]) for i in range(0, 16, 4)]
    rcon = 1
    for i in range(4, 44):
        word = list(words[i - 1])
        if i % 4 == 0:
            word = [_SBOX[b] for b in word[1:] + word[:1]]
            word[0] ^= rcon
            rcon = _xtime(rcon)
        words.append([a ^ b for a, b in zip(words[i - 4], word)])
    return [sum(words[r : r + 4], []) for r in range(0, 44, 4)]


def _decrypt_block(block, keys):
    state = [b ^ k for b, k in zip(block, keys[10])]
    for rnd in range(9, -1, -1):
        # InvShiftRows: Zeile r (Bytes r, r+4, ...) um r nach rechts
        state = [state[(i - 4 * (i % 4)) % 16] for i in range(16)]
        state = [_INV_SBOX[b] ^ k for b, k in zip(state, keys[rnd])]
        if rnd:
            mixed = []
            for c in range(0, 16, 4):
                a, b, d, e = state[c : c + 4]
                mixed += [
                    _M14[a] ^ _M11[b] ^ _M13[d] ^ _M9[e],
                    _M9[a] ^ _M14[b] ^ _M11[d] ^ _M13[e],
                    _M13[a] ^ _M9[b] ^ _M14[d] ^ _M11[e],
                    _M11[a] ^ _M13[b] ^ _M9[d] ^ _M14[e],
                ]
            state = mixed
    return bytes(state)


def decrypt_cbc(data: bytes, key: bytes, iv: bytes) -> bytes:
    """Entschluesselt und entfernt das PKCS7-Padding; ValueError bei unpassenden Daten."""
    if len(key) != 16 or len(iv) != 16 or not data or len(data) % 16:
        raise ValueError("Ungueltige AES-Daten")
    keys = _expand_key(key)
    out, previous = bytearray(), iv
    for offset in range(0, len(data), 16):
        block = data[offset : offset + 16]
        out += bytes(a ^ b for a, b in zip(_decrypt_block(block, keys), previous))
        previous = block
    pad = out[-1]
    if not 1 <= pad <= 16 or out[-pad:] != bytes([pad]) * pad:
        raise ValueError("Ungueltiges Padding")
    return bytes(out[:-pad])
