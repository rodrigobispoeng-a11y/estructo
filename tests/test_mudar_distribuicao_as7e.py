"""AS.7e: mudar a distribuição de um grupo de furos, parafusos ou chumbadores já lançado. Contas à mão, na chapa de 600 × 400 deitada."""
from __future__ import annotations

import math
from dataclasses import replace

import pytest
from test_ajuste_de_pecas_met34 import achar, chapa
from test_macros_de_ligacao_met28 import g  # noqa: F401
from test_trabalho_em_chapas_as7 import O, X, Y, refazer, ret

from estructo.aplicacao import catalogo as cat
from estructo.aplicacoes import distribuicao_de_furos as df
from estructo.aplicacoes import lancar_pecas as lp
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import ajuste_de_pecas as aj
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import vistas_trabalho as vt
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario

Z = (0.0, 0.0, 1.0)
CIMA = vt.VistaTrabalho("Cima", O, X, Y)
V = lp.ValoresDosParafusos(objeto=lp.FUROS, furo=18.0)


@pytest.fixture
def m(g):  # noqa: F811
    g.c = chapa(g, "C1", O, X, Y, ret(0.6, 0.4), 9.5, ps.CENTRADA)
    return g


def lancar(m, pontos, **valores):
    feito = lp.parafusos(m.e, CIMA, pontos, replace(V, **valores))
    refazer(m, feito.diferenca)
    return achar(m, feito.ids[0])


def mudar(m, p, **campos):
    refazer(m, df.mudar(m.e, [p.id], **campos))
    return achar(m, p.id)


def no_plano(p):
    """mm, na chapa, em ordem."""
    return sorted((round(1000 * (q[0] - O[0]), 1) + 0.0, round(1000 * (q[1] - O[1]), 1) + 0.0) for q in p.lugares)


# --- o que o grupo guarda -----------------------------------------------------------------------------------------------
def test_o_grupo_guarda_de_onde_veio(m):
    p = lancar(m, [(0.3, 0.2)], linhas=2, colunas=3, passo_v=0.1, passo_h=0.08)
    d = df.atual(m.e, p)
    assert (d["arranjo"], d["linhas"], d["colunas"], d["passo_v"], d["passo_h"]) == (lp.RETANGULAR, 2, 3, 0.1, 0.08)
    volta = de_dicionario(para_dicionario(m.projeto)).edificios[0].parafusos_metalicos[-1]
    assert volta.distribuicao == p.distribuicao and df.atual(m.e, volta) == d
    p = lancar(m, [(0.1, 0.1), (0.4, 0.3)], arranjo=lp.NO_RETANGULO)
    d = df.atual(m.e, p)
    assert (d["arranjo"], round(d["largura"], 6), round(d["altura"], 6)) == (lp.NO_RETANGULO, 0.3, 0.2)
    # raio pelo segundo ponto: 30 e 40 dão 50, a 53,13°
    p = lancar(m, [(0.3, 0.2), (0.33, 0.24)], arranjo=lp.CIRCULAR, circulo=None, quantidade=4, furo=10.0)
    d = df.atual(m.e, p)
    assert d["circulo"] == pytest.approx(0.1) and d["inicio"] == pytest.approx(math.degrees(math.atan2(4, 3)))


def test_passo_e_linhas_com_o_centro_no_lugar(m):
    p = lancar(m, [(0.3, 0.2)], linhas=2, colunas=2)
    p = mudar(m, p, passo_h=0.12, linhas=3)
    # 3 linhas a 70 e 2 colunas a 120, em volta de (300, 200)
    assert no_plano(p) == [(240, 130), (240, 200), (240, 270), (360, 130), (360, 200), (360, 270)]
    assert len(pa.furos_da_chapa(m.e, m.c)) == 6 and p.furo == 18.0 and p.nome == "FU1"


def test_do_canto_o_canto_fica(m):
    p = lancar(m, [(0.0, 0.0)], arranjo=lp.CANTO, borda_v=0.05, borda_h=0.04)
    assert no_plano(p) == [(40, 50), (40, 120), (110, 50), (110, 120)]
    p = mudar(m, p, borda_h=0.06, colunas=3)
    assert no_plano(p) == [(60, 50), (60, 120), (130, 50), (130, 120), (200, 50), (200, 120)]


def test_retangulo_e_a_medida_dada(m):
    p = lancar(m, [(0.1, 0.1), (0.5, 0.3)], arranjo=lp.NO_RETANGULO, borda_v=0.05, borda_h=0.05)
    p = mudar(m, p, largura=0.5)                             # 100 a 500 passa a 50 a 550, com o meio em 300
    assert no_plano(p) == [(100, 150), (100, 250), (500, 150), (500, 250)]
    antes = no_plano(p)
    p = mudar(m, p, medida=lp.PELO_PASSO)                    # a outra medida, nos mesmos lugares
    d = df.atual(m.e, p)
    assert no_plano(p) == antes and (d["passo_h"], d["passo_v"]) == pytest.approx((0.4, 0.1))
    assert no_plano(mudar(m, p, passo_h=0.2)) == [(200, 150), (200, 250), (400, 150), (400, 250)]


