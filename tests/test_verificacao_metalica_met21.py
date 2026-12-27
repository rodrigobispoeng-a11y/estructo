"""MET.21a: verificação dos perfis de aço com os esforços do pórtico (D-3075).

Oráculos: esforços e coeficientes à mão (NBR 8800:2024, Tabela 1 e 5.5.1.2); as resistências vêm de `estructo.aco.barras`, que tem os
testes dela contra exemplos publicados.
"""
import math
from functools import cache

import numpy as np
import pytest

from estructo import criterios as cr
from estructo.aco import barras as ba
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao
from estructo.analitico import cargas, portico
from estructo.analitico import combinacoes as cm
from estructo.modelo import Criterio
from estructo.modelo import barras_metalicas as bm
from tests.test_barras_no_portico_met20c2 import _barra
from tests.test_vistas_de_trabalho_met20c import W, _galpao

GR50 = aco("ASTM A572 Gr. 50")


def _verificar(p, e):
    s = cargas.carregar_portico(p, e, portico.gerar(p, e))
    return ve.verificar(p, e, (s, cm.resolver_casos(s)))


def _de(r, elemento):
    return [q for q in r.perfis if q.elemento_id == elemento.id]


def _v(q, nome):
    return next(v for v in q.verificacoes if v.nome == nome)


@cache
def _travessa():
    """Travessa biarticulada de 6 m entre dois pilares, 10 kN/m de variável e 4 de permanente."""
    p, e = _galpao()
    t = _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0), articulada_inicio=True, articulada_fim=True, carga_permanente=4.0, carga_variavel=10.0)
    return p, e, t, _verificar(p, e)


def test_travessa_biapoiada_a_mao():
    _p, _e, t, r = _travessa()
    q, = _de(r, t)
    s = secao(W)
    pp = 77.0 * s.area
    qd = 1.25 * pp + 1.5 * 4.0 + 1.5 * 10.0
    v = _v(q, ve.MX)
    assert v.solicitante == pytest.approx(qd * 36 / 8, rel=2e-3) and v.x == pytest.approx(3.0)
    # carga uniforme: Cb = 12,5/(2,5 + 3·0,75 + 4 + 3·0,75) = 1,136, arredondado para baixo a 1,10
    assert v.resistente == pytest.approx(ba.flexao_x(s, GR50, 6.0, 1.10).rd)
    assert _v(q, ve.VY).solicitante == pytest.approx(qd * 3, rel=2e-3)
    flecha = 5 * (pp + 14.0) * 6.0 ** 4 / (384 * 200e6 * s.ix) * 1e3
    assert _v(q, "Flecha").solicitante == pytest.approx(flecha, rel=5e-3) and _v(q, "Flecha").resistente == pytest.approx(6000 / 350)
    assert q.flambagem == pytest.approx((6.0, 6.0)) and q.destravado == pytest.approx(6.0)


def test_laje_no_peso_proprio_sobe_o_coeficiente_e_o_criterio_vale():
    p, e, _t, _r = _travessa()
    from estructo.modelo.elementos import Laje
    s = cargas.carregar_portico(p, e, portico.gerar(p, e))
    res = cm.resolver_casos(s)

    def maior():
        return max(f for c in ve.combinacoes(p, e, s, res)[0] for n, f in c.parcelas if n == "PP")
    assert maior() == 1.25
    e.pavimentos[1].lajes.append(Laje(nome="L1", contorno=[(0, 0), (6, 0), (6, 5), (0, 5)]))
    assert maior() == 1.35
    e.pavimentos[1].lajes.clear()


def test_amplificacao_dos_horizontais():
    """γz = 1,2: ρ = 1 − 1/1,2 = 1/6; com a rigidez a 80 %, 1/(1 − 1/4,8) = 1,2632."""
    assert ve.fator_b2(1.08) == 1.08 and ve.fator_b2(0.9) == 1.0
    assert ve.fator_b2(1.2) == pytest.approx(4.8 / 3.8)
    assert ve.fator_b2(1.41) is None


def _peca(perfil, L, tipo="Barra", **elemento):
    from estructo.modelo.barras_metalicas import BarraMetalica
    q = ve._Peca(BarraMetalica(**elemento), tipo, perfil, [], [0.0, L], lx=L, ly=L, trechos=[(0.0, L)])      # noqa: SLF001
    return q


def test_flexocompressao_a_mao():
    """N = 300 kN e M = 40 kN·m constante (Cb = 1), 5 m, W 310 × 38,7: B1 = 1/(1 − N/Nex) e 5.5.1.2."""
    s, x = secao(W), np.linspace(0, 5, 9)
    esf = np.zeros((1, 9, 6))
    esf[0, :, 0], esf[0, :, 4] = -300.0, 40.0
    pior, _a = ve._verificar_peca(_peca(W, 5.0), GR50, ["C1"], x, esf)                          # noqa: SLF001
    nex = math.pi ** 2 * 200e6 * s.ix / 25
    b1 = 1 / (1 - 300 / nex)
    axial = 300 / ba.compressao(s, GR50, 5.0, 5.0).rd
    momento = 40 * b1 / ba.flexao_x(s, GR50, 5.0, 1.0).rd
    esperado = axial + 8 / 9 * momento if axial >= 0.2 else axial / 2 + momento
    assert pior["Axial com flexão"].aproveitamento == pytest.approx(esperado) and pior[ve.MX].solicitante == pytest.approx(40 * b1)


def test_flambagem_elastica_reprova():
    x = np.linspace(0, 12, 9)
    esf = np.zeros((1, 9, 6))
    esf[0, :, 0], esf[0, :, 4] = -2000.0, 1.0
    pior, _a = ve._verificar_peca(_peca(W, 12.0), GR50, ["C1"], x, esf)                         # noqa: SLF001
    assert math.isinf(pior["Axial com flexão"].aproveitamento)


def test_cantoneira_so_axial():
    perfil, x = 'L 2.1/2" × 3/8"', np.array([0.0, 2.0])
    esf = np.zeros((1, 2, 6))
    esf[0, :, 0], esf[0, 1, 4] = -10.0, 0.1
    from estructo.aco.barras import NaoPrevisto
    a36 = aco("ASTM A36")
    with pytest.raises(NaoPrevisto, match="rotulada"):
        ve._verificar_peca(_peca(perfil, 2.0), a36, ["C1"], x, esf)                              # noqa: SLF001
    rot = {"articulada_inicio": True, "articulada_fim": True}
    pior, avisos = ve._verificar_peca(_peca(perfil, 2.0, **rot), a36, ["C1"], x, esf)            # noqa: SLF001
    assert pior["Compressão"].resistente == pytest.approx(ba.compressao_por_uma_aba(secao(perfil), a36, 2.0).rd) and avisos
    longa, _a = ve._verificar_peca(_peca(perfil, 7.0, **rot), a36, ["C1"], x, esf)               # noqa: SLF001
    assert not longa["Esbeltez"].ok
    esf[0, :, 0] = 10.0
    tirada, _a = ve._verificar_peca(_peca(perfil, 7.0, tipo="Tirante", **rot), a36, ["C1"], x, esf)      # noqa: SLF001
    assert tirada["Tração"].resistente == pytest.approx(250 * secao(perfil).area / 1.10 * 1e3)


def test_tracao_e_compressao_com_o_sinal_do_portico():
    """Pendural de 1,5 m sob a viga do mezanino com 10 kN/m: tração; pilar: compressão."""
    p, e = _galpao()
    m = _barra(e, (3.0, 0.0, 2.5), (3.0, 0.0, 4.0), carga_variavel=10.0)
    r = _verificar(p, e)
    q, = _de(r, m)
    # a permanente favorável não reduz: 1,25·pp·1,5 + 1,5·15
    assert _v(q, "Tração").solicitante == pytest.approx(1.25 * 77.0 * secao(W).area * 1.5 + 22.5, rel=2e-3)
    assert not any(v.nome == "Compressão" for v in q.verificacoes)
    assert all(any(v.nome == "Compressão" for v in q.verificacoes) for x in e.pilares for q in _de(r, x))


def test_pecas_e_comprimentos():
    p, e = _galpao()
    caibros = [_barra(e, (x, 0.0, 7.0), (x, 2.5, 8.0), funcao="Viga de cobertura") for x in (0.0, 6.0, 12.0)]
    terca = _barra(e, (0.0, 1.25, 7.5), (12.0, 1.25, 7.5), funcao="Terça")
    r = _verificar(p, e)
    assert [q.nome for q in sorted(_de(r, terca), key=lambda q: q.nome)] == ["B4 vão 1", "B4 vão 2"]
    assert all(q.comprimento == pytest.approx(6.0, abs=0.02) for q in _de(r, terca))
    c = math.hypot(2.5, 1.0)
    livre, = _de(r, caibros[1])
    assert livre.comprimento == pytest.approx(c, abs=0.02) and livre.flambagem == pytest.approx((2.1 * c, 2.1 * c), rel=0.02)  # balanço
    v1 = e.pavimentos[1].vigas[0]
    assert sorted(q.nome for q in _de(r, v1)) == ["V1 vão 1", "V1 vão 2"]
    assert all(len(_de(r, x)) == 2 for x in e.pilares)
    p.criterios[:] = [c for c in p.criterios if c.chave != "metalicas_travamento_lateral"]
    p.criterios.append(Criterio("metalicas_travamento_lateral", ve.NAS_PECAS, "edifício", e.id))
    livre, = _de(_verificar(p, e), caibros[1])
    assert livre.destravado == pytest.approx(c / 2, abs=0.02)


def test_criterio_do_aco_por_familia():
    from estructo.modelo.perfis_metalicos import FAMILIAS_DE_ACO
    assert set(ve.CRITERIO_DO_ACO) == set(FAMILIAS_DE_ACO)
    for chave in set(ve.CRITERIO_DO_ACO.values()):
        aco(cr.POR_CHAVE[chave].padrao)


def test_no_global_com_avisos_e_relatorio():
    from estructo import avisos as av
    from estructo import execucao_global as eg
    from estructo import processamento as prc
    from estructo import relatorios_resultados as rr
    from estructo.aco import relatorio as ra
    p, e = _galpao()
    fraca = _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0), articulada_inicio=True, articulada_fim=True, carga_variavel=60.0)
    solta = _barra(e, (6.0, 0.0, 2.0), (12.0, 0.0, 2.0), perfil='L 2.1/2" × 3/8"')
    r = eg.executar(p, e, prc.CHAVES, processos=1)
    assert not r.erros and r.metalicas.perfis
    itens = {(a.codigo, a.elemento_id): a for a in ra.avisos_dos_perfis(p, e, r.metalicas)}
    assert itens[(ra.NAO_ATENDE, fraca.id)].gravidade == av.ERRO and itens[(ra.NAO_VERIFICADO, solta.id)].gravidade == av.AVISO
    assert "trechos atendem; 1 não verificado" in ra.mensagem(r.metalicas)
    from estructo import relatorio_global as rg
    assert {(o.gravidade, o.elemento) for o in rg.ocorrencias(e, r)} >= {(rg.ERRO, fraca.nome), (rg.SEM_DIMENSIONAMENTO, solta.nome)}
    ctx = rr.Contexto(e, r, projeto=p)
    assert "estructo:perfis" in rr.pagina("inicio", ctx)
    assert f"estructo:perfil/{fraca.id}" in rr.pagina("perfis", ctx) and "Não atende" in rr.pagina("perfis", ctx)
    assert "Conta de" in rr.pagina(f"perfil/{fraca.id}", ctx) and "rotulada" in rr.pagina(f"perfil/{solta.id}", ctx)


