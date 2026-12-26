"""PRE.10b: radier, brocas, punção e planta de cargas pela envoltória da estrutura acabada com as etapas de montagem (D-3616).

Oráculos: a etapa com tudo montado, γf 1,40 e o dobro da permanente é o mesmo edifício com o dobro da carga, dimensionado sozinho; e a soma
das cargas à mão, com 25 kN/m³ no concreto.
"""
import copy

import pytest

from estructo.aplicacoes import etapas_no_calculo as ec
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.fundacoes import planta_cargas as pc
from estructo.fundacoes import radier as ra
from estructo.fundacoes.blocos import cargas as cb
from estructo.fundacoes.estacas import broca_carga as bc
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from estructo.modelo import etapas_montagem as em
from estructo.modelo import pre_moldado as pre
from estructo.puncao import do_modelo as dm
from estructo.unidades import KN_POR_TF
from tests.test_etapas_no_calculo_pre10 import VIGA, _etapa, _pilar, _resolver
from tests.test_radier_se4 import _edificio

CONTORNO = [(-3.0, -2.5), (3.0, -2.5), (3.0, 2.5), (-3.0, 2.5)]
Q = 5.0                                                              # kN/m², permanente na laje da cobertura


_BASE: dict = {}


def _base(modelo):
    """Um modelo só, copiado: no Modelo IV a barra que recebe o pilar no nó simétrico depende dos ids sorteados."""
    if modelo not in _BASE:
        _BASE[modelo] = _edificio(modelo, CONTORNO, [(-2.0, -1.5), (2.0, -1.5), (-2.0, 1.5), (2.0, 1.5)], [], 0.40, 20000.0)
        _BASE[modelo][1].pavimentos[1].lajes.append(el.Laje("L1", contorno=list(CONTORNO), espessura=0.20))
    p, = copy.deepcopy(_BASE[modelo][:1])
    return p, p.edificios[0]


def plataforma(modelo, etapas=(), q=Q, gama=1.4, estacas=(), radier=True):
    """Radier de 6 × 5 × 0,40 m, quatro pilares de 40 × 40 com 3 m e uma laje lisa de 6 × 5 × 0,20 m."""
    p, e = _base(modelo)
    laje, = e.pavimentos[1].lajes
    laje.cargas.append(el.CargaAplicada(valor=q, natureza="Permanente"))
    if radier:
        base = e.pavimentos[0].lajes[0]
        base.base_elastica_tensao_admissivel, base.estacas = 100.0, list(estacas)
    else:
        e.pavimentos[0].lajes.clear()
        for x in e.pilares:
            x.nasce_em = "Fundação"
    e.tipo_estrutura = pre.PRE_MOLDADA
    e.pre_moldado.regioes = [em.RegiaoMontagem("A", "A")]
    for x in (*e.pilares, laje):
        x.regiao = "A"
    e.pre_moldado.etapas = list(etapas)
    p.criterios.append(Criterio(ec.CRITERIO_GAMA, gama, "edifício", e.id))
    return p, e


def _tudo(**campos):
    return _etapa({"A": 1}, {"A": 1}, **campos)


# --- brocas ----------------------------------------------------------------------------------------------------------------------------
def test_broca_pela_maior_carga_das_etapas():
    """P3 como broca, com 10 kN/m de permanente em V2 do Tipo (4 pisos). A etapa com 200 % dela, sem a cobertura (16 m de pilar), passa da
    estrutura acabada: N = 4·16 + 4·(VIGA + 2·10·7,92)/2."""
    def broca(_p, e):
        _pilar(e, "P3").estaca_broca = True
        e.pavimentos[1].vigas[1].cargas.append(el.CargaAplicada(valor=10.0, natureza="Permanente"))
    p, e, r = _resolver(_etapa({"A": 4, "B": 4}, {"A": 4, "B": 4}, permanente=2.0), antes=broca)
    esperado = 4.0 * 16 + 4 * (VIGA + 2 * 10.0 * 7.92) / 2
    (n, combinacao), = bc.acoes_do_portico(p, e, r).values()
    assert n == pytest.approx(esperado, rel=5e-3) and combinacao.endswith("(Etapa 1)")
    assert next(iter(bc.processar(p, e).brocas.values())).nk == pytest.approx(n)                      # sem o global
    e.pre_moldado.etapas[0].permanente = 0.5
    (menor, combinacao), = bc.acoes_do_portico(p, e, pm.portico_resolvido(p, e)).values()
    assert menor < n and "Etapa" not in combinacao


