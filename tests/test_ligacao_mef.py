"""MET.12: parafusos, soldas e contato na análise por elementos finitos. Oráculos: equilíbrio e contas à mão nos ligadores, e uma ligação de
chapa de topo calculada num programa comercial de ligações (NBR 8800:2024, 25/12/2026), com os valores impressos por ele."""
from __future__ import annotations

import numpy as np
import pytest

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se
from estructo.mef import ligadores as lg

S275, A572 = lm.Aco("S275", 275.0, 430.0), lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)


def _um_ligador(lei: lg.Lei) -> lg._Lote:
    """Nó 0 preso à chapa A e nó 1 à chapa B, sem braço, nos eixos globais."""
    L = lg.Ligadores()
    p = [lg.Ponto(np.array([[k]]), np.array([[1.0]]), np.zeros(3)) for k in (0, 1)]
    L.novo(p[0], p[1], np.eye(3), lei)
    return L.fechar().lotes[0]


def _abrir(lote, *d):
    u = np.zeros(12)
    u[6:9] = d
    f, k = lote.avaliar(u, True)
    return f[0, 6:9], k[0]


def test_contato_so_comprime_e_haste_so_traciona():
    contato, haste = _um_ligador(lg.Lei(0.0, 1e6, 0.0)), _um_ligador(lg.Lei(1e5, 0.0, 0.0, fy_abre=50.0))
    assert _abrir(contato, 1e-3, 0, 0)[0][0] == 0 and _abrir(contato, -1e-3, 0, 0)[0][0] == pytest.approx(-1000)
    assert _abrir(haste, -1e-3, 0, 0)[0][0] == 0 and _abrir(haste, 1e-4, 0, 0)[0][0] == pytest.approx(10)
    # patamar: 50 kN em 0,5 mm; mais 0,5 mm com 1/1000 da rigidez em série somam 0,05 kN; ao aliviar volta pela reta elástica
    assert _abrir(haste, 1e-3, 0, 0)[0][0] == pytest.approx(50.05, abs=0.001)
    haste.aceitar()
    assert _abrir(haste, 0.8e-3, 0, 0)[0][0] == pytest.approx(30.05, abs=0.001)
    assert _abrir(haste, 0.4e-3, 0, 0)[0][0] == 0


def test_corte_escoa_na_resultante_e_a_tangente_e_a_derivada():
    lote = _um_ligador(lg.Lei(0.0, 0.0, 1e5, fy_corte=30.0))
    f, k = _abrir(lote, 0, 3e-3, 4e-3)
    assert f[1] / f[2] == pytest.approx(0.75) and np.hypot(f[1], f[2]) == pytest.approx(30 + 0.1 * (5 - 0.3) / 1.001, abs=1e-3)
    u = np.zeros(12)
    u[7:9] = 3e-3, 4e-3
    for j in (7, 8):
        d = np.eye(12)[j] * 1e-8
        assert k[:, j] == pytest.approx((lote.avaliar(u + d, False)[0][0] - lote.avaliar(u - d, False)[0][0]) / 2e-8, rel=1e-5, abs=1e-2)


def _topo_de_referencia() -> lm.Ligacao:
    """IPE 300 em HE 200 B, S275, chapa de 170 × 322 × 12 mm, seis M16 6.8; Vz = −10 kN e My = 25 kN·m na face do pilar."""
    p = lt.Parametros(tipo=lt.TOPO, viga=lt.Barra("V1", se.secao_i(0.300, 0.150, 0.0071, 0.0107, 0.015), S275),
                      pilar=lt.Barra("P1", se.secao_i(0.200, 0.200, 0.009, 0.015, 0.018), S275), aco_chapa=S275, t_chapa=12, sobra_sup=12, solda_mesa=4.5,
                      solda_alma=4, fw=427.62, furos=lt.Furacao(16, "6.8", 2, [(y, z) for z in (-100, 0, 100) for y in (-50, 50)]),
                      casos={"LC1": (0, 0, -10, 0, 25, 0)})
    g = lt.montar(p)
    g.e = 210000.0
    return g