def test_edificio_de_concreto_nao_tem_o_passo():
    from estructo import execucao_global as eg
    p, e = _galpao()
    assert eg.METALICAS in eg.passos_do_plano(e, ("metalicas",)) and eg.PORTICO in eg.passos_do_plano(e, ("metalicas",))
    for x in e.pilares:
        for lance in x.lances:
            lance.perfil = ""
    for pav in e.pavimentos:
        for v in pav.vigas:
            v.perfil = ""
    assert eg.passos_do_plano(e, ("metalicas",)) == ()


# --- D-3509: o comprimento destravado na flexão ---------------------------------------------------------------------------
def _critico_do_balanco(s, comprimento, momento, termos=8):
    """MN·m no engaste do balanço reto que flamba de lado, com o momento `momento(x)` (1 no engaste) e a carga no centro da seção: na barra
    isostática o deslocamento lateral sai do giro, e fica ½∫[GJ·φ'² + E·Cw·φ''² − M²·φ²/(E·Iy)] (Timoshenko e Gere, 6.3). Ritz com φ(0) = 0."""
    from scipy.linalg import eigh
    g, w = np.polynomial.legendre.leggauss(40)
    t, w = (g + 1) / 2, w / 2 * comprimento
    k = np.arange(1, termos + 1)[:, None]
    f, d, d2 = t ** k, k * t ** (k - 1) / comprimento, k * (k - 1) * t ** np.maximum(k - 2, 0) / comprimento ** 2
    rigidez = 77000.0 * s.j * (d * w) @ d.T + 200000.0 * s.cw * (d2 * w) @ d2.T
    carga = (f * w * momento(t * comprimento) ** 2 / (200000.0 * s.iy)) @ f.T
    return eigh(carga, rigidez, eigvals_only=True)[-1] ** -0.5


def test_o_oraculo_do_balanco_da_a_solucao_classica():
    """Seção estreita: 4,013·√(EIy·GJ)/L² com a carga na ponta e 12,85 no total da distribuída (Timoshenko e Gere, 6.3)."""
    from dataclasses import replace
    s = replace(secao(W), cw=0.0)
    raiz = math.sqrt(200000.0 * s.iy * 77000.0 * s.j) / 5.0
    assert _critico_do_balanco(s, 5.0, lambda x: 1 - x / 5) == pytest.approx(4.013 * raiz, rel=1e-3)
    assert _critico_do_balanco(s, 5.0, lambda x: (1 - x / 5) ** 2) == pytest.approx(12.85 / 2 * raiz, rel=1e-3)


@pytest.mark.parametrize("comprimento", [6.0, 9.0])
def test_balanco_reto_sem_ganho_do_diagrama(comprimento):
    """NBR 8800:2024, 5.4.2.3-b: Cb = 1 com a ponta livre. O Cb do diagrama passaria do crítico elástico com a carga na ponta."""
    p, e = _galpao()
    b = _barra(e, (12.0, 0.0, 2.0), (12.0 + comprimento, 0.0, 2.0), carga_variavel=1.0)
    q, = _de(_verificar(p, e), b)
    s, v = secao(W), _v(q, ve.MX)
    assert v.resistente == pytest.approx(ba.flexao_x(s, GR50, comprimento, 1.0).rd)
    critico = 1000 * _critico_do_balanco(s, comprimento, lambda x: (1 - x / comprimento) ** 2)
    assert v.resistente < critico / 1.1
    na_ponta = 1000 * _critico_do_balanco(s, comprimento, lambda x: 1 - x / comprimento)
    assert v.resistente < na_ponta / 1.1 < ba.flexao_x(s, GR50, comprimento, 1.65).rd            # 1,65: o do diagrama com a carga na ponta


@pytest.mark.parametrize("no_topo", [False, True])
def test_o_pilar_que_ninguem_segura_de_lado_no_mezanino(no_topo):
    """As vigas chegam no plano da alma do pilar: na flexão ele vai da base ao que o segura de lado, nos dois lances, e o Cb de um lance não vale
    para o comprimento inteiro."""
    p, e = _galpao()
    for x in e.pilares:
        x.angulo = math.pi / 2
    if no_topo:
        e.pavimentos[2].vigas.append(type(e.pavimentos[2].vigas[0])(nome="V9", pontos=[(0.0, 0.0), (0.0, 5.0)], perfil=W))
    lances = _de(_verificar(p, e), e.pilares[0])
    assert [q.comprimento for q in lances] == pytest.approx([4.0, 3.0]) and [q.destravado for q in lances] == pytest.approx([7.0, 7.0])
    s = secao(e.pilares[0].lances[0].perfil)
    momentos = [v for q in lances for v in q.verificacoes if v.nome == ve.MX]
    assert momentos and all(v.resistente == pytest.approx(ba.flexao_x(s, GR50, 7.0, 1.0).rd) for v in momentos)


# --- D-3508: barras emendadas em linha ------------------------------------------------------------------------------------
def _em_partes(e, a, b, fracoes, **campos):
    """A reta de a a b em barras seguidas; as de ordem ímpar lançadas ao contrário."""
    cortes = [0.0, *fracoes, 1.0]
    pontos = [tuple(p + t * (q - p) for p, q in zip(a, b)) for t in cortes]
    return [_barra(e, *((p, q) if k % 2 == 0 else (q, p)), **campos) for k, (p, q) in enumerate(zip(pontos, pontos[1:]))]


@pytest.mark.parametrize("fracoes", [(1 / 3,), (0.25, 0.6)])
def test_travessa_partida_vale_como_a_inteira(fracoes):
    """Biengastada nos pilares ou não, a flecha e o Lb das partes são os da barra inteira, e o Cb do pedaço não entra."""
    p, e = _galpao()
    inteira = _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0), carga_variavel=10.0)
    q0, = _de(_verificar(p, e), inteira)
    p, e = _galpao()
    partes = _em_partes(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0), fracoes, carga_variavel=10.0)
    r = _verificar(p, e)
    qs = [q for b in partes for q in _de(r, b)]
    assert [q.destravado for q in qs] == pytest.approx([6.0] * len(partes))
    assert all(_v(q, ve.MX).resistente == pytest.approx(ba.flexao_x(secao(W), GR50, 6.0, 1.0).rd) for q in qs)
    assert max(_v(q, "Flecha").solicitante for q in qs) == pytest.approx(_v(q0, "Flecha").solicitante, rel=1e-2)
    assert all(_v(q, "Flecha").resistente == pytest.approx(6000 / 350) for q in qs)
    assert any("a linha até o apoio" in a for a in r.avisos)


@pytest.mark.parametrize("fracoes", [(5 / 9,), (0.3, 0.7)])
def test_balanco_partido_nao_passa_do_critico(fracoes):
    """W 310 × 38,7 em balanço de 9 m: o momento resistente da parte do engaste fica abaixo do crítico elástico da linha, e a flecha da ponta é
    q·L⁴/(8·E·I) mais o giro do engaste, igual à da barra inteira."""
    p, e = _galpao()
    inteira = _barra(e, (12.0, 0.0, 2.0), (21.0, 0.0, 2.0), carga_variavel=1.0)
    q0, = _de(_verificar(p, e), inteira)
    p, e = _galpao()
    partes = _em_partes(e, (12.0, 0.0, 2.0), (21.0, 0.0, 2.0), fracoes, carga_variavel=1.0)
    r = _verificar(p, e)
    qs = [_de(r, b)[0] for b in partes]
    s = secao(W)
    assert _v(qs[0], ve.MX).resistente < 1000 * _critico_do_balanco(s, 9.0, lambda x: 1 - x / 9.0) / 1.1
    assert [q.destravado for q in qs] == pytest.approx([9.0] * len(qs))
    f0, f = _v(q0, "Flecha"), _v(qs[-1], "Flecha")
    assert (f.solicitante, f.resistente) == pytest.approx((f0.solicitante, f0.resistente), rel=1e-3)
    assert f.solicitante > 1e3 * (77.0 * s.area + 1.0) * 9.0 ** 4 / (8 * 200e6 * s.ix)


def test_so_o_trecho_da_emenda_passa_dela():
    """Com quem chega travando, o Lb da emenda soma os dois trechos que se encontram nela; os outros ficam como estão."""
    p, e = _galpao()
    p.criterios[:] = [c for c in p.criterios if c.chave != "metalicas_travamento_lateral"]
    p.criterios.append(Criterio("metalicas_travamento_lateral", ve.NAS_PECAS, "edifício", e.id))
    a, b = _em_partes(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0), (0.5,), carga_variavel=10.0)
    _barra(e, (1.0, 0.0, 2.0), (1.0, 1.0, 2.0))
    r = _verificar(p, e)
    assert [_de(r, x)[0].destravado for x in (a, b)] == pytest.approx([5.0, 5.0])


@pytest.mark.parametrize("x", [17.0, 19.0])
def test_a_transversal_que_so_liga_dois_balancos_nao_os_apoia(x):
    """Dois balanços paralelos de 9 m partidos a 5 m do engaste, ligados por uma transversal na emenda ou adiante dela: a linha vai até a ponta."""
    p, e = _galpao()
    pares = [_em_partes(e, (12.0, y, 2.0), (21.0, y, 2.0), (5 / 9,), carga_variavel=0.3) for y in (0.0, 5.0)]
    _barra(e, (x, 0.0, 2.0), (x, 5.0, 2.0))
    r = _verificar(p, e)
    for b in sum(pares, []):
        q, = _de(r, b)
        assert q.destravado == pytest.approx(9.0) and q.flambagem == pytest.approx((18.9, 18.9))
    ponta = max(_v(q, "Flecha").aproveitamento for b in sum(pares, []) for q in _de(r, b))
    p, e = _galpao()
    inteiras = [_barra(e, (12.0, y, 2.0), (21.0, y, 2.0), carga_variavel=0.3) for y in (0.0, 5.0)]
    _barra(e, (x, 0.0, 2.0), (x, 5.0, 2.0))
    r = _verificar(p, e)
    assert ponta >= max(_v(_de(r, b)[0], "Flecha").aproveitamento for b in inteiras) * (1 - 1e-6)


def test_a_viga_entre_pilares_apoia_a_emenda():
    """A viga de pilar a pilar recebe duas barras em linha: cada uma termina nela."""
    p, e = _galpao()
    _barra(e, (6.0, 0.0, 2.0), (6.0, 5.0, 2.0))
    a, b = _em_partes(e, (2.0, 2.5, 2.0), (10.0, 2.5, 2.0), (0.5,), carga_variavel=1.0)
    r = _verificar(p, e)
    assert [_de(r, x)[0].destravado for x in (a, b)] == pytest.approx([4.0, 4.0]) and not any("emendadas" in t for t in r.avisos)


