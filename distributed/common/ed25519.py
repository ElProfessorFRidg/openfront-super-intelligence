"""Ed25519 (RFC 8032) en Python pur, bibliotheque standard uniquement. Sert a SIGNER les bundles de code (cle privee chez l'operateur : Claude Cloud / vous)
et a les VERIFIER sur chaque worker (cle publique epinglee dans la config du worker). Un VPS compromis ne peut donc pas faire executer du code non approuve.
Implementation de reference de la RFC 8032 §6 (lente, ~10-50 ms par operation : suffisant pour quelques signatures). Teste sur les vecteurs officiels (tests/)."""
import hashlib, os

p = 2**255 - 19
L = 2**252 + 27742317777372353535851937790883648493


def _sha512(s): return hashlib.sha512(s).digest()
def _inv(x): return pow(x, p - 2, p)


d = -121665 * _inv(121666) % p
_modp_sqrt_m1 = pow(2, (p - 1) // 4, p)


def _add(P, Q):
    A, B = (P[1] - P[0]) * (Q[1] - Q[0]) % p, (P[1] + P[0]) * (Q[1] + Q[0]) % p
    C, D = 2 * P[3] * Q[3] * d % p, 2 * P[2] * Q[2] % p
    E, F, G, H = B - A, D - C, D + C, B + A
    return (E * F % p, G * H % p, F * G % p, E * H % p)


def _mul(s, P):
    Q = (0, 1, 1, 0)
    while s > 0:
        if s & 1: Q = _add(Q, P)
        P = _add(P, P); s >>= 1
    return Q


def _equal(P, Q):
    if (P[0] * Q[2] - Q[0] * P[2]) % p != 0: return False
    return (P[1] * Q[2] - Q[1] * P[2]) % p == 0


def _recover_x(y, sign):
    if y >= p: return None
    x2 = (y * y - 1) * _inv(d * y * y + 1)
    if x2 == 0: return None if sign else 0
    x = pow(x2, (p + 3) // 8, p)
    if (x * x - x2) % p != 0: x = x * _modp_sqrt_m1 % p
    if (x * x - x2) % p != 0: return None
    if (x & 1) != sign: x = p - x
    return x


_gy = 4 * _inv(5) % p
_gx = _recover_x(_gy, 0)
G = (_gx, _gy, 1, _gx * _gy % p)


def _compress(P):
    zinv = _inv(P[2]); x, y = P[0] * zinv % p, P[1] * zinv % p
    return int.to_bytes(y | ((x & 1) << 255), 32, "little")


def _decompress(s):
    if len(s) != 32: raise ValueError("longueur de point invalide")
    y = int.from_bytes(s, "little"); sign = y >> 255; y &= (1 << 255) - 1
    x = _recover_x(y, sign)
    if x is None: return None
    return (x, y, 1, x * y % p)


def _secret_expand(secret):
    if len(secret) != 32: raise ValueError("cle privee : 32 octets attendus")
    h = _sha512(secret); a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8; a |= (1 << 254)
    return a, h[32:]


def public_key(secret):
    a, _ = _secret_expand(secret); return _compress(_mul(a, G))


def sign(secret, msg):
    a, prefix = _secret_expand(secret); A = _compress(_mul(a, G))
    r = int.from_bytes(_sha512(prefix + msg), "little") % L; Rs = _compress(_mul(r, G))
    h = int.from_bytes(_sha512(Rs + A + msg), "little") % L
    s = (r + h * a) % L
    return Rs + int.to_bytes(s, 32, "little")


def verify(public, msg, signature):
    if len(public) != 32 or len(signature) != 64: return False
    A = _decompress(public)
    if not A: return False
    Rs = signature[:32]; R = _decompress(Rs)
    if not R: return False
    s = int.from_bytes(signature[32:], "little")
    if s >= L: return False
    h = int.from_bytes(_sha512(Rs + public + msg), "little") % L
    return _equal(_mul(s, G), _add(R, _mul(h, A)))


def generate():
    """Retourne (cle_privee_hex, cle_publique_hex)."""
    sk = os.urandom(32); return sk.hex(), public_key(sk).hex()
