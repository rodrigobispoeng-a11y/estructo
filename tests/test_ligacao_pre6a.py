"""PRE.6a (24/12/2026, ADR-0022, D-2835 e D-2836): a ligação da viga pré-moldada na análise.

O peso próprio entra com as pontas da peça articuladas e as outras cargas com o fator de engaste f da ligação, como no TQS
PREO; os casos se somam. Oráculos à mão:
- viga de vão L com q uniforme e, em cada ponta, uma mola em série K = f/(1 − f)·3EI/L em apoio que não gira: o giro da ponta é
  φ = M/K e a equação dos giros (Gere e Weaver, *Analysis of Framed Structures*) dá M = qL²/12 − (2EI/L)·φ. Logo
  M = qL²/12 · 3f/(2 + f). Com L = 8, f = 0,70, 20 kN/m de peso próprio e 15 kN/m do resto: apoio 0 + 62,2 = 62,2 kN·m; vão
  160 + (120 − 62,2) = 217,8 kN·m;
- o mesmo vão num pórtico plano simétrico (não anda de lado) com pilares de altura H engastados na base: o pilar dá 4EIc/H ao
  nó, e M = (qL²/12)/(1 + (2EIb/L)·(1/K + H/(4EIc))).
"""
import dataclasses
import math

import pytest

from estructo import avisos as av
from estructo.analitico import articulacao as art
from estructo.analitico import cargas, els_grelha, grelha, modelo_vi, portico as pt
from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio
from estructo.modelo import comandos
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_pre_moldadas as lig
from estructo.modelo import pre_moldado as pm
from tests.test_peca_pre_moldada_pre4 import portico

L, H, F, PP, RESTO = 8.0, 4.0, 0.70, 20.0, 15.0
IV, IC = 5.4e-3, 2.1333e-3
MOMENTO = 3 * F / (2 + F) * RESTO * L ** 2 / 12


def _org(ident):
    return (ct.OrigemAnalitica(f"E-{ident}", 1, "teste", None, 1, 1, "teste"),)


def _barra(i, a, b, orientacao, secao, **campos):
    return ct.BarraAnalitica(i, "portico", a, b, orientacao, secao, "M", "euler_bernoulli", (False,) * 6, (False,) * 6, None, None,
                             None, None, (("ELS", (1.0, 1.0, 1.0, 1.0)),), "Viga", _org(i), **campos)


def _snap(com_pilares: bool, marcas: bool = True, f: float = F):
    """A viga em duas barras (nó no meio, para ler o momento do vão), em apoios fixos ou em pilares."""
    pontos = [("A", 0.0, H), ("M", L / 2, H), ("B", L, H), *([("A0", 0.0, 0.0), ("B0", L, 0.0)] if com_pilares else [])]
    nos = tuple(ct.NoAnalitico(n, x, 0.0, z, ct.TODOS_GL, "1", "P", 1, _org(n)) for n, x, z in pontos)
    mola = (f, 1.0, 1.0, 1.0, L)
    barras = [_barra("V1", "A", "M", (0.0, 0.0, 1.0), "V", articulacao_i=mola, rotula_caso_i=marcas),
              _barra("V2", "M", "B", (0.0, 0.0, 1.0), "V", articulacao_j=mola, rotula_caso_j=marcas)]
    if com_pilares:
        barras += [_barra(f"P{n}", f"{n}0", n, (1.0, 0.0, 0.0), "P") for n in "AB"]
    fixos = ("A0", "B0") if com_pilares else ("A", "B")
    secoes = tuple(ct.SecaoAnalitica(i, "Retangular", 100.0, iy, iy, 0.0, 0.0, iy, False, ()) for i, iy in (("V", IV), ("P", IC)))
    cargas_ = tuple(ct.CargaBarra(f"{c}-{b}", c, b, (0.0, 0.0, -q), _org("q"))
                    for c, q in (("PP", PP), ("Permanente", RESTO)) for b in ("V1", "V2"))
    return ct.com_hash(ct.AnalysisSnapshot(
        ct.VERSAO_ESQUEMA, 1, "h", "IV", "teste", (), nos, tuple(barras), secoes, (ct.MaterialAnalitico("M", 30.0),), (),
        tuple(ct.Vinculo(f"V{n}", n, (True,) * 6, (), "", False, _org(n)) for n in fixos),
        (ct.ConjuntoRigidez("ELS", "teste"),), (), cargas=cargas_,
        casos=(ct.CasoAnalise("PP", "ELS", articulado=marcas), ct.CasoAnalise("Permanente", "ELS"))))


