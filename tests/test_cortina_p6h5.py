"""P.6h5: cortina secante (a fatia 1 recusava, D-600).

Oráculos:
- contagem (regra D-85 do MuroCalc, nº de vãos par com secundária nas duas pontas), à mão: L = 6,00 m e s = 0,45 m →
  n_vãos = 2·⌈6,00/(2·0,45)⌉ = 2·⌈6,667⌉ = 14, s real = 6,00/14 = 0,4286 m, 15 estacas, 8 secundárias (armadas) e 7
  primárias; com Dp 0,80 e s 0,60: 2·⌈6,00/1,20⌉ = 10 vãos, 11 estacas, 6 secundárias;
- ficha, esforços, deslocamento e armadura: a mesma cortina digitada no MuroCalc (commit c02aea7), pelo
  `tools/comparar_cortina_murocalc.py` (casos C7 e C8, 27/11/2026); números do app, sem ajuste.
"""
import math

import pytest

from estructo.aplicacoes import cortina_desenho as cd
from estructo.fundacoes.cortinas import dimensionamento as dc
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import cortinas as ct

CASOS = {
    "C7 secante D60/Dp60 s0,45 H4 q10": (
        dict(diametro=0.60, espacamento=0.45, altura_escavacao=4.0),
        (15, 8, 6.0 / 14, 4.865739515209572, 215.75682065916072, 202.81741006930253, 0.10267220830062099,
         (19, 12.5, 6.3, 0.05))),
    "C8 secante D60/Dp80 s0,60 H5": (
        dict(diametro=0.60, diametro_primaria=0.80, espacamento=0.60, altura_escavacao=5.0),
        (11, 6, 0.60, 5.943250779330263, 553.2557750968581, 426.4039984030865, 0.21564464290595145,
         (24, 20.0, 12.5, 0.10))),
}


def _caso(**k):
    ed = Edificio("Cortina", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação")])
    proj = Projeto(edificios=[ed])
    d = dict(nome="CE1", id="CE1", pontos=[(0.0, 0.0), (6.0, 0.0)], tipologia="Secante", gama=18.0,
             phi=math.radians(30.0), coesao=0.0, sobrecarga=10.0, metodo="Rankine", integrado=False)
    d.update(k)
    d["largura_viga"] = ct.largura_viga_inicial(d["diametro"], d.get("diametro_primaria"))
    c = ct.CortinaEstacas(**d)
    ed.pavimentos[0].cortinas.append(c)
    return proj, ed, c


@pytest.mark.parametrize("nome", list(CASOS))
def test_secante_igual_ao_murocalc(nome):
    dados, (n, n_arm, s, ficha, md, vd, desloc, (nb, phi, phi_e, passo)) = CASOS[nome]
    proj, ed, c = _caso(**dados)
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.erro is None, r.erro
    t = r.trechos[0]
    assert (t.n_estacas, t.analise["resumo"]["n_armadas"]) == (n, n_arm)
    assert t.s_real == pytest.approx(s)
    assert t.ficha == pytest.approx(ficha, rel=1e-9)
    assert t.Md == pytest.approx(md, rel=1e-9) and t.Vd == pytest.approx(vd, rel=1e-9)
    assert t.analise["resumo"]["deslocamento"]["delta"] == pytest.approx(desloc, rel=1e-4)   # D-661
    a = t.armadura
    assert (a["n"], a["diameter"], a["espiral"]["diameter"]) == (nb, phi, phi_e)
    assert a["espiral"]["passo"] == pytest.approx(passo)
    seg = r.projeto_app["segments"][0]["cortina"]
    assert seg["tipo"] == "SECANTE"
    assert seg["D_primaria"] == (None if "diametro_primaria" not in dados else pytest.approx(dados["diametro_primaria"]))


def _textos(doc):
    return [t for o in doc.objetos if o.anotacao is not None for t in [getattr(o.anotacao, "texto", None)] if t]


def test_detalhe_so_das_secundarias_e_corte_com_as_primarias():
    """As estacas detalhadas são as 8 secundárias (armadas); o corte típico diz as 7 primárias sem armadura."""
    proj, ed, c = _caso(diametro=0.60, espacamento=0.45, altura_escavacao=4.0)
    r = dc.dimensionar_cortina(ed, c, proj)
    docs = cd.documentos_da_cortina(c, r, 0.0)
    est = next(d for d in docs if "ESTACAS" in d.nome)
    tx = _textos(est)
    assert "CE1 ESTACAS SECUNDÁRIAS ø60" in tx and "x8" in tx
    assert "SECANTE - 8 SECUNDÁRIAS ø60 + 7 PRIMÁRIAS ø60 (SEM ARMADURA) C/42.9" in tx         # s real 6,00/14 = 42,9 cm
    # o detalhe do FundaCalc e a tabela de ferros contam as 8 secundárias
    assert est.aplicacao["cortina"]["n_armadas"] == 8


def test_secante_detalhada_pelo_detalhar():
    from estructo.aplicacoes import detalhar as dtl
    proj, ed, c = _caso(diametro=0.60, espacamento=0.45, altura_escavacao=4.0)
    docs, avisos = dtl.gerar(proj, ed, ("cortinas",))
    assert not any("não detalhada" in a for a in avisos)
    assert {d.nome for d in docs} >= {"CE1 ESTACAS", "CE1 VIGA DE COROAMENTO"}
