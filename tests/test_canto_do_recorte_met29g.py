"""MET.29g: o canto de dentro do recorte da viga, arredondado no 3D, na prancha e no CNC (D-3263).

Oráculo: geometria à mão, em mm, com as seções do catálogo: W 200 × 15,0 (d 200, bf 100, tw 4,3, tf 5,2) apoiada na W 310 × 38,7 (tw 5,8). O arco
de raio r deixa no canto a área r² − πr²/4 da alma, que o canto vivo tiraria."""
import math

import numpy as np
import pytest
from test_macros_de_ligacao_met28 import fazer, galpao

from estructo.aco import cnc_dstv as nc
from estructo.aco import cnc_pecas as cp
from estructo.aco import comparar_pecas as cpp
from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aco import numeracao as nu
from estructo.aplicacoes import metalica_folha as mf
from estructo.aplicacoes import numerar_pecas as np_
from estructo.geometria import canto_do_recorte as cr
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria.solidos_metalicos import das_vigas
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import marcas_fixas as marcas
from estructo.modelo import pecas_soldadas as ps

LADO_A_LADO = {"recorte_cima": 35.0, "recorte_baixo": 30.0, "recorte_comprimento": 90.0, "linhas": 1, "altura": 80.0}


@pytest.fixture
def g():
    return galpao()


def _peca(g):
    [p] = [p for m in fb.fabricacao(g.e).vigas for p in m.pecas if p.elemento_id == g.v3.id]
    return p


def _da_macro(p) -> float:
    """O s em que acabam os recortes da ponta da macro, no começo da peça."""
    [fim] = {round(r[1], 6) for r in p.recortes if r[4] == 20.0}
    assert fim < p.comprimento / 2
    return fim


def _volume(g) -> float:
    return sum(s.volume for s in das_vigas(g.e, {g.v3.id})[g.v3.id])


def _fechada(s) -> bool:
    """Cada lado de triângulo aparece uma vez em cada sentido."""
    lados = {}
    for a, b, c in s.triangulos:
        for x, y in ((a, b), (b, c), (c, a)):
            lados[x, y] = lados.get((x, y), 0) + 1
    return all(n == 1 and lados.get((y, x)) == 1 for (x, y), n in lados.items())


@pytest.mark.parametrize("cortes, comprimento, raio", [
    ([(40.0, 5.2)], 80.0, 20.0), ([(20.0, 5.2)], 80.0, 10.0), ([(40.0, 5.2), (20.0, 9.0)], 80.0, 10.0),      # 34,8 → 20; 14,8 → 10; 11 → 10
    ([(40.0, 5.2)], 18.0, 10.0), ([(8.0, 5.2)], 80.0, 0.0), ([], 80.0, 0.0), ([(0.0, 5.2)], 80.0, 0.0)])     # 18 − 5 = 13 → 10; 2,8 → vivo
def test_raio_sugerido(cortes, comprimento, raio):
    assert cr.raio_que_cabe(cortes, comprimento) == raio


def test_no_3d_o_arco_deixa_a_alma_no_canto(g):
    """Dois recortes, em cima e embaixo, com raio de 20: sobram 2 · (400 − 100π) · 4,3 = 738 mm³ de aço a mais que com os cantos vivos."""
    fazer(g, lgm.SIMPLES, g.v3, g.v1, recorte_raio=0.0, **LADO_A_LADO)
    vivo = _volume(g)
    g.h.desfazer()
    fazer(g, lgm.SIMPLES, g.v3, g.v1, recorte_raio=20.0, **LADO_A_LADO)
    [s] = das_vigas(g.e, {g.v3.id})[g.v3.id]
    # em lados, o arco fica até 3 % para dentro do vazio
    assert 1e9 * (_volume(g) - vivo) == pytest.approx(2 * (400 - 100 * math.pi) * 4.3, rel=0.03)
    assert _fechada(s)
    # os vértices do arco a 20 mm do centro dele, 20 antes do fim do recorte (90 + 2,9 da alma) e 20 acima da borda da alma
    v = 1000 * np.array(s.vertices)
    topo = v[:, 2].max()
    no_arco = v[(v[:, 1] > 73.0) & (v[:, 1] < 92.8) & (v[:, 2] > topo - 100)]
    centro = np.array([92.9 - 20.0, topo - 35.0 + 20.0])
    assert len(no_arco) == 2 * (cr.LADOS - 1) and np.linalg.norm(no_arco[:, 1:] - centro, axis=1) == pytest.approx(20.0, abs=0.01)