def _momentos(snap, caso):
    """(apoio A, meio do vão), em módulo."""
    r = ss.resolver_snapshot(snap, caso)
    return abs(r.esforcos["V1"][4]), abs(r.esforcos["V1"][10])


def _somados(snap):
    return tuple(a + b for a, b in zip(_momentos(snap, "PP"), _momentos(snap, "Permanente")))


# --- solver: a ponta que gira livre só num caso ---------------------------------------------------------------------
def test_peso_proprio_articulado_e_resto_com_a_ligacao():
    s = _snap(False)
    assert _momentos(s, "PP") == (pytest.approx(0.0, abs=1e-6), pytest.approx(PP * L ** 2 / 8, rel=1e-6))
    assert _momentos(s, "Permanente") == (pytest.approx(MOMENTO, rel=1e-6), pytest.approx(RESTO * L ** 2 / 8 - MOMENTO, rel=1e-6))
    assert _somados(s) == (pytest.approx(62.2, abs=0.05), pytest.approx(217.8, abs=0.05))


def test_sem_a_marca_tudo_tem_a_ligacao_e_o_texto_do_hash_nao_muda():
    s = _snap(False, marcas=False)
    assert _somados(s) == (pytest.approx(145.2, abs=0.05), pytest.approx(134.8, abs=0.05))
    texto = ct._texto_canonico_original(s)
    assert "rotula_caso" not in texto and "articulado" not in texto
    assert texto == ct._texto_canonico_direto(s)
    com = _snap(False)
    assert ct._texto_canonico_original(com) == ct._texto_canonico_direto(com) and "rotula_caso_i" in ct._texto_canonico_direto(com)
    assert com.hash != s.hash


def test_portico_com_pilares_flexiveis():
    e, _g = ss.modulos(30.0)
    s = _snap(True)
    k = F / (1 - F) * 3 * e * IV / L
    apoio = RESTO * L ** 2 / 12 / (1 + 2 * e * IV / L * (1 / k + H / (4 * e * IC)))
    assert _momentos(s, "PP") == (pytest.approx(0.0, abs=1e-6), pytest.approx(PP * L ** 2 / 8, rel=1e-4))
    assert _momentos(s, "Permanente")[0] == pytest.approx(apoio, rel=1e-4)
    assert _momentos(s, "Permanente")[1] == pytest.approx(RESTO * L ** 2 / 8 - apoio, rel=1e-4)


def test_momento_imposto_da_grelha_tambem_sai_no_peso_proprio():
    """Na grelha o engaste é M = f·M_el (D-2295): 0,7 · 15 · 64/12 = 56 no caso do resto, e nada no peso próprio."""
    s = _snap(False)
    barras = [dataclasses.replace(b, **{f"articulacao_{p}": (), f"momento_imposto_{p}": (F,)})
              for b, p in zip(s.barras, "ij")]
    s = ct.com_hash(dataclasses.replace(s, barras=tuple(barras)))
    assert _momentos(s, "PP")[0] == pytest.approx(0.0, abs=1e-6)
    assert _momentos(s, "Permanente")[0] == pytest.approx(F * RESTO * L ** 2 / 12, rel=1e-6)