def test_polar_muda_o_circulo_e_a_quantidade(m):
    p = lancar(m, [(0.3, 0.2)], arranjo=lp.CIRCULAR, quantidade=6)
    p = mudar(m, p, quantidade=4, circulo=0.3)
    assert no_plano(p) == [(150, 200), (300, 50), (300, 350), (450, 200)]
    p = mudar(m, p, inicio=45.0, abertura=90.0, quantidade=2)
    assert no_plano(p) == [(193.9, 306.1), (406.1, 306.1)]    # 150 · cos 45° = 106,1


def test_de_uma_distribuicao_para_outra(m):
    p = lancar(m, [(0.3, 0.2)], linhas=2, colunas=2, passo_v=0.06, passo_h=0.08)
    for arranjo in (lp.CANTO, lp.NO_RETANGULO, lp.RETANGULAR):       # as três dizem os mesmos lugares
        p = mudar(m, p, arranjo=arranjo)
        assert no_plano(p) == [(260, 170), (260, 230), (340, 170), (340, 230)] and df.atual(m.e, p)["arranjo"] == arranjo
    p = mudar(m, p, arranjo=lp.CIRCULAR)                     # o círculo passa pelos cantos: 60 e 80 dão 100
    d = df.atual(m.e, p)
    assert d["quantidade"] == 4 and d["circulo"] == pytest.approx(0.1) and no_plano(p) == [(250, 200), (300, 150), (300, 250), (350, 200)]
    p = mudar(m, p, arranjo=lp.RETANGULAR)
    xs, ys = zip(*no_plano(p))
    assert len(p.lugares) == 4 and (min(xs) + max(xs)) / 2 == 300 and (min(ys) + max(ys)) / 2 == 200


# --- depois de mexer nas peças ------------------------------------------------------------------------------------------
def test_acompanha_mover_girar_e_espelhar(m):
    p = lancar(m, [(0.0, 0.0)], arranjo=lp.CANTO, linhas=1, colunas=2, borda_v=0.05, borda_h=0.04, passo_h=0.1)
    m.h.executar(aj.girar(m.e, [m.c.id], CIMA, math.radians(90)))
    p = mudar(m, achar(m, p.id), colunas=3)
    # girado de 90° em volta do canto: (x, y) → (−y, x)
    assert no_plano(p) == [(-50, 40), (-50, 140), (-50, 240)] and len(pa.furos_da_chapa(m.e, achar(m, m.c.id))) == 3
    m.h.executar(cm.mover(m.e, [m.c.id], 1.0, 0.0))
    p = mudar(m, achar(m, p.id), borda_h=0.06)
    assert no_plano(p) == [(950, 60), (950, 160), (950, 260)]
    m.h.executar(aj.espelhar(m.e, [m.c.id], vt.VistaTrabalho("", (O[0], O[1], O[2]), Y, Z), True))
    p = m.e.parafusos_metalicos[-1]
    assert no_plano(p) == [(-950, 60), (-950, 160), (-950, 260)] and df.atual(m.e, p)["arranjo"] == lp.CANTO
    assert no_plano(mudar(m, p, colunas=1)) == [(-950, 60)]


def test_grupo_antigo_reconhecido_pelos_lugares(m):
    p = lancar(m, [(0.3, 0.2)], linhas=2, colunas=3, passo_v=0.1, passo_h=0.08)
    p.distribuicao = {}                                      # lançado antes, vindo de um arquivo ou de uma macro
    d = df.atual(m.e, p)
    assert (d["arranjo"], d["linhas"], d["colunas"], d["passo_v"], d["passo_h"]) == (lp.RETANGULAR, 2, 3, pytest.approx(0.1), pytest.approx(0.08))
    p = mudar(m, p, passo_v=0.2)
    assert no_plano(p) == [(220, 100), (220, 300), (300, 100), (300, 300), (380, 100), (380, 300)]
    p = lancar(m, [(0.3, 0.2)], arranjo=lp.CIRCULAR, quantidade=5, inicio=90.0)
    p.distribuicao = {}
    d = df.atual(m.e, p)
    assert (d["arranjo"], d["quantidade"], d["circulo"]) == (lp.CIRCULAR, 5, pytest.approx(0.2))
    antes = no_plano(p)
    mudar(m, p, circulo=0.3)
    assert no_plano(mudar(m, p, circulo=0.2)) == antes


