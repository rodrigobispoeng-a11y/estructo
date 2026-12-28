"""MET.25w: as chapas nas mesas da viga no pilar de tubo retangular (D-4393).

A viga W 310 × 38,7 (d 310, bf 165 mm) chega à face de 300 ou à de 200 mm do TR 300 × 200 × 9,50, com chapas de 12,5 mm: de meio a meio delas, 310 + 12,5 = 322,5 mm, o braço do
momento. O canto do tubo tem 2t = 19 mm de raio: a parte plana da face de 200 tem 162 mm, e nela as chapas têm 160. A flexão da parede é a conta à mão da MET.25r (tabela 7.13 da EN 1993-1-8 e Johansen), com a largura e a espessura da chapa no lugar das da mesa.
"""
from __future__ import annotations

import math

import numpy as np
import pytest
from test_chapas_de_mesa_no_tubo_met25u import BRACO, CHAPA, FLEXAO, METAL, PUNCAO, T, _acos, _ligar, _pontos
from test_misula_na_alma_met25n import _chapas, _solda
from test_parede_do_tubo_met25r import _a_mao
from test_reforco_da_alma_met25g import _conta
from test_soldas_do_modelo_met25b import _verificador_falso
from test_viga_na_alma_met25o import _momento

from estructo.aplicacoes import choques_da_ligacao as ch
from estructo.aplicacoes import ligar_pecas as lp
from estructo.aplicacoes import mesas_no_tubo as mt
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm

TUBO, T0 = "TR 300 × 200 × 9,50", 9.5
LIVRES = {"largura_cima": None, "largura_baixo": None}
NA_DE_200 = {"largura_cima": 160.0, "largura_baixo": 160.0}


def _momento_a(graus: float, M: float):
    a = math.radians(graus)
    return [0.0, 0.0, 0.0], [-M * math.sin(a), M * math.cos(a), 0.0]


# --- a geometria --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("graus, face", [(0.0, 100.0), (90.0, 150.0), (180.0, 100.0), (270.0, 150.0)])
@pytest.mark.parametrize("prender", [lgm.PARAFUSADA, lgm.SOLDADA])
def test_as_chapas_encostam_na_face(graus, face, prender):
    """A face de 300 mm está a 100 do eixo do tubo, e a de 200, a 150. A borda é reta e as três chapas param nela."""
    g, _p, _v = _ligar(graus, pilar=TUBO, prender=prender, **(NA_DE_200 if prender == lgm.PARAFUSADA else {}))
    a = math.radians(graus)
    chapas = _chapas(g)
    assert set(chapas) == {"CM1", "CM2", "CA"}                                             # dentro do tubo não há enrijecedor
    for nome, c in chapas.items():
        q = _pontos(c)
        x = q[:, 0] * math.cos(a) + q[:, 1] * math.sin(a)
        assert len(q) == 4 and x.min() == pytest.approx(face, abs=0.01) and np.sum(x < face + 0.01) == 2, nome
    assert _pontos(chapas["CM1"])[:, 2] == pytest.approx(155 + T / 2, abs=0.01) and _pontos(chapas["CM2"])[:, 2] == pytest.approx(-155 - T / 2, abs=0.01)
    [x] = g.e.ligacoes_metalicas
    assert not x.problema and not ch.da_ligacao(g.e, x, gl.gerar(g.e, x))


@pytest.mark.parametrize("graus, prender, larguras", [
    (0.0, lgm.PARAFUSADA, (165, 165)), (90.0, lgm.PARAFUSADA, (160, 160)),
    (90.0, lgm.SOLDADA, (135, 135)),                                                       # a mesa, 165, menos 30 do cordão: a de baixo teria 195, e não cabe
    (0.0, lgm.SOLDADA, (195, 195)),                                                        # 135 é menos que a metade da face de 300
])
def test_as_larguras_automaticas_ficam_na_faixa_da_norma(graus, prender, larguras):
    g, _p, _v = _ligar(graus, pilar=TUBO, prender=prender, **LIVRES)
    a = math.radians(graus)
    u = np.array([-math.sin(a), math.cos(a), 0.0])
    assert tuple(round(float(np.ptp(_pontos(_chapas(g)[n]) @ u))) for n in ("CM1", "CM2")) == larguras