def test_combinacao_num_caso_so_fica_toda_articulada():
    """D-2836: a flecha e a grelha não linear resolvem a combinação de uma vez; com o peso próprio nela, vale a ponta livre."""
    c = cm.CombinacaoAnalise("QP", "quase permanente", (("PP", 1.0), ("Permanente", 1.0)))
    s = els_grelha._caso_da_combinacao(_snap(False), c)
    assert _momentos(s, "QP") == (pytest.approx(0.0, abs=1e-6), pytest.approx((PP + RESTO) * L ** 2 / 8, rel=1e-6))
    so = cm.CombinacaoAnalise("S", "quase permanente", (("Permanente", 1.0),))
    assert _momentos(els_grelha._caso_da_combinacao(_snap(False), so), "S")[0] == pytest.approx(MOMENTO, rel=1e-6)


def test_casos_com_ligacoes_diferentes_nao_dividem_a_rigidez():
    s = _snap(True)
    nodais = tuple(ct.CargaNodal(f"N{c}", c, "M", (0.0, 0.0, -10.0), (0.0, 0.0, 0.0), _org("N")) for c in ("PP", "Permanente"))
    s = ct.com_hash(dataclasses.replace(s, cargas=(), cargas_nodais=nodais))
    a, b = ss.deslocamentos_varios(s, ["PP", "Permanente"], ("M",))
    assert a["M"][2] == pytest.approx(ss.resolver_snapshot(s, "PP").deslocamentos["M"][2], rel=1e-9)
    assert abs(a["M"][2]) > abs(b["M"][2]) * 1.2


def test_barra_dividida_so_guarda_a_ligacao_na_ponta_de_fora():
    b = _barra("V", "A", "B", (0.0, 0.0, 1.0), "V", articulacao_i=(0.0, 1.0, 1.0, 1.0, L), rotula_caso_i=True,
               fixidez_i=(0.5, L), momento_imposto_i=(0.5,))
    c = dataclasses.replace(b, **art.ponta_interna("i"))
    assert c == _barra("V", "A", "B", (0.0, 0.0, 1.0), "V")


# --- o que cada ponta de peça recebe --------------------------------------------------------------------------------
def _viga(e):
    return e.pavimentos[1].vigas[0]


def _engaste(p, e, valor, chave="engaste_vigas"):
    chave = f"pre_moldados_{chave}"
    p.criterios[:] = [c for c in p.criterios if c.chave != chave] + [Criterio(chave, valor, "edifício", e.id)]


def _lig(p, e, k=1):
    return {(round(a["s"], 3), a["lado"]): (a["flexao"], a["flexao_lateral"], a[lig.ROTULA_NO_PESO])
            for a in lig.ligacoes(e, e.pavimentos[1].id, k, p.criterios)[_viga(e).id]}


PONTAS = [(0.0, "inicio"), (8.0, "fim"), (8.0, "inicio"), (16.0, "fim")]


def test_nao_solidarizada_e_articulada_em_tudo_mesmo_com_fator_na_ponta():
    p, e = portico()
    _viga(e).articulacoes = [{"s": 0.0, "lado": "inicio", "flexao": 0.8}]
    assert _lig(p, e) == {x: (0.0, 0.0, False) for x in PONTAS}
    _viga(e).capa_h, _viga(e).capa_ligacao = 0.05, el.SOLTA
    assert _lig(p, e) == {x: (0.0, 0.0, False) for x in PONTAS}


@pytest.mark.parametrize("campos", [{"capa_h": 0.05}, {"capa_ligacao": el.SOLIDARIZADA}])
def test_solidarizada_usa_o_padrao_dos_criterios_e_o_fator_da_ponta(campos):
    p, e = portico()
    for c, x in campos.items():
        setattr(_viga(e), c, x)
    assert _lig(p, e) == {x: (0.0, 0.0, True) for x in PONTAS}                  # D-2835: articulada, como sai do TQS
    _engaste(p, e, 0.6)
    _engaste(p, e, 0.2, "engaste_lateral_vigas")
    _viga(e).articulacoes = [{"s": 8.2, "lado": "fim", "flexao": 0.8, "flexao_lateral": 1.0}]
    _viga(e).fixidez_fim = 0.3
    assert _lig(p, e) == {PONTAS[0]: (0.6, 0.2, True), PONTAS[1]: (0.8, 1.0, True), PONTAS[2]: (0.6, 0.2, True),
                          PONTAS[3]: (0.3, 0.2, True)}


