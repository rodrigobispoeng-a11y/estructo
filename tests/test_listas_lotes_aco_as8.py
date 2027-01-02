"""AS.8: listas de material em planilha, peso e centro de gravidade, lote e fase por peça e busca salva com nome.

Contas à mão com o galpão da MET.20c: 6 pilares HP 250 × 62,0 de 7 m e 4 vigas W 310 × 38,7 de dois vãos de 6 m, ou 8 peças de viga.
"""
from __future__ import annotations

import copy
import math
import random
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
import pytest
from test_macros_de_ligacao_met28 import g  # noqa: F401
from test_macros_de_ligacao_met28c import cortar, tesoura  # noqa: F401
from test_pecas_soldadas_met25 import _chapa, obra  # noqa: F401
from test_vistas_de_trabalho_met20c import _galpao

from estructo.aco import fabricacao as fb
from estructo.aplicacao import catalogo as cat
from estructo.aplicacoes import listas_aco as li
from estructo.aplicacoes import planilha_aco as pl
from estructo.geometria.centro_de_massa import centro
from estructo.modelo import arquivo_provisorio as ap
from estructo.modelo import comandos as cm
from estructo.modelo import duplicar_edificio, validar
from estructo.modelo import lotes_aco as la

ACO = 7850.0


@pytest.fixture
def galpao():
    p, e = _galpao()
    return p, e, cm.Historico(p)


def _por(todas, **campos):
    return [p for p in todas if all(getattr(p, k) == v for k, v in campos.items())]


def _busca(*condicoes, todas=True, nome=""):
    return la.BuscaSalva(nome, [la.CondicaoDeBusca(*c) for c in condicoes], todas)


# --- o centro de um corpo de faces planas -------------------------------------------------------------------------------
def _prisma(contorno, z0, z1):
    b = [np.array([(x, y, z) for x, y in contorno], float) for z in (z0, z1)]
    n = len(contorno)
    return [b[0][::-1], b[1], *(np.array([b[0][k], b[0][(k + 1) % n], b[1][(k + 1) % n], b[1][k]]) for k in range(n))]


L = [(0, 0), (100, 0), (100, 20), (20, 20), (20, 100), (0, 100)]
# 100 × 20 com centro (50; 10) e 20 × 80 com centro (10; 60): A = 3600, x = (2000 · 50 + 1600 · 10) / 3600 = 32,222; y igual, pela simetria


def test_centro_do_prisma_em_l():
    c, v = centro(_prisma(L, 0, 30))
    assert c == pytest.approx((116000 / 3600, 116000 / 3600, 15.0)) and v == pytest.approx(3600 * 30)


def test_centro_nao_depende_do_sentido_das_faces():
    faces = _prisma(L, 0, 30)
    sorteio = random.Random(8)
    for _ in range(20):
        c, v = centro([f[::-1] if sorteio.random() < 0.5 else f for f in faces])
        assert c == pytest.approx((116000 / 3600, 116000 / 3600, 15.0)) and v == pytest.approx(3600 * 30)


def test_centro_de_dois_corpos_e_de_corpo_com_boca():
    a, b = _prisma([(0, 0), (10, 0), (10, 10), (0, 10)], 0, 10), _prisma([(100, 0), (110, 0), (110, 10), (100, 10)], 0, 30)
    c, v = centro([*a, *b])                                      # volumes 1000 e 3000
    assert v == pytest.approx(4000) and c == pytest.approx(((5 + 3 * 105) / 4, 5, (5 + 3 * 15) / 4))
    fora, dentro = [(0, 0), (40, 0), (40, 40), (0, 40)], [(10, 10), (30, 10), (30, 20), (10, 20)]
    tubo, miolo = _prisma(fora, 0, 100), _prisma(dentro, 0, 100)
    # as paredes de dentro olham para o vazio; as bocas ficam nas duas tampas
    c, v = centro([*tubo, *(f[::-1] for f in miolo[2:])], [(0, miolo[0]), (1, miolo[1])])
    assert v == pytest.approx((1600 - 200) * 100)
    assert c == pytest.approx((20, (1600 * 20 - 200 * 15) / 1400, 50))


def test_superficie_aberta_fica_com_o_centro_da_caixa():
    c, v = centro(_prisma(L, 0, 30)[1:])
    assert v == 0.0 and c == pytest.approx((50, 50, 15))


# --- as peças, o peso e o centro ----------------------------------------------------------------------------------------
def test_pecas_do_galpao_somam_a_lista_da_prancha(galpao):
    p, e, _h = galpao
    f = fb.fabricacao(e, p.criterios)
    todas = li.pecas(e, p.criterios, f)
    assert (len(_por(todas, funcao="Pilar")), len(_por(todas, funcao="Viga"))) == (6, 8) and len(todas) == 14
    arruelas = sum(n * c.peso for c, n in f.quantas.items() if c.prefixo == fb.ARRUELA)
    assert sum(x.peso for x in todas) + arruelas == pytest.approx(f.peso)
    assert len({x.chave for x in todas}) == 14 and {x.pavimento for x in _por(todas, funcao="Viga")} == {"Mezanino", "Cobertura"}


