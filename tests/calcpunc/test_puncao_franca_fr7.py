"""FR.7 (06/12/2026, procedimento França 9552, D-1066, D-1242): complementos da punção, opcionais e desligados.

FR.7a armadura mínima de punção mesmo com τSd ≤ τRd1 (19.5.3.5), nas duas formas de contar os 50 % de FSd:
- «contorno» (CalcPunc D60, já com oráculo em tests/calcpunc): n·Asw1·fywd·sen α ≥ 0,5·FSd;
- «τRd3» (França 9552): a parcela da armadura do τRd3 (19.5.3.3) vezes u·d, 1,5·(d/sr)·n·Asw1·fywd·sen α ≥ 0,5·FSd.

FR.7b conferência pelo ACI 318-19 (só aviso), oráculo à mão em mm e MPa:
- b0 a d/2 das faces (22.6.4.1); vu = Vu/(b0·d);
- vc = λs·√f′c·mín(0,33; 0,17·(1 + 2/β); 0,083·(2 + αs·d/b0)) (Tabela 22.6.5.2), αs = 40/30/20 (22.6.5.3);
- λs = √(2/(1 + 0,004·d)) ≤ 1 (22.5.5.1.3); φ = 0,75 (21.2.1); com armadura vu ≤ φ·0,50·√f′c (22.6.6.3).

Planilha 9552 não é oráculo (D-1061, Lição 7): os números abaixo são contas à mão.
"""
from __future__ import annotations

import math

import pytest
from exemplos_calcpunc import entrada_exemplo
from test_puncao_do_modelo import caso, so_peso_proprio

from estructo.modelo import Criterio
from estructo.puncao import conferencia_aci as aci
from estructo.puncao import do_modelo as dm
from estructo.puncao import memoria_puncao as mp
from estructo.puncao.calcpunc import calculo as calc
from estructo.puncao.calcpunc import geometria as geo
from estructo.puncao.calcpunc import parametros as pm

NBR = pm.CRITERIOS_NBR


# --- FR.7a: armadura mínima ------------------------------------------------------------------------------------------
def test_minima_pela_parcela_do_trd3_a_mao():
    """Exemplo do CalcPunc: pilar 50 × 20, h = 18, d = 15 cm, fck 30, estribo ø8, Fk = 4 tf, γf = 1,4.
    FSd = 1,4·4·10 = 56 kN; sr = ⌊0,75·15⌋ = 11 cm; fywd(h = 18) = 250 + (435 − 250)·3/20 = 277,75 MPa;
    Asw1 = π·0,8²/4 = 0,50265 cm²; por barra 1,5·(15/11)·0,50265·277,75/10 = 28,557 kN;
    n = ⌈0,5·56/28,557⌉ = ⌈0,9805⌉ = 1. Pelo contorno: 0,50265·27,775 = 13,961 kN, n = ⌈28/13,961⌉ = 3."""
    for modo, n_mao in ((pm.OBRIGATORIA_TRD3, 1), (pm.OBRIGATORIA_CONTORNO, 3)):
        e = entrada_exemplo("interno", NBR.com(armadura_obrigatoria=True, obrigatoria_modo=modo))
        e.carregamentos = [calc.Carregamento("C1", fk=4.0)]
        r = calc.calcular(e)
        assert r.c1.ok and r.precisa_armadura and r.armadura.ok
        assert r.armadura.sr == 11.0 and r.armadura.fywd == pytest.approx(277.75)
        assert r.armadura.n == n_mao
        assert r.armadura.n_linhas == 3


def test_minima_pela_parcela_do_trd3_com_mais_carga():
    """Fk = 10 tf: FSd = 140 kN, metade 70 kN; n = ⌈70/28,557⌉ = ⌈2,451⌉ = 3 (C′ ainda dispensa a armadura:
    τSd ≤ τRd1, conferido abaixo pelo próprio resultado)."""
    e = entrada_exemplo("interno", NBR.com(armadura_obrigatoria=True, obrigatoria_modo=pm.OBRIGATORIA_TRD3))
    e.carregamentos = [calc.Carregamento("C1", fk=10.0)]
    r = calc.calcular(e)
    assert r.c1.ok
    por_barra = 1.5 * (15.0 / 11.0) * (math.pi * 0.8 ** 2 / 4.0) * 277.75 / 10.0
    assert por_barra == pytest.approx(28.557, abs=1e-3)
    assert r.armadura.n == math.ceil(0.5 * 140.0 / por_barra) == 3


