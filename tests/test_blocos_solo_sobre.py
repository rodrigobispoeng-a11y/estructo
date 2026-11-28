"""Q.4d (D-700): solo sobre o topo do bloco entra como carga permanente junto do peso próprio.

Oráculos: cálculos à mão escritos em cada teste (CLAUDE.md). Peso específico do solo: 18 kN/m³ (o γ de reaterro do
SapataCalc, valor do critério `blocos_gama_solo`); concreto armado 25 kN/m³ (NBR 6120:2019, tabela 1).
"""
import math

import pytest

from estructo.fundacoes.blocos.contrato import (
    Bloco,
    Carregamento,
    Esforcos,
    Estaca,
    PilarNoBloco,
    peso_proprio,
    retangulo,
)
from estructo.fundacoes.blocos.criterios import parametros
from estructo.fundacoes.blocos.reacoes import nokkentved
from estructo.modelo import ERRO, Criterio, Edificio, Pavimento, Projeto, validar
from estructo.modelo import blocos as bl
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el


def _contrato(solo=0.0):
    est = tuple(Estaca(f"E{i}", x, y, 0.4) for i, (x, y) in
                enumerate(((-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)), 1))
    return Bloco("B1", ((-1, -1), (1, -1), (1, 1), (-1, 1)), 0.8, est,
                 (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.4, 0.4)),), solo=solo)


def test_peso_proprio_com_solo_sobre_o_topo():
    # Bloco 2,00 × 2,00 × 0,80; solo de 1,00 m a 18 kN/m³ = 18 kPa.
    # Concreto: 25 × 4 × 0,8 = 80 kN; solo: 18 × 4 = 72 kN; W = 152 kN no centro
    assert peso_proprio(_contrato(18.0)) == pytest.approx((152.0, 0.0, 0.0))
    assert _contrato(18.0).peso_por_volume == pytest.approx(25.0 + 18.0 / 0.8)
    assert peso_proprio(_contrato()) == pytest.approx((80.0, 0.0, 0.0))


def test_reacoes_crescem_um_quarto_do_solo_por_estaca():
    # R1 com peso próprio: N = 1000 kN + W. Sem solo, cada estaca (1000 + 80)/4 = 270; com 18 kPa,
    # (1000 + 152)/4 = 288, isto é, +72/4 = +18 kN por estaca
    carga = Carregamento("C1", {"P1": Esforcos(N=1000.0)}, com_peso_proprio=True)
    sem = [r.normal for r in nokkentved(_contrato(), carga).estacas]
    com = [r.normal for r in nokkentved(_contrato(18.0), carga).estacas]
    assert sem == pytest.approx([270.0] * 4)
    assert com == pytest.approx([288.0] * 4)


def test_criterio_padrao_18_kn_por_m3():
    assert parametros().gama_solo == pytest.approx(18.0)
    assert parametros([Criterio("blocos_gama_solo", 20.0)]).gama_solo == pytest.approx(20.0)


