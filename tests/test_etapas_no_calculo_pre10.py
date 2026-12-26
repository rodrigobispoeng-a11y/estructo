"""PRE.10: as etapas de montagem no cálculo (ADR-0022, 4; D-3615). Oráculos à mão no edifício do teste da PRE.9.

Pilares de 40 × 40 cm a cada 8 m, vigas de 20 × 60 cm com 5 cm de capa, pisos a cada 4 m, 25 kN/m³. Peso do pilar: 0,16·25 = 4 kN/m; da
viga com a capa: 0,20·0,65·25 = 3,25 kN/m. O peso dos 4 cm da ponta, sobre o trecho rígido do pilar, não entra na viga: 7,92 m por vão.
"""
import pickle

import pytest

from estructo.aplicacoes import etapas_no_calculo as ec
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import elementos as el
from estructo.modelo import etapas_montagem as em
from tests.test_etapas_montagem_pre9 import predio

VIGA = 3.25 * 7.92                                      # kN por vão


def _etapa(m, s=None, nome="Etapa 1", **campos):
    return em.EtapaMontagem(nome, nome, montada=m, solidarizada=s or {}, **campos)


def _resolver(*etapas, regioes=("A", "B"), antes=lambda p, e: None):
    p, e = predio(regioes)
    antes(p, e)
    e.pre_moldado.etapas = list(etapas)
    return p, e, pm.portico_resolvido(p, e)


def _pilar(e, nome):
    return next(q for q in e.pilares if q.nome == nome)


def _base(r, e, combinacao, nome="P3"):
    return r.acoes[f"{combinacao} ({r.nome})"][_pilar(e, nome).id]


@pytest.mark.norma("NBR 9062", "5.1.2.3")
def test_so_o_peso_do_que_esta_montado_com_o_gama_da_etapa():
    """Região A até o piso 3 (12 m) e B até o 2 (8 m). P3: 8 m de pilar e meio vão em 2 pisos. P2: 12 m, meio vão da V1 em 3 e da V2 em 2."""
    _p, e, r = _resolver(_etapa({"A": 3, "B": 2}, {"A": 1, "B": 0}))
    x, = r.etapas
    p3, p2 = 4.0 * 8 + 2 * VIGA / 2, 4.0 * 12 + 5 * VIGA / 2
    assert _base(x, e, "CAR1").N == pytest.approx(p3, rel=2e-3)
    assert _base(x, e, "ELU1").N == pytest.approx(1.2 * p3, rel=2e-3)
    assert _base(x, e, "ELU1", "P2").N == pytest.approx(1.2 * p2, rel=2e-3)
    assert {c.nome.split()[0] for c in x.combinacoes if c.finalidade == cb.ELU} == {"ELU1", "ELU2"}
    assert x.gama_z == ()                                                                    # sem vento nem desaprumo


def test_viga_da_etapa_biapoiada():
    """Viga solta ou solidarizada, só com o peso próprio: MSd = 1,2·g·L²/8 com L entre 7,92 e 8 m."""
    _p, e, r = _resolver(_etapa({"A": 3, "B": 2}, {"A": 1, "B": 0}))
    tipo = e.pavimentos[1]
    for v in tipo.vigas:
        diagramas = ec.diagramas_da_viga(r, tipo.id, v.id)
        assert {d.etapa for d in diagramas} == {"Etapa 1"} and len({d.nome for d in diagramas}) == len(diagramas)
        assert 1.2 * 3.25 * 7.92 ** 2 / 8 <= max(max(d.m) for d in diagramas) <= 1.2 * 3.25 * 8.0 ** 2 / 8
        assert min(min(d.m) for d in diagramas) > -0.1
        assert any(d.sem_a_capa for d in diagramas) and all("Etapa 1" in d.nome for d in diagramas)


def test_carga_permanente_na_viga_solta_fica_so_na_peca():
    """10 kN/m de permanente, metade na etapa, com a viga ainda solta: MSd = 1,2·(3,25 + 5)·L²/8, na peça sem a capa."""
    def carga(_p, e):
        e.pavimentos[1].vigas[0].cargas.append(el.CargaAplicada(valor=10.0, natureza="Permanente"))
    _p, e, r = _resolver(_etapa({"A": 2, "B": 2}, permanente=0.5), antes=carga)
    tipo = e.pavimentos[1]
    diagramas = ec.diagramas_da_viga(r, tipo.id, tipo.vigas[0].id)
    assert all(d.sem_a_capa for d in diagramas)
    assert 1.2 * 8.25 * 7.92 ** 2 / 8 <= max(max(d.m) for d in diagramas) <= 1.2 * 8.25 * 8.0 ** 2 / 8


