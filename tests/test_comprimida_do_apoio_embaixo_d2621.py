"""D-2621 e D-2622 (VI.11d2s7, 23/12/2026): as barras de baixo que chegam ao apoio cobrem a As′ do negativo com
armadura dupla, ancoradas além da face; a bitola fina que não cabe na seção não derruba a armação da viga.

Conta à mão (NBR 6118:2023, 17.2.2, 14.6.4.3 com x = 0,45·d, 9.4.2.4 e 9.4.2.5), 15 × 50, C25, CA-50, c = 2,5, ø5, ø12,5:
    d′ = 2,5 + 0,5 + 0,625 = 3,625; d = 46,375; dois vãos de 5 m com q = 64 kN/m (de cálculo): Md = −qL²/8 = −200 kN·m.
    x = 20,869; Rc = 0,68·15·(2,5/1,4)·x = 380,1; Mlim = 380,1·(d − 0,4x) = 14 455 kN·cm; ΔM = 5 545;
    As′ = 5 545/((46,375 − 3,625)·43,478) = 2,98 cm² → 3 ø12,5 (3,68) embaixo; antes iam só 2 (2,45).
    ℓb,nec além da face = ℓb·2,98/3,68 (barra comprimida reta, sem o desconto do gancho).
Balanço de 2 m com q = 100 kN/m: o mesmo Md = −200 kN·m na raiz, onde embaixo só havia o porta-estribos.
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

from test_vigas_v6_armacao import A1, FYD, PASSO, _dois_vaos, _lb, _par, _viga


def _comp_a_mao(md_kncm: float) -> float:
    d = 50.0 - 3.625
    x = 0.45 * d
    rc = 0.68 * 15.0 * 2.5 / 1.4 * x
    return (md_kncm - rc * (d - 0.4 * x)) / ((d - 3.625) * FYD)


def _armar(viga, diagrama, **k):
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (diagrama,)), _par())
    return res, am.armar_viga(res, am.ParametrosArmacao(**k))


def _de_baixo(arm, texto: str):
    return [b for b in arm.barras if b.face == am.INFERIOR and texto in b.descricao]


def _dois(q: float, **k):
    return _armar(replace(_viga([0.0, 5.0, 10.0]), b=0.15), _dois_vaos(q, 5.0), **k)


def test_as_de_baixo_cobrem_a_comprimida_do_apoio():
    comp = _comp_a_mao(64.0 * 25.0 / 8 * 100)
    assert comp == pytest.approx(2.98, abs=0.01)
    assert 2 * A1 < comp < 3 * A1
    res, arm = _dois(64.0, comprimida_do_apoio=True)
    [ap] = [s for s in res.flexao if s.rotulo == "Apoio P2"]
    assert ap.resultado.as_comp == pytest.approx(comp, rel=2e-3)
    esq, dir_ = _de_baixo(arm, "(até os apoios)")
    assert (esq.qtd, dir_.qtd) == (3, 3)
    alem = _lb(12.5, True) / 100 * comp / (3 * A1)
    assert alem > 0.125
    assert esq.s1 == pytest.approx(4.90 + alem, abs=1e-3)
    assert dir_.s0 == pytest.approx(5.10 - alem, abs=1e-3)
    # nenhuma barra a mais no vão: as mesmas 6 ø12,5 do M+, com 3 no lugar de 2 até os apoios
    assert [b.qtd for b in _de_baixo(arm, "(cortado)")] == [3, 3]
    assert not [a for a in arm.avisos if "armadura dupla" in a]


def test_area_ancorada_na_face():
    """Na face do apoio as 3 barras do próprio lado têm ℓb·As′/As,ef de ancoragem: a área ancorada delas é a As′."""
    comp = _comp_a_mao(20000.0)
    _res, arm = _dois(64.0, comprimida_do_apoio=True)
    esq = _de_baixo(arm, "vão 1 (até os apoios)")
    assert am.area_de_baixo_no_ponto(esq, 4.90, lambda f: _lb(f, True) / 100) == pytest.approx(comp, rel=2e-3)


def test_desligado_fica_o_aviso_e_o_detalhe_de_antes():
    _res, arm = _dois(64.0)
    esq, dir_ = _de_baixo(arm, "(até os apoios)")
    assert (esq.qtd, esq.s1, dir_.qtd, dir_.s0) == (2, pytest.approx(5.025), 2, pytest.approx(4.975))
    assert any("confira se as barras positivas" in a for a in arm.avisos)


def test_sem_armadura_dupla_nada_muda():
    antes, depois = _dois(30.0)[1], _dois(30.0, comprimida_do_apoio=True)[1]
    assert antes.barras == depois.barras and antes.avisos == depois.avisos


def test_raiz_do_balanco():
    q, L, a = 100.0, 5.0, 2.0
    viga = replace(_viga([0.0, L], balanco_dir=a), b=0.15)
    ra = (q * L * L / 2 - q * a * a / 2) / L
    rb = q * (L + a) - ra
    xs, ms, vs = [], [], []
    for i in range(int(round((L + a) / PASSO)) + 1):
        x = i * PASSO
        for dir_ in ((False, True) if abs(x - L) < 1e-9 else (True,)):
            xs.append(x)
            ms.append(ra * x + rb * max(x - L, 0.0) - q * x * x / 2)
            vs.append(ra + (rb if x > L or (dir_ and x >= L) else 0.0) - q * x)
    comp = _comp_a_mao(q * a * a / 2 * 100)
    res, arm = _armar(viga, DiagramaViga("ELU1", ELU, tuple(xs), tuple(ms), tuple(vs)), comprimida_do_apoio=True)
    [ap] = [s for s in res.flexao if s.rotulo == "Apoio P2"]
    assert ap.resultado.as_comp == pytest.approx(comp, rel=5e-3)
    [b] = _de_baixo(arm, "do balanço")
    assert (b.qtd, b.phi) == (3, 12.5)                       # antes, 2 ø10 (1,57 cm²)
    # da face da raiz (5,10 m) para dentro do vão: ao menos ℓb,nec
    assert 5.10 - b.s0 >= _lb(12.5, True) / 100 * comp / (3 * A1) - 1e-3
    assert not [x for x in arm.avisos if "armadura dupla" in x]


def _com_as_comp_vao(res, valor: float):
    return replace(res, flexao=tuple(replace(s, as_comp_vao=valor) if s.rotulo == "Apoio P2" else s for s in res.flexao))


def test_vale_a_maior_entre_a_do_dimensionamento_e_a_da_conta_do_vao():
    """V6 do Piso 2 do EST-OP-TRANS-5: 4,39 do dimensionamento e 4,80 da conta do vão (D-2569). Aqui 2,98 e 4,00 → 4 ø12,5
    (4,91; 3 dariam 3,68), com ℓb·4,00/4,91 além da face; com 2,00 na conta do vão, ficam as 3 dos 2,98."""
    par = am.ParametrosArmacao(comprimida_do_apoio=True)
    res = _dois(64.0)[0]
    [esq, _d] = _de_baixo(am.armar_viga(_com_as_comp_vao(res, 4.0), par), "(até os apoios)")
    assert esq.qtd == 4
    assert esq.s1 == pytest.approx(4.90 + _lb(12.5, True) / 100 * 4.0 / (4 * A1), abs=1e-3)
    assert _de_baixo(am.armar_viga(_com_as_comp_vao(res, 2.0), par), "(até os apoios)")[0].qtd == 3


def test_vao_sem_positivo_leva_a_comprimida_no_porta_estribos():
    res = _dois(64.0)[0]
    res = replace(res, flexao=tuple(s for s in res.flexao if s.rotulo != "Vão 2"))
    comp = _comp_a_mao(20000.0)
    [b] = _de_baixo(am.armar_viga(res, am.ParametrosArmacao(comprimida_do_apoio=True)), "(sem positivo)")
    assert (b.qtd, b.phi) == (3, 12.5)
    assert b.s0 == pytest.approx(5.10 - _lb(12.5, True) / 100 * comp / (3 * A1), abs=1e-3)
    [b] = _de_baixo(am.armar_viga(res, am.ParametrosArmacao()), "(sem positivo)")
    assert (b.qtd, b.phi) == (2, 10.0)


def test_apoio_extremo_sem_comprimento_avisa_quanto_falta():
    """Mesma As′ no P1 (pilar de 20 cm): a barra tem 20 − 2,5 = 17,5 cm retos dos 47 cm de ℓb. O corte das 3
    «cortadas» também cai na ponta da viga (aℓ + ℓb), logo chegam as 6 ø12,5: 7,36·17,5/47,1 = 2,74 cm² < 2,98. O gancho não conta na barra comprimida."""
    res = _dois(64.0)[0]
    [p2] = [s for s in res.flexao if s.rotulo == "Apoio P2"]
    fora = [s for s in res.flexao if s.rotulo not in ("Apoio P1", "Apoio P2")]
    res = replace(res, flexao=tuple(fora + [replace(p2, rotulo="Apoio P1", s=0.0)]))
    arm = am.armar_viga(res, am.ParametrosArmacao(comprimida_do_apoio=True))
    [aviso] = [a for a in arm.avisos if "armadura dupla" in a]
    assert [(b.qtd, b.s0) for b in _de_baixo(arm, "vão 1")] == [(3, pytest.approx(-0.075))] * 2
    tem = 6 * A1 * 17.5 / _lb(12.5, True)
    assert aviso.startswith("P1:") and f"somam {tem:.2f}".replace(".", ",") in aviso and "2,98" in aviso


def test_bitola_fina_que_sai_da_secao_nao_derruba_a_viga():
    """D-2622: com ø8 em 15 cm (2 por camada), somar barras até o MRd do negativo enche a altura toda (17 camadas de
    2,8 cm = 48 cm) e a seção não se verifica; a escolha passa às bitolas seguintes. Cobertura V8 do EST-OP-TRANS-5."""
    _res, arm = _dois(46.0, bitolas_flexao=(8.0, 10.0, 12.5, 16.0, 20.0, 25.0))
    assert 46.0 * 25 / 8 * 100 < 14455                        # sem armadura dupla: a escolha soma barras até o MRd
    neg = [b for b in arm.barras if b.face == am.SUPERIOR and "negativo de P2" in b.descricao]
    assert neg and min(b.phi for b in neg) > 8.0
    area = sum(b.qtd * math.pi * b.phi ** 2 / 400 for b in neg)
    assert area >= 143.75 * 100 / ((50 - 3.5) * FYD)          # Md/(d·fyd), com braço maior que o possível


def test_criterio_no_catalogo_e_no_processamento():
    import inspect

    from estructo import criterios as cr
    from estructo.vigas import processamento as vpr
    assert cr.valor_efetivo("vigas_comprimida_do_apoio_embaixo", (), "NBR 6118:2023").valor is True
    assert 'comprimida_do_apoio=bool(v("vigas_comprimida_do_apoio_embaixo"))' in inspect.getsource(vpr)
