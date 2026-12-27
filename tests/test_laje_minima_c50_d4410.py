"""D-4410 (VI.11l10): a mínima das faixas maciças acima do C30 como o TQS, e o positivo do capitel da nervurada no comparador.

Oráculo à mão (NBR 6118:2023 17.3.5.2.1 e 17.2.2; C50 e CA-50 em kgf/cm² como o TQS, D-2430: fck = 49,033 MPa, fyk = 490,33 MPa):
fctk,sup = 1,3 · 0,3 · 50^(2/3) · 0,980665 = 5,1908 MPa; Md,mín = 0,8 · (1,00 · h²/6) · fctk,sup.
- h = 30: W0 = 0,015 m³ → Md,mín = 62,289 kN·m/m. fcd = 35,024 MPa, fyd = 426,377 MPa.
  d = 27,0: 0,68 · 35 024 · x · (0,27 − 0,4x) = 62,289 → x = 0,009830; z = 0,266068; As = 62,289 / (0,266068 · 42,6377) = 5,491 cm²/m
  (TQS 5,4919).
  d = 26,0: x = 0,010220; z = 0,255912; As = 5,709 cm²/m (TQS 5,7101).
- h = 20, d = 17,1: Md,mín = 27,684; x = 0,006909; z = 0,168236; As = 3,859 (TQS 3,8590 a 3,8623).
- h = 35, d = 32,0: Md,mín = 84,783; x = 0,011284; z = 0,315486; As = 6,303 (TQS 6,3030).
A Tabela 17.3 daria 0,208 %·h: 6,24, 4,16 e 7,28. Os valores do TQS V26 são os das FAP e FAN da EST-OP-LAJES-C50.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from estructo.lajes import dimensionamento as dm
from estructo.lajes import nervurada as nv
from estructo.tqs import comparar_lajes as cl


def _par(fck=50.0, **kw):
    return dm.ParametrosLaje(fck=fck, cobrimento=0.025, materiais_kgf_tqs=True, **{"camadas_tqs": True, "minima_md_min_tqs": True, **kw})


@pytest.mark.parametrize("h, d, tqs", [(0.30, 0.27, 5.4919), (0.30, 0.26, 5.7101), (0.20, 0.171, 3.8623), (0.20, 0.16, 4.135),
                                       (0.35, 0.32, 6.303), (0.35, 0.31, 6.512)])
def test_minima_em_c50_e_a_do_md_min_e_nao_a_da_tabela(h, d, tqs):
    assert dm.minima_tqs(h, d, _par()) == pytest.approx(tqs, rel=0.002)
    assert dm.rho_min_tabela(50.0) * h * 1e4 > 1.005 * tqs


def test_camadas_das_macicas_em_c50():
    par = _par()
    for papel, face in ((dm.POSITIVA_2D, dm.INFERIOR), (dm.NEGATIVA_CONTINUIDADE, dm.SUPERIOR)):
        c = dm._camada(papel, "x", face, 1.0, 0.20, 0.171, dm.rho_min(par) * 0.20 * 1e4, "", 0.20, 25.0, par)
        assert c.as_min == pytest.approx(3.859, rel=0.002)


def test_ate_c30_nada_muda():
    """No C25 e no C30 a Tabela 17.3 já é 0,15 %."""
    for fck in (25.0, 30.0):
        assert dm.rho_min(_par(fck)) == pytest.approx(dm.rho_min_tabela(fck))


def test_desligado_volta_a_tabela():
    assert dm.rho_min(_par(minima_md_min_tqs=False)) == pytest.approx(0.00208)


def test_continuidade_entre_espessuras_diferentes_fica_com_a_tabela_na_mais_grossa():
    """D-667 com a D-4410: a laje de 30 ao lado da de 12 leva 0,208 %·30 = 6,24; entre iguais de 30, o As do Md,mín."""
    def negativo(ha, hb):
        return dm.dimensionar_continuidade(SimpleNamespace(h=ha), "x1", 1.0, SimpleNamespace(h=hb), "x0", 1.0, _par())
    assert negativo(0.30, 0.12).as_min == pytest.approx(6.24, abs=1e-3)
    assert negativo(0.30, 0.30).as_min == pytest.approx(5.49, rel=0.02)


@pytest.mark.parametrize("direcao, d_real, tqs", [("x", 0.265, 5.4919), ("y", 0.247, 5.7101)])
def test_positivo_do_capitel_em_c50(direcao, d_real, tqs):
    """A mínima da região usa a altura útil da faixa armada só com ela (ø10: 27,0 e 26,0 cm), como a FAP; o As do momento, a das barras reais."""
    r = nv.dimensionar_direcao_macico(direcao, 3.0, 0.0, 0.0, 0.30, d_real, 2.0, 2.4, _par())
    assert r.as_min == pytest.approx(tqs, rel=0.002)
    assert r.as_calc == pytest.approx(dm.as_flexao(3.0, 0.30, d_real, _par().fck_flexao, _par().fyk_flexao))
    assert r.as_efetiva >= r.as_necessaria - 1e-9
    assert "Md,mín" in r.regra_min


def test_fator_dado_pela_unidirecional_continua_com_a_tabela():
    """Sem o As do Md,mín na conta, a taxa não desce para 0,15 %: 0,208 %·30 = 6,24."""
    r = nv.dimensionar_direcao_macico("x", 3.0, 0.0, 0.0, 0.30, 0.27, 2.0, 2.4, _par(), fator_minimo=1.0)
    assert r.as_min == pytest.approx(6.24, abs=1e-3)


def _direcao(as_calc, as_min):
    return SimpleNamespace(as_necessaria=max(as_calc, as_min), negativo=None, negativos_pilar=[])


def test_comparador_le_o_positivo_do_capitel():
    nd = SimpleNamespace(regioes=[SimpleNamespace(direcoes={"x": _direcao(1.0, 5.497), "y": _direcao(1.0, 5.716)}),
                                  SimpleNamespace(direcoes={"x": _direcao(5.6, 5.497)})])
    proc = SimpleNamespace(lajes={"a": SimpleNamespace(nome="L1", dimensionamento=SimpleNamespace(camadas=[]), nervurada=nd)})
    est = cl.lajes_do_estructo(proc)
    assert est == {"L1": {(cl.CAPITEL, "X"): 5.6, (cl.CAPITEL, "Y"): 5.716}}
    tqs = [cl.AsLajeTQS("Cobertura", "L1", "+", "X", 5.492, cl.MACICA), cl.AsLajeTQS("Cobertura", "L1", "+", "Y", 5.71, cl.MACICA)]
    assert [li.situacao for li in cl.comparar_planta("Cobertura", tqs, est)[0].linhas] == ["dentro", "dentro"]


def test_positivo_do_capitel_nao_faz_par_com_a_faixa_das_nervuras():
    """Quando o pico do TQS está nas nervuras, o cm²/m da região maciça não é a mesma grandeza: a linha fica sem par."""
    tqs = [cl.AsLajeTQS("Cobertura", "L1", "+", "X", 7.0, "nervura_T")]
    est = {"L1": {(cl.CAPITEL, "X"): 5.6}}
    assert cl.comparar_planta("Cobertura", tqs, est)[0].linhas[0].estructo is None


def test_faixa_junto_da_viga_sem_lugar_para_as_barras():
    """A faixa que recorre às barras da nervura leva o As do Md,mín do retângulo (ø10 em y: 5,709 cm²/m), e não só 0,15 %·30 = 4,50."""
    assert nv.minima_do_retangulo(0.30, "y", _par()) == pytest.approx(5.709, rel=0.002)
    assert nv.minima_do_retangulo(0.30, "y", _par(minima_md_min_tqs=False)) == pytest.approx(6.24)


def test_negativos_do_capitel_e_da_faixa_macica():
    """Com o momento quase nulo manda a mínima: As do Md,mín (62,289 kN·m/m) com a altura útil de cada bitola."""
    from estructo.lajes import negativos_bi as nb
    par = _par()
    r = nv.dimensionar_direcao_macico("x", 0.0, 30.0, 0.0, 0.30, 0.265, 0.0, 2.4, par, m_neg_lim=1.0)
    assert r.negativo.as_min == pytest.approx(5.491, rel=0.002) and "Md,mín" in r.negativo.regra_min
    c = nb._camada_macica(nb.Trecho(1.0, 0.8, 1.249, 0.449), "x0", dm.NEGATIVA_BORDA, 0.30, par)
    assert c.as_min == pytest.approx(5.491, rel=0.002)


def test_balanco_e_criterio_desligado():
    """γn = 1,25 multiplica o Md,mín: h = 18, d = 15,1 cm. Desligado, a região volta a 0,67 · 0,208 % · 30 = 4,18."""
    par = _par(gama_n=1.25)
    md = 1.25 * 0.8 * 0.18 ** 2 / 6 * 5190.8
    assert dm.minima_tqs(0.18, 0.151, par) == pytest.approx(dm.as_flexao(md, 0.18, 0.151, par.fck_flexao, par.fyk_flexao), rel=0.002)
    r = nv.dimensionar_direcao_macico("x", 1.0, 0.0, 0.0, 0.30, 0.27, 0.0, 2.4, _par(minima_md_min_tqs=False))
    assert r.as_min == pytest.approx(0.67 * 6.24, abs=2e-3)