def test_moldada_no_local_e_edificio_comum_seguem_como_antes():
    p, e = portico()
    _viga(e).moldada_no_local = True
    assert lig.ligacoes(e, e.pavimentos[1].id, 1, p.criterios) == {}
    p, e = portico(pm.MOLDADA_NO_LOCAL)
    _viga(e).capa_h = 0.05
    assert lig.ligacoes(e, e.pavimentos[1].id, 1, p.criterios) == {}


def test_repeticao_com_a_capa_so_nela():
    p, e = portico(repeticoes=2)
    from estructo.modelo import pavimento_tipo as tipo
    _viga(e).excecoes = {tipo.chave(e.pavimentos[1].id, 2): {"capa_h": 0.05}}
    assert _lig(p, e, 1)[PONTAS[0]] == (0.0, 0.0, False) and _lig(p, e, 2)[PONTAS[0]] == (0.0, 0.0, True)


# --- balanço --------------------------------------------------------------------------------------------------------
def _com_balanco(**campos):
    p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0), (10.0, 0.0)), xs=(0.0, 8.0), repeticoes=2)
    for c, x in campos.items():
        setattr(_viga(e), c, x)
    return p, e


def test_balanco_sem_a_ligacao_na_montagem_impede_o_processamento():
    p, e = _com_balanco()
    avisos = {a.codigo: a for a in av.montar_central(p, e).avisos(origem=av.PRE_MOLDADOS)}
    assert avisos["PRE-07"].gravidade == av.ERRO_GRAVE and "V1-2" in avisos["PRE-07"].mensagem
    assert "Solidarizada na montagem" in avisos["PRE-07"].mensagem
    p, e = _com_balanco(capa_ligacao=el.NA_MONTAGEM)
    assert "PRE-07" not in {a.codigo for a in av.montar_central(p, e).avisos(origem=av.PRE_MOLDADOS)}


def test_balanco_solidarizado_na_montagem_engasta_so_ele():
    p, e = _com_balanco(capa_ligacao=el.NA_MONTAGEM)
    assert _lig(p, e) == {(0.0, "inicio"): (0.0, 0.0, False), (8.0, "fim"): (0.0, 0.0, False), (8.0, "inicio"): (1.0, 1.0, False)}


# --- do modelo ao pórtico e à grelha --------------------------------------------------------------------------------
def _portico(p, e):
    s = cargas.carregar_portico(p, e, pt.gerar(p, e))
    assert s.erros == []
    return s


def _extremos(s, r, viga_id):
    """As barras da viga na 1.ª repetição, em ordem, e {barra: (|My| na ponta i, na ponta j)}."""
    barras = sorted((b for b in s.barras if b.origem and b.origem[0].elemento_id == viga_id and b.origem[0].intervalo
                     and b.origem[0].ocorrencia == 1 and b.id in r.esforcos), key=lambda b: b.origem[0].intervalo)
    return barras, {b.id: (abs(r.esforcos[b.id][4]), abs(r.esforcos[b.id][10])) for b in barras}