def test_esforcos_nos_lances_do_modelo():
    """O Tipo dividido pela etapa volta às repetições do modelo: P3 (até o piso 2) nos lances 1 e 2; P1 (até o 3), no 3 também."""
    p, e, r = _resolver(_etapa({"A": 3, "B": 2}, {"A": 1, "B": 0}))
    tipo = e.pavimentos[1]
    esforcos, _avisos, _pd = pm.esforcos_do_dimensionamento(p, e, r)
    lances = {(x.pilar, x.lance) for x in esforcos if "Etapa 1" in x.combinacao}
    assert {i for q, i in lances if q == _pilar(e, "P3").id} == {f"{tipo.id}#1", f"{tipo.id}#2"}
    assert {i for q, i in lances if q == _pilar(e, "P1").id} == {f"{tipo.id}#{k}" for k in (1, 2, 3)}
    topo = [x.cota for x in esforcos if x.lance == f"{tipo.id}#2" and x.estacao == "topo"]
    assert set(topo) == {8.0}
    acabada = [x for x in esforcos if "Etapa" not in x.combinacao]
    e.pre_moldado.etapas = []
    assert acabada == pm.esforcos_do_dimensionamento(p, e, pm.portico_resolvido(p, e))[0]              # a estrutura acabada não muda


def test_nivel_sem_viga_na_etapa_alonga_o_lance():
    """Pilares na região A até o piso 3 e vigas na B até o 1: de 4 a 12 m não há viga, e os lances 2 e 3 levam o comprimento de 8 m."""
    def regioes(_p, e):
        for v in (*e.pavimentos[1].vigas, *e.pavimentos[2].vigas):
            v.regiao = "B"
        for q in e.pilares:
            q.regiao = "A"
    _p, e, r = _resolver(_etapa({"A": 3, "B": 1}), antes=regioes)
    tipo, p1 = e.pavimentos[1], _pilar(e, "P1")
    for k in (2, 3):
        cotas = {x.estacao: x.cota for x in r.etapas[0].pilares if (x.pilar, x.lance) == (p1.id, f"{tipo.id}#{k}")}
        assert (cotas["base"], cotas["topo"]) == (4.0, 12.0)


@pytest.mark.norma("NBR 6123", "4.2")
def test_vento_na_fracao_e_estabilidade():
    """25 % do vento: um quarto da força na base. Sem vento nem desaprumo não há γz."""
    def vento(_p, e):
        e.vento.v0 = 35.0
    _p, e, r = _resolver(_etapa({"A": 3, "B": 3}, vento=1.0), _etapa({"A": 3, "B": 3}, nome="Etapa 2", vento=0.25),
                         _etapa({"A": 3, "B": 3}, nome="Etapa 3"), antes=vento)
    inteiro, quarto, sem = r.etapas

    def corte(x):
        return [abs(sum(y.Vy for y in x.acoes[c.nome].values())) for c in x.combinacoes if c.finalidade == cb.CARACTERISTICA and "VTN" not in c.nome]
    assert max(corte(quarto)) > 1.0
    assert max(corte(quarto)) == pytest.approx(max(corte(inteiro)) / 4, rel=1e-3)
    assert max(corte(sem)) < 1e-6
    assert quarto.gama_z and all(g > 1.0 for _n, g in quarto.gama_z) and sem.gama_z == ()
    assert any(a.startswith("Etapa 2: γz até") for a in r[3]) and not any(a.startswith("Etapa 3: γz") for a in r[3])


def test_desaprumo_so_quando_marcado():
    """θ = 1/300 sobre o peso montado: Hd = 1,2·P/300, com P = 3 pilares de 12 m e 6 vigas."""
    _p, e, r = _resolver(_etapa({"A": 3, "B": 3}, desaprumo=True))
    x, = r.etapas
    corte = max(abs(sum(y.Vx for y in x.acoes[c.nome].values())) for c in x.combinacoes if c.finalidade == cb.CARACTERISTICA)
    # a força do lance entra metade em cada piso; a do pé (metade do 1º lance) vai direto ao apoio e também está na reação
    peso = 3 * 4.0 * 12 + 6 * VIGA
    assert corte == pytest.approx(peso / 300, rel=0.02)
    assert x.gama_z


def test_fracoes_das_cargas():
    from estructo.analitico import cargas, portico
    from estructo.analitico import combinacoes as cm
    p, e = predio()
    snap = cargas.carregar_portico(p, e, portico.gerar(p, e))

    def soma(s, caso):
        return sum(c.q[2] for c in s.cargas if c.caso == caso)
    pp = next(c for c in snap.cargas if c.caso == "PP")
    from dataclasses import replace
    snap = replace(snap, cargas=(*snap.cargas, replace(pp, id="g", caso="Permanente", q=(0.0, 0.0, -10.0)),
                                 replace(pp, id="q", caso="Variável", q=(0.0, 0.0, -6.0))))
    x = ec.com_as_fracoes(snap, _etapa({}, permanente=0.4))
    assert soma(x, "PP") == soma(snap, "PP")
    assert soma(x, "Permanente") == pytest.approx(soma(snap, "Permanente") * 0.4) and soma(x, "Permanente") <= -4.0
    assert "Variável" not in {c.id for c in x.casos} and soma(x, "Variável") == 0
    assert ec.fracao_do_caso("Impacto X", cm.EXCEPCIONAL, _etapa({}, permanente=1.0, variavel=1.0)) == 0.0