def test_o_raio_vai_a_fabricacao_e_a_prancha(g):
    fazer(g, lgm.SIMPLES, g.v3, g.v1, recorte_raio=20.0, **LADO_A_LADO)
    p = _peca(g)
    # na outra ponta, sem ligação do modelo, o recorte típico de 20 leva o raio de 10 que cabe
    assert sorted((round(r[3] - r[2], 3), r[4]) for r in p.recortes) == [(20.0, 10.0), (30.0, 20.0), (35.0, 20.0)]
    fim = _da_macro(p)
    # nenhuma linha chega ao canto vivo, e as do arco estão a 20 mm do centro
    linhas = [(a, b) for a, b, *_x in mf._arestas(p)]
    assert not any(math.dist((q[0], q[2]), (fim, 65.0)) < 5.0 for ab in linhas for q in ab)
    meio = [q for ab in linhas for q in ab if fim - 19.9 < q[0] < fim - 0.1 and q[2] > 0]
    assert meio and all(math.dist((q[0], q[2]), (fim - 20.0, 85.0)) == pytest.approx(20.0) for q in meio)
    # a peça igual com outro raio é outra marca; virada de ponta a ponta, a mesma
    from dataclasses import replace
    assert p._chave() != replace(p, recortes=tuple((*r[:4], 10.0) for r in p.recortes))._chave()
    assert p._virado(1)._virado(1)._chave() == p._chave() and len(cs.faces_do_perfil(p._virado(1))) == len(cs.faces_do_perfil(p))


def test_no_cnc_o_canto_e_um_arco(g):
    """O contorno da alma, da borda cortada (y = 200 − 35 e 30) ao fim do recorte: um arco de raio 20 em cada canto, sem furo de canto."""
    fazer(g, lgm.SIMPLES, g.v3, g.v1, recorte_raio=20.0, **LADO_A_LADO)
    p = _peca(g)
    peca, avisos = cp.do_perfil("VG1", p.perfil, p.aco, cs.faces_do_perfil(p))
    assert not avisos
    [alma] = [c for c in peca.contornos if c.face == "v"]
    fim = _da_macro(p) - p.s0
    pontos = {(round(q.x, 1), round(q.y, 1)): (round(q.raio, 1), q.marca) for q in alma.pontos}
    no_comeco = fim if any(abs(q.x - fim) < 0.1 for q in alma.pontos) else peca.comprimento - fim
    sentido = 1 if no_comeco < peca.comprimento / 2 else -1
    antes = round(no_comeco - 20 * sentido, 1)
    dentro = round(no_comeco, 1)
    # y do arquivo a partir do fundo da viga; a peça pode sair virada, com o alto para cima
    for a, b in (((antes, 165.0), (dentro, 185.0)), ((antes, 30.0), (dentro, 10.0))):
        assert a in pontos and b in pontos
        assert sorted((abs(pontos[a][0]), abs(pontos[b][0]))) == [0.0, 20.0]
    arcos = [q.raio for q in alma.pontos if q.raio]
    assert sorted(arcos) == pytest.approx([-20.0, -20.0, -10.0], abs=0.05)  # reentrantes; o de 10, da ponta típica
    assert not any(q.marca for q in alma.pontos)
    assert "-20.00" in nc.escrever(peca)


def test_so_o_raio_diferente_aparece_na_comparacao(g):
    """Oráculo à mão, só na ponta da macro: dois recortes, de 35 e de 30 mm de altura, com o canto de 20 e depois de 10 mm. Na outra ponta, o típico
    de 20 mm de altura com o canto de 10 não muda."""
    fazer(g, lgm.SIMPLES, g.v3, g.v1, recorte_raio=20.0, **LADO_A_LADO)
    [antes] = np_.da_peca(g.e, g.v3.id)
    g.h.desfazer()
    fazer(g, lgm.SIMPLES, g.v3, g.v1, recorte_raio=10.0, **LADO_A_LADO)
    [depois] = np_.da_peca(g.e, g.v3.id)
    [d] = [d for d in cpp.comparar(antes.ficha, depois.ficha) if d.o_que != "Peso"]
    assert d.o_que == "Recortes"
    assert d.a.count("raio de 20 mm") == 2 and d.a.count("raio de 10 mm") == 1
    assert d.b.count("raio de 20 mm") == 0 and d.b.count("raio de 10 mm") == 3
    assert not cpp.comparar(antes.ficha, antes.ficha)