# --- radier ----------------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("modelo", ("IV", "VI"))
def test_radier_da_etapa_em_equilibrio(modelo):
    """Metade da permanente: o solo devolve 25·(6·5·0,40 + 4·0,16·3 + 6·5·0,20) + 0,5·5·30 = 573 kN na combinação característica."""
    p, e = plataforma(modelo, [_tudo(permanente=0.5)])
    r, = ra.do_edificio(p, e)
    peso = 25.0 * (6 * 5 * 0.40 + 4 * 0.16 * 3.0 + 6 * 5 * 0.20)
    assert r.solo.media["CAR1 (Etapa 1)"] * r.solo.area == pytest.approx(peso + 0.5 * Q * 30.0, rel=0.02)
    assert r.solo.media["CAR1"] * r.solo.area == pytest.approx(peso + Q * 30.0, rel=0.02)
    assert all(set(n.tensao) == set(n.recalque) == set(r.solo.media) for n in r.solo.nos)


@pytest.mark.parametrize("modelo", ("IV", "VI"))
def test_radier_pela_etapa_que_governa(modelo):
    """A etapa com 200 % da permanente dá o radier do edifício com o dobro da carga: solo, trechos, armadura, cortante e punção."""
    p, e = plataforma(modelo, [_tudo(permanente=2.0)])
    dobro = ra.do_edificio(*plataforma(modelo, q=2 * Q))[0]
    r, = ra.do_edificio(p, e)
    assert r.solo.maxima == pytest.approx(dobro.solo.maxima, rel=2e-3) and r.solo.comb_maxima.endswith("(Etapa 1)")
    assert r.solo.taxa == pytest.approx(dobro.solo.taxa, rel=2e-3) and r.solo.comb_taxa.endswith("(Etapa 1)")
    assert r.solo.recalque_max == pytest.approx(dobro.solo.recalque_max, rel=2e-3)
    for a, b in zip(r.trechos, dobro.trechos, strict=True):
        assert (a.direcao, a.t, a.s0, a.s1) == (b.direcao, b.t, b.s0, b.s1)
        assert all(a.m[f] >= b.m[f] - 1e-6 and a.m_freq[f] >= b.m_freq[f] - 1e-2 for f in ra.FACES)
    maior = max(max(z.m.values()) for z in r.trechos)
    assert maior == pytest.approx(max(max(z.m.values()) for z in dobro.trechos), rel=2e-3)
    assert (r.cortante is None) == (dobro.cortante is None)
    if r.cortante is not None:
        assert r.cortante.v == pytest.approx(dobro.cortante.v, rel=1e-3)
    maximas = [max(x.esforcos, key=lambda z: z.f) for q in (r, dobro) for x in q.puncao]
    assert [x.f for x in maximas[:4]] == pytest.approx([x.f for x in maximas[4:]], rel=2e-3)
    assert all(x.combinacao.endswith("(Etapa 1)") for x in maximas[:4])
    sem = ra.do_edificio(*plataforma(modelo))[0]
    assert r.solo.maxima > 1.05 * sem.solo.maxima


@pytest.mark.parametrize("modelo", ("IV", "VI"))
def test_etapa_mais_leve_nao_muda_o_radier(modelo):
    r, = ra.do_edificio(*plataforma(modelo, [_tudo(permanente=0.5)]))
    sem, = ra.do_edificio(*plataforma(modelo))
    assert r.solo.maxima == pytest.approx(sem.solo.maxima, rel=2e-3) and "Etapa" not in r.solo.comb_maxima
    # perto do momento nulo, a carga menor pode dar o lado tracionado oposto um pouco maior
    assert max(abs(a.m[f] - b.m[f]) for a, b in zip(r.trechos, sem.trechos, strict=True) for f in ra.FACES) < 0.05
    assert r.peso_aco == pytest.approx(sem.peso_aco, rel=2e-3)


@pytest.mark.parametrize("modelo", ("IV", "VI"))
def test_estacas_do_radier_pela_etapa(modelo):
    """Mola digitada: a carga da estaca é a do edifício com o dobro da permanente, e a parcela das estacas sai em todas as combinações."""
    estacas = [el.EstacaRadier(nome="E1", x=0.0, y=0.0, diametro=0.30, mola_vertical=50000.0, carga_admissivel=300.0)]
    r, = ra.do_edificio(*plataforma(modelo, [_tudo(permanente=2.0)], estacas=copy.deepcopy(estacas)))
    dobro, = ra.do_edificio(*plataforma(modelo, q=2 * Q, estacas=copy.deepcopy(estacas)))
    a, b = r.estacas[0], dobro.estacas[0]
    assert a.carga_maxima == pytest.approx(b.carga_maxima, rel=2e-3) and a.taxa == pytest.approx(b.taxa, rel=2e-3)
    assert a.comb_taxa.endswith("(Etapa 1)") and max(n for _c, n, _x, _y in a.elu) == pytest.approx(max(n for _c, n, _x, _y in b.elu), rel=2e-3)
    assert set(r.parcela_estacas) == set(r.solo.media) and any("Etapa 1" in c for c in r.parcela_estacas)


