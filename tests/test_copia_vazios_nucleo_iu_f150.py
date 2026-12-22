"""IU.F150 (20/12/2026): a cópia dos vazios da nervurada no núcleo compilado (`nucleo/src/copias.rs`) igual à referência
em Python (`elementos._copia_dos_vazios` sem o núcleo), item a item: mesmos tipos, mesmos valores (floats pelos bits),
a mesma partilha de objetos (o mesmo vazio duas vezes continua um só; o que já estava no `memo` volta como estava), o
mesmo `memo` no fim e nada da cópia sendo objeto do original (exceto números, textos e a tupla de números do centro,
como no `deepcopy`). Oráculo: a própria referência em Python, que é a resposta oficial."""
from __future__ import annotations

import copy
import os
import random
import struct

import numpy as np
import pytest

from estructo.geometria import nucleo
from estructo.modelo import elementos as el
from estructo.modelo.elementos import NervuraLaje, VazioLaje

rs = nucleo.modulo()
if rs is None and os.environ.get("ESTRUCTO_EXIGIR_NUCLEO") == "1":
    raise RuntimeError("ESTRUCTO_EXIGIR_NUCLEO=1 e a biblioteca estructo_nucleo não foi encontrada")
_precisa = pytest.mark.skipif(rs is None or not hasattr(rs, "copiar_vazios"),
                              reason="estructo_nucleo (Rust) não compilado neste ambiente: a reserva em Python vale")


class _Filho(VazioLaje):
    pass


def _lista(semente: int):
    r = random.Random(semente)
    vazios = []
    for k in range(300):
        tipo = r.random()
        if tipo < 0.7:
            v = VazioLaje((r.uniform(-50, 50), r.uniform(-50, 50)), r.choice([0.0, 0.47, -0.0]), r.uniform(0, 1))
        elif tipo < 0.75:
            v = VazioLaje((1, True), "0.4", None)                    # átomos de outros tipos: simples também
        elif tipo < 0.8:
            v = VazioLaje([r.random(), 2.0], 0.3, 0.3)               # centro em lista: deepcopy
        elif tipo < 0.84:
            v = VazioLaje((np.float64(1.5), 2.0), 0.3, 0.3)          # número do numpy: não é átomo
        elif tipo < 0.88:
            v = VazioLaje((1.0, 2.0), 0.3, 0.3)
            v.extra = {"a": [1, 2]}                                   # atributo fora dos campos
        elif tipo < 0.91:
            v = VazioLaje((1.0, 2.0, 3.0), 0.3, 0.3)                 # tupla de 3
        elif tipo < 0.94:
            v = _Filho((1.0, 2.0), 0.3, 0.3)                          # subclasse: deepcopy
        elif tipo < 0.96:
            v = VazioLaje((1.0, 2.0), 0.3, 0.3)
            del v.__dict__["medida_y"]                                # campo faltando
        elif tipo < 0.98:
            v = {"nao": "vazio", "k": [k]}                            # outro objeto na lista
        else:
            v = vazios[r.randrange(len(vazios))] if vazios else VazioLaje()   # o mesmo objeto de novo
        vazios.append(v)
    return vazios


def _forma(x, vistos):
    """Tipos, valores (floats pelos bits) e partilha (ordem da 1ª vez que cada objeto não-átomo aparece)."""
    if isinstance(x, float):
        return ("f", struct.pack("<d", x))
    if x is None or isinstance(x, (bool, int, str, np.floating)):
        return (type(x).__name__, repr(x))
    if id(x) in vistos:
        return ("ref", vistos[id(x)])
    vistos[id(x)] = len(vistos)
    if isinstance(x, dict):
        return ("dict", tuple((k, _forma(v, vistos)) for k, v in x.items()))
    if isinstance(x, (list, tuple)):
        return (type(x).__name__, tuple(_forma(v, vistos) for v in x))
    return (type(x).__name__, _forma(vars(x), vistos))


def _copiar(vazios, memo, com_nucleo: bool):
    antes = el._copiar_vazios_rs
    el._copiar_vazios_rs = rs.copiar_vazios if com_nucleo else None
    try:
        return el._copia_dos_vazios(vazios, memo)
    finally:
        el._copiar_vazios_rs = antes


@_precisa
@pytest.mark.parametrize("semente", range(6))
def test_nucleo_igual_a_referencia(semente):
    vazios = _lista(semente)
    pre = VazioLaje((9.0, 9.0), 1.0, 1.0)                           # já copiado antes (no memo): volta como estava
    vazios.insert(5, vazios[3])
    copias = []
    for com in (False, True):
        memo = {id(vazios[3]): pre}
        nova = _copiar(vazios, memo, com)
        copias.append((nova, memo))
    (ref, memo_ref), (rs_, memo_rs) = copias
    assert _forma(ref, {}) == _forma(rs_, {})
    assert ref[3] is pre and rs_[3] is pre and rs_[5] is pre
    assert [type(a) for a in ref] == [type(b) for b in rs_]
    # a mesma partilha com o original: o que a referência reaproveita (centro em tupla de átomos), o núcleo também
    assert [a is b for a, b in zip(ref, vazios)] == [a is b for a, b in zip(rs_, vazios)]
    assert [getattr(a, "centro", None) is getattr(b, "centro", None) for a, b in zip(ref, vazios)] == \
        [getattr(a, "centro", None) is getattr(b, "centro", None) for a, b in zip(rs_, vazios)]
    # o memo: as mesmas chaves (ids do original) e, para cada uma, a cópia na mesma posição da lista nova
    assert set(memo_ref) - {id(memo_ref)} == set(memo_rs) - {id(memo_rs)}     # (o `_keep_alive` fica em id(memo))
    pos_ref = {id(x): k for k, x in enumerate(ref)}
    pos_rs = {id(x): k for k, x in enumerate(rs_)}
    for chave in memo_ref:
        if chave in (id(memo_ref), id(vazios)) or not isinstance(memo_ref[chave], (VazioLaje, dict)):
            continue
        assert pos_ref.get(id(memo_ref[chave])) == pos_rs.get(id(memo_rs[chave]))
    assert memo_rs[id(vazios)] is rs_ and memo_ref[id(vazios)] is ref
    # independência
    k = next(i for i, v in enumerate(vazios) if type(v) is VazioLaje and v is not vazios[3])
    rs_[k].medida_x = 123.0
    assert vazios[k].medida_x != 123.0


@_precisa
def test_nervura_inteira_igual_com_e_sem_nucleo():
    n = NervuraLaje(capa=0.06, vazios=_lista(11)[:200], capiteis=[[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)]])
    a = None
    for com in (False, True):
        antes = el._copiar_vazios_rs
        el._copiar_vazios_rs = rs.copiar_vazios if com else None
        try:
            c = copy.deepcopy(n)
        finally:
            el._copiar_vazios_rs = antes
        if a is None:
            a = c
    assert _forma(a, {}) == _forma(c, {}) and c == n and c.vazios is not n.vazios


def test_sem_nucleo_usa_a_referencia(monkeypatch):
    monkeypatch.setattr(el, "_copiar_vazios_rs", None)
    vazios = [VazioLaje((1.0, 2.0), 0.3, 0.3)] * 2
    nova = el._copia_dos_vazios(vazios, {})
    assert nova[0] is nova[1] and nova[0] == vazios[0] and nova[0] is not vazios[0]
