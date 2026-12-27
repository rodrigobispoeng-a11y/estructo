"""MET.22h: no 3D com as peças exatas, a ponta que a ligação típica corta sai cortada também na viga inclinada e no perfil que tem a outra ponta lançada.

Contas à mão, em mm, com o catálogo Gerdau: pilares HP 250 × 62,0 (tw 10,5) em x = 0, 6000 e 12000, com a V1 chegando à alma deles por uma chapa de
topo de 16. De cada eixo de pilar saem 10,5 / 2 + 16 = 21,25."""
from __future__ import annotations

import math

import numpy as np
import pytest
from test_macros_de_ligacao_met28 import fazer, galpao
from test_macros_de_ligacao_met28c import inclinar

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import metalica_3d as m3
from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_desenho as md
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria.solidos import solidos_do_edificio
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from tools.bench.capturar_met21b import galpao as galpao_contraventado

FORA = 10.5 / 2 + 16.0


@pytest.fixture
def g():
    return galpao()


def _no_3d(e, criterios) -> m3.Detalhe3D:
    return m3.montar(md.montar(e, criterios), solidos_do_edificio(e))


def _xs(d, viga) -> list[float]:
    """mm: os planos em x em que os trechos do perfil acabam, um a um."""
    assert viga.id in d.trocados
    s = next(s for s in d.solidos if s.elemento_id == viga.id and s.id.endswith(":perfil"))
    x = np.unique(np.round(1000 * np.array(s.vertices)[:, 0], 1))
    return [float(v) for v in x if min(abs(v - k * 6000.0) for k in range(3)) < 100.0]


PONTAS = [FORA, 6000.0 - FORA, 6000.0 + FORA, 12000.0 - FORA]


@pytest.mark.parametrize("queda", [0.5, -0.5])
def test_viga_inclinada(g, queda):
    """As chapas são a prumo, e o corte também: as pontas ficam nos mesmos planos da viga em nível."""
    inclinar(g, g.v1, queda)
    d = _no_3d(g.e, g.projeto.criterios)
    assert _xs(d, g.v1) == pytest.approx(PONTAS, abs=0.1)
    s = next(s for s in d.solidos if s.elemento_id == g.v1.id and s.id.endswith(":perfil"))
    # o eixo cai 500 em 12 m; o perfil de 310 tem 310 / cos θ a prumo
    anda = 500.0 * (1.0 - 2 * FORA / 12000.0) + 310.0 * math.hypot(1.0, 500.0 / 12000.0)
    assert 1000 * (s.z1 - s.z0) == pytest.approx(anda, abs=0.5)


@pytest.mark.parametrize("queda", [0.0, 0.5])
def test_uma_ponta_lancada_e_as_outras_tipicas(g, queda):
    if queda:
        inclinar(g, g.v1, queda)
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, espessura=25.0)
    d = _no_3d(g.e, g.projeto.criterios)
    assert _xs(d, g.v1) == pytest.approx([10.5 / 2 + 25.0, *PONTAS[1:]], abs=0.1)
    # a chapa lançada continua a do modelo, uma vez só
    c = next(c for c in g.e.chapas_metalicas if c.id == x.criadas["CH"])
    canto = np.array(c.ponto(*c.contorno[0], c.faixa[0]))
    assert not any((np.linalg.norm(np.array(s.vertices) - canto, axis=1) < 0.0005).any() for s in d.solidos)


def test_viga_soldada_de_fabrica_num_pilar_e_tipica_nos_outros(g):
    """Soldada no P1 ela é uma peça do conjunto dele, e vai até a alma; nos outros dois pilares, para na chapa de topo."""
    g.e.soldas_metalicas.append(ps.SoldaMetalica("S1", principal=g.p1.id, secundarias=[g.v1.id], perna=6.0))
    d = _no_3d(g.e, g.projeto.criterios)
    assert _xs(d, g.v1) == pytest.approx([10.5 / 2, *PONTAS[1:]], abs=0.1)


def test_barra_com_uma_chapa_de_no_lancada():
    """Contraventamento em cantoneira, com a chapa de baixo lançada: no 3D, as duas pontas param nas chapas, como na peça da fabricação."""
    p, e = galpao_contraventado()
    contra = [b for b in e.barras_metalicas if b.funcao == "Contraventamento"]
    for b in contra:
        b.perfil = 'L 2" × 1/4"'
    b = contra[0]
    pilar = next(q for q in e.pilares if (q.x, q.y) == b.inicio[:2])
    cm.Historico(p).executar(lgm.lancar(e, gl.candidatas(e, lgm.NO, [pilar.id, b.id], {})))
    baixo, cima = _pontas(_no_3d(e, p.criterios), b)
    assert b.id in {i for x in e.ligacoes_metalicas for i in x.pecas}
    assert baixo > 0.0 and cima < b.comprimento - 0.1
    v = next(v for v in mc.montar(e, fb.fabricacao(e, p.criterios), fb.regras(e, p.criterios)).pecas if v.elemento_id == b.id)
    assert cima - baixo == pytest.approx(float(np.linalg.norm(np.subtract(*v.pontas))) / 1000, abs=0.002)


def _pontas(d, b) -> tuple[float, float]:
    """m, do começo da barra, no eixo dela."""
    assert b.id in d.trocados
    s = (np.array(next(s for s in d.solidos if s.elemento_id == b.id and s.id.endswith(":perfil")).vertices) - b.inicio) @ (np.subtract(b.fim, b.inicio) / b.comprimento)
    return float(s.min()), float(s.max())
