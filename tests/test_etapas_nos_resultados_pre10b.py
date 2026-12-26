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
    padrao = puncao(*plataforma(modelo, [_tudo(permanente=2.0)], gama=1.2))       # o γf é o da etapa, uma vez só
    assert sum(max(z.f for z in x.esforcos if "Etapa 1" in z.combinacao) for x in padrao.values()) == pytest.approx(1.2 / 1.4 * soma, rel=2e-3)
    sem = puncao(*plataforma(modelo, [_tudo(permanente=0.5)]))
    assert all("Etapa" not in max(x.esforcos, key=lambda z: z.f).combinacao for x in sem.values())


# --- planta de cargas -------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("gama", (1.2, 1.4))
def test_planta_de_cargas_pela_envoltoria(gama):
    """Característicos do P1 na etapa com 200 % da permanente: um quarto de 25·(4·0,16·3 + 30·0,20) + 2·5·30, e na nova planta da NBR 6122 o
    extremo do Grupo A diz a etapa."""
    p, e = plataforma("VI", [_tudo(permanente=2.0)], gama=gama, radier=False)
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
    _s, _c, linhas, _av = pc.processar(p, e, r, pc.OpcoesPlantaCargas(modelo="nbr6122", valores="calculo"))
    p1 = next(x for x in linhas if x.elemento == "P1")
    assert p1.valores["6122/ELU/A/FZ MAX"][2] * KN_POR_TF == pytest.approx(1.4 * esperado, rel=0.02)      # o γf da planta, não o da etapa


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


# --- interação solo-estrutura: tubulões e blocos ------------------------------------------------------------------------------------------
def _sobre_o_solo(fundacao, etapas=(), q=300.0):
    """Dois pilares com uma viga de `q` kN/m entre eles, sobre um tubulão ou um bloco de quatro estacas."""
    from tests.test_modelo_conjunto_se7 import QUATRO
    from tests.test_portico_molas_dos_blocos_p12e6 import _edificio as com_bloco
    from tests.test_tubulao_interacao_se6b2 import edificio as com_tubulao
    if fundacao not in _BASE:
        ed, _x, projeto = com_tubulao(modelo=0, dois=True) if fundacao == "tubulão" else com_bloco(QUATRO, modelo=0, dois=True)
        ed.pavimentos[1].vigas = [el.Viga("V1", b=0.15, h=0.50, pontos=[(p.x, p.y) for p in ed.pilares], moldada_no_local=True)]
        _BASE[fundacao] = projeto
    projeto = copy.deepcopy(_BASE[fundacao])
    ed, = projeto.edificios
    viga, = ed.pavimentos[1].vigas
    viga.cargas.append(el.CargaAplicada(valor=q, natureza="Permanente"))
    ed.tipo_estrutura = pre.PRE_MOLDADA
    ed.pre_moldado.regioes = [em.RegiaoMontagem("A", "A")]
    for x in (*ed.pilares, viga):
        x.regiao = "A"
    ed.pre_moldado.etapas = list(etapas)
    projeto.criterios.append(Criterio(ec.CRITERIO_GAMA, 1.4, "edifício", ed.id))
    return projeto, ed


@pytest.mark.parametrize("fundacao", ("tubulão", "bloco"))
def test_fundacao_profunda_pela_etapa_que_governa(fundacao):
    """A etapa com 200 % da permanente: carga, tensão, recalque e armadura do fuste são os do edifício com o dobro da carga."""
    from estructo.fundacoes.interacao import modelo_conjunto as mc
    m = mc.calcular(*_sobre_o_solo(fundacao, [_tudo(permanente=2.0)]))
    dobro = mc.calcular(*_sobre_o_solo(fundacao, q=600.0))
    sem = mc.calcular(*_sobre_o_solo(fundacao))
    assert [n for n, _m in m.etapas] == ["Etapa 1"] and not any("Etapa" in c.nome for c in m.combinacoes)
    a, b, c = ((x.tubuloes or x.elementos)[0] for x in (m, dobro, sem))
    assert a.pior.combinacao.endswith("(Etapa 1)")
    if fundacao == "tubulão":
        assert (a.nk_max, a.recalque) == pytest.approx((b.nk_max, b.recalque), rel=1e-6)
        assert a.pior.aproveitamento == pytest.approx(b.pior.aproveitamento, rel=1e-6) and a.nk_min == pytest.approx(c.nk_min, rel=1e-6)
        assert a.topo.atende == b.topo.atende and max(x.sigma for x in a.topo.contatos) == pytest.approx(max(x.sigma for x in b.topo.contatos), rel=1e-6)
        assert m.no_fundo(a.id, a.pior.combinacao, a.pior.modelo)[0] == pytest.approx(a.pior.n)
    else:
        assert (a.pior.nk_max, a.recalque) == pytest.approx((b.pior.nk_max, b.recalque), rel=1e-6)
    assert m.armadura(a.id, 0).adotada == dobro.armadura(b.id, 0).adotada
    n, dn = (max(x.extremos(e.id, 0), key=lambda z: (z.esforco == "n", z.valor)) for x, e in ((m, a), (dobro, b)))
    assert n.valor == pytest.approx(dn.valor, rel=1e-6) and "Etapa 1" in n.combinacao
    assert mc.calcular(*_sobre_o_solo(fundacao, [_tudo(permanente=2.0)]), etapas=False).etapas == ()


