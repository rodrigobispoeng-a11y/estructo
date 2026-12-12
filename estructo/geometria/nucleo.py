"""Núcleo compilado das primitivas geométricas (ADR-0017), com o Python como reserva.

A biblioteca `estructo_nucleo` (Rust, PyO3, pasta `nucleo/`) repete operação por operação as funções de referência
em Python, que continuam no lugar e são a resposta oficial:

- `ponto_no_poligono` e `Regiao.dentro` = `poligonos.ponto_no_poligono` e `encontros._dentro`;
- `clip_positive`, `clip_convex`, `moments` e `momentos_recorte_convexo` = `sapatacalc.geometry.clip_positive`,
  `sapatacalc.design._clip_convex`, `sapatacalc.geometry.moments` e `_momentos(_clip_convex(...))`;
- `fora` = o laço de `recorte_malha._fora` depois da triagem das peças.

O resultado é igual bit a bit (tests/test_nucleo_rust.py compara as duas versões em milhares de casos). Sem a
biblioteca (não compilada, ou `ESTRUCTO_NUCLEO=python` no ambiente), tudo roda na referência em Python.
"""
from __future__ import annotations

import os

_rs = None
if os.environ.get("ESTRUCTO_NUCLEO", "").strip().lower() != "python":
    try:
        import estructo_nucleo as _rs  # noqa: F401  (biblioteca compilada, opcional)
    except ImportError:          # sem a biblioteca: reserva em Python
        _rs = None

DISPONIVEL = _rs is not None
VERSAO = getattr(_rs, "VERSAO", None)


def modulo():
    """O módulo compilado, ou None quando a reserva em Python está em uso."""
    return _rs


# --- PG.R2 (11/12/2026): laços do numpy para a seção dos pilares ---------------------------------------------------
# A seção compilada (`SecaoNucleo`, integracao.esforcos) precisa de `v ** 3` e de `np.hypot` com o MESMO valor do numpy,
# que escolhe a rotina de potência conforme o processador (SVML com AVX-512 no Linux; a da biblioteca C nos demais).
# Por isso o núcleo chama o próprio laço `dd->d` do ufunc: o endereço sai da estrutura do ufunc (PyUFuncObject do
# numpy 2.x) e só é usado depois de conferido contra o próprio numpy em vetores de vários tamanhos.
_LACOS: object = ...


def _laco_do_ufunc(ufunc, nome: bytes):
    import ctypes as C

    import numpy as np
    base = id(ufunc)
    ints = [C.c_int.from_address(base + 16 + 4 * i).value for i in range(4)]
    if ints[:3] != [2, 1, 3]:
        return None
    funcoes = C.c_void_p.from_address(base + 32).value
    dados = C.c_void_p.from_address(base + 40).value
    ntipos = C.c_int.from_address(base + 48).value
    nome_c = C.c_void_p.from_address(base + 56).value
    tipos = C.c_void_p.from_address(base + 64).value
    if not (funcoes and tipos and nome_c and 0 < ntipos < 256) or C.string_at(nome_c) != nome:
        return None
    tab = C.string_at(tipos, 3 * ntipos)
    d = np.dtype("d").num
    for i in range(ntipos):
        if tab[3 * i:3 * i + 3] == bytes([d, d, d]):
            f = C.c_void_p.from_address(funcoes + 8 * i).value
            dd = C.c_void_p.from_address(dados + 8 * i).value if dados else None
            return (f, dd or 0) if f else None
    return None


def _confere(laco, ref, y: float) -> bool:
    import numpy as np
    rng = np.random.default_rng(20261211)
    for n in (1, 2, 3, 7, 8, 9, 15, 16, 17, 24, 31, 33, 72, 96, 127, 128, 129, 200, 777, 1000):
        for escala in (1e-6, 1e-2, 1.0, 1e3):
            x = rng.standard_normal(n) * escala
            r = np.asarray(_rs.laco_numpy(laco, x.tolist(), y), dtype=float)
            if not np.array_equal(r.view(np.uint64), ref(x, y).view(np.uint64)):
                return False
    return True


def lacos_numpy():
    """((potência), (hipotenusa)) do numpy para o núcleo da seção, ou None (seção fica no Python)."""
    global _LACOS
    if _LACOS is ...:
        _LACOS = None
        if _rs is not None and hasattr(_rs, "SecaoNucleo"):
            try:
                import numpy as np
                pot, hip = _laco_do_ufunc(np.power, b"power"), _laco_do_ufunc(np.hypot, b"hypot")
                if (pot and hip and _confere(pot, lambda x, y: x ** 3, 3.0)
                        and _confere(hip, lambda x, y: np.hypot(x, np.full_like(x, y)), 0.37)
                        and all(float(np.hypot(a, b)) == _rs.laco_numpy(hip, [a], b)[0]
                                for a, b in ((3.0, 4.0), (1e-300, 2e-300), (0.1, 0.7), (-2.5, 1e-9)))):
                    _LACOS = (pot, hip)
            except Exception:            # noqa: BLE001 (estrutura do numpy diferente: a seção fica no Python)
                _LACOS = None
    return _LACOS