def test_fundacao_dividida_leva_zero_do_pilar_que_falta():
    """Sapata do P2 e do P3, com o P3 ainda por montar: a combinação da etapa entra com zero nele. A do P3 sozinho não teria combinação."""
    def sapata(_p, e):
        s = el.Sapata("S1", pilares=[_pilar(e, "P2").id, _pilar(e, "P3").id], contorno=[(-5.0, -1.0), (5.0, -1.0), (5.0, 1.0), (-5.0, 1.0)], origem=(12.0, 0.0))
        e.pavimentos[0].sapatas.append(s)
    _p, e, r = _resolver(_etapa({"A": 1, "B": 0}), antes=sapata)
    x, = r.etapas
    acoes = x.acoes["ELU1 (Etapa 1)"]
    assert acoes[_pilar(e, "P3").id].N == 0.0 and acoes[_pilar(e, "P2").id].N > 10.0


def test_etapa_que_nao_fecha_avisa_e_nao_para():
    p, e = predio()
    e.pre_moldado.etapas = [_etapa({"A": 2}), _etapa({"A": 3}, nome="Etapa 2")]
    certo = ec.calcular

    def falha(projeto, edificio, etapa, snap):
        if etapa.nome == "Etapa 1":
            raise ValueError("mecanismo")
        return certo(projeto, edificio, etapa, snap)
    ec.calcular = falha
    try:
        r = pm.portico_resolvido(p, e)
    finally:
        ec.calcular = certo
    assert [x.nome for x in r.etapas] == ["Etapa 2"]
    from estructo.relatorio_global import _cargas_a_menos
    from types import SimpleNamespace
    achados = _cargas_a_menos(SimpleNamespace(avisos_portico=r[3], pilares=None, sapatas=None, blocos=None), [])
    assert any("Etapa 1" in t and "mecanismo" in t for _l, t in achados)


def test_moldado_no_local_e_consulta_nao_calculam_etapas():
    p, e = predio()
    e.pre_moldado.etapas = [_etapa({"A": 3})]
    assert pm.portico_resolvido(p, e, extras=False).etapas == ()
    e.tipo_estrutura = "Moldada no local"
    assert not ec.tem_etapas(e)


def test_portico_do_global_em_arquivo_leva_as_etapas(tmp_path):
    from estructo.analitico import grelha
    from estructo.aplicacoes import portico_em_etapas as pe
    p, e = predio()
    e.pre_moldado.etapas = [_etapa({"A": 3}, {"A": 1})]
    arquivo = str(tmp_path / "portico")
    with grelha.mesas_guardadas():
        pe.resolvido(p, e, "teste", True, None, arquivo)
    with open(arquivo, "rb") as f:
        lido = pickle.load(f)
    assert lido.etapas == pm.portico_resolvido(p, e).etapas


def test_memoria_da_viga_diz_a_etapa_que_governa():
    """Com 60 % da carga da estrutura acabada só na etapa (permanente 0,6 e γ 1,2), a acabada governa; com o vão solto e a carga inteira, a etapa."""
    from estructo.vigas import memoria_viga as mv
    from estructo.vigas import processamento as pv
    p, e = predio()
    e.pre_moldado.etapas = [_etapa({"A": 3}, {"A": 1})]
    r = pm.portico_resolvido(p, e)
    tipo = e.pavimentos[1]
    vp = pv.processar_pavimento(p, e, tipo.id, servico=False, portico=r).vigas[tipo.vigas[0].id]
    tabela, = mv._etapas(vp)
    assert tabela.linhas[0][2] == "estrutura acabada"                          # 1,4 contra 1,2 com o mesmo peso
    maior = max(vp.esforco.diagramas, key=lambda d: max(d.m))
    from dataclasses import replace
    vp.esforco = replace(vp.esforco, diagramas=tuple(d if d.etapa else replace(d, m=tuple(m * 0.5 for m in d.m)) for d in vp.esforco.diagramas))
    assert mv._etapas(vp)[0].linhas[0][2] == "Etapa 1" and maior.etapa == ""
    vp.esforco = replace(vp.esforco, diagramas=tuple(d for d in vp.esforco.diagramas if not d.etapa))
    assert mv._etapas(vp) == []
