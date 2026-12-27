"""D-3172 (VI.11h6): a linha do maciço que atravessa a nervura larga de borda vai até o contorno da laje, como no .GRE do TQS V26.

Regra lida na grelha do pavimento-tipo da OBRA-8: a nervura larga tem o eixo a 0,59 m do contorno; as linhas de centro das células
sem fôrma que chegam a ela pelo lado de dentro seguem além do eixo, até o contorno, quando depois dela não há mais laje. A célula
que o contorno corta ao longo da linha fica sem o prolongamento, e o toco de até 5 cm entre o eixo e a face de um pilar não existe.

Caso montado à mão (fôrma C65 do test_grelha_nervurada_celulas_tqs_d1941: intereixo 0,65, centros em 0,325 + 0,65k): a coluna de
centro x = 2,275 não tem fôrma, então o eixo da nervura larga é x = 2,275 e ela vai de 1,915 a 2,635. Acima de y = 1,30 a laje começa em
x = 1,95. As células (2,925; 1,625) e (2,925; 2,275) não têm fôrma; as da coluna x = 3,575 têm. Oráculos à mão:
- linha y = 1,625: a célula da faixa ocupa y = 1,30 a 1,95, toda na laje: a linha começa no contorno, x = 1,95;
- linha y = 2,275: a célula ocupa y = 1,95 a 2,60, mas o contorno sobre a faixa está em y = 2,40: a linha começa no eixo, x = 2,275;
- a laje que continua do outro lado da faixa (test_grelha_nervurada_celulas_tqs_d1941) segue acabando no eixo.
"""
import types

import pytest

from estructo.analitico import grelha
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura
from tests.test_grelha_nervurada_celulas_tqs_d1941 import _barras, _extensao
from tests.test_grelha_pavimento import _gerar, _pilar

pytestmark = pytest.mark.usefixtures("padroes_antes_da_d2240_modulo")   # D-2240: oráculos com os padrões de antes

CONTORNO = [(0.0, 0.0), (4.55, 0.0), (4.55, 3.9), (2.6, 3.9), (2.6, 2.4), (1.95, 2.4), (1.95, 1.3), (0.0, 1.3)]
VAZIOS = ((0.975, 0.975), (1.625, 0.975), (2.925, 0.975), (2.925, 2.925), (3.575, 0.975), (3.575, 1.625), (3.575, 2.275), (3.575, 2.925))


@pytest.fixture(scope="module")
def s(padroes_antes_da_d2240_modulo):
    ed = Edificio("Nervurada", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                          Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (4.55, 0.0), (4.55, 3.9)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    for nome, pts in (("V1", [(0.0, 0.0), (4.55, 0.0)]), ("V2", [(4.55, 0.0), (4.55, 3.9)])):
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    forma = FormaNervura("C65", "Teste", "bidirecional", 0.21, 0.65, 0.60, 0.56, 0.65, 0.60, 0.56)
    cob.lajes.append(el.Laje("L1", tipo="Nervurada", contorno=CONTORNO, espessura=0.25,
                             nervura=el.NervuraLaje(forma, 0.04, 0.0, 0.0, [el.VazioLaje(c) for c in VAZIOS])))
    proj.criterios.append(Criterio("grelha_nervurada_celulas_tqs", 1.0, "edifício", ed.id))
    return _gerar(proj, ed, cob)


def test_nervura_larga_no_meio_das_fileiras_com_forma(s):
    assert _barras(s, "y", 2.275)


def test_linha_da_celula_inteira_vai_ate_o_contorno(s):
    assert _extensao(_barras(s, "x", 1.625))[0] == pytest.approx(1.95, abs=1e-3)


def test_linha_da_celula_cortada_acaba_no_eixo(s):
    assert _extensao(_barras(s, "x", 2.275))[0] == pytest.approx(2.275, abs=1e-3)


@pytest.mark.parametrize("antes, depois", [
    ([(2.275, 2.278), (2.45, 3.9)], [(2.45, 3.9)]),                          # toco solto entre o eixo e a face do pilar
    ([(1.3, 2.275), (2.275, 2.278)], [(1.3, 2.275), (2.275, 2.278)]),        # a linha continua do outro lado do eixo
    ([(2.275, 2.40)], [(2.275, 2.40)]),                                      # 12,5 cm: não é toco
    ([(3.0, 3.003)], [(3.0, 3.003)]),                                        # curto, mas longe da nervura larga
])
def test_toco_entre_o_eixo_e_o_pilar(antes, depois):
    dono = next(c for c in vars(grelha).values() if hasattr(c, "sem_toco_na_nervura_larga"))
    fake = types.SimpleNamespace(_nerv={"largas": {"y": {2.275: 0.72}, "x": {}}})
    assert dono.sem_toco_na_nervura_larga(fake, "x", antes) == depois
