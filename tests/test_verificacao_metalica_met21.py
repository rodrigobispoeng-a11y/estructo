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
