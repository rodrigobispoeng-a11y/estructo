"""MET.37: o símbolo do filete de cada chapa do conjunto, uma vez, onde ela encosta no perfil.

Oráculo, na mão: o conjunto do galpão de exemplo tem a placa de base B1 e as chapas CH1 (na mesa) e CH2 (na alma), as três com filete de 5 mm em
toda a volta: três símbolos, cada um com o círculo, o triângulo e o 5.
"""
import numpy as np
import pytest

from estructo.aplicacoes import metalica_conjuntos as mj
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes.metalica_folha import N_SOLDA


def _da_solda(d, tipo):
    return [o for o in d.objetos if o.nivel == N_SOLDA and tipo in (getattr(o.primitiva, "tipo", ""), getattr(o.anotacao, "tipo", ""))]


def test_um_simbolo_por_chapa_do_conjunto():
    from tools.bench.capturar_met25 import montar
    p, e, _h, _v = montar()
    d = next(d for d in md.documentos(e, p.criterios)[0] if {"CH1", "CH2"} <= {getattr(o.anotacao, "texto", "") for o in d.objetos if o.anotacao})
    assert len(_da_solda(d, "Círculo")) == 3
    textos = [x.texto for o in d.objetos if o.nivel == N_SOLDA for x in (o.anotacao, o.primitiva) if x is not None and getattr(x, "texto", "")]
    assert textos.count("5") == 3


def test_ponto_onde_a_chapa_encosta():
    alma = [[(-5.0, -100.0), (5.0, -100.0), (5.0, 100.0), (-5.0, 100.0)]]
    u, w = mj._ponto_do_encosto(np.array([[5.0, -6.0], [150.0, 6.0]]), alma)               # 12 mm de chapa na face da alma, no meio
    assert (u, w) == pytest.approx((5.0, 0.0), abs=0.01)
    assert mj._ponto_do_encosto(np.array([[30.0, -6.0], [150.0, 6.0]]), alma) is None       # longe da alma