def test_centro_do_pilar_e_da_viga_a_mao(galpao):
    p, e, _h = galpao
    todas = li.pecas(e, p.criterios)
    [p4] = _por(todas, nome="P4")
    # chapa de base 480 × 360 × 25 com quatro furos de 27, sobre 50 mm de argamassa; o perfil vai do topo dela a 7,00 m
    base = (0.480 * 0.360 - math.pi * 0.027 ** 2) * 0.025 * ACO
    perfil = 62.0 * 6.925
    assert p4.peso == pytest.approx(base + perfil, abs=0.01)
    assert p4.centro == pytest.approx((0.0, 5.0, (base * 0.0625 + perfil * (0.075 + 6.925 / 2)) / (base + perfil)), abs=1e-4)
    v1 = _por(todas, nome="V1", pavimento="Mezanino")            # topo no nível: 4,00 − 0,310 / 2, no meio de cada vão
    assert sorted(x.centro[0] for x in v1) == pytest.approx([3.0, 9.0], abs=1e-6)
    assert v1[0].centro[1:] == pytest.approx((0.0, 4.0 - 0.155), abs=1e-6)


def test_peso_e_centro_das_escolhidas(galpao):
    p, e, _h = galpao
    todas = li.pecas(e, p.criterios)
    conta = li.pesar(_por(todas, funcao="Viga"))                 # as oito, simétricas no galpão: meio de 12 × 5 m e das duas cotas
    assert conta.quantidade == 8 and conta.peso == pytest.approx(8 * _por(todas, funcao="Viga")[0].peso)
    assert conta.centro == pytest.approx((6.0, 2.5, (4.0 + 7.0) / 2 - 0.155), abs=1e-6)
    assert li.pesar([]).centro is None


def test_chapa_soldada_entra_no_peso_e_no_centro_do_pilar(obra):  # noqa: F811
    p, e, _h, _v = obra
    from estructo.aplicacoes import lancar_pecas as lp
    antes = next(x for x in li.pecas(e, p.criterios) if x.nome == "P1")
    c = _chapa(obra, (-0.1, 1.0), (0.1, 1.3), espessura=12.5, onde=lp.FACE_DA_FRENTE)
    [depois] = [x for x in li.pecas(e, p.criterios) if e.pilares[0].id in x.ids]
    chapa = 0.2 * 0.3 * 0.0125 * ACO                             # na face da mesa, a 123 mm do eixo, mais meia espessura
    assert set(depois.ids) == {e.pilares[0].id, c.id} and depois.peso == pytest.approx(antes.peso + chapa, abs=0.01)
    y = -chapa * (0.123 + 0.00625) / depois.peso
    z = (antes.peso * antes.centro[2] + chapa * 1.15) / depois.peso
    assert depois.centro == pytest.approx((0.0, y, z), abs=1e-4)
    assert depois.chave == f"{e.pilares[0].id}#1"                # a do principal: soldar uma chapa não tira o pilar do lote


def test_chapa_solta_e_uma_peca(obra):  # noqa: F811
    p, e, _h, _v = obra
    c = _chapa(obra, (2.0, 0.5), (2.3, 0.8), espessura=9.5)
    [x] = [x for x in li.pecas(e, p.criterios) if x.ids == (c.id,)]
    assert (x.funcao, x.perfil, x.chave) == ("Chapa", "Ch 300 × 300 × 9,5", f"{c.id}#1")
    assert x.peso == pytest.approx(0.3 * 0.3 * 0.0095 * ACO) and x.centro == pytest.approx((2.15, 0.0, 0.65), abs=1e-6)


def test_tesoura_e_uma_peca_no_meio_do_vao():
    from tests.test_macros_metalicas_met20d import VAO, _tesoura
    from tests.test_macros_metalicas_met20d import _galpao as _galpao_de_macros
    p, e = _galpao_de_macros()
    _tesoura(e)
    f = fb.fabricacao(e, p.criterios)
    todas = li.pecas(e, p.criterios, f)
    das_tesouras = [x for x in todas if len(x.perfis) > 5]
    assert das_tesouras and all(len(set(x.ids)) >= len(x.perfis) for x in das_tesouras)
    for x in das_tesouras:
        assert min(abs(x.centro[k] - VAO / 2) for k in (0, 1)) < 1e-3         # simétrica
    arruelas = sum(n * c.peso for c, n in f.quantas.items() if c.prefixo == fb.ARRUELA)
    assert sum(x.peso for x in todas) + arruelas == pytest.approx(f.peso)