def test_modo_da_minima_saneado_e_desligado_por_padrao():
    assert NBR.armadura_obrigatoria is False and NBR.obrigatoria_modo == pm.OBRIGATORIA_CONTORNO
    assert NBR.com(obrigatoria_modo="qualquer").saneado().obrigatoria_modo == pm.OBRIGATORIA_CONTORNO
    assert NBR.com(obrigatoria_modo=pm.OBRIGATORIA_TRD3).saneado().obrigatoria_modo == pm.OBRIGATORIA_TRD3
    assert pm.Criterios.de_dict(NBR.com(obrigatoria_modo=pm.OBRIGATORIA_TRD3).para_dict()).obrigatoria_modo \
        == pm.OBRIGATORIA_TRD3


# --- FR.7b: ACI 318-19 -----------------------------------------------------------------------------------------------
def test_aci_pilar_interno_a_mao():
    """Pilar 50 × 20 cm, d = 150 mm, fck 30, FSd = 1,4·8·10 = 112 kN.
    b0 = 2·(500 + 150) + 2·(200 + 150) = 2000 mm; vu = 112000/(2000·150) = 0,37333 MPa;
    λs = √(2/1,6) = 1,118 → 1; √30 = 5,4772; β = 2,5;
    0,33·5,4772 = 1,8075; 0,17·1,8·5,4772 = 1,6760; 0,083·(2 + 40·150/2000)·5,4772 = 0,083·5·5,4772 = 2,2730;
    vc = 1,6760; φ·vc = 1,2570 MPa ≥ vu: ok."""
    r = calc.calcular(entrada_exemplo("interno", NBR))
    c = aci.conferir(r)
    assert c.b0 == pytest.approx(2000.0) and c.d == pytest.approx(150.0)
    assert c.vu == pytest.approx(0.37333, abs=1e-5)
    assert c.lambda_s == 1.0 and c.beta == pytest.approx(2.5) and c.alfa_s == 40.0
    assert c.vc_parcelas == pytest.approx((1.8075, 1.6760, 2.2730), abs=1e-4)
    assert c.vc == pytest.approx(1.6760, abs=1e-4) and c.phi_vc == pytest.approx(1.2570, abs=1e-4)
    assert c.situacao == aci.OK and aci.aviso(c) is None


def test_aci_b0_de_borda_e_de_canto_a_mao():
    """Borda livre em cima (paralela ao lado de 500 mm): b0 = (500 + 150) + 2·(200 + 75) = 1200 mm, αs = 30.
    Canto em cima à esquerda: b0 = (500 + 75) + (200 + 75) = 850 mm, αs = 20."""
    borda = aci.conferir(calc.calcular(entrada_exemplo("borda_superior", NBR)))
    assert borda.b0 == pytest.approx(1200.0) and borda.alfa_s == 30.0
    canto = aci.conferir(calc.calcular(entrada_exemplo("canto_sup_esq", NBR)))
    assert canto.b0 == pytest.approx(850.0) and canto.alfa_s == 20.0
    # a terceira expressão do canto: 0,083·(2 + 20·150/850)·√30 = 0,083·5,5294·5,4772 = 2,5137
    assert canto.vc_parcelas[2] == pytest.approx(2.5137, abs=1e-4)


def test_aci_efeito_de_escala_com_d_300():
    """h = 33, d = 300 mm: λs = √(2/(1 + 1,2)) = 0,95346 (22.5.5.1.3)."""
    e = entrada_exemplo("interno", NBR, h=33.0, dx=30.0)
    c = aci.conferir(calc.calcular(e))
    assert c.d == pytest.approx(300.0)
    assert c.lambda_s == pytest.approx(0.95346, abs=1e-5)
    assert c.vc_parcelas[0] == pytest.approx(0.33 * 0.95346 * math.sqrt(30.0), abs=1e-4)


def test_aci_pede_armadura_que_a_nbr_dispensa():
    """ρ = 2 %, sem momento, Fk = 30 tf: FSd = 420 kN.
    NBR (19.5.3.2): τRd1 = 0,13·2·(2·30)^(1/3) = 0,26·3,9149 = 1,01787 MPa; u1 = 2·(50 + 20) + 2·π·30 = 328,496 cm;
    τSd = 420/(328,496·15)·10 = 0,85237 MPa ≤ τRd1: dispensa a armadura.
    ACI: vu = 420000/(2000·150) = 1,4 MPa > φ·vc = 1,2570 e ≤ φ·0,50·√30 = 2,0540: pediria armadura."""
    e = entrada_exemplo("interno", NBR, rho_x=2.0, rho_y=2.0)
    e.carregamentos = [calc.Carregamento("C1", fk=30.0)]
    r = calc.calcular(e)
    assert r.tau_rd1 == pytest.approx(0.26 * 60.0 ** (1.0 / 3.0)) == pytest.approx(1.01787, abs=1e-5)
    assert r.c1.tau_sd == pytest.approx(0.85237, abs=1e-5) and not r.precisa_armadura
    c = aci.conferir(r)
    assert c.vu == pytest.approx(1.4)
    assert c.v_max == pytest.approx(0.75 * 0.5 * math.sqrt(30.0))
    assert c.situacao == aci.PEDE_ARMADURA and "pediria armadura" in aci.aviso(c)
    # com a armadura mínima ligada a NBR arma e o ACI aceita a seção com armadura
    e.criterios = NBR.com(armadura_obrigatoria=True)
    assert aci.conferir(calc.calcular(e)).situacao == aci.OK


