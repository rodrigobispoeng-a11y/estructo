"""MET.37: a folha do pilar com as elevações do topo e do pé, a letra das faces e o esquema de localização.

Oráculo, na mão: pilares de 6 m com o pé 50 mm acima do nível (argamassa), a placa de base de 25 mm e 5925 mm de perfil: 50 + 25 + 5925 = 6000 mm.
"""
import math

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_pilar as mpl
from tests.test_macros_metalicas_met20d import _completo


@pytest.fixture(scope="module")
def obra():
    p, e, *_ = _completo()
    return p, e, fb.fabricacao(e, p.criterios)


def _folhas(p, e, **k):
    return {d.aplicacao["marca"]: d for d in md.documentos(e, p.criterios, **k)[0] if str((d.aplicacao or {}).get("marca", "")).startswith("PM.")}


def _textos(d):
    return [x.texto for o in d.objetos for x in (o.anotacao, o.primitiva) if x is not None and getattr(x, "texto", "")]


def test_elevacoes_do_pe_e_do_topo(obra):
    for m in obra[2].pilares:
        (_s0, z0), (_s1, z1) = mpl.niveis(m)
        assert (z0, z1) == pytest.approx((50.0, 6000.0), abs=0.5)


def test_letra_das_faces_na_ordem_das_vistas():
    # olhando de cima, com v para cima e u para a direita: A embaixo, B à esquerda, C em cima, D à direita
    assert [mpl.face_de(n) for n in ((0, 0, -1), (0, -1, 0), (0, 0, 1), (0, 1, 0))] == ["A", "B", "C", "D"]


def test_folha_do_pilar(obra):
    folhas = _folhas(*obra[:2])
    assert len(folhas) == 4
    for marca, d in folhas.items():
        t = _textos(d)
        assert {"EL. +6,00", "EL. +0,05", "(TOPO)", "(PÉ)", "LOCALIZAÇÃO", "N"} <= set(t)
        assert t.count("FACE") == (2 if marca == "PM.1" else 3)      # o PM.1 é igual nas duas mesas: a face C não se repete
        # dois pilares por marca: o nome e a letra A ao lado de cada um
        assert t.count(marca) == 2 + 1


def test_norte_girado(obra):
    for norte in (0.0, math.pi / 2):                              # horário, a partir de Y
        d = _folhas(*obra[:2], norte=norte)["PM.1"]
        n = next(o.anotacao or o.primitiva for o in d.objetos if "N" in (getattr(o.anotacao, "texto", ""), getattr(o.primitiva, "texto", ""))).pontos[0]
        setas = [o.primitiva.pontos for o in d.objetos if o.primitiva is not None and o.primitiva.fechada and len(o.primitiva.pontos) == 3]
        ponta, a, b = (np.array(p) for p in min(setas, key=lambda s: math.dist(s[0], n)))
        v = ponta - (a + b) / 2
        assert tuple(v / np.linalg.norm(v)) == pytest.approx((math.sin(norte), math.cos(norte)), abs=1e-6)