def test_lugares_mudados_por_fora_deixam_de_valer(m):
    p = lancar(m, [(0.3, 0.2)], linhas=2, colunas=2)
    p.lugares = [*p.lugares[:3], (p.lugares[3][0] + 0.03, *p.lugares[3][1:])]
    assert df.atual(m.e, p) is None
    p = mudar(m, p, arranjo=lp.RETANGULAR, linhas=1, colunas=1)      # dá para distribuir de novo, no meio deles
    assert no_plano(p) == [(315, 200)]


def test_um_furo_so_segue_os_lados_da_chapa(m):
    s = math.sqrt(0.5)
    girada = chapa(m, "C2", (30.0, 0.0, 10.0), (s, s, 0.0), (-s, s, 0.0), ret(0.4, 0.4), 9.5, ps.CENTRADA)
    p = ps.ParafusosMetalicos("PF9", lugares=[girada.ponto(0.2, 0.2)], direcao=(0.0, 0.0, -1.0))
    m.e.parafusos_metalicos.append(p)
    p = mudar(m, p, colunas=2, passo_h=0.1)
    assert sorted(tuple(round(c, 3) for c in girada.no_plano(q)[:2]) for q in p.lugares) == [(0.15, 0.2), (0.25, 0.2)]


# --- o que não se faz ---------------------------------------------------------------------------------------------------
def test_recusas(m):
    p = lancar(m, [(0.3, 0.2)], linhas=2, colunas=2)
    for campos, motivo in (({"passo_h": 0.015}, "se sobrepõem"), ({"passo_h": 5.0}, "não há peça"), ({"linhas": 0}, "fora do intervalo"),
                           ({"arranjo": "Espiral"}, "desconhecid"), ({"voltas": 2}, "voltas")):
        with pytest.raises(cm.ComandoRecusado, match=motivo):
            df.mudar(m.e, [p.id], **campos)
    with pytest.raises(cm.ComandoRecusado, match="nada a mudar"):
        df.mudar(m.e, [p.id], linhas=2)
    with pytest.raises(cm.ComandoRecusado, match="grupo de furos"):
        df.mudar(m.e, [m.c.id], linhas=2)


def test_a_boca_escareada_acompanha_os_furos(m):
    from estructo.modelo import trabalho_em_chapas as tc
    p = lancar(m, [(0.3, 0.2)], linhas=1, colunas=2)
    refazer(m, tc.escarear(m.e, [m.c.id], 36.0, 90.0, ps.CHANFRO_NA_FRENTE))
    assert len(pa.escareados_da_chapa(m.e, achar(m, m.c.id))) == 2
    mudar(m, p, colunas=3, passo_h=0.1)
    c = achar(m, m.c.id)
    assert sorted(round(1000 * e[0]) for e in pa.escareados_da_chapa(m.e, c)) == [200, 300, 400] and len(c.escareados) == 3


def test_pela_ia(m):
    p = lancar(m, [(0.3, 0.2)], linhas=2, colunas=2)
    refazer(m, cat.CATALOGO["mudar_distribuicao_dos_furos"].funcao(m.e, [p.id], colunas=1, passo_y=0.1))
    assert no_plano(achar(m, p.id)) == [(300, 150), (300, 250)]


# --- da revisão ---------------------------------------------------------------------------------------------------------
def test_as_bocas_de_dois_grupos_que_trocam_de_lugar(m):
    from estructo.modelo import trabalho_em_chapas as tc
    a, b = (lancar(m, [(x, 0.2)], linhas=1, colunas=2, passo_h=0.1) for x in (0.2, 0.4))
    refazer(m, tc.escarear(m.e, [m.c.id], 36.0, 90.0, ps.CHANFRO_NA_FRENTE))
    refazer(m, df.mudar(m.e, [a.id, b.id], passo_h=0.3))             # um furo novo de cada grupo cai onde havia um do outro
    c = achar(m, m.c.id)
    assert sorted(round(1000 * e[0]) for e in pa.escareados_da_chapa(m.e, c)) == [50, 250, 350, 550] and len(c.escareados) == 4


def test_da_grade_cheia_para_o_polar_o_circulo_cresce(m):
    grande = chapa(m, "C2", (40.0, 0.0, 10.0), X, Y, ret(1.0, 1.0), 9.5, ps.CENTRADA)
    p = ps.ParafusosMetalicos("PF9", lugares=[grande.ponto(0.36 + 0.07 * i, 0.36 + 0.07 * k) for k in range(5) for i in range(5)], direcao=(0.0, 0.0, -1.0))
    m.e.parafusos_metalicos.append(p)
    p = mudar(m, p, arranjo=lp.CIRCULAR)
    # 2,7 × 19,05 = 51,4 mm entre 25 parafusos: 51,4 / sen(180°/25) = 410,4 mm, e a diagonal da grade só tem 396
    assert len(p.lugares) == 25 and p.distribuicao["circulo"] == pytest.approx(0.415)
