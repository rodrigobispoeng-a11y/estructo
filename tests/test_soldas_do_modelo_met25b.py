"""MET.25b: a resistência das soldas lançadas no modelo (NBR 8800:2024, 6.2.5), com as contas à mão.

Método elástico vetorial (Salmon, Johnson e Malhas, «Steel Structures», 5ª ed., 5.18). Balanço da MET.29: barra W 310 × 38,7 (d 310, bf 165, tw 5,8,
tf 9,7 mm) de 2 m na mesa de um pilar HP 250 × 62,0 (h 246, bf 256, tf 10,7 mm).
"""
from __future__ import annotations

import math

import numpy as np
import pytest
from test_ligacoes_do_projeto_met29 import _balanco, galpao
from test_vistas_de_trabalho_met20c import HP, W

from estructo.aco import cordoes as cd
from estructo.aco.materiais import aco
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

A36 = aco("ASTM A36")
FACE = 0.123                                                              # m, do eixo do pilar à face da mesa


def _ret(nome, origem, u, v, largura, altura, t, posicao=ps.CENTRADA, **mais):
    a, b = largura / 2, altura / 2
    return ps.ChapaMetalica(nome, origem=origem, u=u, v=v, contorno=[(-a, -b), (a, -b), (a, b), (-a, b)], espessura=t, posicao=posicao, **mais)