def test_aci_excede_o_limite_da_secao():
    """Fk = 50 tf, sem momento: vu = 700000/(2000·150) = 2,3333 MPa > φ·0,50·√30 = 2,0540: excede."""
    e = entrada_exemplo("interno", NBR)
    e.carregamentos = [calc.Carregamento("C1", fk=50.0)]
    c = aci.conferir(calc.calcular(e))
    assert c.vu == pytest.approx(2.3333, abs=1e-4)
    assert c.situacao == aci.EXCEDE and "acima do limite" in aci.aviso(c, "P1")


def test_aci_nao_verificavel_em_l_e_com_furo():
    e = entrada_exemplo("interno", NBR)
    e.pilar = calc.Pilar("P1", 50.0, 40.0, tx=20.0, ty=20.0)
    assert aci.conferir(calc.calcular(e)).situacao == aci.NAO_VERIFICAVEL
    e = entrada_exemplo("interno", NBR)
    e.furos = [geo.Furo(60.0, 0.0, 20.0, 20.0)]
    assert aci.conferir(calc.calcular(e)).situacao == aci.NAO_VERIFICAVEL


# --- no modelo -------------------------------------------------------------------------------------------------------
def _processar(**criterios):
    proj, ed, tipo = caso()
    for chave, valor in criterios.items():
        proj.criterios.append(Criterio(chave, valor, "edifício", ed.id))
    proc = so_peso_proprio(proj, ed, tipo)
    res, _ = dm.processar_pavimento(proj, ed, tipo.id, proc)
    return {r.nome: r for r in res}


@pytest.mark.usefixtures("bordo_livre_antes_d2739")   # D-2739: o P2 de bordo que dispensa a armadura é o da malha anterior
def test_modelo_padrao_desligado():
    res = _processar()
    assert all(r.aci is None and not r.entrada.criterios.armadura_obrigatoria for r in res.values())
    # só o P5 pede armadura pelo cálculo; o P2 (borda) dispensa (τSd ≤ τRd1 em C′)
    assert res["P5"].resultado.precisa_armadura and not res["P2"].resultado.precisa_armadura


@pytest.mark.usefixtures("bordo_livre_antes_d2739")   # D-2739: o P2 de bordo que dispensa a armadura é o da malha anterior
def test_modelo_com_as_duas_opcoes_ligadas():
    res = _processar(puncao_armadura_minima="Sim, pela parcela da armadura no τRd3 (França 9552)",
                     puncao_conferencia_aci=True)
    p5, p2 = res["P5"], res["P2"]
    r = p5.resultado
    assert p5.entrada.criterios.obrigatoria_modo == pm.OBRIGATORIA_TRD3
    assert r.precisa_armadura and r.armadura.ok and r.armadura.n_linhas >= 3
    assert any("armadura mínima de punção" in a for a in p5.avisos)
    # ACI no pilar interno 40 × 30: b0 = 2·(400 + d) + 2·(300 + d), vu = máx FSd/(b0·d)
    d = r.d * 10.0
    assert p5.aci.b0 == pytest.approx(2 * (400 + d) + 2 * (300 + d))
    assert p5.aci.vu == pytest.approx(max(x.f for x in r.esforcos) * 1000.0 / (p5.aci.b0 * d))
    # o P2 dispensava a armadura: com a mínima ganha 3 linhas e 50 % de FSd pela parcela do τRd3
    r2 = p2.resultado
    assert r2.c1.ok and r2.precisa_armadura and r2.armadura.ok and r2.armadura.n_linhas == 3
    a = r2.armadura
    por_barra = 1.5 * (r2.d / a.sr) * pm.area_barra(a.phi) * a.fywd / 10.0
    assert a.n == max(1, math.ceil(0.5 * max(x.f for x in r2.esforcos) / por_barra - 1e-9))
    # pilar de borda: três lados
    assert p2.aci.alfa_s == 30.0
    assert len(p2.entrada.pilar.livres) == 1
    # revisor: com a mínima ligada e τSd ≤ τRd1 a memória do C′ não pode dizer «τSd > τRd1»
    texto2 = repr(mp.memoria(p2).secoes)
    assert "> τRd1" not in texto2 and "19.5.3.5" in texto2
    m = mp.memoria(p5)
    titulos = [s.titulo for s in m.secoes]
    assert "Conferência pelo ACI 318-19 (só aviso)" in titulos
    assert any(lin[0] == "Conferência ACI 318-19" for lin in dm.resumo(p5))
