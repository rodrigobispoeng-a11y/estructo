"""L.10n7 (29/11/2026, D-506): ρ e d da punção pelas barras de cima do capitel da laje lisa nervurada.

Oráculos à mão, sem o código do Estructo (NBR 6118:2023, 19.5.3.2: ρx e ρy na largura do pilar mais 3d de cada lado;
junto da borda, a distância até ela quando menor que 3d; ρ = ΣAs/(largura·d)):

1. Faixa de referência: pilar de y = 4,90 a 5,10 m, d = 0,25 m → 3d = 0,75 → de 4,15 a 5,85 m (1,70 m); com a borda
   da laje em 5,30 m: de 4,15 a 5,30 m.
2. Barras numa faixa: 1ª em 4,04 e última em 5,96 m, 17 barras (s = 1,92/16 = 0,12 m): posições 4,04 + 0,12·k; em
   [4,15; 5,85]: k ≥ 0,11/0,12 = 0,92 → 1 e k ≤ 1,81/0,12 = 15,08 → 15: 15 barras.
3. ρx com essas barras (ø 10, As = π·1,0²/4 = 0,785398 cm²), d = 25 cm: 15·0,785398 = 11,78097 cm²;
   ρx = 11,78097/(170·25) = 0,0027720. Barra que não passa sobre o pilar mais 3d (de x = 5,0 a 8,0 m, pilar de 4,90 a
   5,10) não conta: sobra a mínima.
4. Alturas úteis pela regra do CalcPunc (estribo entre a face e as barras, camada externa em x) com as bitolas reais:
   h = 30, c = 2,5, φt = 6,3 mm, φx = 10, φy = 12,5 mm:
   - dx = 30 − 2,5 − 0,63 − 1,0/2 = 26,37 cm; dy = 30 − 2,5 − 0,63 − 1,0 − 1,25/2 = 25,245 cm;
   - d = 25,8075 cm → 3d = 0,774225 m; faixa de 4,125775 a 5,874225 m (1,74845 m);
   - em x as 15 barras do item 2 (k = 1 a 15): ρx = 11,78097/(174,845·26,37) = 0,0025552;
   - em y, ø 12,5 (1,227185 cm²) de x = 4,10 a 5,75 m, 12 barras a 0,15: k ≥ 0,025775/0,15 → 1, k ≤ 1,774225/0,15
     = 11,83 → 11: 11 barras, 13,49903 cm²; ρy = 13,49903/(174,845·25,245) = 0,0030583.
"""
from __future__ import annotations

import math

import pytest

from estructo.lajes import armacao as am
from estructo.lajes import dimensionamento as ldm
from estructo.lajes import nervurada as nv
from estructo.lajes import processamento as lpr
from estructo.puncao import do_modelo as pdm
from tests.test_laje_lisa_nervurada import lisa

# oráculos escritos com a altura útil da camada real (antes da D-3020)
pytestmark = pytest.mark.usefixtures("puncao_altura_util_camadas")

A10 = math.pi * 1.0 ** 2 / 4.0
A125 = math.pi * 1.25 ** 2 / 4.0


def _faixa_x(c0, n, s, u0=2.0, u1=8.0, rep=5.3):
    return am.Faixa([(u0, rep), (u1, rep)], (3.0, c0), (3.0, c0 + (n - 1) * s), n, "", "x", "x")


def _faixa_y(c0, n, s, u0=2.0, u1=8.0, rep=5.3):
    return am.Faixa([(rep, u0), (rep, u1)], (c0, 3.0), (c0 + (n - 1) * s, 3.0), n, "", "y", "y")


def _pos(direcao, phi, s, faixa, papel=nv.PAPEL_MACICO_NEG, face=ldm.SUPERIOR):
    return am.PosicaoLaje(0, papel, face, direcao, phi, s, [0, 600, 0], [faixa])


@pytest.mark.norma("NBR 6118", "19.5.3.2")
def test_faixa_de_referencia_pilar_mais_3d_e_borda():
    assert pdm.faixa_de_referencia(4.90, 5.10, 0.25, 0.0, 10.0) == pytest.approx((4.15, 5.85))
    assert pdm.faixa_de_referencia(4.90, 5.10, 0.25, 0.0, 5.30) == pytest.approx((4.15, 5.30))


def test_barras_dentro_da_faixa():
    assert pdm.barras_da_faixa_dentro(_faixa_x(4.04, 17, 0.12), "x", 4.15, 5.85) == 15


@pytest.mark.norma("NBR 6118", "19.5.3.2")
def test_rho_numa_direcao_a_mao():
    pos = [_pos("x", 10.0, 0.12, _faixa_x(4.04, 17, 0.12))]
    t = pdm.taxa_na_direcao(pos, "x", (4.90, 5.10, 4.90, 5.10), 0.25, (0.0, 10.0, 0.0, 10.0), lambda f: 25.0,
                            0.0015)
    assert t.barras == 15 and t.bitola == 10.0
    assert t.largura == pytest.approx(1.70)
    assert t.area == pytest.approx(11.78097, rel=1e-6)
    assert t.rho == pytest.approx(0.0027720, rel=1e-4)


