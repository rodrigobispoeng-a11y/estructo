"""MET.37: nas elevações, a terça leva a marca e se apoia no topo da tesoura; a chapa solta só sai no eixo dela; o topo do pilar leva o nível.

Oráculo, na mão: galpão de 12 × 15 m, pilares nos eixos 1 e 2 (x = 0 e 12 m) e A a D (de 5 em 5 m): três vãos de terça em cada elevação
longitudinal; as duas são iguais e saem num desenho só, com o calço do X da parede no meio do vão e o nível +6,00 no topo dos pilares."""
import re

import numpy as np
import pytest

from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_elevacoes as me
from tests.test_macros_metalicas_met20d import _completo


@pytest.fixture(scope="module")
def obra():
    p, e, *_ = _completo()
    planos = {}
    do_eixo = me._do_eixo

    def guarda(o, cena, nome, q, d):
        planos[nome] = do_eixo(o, cena, nome, q, d)
        return planos[nome]
    with pytest.MonkeyPatch.context() as m:
        m.setattr(me, "_do_eixo", guarda)
        docs = md.documentos(e, p.criterios)[0]
    return planos, {d.nome: [o.anotacao.texto for o in d.objetos if o.anotacao is not None] for d in docs if d.nome.startswith("Elevação")}


def test_chapa_solta_so_no_eixo_dela(obra):
    planos, _t = obra
    chapas = {nome: [x for x in pl.pecas if x.elemento == "Chapa"] for nome, pl in planos.items()}
    assert {n: len(c) for n, c in chapas.items()} == {"1": 1, "2": 1, "A": 0, "B": 0, "C": 0, "D": 0}
    for nome, x in (("1", 0.0), ("2", 12000.0)):
        meio = np.mean(chapas[nome][0].caixa, 0)
        assert meio[:2] == pytest.approx((x, 2500.0), abs=20.0)


def test_terca_com_marca_e_tesouras_de_topo(obra):
    planos, textos = obra
    [longa] = [t for n, t in textos.items() if "1" in n]
    assert longa.count("TR1") == 3
    assert [len(planos[n].tesouras) for n in ("1", "2", "A", "D")] == [4, 4, 0, 0]


def test_nivel_do_topo_do_pilar_na_tesoura(obra):
    [de_a] = [t for n, t in obra[1].items() if re.search(r"\bA\b", n)]
    assert {"EL. +0,00", "EL. +6,00", "6000"} <= set(de_a)