def test_portico_do_modelo_articula_o_peso_e_engasta_o_resto():
    p, e = portico(repeticoes=2)
    v = _viga(e)
    v.capa_h = 0.05
    _engaste(p, e, F)
    s = _portico(p, e)
    marcadas = [b for b in s.barras if b.rotula_caso_i or b.rotula_caso_j]
    assert sum(b.rotula_caso_i + b.rotula_caso_j for b in marcadas) == 8                 # 4 pontas × 2 repetições
    assert {b.origem[0].ocorrencia for b in marcadas} == {1, 2}
    assert {c.id: c.articulado for c in s.casos}["PP"] and sum(c.articulado for c in s.casos) == 1
    r = ss.resolver_snapshot(s, "PP")
    barras, m = _extremos(s, r, v.id)
    for b in marcadas:
        if b.id in m:
            if b.rotula_caso_i:
                assert m[b.id][0] == pytest.approx(0.0, abs=1e-6)
            if b.rotula_caso_j:
                assert m[b.id][1] == pytest.approx(0.0, abs=1e-6)
    f = next(b for b in barras if b.rotula_caso_i).articulacao_i
    assert f == (F, 0.0, 1.0, 1.0, pytest.approx(8.0, abs=0.01))


def test_portico_moldado_no_local_nao_muda():
    a, b = portico(pm.MOLDADA_NO_LOCAL), portico(pm.MOLDADA_NO_LOCAL)
    _engaste(*b, F)
    for p, e in (a, b):
        s = _portico(p, e)
        assert not any(x.rotula_caso_i or x.rotula_caso_j or x.articulacao_i or x.articulacao_j for x in s.barras)
        assert not any(c.articulado for c in s.casos)


def test_portico_e_grelha_com_o_balanco_na_montagem():
    """Balanço de 2 m de 20 × 60: M = 3 · 2²/2 = 6 kN·m do peso próprio, do eixo do pilar; na face, 3 · 1,8²/2 = 4,86."""
    p, e = _com_balanco(capa_ligacao=el.NA_MONTAGEM)
    s = _portico(p, e)
    r = ss.resolver_snapshot(s, "PP")
    barras, m = _extremos(s, r, _viga(e).id)
    ponta = next(b for b in barras if b.origem[0].intervalo[0] >= 7.99)
    assert 4.86 - 0.01 <= m[ponta.id][0] <= 6.01
    g = grelha.carregada(p, e, e.pavimentos[1].id, 1)
    r = ss.resolver_snapshot(g, "PP")
    ponta = min((b for b in g.barras if b.tipo == "grelha_viga"), key=lambda b: abs(b.origem[0].intervalo[0] - 8.0))
    assert 4.86 - 0.01 <= abs(r.esforcos[ponta.id][4]) <= 6.01


@pytest.mark.parametrize("largura, na_face", [(1.2, True), (1.5, True), (2.4, True), (2.4, False), (3.6, False)])
def test_pilar_largo_tambem_articula(largura, na_face):
    """O vão do peso próprio fica biapoiado também no pilar largo: 3 kN/m entre o vão das faces e o dos centros."""
    d = largura / 2 if na_face else 0.0
    p, e = portico(pontos=((-d, 0.0), (16.0 + d, 0.0)))
    for q in e.pilares:
        for lance in q.lances:
            lance.b = largura
    for s in (grelha.carregada(p, e, e.pavimentos[1].id, 1), _portico(p, e)):
        assert not list(s.erros)
        r = ss.resolver_snapshot(s, "PP")
        barras = [b for b in s.barras if b.origem and b.origem[0].elemento_id == _viga(e).id and b.origem[0].intervalo]
        soltas = [(b, k) for b in barras for k, lib in ((4, b.liberacoes_i), (10, b.liberacoes_j))
                  if lib[4] or (b.articulacao_i if k == 4 else b.articulacao_j)[:1] == (0.0,)]
        assert len(soltas) == 4 and all(abs(r.esforcos[b.id][k]) < 1e-6 for b, k in soltas)
        if barras[0].tipo == "grelha_viga":
            maior = max(-r.esforcos[b.id][10] for b in barras)
            assert 3 * (8 - largura) ** 2 / 8 * 0.98 <= maior <= 3 * 8 ** 2 / 8 * 1.01