# --- flecha da viga -----------------------------------------------------------------------------------------------------------------------
def _flecha(*etapas, **outros):
    from estructo.vigas import peca_flecha as pf
    from tests import test_viga_flecha_pre11c as t
    return t, pf, t._armada(5.0, 1.0, 2.0, etapas=tuple((n, sem, t._diagrama(q)) for n, sem, q in etapas), **outros).flecha


@pytest.mark.norma("NBR 9062", "5.4.2.4")
def test_flecha_na_etapa_antes_e_depois_da_capa():
    """Sem a capa, 6 kN/m (48 kN·m, abaixo de Mr = 51,9) na peça sozinha: 5·6·L⁴/(384·E·I). Solidarizada, os 5 da montagem na peça e o 1 que falta na
    seção com a capa. As duas contra L/350."""
    t, pf, r = _flecha(("Etapa 1", True, 6.0), ("Etapa 1", True, 5.5), ("Etapa 2", False, 6.0))
    ip, ic = 0.3 * 0.5 ** 3 / 12, pf.bruta(pf.faixas(t.SECAO, 0.5, t.CAPA.faixas, 0.5))[0]
    um, dois = (f for f in r.fases if "Etapa" in f.nome)
    assert "Etapa 1" in um.nome and um.flecha == pytest.approx(t._w(6.0, t._ecs(28) * ip))
    assert "Etapa 2" in dois.nome and dois.flecha == pytest.approx(t._w(5.0, t._ecs(28) * ip) + t._w(1.0, t._ecs(40) * ic))
    assert um.den == dois.den == 350 and r.fases[-1].nome == pf.FINAL and r.fases[0].nome == pf.SOZINHA


def test_flecha_da_etapa_no_modelo():
    """20 kN/m de permanente com a viga ainda sem a capa: a etapa entra na flecha com a carga sem o γf, 23,25 kN/m no máximo, e passa a memória."""
    from estructo.aplicacoes import viga_pre_moldada_armadura as va
    from estructo.vigas import memoria_viga as mv
    from estructo.vigas import processamento as pv

    def cargas(_p, e):
        for v in e.pavimentos[1].vigas:
            v.cargas.append(el.CargaAplicada(valor=20.0, natureza="Permanente"))
    p, e, r = _resolver(_etapa({"A": 2}, permanente=1.0), regioes=("A",), antes=cargas)
    proc = pv.processar_pavimento(p, e, e.pavimentos[1].id, portico=r)
    pecas, _av, _f = va.armar_vigas(p, e, {i: (proc, x) for i, x in proc.vigas.items()})
    dados = pecas[0].armada.dados
    (_nome, sem_a_capa, (_x, ms, _v)), = [max(dados.flecha.etapas, key=lambda t: max(t[2][1]))]
    k = dados.flecha.fator
    assert sem_a_capa and 23.0 * dados.vao ** 2 / 8 * 0.98 <= max(ms) / k <= 23.25 * dados.vao ** 2 / 8 * 1.01
    fase, = (f for f in pecas[0].armada.flecha.fases if "Etapa 1" in f.nome)
    assert fase.flecha > 0.0 and any("Etapa 1" in getattr(b, "nome", "") for b in mv._flecha_da_peca("V1-1", pecas[0].armada.flecha).blocos)


def test_flecha_final_com_a_peca_ja_fissurada_na_etapa():
    """Uma etapa que passa do momento de fissuração deixa a peça menos rígida para sempre: a flecha final cresce."""
    _t, _pf, leve = _flecha(("Etapa 1", True, 6.0))
    for sem_a_capa in (True, False):
        _t, _pf, pesada = _flecha(("Etapa 1", sem_a_capa, 20.0))
        assert pesada.fases[-1].flecha > 1.05 * leve.fases[-1].flecha