def _confere_a_soma(e, criterios=()):
    f = fb.fabricacao(e, criterios)
    todas = li.pecas(e, criterios, f)
    arruelas = [(n, c) for c, n in f.quantas.items() if c.prefixo == fb.ARRUELA]
    assert sum(x.peso for x in todas) + sum(n * c.peso for n, c in arruelas) == pytest.approx(f.peso)
    for x in todas:                                              # a peça é a soma do que a planilha manda cortar
        assert sum(q.peso for q in x.perfis) + sum(c.peso for c in x.chapas) == pytest.approx(x.peso, abs=0.01)
    return todas


def test_barra_de_altura_variavel_com_a_mesa_de_cima_na_linha():
    """Alma de 8 e mesas de 200 × 12,5; altura de 0,30 a 0,60 m em 6 m, abaixo da linha em z = 2. Área A(x) = 0,005 + 0,008 · (0,275 + 0,05x) =
    0,0072 + 0,0004x. ∫A = 0,0504; ∫A·x = 0,1296 + 0,0288 = 0,1584; ∫A·h/2, com h/2 = 0,15 + 0,025x, = 0,00648 + 0,00432 + 0,00072 = 0,01152."""
    from tests.test_altura_variavel_as4b import _obra
    _p, e, b = _obra(pos_altura="Abaixo")
    [x] = [x for x in _confere_a_soma(e) if x.ids == (b.id,)]
    assert x.centro == pytest.approx((0.1584 / 0.0504, 0.0, 2.0 - 0.01152 / 0.0504), abs=1e-4)
    assert x.peso == pytest.approx(0.0504 * ACO, rel=2e-3)
    assert x.pintura == pytest.approx(6.0 * (4 * 0.2 + 2 * 0.45 - 2 * 0.008), rel=1e-6)


def test_barra_deslocada_da_linha():
    """O perfil encostado por baixo e 0,5 m além da ponta: o centro anda meia altura e 0,25 m."""
    from estructo.modelo import barras_metalicas as bm
    _p, e = _galpao()
    e.barras_metalicas.append(b := bm.BarraMetalica("B", inicio=(0.0, 2.0, 3.0), fim=(4.0, 2.0, 3.0), perfil="W 310 × 38,7", pos_altura=bm.ABAIXO, ponta_fim=0.5))
    [x] = [x for x in _confere_a_soma(e) if x.ids == (b.id,)]
    assert x.centro == pytest.approx((2.25, 2.0, 3.0 - 0.155), abs=1e-4) and x.peso == pytest.approx(38.7 * 4.5, rel=1e-3)


def test_barra_curva():
    """Corda de 6 m com flecha de 1 m: R = 5 m, meio ângulo φ = asen(0,6), centro do arco em z = −2 e desenvolvimento de 10φ = 6,4350 m. O setor de
    revolução tem o centro a (sen φ / φ) · ∫r² dA / ∫r dA = (sen φ / φ) · (R + I / (A·R)) do centro do arco; W 310 × 38,7: I = 8.581 cm⁴, A = 49,7 cm²."""
    from tests.test_peca_curva_as4c import _obra
    _p, e, b = _obra()
    [x] = [x for x in _confere_a_soma(e) if x.ids == (b.id,)]
    des = 10 * math.asin(0.6)
    raio = 0.6 / math.asin(0.6) * (5 + 8581e-8 / (49.7e-4 * 5))
    assert x.centro == pytest.approx((3.0, 0.0, raio - 2.0), abs=5e-3)              # os trechos retos do desenho cortam o arco
    assert x.peso == pytest.approx(38.7 * des, rel=1e-3)
    assert [q.comprimento for q in x.perfis] == pytest.approx([1000 * des]) and x.comprimento == pytest.approx(1000 * des)
    assert x.pintura == pytest.approx(fb.perimetro("W 310 × 38,7") * des, rel=1e-3)


def test_barra_curva_com_chapa_de_topo():
    """AS.4f: a chapa entra no peso e puxa o centro para a ponta dela; o perfil é cortado no desenvolvimento, até a face da chapa."""
    from tests.test_ligacoes_do_curvo_as4f import FACE, fazer, lgm
    from tests.test_ligacoes_do_curvo_as4f import g as arco_nos_pilares
    g = arco_nos_pilares.__wrapped__()
    fazer(g, lgm.TOPO, g.arco, g.p1, espessura=16.0)
    [x] = [x for x in _confere_a_soma(g.e) if g.arco.id in x.ids]
    [ch], [q] = x.chapas, x.perfis
    # o eixo do arco (R = 6,5 m, corda de 5 m) da face da chapa, a FACE + 16 mm do pilar, até a ponta livre; a fibra de cima do corte passa um pouco dele
    eixo = 6500 * (math.asin(2.5 / 6.5) + math.asin((2.5 - FACE - 0.016) / 6.5))
    assert eixo < q.comprimento < eixo + 155 * 0.42 and x.comprimento == pytest.approx(q.comprimento)
    assert x.centro[0] == pytest.approx(0.0, abs=1e-6)
    meio = (FACE + 0.016 + 5.0) / 2                              # do perfil sozinho, a menos da ponta no esquadro
    assert x.centro[1] == pytest.approx((q.peso * meio + ch.peso * (FACE + 0.008)) / x.peso, abs=0.02)


