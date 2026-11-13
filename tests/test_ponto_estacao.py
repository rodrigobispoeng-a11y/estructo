"""Ponto físico da estação com offsets horizontais nas duas pontas (pedido da frente de vigas para o V.1c: viga ligada
ao pilar fora do eixo no pórtico). Oráculo à mão.

Barra da V1 de (0; 0; z0) a (1; 0; z0) (primeira barra da `_grelha_v1`, z0 = 3,0, a cota da Cobertura; abaixo, z relativo a z0), com offset i = (0,15; 0,10; 0) e offset j =
(−0,20; 0,10; −0,25): o trecho deformável vai de A = (0,15; 0,10; 0) a C = (0,80; 0,10; −0,25), L = √(0,65² + 0,25²) =
√0,485 = 0,696419. Na estação x: A + x·(C − A)/L. Em x = L/2: (0,475; 0,10; −0,125). A projeção no eixo da viga
(y = 0, de 0 a 4) dá s = 0,475, diferente de 0,5 (a interpolação entre os nós).
"""
import math
from dataclasses import replace

import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from test_solver_snapshot import _grelha_v1

L = math.sqrt(0.65 ** 2 + 0.25 ** 2)


def snapshot_com_offsets():
    """Fixture reaproveitável (frente de vigas, V.1c): a `_grelha_v1` com offsets horizontais diferentes nas duas pontas
    da barra que começa em x = 0; devolve (snapshot, barra)."""
    s = _grelha_v1()
    b = next(x for x in s.barras if x.tipo == "grelha_viga" and abs(s.no(x.no_i).x) < 1e-9 and abs(s.no(x.no_j).x - 1.0) < 1e-9)
    z0 = s.no(b.no_i).z
    oi = ct.Offset("OI", b.no_i, (0.15, 0.10, 0.0), "face_pilar", (0.15, 0.10, z0), "teste")       # ponto físico global
    oj = ct.Offset("OJ", b.no_j, (-0.20, 0.10, -0.25), "face_pilar", (0.80, 0.10, z0 - 0.25), "teste")
    barras = tuple(replace(x, offset_i="OI", offset_j="OJ") if x.id == b.id else x for x in s.barras)
    s = ct.com_hash(replace(s, barras=barras, offsets=tuple(s.offsets) + (oi, oj)))
    return s, next(x for x in s.barras if x.id == b.id)


@pytest.mark.parametrize("x, esperado", [(0.0, (0.15, 0.10, 0.0)), (L / 2, (0.475, 0.10, -0.125)),
                                         (L, (0.80, 0.10, -0.25))])
def test_ponto_com_offsets_nas_duas_pontas(x, esperado):
    s, b = snapshot_com_offsets()
    z0 = s.no(b.no_i).z
    assert z0 == pytest.approx(3.0)
    assert cm.ponto_da_estacao(s, cm.Estacao(b.id, x, "esq")) == pytest.approx(
        (esperado[0], esperado[1], z0 + esperado[2]), abs=1e-12)


def test_sem_offset_e_a_interpolacao_entre_os_nos():
    s = _grelha_v1()
    b = next(x for x in s.barras if x.tipo == "grelha_viga")
    a, c = s.no(b.no_i), s.no(b.no_j)
    p = cm.ponto_da_estacao(s, cm.Estacao(b.id, 0.25, "dir"))
    assert p == pytest.approx((a.x + 0.25 * (c.x - a.x), a.y, a.z), abs=1e-12)


def test_estacao_fora_do_trecho_e_recusada():
    s, b = snapshot_com_offsets()
    with pytest.raises(ValueError):
        cm.ponto_da_estacao(s, cm.Estacao(b.id, L + 0.01, "dir"))


def test_barra_inexistente_e_elo_rigido_sao_recusados():
    s, b = snapshot_com_offsets()
    with pytest.raises(ValueError):
        cm.ponto_da_estacao(s, cm.Estacao("nenhuma", 0.0, "dir"))
    elo = replace(b, tipo="elo_rigido")
    s = replace(s, barras=tuple(elo if x.id == b.id else x for x in s.barras))
    with pytest.raises(ValueError):
        cm.ponto_da_estacao(s, cm.Estacao(b.id, 0.0, "dir"))