@pytest.mark.parametrize("rotuladas, lb", [(True, 1.5), (False, 3.0)])
def test_sobre_viga_que_se_apoia_em_vigas(rotuladas, lb):
    """As articuladas na emenda só podem descarregar na viga contínua; as contínuas ficam na dúvida e contam a linha inteira."""
    p, e = _galpao()
    for x in (0.0, 6.0):
        _barra(e, (x, 0.0, 2.0), (x, 5.0, 2.0))
    for y in (1.0, 2.5, 4.0):
        _barra(e, (0.0, y, 2.0), (6.0, y, 2.0))
    a = _barra(e, (3.0, 1.0, 2.0), (3.0, 2.5, 2.0), articulada_inicio=rotuladas, articulada_fim=rotuladas, carga_variavel=1.0)
    b = _barra(e, (3.0, 2.5, 2.0), (3.0, 4.0, 2.0), articulada_inicio=rotuladas, articulada_fim=rotuladas, carga_variavel=1.0)
    r = _verificar(p, e)
    assert [_de(r, x)[0].destravado for x in (a, b)] == pytest.approx([lb, lb])


@pytest.mark.parametrize("perfil, lb", [("W 610 × 155,0", math.hypot(3.0, 2.5)), ("W 610 × 101,0", math.hypot(6.0, 5.0))])
def test_a_rigidez_decide_entre_duas_vigas_de_pilar_a_pilar(perfil, lb):
    """As duas em diagonal, com o mesmo vão: I/L³ da W 610 × 155 passa de 10 vezes o da W 310 × 38,7 (1295 / 85,8 = 15); o da × 101, não (9)."""
    p, e = _galpao()
    razao = secao(perfil).ix / secao(W).ix
    assert (razao > 10.0) == (lb < 5.0)
    _barra(e, (0.0, 5.0, 2.0), (6.0, 0.0, 2.0), perfil=perfil)
    partes = _em_partes(e, (0.0, 0.0, 2.0), (6.0, 5.0, 2.0), (0.5,), carga_variavel=1.0)
    r = _verificar(p, e)
    assert [_de(r, b)[0].destravado for b in partes] == pytest.approx([lb, lb])


@pytest.mark.parametrize("perfil, lb", [("W 150 × 13,0", 12.0), ("W 610 × 155,0", 6.0)])
def test_a_linha_entre_vigas_so_se_apoia_na_do_meio_se_ela_for_rigida(perfil, lb):
    """Linha de 12 m entre duas W 610 × 155, sem chegar a pilar, partida sobre uma terceira viga. I/L³ dela é igual ao da linha na
    W 150 × 13, em que a linha não se apoia, e 200 vezes maior na W 610 × 155."""
    p, e = _galpao()
    assert (secao(perfil).ix / 5.0 ** 3 > 10 * secao(W).ix / 12.0 ** 3) == (lb == 6.0)
    for x, q in ((0.0, "W 610 × 155,0"), (6.0, perfil), (12.0, "W 610 × 155,0")):
        _barra(e, (x, 0.0, 2.0), (x, 5.0, 2.0), perfil=q)
    partes = _em_partes(e, (0.0, 2.5, 2.0), (12.0, 2.5, 2.0), (0.5,), carga_variavel=10.0)
    r = _verificar(p, e)
    assert [_de(r, b)[0].destravado for b in partes] == pytest.approx([lb, lb])


@pytest.mark.parametrize("bw, h, lb", [(0.14, 0.40, 5.0), (0.50, 1.80, 2.5)])
def test_emenda_sobre_viga_de_concreto(bw, h, lb):
    """A viga de concreto entra na rigidez com 0,4·Ecs·I. C30 e 12 m: E·I/L³ de 0,005 MN/m com 0,14 × 0,40 m e de 1,5 com 0,50 × 1,80 m,
    contra 0,14 da W 310 × 38,7 com 5 m."""
    from estructo.modelo import elementos as el
    p, e = _galpao()
    f, m, c = e.pavimentos
    for k, x in enumerate((0.0, 12.0)):
        q = el.Pilar(nome=f"P{7 + k}", x=x, y=2.5, nasce_pavimento_id=f.id, morre_pavimento_id=c.id)
        q.lances = [el.LancePilar(z.id, perfil=e.pilares[0].lances[0].perfil) for z in (m, c)]
        e.pilares.append(q)
    m.vigas.append(el.Viga(nome="V9", pontos=[(0.0, 2.5), (12.0, 2.5)], b=bw, h=h))
    partes = _em_partes(e, (6.0, 0.0, 4.0), (6.0, 5.0, 4.0), (0.5,), carga_variavel=10.0)
    r = _verificar(p, e)
    assert [_de(r, b)[0].destravado for b in partes] == pytest.approx([lb, lb])


def test_a_viga_do_meio_nao_se_apoia_nas_vizinhas():
    """Três vigas paralelas entre pilares, partidas nos terços, com secundárias rotuladas: a do meio vale o mesmo que a inteira."""
    def do_meio(fracoes):
        p, e = _galpao()
        vigas = [_em_partes(e, (x, 0.0, 2.0), (x, 5.0, 2.0), fracoes, carga_variavel=5.0) for x in (0.0, 6.0, 12.0)]
        for y in (5 / 3, 10 / 3):
            for x in (0.0, 6.0):
                _barra(e, (x, y, 2.0), (x + 6.0, y, 2.0), carga_variavel=18.0, articulada_inicio=True, articulada_fim=True)
        r = _verificar(p, e)
        return [_de(r, b)[0] for b in vigas[1]]
    inteira, = do_meio(())
    partes = do_meio((1 / 3, 2 / 3))
    assert [q.destravado for q in partes] == pytest.approx([5.0] * 3)
    pior = max(_v(q, ve.MX).aproveitamento for q in partes)
    assert _v(inteira, ve.MX).aproveitamento <= pior * (1 + 1e-6)                        # com Cb = 1, nunca a favor
    assert max(_v(q, "Flecha").aproveitamento for q in partes) == pytest.approx(_v(inteira, "Flecha").aproveitamento, rel=0.01)


# --- D-3731: a flecha da barra que passa por cima dos pilares ------------------------------------------------------------
def _flecha_de(r, b):
    return max((_v(q, "Flecha") for q in _de(r, b)), key=lambda v: v.aproveitamento)


def test_barra_com_balanco_dos_dois_lados():
    """Inteira de x = −3 a 9 sobre os pilares de x = 0 e 6: vale o balanço de 3 m, e não os 12 m de ponta a ponta."""
    p, e = _galpao()
    b = _barra(e, (-3.0, 0.0, 2.0), (9.0, 0.0, 2.0), carga_variavel=10.0)
    v = _flecha_de(_verificar(p, e), b)
    assert v.resistente == pytest.approx(2 * 3000 / 350)
    p, e = _galpao()
    partes = [_barra(e, (x0, 0.0, 2.0), (x1, 0.0, 2.0), carga_variavel=10.0) for x0, x1 in ((-3.0, 0.0), (0.0, 6.0), (6.0, 9.0))]
    r = _verificar(p, e)
    assert v.solicitante == pytest.approx(max(_v(_de(r, b)[0], "Flecha").solicitante for b in (partes[0], partes[2])), rel=1e-6)
    assert v.aproveitamento == pytest.approx(max(_flecha_de(r, x).aproveitamento for x in partes), rel=1e-6)


@pytest.mark.parametrize("inicio, fim, cortes", [(0.0, 12.0, (6.0,)), (0.0, 9.0, (6.0,)), (3.0, 12.0, (6.0,))])
def test_barra_sobre_pilar_no_meio_vale_como_a_partida_nele(inicio, fim, cortes):
    """Dois vãos, e vão com balanço de um lado só: a flecha é a mesma das barras partidas nos pilares."""
    resultado = []
    for pontos in ((inicio, fim), (inicio, *cortes, fim)):
        p, e = _galpao()
        bs = [_barra(e, (a, 0.0, 2.0), (b, 0.0, 2.0), carga_variavel=10.0) for a, b in zip(pontos, pontos[1:])]
        r = _verificar(p, e)
        resultado.append(max((_flecha_de(r, b) for b in bs), key=lambda v: v.aproveitamento))
    assert resultado[0].aproveitamento == pytest.approx(resultado[1].aproveitamento, rel=1e-6)
    assert resultado[0].resistente == pytest.approx(resultado[1].resistente)


def test_barra_com_dois_balancos_sobre_barras_pilar():
    """As barras com a função Pilar (D-3180) apoiam como o pilar do pavimento: vale o balanço de 3 m."""
    from estructo.modelo import barras_metalicas as bm
    p, e = _galpao()
    for x in (0.0, 6.0):
        _barra(e, (x, 9.0, 0.0), (x, 9.0, 2.0), funcao=bm.PILAR)
    b = _barra(e, (-3.0, 9.0, 2.0), (9.0, 9.0, 2.0), carga_variavel=10.0)
    assert _flecha_de(_verificar(p, e), b).resistente == pytest.approx(2 * 3000 / 350)


def test_o_pilar_que_nasce_na_barra_nao_a_apoia():
    """Viga de transição de 6 m com um pilar plantado no meio: o vão continua de 6 m."""
    from estructo.modelo import elementos as el
    p, e = _galpao()
    for x in (0.0, 6.0):
        _barra(e, (x, 0.0, 4.0), (x, 5.0, 4.0))
    b = _barra(e, (0.0, 2.5, 4.0), (6.0, 2.5, 4.0), carga_variavel=1.0)
    m, c = e.pavimentos[1:]
    e.pilares.append(el.Pilar(nome="P9", x=3.0, y=2.5, nasce_pavimento_id=m.id, morre_pavimento_id=c.id, nasce_em="Viga"))
    e.pilares[-1].lances = [el.LancePilar(c.id, perfil=e.pilares[0].lances[0].perfil)]
    assert _flecha_de(_verificar(p, e), b).resistente == pytest.approx(6000 / 350)


@pytest.mark.parametrize("a, vao", [(3.0, 6.0), (2.0, 6.0), (1.0, 6.0)])
def test_flecha_dos_dois_balancos_a_mao(a, vao):
    """Viga sobre dois apoios com balanços iguais e carga uniforme, por integração de E·I·y'' = M: ponta q·a·(3a³ + 6a²L − L³)/(24EI), com o
    limite de 2a/350; meio q·L²·(5L² − 24a²)/(384EI), com L/350."""
    q, ei, total = 10.0, 20000.0, vao + 2 * a
    x = np.linspace(0.0, total, 721)
    s = np.clip(x - a, 0.0, vao)
    m0 = q * a ** 2 / 2
    dentro = (q * s * (vao ** 3 - 2 * vao * s ** 2 + s ** 3) / 24 - m0 * s * (vao - s) / 2) / ei
    giro = (q * vao ** 3 / 24 - m0 * vao / 2) / ei
    d = np.maximum(np.maximum(a - x, x - a - vao), 0.0)
    fora = q * d ** 2 * (6 * a ** 2 - 4 * a * d + d ** 2) / (24 * ei) - giro * d
    pior_ = ve._Pior({})
    combinacao = type("C", (), dict(parcelas=(("Q", 1.0),), nome="rara"))
    ve._flecha(ve._Peca(None, "Barra", W, [], [0.0, a, a + vao, total], livre="ij", apoios=(a, a + vao)), {"Q": np.where(d > 0, fora, dentro) + 0.02},
               [combinacao], x, 350.0, pior_)
    v = pior_["Flecha"]
    ponta, meio = q * a * (3 * a ** 3 + 6 * a ** 2 * vao - vao ** 3) / (24 * ei), q * vao ** 2 * (5 * vao ** 2 - 24 * a ** 2) / (384 * ei)
    esperado = max((ponta, 2 * a), (meio, vao), key=lambda c: abs(c[0]) / c[1])                 # com 2 m vale o meio; com 1 e 3 m, a ponta
    assert v.solicitante == pytest.approx(1000 * abs(esperado[0]), rel=1e-3) and v.resistente == pytest.approx(1000 * esperado[1] / 350)