def test_tesoura_cortada_pelas_ligacoes(tesoura):  # noqa: F811
    """O pedaço que vai embora fica do lado do nó: o centro da treliça se afasta dele e a planilha corta a barra no comprimento menor."""
    g = tesoura
    antes = next(x for x in _confere_a_soma(g.e) if len(x.perfis) > 5)
    d, _x = cortar(g)
    [t] = [m.peca for m in fb.fabricacao(g.e).trelicas]
    depois = next(x for x in _confere_a_soma(g.e) if len(x.perfis) > 5)
    assert depois.peso == pytest.approx(t.peso) and depois.centro != pytest.approx(antes.centro, abs=1e-6)
    assert any(q.comprimento == pytest.approx(1000 * t.comprimento_da(d)) for q in depois.perfis)


# --- lote e fase --------------------------------------------------------------------------------------------------------
def _definir(h, e, escolhidas, **campos):
    todas = li.pecas(e)
    quais = [x for x in todas if x.chave in {p.chave for p in escolhidas}]
    h.executar(li.definir(e, quais, todas, **campos))
    return li.pecas(e)


def test_lote_por_trecho_e_por_elemento(galpao):
    _p, e, h = galpao
    v1 = _por(li.pecas(e), nome="V1", pavimento="Mezanino")
    todas = _definir(h, e, v1[:1], lote="  Lote   1 ")
    ident = v1[0].ids[0]
    assert la.da(e).lotes == {f"{ident}#1": "Lote 1"}                       # só um dos dois trechos
    assert sum(x.lote == "Lote 1" for x in todas) == 1
    _definir(h, e, v1, lote="Lote 1")
    assert la.da(e).lotes == {ident: "Lote 1"}                              # os dois: o elemento inteiro
    _definir(h, e, v1[1:], lote="Lote 2", fase="A")
    assert la.da(e).lotes == {f"{ident}#1": "Lote 1", f"{ident}#2": "Lote 2"} and la.da(e).fases == {f"{ident}#2": "A"}
    _definir(h, e, v1, lote="")
    assert la.da(e).lotes == {} and la.da(e).fases == {f"{ident}#2": "A"}   # a fase não muda com o lote
    for _ in range(4):
        h.desfazer()
    assert la.da(e) is None or not la.da(e).lotes


def test_trecho_novo_continua_no_lote_da_viga(galpao):
    _p, e, h = galpao
    v = e.pavimentos[1].vigas[0]
    _definir(h, e, _por(li.pecas(e), nome="V1", pavimento="Mezanino"), lote="1")
    v.pontos = [(0.0, 0.0), (6.0, 0.0), (12.0, 0.0), (18.0, 0.0)]
    dela = [x for x in li.pecas(e) if x.ids == (v.id,)]
    assert len(dela) >= 2 and {x.lote for x in dela} == {"1"}


def _com_dois_lotes(galpao):
    _p, e, h = galpao
    v = e.pavimentos[1].vigas[0]
    dela = sorted((x for x in li.pecas(e) if x.ids == (v.id,)), key=lambda x: x.centro[0])
    _definir(h, e, dela[:1], lote="L1")
    _definir(h, e, dela[1:], lote="L2")
    return e, h, v


def _lotes_por_x(e, v):
    return {round(x.centro[0], 1): x.lote for x in li.pecas(e) if x.ids == (v.id,)}


def test_o_lote_segue_o_lugar_do_trecho_e_nao_o_numero(galpao):
    e, h, v = _com_dois_lotes(galpao)
    assert _lotes_por_x(e, v) == {3.0: "L1", 9.0: "L2"}
    v.pontos = v.pontos[::-1]
    assert _lotes_por_x(e, v) == {3.0: "L1", 9.0: "L2"}
    _definir(h, e, _por(li.pecas(e), funcao="Pilar")[:1], lote="P")         # regravar com a viga invertida não troca
    assert _lotes_por_x(e, v) == {3.0: "L1", 9.0: "L2"}


def test_pilar_novo_no_primeiro_vao_nao_mexe_no_lote_do_segundo(galpao):
    e, h, v = _com_dois_lotes(galpao)
    q = copy.deepcopy(e.pilares[0])
    q.id, q.nome, q.x = "novo", "P9", 3.0
    e.pilares.append(q)
    v.pontos = [(0.0, 0.0), (3.0, 0.0), (6.0, 0.0), (12.0, 0.0)]
    assert _lotes_por_x(e, v) == {1.5: "", 4.5: "", 9.0: "L2"}


def test_viga_que_anda_leva_os_lotes(galpao):
    e, _h, v = _com_dois_lotes(galpao)
    for q in e.pilares:
        q.x += 0.5
    for pav in e.pavimentos:
        for w in pav.vigas:
            w.pontos = [(x + 0.5, y) for x, y in w.pontos]
    assert _lotes_por_x(e, v) == {3.5: "L1", 9.5: "L2"}