def test_so_contam_barras_de_cima_que_passam_sobre_o_pilar():
    caixa, lim = (4.90, 5.10, 4.90, 5.10), (0.0, 10.0, 0.0, 10.0)
    curtas = [_pos("x", 10.0, 0.12, _faixa_x(4.04, 17, 0.12, u0=5.0))]                    # não passa sobre o pilar
    embaixo = [_pos("x", 10.0, 0.12, _faixa_x(4.04, 17, 0.12), face=ldm.INFERIOR)]
    borda = [_pos("x", 10.0, 0.12, _faixa_x(4.04, 17, 0.12), papel=nv.PAPEL_BORDA_LIVRE)]   # cantos do U (20.2)
    for pos in (curtas, embaixo, borda):
        t = pdm.taxa_na_direcao(pos, "x", caixa, 0.25, lim, lambda f: 25.0, 0.0015)
        assert t.barras == 0 and t.rho == 0.0015


@pytest.mark.norma("NBR 6118", "19.5.3.2")
def test_taxas_e_alturas_uteis_pelas_bitolas_reais_a_mao():
    pos = [_pos("x", 10.0, 0.12, _faixa_x(4.04, 17, 0.12)), _pos("y", 12.5, 0.15, _faixa_y(4.10, 12, 0.15))]
    tx, ty = pdm.taxas_do_capitel(pos, (4.90, 5.10, 4.90, 5.10), (0.0, 10.0, 0.0, 10.0), 30.0, 2.5, 6.3, 10.0,
                                  0.0015)
    assert tx.d == pytest.approx(26.37) and ty.d == pytest.approx(25.245)
    assert tx.largura == pytest.approx(1.74845, rel=1e-6) and ty.largura == pytest.approx(1.74845, rel=1e-6)
    assert (tx.barras, ty.barras) == (15, 11)
    assert tx.rho == pytest.approx(0.0025552, rel=1e-4)
    assert ty.rho == pytest.approx(0.0030583, rel=1e-4)


# --- no modelo: a laje lisa nervurada com capitel de 2,4 m (L.10n4) --------------------------------------------------
@pytest.fixture(scope="module")
def p5(capitel_pelo_medio):
    proj, ed, cob = lisa(cap=1.2)
    capitel_pelo_medio(proj, ed)
    res, _avisos = pdm.processar_pavimento(proj, ed, cob.id)
    lp = lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id]
    return next(r for r in res if r.nome == "P5"), lp


def test_puncao_no_capitel_usa_as_barras_dimensionadas(p5):
    """O capitel (2,4 m) cobre a faixa de referência (20 + 6d ≈ 1,7 m): todas as barras nela são do negativo sobre o
    pilar, com o espaçamento s dele; ρ fica a menos de uma barra de Aφ/(s·d) e o d sai da bitola real."""
    pp, lp = p5
    assert pp.taxas is not None
    reg = lp.nervurada.regioes[0]
    lj = pp.entrada.laje
    phi_t = pp.entrada.armadura.phi / 10.0
    nx, ny = reg.direcoes["x"].negativo, reg.direcoes["y"].negativo
    assert lj.dx == pytest.approx(30.0 - lj.cobrimento - phi_t - nx.bitola / 20.0)
    assert lj.dy == pytest.approx(30.0 - lj.cobrimento - phi_t - nx.bitola / 10.0 - ny.bitola / 20.0)
    for t, n, d in ((pp.taxas[0], nx, lj.dx), (pp.taxas[1], ny, lj.dy)):
        a = math.pi * (n.bitola / 10.0) ** 2 / 4.0
        assert t.bitola == n.bitola
        assert abs(t.rho - a / (n.espacamento * 100.0 * d)) <= a / (t.largura * 100.0 * d) + 1e-12
    r = pp.resultado
    assert r.rho_x == pytest.approx(pp.taxas[0].rho) and r.rho_y == pytest.approx(pp.taxas[1].rho)
    assert r.rho == pytest.approx(math.sqrt(r.rho_x * r.rho_y))
    assert any("pelas barras do capitel" in a for a in pp.avisos)
    assert not any("mínima da Tabela 17.3" in a for a in pp.avisos)


def test_memoria_mostra_as_barras(p5):
    from estructo.puncao import memoria_puncao as mp
    m = mp.memoria(p5[0])
    dados = dict(next(s for s in m.secoes if s.titulo == "Dados").blocos[0].pares)
    assert "ρx = " in dados["Taxa de flexão"] and "D-506" in dados["Taxa de flexão"]


def test_criterio_nao_volta_a_minima(monkeypatch):
    import dataclasses

    from estructo import criterios as cr
    original = cr.valor_efetivo

    def valor_efetivo(chave, *args, **kwargs):
        v = original(chave, *args, **kwargs)
        return dataclasses.replace(v, valor=False) if chave == "puncao_rho_pelas_barras" else v
    monkeypatch.setattr(cr, "valor_efetivo", valor_efetivo)
    proj, ed, cob = lisa(cap=1.2)
    res, _ = pdm.processar_pavimento(proj, ed, cob.id)
    pp = next(r for r in res if r.nome == "P5")
    assert pp.taxas is None and any("mínima da Tabela 17.3" in a for a in pp.avisos)