@pytest.mark.parametrize("corte", [7.85, 8.0, 8.0004, 8.15])
def test_dividir_no_pilar_fora_do_centro_guarda_as_duas_ligacoes(corte):
    p, e = portico()
    v = _viga(e)
    v.capa_h = 0.05
    v.articulacoes = [{"s": 8.0, "lado": "fim", "flexao": 0.5}, {"s": 8.0, "lado": "inicio", "flexao": 0.6}]
    comandos.aplicar(e, comandos.dividir_viga(e, v.id, corte, "V2"))
    a, b = e.pavimentos[1].vigas
    assert a.articulacoes == [{"s": pytest.approx(corte), "lado": "fim", "flexao": 0.5}]
    assert b.articulacoes == [{"s": 0.0, "lado": "inicio", "flexao": 0.6}]


def test_unir_com_articulacao_e_engaste_na_mesma_ponta():
    """O fator de flexão da articulação vale mais que o engaste da ponta; sem ele, o engaste completa a articulação."""
    p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)))
    v = _viga(e)
    v.fixidez_inicio, v.fixidez_fim = 0.4, 0.4
    v.articulacoes = [{"s": 0.0, "lado": "inicio", "flexao": 0.0}, {"s": 8.0, "lado": "fim", "flexao_lateral": 0.0}]
    w = el.Viga("V2", b=0.20, h=0.60, pontos=[(16.0, 0.0), (8.0, 0.0)], fixidez_inicio=0.3, fixidez_fim=0.7,
                articulacoes=[{"s": 8.0, "lado": "fim", "flexao": 0.2}])
    e.pavimentos[1].vigas.append(w)
    comandos.aplicar(e, comandos.unir_vigas(e, v.id, w.id))
    u, = e.pavimentos[1].vigas
    assert u.articulacoes == [{"s": 0.0, "lado": "inicio", "flexao": 0.0}, {"s": 8.0, "lado": "fim", "flexao_lateral": 0.0, "flexao": 0.4},
                              {"s": 8.0, "lado": "inicio", "flexao": 0.2}]
    assert (u.fixidez_inicio, u.fixidez_fim) == (0.4, 0.3)


def test_o_fator_nao_vaza_para_o_pilar_vizinho():
    p, e = portico(xs=(0.0, 5.0, 7.1, 16.0))
    for lance in e.pilares[1].lances:
        lance.b = 2.4
    _viga(e).capa_h = 0.05
    _viga(e).articulacoes = [{"s": 7.1, "lado": "inicio", "flexao": 0.8}]
    achadas = _lig(p, e)
    assert achadas[(7.1, "inicio")][0] == 0.8 and achadas[(5.0, "inicio")][0] == 0.0


def test_dividir_e_unir_levam_a_articulacao_do_apoio_certo():
    p, e = portico()
    v = _viga(e)
    v.articulacoes = [{"s": 0.0, "lado": "inicio", "flexao": 0.8}, {"s": 8.0, "lado": "fim", "flexao": 0.5},
                      {"s": 8.0, "lado": "inicio", "flexao": 0.6}]
    v.fixidez_fim = 0.4
    comandos.aplicar(e, comandos.dividir_viga(e, v.id, 8.0, "V2"))
    a, b = e.pavimentos[1].vigas
    assert a.articulacoes == [{"s": 0.0, "lado": "inicio", "flexao": 0.8}, {"s": 8.0, "lado": "fim", "flexao": 0.5}]
    assert b.articulacoes == [{"s": 0.0, "lado": "inicio", "flexao": 0.6}]
    assert (a.fixidez_inicio, a.fixidez_fim, b.fixidez_inicio, b.fixidez_fim) == (0.0, 0.0, 0.0, 0.4)
    comandos.aplicar(e, comandos.unir_vigas(e, a.id, b.id))
    unida, = e.pavimentos[1].vigas
    assert {(x["s"], x["lado"]): x["flexao"] for x in unida.articulacoes} == {
        (0.0, "inicio"): 0.8, (8.0, "fim"): 0.5, (8.0, "inicio"): 0.6}
    assert (unida.fixidez_inicio, unida.fixidez_fim) == (0.0, 0.4)


