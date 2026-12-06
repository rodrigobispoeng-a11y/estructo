"""FR.2c1: traspasse de 2·ℓb no pilar em balanço/travado numa só direção e arranque do pilar que nasce em viga
(procedimento França 9300, D-1161).

Oráculo à mão (NBR 6118:2023, 9.3.2.1, 9.4.2.4, 9.4.2.5, 9.5.2.2; CA-50, boa aderência, η1 = 2,25):
- φ12,5 em C30: fctd = 0,21·30^(2/3)/1,4 = 1,4482 MPa; fbd = 2,25·1,4482 = 3,2585; fyd = 434,78;
  ℓb = (12,5/4)·434,78/3,2585 = 416,97 mm; 2·ℓb = 833,9 mm → 85 cm (de 5 em 5 cm para cima); 40φ = 50 cm.
- φ10 em C30: ℓb = (10/4)·434,78/3,2585 = 333,6 mm → ℓb,nec reta 35 cm; 40φ = 40 cm.
Regras, com as nossas palavras (o material França não vem para o repositório): no pilar em balanço, travado numa só
direção, de tração e compressão ou de compatibilização, a emenda é de 2·ℓb (nunca os 40φ do escritório); o pilar que
nasce em viga arranca mín(40φ; altura da viga menos o cobrimento), com pendência quando fica abaixo de ℓb,nec.
"""
from __future__ import annotations

import pytest

from estructo.pilares import armacao as ar

PHI = 12.5


def _lances():
    return [ar.LanceArmacao("Térreo", 0.0, 3.0, 0.20, 0.40, 6, PHI, 5.0, 0.15, arranjo=(2, 3)),
            ar.LanceArmacao("Cobertura", 3.0, 6.0, 0.20, 0.40, 6, PHI, 5.0, 0.15, arranjo=(2, 3))]


def _armar(**kw):
    base = {"fck": 30.0, "cobrimento": 0.03, "prolongamento_topo": 0.50, "fim_no_topo": True,
            "traspasse_escritorio": True, "estribos_traspasse": ar.TRASPASSE_CONSTANTE}
    base.update(kw)
    return ar.armar_pilar(_lances(), **base)


def _long(arm, nivel):
    return [p.comprimento_cm for p in arm.posicoes if p.tipo == "longitudinal" and nivel in p.lances]


def test_balanco_emenda_com_2_lb_e_nao_40_phi():
    # à mão: 1º lance = 300 + traspasse; 40φ do escritório = 50 → 350; 2·ℓb = 85 → 385. O último não muda (297).
    assert _long(_armar(), "Térreo") == [350]
    com = _armar(traspasse_2lb=True)
    assert _long(com, "Térreo") == [300 + 85]
    assert _long(com, "Cobertura") == [297]
    assert {(e.comprimento_cm, e.tracionadas) for e in com.emendas} == {(85, True)}


# ------------------------------------------------------------------------------------------------ no modelo
def _caso(h_viga=0.40, trabalho="Compressão", **pilar):
    from test_fatia_pilar_7 import _caso as caso7
    ed, p3 = caso7(trabalho)
    ter = next(p for p in ed.pavimentos if p.nome == "Térreo")
    ter.vigas[0].h = h_viga
    for k, v in pilar.items():
        setattr(p3, k, v)
    return ed, p3


def test_criterio_de_balanco_pelo_coeficiente_de_flambagem():
    from estructo.aplicacoes import pilares_do_modelo as pm
    ed, p = _caso()
    assert not pm.traspasse_2lb(p, None)
    for k, v in (("flambagem_x", 2.0), ("flambagem_y", 2.1), ("trabalho", "Compatibilização"),
                 ("trabalho", "Tração e compressão")):
        _ed, q = _caso(**{k: v})
        assert pm.traspasse_2lb(q, None), (k, v)
        assert not pm.traspasse_2lb(q, {"traspasse_balanco": "Nunca"})


def test_arranque_em_viga_mais_alta_que_40_phi():
    # P3 20 × 20, 4 φ10 (partida), nasce na V2: 40φ = 40 cm < 100 − 3 (cobrimento da viga, CAA II) = 97 → 40 cm
    from estructo.aplicacoes import pilares_do_modelo as pm
    ed, p = _caso(h_viga=1.00)
    *_, arm = pm.armar(ed, p)
    assert arm.embutimento_arranque == pytest.approx(0.40) and arm.gancho_arranque_cm == 0
    assert not any("D-581" in t or "D-1161" in t for t in arm.pendencias)


def test_arranque_em_viga_baixa_vai_ate_o_fundo():
    # V2 40: 40 − 3 = 37 cm < 40φ = 40 → 37 cm ≥ ℓb,nec 35: sem pendência
    from estructo.aplicacoes import pilares_do_modelo as pm
    ed, p = _caso(h_viga=0.40)
    *_, arm = pm.armar(ed, p)
    assert arm.embutimento_arranque == pytest.approx(0.37)
    assert not any("D-1161" in t for t in arm.pendencias)
    # V2 30: 30 − 3 = 27 cm < ℓb,nec 35 → pendência «rever o número de barras»
    ed, p = _caso(h_viga=0.30)
    *_, arm = pm.armar(ed, p)
    assert arm.embutimento_arranque == pytest.approx(0.27)
    assert any("27 cm" in t and "35 cm" in t and "D-1161" in t for t in arm.pendencias)


def test_arranque_em_viga_desligado_volta_a_d581():
    from estructo.aplicacoes import pilares_do_modelo as pm
    ed, p = _caso(h_viga=1.00)
    *_, arm = pm.armar(ed, p, arranque={"arranque_viga": "Como sem fundação (D-581)"})
    assert arm.embutimento_arranque == pytest.approx(0.35)
    assert any("D-581" in t for t in arm.pendencias)


def test_criterios_chegam_pelas_opcoes():
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.modelo import Obra, Projeto
    ed, _p = _caso()
    op = pm.opcoes_de_arranque(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]), ed)
    assert (op["traspasse_balanco"], op["arranque_viga"]) == ("Pelo procedimento França",) * 2
