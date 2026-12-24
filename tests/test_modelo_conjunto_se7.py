"""SE.7: o modelo conjunto da janela da interação solo-estrutura. Contas de equilíbrio e de mola em série, com os blocos da SE.3d e da SE.3e."""
import copy

import numpy as np
import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import molas_blocos as mbl
from estructo.fundacoes.blocos import cargas as cb
from estructo.fundacoes.interacao import capacidade, modelo_conjunto as mc, padrao, profundas
from tests.test_portico_blocos_vizinhos_se3d import TIPO, edificio, furo, perfil
from tests.test_portico_molas_dos_blocos_p12e6 import QUATRO, _edificio
from tests.test_portico_molas_reacoes_se3e import PESO, carregado, criterio

COMBS = [cm.CombinacaoAnalise("ELU1", cb.ELU, (("PP", 1.4), ("Variável", 1.4))), cm.CombinacaoAnalise("ELU2", cb.ELU, (("PP", 1.0),)),
         cm.CombinacaoAnalise("CAR1", cb.CARACTERISTICA, (("PP", 1.0), ("Variável", 1.0)))]


def resolver(forcas):
    def f(projeto, ed):
        s = mbl.com_reacoes(projeto, ed, carregado(projeto, ed, forcas))
        return s, cm.resolver_casos(s), COMBS, []
    return f


def quatro(forcas=None, fatores=(), modelo=0):
    ed, _p, projeto = _edificio(QUATRO, modelo=modelo)
    for chave, valor in fatores:
        criterio(projeto, ed, chave, valor)
    return ed, projeto, mc.calcular(projeto, ed, resolver(forcas or {"PP": [(0.0, 1000.0)], "Variável": [(0.0, 200.0)]}))


def test_normal_com_o_peso_do_bloco():
    """Pilar centrado sobre quatro estacas iguais: característica (1000 + 200 + 84)/4; de cálculo 1,4 vez, com o peso do bloco pelo coeficiente
    do peso próprio; e a carga das molas é a característica."""
    ed, _projeto, m = quatro()
    [e] = m.elementos
    assert e.peso == pytest.approx(PESO)
    assert [x.nk_max for x in e.estacas] == pytest.approx([(1200.0 + PESO) / 4] * 4, rel=1e-6)
    assert e.carga == pytest.approx((1200.0 + PESO) / 4, rel=1e-6) and e.da_reacao and e.pior.combinacao == "CAR1"
    assert m.esforcos(e.id, "ELU1")[2].n[0] == pytest.approx(1.4 * (1200.0 + PESO) / 4, rel=1e-6)
    assert m.esforcos(e.id, "ELU2")[2].n[0] == pytest.approx((1000.0 + PESO) / 4, rel=1e-6)
    normal = m.extremos(e.id, 0)[0]
    assert (normal.esforco, normal.combinacao, normal.z) == ("n", "ELU1", 0.0)
    assert normal.valor == pytest.approx(1.4 * (1200.0 + PESO) / 4, rel=1e-6)


def test_recalque_e_capacidade():
    """Uma estaca: recalque = carga ÷ a mola da cabeça da própria estaca; a capacidade é a do cálculo direto no furo."""
    ed, projeto = edificio([furo("SP-01", 3.0, 10)])
    m = mc.calcular(projeto, ed, resolver({"PP": [(0.0, 200.0)], "Variável": [(0.0, 60.0)]}))
    [e] = m.elementos
    q = 260.0 + PESO
    [g] = profundas.estacas_do_grupo(perfil(10), TIPO, 0.40, 1.5, 8.5, [(0.0, 0.0)], q)
    assert e.recalque == pytest.approx(q / profundas.rigidez_axial(g.fuste), rel=1e-5)
    cap = capacidade.estaca(perfil(10), TIPO, 0.40, 1.5, 8.5, par=padrao.parametros(0.40))
    assert (e.capacidade.solo, e.capacidade.concreto) == pytest.approx((cap.solo, cap.concreto))
    assert e.aproveitamento == pytest.approx(q / cap.admissivel, rel=1e-6)
    assert e.situacao == ("Atende" if q <= cap.admissivel else "Não atende: carga")
    assert (e.cota, e.boca) == pytest.approx((-0.60, 0.90))
    pesado = mc.calcular(projeto, ed, resolver({"PP": [(0.0, 3.0 * cap.admissivel)], "Variável": [(0.0, 0.0)]})).elementos[0]
    assert "carga" in pesado.situacao


def test_nao_mexe_no_projeto_e_agregado_da_o_mesmo():
    ed, projeto, m = quatro()
    antes = copy.deepcopy(projeto.criterios)
    mc.calcular(projeto, ed, resolver({"PP": [(0.0, 1000.0)], "Variável": [(0.0, 200.0)]}))
    assert projeto.criterios == antes
    _ed, _p, agregado = quatro(modelo=3)
    assert agregado.elementos[0].recalque == pytest.approx(m.elementos[0].recalque, rel=1e-9)


def test_envoltoria_dos_dois_modelos():
    """Molas pela metade e em dobro: o recalque extremo é o do modelo mole, e a envoltória dos dois contém a de cada um."""
    ed, _p, m = quatro({"PP": [(0.0, 1000.0)], "Variável": [(30.0, 200.0)]},
                       [("portico_molas_vertical_minimo", 0.5), ("portico_molas_horizontal_minimo", 0.5),
                        ("portico_molas_vertical_maximo", 2.0), ("portico_molas_horizontal_maximo", 2.0)])
    b = m.elementos[0].id
    assert m.modelos == (mbl.MINIMO, mbl.MAXIMO)
    assert m.fuste(b, 0, mbl.MAXIMO).nos[3].kh == pytest.approx(4.0 * m.fuste(b, 0, mbl.MINIMO).nos[3].kh)
    x = {e.esforco: e for e in m.extremos(b, 0)}
    assert x["recalque"].modelo == mbl.MINIMO and x["ux"].modelo == mbl.MINIMO
    juntos = m.envoltoria(b, 0)
    for modelo in m.modelos:
        for nome, (a, c) in m.envoltoria(b, 0, modelo=modelo).items():
            assert np.all(juntos[nome][0] <= a) and np.all(juntos[nome][1] >= c)
    corte = sum(e.vx[0] + m.fuste(b, 0).nos[0].kh * e.ux[0] for e in m.esforcos(b, "ELU1"))
    assert abs(corte) == pytest.approx(1.4 * 30.0, rel=1e-6)          # a horizontal do pilar desce toda pelas quatro estacas


def test_blocos_fora_e_sem_blocos():
    ed, projeto = edificio([])                                       # sem sondagem
    m = mc.calcular(projeto, ed, resolver({"PP": [(0.0, 100.0)], "Variável": [(0.0, 0.0)]}))
    assert not m.elementos and "sem sondagem" in m.fora[0][1] and m.fora[0][0] == ed.pavimentos[0].blocos[0].id
    ed.pavimentos[0].blocos.clear()
    with pytest.raises(ValueError, match="não tem blocos"):
        mc.calcular(projeto, ed)