def test_elemento_sem_peca_guarda_o_lote_e_e_avisado(galpao, tmp_path):
    p, e, h = galpao
    v = e.pavimentos[1].vigas[0]
    _definir(h, e, [x for x in li.pecas(e) if x.ids == (v.id,)], lote="LC")
    inteiros = v.pontos
    v.pontos = [(0.0, 0.0), (6.0, 0.4), (12.0, 0.0)]                        # eixo quebrado: sem detalhe de fabricação
    todas = li.pecas(e)
    assert not [x for x in todas if x.ids == (v.id,)] and li.sem_peca(e, todas) == ["V1"]
    folhas = _ler(pl.gravar(e, fb.fabricacao(e, p.criterios), todas, tmp_path / "a.xlsx"))
    assert any(x and "Fora da lista" in str(x[0]) and "V1" in x[0] for x in folhas["Resumo"])
    _definir(h, e, _por(todas, funcao="Pilar")[:1], lote="1")
    v.pontos = inteiros
    assert {x.lote for x in li.pecas(e) if x.ids == (v.id,)} == {"LC"}


def test_lote_nao_muda_marca_nem_peso_e_o_que_saiu_do_modelo_sai_da_lista(galpao):
    p, e, h = galpao
    antes = [(x.marca, x.peso) for x in li.pecas(e)]
    pilares = _por(li.pecas(e), funcao="Pilar")
    depois = _definir(h, e, pilares, lote="1")
    assert [(x.marca, x.peso) for x in depois] == antes and not [m for m in validar(p) if m.severidade == "Erro"]
    fora = e.pilares.pop()
    _definir(h, e, _por(li.pecas(e), funcao="Viga")[:1], lote="2")
    assert fora.id not in la.da(e).lotes and len(la.da(e).lotes) == 6


def test_recusas_do_lote(galpao):
    _p, e, _h = galpao
    todas = li.pecas(e)
    for escolhidas, campos, texto in (([], {"lote": "1"}, "escolha antes"), (todas[:1], {}, "diga o lote"), (todas[:1], {"lote": "x" * 31}, "passa de 30"),
                                      (todas[:1], {"lote": " "}, "nada mudou")):
        with pytest.raises(cm.ComandoRecusado, match=texto):
            li.definir(e, escolhidas, todas, **campos)


def test_grava_le_e_duplica(galpao, tmp_path):
    p, e, h = galpao
    v1 = _por(li.pecas(e), nome="V1", pavimento="Mezanino")
    _definir(h, e, v1[:1], lote="1", fase="A")
    h.executar(la.salvar_busca(e, _busca(("Lote", "é", "1"), ("Peso (kg)", "a partir de", "100"), nome="Do lote 1")))
    ap.salvar(p, tmp_path / "a.estructo")
    lido = ap.abrir(tmp_path / "a.estructo")
    lido = lido[0] if isinstance(lido, tuple) else lido
    assert la.da(lido.edificios[0]) == la.da(e)
    novo = duplicar_edificio(p, e, "Outro")
    dele = la.da(novo)
    assert dele.id != la.da(e).id and [x.lote for x in li.pecas(novo) if x.lote] == ["1"]
    assert set(dele.lotes).isdisjoint(la.da(e).lotes) and dele.buscas == la.da(e).buscas


# --- busca --------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("condicoes, todas, quantas", [
    ([("Peça", "é", "viga")], True, 8), ([("Peça", "não é", "Viga")], True, 6), ([("Perfil", "contém", "310 x 38,7")], True, 8),
    ([("Marca", "começa com", "PM.")], True, 6), ([("Nome", "não contém", "1")], True, 9), ([("Pavimento", "é", "Mezanino")], True, 4),
    ([("Peso (kg)", "a partir de", "300")], True, 6), ([("Comprimento (mm)", "até", "6.000")], True, 8), ([("Espessura de chapa (mm)", "é", "25")], True, 6),
    ([("Nome", "é", "V1"), ("Pavimento", "é", "Cobertura")], True, 2), ([("Nome", "é", "V1"), ("Pavimento", "é", "Cobertura")], False, 12),
    ([("Lote", "é", "")], True, 14), ([("Lote", "não é", "")], True, 0)])
def test_busca(galpao, condicoes, todas, quantas):
    """V1 e V2 têm dois trechos em dois pavimentos. Sem «1» no nome: P2 a P6 e as quatro V2. V1 ou da cobertura: 4 V1, mais 2 V2 e os 6 pilares."""
    _p, e, _h = galpao
    assert len(li.buscar(li.pecas(e), _busca(*condicoes, todas=todas))) == quantas


@pytest.mark.parametrize("texto, valor", [("1.200", 1200.0), ("1200,5", 1200.5), ("9.5", 9.5), ("0.125", 0.125), ("1.234,5", 1234.5), ("abc", None), ("", None), ("inf", None)])
def test_numero_como_se_digita(texto, valor):
    assert la.numero(texto) == valor


