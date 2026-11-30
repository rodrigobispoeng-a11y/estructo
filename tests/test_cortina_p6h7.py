"""P.6h7 (fatia a): cortina integrada travada pelas lajes dos subsolos (D-600 hipótese 2; decisões do Eng. Rodrigo em
D-684: travada primeiro, repouso K0 na fase final, o piso no fundo não trava).

Oráculos:
- lajes, à mão: topo do terreno contido na cota 0 (térreo, dfs 0), H = 6,00 → fundo −6,00. Térreo (0,00) z = 0,00 e
  subsolo 01 (−3,00) z = 3,00 travam; subsolo 02 (−6,00) está no fundo e não trava (D-684 c); a fundação (−7,00) não
  conta;
- ficha, esforços, deslocamento e armadura: a mesma cortina no MuroCalc (commit c02aea7) com a aba Fases digitada
  (fase «Escavação em balanço», ativo; final com lajes rígidas a 0 e 3,00 m, repouso), pelo
  `tools/comparar_cortina_murocalc.py` (caso C10, 28/11/2026); números do app, sem ajuste; o deslocamento com a
  tolerância da D-663. Conferência: Md = 1,3 · Mk (a fase de construção, γf 1,3, governa).
"""
import math

import pytest

from estructo.fundacoes.cortinas import dimensionamento as dc
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import cortinas as ct


def _caso(**k):
    ed = Edificio("Cortina", "Residencial", pavimentos=[
        Pavimento("Fundação", -7.0, 1.0, "Fundação"), Pavimento("Subsolo 02", -6.0, 2.94, "Subsolo"),
        Pavimento("Subsolo 01", -3.0, 3.0, "Subsolo"), Pavimento("Térreo", 0.0, 3.0, "Térreo")])
    proj = Projeto(edificios=[ed])
    d = dict(nome="CE1", id="CE1", pontos=[(0.0, 0.0), (6.0, 0.0)], tipologia="Justaposta", diametro=0.60,
             espacamento=0.60, altura_escavacao=6.0, gama=18.0, phi=math.radians(30.0), coesao=0.0, sobrecarga=10.0,
             metodo="Rankine", integrado=True, largura_viga=ct.largura_viga_inicial(0.60, None))
    d.update(k)
    c = ct.CortinaEstacas(**d)
    ed.pavimentos[3].cortinas.append(c)
    return proj, ed, c


def test_lajes_que_travam():
    proj, ed, c = _caso()
    assert dc.lajes_da_cortina(ed, c) == [("Térreo", 0.0), ("Subsolo 01", 3.0)]
    c.dfs = 0.5                                  # topo a −0,50: o térreo fica acima e não trava; fundo −6,50
    assert dc.lajes_da_cortina(ed, c) == [("Subsolo 01", 2.5), ("Subsolo 02", 5.5)]
    c.dfs, c.integrado = 0.0, False
    assert dc.lajes_da_cortina(ed, c) == []


def test_fases_do_app():
    fases = dc.fases_travadas([("Térreo", 0.0), ("Subsolo 01", 3.0)])
    assert [f["final"] for f in fases] == [False, True]
    assert (fases[0]["tipo_empuxo"], fases[0]["apoios"]) == ("ativo", [])
    assert fases[1]["tipo_empuxo"] == "repouso"
    assert fases[1]["apoios"] == [dict(cota=0.0, tipo="laje"), dict(cota=3.0, tipo="laje")]


def test_pelo_modelo_igual_ao_murocalc_com_as_fases():
    proj, ed, c = _caso()
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.erro is None, r.erro
    t = r.trechos[0]
    res = t.analise["resumo"]
    assert t.ficha == pytest.approx(7.018826564275658, rel=1e-9)
    assert t.Md == pytest.approx(424.47065270915874, rel=1e-9)
    assert t.Vd == pytest.approx(277.3278231624095, rel=1e-9)
    assert res["Mk"] == pytest.approx(326.51588669935285, rel=1e-9)
    assert t.Md == pytest.approx(1.3 * res["Mk"], rel=1e-9)
    assert res["deslocamento"]["delta"] == pytest.approx(0.1819878085529319, rel=1e-4)   # D-663
    a = t.armadura
    assert (a["n"], a["diameter"], a["espiral"]["diameter"], a["espiral"]["passo"]) == (17, 20.0, 8.0, 0.075)
    assert r.hipoteses[0].startswith("cortina travada pelas lajes")
    assert any("D-684" in x for x in r.avisos)


def test_integrada_sem_laje_no_trecho_continua_em_balanco_com_aviso():
    proj, ed, c = _caso(altura_escavacao=2.5, dfs=0.2)     # topo −0,20, fundo −2,70: nenhuma laje entre eles
    assert dc.lajes_da_cortina(ed, c) == []
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.erro is None and dc.INTEGRADA in r.avisos
    assert not r.projeto_app["segments"][0]["cortina"].get("fases")