@pytest.mark.parametrize("funcao", ["Viga de cobertura", "Barra", "Banzo"])
@pytest.mark.parametrize("fim", [6.0, 9.0])
def test_peca_ligada_na_ponta_nao_vira_apoio_do_balanco(funcao, fim):
    """Beiral com uma peça na ponta: a ponta desce o mesmo que solta, e a flecha dela conta."""
    vs = []
    for com in (False, True):
        p, e = _galpao()
        b = _barra(e, (-3.0, 0.0, 2.0), (fim, 0.0, 2.0), funcao=funcao, carga_variavel=30.0)
        if com:
            for x in {-3.0, fim} - {6.0}:
                _barra(e, (x, 0.0, 2.0), (x, 1.0, 2.0), carga_permanente=0.0)
        vs.append(_flecha_de(_verificar(p, e), b))
    assert vs[0].resistente == vs[1].resistente and vs[1].aproveitamento >= vs[0].aproveitamento > 1.0 * (funcao == "Barra")


@pytest.mark.parametrize("bordas", [(-4.0,), (-4.0, -2.0)])
@pytest.mark.parametrize("funcao", ["Terça", "Longarina"])
def test_balanco_da_barra_partida_nos_apoios_com_peca_na_ponta(funcao, bordas):
    """A terça e a longarina se partem em todo nó; a descida da ponta é a da mesma barra com a função Viga de cobertura, que não se parte.
    A peça que só chega ao balanço é carga e não o encurta."""
    vs = []
    for f in (funcao, "Viga de cobertura"):
        p, e = _galpao()
        b = _barra(e, (-4.0, 0.0, 2.0), (6.0, 0.0, 2.0), perfil="W 150 × 22,5", funcao=f, carga_permanente=0.5)
        for x in bordas:
            _barra(e, (x, 0.0, 2.0), (x, 1.0, 2.0), perfil="W 150 × 22,5", carga_permanente=2.5)
        vs.append(_flecha_de(_verificar(p, e), b))
    assert vs[0].aproveitamento > 1.0
    assert (vs[0].solicitante, vs[0].resistente) == pytest.approx((vs[1].solicitante, vs[1].resistente)) and vs[0].resistente == pytest.approx(8000 / 250)


def test_balanco_da_viga_do_pavimento_com_viga_de_borda():
    """A viga do pavimento de x = −3 a 6, com a de borda carregada na ponta: vale o balanço de 3 m, e não a corda entre as pontas dele."""
    from estructo.modelo import elementos as el
    p, e = _galpao()
    m = e.pavimentos[1]
    for k in (0, 1):
        m.vigas[k].pontos = [(-3.0, 5.0 * k), (0.0, 5.0 * k), (6.0, 5.0 * k), (12.0, 5.0 * k)]
    m.vigas.append(el.Viga(nome="V9", pontos=[(-3.0, 0.0), (-3.0, 5.0)], perfil=W))
    _barra(e, (-3.0, 2.5, 4.0), (-3.0, 2.5, 5.0), carga_variavel=35.0)
    v = max((_v(q, "Flecha") for q in _verificar(p, e).perfis if q.nome == "V1 vão 1"), key=lambda v: v.resistente)
    assert v.resistente == pytest.approx(6000 / 350) and v.aproveitamento > 1.0


def test_terca_sobre_vigas_de_cobertura_nao_e_balanco():
    """A terça que termina na viga de cobertura está apoiada nela, mesmo longe do pilar: vale o vão."""
    p, e = _galpao()
    for x in (0.0, 6.0, 12.0):
        _barra(e, (x, 0.0, 7.0), (x, 5.0, 7.0), funcao="Viga de cobertura", carga_variavel=20.0 * (x == 6.0))
    b = _barra(e, (0.0, 2.5, 7.0), (12.0, 2.5, 7.0), funcao="Terça", carga_variavel=1.0)
    assert all(_v(q, "Flecha").resistente == pytest.approx(6000 / 250) for q in _de(_verificar(p, e), b))


@pytest.mark.parametrize("funcao, perfil_da_viga", [("Barra", ((0.0, 7.0), (6.0, 7.6), (12.0, 7.0))),
                                                   ("Viga de cobertura", ((0.0, 7.0), (3.0, 7.8), (6.0, 8.0), (9.0, 7.8), (12.0, 7.0)))], ids=["duas águas", "arco"])