def test_salvar_trocar_e_apagar_busca(galpao):
    p, e, h = galpao
    h.executar(la.salvar_busca(e, _busca(("Peça", "é", "Viga"), nome=" Vigas ")))
    h.executar(la.salvar_busca(e, _busca(("Peça", "é", "Viga"), ("Pavimento", "é", "Mezanino"), nome="vigas")))
    [b] = la.da(e).buscas
    assert b.nome == "vigas" and len(b.condicoes) == 2 and not [m for m in validar(p) if m.severidade == "Erro"]
    with pytest.raises(cm.ComandoRecusado, match="nome"):
        la.salvar_busca(e, _busca(("Peça", "é", "Viga"), nome=" "))
    with pytest.raises(cm.ComandoRecusado, match="número"):
        la.salvar_busca(e, _busca(("Peso (kg)", "é", "leve"), nome="x"))
    h.executar(la.apagar_busca(e, "vigas"))
    assert not la.da(e).buscas
    h.desfazer()
    assert la.da(e).buscas


def test_comandos_da_ia(galpao):
    p, e, h = galpao
    f = {n: cat.CATALOGO[n].funcao for n in ("definir_lote_fase", "salvar_busca_de_aco", "apagar_busca_de_aco", "buscar_pecas_de_aco")}
    h.executar(f["definir_lote_fase"](e, [q.id for q in e.pilares], lote="1"))
    h.executar(f["salvar_busca_de_aco"](e, "Lote 1", [{"campo": "Lote", "valor": "1"}]))
    r = f["buscar_pecas_de_aco"](p, busca="lote 1")
    assert r["quantidade"] == 6 and r["centro"][:2] == pytest.approx([6.0, 2.5]) and {x["ids"][0] for x in r["pecas"]} == {q.id for q in e.pilares}
    assert f["buscar_pecas_de_aco"](p, condicoes=[{"campo": "Peça", "operador": "é", "valor": "Viga"}])["quantidade"] == 8
    for errado in ([{"operador": "é"}], [{"campo": "Cor", "valor": "azul"}], ["Viga"]):
        with pytest.raises(cm.ComandoRecusado):
            f["buscar_pecas_de_aco"](p, condicoes=errado)
    with pytest.raises(cm.ComandoRecusado):
        f["buscar_pecas_de_aco"](p, busca="outra")
    h.executar(f["apagar_busca_de_aco"](e, "Lote 1"))