@pytest.mark.parametrize("graus, y, v", [(90.0, 0.0, {**NA_DE_200, "largura_cima": 165.0}), (90.0, 0.030, NA_DE_200)])
def test_a_chapa_que_sai_da_face_se_recusa(graus, y, v):
    """Na face de 200 mm: a de 165, e a de 160 com a viga a 30 mm do eixo (80 + 30 = 110 > 81)."""
    with pytest.raises((cm.ComandoRecusado, lgm.LigacaoInvalida), match="não cabe na parte plana"):
        _ligar(graus, pilar=TUBO, y=y, **v)


# --- as soldas ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("graus, b0, B", [(0.0, 300.0, 165.0), (90.0, 200.0, 160.0)])
def test_o_momento_vai_pelas_chapas(graus, b0, B):  # noqa: N803
    g, p, (b,) = _ligar(graus, pilar=TUBO, largura_cima=B, largura_baixo=B)
    v = _verificador_falso(g, {b.id: _momento_a(graus, 20.0)})
    fy, fy_chapa = _acos(v, g, p)
    P, efetiva = 20 / BRACO, min(10 * T0 / b0 * fy * T0 / (fy_chapa * T), 1.0)
    for nome in ("CM1", "CM2"):
        x = _solda(v, g, "P", nome)
        assert (_conta(x, FLEXAO).sd, _conta(x, FLEXAO).rd) == (pytest.approx(P, rel=1e-3), pytest.approx(_a_mao(b0, B, T, fy, d=1000 * BRACO), rel=1e-3))
        assert _conta(x, PUNCAO).rd == pytest.approx(0.60 * fy * T0 * (2.2 * T + 2.2 * min(10 * T0 / b0, 1.0) * B) / 1.1 / 1000, rel=1e-3)      # modo D
        assert _conta(x, CHAPA).rd == pytest.approx(efetiva * B * T * fy_chapa / 1.1 / 1000, rel=1e-3)                                             # modo E
        assert x.comprimento == pytest.approx(2 * B, abs=0.5) and _conta(x, METAL).sd == pytest.approx(P / (2 * B / 1000) / efetiva, rel=2e-3)
        assert mt.SO_A_CALCULADORA in "; ".join(x.avisos)
    x = _solda(v, g, "P", "CA")
    assert x.situacao == sm.SEM_ESFORCO


def test_a_faixa_da_norma():
    """b0/t: 300/9,5 = 31,6 passa de 30, e 200/9,5 = 21,1 não."""
    for graus, atende in ((0.0, False), (90.0, True)):
        g, _p, (b,) = _ligar(graus, pilar=TUBO, **NA_DE_200)
        x = _solda(_verificador_falso(g, {b.id: _momento_a(graus, 5.0)}), g, "P", "CM1")
        assert (x.situacao == sm.ATENDE) is atende
    g, _p, (b,) = _ligar(0.0, pilar=TUBO, largura_cima=140.0)                              # menos que a metade de 300
    contas = [c for c in _solda(_verificador_falso(g, {b.id: _momento(5.0)}), g, "P", "CM1").conferencias if c.titulo.startswith("Largura mínima da chapa")]
    assert [(c.sd, c.rd) for c in contas] == [(pytest.approx(140.0), pytest.approx(150.0))]


def test_a_normal_a_cortante_e_o_momento_de_lado():
    g, _p, (b,) = _ligar(pilar=TUBO)
    v = _verificador_falso(g, {b.id: _momento(20.0, 30.0, 0.0)})
    assert sorted(_conta(_solda(v, g, "P", n), FLEXAO).sd for n in ("CM1", "CM2")) == pytest.approx([20 / BRACO - 15, 20 / BRACO + 15], rel=1e-3)
    # V no eixo do pilar, com M = 0 ali: na face, a 100 mm, 40 · 0,100 = 4 kN·m; a chapa da alma leva a cortante inteira
    v = _verificador_falso(g, {b.id: ([0.0, 0.0, -40.0], [0.0, 0.0, 0.0])})
    onde = float(v._da_ponta(next(n for n in v.de if n[0] == b.id and n[-1] == 0))[3][0])  # noqa: SLF001
    assert _conta(_solda(v, g, "P", "CM1"), FLEXAO).sd == pytest.approx(40 * abs(onde - 0.100) / BRACO, rel=1e-3)
    alto = np.ptp(_pontos(_chapas(g)["CA"])[:, 2])
    assert _conta(_solda(v, g, "P", "CA"), METAL).sd == pytest.approx(40 / (2 * alto / 1000), rel=1e-3)
    # Mz = 3 kN·m, metade em cada chapa: a Tabela 22 não dá Mop, e vale a tensão na borda na largura toda, 6·1,5/0,165 = 54,5 kN
    x = _solda(_verificador_falso(g, {b.id: ([0.0, 0.0, 0.0], [0.0, 0.0, 3.0])}), g, "P", "CM1")
    assert _conta(x, FLEXAO).sd == _conta(x, PUNCAO).sd == pytest.approx(6 * 1.5 / 0.165, rel=1e-3)


