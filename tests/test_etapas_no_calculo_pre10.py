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


def _vigas_na_regiao_b(_p, e):
    """Pilares de 80 × 80 na região A e vigas na B: com A até o piso 3 e B até o 1, não há viga entre 4 e 12 m."""
    for v in (*e.pavimentos[1].vigas, *e.pavimentos[2].vigas):
        v.regiao = "B"
    for q in e.pilares:
        q.regiao = "A"
        for lance in q.lances:
            lance.b = lance.h = 0.80


@pytest.mark.norma("NBR 6118", "15.8.2")
def test_nivel_sem_viga_na_etapa_alonga_o_lance():
    """Os lances 2 e 3, de 4 m, seguem com as cotas deles, e só as combinações da etapa levam 8 m, no comprimento e no ℓe."""
    from estructo.pilares.dimensionamento import dimensionar_lance_do_modelo, entrada_do_lance
    from estructo.pilares.secoes_lance import analisar_lance_pilar_padrao
    p, e, r = _resolver(_etapa({"A": 3, "B": 1}), antes=_vigas_na_regiao_b)
    tipo, p1 = e.pavimentos[1], _pilar(e, "P1")
    esforcos, _a, _pd = pm.esforcos_do_dimensionamento(p, e, r)
    for k, (base, topo) in {2: (4.0, 8.0), 3: (8.0, 12.0)}.items():
        es = [x for x in esforcos if (x.pilar, x.lance) == (p1.id, f"{tipo.id}#{k}")]
        da_etapa = [x for x in es if "Etapa 1" in x.combinacao]
        assert da_etapa and {(x.estacao, x.cota) for x in es} == {("base", base), ("topo", topo)}
        assert {x.do_lance[0] for x in da_etapa} == {8.0} and {x.do_lance for x in es if x not in da_etapa} == {None}
        ent = entrada_do_lance(e, p1, f"{tipo.id}#{k}", es)
        assert ent.lance.comprimento == 4.0
        de8 = ent.lance.da_combinacao(da_etapa[0].do_lance)
        assert ent.lance.le_y == pytest.approx(4.0) and 8.0 <= de8.le_y <= 8.4        # My, no plano das vigas (8,30: entre os eixos delas)
        assert dimensionar_lance_do_modelo(e, p1, f"{tipo.id}#{k}", es).escolha.arranjo.area > 0.0
    # as seções da etapa são as de um lance de 8 m analisado sozinho; as da estrutura acabada, as de 4 m
    from estructo.pilares.obliqua import METODO_KAPPA_ITERATIVO as metodo
    juntas, _v = analisar_lance_pilar_padrao(ent.lance, ent.esforcos, 0.0, metodo=metodo, verificar=False)
    from dataclasses import replace
    sozinhas, _v = analisar_lance_pilar_padrao(de8, [replace(x, do_lance=None) for x in ent.esforcos if x.do_lance], 0.0,
                                               metodo=metodo, verificar=False)
    assert [s for s in juntas if "Etapa 1" in s.combinacao] == list(sozinhas)


@pytest.mark.norma("NBR 6118", "15.9.2")
def test_pilar_parede_no_lance_da_etapa():
    """Pilar-parede de 42 × 220 com as faixas dispensadas em 4 m (ℓe/t·√12 < 35) e não em 8 m: só as combinações da etapa levam faixas, e a
    calculadora aberta por uma delas mostra os 8 m."""
    from types import SimpleNamespace

    from estructo.pilares.dimensionamento import dimensionar_lance_do_modelo, efeitos_localizados
    from estructo.verificacao_do_elemento import dados_do_lance

    def paredes(p, e):
        _vigas_na_regiao_b(p, e)
        for q in e.pilares:
            for lance in q.lances:
                lance.b, lance.h = 0.42, 2.20
    p, e, r = _resolver(_etapa({"A": 3, "B": 1}), antes=paredes)
    tipo, p1 = e.pavimentos[1], _pilar(e, "P1")
    assert efeitos_localizados(p1, p1.lance(tipo.id), 4.0).dispensa and not efeitos_localizados(p1, p1.lance(tipo.id), 8.0).dispensa
    lance = f"{tipo.id}#2"
    es = [x for x in pm.esforcos_do_dimensionamento(p, e, r)[0] if (x.pilar, x.lance) == (p1.id, lance)]
    res = dimensionar_lance_do_modelo(e, p1, lance, es)
    assert res.faixas and {d.combinacao for d in res.faixas} == {x.combinacao for x in es if x.do_lance}
    assert not res.localizados.dispensa
    assert res.esbeltez[1] == pytest.approx(next(x.do_lance[2] for x in es if x.do_lance) * 12 ** 0.5 / 0.42)     # o maior λ, o da etapa
    da_etapa = [x for x in es if x.do_lance]
    dados, combinacao = dados_do_lance(e, p1, SimpleNamespace(lance_id=lance, esforcos=da_etapa, erro=None, resultado=res))
    assert "Etapa 1" in combinacao and dados.comprimento == 8.0


