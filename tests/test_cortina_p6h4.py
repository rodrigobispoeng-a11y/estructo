"""P.6h4 [validação]: a cortina de estacas do Estructo contra o MuroCalc, caso a caso.

Oráculo independente: a mesma cortina digitada no próprio MuroCalc (repositório murocalc, commit c02aea7, item 8.94), como
o engenheiro faria: projeto inicial do app, alinhamento da cortina, trecho trocado para CORTINA pelo `secao.trocar_tipologia`
(pré-dimensionamento desligado), os mesmos dados de solo e de cortina digitados e o resto nos padrões do app; armadura
automática (`cortina.armadura_auto.aplicar_automatica`) e `cortina.verificacao.analisar_cortina`. Os números abaixo
saíram do MuroCalc pelo `tools/comparar_cortina_murocalc.py` (27/11/2026) e não são ajustados para o Estructo passar.

O Estructo calcula pelo modelo: a cortina lançada (largura da viga pela `largura_viga_inicial`, como no lançamento) →
`dimensionar_cortina`. Única entrada que difere do digitado no app: o γsat (20 kN/m³ no Estructo, em branco no app), que só
entra com NA; no caso com NA os dois têm 20.
"""
import math

import pytest

from estructo.fundacoes.cortinas import dimensionamento as dc
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import cortinas as ct

# nome: (dados da cortina, [(nº de estacas, ficha m, Md kN·m, Vd kN, deslocamento do topo m, armadura) por trecho])
CASOS = {
    "C1 justaposta D60 H6": (
        dict(tipologia="Justaposta", diametro=0.60, espacamento=0.60, altura_escavacao=6.0, gama=17.0, phi=30.0,
             coesao=0.0, sobrecarga=0.0, metodo="Rankine"),
        [(11, 6.4263366727111855, 335.9637155766595, 241.73526787641217, 0.15188919688121577, (20, 16.0, 8.0, 0.10))]),
    "C2 espaçada D60 s1,20 H4 q10": (
        dict(tipologia="Espaçada", diametro=0.60, espacamento=1.20, altura_escavacao=4.0, gama=18.0, phi=30.0,
             coesao=0.0, sobrecarga=10.0, metodo="Rankine"),
        [(6, 5.401969295935704, 319.5824743974947, 229.09254911885836, 0.12615537907859203, (31, 12.5, 8.0, 0.10))]),
    "C3 justaposta D50 H3 c10 q20 Coulomb": (
        dict(tipologia="Justaposta", diametro=0.50, espacamento=0.50, altura_escavacao=3.0, gama=19.0, phi=28.0,
             coesao=10.0, sobrecarga=20.0, metodo="Coulomb"),
        [(13, 2.169463497377002, 21.279627245591314, 37.79089072850716, 0.11640962527030477, (10, 10.0, 5.0, 0.05))]),
    "C4 espaçada D80 s1,50 H5": (
        dict(tipologia="Espaçada", diametro=0.80, espacamento=1.50, altura_escavacao=5.0, gama=18.0, phi=32.0,
             coesao=5.0, sobrecarga=10.0, metodo="Rankine"),
        [(5, 4.616663128801152, 380.4542328090984, 317.47393425328295, 0.2066145626324328, (35, 10.0, 6.3, 0.05))]),
    "C5 espaçada D70 s1,40 H4,5 em dois trechos": (
        dict(tipologia="Espaçada", diametro=0.70, espacamento=1.40, altura_escavacao=4.5, gama=18.0, phi=30.0,
             coesao=0.0, sobrecarga=15.0, metodo="Rankine", pontos=[(0.0, 0.0), (8.0, 0.0), (8.0, 5.0)]),
        [(7, 6.232382872112794, 553.2564519645958, 346.93808903552053, 0.14135301260963423, (28, 16.0, 6.3, 0.05)),
         (5, 6.141157702695342, 512.3656423366866, 331.3626410677662, 0.13351985159207214, (25, 16.0, 6.3, 0.05))]),
    "C6 justaposta D60 H5 com NA a -2,00": (
        dict(tipologia="Justaposta", diametro=0.60, espacamento=0.60, altura_escavacao=5.0, gama=18.0, phi=30.0,
             coesao=0.0, sobrecarga=10.0, metodo="Rankine", nivel_agua=-2.0, gama_sat=20.0),
        [(11, 11.252852106944196, 631.665855640569, 306.854385294608, 0.28220039536775604, (28, 20.0, 10.0, 0.10))]),
}


def _dimensionar(dados):
    ed = Edificio("Cortina", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação")])
    proj = Projeto(edificios=[ed])
    d = dict(dados)
    d["phi"] = math.radians(d["phi"])
    pontos = d.pop("pontos", [(0.0, 0.0), (6.0, 0.0)])
    c = ct.CortinaEstacas(nome="CE1", id="CE1", pontos=pontos, integrado=False,
                          largura_viga=ct.largura_viga_inicial(d["diametro"]), **d)
    ed.pavimentos[0].cortinas.append(c)
    return dc.dimensionar_cortina(ed, c, proj)


@pytest.mark.parametrize("nome", list(CASOS))
def test_cortina_igual_ao_murocalc(nome):
    dados, esperado = CASOS[nome]
    r = _dimensionar(dados)
    assert r.erro is None, r.erro
    assert len(r.trechos) == len(esperado)
    for t, (n, ficha, md, vd, desloc, (nb, phi, phi_e, passo)) in zip(r.trechos, esperado):
        assert t.n_estacas == n
        assert t.ficha == pytest.approx(ficha, rel=1e-9)
        assert t.Md == pytest.approx(md, rel=1e-9) and t.Vd == pytest.approx(vd, rel=1e-9)
        # D-661 (Eng. Rodrigo, 27/11/2026): 0,01 % só no deslocamento do topo (molas resolvidas por iteração; 1e-5 entre
        # o ambiente do oráculo e o CI Linux); o resto exato
        assert t.analise["resumo"]["deslocamento"]["delta"] == pytest.approx(desloc, rel=1e-4)
        a = t.armadura
        assert (a["n"], a["diameter"], a["espiral"]["diameter"]) == (nb, phi, phi_e)
        assert a["espiral"]["passo"] == pytest.approx(passo)