def _console(t=10.0):
    """Chapa em pé de 200 mm soldada pela borda numa chapa de 12,5 mm no plano x = 0."""
    fundo = _ret("F", (0.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 0.4, 0.6, 12.5, ps.ATRAS)
    em_pe = _ret("C", (0.1, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.2, 0.2, t)
    return pa.da_chapa(fundo), pa.da_chapa(em_pe)


# --- os cordões ---------------------------------------------------------------------------------------------------------
def test_console_de_chapa_com_carga_excentrica():
    [g] = cd.grupos(*_console(), ps.DOIS_LADOS)
    assert g.da_chapa and len(g.cordoes) == 2 and g.comprimento == pytest.approx(0.4)
    assert g.centro == pytest.approx([0.0, 0.0, 0.0], abs=1e-9)
    # 60 kN para baixo a 100 mm: corte 60/0,4 = 150 kN/m; flexão 6/(2·0,2²/6) = 450 kN/m; resultante 474,34 kN/m
    lista, _k = cd.verificar(g, ps.FILETE, 6.0, "E70XX", (A36, A36), [[0.0, 0.0, -60.0]], [[0.0, 6.0, 0.0]])
    c = {x.titulo: x for x in lista}
    solda = c["Metal da solda"]
    assert solda.sd == pytest.approx(math.hypot(150, 450)) and solda.rd == pytest.approx(0.6 * 485 * 6 / math.sqrt(2) / 1.35)      # 914,5
    # na chapa de 10 mm cada cordão tem 5 mm: tração 450 e corte 150/0,6 contra 250/1,10 = 227,3 MPa
    chapa = c["Chapa junto da solda"]
    assert chapa.sd == pytest.approx(math.hypot(450, 250)) and chapa.rd == pytest.approx(5 * 250 / 1.1)
    # atrás do cordão, a chapa de 12,5 mm ao corte: 0,6·250·12,5/1,10 = 1704,5 kN/m
    assert min(x.rd for x in lista if x.titulo.startswith("Peça atrás")) == pytest.approx(0.6 * 250 * 12.5 / 1.1)


def test_contorno_soma_as_pontas_e_um_lado_leva_um_cordao():
    [g] = cd.grupos(*_console(), ps.CONTORNO)
    assert g.comprimento == pytest.approx(0.42)
    [g] = cd.grupos(*_console(), ps.UM_LADO)
    assert g.comprimento == pytest.approx(0.2) and g.cordoes[0].parede == pytest.approx(10.0)
    # 20 kN de lado em cima do cordão único: 100 kN/m; o momento em volta do próprio cordão só encontra a garganta: 6·0,05/(0,2·a)
    a = 0.006 / math.sqrt(2)
    lista, _k = cd.verificar(g, ps.FILETE, 6.0, "E70XX", (A36, A36), [[20.0, 0.0, 0.0]], [[0.0, 0.0, 0.05]])
    assert next(c for c in lista if c.titulo == "Metal da solda").sd == pytest.approx(100 + 6 * 0.05 / (0.2 * a))


def test_torcao_no_plano_dos_cordoes():
    # sobreposta 150 × 100 com o contorno soldado: J polar pela fórmula dos quatro lados, (b + d)³/6
    a = _ret("A", (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), 0.5, 0.5, 12.5, ps.ATRAS)
    b = _ret("B", (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), 0.15, 0.10, 9.5, ps.FRENTE)
    [g] = cd.grupos(pa.da_chapa(a), pa.da_chapa(b), ps.CONTORNO)
    assert not g.da_chapa and all(c.sobreposta for c in g.cordoes)
    J = (0.15 + 0.10) ** 3 / 6
    assert g.inercia()[2, 2] == pytest.approx(J)
    f = g.forcas(np.zeros((1, 3)), np.array([[0.0, 0.0, 3.0]]), 0.004)
    assert np.linalg.norm(f, axis=2).max() == pytest.approx(3.0 * math.hypot(0.075, 0.05) / J)
    assert len(cd.grupos(pa.da_chapa(a), pa.da_chapa(b), ps.DOIS_LADOS)) == 2               # os dois pares de lados: vale o pior


def test_filete_comprido():
    assert [cd.fator_do_comprido(L, 5.0) for L in (400, 500, 1000, 1500, 3000)] == pytest.approx([1.0, 1.0, 0.8, 0.6, 0.6])


def test_borda_faceada_nao_recebe_filete():
    # duas chapas de topo a topo com a mesma largura: nenhum canto
    a = _ret("A", (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), 0.2, 0.2, 10.0)
    b = _ret("B", (0.2, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), 0.2, 0.2, 10.0)
    with pytest.raises(cd.SemConta, match="canto"):
        cd.grupos(pa.da_chapa(a), pa.da_chapa(b), ps.CONTORNO)


# --- no modelo, com o pórtico -------------------------------------------------------------------------------------------
def _soldar(g, principal, secundaria, **v):
    s = ps.SoldaMetalica(ps.proximo_nome(g.e, "soldas_metalicas"), principal=principal, secundarias=[secundaria], **v)
    g.e.soldas_metalicas.append(s)
    return s


def _no_portico(g):
    return sm.Verificador(g.projeto, g.e, lp.Esforcos(g.projeto, g.e, portico_resolvido(g.projeto, g.e, "teste", extras=False)))


def _face(g, esforcos_lugares):
    """V (para baixo, positivo) e M da combinação que governa, na face do pilar, já conferidos à mão na MET.29."""
    esforcos, lugares = esforcos_lugares
    d = esforcos.no_lugar(next(x for x in lugares.values() if len(x.pecas) == 2)).valores
    k = int(d[:, 2].argmin())
    return -d[k, 2], abs(d[k, 4])


def _raio(d, b, tw, tf, area):
    """m, o raio entre alma e mesa que fecha a área da tabela: A = 2·b·tf + (d − 2·tf)·tw + (4 − π)·r²."""
    return math.sqrt((area - 2 * b * tf - (d - 2 * tf) * tw) / (4 - math.pi))


R_HP = _raio(0.246, 0.256, 0.0105, 0.0107, 79.6e-4)          # 12,0 mm


def _linhas_do_w():
    """(L, I) dos cordões em todo o contorno do W 310 × 38,7, em m e m³: mesas por fora, por dentro e pontas, a alma dos dois lados e os quatro
    raios (o quarto de volta de centro em z0: ∫(z0 + r·sen θ)²·r·dθ)."""
    d, b, tw, tf = 0.310, 0.165, 0.0058, 0.0097
    r = _raio(d, b, tw, tf, 49.7e-4)                         # 9,9 mm
    h = d - 2 * tf
    dentro, alma, z0 = b - tw - 2 * r, h - 2 * r, h / 2 - r
    L = 2 * b + 2 * dentro + 4 * tf + 2 * alma + 2 * math.pi * r
    inercia = 2 * b * (d / 2) ** 2 + 2 * dentro * (h / 2) ** 2 + 4 * (tf ** 3 / 12 + tf * ((d - tf) / 2) ** 2) + 2 * alma ** 3 / 12 + \
        4 * r * (z0 ** 2 * math.pi / 2 + 2 * z0 * r + r ** 2 * math.pi / 4)
    return L, inercia


def test_barra_em_balanco_soldada_no_pilar():
    g, b, *lidos = _balanco(1.0)
    _soldar(g, g.e.pilares[0].id, b.id, perna=6.0)
    [v] = _no_portico(g).todas_as_soldas()
    V, M = _face(g, lidos)
    L, inercia = _linhas_do_w()
    assert v.comprimento == pytest.approx(1000 * L, rel=1e-3)
    solda = next(c for c in v.conferencias if c.titulo == "Metal da solda")
    # a mesa de cima: corte em todo o comprimento e a flexão na fibra de fora
    assert solda.sd == pytest.approx(math.hypot(V / L, M * 0.155 / inercia), rel=0.01)
    assert v.situacao == sm.ATENDE and v.caso
    assert not any(c.titulo.startswith("Chapa junto") for c in v.conferencias)         # a parede do perfil se verifica com a barra


def _com_chapa_de_topo(ligar: bool):
    """A barra encurtada com uma chapa de topo de 12,5 mm entre ela e o pilar."""
    g, b, *lidos = _balanco(1.0)
    b.inicio = (FACE + 0.0125, 0.0, 3.5)
    c = _ret("CT", (FACE, 0.0, 3.5), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 0.20, 0.36, 12.5, ps.FRENTE)
    g.e.chapas_metalicas.append(c)
    _soldar(g, b.id, c.id, perna=6.0)
    if ligar:
        g.e.parafusos_metalicos.append(ps.ParafusosMetalicos(lugares=[(FACE, y, 3.5 + z) for y in (-0.06, 0.06) for z in (-0.1, 0.1)], direcao=(-1.0, 0.0, 0.0)))
    return g, b, c, lidos


def test_chapa_de_topo_leva_a_ponta_da_barra():
    g, b, c, _lidos = _com_chapa_de_topo(True)
    v = _verificador_falso(g, {(b.id): ([10.0, 0.0, -40.0], [0.0, 30.0, 0.0])})
    pontas, _aviso = v._quem_passa(*v.das_soldas[(g.e.soldas_metalicas[0].id, c.id)][0][:4])
    assert [no[0] for no in pontas] == [b.id]
    [x] = v.todas_as_soldas()
    L, inercia = _linhas_do_w()
    solda = next(q for q in x.conferencias if q.titulo == "Metal da solda")
    assert solda.sd == pytest.approx(math.hypot(40 / L, 10 / L + 30 * 0.155 / inercia), rel=1e-3)


def _verificador_falso(g, pontas, rotulada: bool = False):
    """Os esforços dados, em vez dos do pórtico: {barra: (força, momento) do resto dela, nos eixos do edifício, na ponta}."""
    class Falsos:
        @staticmethod
        def posicoes(_encontro):
            return ()

        @staticmethod
        def _na_ponta(p, casos=()):
            if p.peca not in pontas:
                return None
            F, M = pontas[p.peca]
            eixos = np.array([p.X, p.Y, p.Z])
            return ["ELU 1"], np.concatenate([eixos @ np.array(F), eixos @ np.array(M)])[None], rotulada
    return sm.Verificador(g.projeto, g.e, Falsos())


def _chapa_simples(rotulada: bool = True, dois: bool = False):
    """Uma chapa em pé soldada no pilar e parafusada na alma da barra, que para a 10 mm da face; os parafusos a 60 mm da face."""
    g, b, *_ = _balanco(1.0)
    p1 = g.e.pilares[0].id
    b.inicio = (FACE + 0.010, 0.0, 3.5)
    c = _ret("CS", (FACE + 0.055, 0.0029, 3.5), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.11, 0.21, 9.5, ps.ATRAS)
    assert c.normal == (0.0, -1.0, 0.0)
    g.e.chapas_metalicas.append(c)
    _soldar(g, p1, c.id, lados=ps.DOIS_LADOS, perna=6.0)
    g.e.parafusos_metalicos.append(ps.ParafusosMetalicos(lugares=[(FACE + 0.06, 0.0, 3.5 + z) for z in (-0.07, 0.0, 0.07)], direcao=(0.0, 1.0, 0.0)))
    if dois:
        _soldar(g, b.id, c.id)
    return g, b, c, _verificador_falso(g, {b.id: ([0.0, 0.0, -50.0], [0.0, 0.0, 0.0])}, rotulada)


def test_chapa_simples_leva_a_reacao_na_linha_dos_parafusos():
    _g, _b, _c, v = _chapa_simples()
    [x] = v.todas_as_soldas()
    solda = next(q for q in x.conferencias if q.titulo == "Metal da solda")
    # 50 kN a 60 mm: corte 50/0,42 e flexão 3/(2·0,21²/6). A barra chega fora do meio da chapa, 2,9 + 4,75 = 7,65 mm de lado: torção em volta de z,
    # 0,3825 kN·m não há (a força é vertical), e em volta de x os dois cordões a ±4,75 mm levam 50·0,00765 com J = 2·(0,21³/12 + 0,21·0,00475²)
    corte, flexao = 50 / 0.42, 3.0 / (2 * 0.21 ** 2 / 6)
    J = 2 * (0.21 ** 3 / 12 + 0.21 * 0.00475 ** 2)
    m = 50 * 0.00765 / J
    esperado = max(math.sqrt(flexao ** 2 + (m * 0.105) ** 2 + (corte + s * m * 0.00475) ** 2) for s in (1, -1))
    assert solda.sd == pytest.approx(esperado, rel=0.01)
    assert x.caso == "ELU 1" and x.situacao == sm.ATENDE


def test_dois_caminhos_nao_tem_esforco_pela_estatica():
    # um enrijecedor soldado no pilar e na barra: a chapa entre os dois fica sem esforço, com a resistência do cordão à vista
    g, b, *_ = _balanco(1.0)
    p1 = g.e.pilares[0].id
    b.inicio = (FACE, 0.0, 3.5)
    c = _ret("MI", (FACE + 0.05, 0.0, 3.5 + 0.155 + 0.05), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.1, 0.1, 9.5)
    g.e.chapas_metalicas.append(c)
    direta = _soldar(g, p1, b.id, perna=6.0)
    no_pilar, na_barra = _soldar(g, p1, c.id, perna=6.0), _soldar(g, b.id, c.id, perna=6.0)
    v = _verificador_falso(g, {b.id: ([0.0, 0.0, -50.0], [0.0, 20.0, 0.0])})
    por = {x.solda_id: x for x in v.todas_as_soldas()}
    assert por[direta.id].avisos == (sm.FORCA_INTEIRA,) and por[direta.id].caso
    for s in (no_pilar, na_barra):
        assert (por[s.id].situacao, por[s.id].motivo) == (sm.SEM_ESFORCO, sm.OUTRO_CAMINHO)
    # 2 × (100 + 9,5) mm de filete de 6: 0,6·485·4,243/1,35 = 914,5 N/mm
    assert por[no_pilar.id].resistencia == pytest.approx(0.219 * 914.5, rel=1e-3)


def test_o_que_nao_se_verifica_diz_por_que():
    g, b, *_ = _balanco(1.0)
    p1 = g.e.pilares[0].id
    solta = _ret("C1", (FACE + 0.05, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.1, 0.1, 9.5)
    longe = _ret("C2", (3.0, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.1, 0.1, 9.5)
    g.e.chapas_metalicas += [solta, longe]
    ids = [_soldar(g, p1, solta.id, perna=3.0).id, _soldar(g, p1, longe.id).id, _soldar(g, p1, b.id, tipo=ps.PARCIAL).id]
    por = {x.solda_id: x for x in _verificador_falso(g, {}).todas_as_soldas()}
    assert por[ids[0]].situacao == sm.NAO_ATENDE and not por[ids[0]].conferencias[-1].ok           # perna de 3 mm em paredes de 9,5 mm
    assert "encostam" in por[ids[1]].motivo and "garganta" in por[ids[2]].motivo
    sem = sm.verificar(g.projeto, g.e)
    assert {x.motivo for x in sem} == {sm.SEM_PORTICO, por[ids[1]].motivo, por[ids[2]].motivo}
    assert sm.resumo(sem) == "1 não atende, 2 não verificadas"


def test_penetracao_total_da_barra_vale_a_barra():
    g, b, *_ = _balanco(1.0)
    _soldar(g, g.e.pilares[0].id, b.id, tipo=ps.TOTAL)
    [x] = _verificador_falso(g, {b.id: ([0.0, 0.0, -50.0], [0.0, 20.0, 0.0])}).todas_as_soldas()
    # só a mesa do pilar ao corte, 10,7 mm atrás do cordão: 0,6·345·10,7/1,10
    assert {c.titulo for c in x.conferencias} == {"Peça atrás da solda, ao corte"} and x.situacao == sm.ATENDE


def test_viga_do_pavimento_nos_dois_pilares():
    """A viga contínua soldada no pilar do meio tem dois trechos, um de cada lado: vale o pior."""
    g = galpao()
    viga = g.e.pavimentos[1].vigas[0]
    _soldar(g, g.e.pilares[1].id, viga.id, perna=6.0)
    v = _no_portico(g)
    assert len(v.das_soldas[(g.e.soldas_metalicas[0].id, viga.id)]) == 2
    [x] = v.todas_as_soldas()
    assert x.situacao in (sm.ATENDE, sm.SEM_ESFORCO) and x.comprimento == pytest.approx(1000 * _linhas_do_w()[0], rel=1e-3)


def test_barra_rotulada_nao_passa_momento():
    g = galpao()
    g.e.pavimentos[1].vigas = []
    b = bm.BarraMetalica("B1", inicio=(0.0, 0.0, 3.5), fim=(6.0, 0.0, 3.5), perfil=W, funcao="Viga de cobertura", carga_permanente=10.0,
                         articulada_inicio=True, articulada_fim=True)
    g.e.barras_metalicas.append(b)
    _soldar(g, g.e.pilares[0].id, b.id, perna=6.0)
    v = _no_portico(g)
    [x] = v.todas_as_soldas()
    x_ = lp.lugares(g.e)
    V = -v.esforcos.no_lugar(next(q for q in x_ if q.pecas == (b.id, g.e.pilares[0].id))).valores[:, 2].min()
    assert next(c for c in x.conferencias if c.titulo == "Metal da solda").sd == pytest.approx(V / _linhas_do_w()[0], rel=0.02)


def test_ponta_do_perfil_com_raios_nao_e_redonda():
    """MET.33: com os raios, a seção I tem mais de 12 lados. «Dois lados» deixa só as pontas das mesas sem solda, e a de um lado não se lê."""
    g, b, *_ = _balanco(1.0)
    s = _soldar(g, g.e.pilares[0].id, b.id, perna=6.0, lados=ps.DOIS_LADOS)
    [x] = sm.verificar(g.projeto, g.e)
    assert x.comprimento == pytest.approx(1000 * (_linhas_do_w()[0] - 4 * 0.0097), rel=1e-3)
    s.lados = ps.UM_LADO
    assert "borda de uma chapa" in sm.verificar(g.projeto, g.e)[0].motivo


def test_barra_de_altura_variavel_soldada_no_pilar():
    """AS.4: lançada até o eixo do pilar, ela é cortada na face dele, com a altura que tem ali."""
    from estructo.geometria.pecas_de_aco import PrismaDeAco
    def ret(b, h):
        return (-b / 2, -h / 2), (b / 2, -h / 2), (b / 2, h / 2), (-b / 2, h / 2)
    p = PrismaDeAco("p", np.zeros(3), np.eye(3), ret(0.10, 0.40), 0.0, 4.0, nome="VS", secao1=ret(0.10, 0.20))
    q = PrismaDeAco("q", np.array([0.0, 0.0, -2.0]), np.array([[0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [1.0, 0.0, 0.0]]), ret(0.30, 0.20), 0.0, 4.0, nome="HP")
    c = cd.aparado(p, q)
    face = 0.30 / 2                                          # a face do pilar, que tem 30 cm nesta direção
    assert c.s0 == pytest.approx(face) and np.ptp([v[1] for v in c.secao]) == pytest.approx(0.40 - 0.20 * face / 4.0)
    assert c.secao1 == p.secao1 and c.s1 == p.s1


def test_dupla_cantoneira_conta_a_forca_uma_vez():
    """As duas cantoneiras são uma barra só no pórtico: as duas são a mesma peça no caminho das forças."""
    g, b, *_ = _balanco(1.0)
    b.perfil = next(n for n, p in pf.catalogo().items() if len(pf.contornos(p)) == 2)
    v = _verificador_falso(g, {})
    assert len(v.prismas[b.id]) == 2
    assert {v._no(b.id, k, b.inicio) for k in (0, 1)} == {(b.id, 0, 0)}


# --- a tela ---------------------------------------------------------------------------------------------------------------
@pytest.fixture
def ligado():
    """O galpão com base, chapa de topo e chapa de nó feitas pelas macros."""
    from test_macros_de_ligacao_met28 import fazer
    from test_macros_de_ligacao_met28 import galpao as com_macros

    from estructo.modelo import ligacoes_modelo as lgm
    g = com_macros()
    for q in g.e.pilares:
        q.angulo = math.pi / 2
    for tipo, pecas in ((lgm.BASE, (g.p1,)), (lgm.TOPO, (g.v1, g.p1)), (lgm.NO, (g.d1, g.p1)), (lgm.ENRIJECEDORES, (g.p2,))):
        fazer(g, tipo, *pecas)
    return g


def test_a_aba_soldas_mostra_a_resistencia(ligado, qtbot, monkeypatch):
    from estructo import execucao_global as eg
    from estructo.aco import conjuntos_soldados as cs
    from estructo_ui.janelas.pecas_soldadas import JanelaPecasEConjuntos
    monkeypatch.setattr(eg, "_PORTICOS", type(eg._PORTICOS)())
    aviso = cs.AVISO_DAS_SOLDAS[1:]
    j = JanelaPecasEConjuntos(ligado.projeto, ligado.e, ligado.h.executar)
    qtbot.addWidget(j)
    j.abas.setCurrentIndex(1)
    assert j.verificadas is None and "não verificada" in j.nota.text() and aviso in j.avisos.text()      # sem o pórtico não calcula sozinha
    assert j.verificar() and aviso not in j.avisos.text()
    textos = [j.tabela.item(r, 5).text() for r in range(j.tabela.rowCount())]
    assert all(textos) and any(t.startswith("Atende (") for t in textos) and "Sem esforço" in textos
    j.tabela.selectRow(next(r for r, t in enumerate(textos) if t.startswith("Atende (")))
    assert j.conta.item(0, 1).text() == "Metal da solda" and j.conta.item(0, 3).text().endswith("tf/m")
    outra = JanelaPecasEConjuntos(ligado.projeto, ligado.e, ligado.h.executar)
    qtbot.addWidget(outra)
    outra.abas.setCurrentIndex(1)                                            # com o pórtico na memória, já abre verificada
    assert outra.verificadas is not None


# --- o símbolo nas vistas da folha ------------------------------------------------------------------------------------------
def test_cada_marca_soldada_tem_um_simbolo_na_folha(ligado):
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.aplicacoes import metalica_editor as me
    from estructo.aplicacoes.metalica_folha import N_SOLDA
    from estructo.desenho import comandos_documento as cd
    vistos = 0
    for d in md.documentos(ligado.e, ligado.projeto.criterios)[0]:
        if not (soldadas := {q["marca"]: q["solda"] for q in me.pecas(d) if q["solda"]}):
            continue
        vistos += 1
        simbolos = [o for o in d.objetos if o.anotacao is not None and o.anotacao.tipo == "Solda"]
        assert len(simbolos) == len(soldadas) and all(o.nivel == N_SOLDA for o in simbolos), d.nome
        assert all(o.id in d.aplicacao["objetos"] for o in simbolos)          # da folha: o «Refazer do modelo» os troca pelos de agora
        assert not any("SOLDA DE" in (o.anotacao.texto or "") for o in d.objetos if o.anotacao is not None)       # a nota não repete o símbolo
        mm = d.escala / 1000
        nos_cortes = d.aplicacao.get("soldas_dos_cortes", {})                 # MET.37: a solda de topo no perfil aparece no corte
        for marca, i in nos_cortes.items():
            [o] = [o for o in simbolos if o.id == i]
            assert {**soldadas[marca], "cauda": ""} == {**o.anotacao.conteudo, "cauda": ""}
            x, y = o.anotacao.pontos[0]
            assert any(c[0] <= x <= c[2] and c[1] <= y <= c[3] for c in (v["caixa"] for v in d.aplicacao["vistas"] if not v["eixo"]))
        with pytest.raises(cd.ComandoRecusado, match="já têm o símbolo"):    # e o editor não a repete na vista
            me.marcar_todas(d, com_solda=True)
        for o in (o for o in simbolos if o.id not in nos_cortes.values()):   # a ponta está na peça que o símbolo diz
            x, y = o.anotacao.pontos[0]
            assert any(q["caixa"][0] - 5 * mm <= x <= q["caixa"][2] + 5 * mm and q["caixa"][1] - 5 * mm <= y <= q["caixa"][3] + 5 * mm
                       and {**q["solda"], "cauda": ""} == {**o.anotacao.conteudo, "cauda": ""} for q in d.aplicacao["pecas_no_desenho"] if q.get("solda"))
    assert vistos > 3


def test_chumbador_em_mm_nao_derruba_a_folha():
    from estructo.aco.fabricacao import polegadas
    assert polegadas("430 mm") == 430.0 and polegadas('3 1/2"') == pytest.approx(88.9)


# --- o IFC ----------------------------------------------------------------------------------------------------------------
def test_o_conjunto_vai_inteiro_no_ifc(ligado, tmp_path, monkeypatch):
    ifcopenshell = pytest.importorskip("ifcopenshell")
    from ifcopenshell.util.placement import get_local_placement

    from estructo.aco import fabricacao as fb
    from estructo.bim import exportar_ifc as xi
    e, com, sem = ligado.e, tmp_path / "com.ifc", tmp_path / "sem.ifc"
    n = xi.exportar_edificio(e, com, ligado.projeto)
    monkeypatch.setattr(xi, "conjuntos_do_edificio", lambda *_: [])
    assert xi.exportar_edificio(e, sem, ligado.projeto) == n
    m, antes = ifcopenshell.open(str(com)), ifcopenshell.open(str(sem))
    esperados = {i: marca for marca, js in fb.fabricacao(e, ligado.projeto.criterios).conjuntos.items() for ids in js for i in ids}
    do_modelo = ps.conjuntos(e)
    feitos = m.by_type("IfcElementAssembly")
    assert len(feitos) == len(do_modelo) > 1
    no_andar = {x.id() for r in m.by_type("IfcRelContainedInSpatialStructure") for x in r.RelatedElements}
    for a in feitos:
        partes = a.IsDecomposedBy[0].RelatedObjects
        ids = {x.Tag for x in partes}
        assert ids in [set(c.ids) for c in do_modelo] and {a.Name} == {esperados[i] for i in ids}
        assert a.id() in no_andar and not any(x.id() in no_andar for x in partes)       # a peça está no conjunto, e só nele
        assert a.AssemblyPlace == "FACTORY"
        for x in partes:                                                     # e não sai do lugar
            assert x.ObjectPlacement.PlacementRelTo == a.ObjectPlacement
            assert get_local_placement(x.ObjectPlacement) == pytest.approx(get_local_placement(antes.by_guid(x.GlobalId).ObjectPlacement))


# --- MET.25c: o enrijecedor na mesa da viga ---------------------------------------------------------------------------------
def _enrijecido(mz: float = 0.0):
    """A barra soldada na mesa do pilar e um par de enrijecedores de 9,5 mm entre as mesas do pilar, na altura da mesa de cima dela."""
    g, b, *_ = _balanco(1.0)
    p1 = g.e.pilares[0].id
    b.inicio = (FACE, 0.0, 3.5)
    _soldar(g, p1, b.id, perna=8.0)
    z = 3.5 + (0.310 - 0.0097) / 2 + mz
    pilar = pf.perfil(HP)
    largura, altura = 0.110, (pilar.h - 2 * pilar.tf) / 1000
    chapas = [_ret(f"E{k}", (0.0, k * (pilar.tw / 2000 + largura / 2), z), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), largura, altura, 9.5) for k in (1, -1)]
    g.e.chapas_metalicas += chapas
    s = ps.SoldaMetalica("SE", principal=p1, secundarias=[c.id for c in chapas], perna=6.0, lados=ps.CONTORNO)
    g.e.soldas_metalicas.append(s)
    return g, b, s, altura


def _do_par(g, b, s, momento: float, normal: float = 20.0):
    return [x for x in _verificador_falso(g, {b.id: ([normal, 0.0, -50.0], [0.0, momento, 0.0])}).todas_as_soldas() if x.solda_id == s.id]


# HP 250 × 62,0 de fy 345, com k = 10,7 + 12,0 = 22,7 mm, e a mesa de 9,7 mm da viga: 5.7.2, 5.7.3 e 5.7.4 à mão
FLEXAO = 6.25 * 10.7 ** 2 * 345 / 1.1 / 1000                                                                         # 224,4 kN
ESCOAMENTO = 1.10 * (5 * (10.7 + 1000 * R_HP) + 9.7) * 345 * 10.5 / 1.1 / 1000                                       # 446,3 kN
ENRUGAMENTO = 0.66 * 10.5 ** 2 / 1.1 * (1 + 3 * 9.7 / 246 * (10.5 / 10.7) ** 1.5) * math.sqrt(200e3 * 345 * 10.7 / 10.5) / 1000      # 618,6 kN


def test_enrijecedor_leva_o_que_passa_do_pilar():
    g, b, s, altura = _enrijecido()
    feitas = _do_par(g, b, s, 120.0)
    # mesa de cima tracionada: 120/0,3003 + 20/2 = 409,6 kN. O pilar leva 224,4 (flexão da mesa); o resto, 185,2, metade em cada chapa. O cordão
    # da mesa tem os dois lados de 110 mm menos o raio do pilar e o da ponta livre de 9,5 mm; os da alma, dois lados de `altura` menos dois raios
    mesa = (120 / 0.3003 + 10.0 - FLEXAO) / 2
    L = 2 * (0.110 - R_HP) + 0.0095
    assert pytest.approx((224.4, 446.3, 618.6), abs=0.3) == (FLEXAO, ESCOAMENTO, ENRUGAMENTO)
    assert len(feitas) == 2 and mesa / (2 * (altura - 2 * R_HP)) < mesa / L          # governa o da mesa
    for x in feitas:
        solda = next(c for c in x.conferencias if c.titulo == "Metal da solda")
        assert solda.sd == pytest.approx(mesa / L, rel=1e-3)
        assert solda.rd == pytest.approx(0.6 * 485 * 6 / math.sqrt(2) / 1.35) and x.situacao == sm.ATENDE and x.caso == "ELU 1"
        assert x.avisos[-1] == f"{sm.DESCONTADA} (flexão local da mesa, 5.7.2)"
        assert [p.valor for p in solda.passos[:2]] == pytest.approx([120 / 0.3003 + 10.0, FLEXAO], rel=1e-3)


def test_pilar_que_resiste_sozinho_dispensa_o_enrijecedor():
    g, b, s, _altura = _enrijecido()
    feitas = _do_par(g, b, s, 60.0)                                                  # 60/0,3003 + 10 = 209,8 kN < 224,4
    assert {(x.situacao, x.motivo) for x in feitas} == {(sm.SEM_ESFORCO, sm.DISPENSADO)}


def test_mesa_comprimida_desconta_o_escoamento_da_alma():
    g, b, s, _altura = _enrijecido()
    x = _do_par(g, b, s, -180.0, 0.0)[0]                                             # 180/0,3003 = 599,4 kN, acima do escoamento e abaixo do enrugamento
    solda = next(c for c in x.conferencias if c.titulo == "Metal da solda")
    assert solda.sd == pytest.approx((180 / 0.3003 - ESCOAMENTO) / 2 / (2 * (0.110 - R_HP) + 0.0095), rel=2e-3)
    assert "escoamento local da alma, 5.7.3" in x.avisos[-1]


def test_sem_solda_direta_so_a_compressao_se_desconta():
    """Com uma chapa de topo parafusada, a mesa tracionada não chega numa linha à do pilar: a 5.7.2 não vale."""
    g, b, s, _altura = _enrijecido()
    g.e.soldas_metalicas = [s]
    b.inicio = (FACE + 0.0125, 0.0, 3.5)
    c = _ret("CT", (FACE, 0.0, 3.5), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 0.20, 0.36, 12.5, ps.FRENTE)
    g.e.chapas_metalicas.append(c)
    _soldar(g, b.id, c.id, perna=6.0)
    g.e.parafusos_metalicos.append(ps.ParafusosMetalicos(lugares=[(FACE, y, 3.5 + z) for y in (-0.06, 0.06) for z in (-0.1, 0.1)], direcao=(-1.0, 0.0, 0.0)))
    x = _do_par(g, b, s, 60.0)[0]
    solda = next(q for q in x.conferencias if q.titulo == "Metal da solda")
    # a força de 50 kN a 12,5 mm da face, entre o centro dos cordões da chapa e a ponta da barra, não muda o momento: os dois são o mesmo ponto
    assert solda.sd == pytest.approx((60 / 0.3003 + 10.0) / 2 / (2 * (0.110 - R_HP) + 0.0095), rel=0.02)
    assert x.avisos[-1] == f"{sm.DA_MESA}: {sm.SEM_SOLDA_DIRETA}"
    assert _do_par(g, b, s, -60.0)[0].motivo == sm.DISPENSADO


def test_viga_de_altura_variavel_no_enrijecedor():
    """A altura que vale é a da ponta soldada, 300 mm, e não a maior, 600: o braço é 300 − 12,5 = 287,5 mm."""
    g, b, s, _altura = _enrijecido()
    b.perfil = pf.nome_variavel(300, 600, 200, 8, 12.5)
    x = _do_par(g, b, s, 120.0, 0.0)[0]
    solda = next(c for c in x.conferencias if c.titulo == "Metal da solda")
    assert solda.passos[0].valor == pytest.approx(120 / 0.2875, rel=1e-3)
    assert solda.sd == pytest.approx((120 / 0.2875 - FLEXAO) / 2 / (2 * (0.110 - R_HP) + 0.0095), rel=2e-3)
    b.perfil = pf.nome_variavel(600, 300, 200, 8, 12.5)                              # a mesa sobe 150 mm e deixa o enrijecedor longe dela
    assert {y.motivo for y in _do_par(g, b, s, 120.0, 0.0)} == {sm.NADA_PRESO}


def _segunda_viga(g, soldada: bool = True):
    """Outra barra igual, do lado de lá do pilar."""
    c = bm.BarraMetalica("B2", inicio=(-FACE, 0.0, 3.5), fim=(-2.0, 0.0, 3.5), perfil=W, funcao="Viga de cobertura", carga_permanente=10.0)
    g.e.barras_metalicas.append(c)
    if soldada:
        _soldar(g, g.e.pilares[0].id, c.id, perna=8.0)
    return c


def _dos_dois_lados(g, s, momentos):
    v = _verificador_falso(g, {i: ([0.0, 0.0, -50.0], [0.0, m, 0.0]) for i, m in momentos.items()})
    return [x for x in v.todas_as_soldas() if x.solda_id == s.id]


def test_vigas_iguais_dos_dois_lados():
    """As duas mesas puxam com 399,6 kN: cada ponta do enrijecedor leva o excedente do seu lado, e a alma, a diferença, zero."""
    g, b, s, _altura = _enrijecido()
    c = _segunda_viga(g)
    x = _dos_dois_lados(g, s, {b.id: 120.0, c.id: -120.0})[0]
    solda = next(q for q in x.conferencias if q.titulo == "Metal da solda")
    assert solda.sd == pytest.approx((120 / 0.3003 - FLEXAO) / 2 / (2 * (0.110 - R_HP) + 0.0095), rel=2e-3)


def test_solda_direta_se_le_em_cada_ponta():
    """A viga contínua tem o mesmo id dos dois lados do pilar: soldada à direita e com chapa de topo no meio à esquerda, só a direita desconta."""
    g, b, _s, _altura = _enrijecido()
    c = _segunda_viga(g, soldada=False)
    c.id, c.inicio = b.id, (-FACE - 0.0125, 0.0, 3.5)
    topo = _ret("CT", (-FACE, 0.0, 3.5), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 0.20, 0.36, 12.5, ps.ATRAS)
    g.e.chapas_metalicas.append(topo)
    _soldar(g, b.id, topo.id, perna=6.0)
    v = _verificador_falso(g, {})
    pilar = v.prismas[g.e.pilares[0].id][0]
    assert len(v.prismas[b.id]) == 2
    assert {round(float(m.prisma.R[0, 0])): m.soldada for m in v.mesas_no(pilar, v.prismas[g.e.chapas_metalicas[0].id][0])} == {1: True, -1: False}


def test_enrijecedor_de_meia_altura_nao_esconde_a_forca():
    g, b, s, _altura = _enrijecido()
    c = _segunda_viga(g)
    meia = 0.120                                                                     # só encosta na mesa da direita
    for k, q in zip((1, -1), g.e.chapas_metalicas):
        q.contorno = [(-0.055, -meia / 2), (0.055, -meia / 2), (0.055, meia / 2), (-0.055, meia / 2)]
        q.origem = (0.123 - 0.0107 - meia / 2, *q.origem[1:])
    # à esquerda, 3,3 kN que o pilar resiste: a sobrecarga da direita continua à vista
    fraca = _dos_dois_lados(g, s, {b.id: 300.0, c.id: -1.0})
    assert {x.situacao for x in fraca} == {sm.NAO_ATENDE}
    # à esquerda, mais do que ele resiste e nenhum cordão que a receba
    forte = _dos_dois_lados(g, s, {b.id: 300.0, c.id: -120.0})
    assert {(x.situacao, x.motivo) for x in forte} == {(sm.SEM_CONTA, sm.SEM_CORDAO)}


def test_enrijecedor_longe_da_mesa_fica_sem_esforco():
    g, b, s, _altura = _enrijecido(mz=0.08)
    feitas = [x for x in _verificador_falso(g, {b.id: ([20.0, 0.0, -50.0], [0.0, 60.0, 0.0])}).todas_as_soldas() if x.solda_id == s.id]
    assert {(x.situacao, x.motivo) for x in feitas} == {(sm.SEM_ESFORCO, sm.NADA_PRESO)}


# --- MET.25c: o processamento global ------------------------------------------------------------------------------------------
def test_o_global_verifica_as_soldas_e_avisa(ligado):
    from estructo import avisos as av
    from estructo import execucao_global as eg
    from estructo import relatorio_global as rg
    from estructo import relatorios_resultados as rr
    from estructo.aco import relatorio as ra
    from estructo.modelo.elementos import CargaAplicada
    p, e = ligado.projeto, ligado.e
    for v in (v for pav in e.pavimentos for v in pav.vigas):
        v.cargas.append(CargaAplicada(valor=20.0))
    r = eg.executar(p, e, ("metalicas",), processos=1)
    assert not r.erros and r.metalicas.perfis and len(r.metalicas.soldas) == sum(len(s.secundarias) for s in e.soldas_metalicas)
    diretas = {(x.solda_id, x.pecas): x.situacao for x in sm.verificar(p, e, eg.portico_para_consulta(p, e, "soldas"))}
    assert {(x.solda_id, x.pecas): x.situacao for x in r.metalicas.soldas} == diretas and sm.NAO_ATENDE in diretas.values()
    das_soldas = [a for a in ra.avisos_dos_perfis(p, e, r.metalicas) if a.codigo == ra.SOLDA_NAO_ATENDE]
    ruins = {x.solda_id for x in r.metalicas.soldas if x.situacao == sm.NAO_ATENDE}
    assert len(das_soldas) == len(ruins) and all(a.gravidade == av.ERRO and a.elemento_id for a in das_soldas)
    assert "Soldas: " in ra.mensagem(r.metalicas) and r.metalicas.pendente
    assert any(o.etapa == "Soldas" and o.gravidade == rg.ERRO for o in rg.ocorrencias(e, r))
    assert "<h2>Soldas</h2>" in rr.pagina("perfis", rr.Contexto(e, r, projeto=p))