def test_nivel_sem_viga_na_etapa_nao_derruba_a_armadura_da_peca():
    """A peça sai com a armadura calculada, e não com a de partida."""
    from estructo.aplicacoes import peca_pre_moldada_armadura as pa
    from estructo.modelo import pecas_pre_moldadas as pc
    p, e, r = _resolver(_etapa({"A": 3, "B": 1}), antes=_vigas_na_regiao_b)
    p1 = _pilar(e, "P1")
    peca, = (x for x in pc.pecas(e, p.criterios) if x.elemento_id == p1.id)
    esforcos, _a, _pd = pm.esforcos_do_dimensionamento(p, e, r)
    assert pa.armar_dimensionado(e, p1, peca, esforcos, p.criterios)


@pytest.mark.parametrize("ligacao", (el.SOLTA, el.NA_MONTAGEM, "Conforme a capa"))
def test_peca_ainda_sem_a_capa_resiste_a_carga_da_etapa(ligacao):
    """20 kN/m de permanente na viga montada e não solidarizada: a peça sozinha leva 1,2·(g + 20)·L²/8, seja qual for a ligação, com g entre
    a peça de 0,20 × 0,60 (3 kN/m) e a peça com a capa (3,25 kN/m) e L entre os eixos dos apoios."""
    from estructo.aplicacoes import viga_pre_moldada_armadura as va
    from estructo.vigas import processamento as pv

    def cargas(_p, e):
        for v in e.pavimentos[1].vigas:
            v.capa_ligacao = ligacao
            v.cargas.append(el.CargaAplicada(valor=20.0, natureza="Permanente"))
    p, e, r = _resolver(_etapa({"A": 2}, permanente=1.0), regioes=("A",), antes=cargas)
    proc = pv.processar_pavimento(p, e, e.pavimentos[1].id, portico=r)
    pecas, _av, falhas = va.armar_vigas(p, e, {i: (proc, x) for i, x in proc.vigas.items()})
    assert pecas and not any(falhas.values())
    dados = pecas[0].armada.dados
    maior = dados.gama_montagem * max(max(m) for _x, m, _v in dados.montagem)
    assert 1.2 * 23.0 * dados.vao ** 2 / 8 * 0.99 <= maior <= 1.2 * 23.25 * dados.vao ** 2 / 8 * 1.01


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


def _sapata(e, nome, pilares, x):
    sapata = el.Sapata(nome=nome, origem=(x, 0.0), pilares=[_pilar(e, q).id for q in pilares],
                       contorno=[(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)])
    sapata.tensao_admissivel, sapata.profundidade, sapata.altura = 300.0, 1.5, 0.8
    e.pavimentos[0].sapatas.append(sapata)
    return sapata


def test_viga_alavanca_sem_o_pilar_do_equilibrio():
    """P3 na divisa (região A) e P2 no equilíbrio (B, ainda não montado): a alavanca segue dimensionada pela estrutura acabada, com aviso
    grave, e a sapata do P2 não recebe a combinação da etapa."""
    from estructo.fundacoes.sapatas import processamento as ps
    from estructo.relatorio_global import _CARGA_A_MENOS

    def fundacoes(_p, e):
        for q in e.pilares:
            q.regiao = "A" if q.nome == "P3" else "B"
        divisa, equilibrio = _sapata(e, "S3", ("P3",), 15.2), _sapata(e, "S2", ("P2",), 8.0)
        e.pavimentos[0].vigas_alavanca.append(el.VigaAlavanca(sapata_divisa=divisa.id, equilibrio=equilibrio.id, b=0.40, h=0.80))
        for v in (*e.pavimentos[1].vigas, *e.pavimentos[2].vigas):
            v.regiao = "B"
    p, e, r = _resolver(_etapa({"A": 2, "B": 0}), antes=fundacoes)
    assert len(r.etapas) == 1
    s = ps.processar(p, e, portico=r)
    alavanca, = s.alavancas.values()
    assert alavanca.erro is None or "não positivo" not in alavanca.erro
    assert any("VA" in a and "sem a etapa de montagem" in a for a in r[3]) and "sem a etapa de montagem" in _CARGA_A_MENOS
    acoes = ps.acoes_do_portico(p, e, r)
    por = ps._por_sapata(e, acoes.combinacoes, acoes.acoes, acoes.tipos)
    s3, s2 = e.pavimentos[0].sapatas
    assert any("Etapa 1" in c.nome for c in por[s3.id]) and not any("Etapa 1" in c.nome for c in por[s2.id])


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
