"""PB.8b (D-1176, achado da rodada EST-PB7B): a cortina de estacas calcula em CAA III.

Oráculo (NBR 6118, Tab. 7.2, à mão): CAA III, concreto armado: viga/pilar 40 mm; em contato com o solo 40 mm; nota
da tabela para peça em contato com o solo junto à fundação: ≥ 45 mm (o mínimo do app, D-84/D-155). Logo a face livre
da cortina vai com 40 mm e a face do solo com máx(40; 45) = 45 mm. Antes, a face livre ficava nos 30 mm do padrão do
motor e o `project.validate` recusava («cobrimento abaixo do mínimo ... para CAA III»). CAA III pede ≥ C35 (Tab. 7.1):
o edifício vai com C40 nas fundações."""
import math

from estructo.fundacoes.cortinas import dimensionamento as dc
from estructo.fundacoes.cortinas.motor import project as mp
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import cortinas as ct


def _caso(caa):
    ed = Edificio("Cortina", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação")])
    ed.caa = caa
    ed.fck_fundacoes = 40.0
    proj = Projeto(edificios=[ed])
    c = ct.CortinaEstacas(nome="CE1", id="CE1", pontos=[(0.0, 0.0), (6.0, 0.0)], tipologia="Justaposta",
                          diametro=0.60, espacamento=0.60, altura_escavacao=4.0, gama=17.0, phi=math.radians(30.0),
                          coesao=0.0, sobrecarga=0.0, metodo="Rankine", integrado=False)
    ed.pavimentos[0].cortinas.append(c)
    return proj, ed, c


def test_cortina_em_caa_iii_leva_os_cobrimentos_da_tabela():
    proj, ed, c = _caso("III")
    assert ed.caa_projeto == "III"
    p = dc.projeto_da_cortina(ed, c, proj)
    m = p["segments"][0]["materials"] if "segments" in p else p["trechos"][0]["materials"]
    assert abs(m["cover_free"] - 0.040) < 1e-9
    assert abs(m["cover_soil"] - 0.045) < 1e-9
    r = dc.dimensionar_cortina(ed, c, proj)
    assert "cobrimento abaixo do mínimo" not in (r.erro or "")


def test_caa_ii_fica_com_os_cobrimentos_de_antes():
    # CAA II: viga/pilar 30 mm (= o padrão do motor) e solo 45 mm (= o padrão do motor): nada muda
    proj, ed, c = _caso("II")
    p = dc.projeto_da_cortina(ed, c, proj)
    m = p["segments"][0]["materials"] if "segments" in p else p["trechos"][0]["materials"]
    padrao = mp.new_segment("T")["materials"]
    assert (m["cover_free"], m["cover_soil"]) == (padrao["cover_free"], padrao["cover_soil"])
