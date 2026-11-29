"""Conferência de assinatura Ed25519 (RFC 8032, seção 5.1.7) em Python puro, sem dependência nova.

O Estructo só CONFERE o comprovante de licença (quem assina é o site EstructoCalc, com a chave privada). Conferir uma
assinatura por abertura do programa leva poucos milissegundos; por isso não vale trazer uma biblioteca de criptografia
para o instalador (D-920). As fórmulas seguem a RFC 8032:
- curva Edwards torcida −x² + y² = 1 + d·x²·y² sobre GF(p), p = 2²⁵⁵ − 19, d = −121665/121666 (5.1);
- ponto em coordenadas estendidas (X, Y, Z, T), x = X/Z, y = Y/Z, x·y = T/Z (5.1.4);
- decodificação do ponto (5.1.3) e a conferência [S]B = R + [k]A, k = SHA-512(R ‖ A ‖ M) mod L (5.1.7).
Não há segredo envolvido na conferência, então não precisa ser de tempo constante.
"""
from __future__ import annotations

import hashlib

P = 2**255 - 19                                            # RFC 8032, 5.1
L = 2**252 + 27742317777372353535851937790883648493        # ordem do subgrupo (5.1)
D = (-121665 * pow(121666, P - 2, P)) % P                  # d = −121665/121666
RAIZ_M1 = pow(2, (P - 1) // 4, P)                          # √−1 mod p (5.1.3, passo 3)

_GY = 4 * pow(5, P - 2, P) % P                             # ponto base B: y = 4/5, x positivo (5.1)


def _recuperar_x(y: int, sinal: int) -> int | None:
    """x a partir de y e do bit de sinal (RFC 8032, 5.1.3, passos 2 a 4); None se não houver ponto."""
    if y >= P:
        return None
    x2 = (y * y - 1) * pow(D * y * y + 1, P - 2, P) % P
    if x2 == 0:
        return None if sinal else 0
    x = pow(x2, (P + 3) // 8, P)
    if (x * x - x2) % P:
        x = x * RAIZ_M1 % P
    if (x * x - x2) % P:
        return None
    if (x & 1) != sinal:
        x = P - x
    return x


_GX = _recuperar_x(_GY, 0)
B = (_GX, _GY, 1, _GX * _GY % P)
NEUTRO = (0, 1, 1, 0)


def _somar(a, b):
    """Soma de pontos em coordenadas estendidas (RFC 8032, 5.1.4)."""
    x1, y1, z1, t1 = a
    x2, y2, z2, t2 = b
    aa = (y1 - x1) * (y2 - x2) % P
    bb = (y1 + x1) * (y2 + x2) % P
    cc = 2 * t1 * t2 * D % P
    dd = 2 * z1 * z2 % P
    e, f, g, h = bb - aa, dd - cc, dd + cc, bb + aa
    return (e * f % P, g * h % P, f * g % P, e * h % P)


def _multiplicar(k: int, ponto):
    resultado = NEUTRO
    while k:
        if k & 1:
            resultado = _somar(resultado, ponto)
        ponto = _somar(ponto, ponto)
        k >>= 1
    return resultado


def _iguais(a, b) -> bool:
    """Igualdade projetiva: x1/z1 = x2/z2 e y1/z1 = y2/z2 (RFC 8032, 6, point_equal)."""
    return (a[0] * b[2] - b[0] * a[2]) % P == 0 and (a[1] * b[2] - b[1] * a[2]) % P == 0


def _decodificar(s: bytes):
    """Ponto de 32 bytes (RFC 8032, 5.1.3)."""
    if len(s) != 32:
        return None
    y = int.from_bytes(s, "little")
    sinal = y >> 255
    y &= (1 << 255) - 1
    x = _recuperar_x(y, sinal)
    if x is None:
        return None
    return (x, y, 1, x * y % P)


def _codificar(ponto) -> bytes:
    x, y, z, _ = ponto
    zi = pow(z, P - 2, P)
    x, y = x * zi % P, y * zi % P
    return int.to_bytes(y | ((x & 1) << 255), 32, "little")


def conferir(chave_publica: bytes, mensagem: bytes, assinatura: bytes) -> bool:
    """True se `assinatura` (64 bytes) de `mensagem` confere com a `chave_publica` (32 bytes). RFC 8032, 5.1.7."""
    if len(chave_publica) != 32 or len(assinatura) != 64:
        return False
    a = _decodificar(chave_publica)
    r = _decodificar(assinatura[:32])
    if a is None or r is None:
        return False
    s = int.from_bytes(assinatura[32:], "little")
    if s >= L:                                             # 5.1.7, passo 1: S fora de [0, L) é recusado
        return False
    k = int.from_bytes(hashlib.sha512(assinatura[:32] + chave_publica + mensagem).digest(), "little") % L
    return _iguais(_multiplicar(s, B), _somar(r, _multiplicar(k, a)))


def publica_da_semente(semente: bytes) -> bytes:
    """Chave pública da semente de 32 bytes (RFC 8032, 5.1.5). Só para testes e para o assistente de chaves."""
    h = hashlib.sha512(semente).digest()
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return _codificar(_multiplicar(a, B))
