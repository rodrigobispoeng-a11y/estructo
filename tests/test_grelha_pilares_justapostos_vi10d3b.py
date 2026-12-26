"""VI.10d3b, G1 da OBRA-4 (D-1263): a ponta da viga que termina DENTRO de um pilar apoia só nele, mesmo com outro pilar
justaposto a poucos centímetros (na obra, a V253 termina dentro do P964 e o P962 fica 3 cm adiante).

Antes, a regra da «ponta encostada na face» (distância até b/2) dava à mesma ponta um segundo apoio no pilar vizinho;
a estação da ponta já era o nó do primeiro pilar e o nó do segundo ficava sem barra: K3-NO-SOLTO, grelha recusada.

Oráculo independente (conta à mão; γc = 25 kN/m³, NBR 6120:2019, tabela 1; equilíbrio do corpo livre): viga V1 de
0,20 × 0,50 m do eixo do P1 (0; 0) até x = 4,14 m, dentro do P2 (0,30 × 0,20, centro em x = 4,00, faces 3,85 e 4,15);
P3 justaposto (0,30 × 0,20, centro em x = 4,33, face em 4,18, a 4 cm da ponta, menos que b/2 = 10 cm). Sem laje.
Geometria à mão: a ponta x = 4,14 está dentro do P2 (3,85 ≤ 4,14 ≤ 4,15), então apoia no P1 e no P2; o P3 não recebe a
viga (aviso K3-PILAR-SEM-BARRA) e todo nó da grelha tem barra.
"""
from estructo.analitico import grelha
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from test_grelha_pavimento import _pilar


def _modelo():
    ed = Edificio("Justapostos", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                              Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    for chave in ("grelha_apoio_elastico_independente", "grelha_apoio_laje_pilar_independente"):
        proj.criterios.append(Criterio(chave, 0.0, "edifício", ed.id))
    _pilar(ed, "P1", 0.0, 0.0, fund, fund)
    _pilar(ed, "P2", 4.00, 0.0, fund, fund, b=0.30, h=0.20)
    _pilar(ed, "P3", 4.33, 0.0, fund, fund, b=0.30, h=0.20)
    cob.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.14, 0.0)]))
    return proj, ed, cob


def test_ponta_dentro_de_um_pilar_nao_apoia_no_vizinho():
    proj, ed, cob = _modelo()
    g = grelha.gerar(proj, ed, cob.id, 1)
    assert not g.erros, [d.codigo for d in g.erros]
    nomes = {p.id: p.nome for p in ed.pilares}
    apoios = sorted(nomes[o.elemento_id] for v in g.vinculos for o in v.origem if o.elemento_id in nomes)
    assert apoios == ["P1", "P2"]
    assert any(d.codigo == "K3-PILAR-SEM-BARRA" and nomes.get(d.elemento_id) == "P3" for d in g.diagnosticos)