def test_chapa_de_topo_como_o_programa_de_referencia():
    r = lm.calcular(_topo_de_referencia())
    c = r.casos[0]
    assert c.fator == 1.0 and r.ok
    assert np.abs(c.reacoes[:, :3].sum(axis=0) - [0, 0, 10]).max() < 1e-3
    # tração de cada fila (kN): 2,8, 17,4 e 51,2 no programa
    t = [c.parafusos[f"P{k}"].tracao for k in range(1, 7)]
    assert t[4:] == pytest.approx([50.72, 51.73], rel=0.02)
    assert t[2:4] == pytest.approx([17.54, 17.17], rel=0.12)
    assert t[:2] == pytest.approx([2.50, 3.09], abs=0.6)
    assert c.contato == pytest.approx(sum(t), rel=0.02)                     # sem força normal na viga
    a = {v.elemento: v.conferencia.aproveitamento for v in r.verificacoes if v.conferencia.titulo == "Solda de filete"}
    assert a["alma, esquerda"] == pytest.approx(0.3296, abs=0.03)
    # a mesa comprimida fica 12 % abaixo do programa (0,9218): diferença aberta na D-3052
    assert a["mesa inferior, por fora"] == pytest.approx(0.815, abs=0.02)
    assert 1e3 * np.linalg.norm(c.u[:, :3], axis=1).max() == pytest.approx(1.3, abs=0.08)
    assert 0 < c.deformacao.max() < 0.01


def test_chapa_simples_em_equilibrio():
    """Vz = −60 kN na face do pilar: os três parafusos levam a reação e o momento 60·0,05 m do braço (furos a 50 mm da face)."""
    v = lt.Barra("V1", se.secao_i(0.310, 0.165, 0.0058, 0.0097, 0.010), A572)
    p = lt.Parametros(tipo=lt.CHAPA_SIMPLES, viga=v, pilar=lt.Barra("P1", se.secao_i(0.250, 0.254, 0.0086, 0.0142, 0.013), A572), t_chapa=8,
                      altura_chapa=210, largura_chapa=90, furos=lt.Furacao(19.05, posicoes=[(50, -70), (50, 0), (50, 70)]), casos={"A": (0, 0, -60, 0, 0, 0)})
    r = lm.calcular(lt.montar(p))
    c = r.casos[0]
    assert np.abs(c.reacoes[:, :3].sum(axis=0) - [0, 0, 60]).max() < 1e-3
    b = [c.parafusos[f"P{k}"].corte for k in (1, 2, 3)]
    assert b[1] == pytest.approx(20, abs=1.0) and b[0] == pytest.approx(b[2], rel=0.02)          # o do meio só leva a vertical
    assert b[0] == pytest.approx(np.hypot(20, 60 * 0.05 / 0.140), rel=0.02)
    assert r.maximos()["Parafusos"].conferencia.unidade != "mm"


def test_carga_maior_que_a_ligacao_leva_reprova():
    """2000 kN de tração na viga soldada passam do escoamento dela, 53,8 cm² × 25 kN/cm² = 1345 kN: não pode levar mais de 67 %."""
    s = se.secao_i(0.300, 0.150, 0.0071, 0.0107, 0.015)
    p = lt.Parametros(tipo=lt.SOLDADA, viga=lt.Barra("V1", s, S275), pilar=lt.Barra("P1", se.secao_i(0.200, 0.200, 0.009, 0.015, 0.018), S275),
                      casos={"A": (2000, 0, 0, 0, 0, 0)}, elemento=60)
    r = lm.calcular(lt.montar(p))
    assert 0.05 < r.casos[0].fator < 0.67 and not r.ok
    assert any("Parte da carga" in v.conferencia.titulo and not v.conferencia.ok for v in r.verificacoes)


def test_ligacao_errada_diz_o_motivo():
    g = _topo_de_referencia()
    g.parafusos[0].centro = np.array([0, 0.080, 0.1])
    with pytest.raises(lm.LigacaoInvalida, match="encosta na borda"):
        lm.calcular(g)
    g = _topo_de_referencia()
    g.extremos[-1].esforcos = {}
    with pytest.raises(lm.LigacaoInvalida, match="não tem esforços"):
        lm.calcular(g)
    with pytest.raises(lm.LigacaoInvalida, match="perfis"):
        lt.montar(lt.Parametros())