def test_balanco_da_terca_sobre_viga_que_muda_de_direcao(funcao, perfil_da_viga):
    """Terças com testeira nas pontas, sobre vigas em trechos: a flecha é a descida da ponta em relação à viga, tirada dos nós do pórtico."""
    p, e = _galpao()
    for y in (0.0, 5.0):
        for (x0, z0), (x1, z1) in zip(perfil_da_viga, perfil_da_viga[1:]):
            _barra(e, (x0, y, z0), (x1, y, z1), funcao=funcao)
    (xa, za), (xb, zb) = perfil_da_viga[len(perfil_da_viga) // 2 - 1:][:2]        # no arco, o trecho que não chega a pilar
    x, z = (xa + xb) / 2, (za + zb) / 2
    outro = 12.0 - x
    tercas = [_barra(e, (u, -3.0, z), (u, 5.0, z), perfil="W 150 × 13,0", funcao="Terça", carga_variavel=1.0) for u in (x, outro)]
    _barra(e, (x, -3.0, z), (outro, -3.0, z), perfil="W 150 × 13,0")
    snap = cargas.carregar_portico(p, e, portico.gerar(p, e))
    resultados = cm.resolver_casos(snap)
    verificador = ve.Verificador(p, e, (snap, resultados))
    v = _flecha_de(verificador.resultado(), tercas[0])
    nos = {round(n.y, 3): n.id for n in snap.nos if abs(n.x - x) < 1e-6 and abs(n.z - z) < 1e-6}
    descidas = [sum(f * (resultados[c].deslocamentos[nos[0.0]][2] - resultados[c].deslocamentos[nos[-3.0]][2]) for c, f in rara.parcelas)
                for rara in verificador.raras]
    assert v.resistente == pytest.approx(6000 / 250) and v.solicitante == pytest.approx(1000 * max(map(abs, descidas)), rel=1e-6)


def test_viga_do_pavimento_articulada_no_pilar_e_apoiada_noutra_viga_nao_e_balanco():
    """A viga que passa do pilar, articulada nele, até uma viga que se apoia em outras: sem momento no pilar, a ponta está apoiada; vale o vão."""
    from estructo.modelo import elementos as el
    p, e = _galpao()
    m = e.pavimentos[1]
    m.vigas.append(el.Viga(nome="VB", pontos=[(9.0, 0.0), (9.0, 5.0)], perfil=W))
    f, _m, c = e.pavimentos
    for k, x in enumerate((0.0, 6.0)):
        q = el.Pilar(nome=f"P{7 + k}", x=x, y=2.5, nasce_pavimento_id=f.id, morre_pavimento_id=c.id)
        q.lances = [el.LancePilar(z.id, perfil=e.pilares[0].lances[0].perfil) for z in (m, c)]
        e.pilares.append(q)
    vm = el.Viga(nome="VM", pontos=[(0.0, 2.5), (6.0, 2.5), (9.0, 2.5)], perfil=W)
    m.vigas.append(vm)

    def limite():
        return max(_v(q, "Flecha").resistente for q in _verificar(p, e).perfis if q.nome == "VM vão 2")
    continua = limite()

    vm.articulacoes = [{"s": 6.0, "lado": "inicio", "flexao": 0.0, "flexao_vertical": 0.0, "flexao_lateral": 1.0, "torcao": 1.0, "translacao": 1.0}]
    assert continua == pytest.approx(6000 / 350) and limite() == pytest.approx(3000 / 350)


def test_o_pilar_pendurado_na_barra_nao_a_apoia():
    """Barra entre os topos dos pilares, com um pilar que nasce numa viga do mezanino e sobe até ela: o vão continua de 5 m."""
    from estructo.modelo import elementos as el
    p, e = _galpao()
    m, c = e.pavimentos[1:]
    m.vigas.append(el.Viga(nome="V8", pontos=[(0.0, 0.0), (0.0, 5.0)], perfil=W))
    e.pilares.append(el.Pilar(nome="P9", x=0.0, y=2.5, nasce_pavimento_id=m.id, morre_pavimento_id=c.id, nasce_em="Viga"))
    e.pilares[-1].lances = [el.LancePilar(c.id, perfil=e.pilares[0].lances[0].perfil)]
    b = _barra(e, (0.0, 0.0, 7.0), (0.0, 5.0, 7.0), carga_variavel=10.0)
    assert _flecha_de(_verificar(p, e), b).resistente == pytest.approx(5000 / 350)


def test_apoio_que_cede_nao_esconde_o_vao_inteiro():
    """Barra de 12 m com um pilar no meio que desce com a laje flexível em que nasce: a medida de ponta a ponta continua valendo."""
    x = np.linspace(0.0, 12.0, 241)
    combinacao = type("C", (), dict(parcelas=(("Q", 1.0),), nome="rara"))
    pior = ve._Pior({})
    ve._flecha(ve._Peca(None, "Barra", W, [], [0.0, 6.0, 12.0], apoios=(6.0,)), {"Q": 0.05 * np.sin(np.pi * x / 12)}, [combinacao], x, 350.0, pior)
    assert pior["Flecha"].solicitante == pytest.approx(50.0) and pior["Flecha"].resistente == pytest.approx(12000 / 350)


# --- MET.20r: a barra emendada em linha sem pilar na emenda (D-3730) ----------------------------------------------------
Z = 2.0


def _com_emenda(a, m, b, *vizinhas, **campos):
    """Duas barras em linha, de `a` a `m` e de `m` a `b`, com as `vizinhas` (início, fim, campos)."""
    p, e = _galpao()
    rotula = campos.pop("rotula", False)
    partes = [_barra(e, a, m, articulada_fim=rotula, carga_variavel=5.0, **campos), _barra(e, m, b, articulada_inicio=rotula, carga_variavel=5.0, **campos)]
    for u, v, *c in vizinhas:
        _barra(e, u, v, **(c[0] if c else {}))
    return p, e, _verificar(p, e), partes


ROTULADA = dict(articulada_inicio=True, articulada_fim=True)
VAO = (0.0, 0.0, Z), (3.0, 0.0, Z), (6.0, 0.0, Z)
SOBRE_VIGA = (3.0, 2.5, Z), (6.0, 2.5, Z), (9.0, 2.5, Z)
NO_PISO = (3.0, 0.0, Z), (3.0, 2.5, Z), (3.0, 5.0, Z)                 # entre duas vigas, com secundárias até as vigas de borda
BORDAS = [((0.0, y, Z), (6.0, y, Z)) for y in (0.0, 5.0)] + [((x, 0.0, Z), (x, 5.0, Z)) for x in (0.0, 6.0)]


@pytest.mark.parametrize("linha, vizinhas", [
    (VAO, ()),
    (VAO, (((3.0, 0.0, Z), (3.0, 1.0, Z)),)),                                             # a transversal que não chega a nada
    (((12.0, 0.0, Z), (17.0, 0.0, Z), (21.0, 0.0, Z)), ()),                               # balanço
    (NO_PISO, (*BORDAS, ((0.0, 2.5, Z), (3.0, 2.5, Z), ROTULADA), ((3.0, 2.5, Z), (6.0, 2.5, Z), ROTULADA))),
    (NO_PISO, (*BORDAS, ((0.0, 2.5, Z), (6.0, 2.5, Z)))),
    (VAO, (((3.0, 0.0, Z), (3.0, 0.0, 3.0), dict(funcao="Pilar")),)),
    (VAO, (((3.0, 0.0, Z), (3.0, 1.0, Z), dict(funcao="Diagonal")),)),
    (VAO, (((3.0, 0.0, Z), (3.0, 5.0, Z), dict(funcao="Banzo inferior")), ((0.0, 5.0, Z), (3.0, 5.0, Z)), ((3.0, 5.0, Z), (6.0, 5.0, Z)))),
], ids=["vão", "transversal solta", "balanço", "piso rotulado", "piso contínuo", "pilar plantado", "diagonal solta", "tesoura apoiada na emenda"])
def test_emendada_sem_apoio_certo_nao_ganha_da_inteira(linha, vizinhas):
    """Partida, a barra nunca passa com mais folga do que lançada inteira, na flexão e na flecha."""
    _p, _e, r, partes = _com_emenda(*linha, *vizinhas)
    p, e = _galpao()
    inteira = _barra(e, linha[0], linha[2], carga_variavel=5.0)
    for u, v, *c in vizinhas:
        _barra(e, u, v, **(c[0] if c else {}))
    q0, = _de(_verificar(p, e), inteira)
    qs = [_de(r, b)[0] for b in partes]
    assert [q.destravado for q in qs] == pytest.approx([q0.comprimento] * 2) and any("emendadas" in a for a in r.avisos)
    for nome in (ve.MX, "Flecha"):
        assert max(_v(q, nome).aproveitamento for q in qs) >= _v(q0, nome).aproveitamento * (1 - 1e-6)


@pytest.mark.parametrize("linha, vizinhas, campos", [
    (((0.0, 0.0, Z), (6.0, 0.0, Z), (12.0, 0.0, Z)), (), {}),                             # no pilar
    (SOBRE_VIGA, (((6.0, 0.0, Z), (6.0, 5.0, Z)),), {}),                                  # sobre a viga de pilar a pilar
    (((0.0, 2.5, Z), (6.0, 2.5, Z), (12.0, 2.5, Z)), [((x, 0.0, Z), (x, 5.0, Z)) for x in (0.0, 6.0, 12.0)], dict(rotula=True)),
], ids=["pilar", "viga", "viga, rotuladas"])
def test_emendada_no_apoio_continua_verificada(linha, vizinhas, campos):
    _p, _e, r, partes = _com_emenda(*linha, *vizinhas, **campos)
    assert all(not _de(r, b)[0].motivo and _de(r, b)[0].verificacoes for b in partes)


@pytest.mark.parametrize("funcao", ["Terça", bm.LONGARINA, "Banzo", "Banzo inferior", "Viga de cobertura"])
def test_emendada_sem_apoio_em_cada_funcao(funcao):
    """Também com uma transversal de 1 m, solta na outra ponta, no nó da emenda. O banzo fora de um nó da treliça não se verifica."""
    for vizinhas in ((), (((3.0, 0.0, Z), (3.0, 1.0, Z)),)):
        _p, _e, r, partes = _com_emenda(*VAO, *vizinhas, funcao=funcao)
        qs = [q for b in partes for q in _de(r, b)]
        assert all(q.motivo == ve.EMENDADA if funcao in ve.BANZOS else q.destravado == pytest.approx(6.0) for q in qs)


def test_emenda_em_no_preso_so_de_lado():
    from estructo.modelo import nos_metalicos as nm
    p, e = _galpao()
    partes = [_barra(e, VAO[0], VAO[1], carga_variavel=5.0), _barra(e, VAO[1], VAO[2], carga_variavel=5.0)]
    e.nos_metalicos.append(nm.NoMetalico("N1", ponto=VAO[1], vinculo=nm.OUTRO, restricoes=(False, True, False, False, False, False)))
    r = _verificar(p, e)
    assert [_de(r, b)[0].destravado for b in partes] == pytest.approx([6.0, 6.0])


def test_escora_articulada_na_cumeeira_continua_verificada():
    """As duas águas não ficam na mesma reta, mas as vigas não giram no nó e recebem as escoras."""
    p, e = _galpao()
    for y in (0.0, 5.0):
        _barra(e, (0.0, y, Z), (3.0, y, 2.3))
        _barra(e, (3.0, y, 2.3), (6.0, y, Z))
    escoras = [_barra(e, (3.0, a, 2.3), (3.0, b, 2.3), articulada_inicio=True, articulada_fim=True, carga_variavel=1.0) for a, b in ((-3.0, 0.0), (0.0, 5.0))]
    _barra(e, (3.0, -3.0, 2.3), (0.0, 0.0, 3.0))
    r = _verificar(p, e)
    assert [_de(r, b)[0].destravado for b in escoras] == pytest.approx([3.0, 5.0])


@pytest.mark.parametrize("montante", [False, True])
def test_tesoura_de_traves_nao_segura_o_banzo_emendado(montante):
    """Nem pelo banzo que chega de través, nem pelo montante de prumo da ponta dela."""
    p, e = _galpao()
    partes = [_barra(e, VAO[0], VAO[1], funcao="Banzo", carga_variavel=5.0), _barra(e, VAO[1], VAO[2], funcao="Banzo", carga_variavel=5.0)]
    _barra(e, (3.0, 0.0, Z), (3.0, 5.0, Z), funcao="Banzo inferior")
    if montante:
        _barra(e, (3.0, 0.0, Z), (3.0, 0.0, 3.0), funcao="Montante")
        _barra(e, (3.0, 0.0, 3.0), (3.0, 5.0, Z), funcao="Banzo")
    for a, b in ((0.0, 3.0), (3.0, 6.0)):
        _barra(e, (a, 5.0, Z), (b, 5.0, Z))
    r = _verificar(p, e)
    assert all(_de(r, b)[0].motivo == ve.EMENDADA for b in partes)


def _trelica(e, partes, diagonais=True):
    """Banzos paralelos de 6 m a 1 m um do outro, com o montante do meio e as duas diagonais; o inferior em `partes` barras."""
    inferior = [_barra(e, a, b, funcao="Banzo inferior", carga_variavel=1.0) for a, b in ([(VAO[0], VAO[1]), (VAO[1], VAO[2])] if partes == 2 else [(VAO[0], VAO[2])])]
    _barra(e, (0.0, 0.0, 3.0), (6.0, 0.0, 3.0), funcao="Banzo")
    _barra(e, (3.0, 0.0, Z), (3.0, 0.0, 3.0), funcao="Montante")
    for x in (0.0, 6.0) if diagonais else ():
        _barra(e, (x, 0.0, Z), (3.0, 0.0, 3.0), funcao="Diagonal")
    return inferior


def _presa_de_lado(e, z=Z):
    """Uma escora na direção Y do nó do meio até um contraventamento."""
    _barra(e, (3.0, 0.0, z), (3.0, 5.0, z), **ROTULADA)
    _barra(e, (0.0, 0.0, z), (3.0, 5.0, z), funcao="Contraventamento")


@pytest.mark.parametrize("diagonais, de_lado, verificada", [(True, True, True), (True, False, False), (False, True, False)],
                         ids=["treliça presa de lado", "treliça solta de lado", "banzos sem diagonais"])
def test_banzo_partido_no_no_da_trelica(diagonais, de_lado, verificada):
    """A treliça segura o nó no plano dela; de lado, o pedaço só vale se algo o segurar, e então flamba como o banzo inteiro (3 m)."""
    p, e = _galpao()
    partes = _trelica(e, 2, diagonais)
    if de_lado:
        _presa_de_lado(e)
    r = _verificar(p, e)
    assert all((not _de(r, b)[0].motivo) == verificada for b in partes)
    if verificada:
        p, e = _galpao()
        inteira, = _trelica(e, 1)
        _presa_de_lado(e)
        q, = _de(_verificar(p, e), inteira)
        assert all(_de(r, b)[0].flambagem == pytest.approx(q.flambagem) for b in partes)


@pytest.mark.parametrize("de_lado", [False, True])
def test_escora_num_plano_so_nao_basta(de_lado):
    """Viga e coluna partidas no meio, com uma escora rotulada no plano XZ até a base do pilar: sem nada na direção Y, contam a linha."""
    p, e = _galpao()
    viga = [_barra(e, VAO[0], VAO[1], carga_variavel=5.0), _barra(e, VAO[1], VAO[2], carga_variavel=5.0)]
    _barra(e, VAO[1], (6.0, 0.0, 0.0), **ROTULADA)
    if de_lado:
        _presa_de_lado(e)
    r = _verificar(p, e)
    assert all(_de(r, b)[0].destravado == pytest.approx(3.0 if de_lado else 6.0) for b in viga)


def test_coluna_barra_com_escora_num_plano_so_conta_a_linha():
    p, e = _galpao()
    _barra(e, (3.0, 0.0, 4.0), (6.0, 0.0, 4.0))
    _barra(e, (0.0, 0.0, 4.0), (3.0, 0.0, 4.0))
    coluna = [_barra(e, (3.0, 0.0, 0.0), (3.0, 0.0, Z)), _barra(e, (3.0, 0.0, Z), (3.0, 0.0, 4.0))]
    _barra(e, VAO[1], (6.0, 0.0, 0.0), **ROTULADA)
    r = _verificar(p, e)
    assert all(_de(r, b)[0].flambagem == pytest.approx((4.0, 4.0)) for b in coluna)


@pytest.mark.parametrize("escoras, verificada", [(((0.0, 1.0),), False), (((3.0, 3.0),), False), (((3.0, 3.0), (3.0, -3.0)), True)],
                         ids=["num eixo", "a 45°", "duas a 45°"])
def test_coluna_presa_por_escoras_em_planta(escoras, verificada):
    """Uma escora segura o nó só ao longo dela, mesmo inclinada nos dois eixos da seção: com 45° em planta, a coluna de 4 m partida a 2 m continua
    livre na perpendicular, com o Pcr do comprimento inteiro."""
    from estructo.modelo import nos_metalicos as nm
    p, e = _galpao()
    x, y = 3.0, 2.5
    coluna = [_barra(e, (x, y, 0.0), (x, y, Z)), _barra(e, (x, y, Z), (x, y, 4.0))]
    _barra(e, (x, 0.0, 4.0), (x, 5.0, 4.0))
    for k, (dx, dy) in enumerate(escoras):
        _barra(e, (x, y, Z), (x + dx, y + dy, Z), **ROTULADA)
        e.nos_metalicos.append(nm.NoMetalico(f"N{k}", ponto=(x + dx, y + dy, Z), vinculo=nm.ENGASTADO))
    r = _verificar(p, e)
    kl = 2.0 if verificada else 4.0
    assert all(_de(r, b)[0].flambagem == pytest.approx((kl, kl)) for b in coluna)


def test_barra_em_linha_com_corrente_nao_e_emenda():
    """A corrente não continua a barra rígida: não há como lançar as duas numa só."""
    p, e = _galpao()
    b = _barra(e, (0.0, 0.0, Z), (3.0, 0.0, Z), **ROTULADA)
    _barra(e, (3.0, 0.0, Z), (6.0, 0.0, Z), funcao=bm.CORRENTE, **ROTULADA)
    _barra(e, (3.0, 0.0, 0.0), (3.0, 0.0, Z))
    assert not _de(_verificar(p, e), b)[0].motivo


@pytest.mark.parametrize("quina", [False, True])
def test_barra_que_so_liga_duas_tercas_emendadas_nao_as_apoia(quina):
    """Nem quando outra barra segue dela em quina, solta na ponta."""
    p, e = _galpao()
    if quina:
        _barra(e, (3.0, 5.0, Z), (3.0, 6.0, 2.5))
    partes = [_barra(e, (a, y, Z), (b, y, Z), funcao="Terça", carga_variavel=5.0) for y in (0.0, 5.0) for a, b in ((0.0, 3.0), (3.0, 6.0))]
    _barra(e, (3.0, 0.0, Z), (3.0, 5.0, Z))
    r = _verificar(p, e)
    assert all(_de(r, b)[0].destravado == pytest.approx(6.0) for b in partes)


def test_escora_rotulada_em_linha_com_a_que_nao_gira():
    """A escora articulada que chega à viga de cobertura está apoiada nela, ainda que a barra seguinte seja contínua no nó; a contínua, não."""
    p, e = _galpao()
    for y in (0.0, 5.0):
        _barra(e, (0.0, y, Z), (3.0, y, 2.3), funcao="Viga de cobertura")
        _barra(e, (3.0, y, 2.3), (6.0, y, Z), funcao="Viga de cobertura")
    escora = _barra(e, (3.0, 0.0, 2.3), (3.0, 5.0, 2.3), **ROTULADA)
    segue = _barra(e, (3.0, 5.0, 2.3), (3.0, 7.0, 2.3), carga_variavel=1.0)
    r = _verificar(p, e)
    assert _de(r, escora)[0].destravado == pytest.approx(5.0) and _de(r, segue)[0].destravado == pytest.approx(7.0)


@pytest.mark.parametrize("inicio, fim, emenda", [(-3.0, 9.0, 3.0), (-3.0, 9.0, 2.0), (-1.0, 7.0, 3.0), (0.0, 12.0, 8.0)])
def test_emendada_que_passa_por_cima_dos_pilares_vale_como_a_inteira(inicio, fim, emenda):
    """D-3508 com D-3731: a emenda no meio do vão não muda a pior flecha da barra que passa por cima dos pilares."""
    piores = []
    for pontos in ((inicio, fim), (inicio, emenda, fim)):
        p, e = _galpao()
        bs = [_barra(e, (a, 0.0, Z), (b, 0.0, Z), carga_variavel=10.0) for a, b in zip(pontos, pontos[1:])]
        r = _verificar(p, e)
        piores.append(max((_flecha_de(r, b) for b in bs), key=lambda v: v.aproveitamento))
    assert (piores[1].solicitante, piores[1].resistente) == pytest.approx((piores[0].solicitante, piores[0].resistente), rel=0.01)


def _piores_da_linha(linhas, nos=(), vizinhas=(), **campos):
    """A pior flecha de cada lançamento da mesma reta; `nos`: x dos nós presos só na vertical."""
    from estructo.modelo import nos_metalicos as nm
    piores = []
    for pontos in linhas:
        p, e = _galpao()
        bs = [_barra(e, (a, 0.0, Z), (b, 0.0, Z), **campos) for a, b in zip(pontos, pontos[1:])]
        for u, v in vizinhas:
            _barra(e, u, v)
        e.nos_metalicos += [nm.NoMetalico(f"N{x:.0f}", ponto=(x, 0.0, Z), vinculo=nm.OUTRO, restricoes=(False, False, True, False, False, False)) for x in nos]
        r = _verificar(p, e)
        piores.append(max((_flecha_de(r, b) for b in bs), key=lambda v: v.aproveitamento))
    return piores


@pytest.mark.parametrize("apoio, emenda, fim", [(16.0, 16.0, 20.0), (18.0, 18.0, 21.0), (20.0, 19.0, 22.0)])
def test_emendada_sobre_apoio_so_de_prumo_vale_como_a_inteira(apoio, emenda, fim):
    """O nó preso só na vertical divide o vão da linha, na emenda ou fora dela: vale o balanço além dele."""
    inteira, partida = _piores_da_linha([(12.0, fim), (12.0, emenda, fim)], [apoio], perfil="W 200 × 59,0", carga_variavel=7.0)
    assert (partida.solicitante, partida.resistente) == pytest.approx((inteira.solicitante, inteira.resistente), rel=0.01)


@pytest.mark.parametrize("vizinhas", [[((15.0, 0.0, Z), (15.0, 5.0, Z)), ((12.0, 5.0, Z), (15.0, 5.0, Z))], [((15.0, 0.0, Z), (15.0, 1.0, Z))]],
                         ids=["testeira", "transversal solta"])
@pytest.mark.parametrize("emenda", [13.0, 14.0])
def test_emenda_no_balanco_com_peca_na_ponta_vale_como_a_inteira(emenda, vizinhas):
    """Barra de x = 6 a 15 por cima do pilar de x = 12, com outra peça na ponta: a emenda no balanço não esconde a descida da ponta."""
    inteira, partida = _piores_da_linha([(6.0, 15.0), (6.0, emenda, 15.0)], vizinhas=vizinhas, perfil="W 200 × 46,1", carga_variavel=12.0)
    assert (partida.solicitante, partida.resistente) == pytest.approx((inteira.solicitante, inteira.resistente), rel=0.01)


@pytest.mark.parametrize("funcao", ["Contraventamento", "Tirante"])
def test_diagonal_do_x_partida_no_cruzamento_flamba_ate_ele(funcao):
    """X de 6 × 2 m em quatro barras: uma diagonal segura a outra no cruzamento, e cada barra flamba no comprimento dela."""
    p, e = _galpao()
    meio, z0, z1 = (3.0, 0.0, 1.0), 0.0, 2.0
    bs = [_barra(e, u, v, perfil="W 150 × 13,0", funcao=funcao)
          for u, v in (((0.0, 0.0, z0), meio), (meio, (6.0, 0.0, z1)), ((0.0, 0.0, z1), meio), (meio, (6.0, 0.0, z0)))]
    r = _verificar(p, e)
    assert [lk for b in bs for q in _de(r, b) for lk in q.flambagem] == pytest.approx([10 ** 0.5] * 8)


@pytest.mark.parametrize("funcao", ["Terça", "Longarina"])
def test_terca_emendada_com_testeira_alem_do_apoio_de_prumo(funcao):
    """De x = 6 a 20 com apoio só de prumo em x = 14 e testeira na ponta, emendada em x = 13: vale o balanço de 6 m, como na inteira."""
    vizinhas = [((20.0, 0.0, Z), (20.0, 5.0, Z)), ((12.0, 5.0, Z), (20.0, 5.0, Z))]
    inteira, partida = _piores_da_linha([(6.0, 20.0), (6.0, 13.0, 20.0)], [14.0], vizinhas, perfil="W 200 × 46,1", funcao=funcao, carga_variavel=6.0)
    assert (partida.solicitante, partida.resistente) == pytest.approx((inteira.solicitante, inteira.resistente), rel=0.01)


@pytest.mark.parametrize("emenda", [14.5, 16.5, 19.5])
def test_a_emenda_da_terca_nao_e_ponta_de_balanco(emenda):
    """Terça de x = 0 a 20 com testeira na ponta: a parte de fora segue contínua pela emenda, e a flecha é a da inteira."""
    vizinhas = [((20.0, 0.0, Z), (20.0, 5.0, Z)), ((12.0, 5.0, Z), (20.0, 5.0, Z))]
    inteira, partida = _piores_da_linha([(0.0, 20.0), (0.0, emenda, 20.0)], (), vizinhas, perfil="W 200 × 46,1", funcao="Terça", carga_variavel=2.0)
    assert (partida.solicitante, partida.resistente) == pytest.approx((inteira.solicitante, inteira.resistente), rel=0.03)


@pytest.mark.parametrize("no_meio, livre", [(None, 40 ** 0.5), ("Corrente", 40 ** 0.5), ("Mão-francesa", 40 ** 0.5), ("Contraventamento", 10 ** 0.5)])
@pytest.mark.parametrize("funcao", ["Contraventamento", "Tirante"])
def test_diagonal_emendada_so_encurta_com_quem_a_segura(funcao, no_meio, livre):
    """Diagonal de 6 × 2 m em duas barras: a corrente e a mão-francesa na emenda não a seguram."""
    p, e = _galpao()
    meio = (3.0, 0.0, 1.0)
    bs = [_barra(e, u, v, perfil="W 150 × 13,0", funcao=funcao) for u, v in (((0.0, 0.0, 0.0), meio), (meio, (6.0, 0.0, 2.0)))]
    if no_meio:
        _barra(e, meio, (3.0, 1.0, 1.0), funcao=no_meio)
    r = _verificar(p, e)
    assert [lk for b in bs for q in _de(r, b) for lk in q.flambagem] == pytest.approx([livre] * 4)


@pytest.mark.parametrize("emenda, cargas_em", [(12.5, (13.0, 16.0)), (14.0, (13.0, 15.0, 16.0)), (14.5, (13.0, 14.5, 16.0))])
def test_beiral_da_terca_emendada_com_pecas_no_caminho(emenda, cargas_em):
    """Beiral de x = 12 a 16 com peças que ligam duas terças, no caminho e na ponta: a pior flecha é a da terça inteira."""
    piores = []
    for pontos in ((6.0, 16.0), (6.0, emenda, 16.0)):
        p, e = _galpao()
        bs = [_barra(e, (a, y, Z), (b, y, Z), funcao="Terça", perfil="W 200 × 46,1", carga_variavel=6.0)
              for y in (0.0, 5.0) for a, b in zip(pontos, pontos[1:])]
        for x in cargas_em:
            _barra(e, (x, 0.0, Z), (x, 5.0, Z))
        r = _verificar(p, e)
        piores.append(max((_flecha_de(r, b) for b in bs), key=lambda v: v.aproveitamento))
    assert piores[0].resistente == pytest.approx(8000 / 250)
    assert (piores[1].solicitante, piores[1].resistente) == pytest.approx((piores[0].solicitante, piores[0].resistente), rel=0.01)


def test_o_balanco_ate_a_rotula_da_terca_se_mede():
    """Terça de x = 0 a 14, articulada no fim com a que segue até x = 20, numa testeira que só liga terças: vale o balanço de 2 m até a rótula."""
    from estructo.modelo import nos_metalicos as nm
    p, e = _galpao()
    terca = dict(funcao="Terça", perfil="W 200 × 46,1", carga_variavel=10.0)
    b = _barra(e, (0.0, 0.0, Z), (14.0, 0.0, Z), articulada_fim=True, **terca)
    _barra(e, (14.0, 0.0, Z), (20.0, 0.0, Z), articulada_inicio=True, **terca)
    _barra(e, (0.0, 5.0, Z), (14.0, 5.0, Z), **terca)
    e.nos_metalicos.append(nm.NoMetalico("N20", ponto=(20.0, 0.0, Z), vinculo=nm.OUTRO, restricoes=(True, True, True, False, False, False)))
    _barra(e, (14.0, 0.0, Z), (14.0, 5.0, Z))
    r = _verificar(p, e)
    assert any(_v(q, "Flecha").resistente == pytest.approx(4000 / 250) for q in _de(r, b))


# --- MET.20t: a flecha entre os apoios certos (D-3731) --------------------------------------------------------------------
def _pelos_nos(lancamentos, xs, apoios, vizinhas=(), y=0.0, **campos):
    """De cada lançamento da mesma reta, [(função, x inicial, x final)], a pior flecha e a tirada da descida dos nós de `xs` entre os `apoios`,
    com o dobro do vão além do último: (mm, limite em mm)."""
    saida = []
    for barras in lancamentos:
        p, e = _galpao()
        bs = [_barra(e, (a, y, Z), (b, y, Z), funcao=f, **campos) for f, a, b in barras]
        for u, v, *c in vizinhas:
            _barra(e, (*u, Z)[:3], (*v, Z)[:3], **(c[0] if c else {}))
        snap = cargas.carregar_portico(p, e, portico.gerar(p, e))
        resultados = cm.resolver_casos(snap)
        verificador = ve.Verificador(p, e, (snap, resultados))
        r = verificador.resultado()
        nos = {round(n.x, 3): n.id for n in snap.nos if abs(n.y - y) < 1e-6 and abs(n.z - Z) < 1e-6}
        limite = 250 if barras[0][0] != "Barra" else 350
        nos_ = (0.0, 0.0)
        for rara in verificador.raras:
            w = {x: -1000 * sum(f * resultados[c].deslocamentos[nos[x]][2] for c, f in rara.parcelas) for x in (*xs, *apoios)}
            for x in xs:
                antes, depois = max(a for a in apoios if a < x), min((a for a in apoios if a > x), default=None)
                if depois is None:
                    d, vao = w[x] - w[antes], 2000 * (max(xs) - antes)
                else:
                    d, vao = w[x] - w[antes] - (w[depois] - w[antes]) * (x - antes) / (depois - antes), 1000 * (depois - antes)
                nos_ = max(nos_, (abs(d), vao / limite), key=lambda q: q[0] / q[1] if q[1] else 0.0)
        saida.append((max((_flecha_de(r, b) for b in bs), key=lambda v: v.aproveitamento), nos_))
    return saida


@pytest.mark.parametrize("funcao", ["Terça", "Longarina"])
def test_pecas_soltas_no_meio_nao_partem_o_vao_da_terca(funcao):
    """Vão de 8 m entre o pilar de x = 12 e a testeira de x = 20, com pilares nas pontas dela, e peças soltas no caminho: a flecha é a do vão, inteira ou emendada."""
    pilares = (((20.0, y, 0.0), (20.0, y, Z), dict(funcao="Pilar")) for y in (-1.0, 5.0))
    vizinhas = [((20.0, -1.0), (20.0, 5.0)), *pilares, ((12.0, 5.0), (20.0, 5.0)), *(((x, 0.0), (x, 1.0)) for x in (13.5, 15.0, 16.5, 18.0))]
    for v, (d, limite) in _pelos_nos([[(funcao, 6.0, 20.0)], [(funcao, 6.0, 17.0), (funcao, 17.0, 20.0)]], (13.5, 15.0, 16.5, 18.0), (6.0, 12.0, 20.0),
                                     vizinhas, perfil="W 200 × 46,1", carga_variavel=16.0):
        assert v.resistente == pytest.approx(limite) == 32.0 and d > limite
        assert d <= v.solicitante * 1.001 <= 1.02 * d


@pytest.mark.parametrize("vigas", ["W 610 × 155,0", "W 310 × 38,7"], ids=["rígidas", "flexíveis"])
@pytest.mark.parametrize("partes", [(0.0, 10.0), (0.0, 5.0, 10.0)], ids=["inteira", "emendada"])
def test_barra_por_cima_de_vigas_mede_o_balanco(partes, vigas):
    """«Barra» de x = 0 a 10 sobre vigas de pilar a pilar em x = 0, 6 e 12: vale o balanço de 4 m além da viga de x = 6."""
    vizinhas = [((x, 0.0), (x, 5.0), dict(perfil=vigas)) for x in (0.0, 6.0, 12.0)]
    barras = [("Barra", a, b) for a, b in zip(partes, partes[1:])]
    (v, (d, limite)), = _pelos_nos([barras], (10.0,), (0.0, 6.0), vizinhas, y=2.5, perfil="W 150 × 13,0", carga_variavel=1.0)
    assert limite == pytest.approx(8000 / 350) and d > limite
    assert v.aproveitamento >= 0.999 * d / limite


def test_beiral_da_terca_que_segue_com_outra_funcao():
    """Terça até x = 13 que segue em «Barra» ou «Viga de cobertura» até 15, sobre vigas de cobertura, com peças soltas: vale o balanço de 3 m."""
    vizinhas = [((x, 0.0), (x, 5.0), dict(perfil="W 610 × 155,0", funcao="Viga de cobertura")) for x in (0.0, 6.0, 12.0)] + [
        ((x, 2.5), (x, 3.5)) for x in (14.0, 15.0)]
    lancamentos = [[("Terça", 0.0, 13.0), (f, 13.0, 15.0)] for f in ("Terça", "Viga de cobertura", "Barra")]
    for v, (d, limite) in _pelos_nos(lancamentos, (13.0, 14.0, 15.0), (0.0, 6.0, 12.0), vizinhas, y=2.5, perfil="W 150 × 13,0", carga_variavel=2.0):
        assert v.aproveitamento >= 0.999 * d / limite > 1.0


def test_secundaria_entre_pilar_e_viga_flexivel_nao_e_balanco():
    """A barra de um pilar a uma viga que se apoia em outras: a viga a segura, e vale o vão de 6 m."""
    vizinhas = [((0.0, 0.0), (0.0, 5.0)), ((6.0, 0.0), (6.0, 5.0))]
    (v, _nos), = _pelos_nos([[("Barra", 0.0, 6.0)]], (), (0.0,), vizinhas, y=2.5, perfil="W 310 × 38,7", carga_variavel=5.0)
    assert v.resistente == pytest.approx(6000 / 350)


@pytest.mark.parametrize("pontas", [(0.0, 5.0), (-1.0, 6.0)], ids=["sem balanços", "com balanços"])
def test_secundaria_curta_sobre_viga_apoiada_em_vigas_nao_e_balanco(pontas):
    """A secundária de 1 m acaba numa viga que se apoia em duas de pilar a pilar, com ou sem balanço nas pontas: a viga a segura."""
    p, e = _galpao()
    for y in (0.0, 5.0):
        _barra(e, (0.0, y, Z), (6.0, y, Z), perfil="W 610 × 155,0")
    _barra(e, (0.0, 0.0, Z), (0.0, 5.0, Z), perfil="W 610 × 155,0")
    _barra(e, (1.0, pontas[0], Z), (1.0, pontas[1], Z), carga_variavel=15.0)
    b = _barra(e, (0.0, 2.5, Z), (1.0, 2.5, Z), perfil="W 200 × 46,1", carga_variavel=2.0)
    assert _flecha_de(_verificar(p, e), b).aproveitamento < 0.1


@pytest.mark.parametrize("barras, xs, apoios, vizinhas, perfil, carga, reprova", [
    ([("Terça", 6.0, 7.5), ("Viga de cobertura", 8.5, 7.5), ("Viga de cobertura", 9.0, 8.5), ("Terça", 10.0, 9.0)], (7.5, 8.5, 9.0, 10.0), (6.0,),
     [((10.0, 5.0), (6.0, 5.0), dict(funcao="Terça", perfil="W 200 × 46,1")), ((10.0, 5.0), (10.0, 0.0), dict(funcao="Viga de cobertura", perfil="W 200 × 46,1"))],
     "W 200 × 46,1", 10.0, True),
    ([("Viga de cobertura", 7.0, 6.0), ("Viga de cobertura", 7.0, 9.0), ("Terça", 9.0, 10.0)], (7.0, 9.0, 10.0), (6.0,), [], "W 310 × 38,7", 6.0, False)],
    ids=["ligada na ponta", "solta"])
def test_o_sentido_das_barras_da_linha_nao_muda_o_apoio(barras, xs, apoios, vizinhas, perfil, carga, reprova):
    """Balanço de 4 m do pilar de x = 6, com funções misturadas: lançadas num sentido ou no outro, a mesma flecha, e a barra que continua a linha
    não vale de apoio."""
    direto = [(f, min(a, b), max(a, b)) for f, a, b in barras]
    medidas = _pelos_nos([barras, direto, [(f, b, a) for f, a, b in direto]], xs, apoios, vizinhas, perfil=perfil, carga_variavel=carga)
    assert len({round(v.aproveitamento, 6) for v, _nos in medidas}) == 1
    v, (d, limite) = medidas[0]
    assert (v.aproveitamento > 1.0) is reprova and (reprova or v.aproveitamento == pytest.approx(d / limite, rel=0.01))


@pytest.mark.parametrize("sobra", [0.0, 0.5])
@pytest.mark.parametrize("ys", [(0.0, 5.0), (0.0, 2.5, 5.0)], ids=["dois", "três"])
@pytest.mark.parametrize("funcao", ["Barra", "Viga de cobertura", "Terça"])
def test_marquise_de_balancos_ligados_pela_testeira(funcao, ys, sobra):
    """Balanços de 2 m a partir de pilares ou de uma viga entre eles, com testeira nas pontas: ela pende deles, e cada um se mede como balanço."""
    p, e = _galpao()
    if len(ys) > 2:
        _barra(e, (0.0, 0.0, Z), (0.0, 5.0, Z), perfil="W 610 × 155,0", funcao="Viga de cobertura")
    bs = [_barra(e, (0.0, y, Z), (-2.0, y, Z), perfil="W 200 × 46,1", funcao=funcao, carga_variavel=15.0) for y in ys]
    _barra(e, (-2.0, -sobra, Z), (-2.0, 5.0 + sobra, Z), perfil="W 200 × 46,1", carga_variavel=4.0)
    r = _verificar(p, e)
    limite = 4000 / (350 if funcao == "Barra" else 250)
    assert all(_flecha_de(r, b).resistente == pytest.approx(limite) and _flecha_de(r, b).aproveitamento > 1.0 for b in bs)


@pytest.mark.parametrize("na_ponta", ["testeira", "testeira com sobra", "corrente"])
@pytest.mark.parametrize("ys", [(0.0,), (0.0, 5.0), (0.0, 2.5, 5.0)], ids=["um", "dois", "três"])
@pytest.mark.parametrize("graus", [0, 29, 31, 45])
def test_braco_inclinado_em_balanco_nao_e_escora(graus, ys, na_ponta):
    """Braços de 3 m em planta que saem de pilares: com a inclinação que for, o que liga as pontas pende deles, e cada um se mede como balanço.
    Só com o esforço normal o nó da ponta não se equilibra: a força do braço tem parte horizontal, que nada segura."""
    p, e = _galpao()
    topo = Z + 3.0 * math.tan(math.radians(graus))
    if len(ys) > 2:
        _barra(e, (0.0, 0.0, Z), (0.0, 5.0, Z), perfil="W 610 × 155,0", funcao="Viga de cobertura")
    bs = [_barra(e, (0.0, y, Z), (-3.0, y, topo), perfil="W 200 × 46,1", carga_variavel=8.0) for y in ys]
    if na_ponta != "corrente":
        sobra = 1.0 if na_ponta == "testeira com sobra" or len(ys) == 1 else 0.0
        _barra(e, (-3.0, -sobra, topo), (-3.0, ys[-1] + sobra, topo), perfil="W 150 × 13,0", carga_variavel=1.0)
    elif len(ys) > 1:
        _barra(e, (-3.0, 0.0, topo), (-3.0, 5.0, topo), perfil="W 150 × 13,0", funcao=bm.CORRENTE)
    r = _verificar(p, e)
    L = 3000 / math.cos(math.radians(graus))
    for b in bs:
        assert _flecha_de(r, b).resistente == pytest.approx(2 * L / 350, rel=1e-3)
        assert _flecha_de(r, b).aproveitamento > 1.0


@pytest.mark.parametrize("pe", [-1.2, -1.5, -2.0])
def test_viga_presa_por_escora_na_ponta_passa(pe):
    """A escora que desce da ponta da viga ao pilar a sustenta: N·sen α = carga. Medida também como balanço, a ponta quase não desce."""
    p, e = _galpao()
    b = _barra(e, (0.0, 0.0, Z), (-2.0, 0.0, Z), perfil="W 200 × 46,1", carga_variavel=8.0)
    _barra(e, (-2.0, 0.0, Z), (0.0, 0.0, Z + pe), perfil="W 200 × 46,1")
    assert _flecha_de(_verificar(p, e), b).aproveitamento < 0.5


def _descida(p, e, onde) -> float:
    """A maior descida (mm) do nó do pórtico nas combinações raras, sem passar pela conta da flecha."""
    snap = cargas.carregar_portico(p, e, portico.gerar(p, e))
    res = cm.resolver_casos(snap)
    raras = ve.Verificador(p, e, (snap, res)).raras
    no = next(n.id for n in snap.nos if math.dist((n.x, n.y, n.z), onde) < 1e-3)
    return max(-1000 * sum(f * res[c].deslocamentos[no][2] for c, f in r.parcelas) for r in raras)


@pytest.mark.parametrize("escora", ["Barra", "Diagonal", "Montante"])
@pytest.mark.parametrize("funcao", ["Barra", "Viga de cobertura", "Terça", "Longarina"])
@pytest.mark.parametrize("h", [0.7, 1.0, 1.3])
def test_escora_presa_em_viga_que_cede_de_lado_nao_esconde_a_descida(h, funcao, escora):
    """O empuxo da escora dobra a viga de borda no eixo fraco, e a ponta do balanço de 2 m desce: vale a descida do nó sobre 2·L/350."""
    p, e = _galpao()
    for z in (Z, Z - h):
        _barra(e, (0.0, 0.0, z), (0.0, 5.0, z), perfil="W 410 × 60,0")
    b = _barra(e, (0.0, 2.5, Z), (-2.0, 2.5, Z), perfil="W 200 × 46,1", funcao=funcao, carga_variavel=10.0)
    _barra(e, (-2.0, 2.5, Z), (0.0, 2.5, Z - h), perfil="W 200 × 46,1", funcao=escora)
    desce = _descida(p, e, (-2.0, 2.5, Z))
    w = _flecha_de(_verificar(p, e), b)
    limite = 4000 / (350 if funcao == "Barra" else 250)
    assert desce > limite and w.solicitante == pytest.approx(desce, rel=0.1) and w.resistente == pytest.approx(limite)


def test_escora_no_plano_da_viga_vale_igual_no_espelho():
    """Viga de 4 m com uma escora rasa no meio e outra na ponta: para um lado ou para o outro do galpão, a mesma flecha."""
    lados = []
    for x0, s in ((0.0, -1.0), (12.0, 1.0)):
        p, e = _galpao()
        b = _barra(e, (x0, 0.0, Z), (x0 + 4 * s, 0.0, Z), perfil="W 200 × 46,1", carga_variavel=30.0)
        _barra(e, (x0 + 2 * s, 0.0, Z), (x0, 0.0, Z - 0.5), perfil="W 200 × 46,1")
        _barra(e, (x0 + 4 * s, 0.0, Z), (x0, 0.0, 0.4), perfil="W 200 × 46,1")
        lados.append(_flecha_de(_verificar(p, e), b).aproveitamento)
    assert lados[0] == pytest.approx(lados[1], rel=1e-3) and lados[0] > 1.0


@pytest.mark.parametrize("graus", [20, 28, 32, 45])
def test_bracos_que_se_encontram_na_ponta_nao_se_apoiam_um_no_outro(graus):
    """Dois braços de dois pilares, em quina e com qualquer inclinação: a ponta desce como o balanço, e vale a descida do nó sobre 2·L/350."""
    p, e = _galpao()
    plano = math.hypot(3.0, 2.5)
    ponta = (-3.0, 2.5, round(Z + plano * math.tan(math.radians(graus)), 3))
    bs = [_barra(e, (0.0, y, Z), ponta, perfil="W 200 × 46,1", carga_variavel=8.0) for y in (0.0, 5.0)]
    desce, r, L = _descida(p, e, ponta), _verificar(p, e), 1000 * math.dist((0.0, 0.0, Z), ponta)
    for w in (_flecha_de(r, b) for b in bs):
        assert w.solicitante == pytest.approx(desce, rel=0.05) and w.resistente == pytest.approx(2 * L / 350, rel=1e-3) and w.aproveitamento > 1.0


def test_console_trelicado_mede_o_balanco():
    """Treliça de 5 m por 0,4 m presa num pilar só: o banzo de cima se mede como balanço, pela descida do nó da ponta."""
    p, e = _galpao()
    x = [-float(k) for k in range(6)]
    b = _barra(e, (0.0, 0.0, Z), (-5.0, 0.0, Z), perfil="W 150 × 13,0", carga_variavel=8.0)
    _barra(e, (0.0, 0.0, Z - 0.4), (-5.0, 0.0, Z - 0.4), perfil="W 150 × 13,0", funcao="Banzo inferior")
    for k in range(1, 6):
        _barra(e, (x[k], 0.0, Z), (x[k], 0.0, Z - 0.4), perfil="W 150 × 13,0", funcao="Montante")
        _barra(e, (x[k], 0.0, Z), (x[k - 1], 0.0, Z - 0.4), perfil="W 150 × 13,0", funcao="Diagonal")
    w = _flecha_de(_verificar(p, e), b)
    assert w.solicitante == pytest.approx(_descida(p, e, (-5.0, 0.0, Z)), rel=0.05) and w.resistente == pytest.approx(10000 / 350)


# --- D-4125: cantoneira que trabalha como viga ----------------------------------------------------------------------
L4, ROTULADA = 'L 4" × 3/8"', {"articulada_inicio": True, "articulada_fim": True}


def _cantoneira_com(*barras, **dela):
    p, e = _galpao()
    t = _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0), perfil=L4, **ROTULADA, **dela)
    for i, f, extra in barras:
        _barra(e, i, f, **ROTULADA, **extra)
    return p, e, t


