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
