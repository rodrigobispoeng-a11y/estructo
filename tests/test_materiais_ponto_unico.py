"""Revisão de otimização, item 5 (24/11/2026): os motores portados (vigas, protensão, sapatas, SapataCalc, muro,
blocos, FundaCalc, lajes) calculam fct,m, fctd, Eci/Ecs, η1, η3, fbd e ℓb pelo ponto único `normas.materiais_6118` e
`concreto.ancoragem` (lição 50 do HANDOFF), com o perfil NBR 6118:2023 (D-570, D-571).

Oráculo à mão (NBR 6118:2023, sem o código):
- 8.2.5: C30 fct,m = 0,3·30^(2/3) = 2,8965 MPa; C60 fct,m = 2,12·ln[1 + 0,1·(60 + 8)] = 2,12·ln 7,8 = 4,3547 MPa.
- 8.2.8: C30 granito Eci = 5600·√30 = 30 672 MPa, αi = 0,8 + 0,2·30/80 = 0,875, Ecs = 26 838 MPa; C60 Eci =
  21 500·(6 + 1,25)^(1/3) = 21 500·1,9354 = 41 611 MPa.
- 9.3.2.1 e 9.4.2.4, CA-50, boa aderência, φ 16: C30 fctd = 0,7·2,8965/1,4 = 1,4483, fbd = 2,25·1,4483 = 3,2586 MPa,
  ℓb = (16/4)·(500/1,15)/3,2586 = 533,7 mm; C60 fctd = 2,1774, fbd = 4,8991, (16/4)·434,78/4,8991 = 355,0 mm < 25φ =
  400 mm → ℓb = 400 mm.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from estructo.concreto import ancoragem as anc
from estructo.normas import materiais_6118 as mt

RAIZ = Path(__file__).resolve().parents[1] / "estructo"


def test_oraculos_a_mao():
    assert anc.fctm(30) == pytest.approx(2.8965, abs=1e-4)
    assert anc.fctm(60) == pytest.approx(4.3547, abs=1e-4)
    assert mt.eci(30) == pytest.approx(30672, abs=1)
    assert mt.ecs(30) == pytest.approx(26838, abs=1)
    assert mt.eci(60) == pytest.approx(41611, abs=2)
    assert anc.lb(30, 16) == pytest.approx(533.7, abs=0.1)
    assert anc.lb(60, 16) == pytest.approx(400.0)
    assert anc.eta3(32) == pytest.approx(1.0) and anc.eta3(40) == pytest.approx(0.92)
    assert anc.eta1(500.0) == 2.25 and anc.eta1(600.0) == 1.4 and anc.eta1(450.0) is None


@pytest.mark.parametrize("fck", [25.0, 30.0, 50.0, 55.0, 60.0, 90.0])
def test_motores_portados_dao_o_ponto_unico(fck):
    from estructo.fundacoes.blocos import bielas
    from estructo.fundacoes.estacas.fundacalc import calculo as fc
    from estructo.fundacoes.estacas.fundacalc import parametros as fpm
    from estructo.fundacoes.muros.motor import ancoragem as mancor
    from estructo.fundacoes.cortinas.motor import dimensionamento as cmd
    from estructo.fundacoes.muros.motor import dimensionamento as md
    from estructo.fundacoes.sapatas.sapatacalc import rules
    from estructo.protensao.vigacalc import protensao_calculo as pc
    from estructo.vigas import els, flexao

    f = anc.fctm(fck)
    assert flexao.concreto(fck).fctm == pytest.approx(f)
    assert pc.fctm(fck) == pytest.approx(f)
    assert rules.fctm(fck) == pytest.approx(f)
    assert md.fctm(fck) == pytest.approx(f)
    assert cmd.fctm(fck) == pytest.approx(f)
    assert rules.ecs(fck, 1.2) == pytest.approx(mt.ecs(fck, 1.2))
    assert els.modulo(fck, "basalto").eci == pytest.approx(mt.eci(fck, 1.2))
    assert bielas.modulo_ecs(fck) == pytest.approx(mt.ecs(fck) * 1000.0)
    par = fpm.Parametros()
    assert fc.modulo_concreto(fck, par) == pytest.approx(mt.ecs(fck, par.alfa_e))
    assert rules.fbd(fck, 1.4, 20.0) == pytest.approx(anc.fbd(fck, 20.0))
    assert mancor.fbd(fck, 1.4, 500.0, 20.0) == pytest.approx(anc.fbd(fck, 20.0))
    # M1 (revisão de 10/12/2026): a ancoragem e o Eci da cortina pelo mesmo ponto único do muro
    from estructo.fundacoes.cortinas.motor import ancoragem as cancor
    from estructo.fundacoes.cortinas.motor.cortina import deslocamento as cdes
    assert cancor.fbd(fck, 1.4, 500.0, 20.0) == pytest.approx(anc.fbd(fck, 20.0))
    for phi in (10.0, 25.0, 32.0, 40.0):
        assert cancor.eta3(phi) == mancor.eta3(phi) == anc.eta3(phi)
    for alfa in (0.7, 1.0, 1.2):
        m = cdes.modulo_elasticidade(fck, alfa)
        assert m["Eci"] == pytest.approx(mt.eci(fck, alfa)) and m["Ecs"] == pytest.approx(mt.ecs(fck, alfa))


def test_blocos_lb_do_tirante():
    from estructo.fundacoes.blocos import armacao as ar
    assert ar.lb_tirante_cm(30.0, 16.0, "50A") == pytest.approx(53.37, abs=0.01)
    assert ar.lb_tirante_cm(60.0, 16.0, "50A") == pytest.approx(40.0)


def test_eta1_um_so_valor():
    """D-572 (Eng. Rodrigo, 24/11/2026): o CA-60 do escritório é entalhado, η1 = 1,4 (NBR 6118:2023, tabela 8.2) em
    todo motor."""
    from estructo.fundacoes.muros.motor import dimensionamento as md
    from estructo.fundacoes.sapatas.sapatacalc import rules
    from estructo.vigas import els
    assert rules.ETA1 == md.ETA1 == {250.0: 1.0, 500.0: 2.25, 600.0: 1.4}
    assert els.ETA1 == {"CA-50": 2.25, "CA-60": 1.4}


# expressões de 8.2.5 e 8.2.8 escritas à mão; só o ponto único (e o artigo de Araújo da pele dos blocos, que é a
# fórmula do CEB, não a da NBR) pode tê-las
# M1 (revisão de 10/12/2026): «5600.» e «132.» (ponto sem zero) escapavam dos padrões; a cortina tinha os dois
PADROES = [r"fck\s*\*\*\s*\(\s*2(\.0*)?\s*/\s*3", r"5600(\.0*)?\s*\*\s*(math\.)?sqrt", r"\(\s*132(\.0*)?\s*-\s*phi"]
PERMITIDOS = {"normas/materiais_6118.py", "concreto/ancoragem.py", "fundacoes/blocos/pele.py"}


def test_sem_copias_das_formulas():
    achados = []
    for p in RAIZ.rglob("*.py"):
        rel = p.relative_to(RAIZ).as_posix()
        if rel in PERMITIDOS:
            continue
        texto = p.read_text(encoding="utf-8")
        for padrao in PADROES:
            for m in re.finditer(padrao, texto):
                linha = texto[:m.start()].count("\n") + 1
                if not texto.splitlines()[linha - 1].lstrip().startswith("#"):
                    achados.append(f"{rel}:{linha}")
    assert achados == []
