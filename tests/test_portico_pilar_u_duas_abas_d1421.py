"""D-1421: viga que cruza as duas abas de um pilar em U (Botanique, V1030 sobre o P13 no 12-RESERVATÓRIO).

No TQS (ESPACIAL/FOR0001.POR da obra) a V1030 apoia em cada aba do P13 com o seu offset rígido até o nó do centroide
(barras 13413/13414 na aba de baixo, 13426/13427 na de cima) e segue contínua pela abertura do U, com o nó do encontro
da V1010 no meio (nó 12697). No Estructo o trecho do pilar ia da primeira à última travessia: a V1030 não tinha nó no
meio, a V1010 ficava com a ponta solta (rótula na ponta, matriz singular) e o processamento global parava.

Caso (oráculo à mão): P1 em U com o centroide fora da viga: abas de 2,20 × 0,25 m em y 0..0,25 e 4,11..4,36, alma de
0,25 m em x 1,95..2,20, abertura para x < 1,95. VA no x = 0,075 de y −0,50 a 4,86, com vértices em y 0,125 e 4,235
(dentro das abas, como os da V1030); VB no y = 1,50 de x −2,00 (P2) até a VA. Esperado: duas ligações da VA ao nó do P1
(pontos físicos em y = 0,125 e 4,235) e o nó do encontro (0,075; 1,50) comum à VA e à VB.
"""
import pytest

from estructo.analitico import portico
from estructo.modelo import Pavimento
from estructo.modelo import elementos as el
from tests.test_portico_espacial import _pilar, _pilar_poligonal, _projeto

U = [(0.0, 0.0), (2.2, 0.0), (2.2, 4.36), (0.0, 4.36), (0.0, 4.11), (1.95, 4.11), (1.95, 0.25), (0.0, 0.25)]


def _caso():
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    p1 = _pilar_poligonal(ed, "P1", 0.0, 0.0, U, fund, fund)
    _pilar(ed, "P2", -2.0, 1.5, 0.20, 0.20, fund, fund)
    va = el.Viga("VA", b=0.15, h=0.60, pontos=[(0.075, -0.5), (0.075, 0.125), (0.075, 4.235), (0.075, 4.86)])
    vb = el.Viga("VB", b=0.20, h=0.60, pontos=[(-2.0, 1.5), (0.075, 1.5)])
    cob.vigas += [va, vb]
    return proj, ed, p1, va, vb


def test_viga_apoia_em_cada_aba_e_segue_pela_abertura():
    proj, ed, p1, va, vb = _caso()
    g = portico._Gerador(proj, ed)
    s = g.gerar()
    assert [d.codigo for d in s.diagnosticos if d.gravidade == "erro"] == []
    offs = {o.id: o for o in s.offsets}
    no_p1 = {n for b in s.barras if any(o.elemento_id == p1.id for o in b.origem) for n in (b.no_i, b.no_j)}
    fisicos = sorted(round(offs[o].ponto_fisico[1], 4) for b in s.barras_de(va.id)
                     for n, o in ((b.no_i, b.offset_i), (b.no_j, b.offset_j))
                     if n in no_p1 and o and offs[o].motivo == "ligacao_viga_pilar")
    assert fisicos == [0.125, 0.125, 4.235, 4.235]         # cada aba: a barra que chega e a que sai
    nos_va = {n for b in s.barras_de(va.id) for n in (b.no_i, b.no_j)}
    nos_vb = {n for b in s.barras_de(vb.id) for n in (b.no_i, b.no_j)}
    (comum,) = nos_va & nos_vb
    assert g.xyz(comum)[:2] == pytest.approx((0.075, 1.5))


def test_pilar_convexo_continua_um_trecho():
    """Retângulo 0,40 × 1,00 com a viga passando por dentro com dois vértices: um trecho só (nada muda)."""
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    p1 = _pilar(ed, "P1", 0.0, 0.0, 0.40, 1.00, fund, fund)
    _pilar(ed, "P2", 0.0, 5.0, 0.20, 0.20, fund, fund)
    va = el.Viga("VA", b=0.15, h=0.60, pontos=[(0.0, -0.3), (0.0, 5.0)])
    cob.vigas.append(va)
    s = portico.gerar(proj, ed)
    offs = {o.id: o for o in s.offsets}
    no_p1 = {n for b in s.barras if any(o.elemento_id == p1.id for o in b.origem) for n in (b.no_i, b.no_j)}
    ligacoes = [b for b in s.barras_de(va.id) for n, o in ((b.no_i, b.offset_i), (b.no_j, b.offset_j))
                if n in no_p1 and o and offs[o].motivo == "ligacao_viga_pilar"]
    assert len(ligacoes) == 1                               # só a barra que sai para o P2 (a ponta fica no pilar)