def test_cantoneira_que_apoia_outra_barra_fica_sem_verificacao():
    """A barra que chega ao meio do vão deixa nela 10·5/2 = 25 kN: 1,5·25·6/4 = 56 kN·m, que a conta só com a força axial não via."""
    p, e, t = _cantoneira_com(((0.0, 5.0, 2.0), (6.0, 5.0, 2.0), {}), ((3.0, 0.0, 2.0), (3.0, 5.0, 2.0), {"carga_variavel": 10.0}))
    r = _verificar(p, e)
    q, = _de(r, t)
    assert not q.verificado and q.motivo == ve.SEM_FLEXAO_DE_L and q in r.sem_verificacao and q.aproveitamento is None
    v = _verificador(p, e)
    k = next(k for k, x in enumerate(v.pecas) if x.elemento.id == t.id)
    assert np.abs(v._esforcos(k)[..., 4:]).max() > 56.0                                          # noqa: SLF001


def _verificador(p, e):
    s = cargas.carregar_portico(p, e, portico.gerar(p, e))
    return ve.Verificador(p, e, (s, cm.resolver_casos(s)))


def test_cantoneira_com_carga_de_outra_origem_fica_sem_verificacao():
    """A carga que não está gravada na barra (telha, laje de steel deck, vento) chega pelo snapshot, com a origem de quem a deu."""
    from dataclasses import replace

    from estructo.analitico import contrato as ct
    p, e, t = _cantoneira_com()
    s = cargas.carregar_portico(p, e, portico.gerar(p, e))
    barra = next(b for b in s.barras if b.origem and b.origem[0].elemento_id == t.id)
    origem = (ct.OrigemAnalitica("outra", 1, "carga", None, 1, 1, "cargas_lancadas"),)
    distribuida = replace(s, cargas=(*s.cargas, ct.CargaBarra("Q1", "Variável", barra.id, (0.0, 0.0, -5.0), origem)))
    pontual = replace(s, cargas_concentradas=(*s.cargas_concentradas,
                                              ct.CargaConcentrada("P1", "Variável", barra.id, 2.0, (0.0, 0.0, -5.0), (0.0, 0.0, 0.0), origem)))
    na_ponta = replace(s, cargas_concentradas=(*s.cargas_concentradas,
                                               ct.CargaConcentrada("P1", "Variável", barra.id, 0.0, (0.0, 0.0, -5.0), (0.0, 0.0, 0.0), origem)))
    ao_longo = replace(s, cargas=(*s.cargas, ct.CargaBarra("Q1", "Variável", barra.id, (5.0, 0.0, 0.0), origem)))
    for snap, sem in ((s, False), (distribuida, True), (pontual, True), (na_ponta, False), (ao_longo, False)):
        q, = _de(ve.verificar(p, e, (snap, cm.resolver_casos(snap))), t)
        assert (q.motivo == ve.SEM_FLEXAO_DE_L) is sem, q.motivo


