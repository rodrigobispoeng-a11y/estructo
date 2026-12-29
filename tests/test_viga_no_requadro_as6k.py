"""AS.6k: a viga do pavimento que acaba no requadro de uma abertura se apoia nele (D-4510), e a peça do piso sem dois apoios pesa na viga mais perto
(D-4439). As contas de referência são de estática, feitas à mão em cada teste."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.analitico import portico
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.cargas import pisos_metalicos as pc
from estructo.modelo import ERRO, Criterio, validar
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import elementos as el
from estructo.vigas import processamento as pv
from tests.test_abertura_poligonal_as6e import FORMAS, _piso
from tests.test_guarda_corpo_no_piso_as6d import _atual, _gc, _pecas
from tests.test_macros_metalicas_met20d import _por
from tests.test_piso_metalico_as6 import CANTOS, _abertura, _mezanino, _resolvido
from tests.test_requadro_piso_as6c import LARGA, _barras, _forcas

Q, W = 10.0, "W 150 × 13,0"                              # kN/m na viga que chega ao requadro


def _obra(*pontas, antes=True, rotula=True, aberturas=LARGA, perfil=W, **campos):
    """O mezanino com o piso, o requadro e as vigas V9, V10… de ponta a ponta; sem torção nos encontros de viga com viga, para a conta ser só de estática."""
    p, e = _mezanino()
    e.criterios = [Criterio("portico_viga_apoiada_continua", 0.0 if rotula else 1.0)]
    novas = [el.Viga(nome=f"V{9 + k}", pontos=list(x), perfil=perfil, cargas=[el.CargaAplicada("Permanente", Q)], **campos) for k, x in enumerate(pontas)]
    if antes:
        e.pavimentos[1].vigas += novas
    c = _por(e, cj.PISO, [*CANTOS, *aberturas])
    if not antes:
        e.pavimentos[1].vigas += novas
    return p, e, c, novas


def _resolver(p, e):
    s, r = pdm.portico_resolvido(p, e, extras=False)[:2]
    assert not [d for d in s.diagnosticos if d.gravidade == "erro"], s.diagnosticos
    return s, r["Permanente"]


def _da_viga(s, r, v):
    """(cortante, momento no plano vertical) no começo e no fim da viga."""
    minhas = sorted((b for b in s.barras if b.origem[0].elemento_id == v.id and b.tipo == "portico"), key=lambda b: b.origem[0].intervalo)
    a, b = np.array(r.esforcos[minhas[0].id][:6]), np.array(r.esforcos[minhas[-1].id][6:])
    return (abs(a[2]), abs(a[4])), (abs(b[2]), abs(b[4]))


def _total(e, ident, caso="Permanente"):
    return sum(x.total(caso) for x in pc.cargas(e) if x.id == ident)


# --- D-4510: a viga no requadro ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("antes", [True, False])
@pytest.mark.parametrize("ate", [0.95, 0.90])
def test_a_reacao_da_viga_vai_a_travessa_e_dela_as_barras_ao_longo(antes, ate):
    """A viga de x = 0 à travessa de x = 0,95, no meio dela (y = 1,5). Com a ponta no eixo, Q·0,95/2 em cada apoio. Com a ponta na face da mesa, em 0,90, ela vai
    no pórtico até o eixo, carregada até lá: também Q·0,95/2, a favor da segurança e como na viga cortada na alma do requadro. O piso não pesa nela, que corre ao longo do vão das peças."""
    p, e, c, (v,) = _obra([(0.0, 1.5), (ate, 1.5)], antes=antes)
    q = _barras(e, c)
    assert len(q) == 6 and not _resolvido(e, c).avisos and _total(e, v.id) == 0.0
    s, r = _resolver(p, e)
    R = Q * 0.95 / 2
    (v0, m0), (v1, m1) = _da_viga(s, r, v)
    assert v1 == pytest.approx(R, rel=1e-3) and v0 == pytest.approx(R, rel=1e-3)
    assert m0 < 0.002 and m1 < 1e-6
    # a travessa leva o piso dela e a reação; as duas barras ao longo, a 0,95 do começo e 1,50 de vão, o que ela descarrega
    t0, t1 = _forcas(s, r, q["A1T1"].id)
    assert abs(t0[2]) + abs(t1[2]) == pytest.approx(R + _total(e, q["A1T1"].id), rel=1e-3)
    assert abs(t0[3]) < 1e-3                                 # nada a torce
    for k, reacao in (("A1L1", abs(t0[2])), ("A1L2", abs(t1[2]))):
        a, b = _forcas(s, r, q[k].id)
        assert abs(a[2]) == pytest.approx(reacao * 0.55 / 1.5, rel=0.005) and abs(b[2]) == pytest.approx(reacao * 0.95 / 1.5, rel=0.005)
    assert "V9" not in " ".join(x.mensagem for x in validar(p) if x.severidade == ERRO)


def test_viga_entre_dois_requadros():
    """Só os requadros a seguram: antes era viga solta, e o pórtico parava. Q·0,90/2 em cada travessa."""
    p, e = _mezanino((0.0, 3.0, 6.0))
    c = _por(e, cj.PISO, [*CANTOS, *_abertura(0.4, 1.1, 1.0, 1.9), *_abertura(2.0, 1.1, 2.6, 1.9)], requadro=cj.SEMPRE)
    v = el.Viga(nome="V9", pontos=[(1.05, 1.5), (1.95, 1.5)], perfil=W, cargas=[el.CargaAplicada("Permanente", Q)])
    e.pavimentos[1].vigas.append(v)
    q = _barras(e, c)
    assert {round(b.inicio[0], 3) for b in q.values() if abs(b.inicio[0] - b.fim[0]) < 1e-6} >= {1.05, 1.95}
    assert not [x for x in validar(p) if x.severidade == ERRO and "V9" in x.mensagem]
    s, r = _resolver(p, e)
    for corte, momento in _da_viga(s, r, v):
        assert corte == pytest.approx(Q * 0.90 / 2, rel=1e-3) and momento < 0.002
    # no pavimento que se repete, a de cima não tem o piso
    e.pavimentos[1].repeticoes = 2
    assert [x for x in validar(p) if x.severidade == ERRO and "V9 solta" in x.mensagem]
    e.pavimentos[1].repeticoes = 1
    assert not [x for x in validar(p) if x.severidade == ERRO and "V9" in x.mensagem]
    # sem o piso não há requadro, e ela volta a ser solta
    from estructo.modelo import comandos as cm
    cm.aplicar(e, cm.apagar(e, [*c.barras.values(), c.id], propagar=True))
    assert [x for x in validar(p) if x.severidade == ERRO and "V9 solta" in x.mensagem]


def test_duas_vigas_no_mesmo_ponto():
    """Uma de cada lado da travessa, de 0,95 m e de 0,55 m: cada uma biapoiada, e a travessa com as duas reações."""
    p, e, c, vs = _obra([(0.0, 1.5), (0.95, 1.5)], [(1.5, 1.5), (0.95, 1.5)])
    q = _barras(e, c)
    s, r = _resolver(p, e)
    for v, vao in zip(vs, (0.95, 0.55)):
        (v0, _m0), (v1, m1) = _da_viga(s, r, v)
        assert v0 == pytest.approx(Q * vao / 2, rel=0.002) and v1 == pytest.approx(Q * vao / 2, rel=0.002) and m1 < 1e-6
    t0, t1 = _forcas(s, r, q["A1T1"].id)
    assert abs(t0[2]) + abs(t1[2]) == pytest.approx(Q * 1.5 / 2 + _total(e, q["A1T1"].id), rel=0.002)


def test_engastada_e_em_balanco():
    ponta = lambda s, v: next(b for b in s.barras if b.origem[0].elemento_id == v.id and b.tipo == "portico" and b.origem[0].intervalo[1] == pytest.approx(v.pontos[-1][0] - v.pontos[0][0]))
    p, e, _c, (v,) = _obra([(0.0, 1.5), (0.95, 1.5)])
    assert ponta(portico.gerar(p, e), v).liberacoes_j == (False, False, False, False, True, False)
    # engastada pelo usuário na ponta do requadro: contínua
    v.engaste_fim = True
    assert not any(ponta(portico.gerar(p, e), v).liberacoes_j)
    # sem outro apoio: contínua, com o aviso, e o pórtico não vira mecanismo
    v.engaste_fim, v.pontos = False, [(0.30, 1.5), (0.95, 1.5)]
    s = portico.gerar(p, e)
    assert not any(ponta(s, v).liberacoes_j) and any(d.codigo == "K2-BALANCO-EM-VIGA" and "V9" in d.mensagem for d in s.diagnosticos)
    s, r = _resolver(p, e)
    (_v0, m0), (v1, m1) = _da_viga(s, r, v)
    assert v1 == pytest.approx(Q * 0.65, rel=1e-3) and m1 == pytest.approx(Q * 0.65 ** 2 / 2, rel=0.01) and m0 < 1e-3


@pytest.mark.parametrize("perfil,sai", [(W, False), ("", True)])
def test_so_a_viga_de_aco(perfil, sai):
    """A viga de concreto que chega ali continua no caminho do requadro."""
    _p, e, c, _v = _obra([(0.0, 1.5), (0.95, 1.5)], perfil=perfil)
    assert any("esbarra em V9" in a for a in _resolvido(e, c).avisos) == sai


def _com_laje(e):
    """Uma laje ao lado do mezanino, para a planta ter grelha."""
    pav = e.pavimentos[1]
    pav.vigas += [el.Viga(nome=n, pontos=x, perfil="W 200 × 15,0") for n, x in (("VA", [(6.0, -0.5), (9.0, -0.5)]), ("VB", [(6.0, 4.5), (9.0, 4.5)]),
                                                                          ("VC", [(9.0, -0.5), (9.0, 4.5)]))]
    e.pilares += [el.Pilar(nome=f"PX{y:g}", x=9.0, y=y, nasce_pavimento_id=e.pavimentos[0].id, morre_pavimento_id=pav.id,
                           lances=[el.LancePilar(pav.id, perfil="HP 250 × 62,0")]) for y in (-0.5, 4.5)]
    pav.lajes.append(el.Laje(nome="L1", contorno=[(6.0, -0.5), (9.0, -0.5), (9.0, 4.5), (6.0, 4.5)], espessura=0.12))
    return pav


def _momentos_na_grelha(p, e, pav, v, portico_=None):
    """{abscissa: momento fletor da viga na grelha, Permanente}, nas pontas das barras dela."""
    g = pv.resolver_grelha(p, e, pav.id, portico=portico_)
    saida = {}
    for b in g.snapshot.barras:
        if b.tipo == "grelha_viga" and b.origem[0].elemento_id == v.id:
            f = g.resultados["Permanente"].esforcos[b.id]
            saida |= {round(s, 3): abs(f[k]) for s, k in zip(b.origem[0].intervalo, (4, 10))}
    return saida


@pytest.mark.parametrize("dfs,apoia", [(0.0, True), (0.10, True), (0.20, False), (0.50, False), (-0.20, False)])
def test_a_viga_em_outra_altura_nao_se_apoia(dfs, apoia):
    """O requadro (W 150) vai de 0 a −0,148 m. A viga de 0,148 m rebaixada de 0,20 passa por baixo dele e, a −0,20, por cima: balanço da V1, Q·0,92²/2."""
    p, e, _c, (v,) = _obra([(0.0, 1.5), (0.92, 1.5)])
    v.dfs = dfs
    s, r = _resolver(p, e)
    (_v0, m0), (v1, _m1) = _da_viga(s, r, v)
    if apoia:
        assert v1 == pytest.approx(Q * 0.95 / 2, rel=0.002) and m0 < 0.01
    else:
        assert v1 < 1e-6 and m0 == pytest.approx(Q * 0.92 ** 2 / 2, rel=0.002)


@pytest.mark.parametrize("modelo", ["IV", "VI"])
@pytest.mark.parametrize("pontos", [[(1.05, 1.5), (1.95, 1.5)], [(1.05, 1.5), (1.95, 1.7)], [(1.20, 1.5), (1.95, 1.5)], [(1.05, 1.3), (1.5, 1.7), (1.95, 1.3)]])
def test_a_planta_inteira_processa(pontos, modelo):
    """Pórtico, consistência e grelha com laje ao lado, nos dois modelos; a carga da viga chega às bases."""
    def base(e, p):
        s, r = _resolver(p, e)
        return sum(float(x[2]) for x in r.reacoes.values())
    p, e = _mezanino((0.0, 3.0, 6.0))
    _por(e, cj.PISO, [*CANTOS, *_abertura(0.4, 1.1, 1.0, 1.9), *_abertura(2.0, 1.1, 2.6, 1.9)], requadro=cj.SEMPRE)
    e.modelo_estrutural = modelo
    pav = _com_laje(e)
    v = el.Viga(nome="V9", pontos=pontos, perfil=W)
    pav.vigas.append(v)
    antes = base(e, p)
    v.cargas = [el.CargaAplicada("Permanente", Q)]
    assert base(e, p) - antes == pytest.approx(Q * sum(math.dist(a, b) for a, b in zip(pontos, pontos[1:])), rel=1e-4)
    assert not [x for x in validar(p) if x.severidade == ERRO and "V9" in x.mensagem]
    por = pdm.portico_resolvido(p, e, extras=False)
    assert pv.processar_pavimento(p, e, pav.id, portico=por).snapshot.barras


@pytest.mark.parametrize("com_portico", [True, False])
def test_na_grelha_duas_no_mesmo_ponto(com_portico):
    """Uma de cada lado da travessa: na grelha não passam momento uma à outra."""
    p, e, _c, vs = _obra([(0.0, 1.5), (0.95, 1.5)], [(1.5, 1.5), (0.95, 1.5)])
    pav = _com_laje(e)
    por = pdm.portico_resolvido(p, e, extras=False) if com_portico else None
    assert _momentos_na_grelha(p, e, pav, vs[0], por)[0.95] < 1e-6 and _momentos_na_grelha(p, e, pav, vs[1], por)[0.55] < 1e-6


@pytest.mark.parametrize("com_portico", [True, False])
def test_na_grelha_duas_em_v(com_portico):
    """Duas vigas em V, do mesmo ponto de uma travessa a dois pontos da outra: cada uma biapoiada, com Q·L/2 em cada ponta.
    No nó comum uma delas fica presa, e o giro da ponta dela, θ = Q·L³/(24·E·I), torce a outra, a 25 graus: no máximo θ·sen 25°·G·J/L, 0,2 N·m. Com o pórtico
    entra também a torção que o giro das travessas passa às vigas, de alguns N·m."""
    vao, i_x, j = math.dist((1.05, 1.5), (1.95, 1.3)), 635e-8, 1.72e-8              # W 150 × 13,0: m⁴ do catálogo
    torcao = Q * vao ** 3 / (24 * 2.0e8 * i_x) * math.sin(2 * math.atan2(0.2, 0.9)) * 7.7e7 * j / vao
    p, e = _mezanino((0.0, 3.0, 6.0))
    _por(e, cj.PISO, [*CANTOS, *_abertura(0.4, 1.1, 1.0, 1.9), *_abertura(2.0, 1.1, 2.6, 1.9)], requadro=cj.SEMPRE)
    pav = _com_laje(e)
    vs = [el.Viga(nome=f"V{n}", pontos=[(1.05, 1.5), (1.95, y)], perfil=W, cargas=[el.CargaAplicada("Permanente", Q)]) for n, y in ((9, 1.3), (10, 1.7))]
    pav.vigas += vs
    g = pv.resolver_grelha(p, e, pav.id, portico=pdm.portico_resolvido(p, e, extras=False) if com_portico else None)
    for v in vs:
        minhas = [g.resultados["Permanente"].esforcos[b.id] for b in g.snapshot.barras if b.tipo == "grelha_viga" and b.origem[0].elemento_id == v.id]
        assert len(minhas) == 1 and [abs(minhas[0][k]) for k in (2, 8)] == pytest.approx([Q * math.dist(*v.pontos) / 2] * 2, abs=0.01 if com_portico else torcao / vao)
        assert [minhas[0][k] for k in (3, 4, 9, 10)] == pytest.approx([0.0] * 4, abs=0.01 if com_portico else torcao)


@pytest.mark.parametrize("modelo", ["IV", "VI"])
@pytest.mark.parametrize("troca", [False, True])
@pytest.mark.parametrize("outra", [1.5, 1.3])
def test_na_grelha_uma_em_balanco_no_mesmo_ponto(outra, troca, modelo):
    """A V9, de 0,65 m, só se apoia na travessa: Q·0,65²/2 ali. A outra vai da V2 à travessa e fica biapoiada, ou também em balanço, de 0,35 m."""
    pontas = [[(0.30, 1.5), (0.95, 1.5)], [(outra, 1.5), (0.95, 1.5)]]
    p, e, _c, vs = _obra(*pontas[::-1 if troca else 1])
    a, b = vs[::-1] if troca else vs
    e.modelo_estrutural = modelo
    pav = _com_laje(e)
    for por in (None, pdm.portico_resolvido(p, e, extras=False)):
        assert _momentos_na_grelha(p, e, pav, a, por)[0.65] == pytest.approx(Q * 0.65 ** 2 / 2, rel=1e-6)
        assert _momentos_na_grelha(p, e, pav, b, por)[round(outra - 0.95, 3)] == pytest.approx(0.0 if outra == 1.5 else Q * 0.35 ** 2 / 2, abs=1e-6)


@pytest.mark.parametrize("fim", [(1.95, 1.5), (1.95, 1.7)])
@pytest.mark.parametrize("com_portico", [True, False])
def test_na_grelha_entre_dois_requadros(fim, com_portico):
    """Biapoiada na grelha da planta, reta ou de viés: a grelha não tem o requadro, e a viga ficava sem apoio nenhum. Momento nulo nas pontas."""
    p, e = _mezanino((0.0, 3.0, 6.0))
    _por(e, cj.PISO, [*CANTOS, *_abertura(0.4, 1.1, 1.0, 1.9), *_abertura(2.0, 1.1, 2.6, 1.9)], requadro=cj.SEMPRE)
    v = el.Viga(nome="V9", pontos=[(1.05, 1.5), fim], perfil=W, cargas=[el.CargaAplicada("Permanente", Q)])
    pav = _com_laje(e)
    pav.vigas.append(v)
    m = _momentos_na_grelha(p, e, pav, v, pdm.portico_resolvido(p, e, extras=False) if com_portico else None)
    assert len(m) >= 2 and all(x < 1e-6 for x in m.values())
    s = pv.resolver_grelha(p, e, pav.id).snapshot
    apoios = [x for x in s.vinculos if x.origem[0].elemento_id == v.id]
    assert len(apoios) == 2 and sum(bool(x.molas) for x in apoios) == 1              # só uma das pontas segura a torção


def test_na_grelha_em_balanco_e_com_outra_viga():
    p, e, _c, (v,) = _obra([(0.30, 1.5), (0.95, 1.5)])
    pav = _com_laje(e)
    m = _momentos_na_grelha(p, e, pav, v, pdm.portico_resolvido(p, e, extras=False))
    assert m[0.65] == pytest.approx(Q * 0.65 ** 2 / 2, rel=1e-6) and m[0.0] < 1e-9
    # da V1 ao requadro: a reação dele é do apoio, e a viga não pende da V1
    p, e, _c, (v,) = _obra([(0.0, 1.5), (0.95, 1.5)])
    pav = _com_laje(e)
    m = _momentos_na_grelha(p, e, pav, v)
    assert m[0.95] < 1e-9 and m[0.0] < Q * 0.95 ** 2 / 8 * 1.001


# --- D-4439: a peça sem dois apoios -------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("fixacao", [cj.EM_CIMA, cj.COM_PLACA])
@pytest.mark.parametrize("forma", ["triângulo", "hexágono", "losango com a junta das peças no canto"])
def test_a_abertura_de_vies_com_guarda_corpo_nao_perde_carga(forma, fixacao):
    """O total nas vigas é a sobrecarga vezes a área das peças do piso, medida nas chapas."""
    from shapely.geometry import Polygon
    _p, e, c = _piso(FORMAS[forma], variavel=4.0)
    _gc(e, c, fixacao=fixacao)
    area = sum(Polygon(x.contorno).area for x in _pecas(e, _atual(e, c)).values())
    assert pc.sem_apoio(e) == []
    assert sum(x.variavel * math.dist(x.a, x.b) for x in pc.cargas(e)) == pytest.approx(4.0 * area, rel=1e-6)