def test_grelha_do_modelo_articula_o_peso_e_engasta_o_resto():
    p, e = portico()
    v, cob = _viga(e), e.pavimentos[1]
    v.capa_h = 0.05
    _engaste(p, e, F)
    s = grelha.carregada(p, e, cob.id, 1)
    assert s.erros == [] or s.erros == ()
    vigas = [b for b in s.barras if b.tipo == "grelha_viga"]
    assert sum(b.rotula_caso_i + b.rotula_caso_j for b in vigas) == 4
    assert all(bool(b.momento_imposto_i) == b.rotula_caso_i and bool(b.momento_imposto_j) == b.rotula_caso_j for b in vigas)
    r = ss.resolver_snapshot(s, "PP")
    maior = max(max(abs(r.esforcos[b.id][4]), abs(r.esforcos[b.id][10])) for b in vigas)
    for b in vigas:
        if b.rotula_caso_i:
            assert r.esforcos[b.id][4] == pytest.approx(0.0, abs=1e-6)
        if b.rotula_caso_j:
            assert r.esforcos[b.id][10] == pytest.approx(0.0, abs=1e-6)
    # biapoiada com o peso da viga (3 kN/m): entre o vão das faces (7,60 m) e o dos eixos (8 m)
    assert 3 * 7.6 ** 2 / 8 - 0.1 <= maior <= 3 * 8 ** 2 / 8 + 0.1


@pytest.mark.parametrize("campos", [{}, {"capa_h": 0.05}])
def test_no_padrao_a_viga_fica_biapoiada_no_portico_e_na_grelha(campos):
    """Fator 0: rótula nas 4 pontas e um conjunto de rigidez só, sem marca nem caso articulado."""
    p, e = portico()
    for c, x in campos.items():
        setattr(_viga(e), c, x)
    for s in (_portico(p, e), grelha.carregada(p, e, e.pavimentos[1].id, 1)):
        assert not any(b.rotula_caso_i or b.rotula_caso_j for b in s.barras) and not any(c.articulado for c in s.casos)
        r = ss.resolver_snapshot(s, "PP")
        barras = [b for b in s.barras if b.origem and b.origem[0].elemento_id == _viga(e).id and b.origem[0].intervalo]
        for apoio in (0.0, 8.0, 16.0):
            if apoio < 16.0:
                b = min(barras, key=lambda b: abs(b.origem[0].intervalo[0] - apoio))
                assert r.esforcos[b.id][4] == pytest.approx(0.0, abs=1e-6)
            if apoio > 0.0:
                b = min(barras, key=lambda b: abs(b.origem[0].intervalo[1] - apoio))
                assert r.esforcos[b.id][10] == pytest.approx(0.0, abs=1e-6)


def test_modelo_vi_leva_a_marca_so_na_ponta_do_apoio():
    p, e = portico()
    _viga(e).capa_h = 0.05
    _engaste(p, e, F)
    s = modelo_vi.incorporar_lajes(p, e, _portico(p, e))
    assert sum(b.rotula_caso_i + b.rotula_caso_j for b in s.barras) == 4


def test_unir_vigas_com_ligacoes_diferentes_e_recusado():
    p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)))
    e.pavimentos[1].vigas.append(el.Viga("V2", b=0.20, h=0.60, pontos=[(8.0, 0.0), (16.0, 0.0)], capa_ligacao=el.SOLIDARIZADA))
    with pytest.raises(comandos.ComandoRecusado, match="ligações diferentes"):
        comandos.unir_vigas(e, *(v.id for v in e.pavimentos[1].vigas))


def test_ligacao_desconhecida_e_erro_do_modelo():
    v = el.Viga("V1", b=0.20, h=0.60, pontos=[(0.0, 0.0), (8.0, 0.0)], capa_ligacao="Outra")
    assert any("ligação da viga" in x.mensagem for x in el.problemas_da_peca(v, "V1", "x"))