def test_a_marca_guardada_acusa_o_raio_que_mudou(g):
    [x] = fazer(g, lgm.SIMPLES, g.v3, g.v1, recorte_raio=20.0, **LADO_A_LADO)
    g.h.executar(np_.numerar(g.e))
    x.recortes = [(*r[:5], 0.01) for r in x.recortes]
    [linha] = np_.da_peca(g.e, g.v3.id)
    assert linha.situacao == nu.MUDOU and linha.mudanca.startswith("Recortes: ") and "raio de 20 mm" in linha.mudanca


def test_ficha_gravada_sem_o_raio_e_de_canto_vivo(g):
    """A ficha de antes da MET.29g tem quatro números em cada recorte: a peça saiu com o canto vivo."""
    fazer(g, lgm.SIMPLES, g.v3, g.v1, recorte_raio=20.0, **LADO_A_LADO)
    [x] = np_.da_peca(g.e, g.v3.id)
    antiga = {**x.ficha, "recortes": [r[:4] for r in x.ficha["recortes"]]}
    viva = {**x.ficha, "recortes": [[*r[:4], 0.0] for r in x.ficha["recortes"]]}
    assert not cpp.comparar(antiga, viva) and not cpp.comparar(antiga, antiga)
    [d] = cpp.comparar(antiga, x.ficha)
    assert d.o_que == "Recortes" and d.a.count("canto vivo") == 3 and "canto vivo" not in d.b


def _com_chapa_na_alma(g):
    """Uma chapa de 80 × 100 × 6,3 soldada na face da alma da V3, no meio do vão, longe dos recortes."""
    [s] = das_vigas(g.e, {g.v3.id})[g.v3.id]
    z = np.array(s.vertices)[:, 2]
    c = ps.ChapaMetalica("CX", origem=(3.0 + 0.0043 / 2, 2.5, (z.min() + z.max()) / 2), u=(0.0, 1.0, 0.0), v=(0.0, 0.0, 1.0),
                         contorno=[(-0.04, -0.05), (0.04, -0.05), (0.04, 0.05), (-0.04, 0.05)], espessura=6.3, posicao=ps.FRENTE)
    g.h.executar(cm.criar(g.e, c))
    g.h.executar(ps.soldar(g.e, g.v3.id, [c.id]))


def _da_v3(g):
    [x] = [x for x in np_.da_peca(g.e, g.v3.id) if x.classe == marcas.PECA]
    return x


def test_a_viga_com_chapa_soldada_tambem_compara_os_recortes(g):
    """Oráculo à mão: os mesmos três recortes da viga solta; soldar a chapa não os muda, e trocar o raio da macro de 20 para 10 muda dois."""
    fazer(g, lgm.SIMPLES, g.v3, g.v1, recorte_raio=20.0, **LADO_A_LADO)
    solta = _da_v3(g)
    _com_chapa_na_alma(g)
    assert any(isinstance(x.objeto, cs.Soldado) and g.v3.id in x.objeto.ids for x in fb.fabricacao(g.e).numeracao.linhas)
    de_20 = _da_v3(g)
    mudou = {d.o_que for d in cpp.comparar(solta.ficha, de_20.ficha)}
    assert "Chapa a mais na segunda" in mudou and "Recortes" not in mudou
    for _k in range(3):
        g.h.desfazer()
    fazer(g, lgm.SIMPLES, g.v3, g.v1, recorte_raio=10.0, **LADO_A_LADO)
    _com_chapa_na_alma(g)
    [d] = [d for d in cpp.comparar(de_20.ficha, _da_v3(g).ficha) if d.o_que != "Peso"]
    assert d.o_que == "Recortes" and d.a.count("raio de 20 mm") == 2 and d.b.count("raio de 10 mm") == 3