def _caso():
    ed = Edificio("Blocos", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    fund, tipo = ed.pavimentos
    p1 = el.Pilar("P1", id="P1", x=5.0, y=2.0, nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id,
                  nasce_em="Pilar, sapata, bloco, tubulão ou cortina")
    el.sincronizar_lances(ed, p1)
    for lc in p1.lances:
        lc.b, lc.h = 0.20, 0.50
    ed.pilares.append(p1)
    b1 = el.BlocoEstacas("B1", id="B1", origem=(5.0, 2.0), angulo=math.pi / 2,
                         contorno=[(-0.85, -0.35), (0.85, -0.35), (0.85, 0.35), (-0.85, 0.35)], altura=0.70,
                         desnivel_topo=0.50, embutimento=0.05,
                         estacas=[Estaca("E1", -0.60, 0.0, 0.40), Estaca("E2", 0.60, 0.0, 0.40)], pilares=["P1"])
    fund.blocos.append(b1)
    return proj, ed, fund, b1


def test_altura_do_solo_pelo_desnivel_ou_informada():
    *_r, b1 = _caso()
    assert bl.altura_do_solo(b1) == pytest.approx(0.50)       # None: topo 0,50 abaixo da planta (terreno na planta)
    b1.altura_solo = 1.20
    assert bl.altura_do_solo(b1) == pytest.approx(1.20)
    b1.altura_solo, b1.desnivel_topo = None, -0.10            # topo acima da planta: sem solo
    assert bl.altura_do_solo(b1) == 0.0


def test_contrato_do_modelo_leva_o_solo():
    # 18 kN/m³ × 0,50 m = 9 kPa; peso = 25 × 1,70 × 0,70 × 0,70 + 9 × 1,70 × 0,70 = 20,825 + 10,71 = 31,535 kN
    _p, ed, fund, b1 = _caso()
    c = bl.para_contrato(ed, fund.id, b1, 18.0)
    assert c.solo == pytest.approx(9.0)
    assert peso_proprio(c)[0] == pytest.approx(31.535)
    assert bl.para_contrato(ed, fund.id, b1).solo == 0.0      # sem γ (desenho): sem solo


def test_altura_negativa_e_erro_e_comando_altera():
    proj, ed, fund, b1 = _caso()
    b1.altura_solo = -0.2
    assert any(p.caminho.endswith("altura_solo") for p in validar(proj) if p.severidade == ERRO)
    b1.altura_solo = None
    dif = cmd.alterar(ed, "B1", altura_solo=0.8)
    assert dif.alterados[0].depois.altura_solo == 0.8
    assert bl.parametros_do_bloco(dif.alterados[0].depois)["altura_solo"] == 0.8


def test_janela_do_bloco_solo_pelo_dfs_ou_informado(qtbot):
    from estructo_ui.blocos.lancamento import DialogoBloco
    d = DialogoBloco()
    qtbot.addWidget(d)
    assert d.solo_auto.isChecked() and not d.altura_solo.isEnabled()
    assert d.valores()["altura_solo"] is None
    d.solo_auto.setChecked(False)
    d.altura_solo.setValue(1.5)
    assert d.altura_solo.isEnabled() and d.valores()["altura_solo"] == pytest.approx(1.5)
    assert DialogoBloco(anteriores={"altura_solo": 0.8}).valores()["altura_solo"] == pytest.approx(0.8)


def test_permanentes_favoraveis_sem_o_solo():
    # D-206/D-700: na combinação favorável (tração nas estacas) o solo sai. Bloco do primeiro teste com 18 kPa,
    # γ = 1,0 no concreto e 0 no solo: W = 80 kN; com N = −400 (arrancamento), cada estaca (−400 + 80)/4 = −80
    from estructo.fundacoes.blocos.contrato import fator_do_peso
    b = _contrato(18.0)
    fav = Carregamento("F", {"P1": Esforcos(N=-400.0)}, True, 1.0, fator_solo=0.0)
    assert fator_do_peso(b, fav) * b.peso_por_volume == pytest.approx(25.0)
    assert [r.normal for r in nokkentved(b, fav).estacas] == pytest.approx([-80.0] * 4)
    # desfavorável: o solo com o γ do peso próprio (1,4)
    des = Carregamento("D", {"P1": Esforcos(N=0.0)}, True, 1.4)
    assert fator_do_peso(b, des) == pytest.approx(1.4)


def test_combinacoes_favoraveis_marcam_o_solo_fora():
    from estructo.fundacoes.blocos.cargas import CasoCarga, gerar
    combs, _ = gerar([CasoCarga("G", "permanente", {"P1": Esforcos(N=500.0)})])
    fav = [c for c in combs if "favoráveis" in c.nome]
    assert fav and all(c.carregamento.fator_solo == 0.0 for c in fav)
    assert all(c.carregamento.fator_solo is None for c in combs if "favoráveis" not in c.nome)