# --- punção ----------------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("modelo", ("IV", "VI"))
def test_puncao_da_laje_pela_etapa_que_governa(modelo):
    """200 % da permanente na etapa: Σ F dos quatro pilares = 1,4·(25·0,20 + 2·5)·30, e a punção é a do edifício com o dobro da carga."""
    def puncao(p, e):
        r, _av = dm.processar_pavimento(p, e, e.pavimentos[1].id)
        return {x.nome: x for x in r}
    p, e = plataforma(modelo, [_tudo(permanente=2.0)])
    r, dobro = puncao(p, e), puncao(*plataforma(modelo, q=2 * Q))
    assert set(r) == set(dobro) == {"P1", "P2", "P3", "P4"}
    soma = 0.0
    for nome, x in r.items():
        f = max((z for z in x.esforcos), key=lambda z: z.f)
        assert "Etapa 1" in f.combinacao and f.f == pytest.approx(max(z.f for z in dobro[nome].esforcos), rel=2e-3)
        soma += f.f
    assert soma == pytest.approx(1.4 * 15.0 * 30.0, rel=0.02)
    sem = puncao(*plataforma(modelo, [_tudo(permanente=0.5)]))
    assert all("Etapa" not in max(x.esforcos, key=lambda z: z.f).combinacao for x in sem.values())


# --- planta de cargas -------------------------------------------------------------------------------------------------------------------
def test_planta_de_cargas_pela_envoltoria():
    """Característicos do P1 na etapa com 200 % da permanente: um quarto de 25·(4·0,16·3 + 30·0,20) + 2·5·30, e na nova planta da NBR 6122 o
    extremo do Grupo A diz a etapa."""
    p, e = plataforma("VI", [_tudo(permanente=2.0)], radier=False)
    r = pm.portico_resolvido(p, e)
    esperado = (25.0 * (4 * 0.16 * 3.0 + 30 * 0.20) + 2 * Q * 30.0) / 4
    opcoes = pc.OpcoesPlantaCargas()
    _casos, _esc, linhas, _av = pc.processar(p, e, r, opcoes)
    p1 = next(x for x in linhas if x.elemento == "P1")
    assert p1.valores["ELU2-FZ MAX"][2] * KN_POR_TF == pytest.approx(esperado, rel=0.02)
    _s, _c, linhas, _av = pc.processar(p, e, r, pc.OpcoesPlantaCargas(modelo="nbr6122", valores="caracteristico"))
    p1 = next(x for x in linhas if x.elemento == "P1")
    assert p1.valores["6122/ELU/A/FZ MAX"][2] * KN_POR_TF == pytest.approx(esperado, rel=0.02)
    assert p1.combinacoes["6122/ELU/A/FZ MAX"].titulo.endswith("(Etapa 1)")
    assert "Etapa" not in p1.combinacoes["6122/ELU/A/FZ MIN"].titulo


def test_planta_de_cargas_minimo_da_etapa():
    """Antes da laje (só os pilares de pé), o Fz mínimo é o peso do pilar: 25·0,16·3 = 12 kN."""
    p, e = plataforma("VI", [_tudo()], radier=False)
    e.pre_moldado.regioes.append(em.RegiaoMontagem("B", "B"))
    e.pavimentos[1].lajes[0].regiao = "B"
    r = pm.portico_resolvido(p, e)
    _s, _c, linhas, _av = pc.processar(p, e, r, pc.OpcoesPlantaCargas(modelo="nbr6122", valores="caracteristico"))
    assert all(x.valores["6122/ELU/A/FZ MIN"][2] * KN_POR_TF == pytest.approx(12.0, rel=1e-3) for x in linhas)


def test_sem_etapas_nada_e_lido():
    p, e = plataforma("VI")
    r = pm.portico_resolvido(p, e)
    assert r.etapas == () and ec.nas_fundacoes(r, ((cb.CARACTERISTICA,),)) == ([], {})
