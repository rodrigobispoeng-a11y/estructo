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