# --- planilha -----------------------------------------------------------------------------------------------------------
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def _ler(caminho):
    """{folha: linhas de valores}, direto do arquivo gravado."""
    with zipfile.ZipFile(caminho) as z:
        textos = ["".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml"))]
        nomes = [s.get("name") for s in ET.fromstring(z.read("xl/workbook.xml")).find("m:sheets", NS)]
        saida = {}
        for k, nome in enumerate(nomes, 1):
            saida[nome] = [[None if (v := c.find("m:v", NS)) is None else textos[int(v.text)] if c.get("t") == "s" else float(v.text) for c in linha]
                           for linha in ET.fromstring(z.read(f"xl/worksheets/sheet{k}.xml")).find("m:sheetData", NS)]
    return saida


def test_planilha_da_obra_inteira(galpao, tmp_path):
    p, e, h = galpao
    todas = _definir(h, e, _por(li.pecas(e), funcao="Pilar"), lote="1")
    f = fb.fabricacao(e, p.criterios)
    folhas = _ler(pl.gravar(e, f, todas, tmp_path / "lista", "Obra"))
    assert list(folhas) == ["Resumo", "Peças", "Corte dos perfis", "Resumo dos perfis", "Chapas", "Parafusos"]
    resumo = {x[0]: x for x in folhas["Resumo"] if x}
    assert resumo["1"][2] == 6 and resumo["Sem lote"][2] == 8 and resumo["Total"][3] == pytest.approx(f.peso)
    corte = [x for x in folhas["Corte dos perfis"] if len(x) > 3 and x[1] == "HP 250 × 62,0"]
    assert [(x[2], x[3]) for x in corte] == [(6925.0, 6.0)] and corte[0][5] == pytest.approx(6 * 6.925 * 62.0)
    metros = {x[1]: x for x in folhas["Resumo dos perfis"] if len(x) > 3}
    assert metros["HP 250 × 62,0"][3] == pytest.approx(6 * 6.925) and metros["HP 250 × 62,0"][4] == pytest.approx(62.0)
    assert folhas["Chapas"][-1][1] == sum(f.quantas.values())
    assert folhas["Parafusos"][-1][4] == sum(n for n in f.parafusos.values() if n > 0)


def test_planilha_de_parte_das_pecas(galpao, tmp_path):
    p, e, _h = galpao
    f = fb.fabricacao(e, p.criterios)
    todas = li.pecas(e, p.criterios, f)
    pilares = _por(todas, funcao="Pilar")
    folhas = _ler(pl.gravar(e, f, pilares, tmp_path / "a.xlsx", "Obra", "Pilares", todas))
    assert folhas["Resumo"][1][0].endswith("Pilares")
    [arruela] = [c for c in f.quantas if c.prefixo == fb.ARRUELA]
    # AS.8b (D-3642): os 24 chumbadores e as arruelas vão com os pilares; os parafusos das ligações, com as vigas
    assert [(x[0], x[4]) for x in folhas["Parafusos"][4:-1]] == [("Chumbador", 24.0)]
    assert folhas["Resumo"][-1][3] == pytest.approx(sum(x.peso for x in pilares) + 24 * arruela.peso)
    assert folhas["Chapas"][-1][1] == 6 + 24


def test_texto_que_parece_formula_fica_texto(galpao, tmp_path):
    p, e, h = galpao
    todas = _definir(h, e, li.pecas(e)[:1], lote="=1+1")
    folhas = _ler(pl.gravar(e, fb.fabricacao(e, p.criterios), todas, tmp_path / "a.xlsx"))
    assert any(x and x[0] == "=1+1" for x in folhas["Resumo"])


# --- as peças lidas do arquivo de fabricação ----------------------------------------------------------------------------
def test_pecas_do_ifc(tmp_path):
    import ifc_metalico_sintetico as si

    from estructo.bim import leitura_aco_ifc
    si.gravar(str(tmp_path / "a.ifc"))
    e, _avisos = leitura_aco_ifc.edificio(str(tmp_path / "a.ifc"), "P", nivel=100.0)
    f = fb.fabricacao(e, ())
    todas = li.pecas(e, (), f)
    arruelas = sum(n * c.peso for c, n in f.quantas.items() if c.prefixo == fb.ARRUELA)
    assert sum(x.peso for x in todas) + arruelas == pytest.approx(f.peso)
    com_lugar = [x for x in todas if x.chave]
    assert com_lugar and len({x.chave for x in com_lugar}) == len(com_lugar)
    for x in com_lugar:                                                     # o centro cai dentro da peça
        if x.ids and x.funcao == "Pilar":
            q = next(q for q in e.pilares if q.id == x.ids[0])
            assert math.hypot(x.centro[0] - q.x, x.centro[1] - q.y) < 0.2


def test_peca_do_ifc_com_chapa_soldada_ainda_se_numera(tmp_path):
    import ifc_metalico_sintetico as si

    from estructo.aplicacoes import numerar_pecas
    from estructo.bim import leitura_aco_ifc
    from estructo.modelo import marcas_fixas as mf
    from estructo.modelo import pecas_soldadas as ps
    si.gravar(str(tmp_path / "a.ifc"))
    e, _avisos = leitura_aco_ifc.edificio(str(tmp_path / "a.ifc"), "P", nivel=100.0)
    q = e.pilares[0]
    e.chapas_metalicas.append(ps.ChapaMetalica(nome="C", origem=(q.x + 0.1, q.y, 101.0)))
    e.soldas_metalicas.append(ps.SoldaMetalica(nome="S", principal=q.id, secundarias=[e.chapas_metalicas[0].id]))
    cm.aplicar(e, numerar_pecas.numerar(e))
    assert any(q.id in m.pecas for m in e.numeracao_metalica[0].marcas if m.classe == mf.PECA)


# --- a janela -----------------------------------------------------------------------------------------------------------
@pytest.fixture
def janela(galpao, qtbot):
    from estructo_ui.janelas.listas_aco import JanelaListasDoAco
    p, e, h = galpao
    j = JanelaListasDoAco(p, e, lambda d: (h.executar(d), True)[1], selecao=[e.pilares[0].id])
    qtbot.addWidget(j)
    j.show()
    return j


def _condicao(j, campo, operador, valor):
    return j.adicionar(la.CondicaoDeBusca(campo, operador, valor)), j._mudou_a_busca()


def test_janela_abre_com_a_selecao_do_modelo(janela, galpao):
    [x] = janela.escolhidas()
    assert x.nome == "P1" and "462,8 kg" in janela.pesagem.text() and "3,286" in janela.pesagem.text()


def test_janela_busca_salva_e_define_o_lote(janela, galpao):
    _p, e, h = galpao
    ouvidas = []
    janela.pecasEscolhidas.connect(ouvidas.append)
    _condicao(janela, "Peça", "é", "Viga")
    assert janela.modelo.rowCount() == 8 and janela.contagem.text() == "8 de 14 peças" and not janela.escolhidas()
    janela.pedir_nome = lambda _n: "Vigas"
    assert janela.salvar() and janela.salvas.currentText() == "Vigas"
    janela.tabela.selectAll()
    assert set(ouvidas[-1]) == {v.id for pav in e.pavimentos for v in pav.vigas}
    janela.campos["lote"][0].setEditText("Lote 1")
    assert janela.definir("lote") and len(janela.escolhidas()) == 8 and {x.lote for x in janela.modelo.pecas} == {"Lote 1"}
    assert janela.campos["lote"][0].findText("Lote 1") >= 0
    janela.abrir_busca("")
    assert janela.modelo.rowCount() == 14 and not janela.condicoes
    janela.abrir_busca("Vigas")
    assert janela.modelo.rowCount() == 8 and len(janela.escolhidas()) == 8
    assert janela.apagar() and not la.da(e).buscas and janela.modelo.rowCount() == 14


def test_janela_avisa_a_busca_incompleta_e_ordena(janela):
    _condicao(janela, "Peso (kg)", "a partir de", "x")
    assert janela.modelo.rowCount() == 14 and "número" in janela.aviso.text() and not janela.botao_salvar.isEnabled()
    janela.condicoes[0].valor.setEditText("300")
    assert janela.modelo.rowCount() == 6 and not janela.aviso.text()
    janela.tirar(janela.condicoes[0])
    from PySide6.QtCore import Qt
    janela.tabela.horizontalHeader().setSortIndicator(5, Qt.SortOrder.DescendingOrder)
    pesos = [x.peso for x in janela.modelo.pecas]
    assert pesos == sorted(pesos, reverse=True) and [x.nome for x in janela.escolhidas()] == ["P1"]


def test_janela_grava_e_avisa_o_arquivo_aberto(janela, tmp_path, monkeypatch):
    janela.pedir_caminho = lambda nome: str(tmp_path / nome)
    destino = janela.gravar("Obra inteira")
    assert destino.name == "Lista de material - Galpão.xlsx" and destino.exists() and destino.name in janela.aviso.text()
    assert janela.gravar("Peças escolhidas").name == "Lista de material - Galpão - Peças escolhidas.xlsx"
    janela.pedir_caminho = lambda _n: str(tmp_path / "nao existe" / "a.xlsx")
    assert janela.gravar("Obra inteira") is None and "Não foi possível gravar" in janela.aviso.text()


def test_janela_relê_o_modelo_mudado(janela, galpao):
    _p, e, h = galpao
    marca = [0]
    janela.acompanhar(lambda: marca[0])
    h.executar(cm.alterar(e, e.pavimentos[1].vigas[0].id, perfil="W 310 × 52,0"))
    marca[0] += 1
    janela.recarregar()
    assert sum(x.perfil == "W 310 × 52,0" for x in janela.modelo.pecas) == 2


def test_janela_em_foco_nao_apaga_o_que_mudou_por_fora(janela, galpao, tmp_path):
    p, e, h = galpao
    marca = [0]
    janela.acompanhar(lambda: marca[0])
    novo = copy.deepcopy(e.pilares[0])
    novo.id, novo.nome, novo.y = "novo", "P9", 9.0
    e.pilares.append(novo)
    _definir(h, e, _por(li.pecas(e), nome="P9"), lote="IA")
    marca[0] += 1
    janela.campos["lote"][0].setEditText("J")
    assert janela.definir("lote")
    assert {x.nome: x.lote for x in li.pecas(e) if x.lote} == {"P9": "IA", "P1": "J"} and janela.modelo.rowCount() == 15
    marca[0] += 1
    e.pilares.pop()
    janela.pedir_caminho = lambda _n: str(tmp_path / "a.xlsx")
    folhas = _ler(janela.gravar("Obra inteira"))
    assert folhas["Resumo"][-1][3] == pytest.approx(fb.fabricacao(e, p.criterios).peso)


def test_nome_com_expoente_nao_quebra_a_ordem():
    assert sorted(["Lote 10", "Lote 2²", "Lote 2"], key=li.ordem)[-1] == "Lote 10"


def test_centro_de_gravidade_no_3d(galpao, qtbot):
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    p, e, h = galpao

    def executar(d):
        h.executar(d)
        return True
    v = JanelaVistaTrabalho(p, e, executar)
    qtbot.addWidget(v)
    v.show()
    j = v.abrir_listas_do_aco()
    j.escolher([e.pilares[0].id])
    j.botao_3d.click()
    assert v.em_3d and v.selecao == {e.pilares[0].id} and v.quadro_3d.centro_de_gravidade == pytest.approx((0.0, 0.0, 3.2863), abs=1e-3)
    v.grab()
    v.definir_selecao([e.pilares[1].id])                                    # outra seleção: o centro era da antiga
    assert v.quadro_3d.centro_de_gravidade is None
    j.botao_3d.click()
    v.recarregar()                                                          # o modelo mudou
    assert v.quadro_3d.centro_de_gravidade is None
    j.close()


def test_template_nao_leva_os_lotes_da_obra(galpao):
    from estructo.modelo import template_edificio as te
    p, e, h = galpao
    _definir(h, e, li.pecas(e)[:1], lote="1")
    assert not te.do_projeto(p, e).edificio.organizacao_metalica and la.da(e).lotes