def test_raio_zero_deixa_o_canto_vivo_e_o_que_nao_cabe_se_recusa(g):
    [x] = fazer(g, lgm.SIMPLES, g.v3, g.v1, recorte_raio=0.0)
    assert x.recortes[0][5] == 0.0 and _peca(g).recortes[0][4] == 0.0
    g.h.desfazer()
    # 20 − 5,2 = 14,8 mm entre a borda da alma e a mesa
    with pytest.raises(cm.ComandoRecusado, match="14 mm"):
        fazer(g, lgm.SIMPLES, g.v3, g.v1, recorte_raio=15.0)


def test_projeto_gravado_sem_o_raio_abre_com_o_canto_vivo(g):
    [x] = fazer(g, lgm.SIMPLES, g.v3, g.v1)
    com_raio = _volume(g)
    x.recortes = [r[:5] for r in x.recortes]
    assert _peca(g).recortes[0][4] == 0.0 and _volume(g) < com_raio
    lgm.transladar(x, 0.0, 0.0)
    assert len(x.recortes[0]) == 5


def test_as_pecas_com_o_canto_nao_se_abrem_no_perfil_u(g):
    """No U a alma fica num lado só: o canto arredondado encosta nela, com a espessura dela."""
    g.v3.perfil = "U 200 × 50 × 3,00"
    fazer(g, lgm.SIMPLES, g.v3, g.v1, recorte_raio=20.0, **LADO_A_LADO)
    [s] = das_vigas(g.e, {g.v3.id})[g.v3.id]
    assert _fechada(s)
    from estructo.modelo import perfis_metalicos as pf
    p = _peca(g)
    secao = [(1000 * u, 1000 * v) for u, v in pf.contorno(pf.perfil(p.perfil))]
    for _arco, (a, b) in cs.cantos_do_recorte(p, secao):
        assert b - a == pytest.approx(3.0)


@pytest.mark.parametrize("macro", [False, True])
def test_no_cnc_o_ue_recortado_sai_com_os_arcos(g, macro):
    """Ue 200 × 75 × 25 × 3,00: na ponta típica o recorte de 20 deixa 20 − 3 = 17 mm até a mesa, onde cabe um raio de 15; na da macro, o de 20."""
    from estructo.aplicacoes import exportar_cnc as ec
    g.v3.perfil = "Ue 200 × 75 × 25 × 3,00"
    if macro:
        fazer(g, lgm.SIMPLES, g.v3, g.v1, recorte_raio=20.0, **LADO_A_LADO)
    [x] = [x for x in ec.linhas(g.e) if x.descricao.startswith("Ue 200")]
    [alma] = [c for c in x.peca.contornos if c.face == "h"]
    assert sorted(q.raio for q in alma.pontos if q.raio) == pytest.approx([-20.0, -20.0, -15.0] if macro else [-15.0, -15.0], abs=0.05)


@pytest.mark.parametrize("macro, valores", [
    (lgm.CANTONEIRAS, {"recorte_cima": 30.0}), (lgm.CANTONEIRAS, {"recorte_cima": 30.0, "na_viga": lgm.SOLDADA, "no_apoio": lgm.SOLDADA}),
    (lgm.TOPO, {"recorte_cima": 30.0, "recorte_comprimento": 110.0, "espessura": 9.5, "linhas": 2, "borda": 35.0, "passos": "75"})])
def test_nas_cantoneiras_e_na_chapa_de_topo(g, macro, valores):
    """MET.28h: 30 − 5,2 = 24,8 da alma cortada à mesa: cabem os 20. Num canto só sobram (400 − 100π) · 4,3 = 369 mm³, e a prancha leva o raio."""
    fazer(g, macro, g.v3, g.v1, recorte_raio=0.0, **valores)
    vivo = _volume(g)
    g.h.desfazer()
    [x] = fazer(g, macro, g.v3, g.v1, **valores)
    assert gl.gerar(g.e, x).auto["recorte_raio"] == 20.0
    assert 1e9 * (_volume(g) - vivo) == pytest.approx((400 - 100 * math.pi) * 4.3, rel=0.03)
    assert all(_fechada(s) for s in das_vigas(g.e, {g.v3.id})[g.v3.id])
    peca = _peca(g)
    if isinstance(peca, fb.Conjunto):                       # com chapa soldada a peça sai do sólido, conferido acima
        assert 20.0 in [r[4] for r in peca.recortes]