def test_a_chapa_mexida_para_o_lado():
    """20 mm fora do eixo da viga: a parede leva mais N·e no plano da chapa, P·(1 + 6·20/165)."""
    g, _p, (b,) = _ligar(pilar=TUBO)
    for c in g.e.chapas_metalicas:
        if c.nome.endswith(("CM1", "CM2")):
            c.origem = (c.origem[0], c.origem[1] + 0.020, c.origem[2])
    x = _solda(_verificador_falso(g, {b.id: _momento(20.0)}), g, "P", "CM1")
    assert _conta(x, FLEXAO).sd == _conta(x, PUNCAO).sd == pytest.approx(20 / BRACO * (1 + 6 * 20 / 165), rel=1e-3)


@pytest.mark.parametrize("perfil, larguras", [("W 150 × 24,0", (150, 150)), ("W 200 × 15,0", (150, 150))])
def test_a_viga_estreita_na_face_larga(perfil, larguras):
    """Mais larga que a mesa da viga já dá: 102 + 28 = 130 e 100 + 25; a metade da face de 300 manda."""
    g, p, (b,) = _ligar(pilar=TUBO, prender=lgm.SOLDADA, **LIVRES)
    b.perfil = perfil
    for nome in ("chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    cm.Historico(g.projeto).executar(lgm.lancar(g.e, lp.candidatas(g.e, lgm.MESAS, [p.id, b.id], {"prender": lgm.SOLDADA})))
    assert tuple(round(float(np.ptp(_pontos(_chapas(g)[n])[:, 1]))) for n in ("CM1", "CM2")) == larguras


def test_o_pilar_inclinado_se_recusa():
    g, p, (b,) = _ligar(pilar=TUBO)
    for nome in ("chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    p.fim = (0.0, 50.2, p.fim[2])
    x = lp.candidatas(g.e, lgm.MESAS, [p.id, b.id], {})
    with pytest.raises((cm.ComandoRecusado, lgm.LigacaoInvalida), match="inclinado"):
        if not x:
            raise lgm.LigacaoInvalida(lp.porque_nao(g.e, lgm.MESAS, [p.id, b.id]))
        cm.Historico(g.projeto).executar(lgm.lancar(g.e, x))


def test_a_viga_da_outra_parede_nao_muda_esta():
    contas = []
    for outras in ((), (270.0,)):
        g, p, vigas = _ligar(90.0, pilar=TUBO, outras=outras, **NA_DE_200)
        v = _verificador_falso(g, {x.id: ([0.0] * 3, [0.0] * 3) for x in vigas} | {vigas[0].id: _momento_a(90.0, 20.0)})
        x = next(s for s in v.todas_as_soldas() if set(s.pecas) == {p.id, g.e.ligacoes_metalicas[0].criadas["CM1"]})
        contas.append((_conta(x, FLEXAO).sd, _conta(x, FLEXAO).rd))
    assert contas[0] == pytest.approx(contas[1])


def test_sem_uma_das_chapas_nao_ha_conta():
    g, _p, (b,) = _ligar(pilar=TUBO)
    fora = next(c.id for c in g.e.chapas_metalicas if c.nome.endswith("CM2"))
    g.e.chapas_metalicas[:] = [c for c in g.e.chapas_metalicas if c.id != fora]
    for s in g.e.soldas_metalicas:
        s.secundarias = [i for i in s.secundarias if i != fora]
    x = _solda(_verificador_falso(g, {b.id: _momento(20.0)}), g, "P", "CM1")
    assert x.situacao == sm.SEM_CONTA and x.motivo == mt.SO_UMA


def test_a_vista_do_painel_mostra_a_face_inteira():
    g, _p, _v = _ligar(90.0, pilar=TUBO, **NA_DE_200)
    vista = gl.gerar(g.e, g.e.ligacoes_metalicas[0]).vista
    assert np.ptp([q[0] for q in vista.perfis[-1]]) == pytest.approx(200.0) and np.ptp([q[0] for q in vista.contorno]) == pytest.approx(160.0)