def test_fissura_antes_da_capa_vale_na_secao_com_a_capa():
    """160 kN·m na peça sozinha tracionam a borda como 160·Wc/Ws na seção com a capa. A etapa já solidarizada que chega a esse mesmo momento, com os
    40 kN·m da montagem (5 kN/m) levados do mesmo jeito, tem de dar a mesma rigidez final."""
    t, pf, antes = _flecha(("Etapa 1", True, 20.0))
    yg = (0.3 * 0.5 * 0.35 + 0.5 * 0.3 * 0.1 * 0.05) / 0.165        # capa de 30 × 10 com n = 0,5 sobre a peça de 30 × 50, do topo da capa
    inercia = 0.3 * 0.5 ** 3 / 12 + 0.15 * (0.35 - yg) ** 2 + 0.15 * 0.1 ** 3 / 12 + 0.015 * (yg - 0.05) ** 2
    razao = inercia / (0.6 - yg) / (0.3 * 0.5 ** 2 / 6)              # Wc/Ws na fibra de baixo
    _t, _pf, depois = _flecha(("Etapa 1", False, 5.0 + (20.0 - 5.0) * razao))
    _t, _pf, leve = _flecha(("Etapa 1", True, 6.0))
    assert antes.ei_final == pytest.approx(depois.ei_final, rel=1e-6) and antes.ei_final < 0.8 * leve.ei_final
    assert antes.permanentes == pytest.approx(depois.permanentes, rel=1e-6)


# --- o que a revisão achou ----------------------------------------------------------------------------------------------------------------
def test_modelo_sem_as_etapas_nao_serve_a_janela_da_interacao():
    """O da bacia fica guardado com a mesma chave: só vale para a janela no edifício sem etapas."""
    from estructo.fundacoes.interacao import modelo_conjunto as mc
    com = _sobre_o_solo("tubulão", [_tudo(permanente=2.0)])
    try:
        for (projeto, ed), etapas, vale in ((com, False, False), (com, True, True), (_sobre_o_solo("tubulão"), False, True)):
            modelo = mc.calcular(projeto, ed, etapas=etapas)
            mc.guardar(mc.chave(projeto, ed), modelo)
            assert (mc.guardado_da_interacao(projeto, ed) is modelo) == vale
    finally:
        mc._ULTIMO.clear()


def test_etapa_que_nao_fecha_nao_derruba_a_interacao(monkeypatch):
    from estructo.analitico.solver.nucleo import Mecanismo
    from estructo.execucao_global import Cancelado
    from estructo.fundacoes.interacao import modelo_conjunto as mc
    projeto, ed = _sobre_o_solo("tubulão", [_tudo(permanente=2.0)])

    def levanta(erro):
        def portico(_x):
            raise erro
        monkeypatch.setattr(ec, "portico_da_etapa", portico)
    levanta(Mecanismo("a viga gira"))
    m = mc.calcular(projeto, ed)
    assert m.tubuloes and not m.etapas and any("Etapa 1" in a and "a viga gira" in a for a in m.avisos)
    levanta(Cancelado())
    with pytest.raises(Cancelado):
        mc.calcular(projeto, ed)


def _sapata(etapas=(), q=60.0, pela_altura=False, **outros):
    """Sapata flexível de 4,80 × 1,60 m com viga de rigidez, dois pilares e uma viga de `q` kN/m entre eles."""
    from estructo.analitico import molas_sapatas as ms
    from tests import test_sapata_portico_se3f as t
    from tests.test_detalhe_vigas_rigidez_se3f2b import FLEXIVEL, VIGAS
    ed, projeto = t.modelo(lx=4.8, ly=1.6, pilares=(-1.5, 1.5), criterios=[("portico_sapatas_no_solo", ms.PELA_ALTURA), FLEXIVEL[1]] if pela_altura else FLEXIVEL,
                          **({"altura": 0.30, "vigas_rigidez": list(VIGAS)} | outros | ({"vigas_rigidez": []} if pela_altura else {})))
    viga, = ed.pavimentos[1].vigas
    viga.moldada_no_local = True
    viga.cargas.append(el.CargaAplicada(valor=q, natureza="Permanente"))
    ed.tipo_estrutura = pre.PRE_MOLDADA
    ed.pre_moldado.regioes = [em.RegiaoMontagem("A", "A")]
    for x in (*ed.pilares, viga):
        x.regiao = "A"
    ed.pre_moldado.etapas = list(etapas)
    projeto.criterios.append(Criterio(ec.CRITERIO_GAMA, 1.4, "edifício", ed.id))
    return projeto, ed