def test_cantoneira_so_com_o_peso_segue_verificada():
    p, e, t = _cantoneira_com()
    q, = _de(_verificar(p, e), t)
    assert q.verificado and any("peso próprio" in a for a in q.avisos)


def test_trocar_a_viga_carregada_por_cantoneira_nao_passa():
    p, e, t, _r = _travessa()
    v = _verificador(p, e)
    k = next(k for k, x in enumerate(v.pecas) if x.elemento.id == t.id)
    assert not v.peca(k, L4).verificado


def test_cantoneira_fletida_pelo_guarda_corpo_fica_sem_verificacao():
    """O guarda-corpo e a escada marinheiro somam a força por fora do pórtico: 1 kN·m no meio do vão já é flexão; só força axial, não."""
    p, e, t = _cantoneira_com()
    v = _verificador(p, e)
    k = next(k for k, x in enumerate(v.pecas) if x.elemento.id == t.id)
    zero = np.zeros_like(v._estacoes[k][2][0])                                                   # noqa: SLF001
    for coluna, flete in ((0, False), (4, True), (5, True)):
        mais = zero.copy()
        mais[len(mais) // 2, coluna] = 1.0
        v._da_escada[k] = zero, mais                                                             # noqa: SLF001
        assert v._flete(k) is flete                                                              # noqa: SLF001