def test_sapata_com_viga_de_rigidez_pela_etapa_que_governa():
    """Tensão, mapa de tensões e armadura da viga de rigidez: os do edifício com o dobro da carga, com o nome da etapa."""
    from estructo.fundacoes.interacao import modelo_conjunto as mc
    from estructo.fundacoes.interacao import sapatas_do_conjunto as sac
    m, dobro = mc.calcular(*_sapata([_tudo(permanente=2.0)]), sapatas=True), mc.calcular(*_sapata(q=120.0), sapatas=True)
    (a,), (b,) = m.sapatas_no_solo, dobro.sapatas_no_solo
    assert a.pior.tensao == pytest.approx(b.pior.tensao, rel=1e-6) and a.pior.combinacao.endswith("(Etapa 1)")
    maximas = [sac.envoltoria_dos_nos(x, e.id)[1].max() for x, e in ((m, a), (dobro, b))]
    assert maximas[0] == pytest.approx(maximas[1], rel=1e-6)
    assert a.vigas and len(a.vigas) == len(b.vigas)
    for v, w in zip(a.vigas, b.vigas):
        assert (v.v, v.asw) == pytest.approx((w.v, w.asw), rel=1e-6) and v.combinacao_v.endswith("(Etapa 1)")
        for campo in ("inferior", "superior"):
            x, y = getattr(v, campo), getattr(w, campo)
            assert (x.valor, x.armadura) == pytest.approx((y.valor, y.armadura), rel=1e-6) and (not y.combinacao or x.combinacao.endswith("(Etapa 1)"))


@pytest.mark.parametrize("troca", ({"altura": 1.5, "altura_borda": 1.5}, {"altura": 0.30}))
def test_mapa_da_sapata_com_um_pilar_ainda_nao_montado(troca):
    """Só o P1 de pé na etapa: a malha dela pode ser outra. O mapa sai na malha final e o maior valor é o da tabela."""
    from estructo.fundacoes.interacao import modelo_conjunto as mc
    from estructo.fundacoes.interacao import sapatas_do_conjunto as sac
    projeto, ed = _sapata([_etapa({"A": 1, "B": -1}, {"A": 0, "B": -1})], pela_altura=troca["altura"] > 1.0, **troca)
    ed.pre_moldado.regioes.append(em.RegiaoMontagem("B", "B"))
    ed.pilares[1].regiao = ed.pavimentos[1].vigas[0].regiao = "B"
    for lance in ed.pilares[1].lances:
        lance.b = lance.h = 0.15
    m = mc.calcular(projeto, ed, sapatas=True)
    (e,), (_nome, da_etapa), = m.sapatas_no_solo, *m.etapas
    final, outra = m.malha_da_sapata(e.id), da_etapa.malha_da_sapata(e.id)
    assert final.divisoes != outra.divisoes
    minimas, maximas = sac.envoltoria_dos_nos(m, e.id)
    assert len(minimas) == len(maximas) == len(final.locais)
    assert (maximas.max(), minimas.min()) == pytest.approx((max(c.maxima for c in e.casos), min(c.minima for c in e.casos)))
    c = next(c for c in e.casos if c.combinacao.endswith("(Etapa 1)"))
    menor, maior = sac.envoltoria_dos_nos(m, e.id, c.combinacao, c.modelo)
    assert (menor.min(), maior.max()) == pytest.approx((c.minima, c.maxima))                       # nada some na passagem de uma malha para a outra
    assert menor @ final.areas <= c.n * 1.01 and maior @ final.areas >= c.n * 0.99                # e a resultante fica entre as duas


def test_etapa_nova_nao_repete_nome_com_outra_caixa():
    _projeto, ed = _sobre_o_solo("tubulão", [_tudo()])
    ed.pre_moldado.etapas[0].nome = "etapa 2"
    ed.pre_moldado.etapas.append(em.nova_etapa(ed, ed.pre_moldado.etapas))
    assert not any("nome repetido" in m for _c, m in em.validar(ed))


def test_etapas_com_nome_repetido_sao_recusadas():
    _projeto, ed = _sobre_o_solo("tubulão", [_tudo(permanente=2.0), _tudo(permanente=1.0)])
    ed.pre_moldado.etapas[1].nome = ed.pre_moldado.etapas[0].nome = "Etapa 1"
    assert any("nome repetido" in m for _c, m in em.validar(ed))
    ed.pre_moldado.etapas[1].nome = "Etapa 2"
    assert not any("nome repetido" in m for _c, m in em.validar(ed))
