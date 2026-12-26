"""MET.29d: viga na alma do pilar, viga em viga e vigas opostas de perfis ou níveis diferentes, nas ligações do projeto e no 3D (D-3266).

Oráculos à mão, com as medidas do catálogo em mm: HP 250 × 62,0 (d 246, bf 256, tw 10,5, tf 10,7), W 310 × 38,7 (d 310, bf 165, tw 5,8, tf 9,7),
W 250 × 32,7 (d 258, bf 146) e W 200 × 15,0 (d 200, bf 100).
"""
from __future__ import annotations

import copy
from dataclasses import replace

import numpy as np
import pytest
from test_ligacoes_do_projeto_met29 import A572, HP, RD, W, chapa, dimensionada, do_projeto, furos_na_chapa, galpao, importar, lados, leitura, macro

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_projeto as lgp

W25, W20 = "W 250 × 32,7", "W 200 × 15,0"


def com_opostas(girado: bool, perfil: str = W25):
    """O galpão com as vigas do 1º pavimento interrompidas no pilar do meio: W 310 de um lado e `perfil` do outro."""
    g = galpao(girado)
    m = g.e.pavimentos[1]
    for v in list(m.vigas[:2]):
        y = v.pontos[0][1]
        v.pontos = v.pontos[:2]
        m.vigas.append(el.Viga(nome=f"V{len(m.vigas) + 6}", pontos=[(6.0, y), (12.0, y)], perfil=perfil))
    return g


def com_viga_em_viga(*opostas: str):
    """W 200 × 15,0 no meio do vão da V1, de um lado, e as `opostas` do outro."""
    g = galpao()
    m = g.e.pavimentos[1]
    m.vigas.append(el.Viga(nome="V3", pontos=[(3.0, 0.0), (3.0, 5.0)], perfil=W20))
    m.vigas += [el.Viga(nome=f"V{k + 5}", pontos=[(3.0, -2.0), (3.0, 0.0)], perfil=p) for k, p in enumerate(opostas)]
    return g


def do_no(g, no):
    return [x for x in lp.lugares(g.e) if x.no == no and x.calculavel]


def na_v1(g):
    return [x for x in do_no(g, lgp.VIGA) if x.pecas[1] == g.e.pavimentos[1].vigas[0].id]


def no_meio(g, no, y: float = 0.0):
    """Os dois lugares do pilar do meio, no 1º pavimento: a W 310 primeiro."""
    dois = [x for x in do_no(g, no) if abs(x.ponto[0] - 6.0) < 0.3 and abs(x.ponto[1] - y) < 0.3 and x.ponto[2] < 4.5]
    return sorted(dois, key=lambda x: x.perfis[0] != W)


def aprovada(g, x: lgp.LigacaoDeProjeto) -> lgp.LigacaoDeProjeto:
    """`x` no projeto como a calculadora a guarda depois de calcular."""
    x = copy.deepcopy(x)
    x.origem, x.modelo = lgp.DIGITADOS, ""
    x.resultado = {"ok": True, "aproveitamento": 0.8, "assinatura": lgp.assinatura(x.entrada)}
    g.h.executar(lgp.guardar(g.e, x))
    return do_projeto(g, x.id)


def na_entrada(no, tipo, viga=W, apoio=HP, **mudar) -> lt.Parametros:
    dela = {k: mudar.pop(k) for k in ("desnivel", "dentro") if k in mudar}
    p = lt.sugerir(tipo, gd.barra("Viga", viga, A572), gd.barra("Pilar", apoio, A572), apoio=no, **dela)
    return replace(p, casos={"ELU 1": (0.0, 0.0, -60.0, 0.0, 0.0 if tipo == lt.CHAPA_SIMPLES else 40.0, 0.0)}, **mudar)


def parafusos(g):
    return [p for q in g.e.parafusos_metalicos for p in q.lugares]


# --- os lugares ---------------------------------------------------------------------------------------------------------
def test_acha_a_viga_na_alma_e_a_viga_em_viga():
    assert {x.no for x in lp.lugares(galpao(False).e)} == {lgp.BASE, lgp.ALMA}
    g = com_viga_em_viga()
    v1, _v2, v3 = g.e.pavimentos[1].vigas
    [x] = na_v1(g)
    # topos no mesmo nível; a ponta fica na face da alma da V1, a 5,8/2 = 2,9 mm do eixo
    assert x.pecas == (v3.id, v1.id) and x.perfis == (W20, W) and x.desnivel == 0.0
    assert abs(x.pontas[0].o[1]) == pytest.approx(0.0029, abs=1e-4)


def test_desnivel_e_do_topo_da_viga_ao_da_que_a_apoia():
    g = com_viga_em_viga()
    g.e.pavimentos[1].vigas[2].dfs = 0.05                                    # positivo para baixo
    assert {x.desnivel for x in do_no(g, lgp.VIGA)} == {50.0}


def test_opostas_de_perfis_diferentes_formam_um_par():
    g = com_opostas(True)
    a, b = no_meio(g, lgp.MESA)
    [par] = lp.opostas([a, b], lp.MESMO_PAINEL)
    assert not lp.iguais(*par)
    lado, dif = lp.lados([b, a])
    # a mais alta é o lado 0; topos no mesmo nível
    assert lado == {a.pecas: 0, b.pecas: 1} and dif == lp.DoisLados((W, W25), (0.0, 0.0))
    # quem já tinha lado o mantém
    assert lp.lados([a, b], {b.pecas: 0})[0] == {a.pecas: 1, b.pecas: 0}


# --- os casos -----------------------------------------------------------------------------------------------------------
def _d(*linhas):
    return lp.Demanda([f"C{i}" for i in range(len(linhas))], np.array([(0.0, 0.0, vz, 0.0, my, 0.0) for vz, my in linhas]), ponta=np.zeros(len(linhas)))


def test_com_detalhes_diferentes_os_lados_nao_se_trocam():
    """C0: 90 na primeira e 10 na segunda; C1 ao contrário. Com um detalhe só, um caso serve pelos dois; com dois, ficam os dois."""
    d, par = {"A": _d((0, 90), (0, 10)), "B": _d((0, 10), (0, 90))}, [(("A", 0), ("B", 0))]
    assert len(lp.casos_dos_dois_lados(d, par, RD)[0]) == 1
    casos, outro = lp.casos_dos_dois_lados(d, par, RD, rd_da_outra=RD, do_outro_lado={"B"})
    assert {(casos[c][4], outro[c][4]) for c in casos} == {(90.0, 10.0), (10.0, 90.0)}


def test_a_viga_do_lado_1_sem_par_carrega_o_lado_1():
    casos, outro = lp.casos_dos_dois_lados({"B": _d((0, 70))}, [], RD, rd_da_outra=RD, do_outro_lado={"B"})
    assert [(casos[c][4], outro[c][4]) for c in casos] == [(0.0, 70.0)]


def test_na_alma_entra_a_combinacao_que_soma_os_cortantes():
    """C0: 100 e 20; C1: 20 e 100; C2: 80 e 80, que não é a maior de nenhuma, mas passa 160 pelos parafusos comuns contra 120."""
    d, par = {"A": _d((-100, 0), (-20, 0), (-80, 0)), "B": _d((-20, 0), (-100, 0), (-80, 0))}, [(("A", 0), ("B", 0))]
    soma = lambda r: max(abs(v[2] + r[1][c][2]) for c, v in r[0].items())  # noqa: E731
    assert soma(lp.casos_dos_dois_lados(d, par, RD, rd_da_outra=RD, do_outro_lado={"B"}, na_alma=True)) == 160.0
    assert soma(lp.casos_dos_dois_lados(d, par, RD, rd_da_outra=RD, do_outro_lado={"B"})) == 120.0


def test_os_esforcos_das_diferentes_sao_da_mesma_combinacao():
    g = com_opostas(True)
    lida = leitura(g)
    a, b = no_meio(g, lgp.MESA)
    x = lj.nova(lida, [b, a])
    da, db = lida.demanda(a), lida.demanda(b)
    ja = {tuple(np.round([*p, *q], 3) + 0.0) for n, p in zip(da.nomes, da.valores) for m, q in zip(db.nomes, db.valores) if n == m}
    dela = gd.casos_da_outra(x.entrada)
    assert x.entrada["viga"]["perfil"] == W and x.entrada["outra"]["viga"]["perfil"] == W25 and x.dois_detalhes
    assert dela and all(tuple(np.round([*v, *dela[c]], 3) + 0.0) in ja for c, v in x.entrada["casos"].items())


# --- grupos, separar, juntar e reler ------------------------------------------------------------------------------------
@pytest.mark.parametrize("girado, no", [(True, lgp.MESA), (False, lgp.ALMA)])
def test_os_pares_diferentes_ficam_num_grupo_so_deles(girado, no):
    g = com_opostas(girado)
    lida = leitura(g)
    novas, sobras = lj.sugerir_grupos(lida)
    [x] = [x for x in novas if x.dois_detalhes]
    assert not sobras and x.no == no and sorted(q.lado for q in x.lugares) == [0, 0, 1, 1]
    todos = lida.por_pecas()
    assert {(q.lado, todos[tuple(q.pecas)].perfis[0]) for q in x.lugares} == {(0, W), (1, W25)}
    g.h.executar(lgp.guardar(g.e, novas))
    for y in g.e.ligacoes_projeto:
        lt.montar(gd.ler(y.entrada))
        assert not lj.falta_o_outro_lado(lida, y) and lj.reler(lida, y) == y


def test_separar_fica_com_o_detalhe_do_lado_e_juntar_devolve():
    g = com_opostas(True)
    lida = leitura(g)
    a, b = no_meio(g, lgp.MESA)
    x = lj.nova(lida, [a, b])
    x.entrada["t_chapa"], x.entrada["outra"]["t_chapa"] = 25.0, 19.0
    g.h.executar(lgp.guardar(g.e, x))
    fica, sai = lj.separar(lida, x, [b.pecas])
    assert [(y.entrada["viga"]["perfil"], y.entrada["t_chapa"], "outra" in y.entrada, y.dois_detalhes) for y in (fica, sai)] == [(W, 25.0, False, False), (W25, 19.0, False, False)]
    assert lj.falta_o_outro_lado(lida, fica)
    junta = lj.juntar(lida, [fica, sai])
    assert junta.dois_detalhes and (junta.entrada["t_chapa"], junta.entrada["outra"]["t_chapa"]) == (25.0, 19.0) and not lj.falta_o_outro_lado(lida, junta)
    # a começar pela outra, ela é a primeira
    junta = lj.juntar(lida, [sai, fica])
    assert (junta.entrada["viga"]["perfil"], junta.entrada["t_chapa"], junta.entrada["outra"]["t_chapa"]) == (W25, 19.0, 25.0)


def test_mudar_o_nivel_desatualiza_e_reler_acerta():
    g = com_opostas(True)
    a, b = no_meio(g, lgp.MESA)
    x = aprovada(g, lj.nova(leitura(g), [a, b]))
    assert il.situacao(g.e, x).nome == il.PRONTA
    cm.localizar(g.e, b.pecas[0])[3].dfs = 0.10
    s = il.situacao(g.e, x)
    assert s.nome == il.DESATUALIZADA and "nível" in s.motivo
    y = lj.reler(leitura(g), x)
    assert y.entrada["outra"]["desnivel"] == 100.0 and y.entrada["desnivel"] == 0.0


def test_mudar_o_nivel_da_viga_em_viga_desatualiza():
    g = com_viga_em_viga()
    lugar = na_v1(g)[0]
    x = dimensionada_no(g, lgp.VIGA, na_entrada(lgp.VIGA, lt.CHAPA_SIMPLES, W20, W), [lugar.pecas])
    assert il.situacao(g.e, x).nome == il.PRONTA
    g.e.pavimentos[1].vigas[2].dfs = 0.05
    s = il.situacao(g.e, x)
    assert s.nome == il.DESATUALIZADA and "50 mm" in s.motivo
    assert lj.reler(leitura(g), x).entrada["desnivel"] == 50.0


def test_reler_manda_separar_a_viga_que_mudou_de_nivel_sozinha():
    g = com_viga_em_viga()
    g.e.pavimentos[1].vigas.append(el.Viga(nome="V4", pontos=[(9.0, 0.0), (9.0, 5.0)], perfil=W20))
    a, b = na_v1(g)
    x = dimensionada_no(g, lgp.VIGA, na_entrada(lgp.VIGA, lt.CHAPA_SIMPLES, W20, W), [a.pecas, b.pecas])
    cm.localizar(g.e, a.pecas[0])[3].dfs = 0.05
    with pytest.raises(lm.LigacaoInvalida, match="Separe"):
        lj.reler(leitura(g), x)


def dimensionada_no(g, no, p, lugares):
    x = dimensionada(g, p, lugares)
    y = copy.deepcopy(x)
    y.no = no
    g.h.executar(lgp.guardar(g.e, y))
    return do_projeto(g, y.id)


# --- o 3D ---------------------------------------------------------------------------------------------------------------
def test_chapa_de_topo_na_alma_do_pilar():
    g = galpao(False)
    lugar = next(x for x in do_no(g, lgp.ALMA) if len(x.pontas) == 1)
    p = na_entrada(lgp.ALMA, lt.TOPO, t_chapa=16.0, enrijecedores=12.5, chanfro=30.0)
    x = dimensionada_no(g, lgp.ALMA, p, [lugar.pecas])
    assert not importar(g).fora and il.situacao(g.e, x := do_projeto(g, x.id)).nome == il.NO_3D
    m = macro(g, x)
    pilar = cm.localizar(g.e, lugar.pecas[1])[3]
    lado = lugar.pontas[0].X[0]
    # a chapa encosta na alma: 10,5/2 + 16/2 = 13,25 mm do eixo do pilar
    assert lado * (chapa(g, m).origem[0] - pilar.x) == pytest.approx(0.01325, abs=1e-5)
    assert furos_na_chapa(g, m) == sorted((y, round(z - (p.sobra_sup - p.sobra_inf) / 2, 1)) for y, z in p.furos.posicoes)
    # os enrijecedores só atrás da alma, um na altura de cada mesa: 310/2 − 9,7/2 = 150,15 mm do eixo da viga
    ens = [chapa(g, m, k) for k in m.criadas if k.startswith("EN")]
    assert len(ens) == 2 and all(lado * (np.mean([c.ponto(*q)[0] for q in c.contorno]) - pilar.x) < 0 for c in ens)
    # os dois cantos junto da alma chanfrados na medida do cálculo: hexágono com o lado da alma 2 × 30 mm menor
    assert all(len(c.contorno) == 6 for c in ens)
    na_alma = [y for x_, y in ens[0].contorno if abs(x_ - min(q[0] for q in ens[0].contorno)) < 1e-6]
    assert max(q[1] for q in ens[0].contorno) - max(na_alma) == pytest.approx(0.030)
    zs = sorted(c.origem[2] for c in ens)
    assert (zs[1] - zs[0]) == pytest.approx(2 * 0.15015, abs=1e-4)


def test_enrijecedor_estreito_aceita_o_chanfro_do_calculo():
    """50 mm de largura com 25 de chanfro só nos cantos da alma: sobram 25 para a solda na mesa. Nos quatro cantos não cabe."""
    from estructo.geometria import ligacoes_metalicas as geo
    assert len(geo._retangulo(0.0, 50.0, 0.0, 200.0, 25.0, (0, 3))) == 6  # noqa: SLF001
    with pytest.raises(geo.LigacaoInvalida):
        geo._retangulo(0.0, 50.0, 0.0, 200.0, 25.0)  # noqa: SLF001


def test_os_parafusos_comuns_atravessam_a_alma_uma_vez_so():
    """As duas vigas iguais na mesma alma, com quatro parafusos cada: no 3D são quatro ao todo, como na calculadora."""
    g = com_opostas(False, W)
    a, b = no_meio(g, lgp.ALMA)
    x = aprovada(g, lj.nova(leitura(g), [a, b], lt.TOPO))
    p = gd.ler(x.entrada)
    assert x.entrada["enrijecedores"] == 0.0 and not x.dois_detalhes
    assert not importar(g).fora
    assert len(parafusos(g)) == len(p.furos.posicoes) == len(lt.montar(p).parafusos)
    assert il.situacao(g.e, do_projeto(g, x.id)).nome == il.NO_3D


def test_refazer_as_duas_nao_perde_parafuso():
    """Recalculada com os furos noutro lugar: as peças antigas de uma não podem dispensar os parafusos novos da outra."""
    g = com_opostas(False, W)
    x = aprovada(g, lj.nova(leitura(g), no_meio(g, lgp.ALMA), lt.TOPO))
    importar(g)
    y = copy.deepcopy(do_projeto(g, x.id))
    for d in (y.entrada, y.entrada["outra"]):
        for f in ([d["furos"]] if "furos" in d else []):
            f["posicoes"] = [[a * 1.1, z] for a, z in f["posicoes"]]
    y = aprovada(g, y)
    importar(g)
    assert il.situacao(g.e, do_projeto(g, x.id)).nome == il.NO_3D
    ys = {round(abs(q[1]), 4) for q in parafusos(g)}
    assert len(parafusos(g)) == len(y.entrada["furos"]["posicoes"]) and ys == {round(abs(y.entrada["furos"]["posicoes"][0][0]) / 1000, 4)}


def test_mudar_uma_viga_devolve_os_parafusos_a_do_outro_lado():
    """Os parafusos comuns são da primeira. As fiadas distam 100, 200 e 300 mm: com ela 70 mm mais baixa nenhuma coincide, e a outra tem de ficar com todos os seus."""
    from estructo.modelo import ligacoes_modelo as lgm
    g = com_opostas(False, W)
    a, b = no_meio(g, lgp.ALMA)
    x = aprovada(g, lj.nova(leitura(g), [a, b], lt.TOPO))
    importar(g)
    n = len(x.entrada["furos"]["posicoes"])
    assert len(parafusos(g)) == n
    g.h.executar(lgm.ajustar_ligacoes(g.e, cm.alterar(g.e, g.e.ligacoes_metalicas[0].pecas[0], dfs=0.07)))
    assert len(parafusos(g)) == 2 * n


def test_vigas_diferentes_na_mesa_cada_uma_com_a_sua_chapa():
    g = com_opostas(True)
    a, b = no_meio(g, lgp.MESA)
    x = lj.nova(leitura(g), [a, b], lt.TOPO)
    x.entrada["t_chapa"], x.entrada["outra"]["t_chapa"] = 25.0, 19.0
    x = aprovada(g, x)
    assert not importar(g).fora and il.situacao(g.e, x := do_projeto(g, x.id)).nome == il.NO_3D
    for q in x.lugares:
        e = x.entrada["outra"] if q.lado else x.entrada
        [m] = [m for m in g.e.ligacoes_metalicas if m.id == q.macro]
        c = chapa(g, m)
        h = 258.0 if q.lado else 310.0
        assert m.pecas[0] == (b if q.lado else a).pecas[0]
        assert c.espessura == (19.0 if q.lado else 25.0) and lados(c)[1] == pytest.approx(h + e["sobra_sup"] + e["sobra_inf"])
    # o mesmo detalhe trocado de lado não é o calculado
    trocada = copy.deepcopy(x)
    for q in trocada.lugares:
        q.lado = 1 - q.lado
    assert il.situacao(g.e, trocada).nome != il.NO_3D


def test_chapa_simples_na_alma_para_antes_das_mesas_ou_entra_entre_elas():
    """Mesas de 256 mm e alma de 10,5: da face da alma à ponta das mesas são 122,75 mm. A viga começa 10 mm depois disso, ou a 10 mm da alma quando entra."""
    from estructo.geometria.solidos_metalicos import das_vigas
    for dentro, comeca in ((False, 128.0 + 10.0), (True, 5.25 + 10.0)):
        g = galpao(False)
        lugar = next(x for x in do_no(g, lgp.ALMA) if len(x.pontas) == 1 and x.ponto[0] < 1.0)
        p = na_entrada(lgp.ALMA, lt.CHAPA_SIMPLES, dentro=dentro, folga=10.0)
        x = dimensionada_no(g, lgp.ALMA, p, [lugar.pecas])
        assert not importar(g).fora
        m = macro(g, do_projeto(g, x.id))
        viga = lugar.pecas[0]
        assert min(s.caixa[0] for s in das_vigas(g.e, {viga})[viga]) == pytest.approx(comeca / 1000, abs=1e-4)
        c = chapa(g, m)
        # os furos onde a calculadora os pôs, medidos da face da alma
        xs = sorted({round(1000 * q[0] - 5.25, 1) for q in parafusos(g)})
        assert xs == sorted({round(a, 1) for a, _z in p.furos.posicoes}) and lados(c) == (p.largura_chapa, p.altura_chapa)


def test_viga_em_viga_com_o_recorte_da_calculadora():
    """W 200 na W 310, topos no mesmo nível: a mesa de 9,7 mais 10 de folga pede 19,7, e se recortam 20; a mesa avança (165 − 5,8)/2 = 79,6, mais 10: 90."""
    g = com_viga_em_viga()
    lugar = na_v1(g)[0]
    p = na_entrada(lgp.VIGA, lt.CHAPA_SIMPLES, W20, W)
    assert (p.recorte_cima, p.recorte_baixo, p.recorte_comprimento) == (20.0, 0.0, 90.0)
    x = dimensionada_no(g, lgp.VIGA, p, [lugar.pecas])
    assert not importar(g).fora and il.situacao(g.e, x := do_projeto(g, x.id)).nome == il.NO_3D
    m = macro(g, x)
    assert (m.parametros["recorte_cima"], m.parametros["recorte_baixo"], m.parametros["recorte_comprimento"]) == (20.0, 0.0, 90.0)
    assert p.recorte_raio == m.parametros["recorte_raio"] == 10.0
    assert lados(chapa(g, m)) == (p.largura_chapa, p.altura_chapa) and len(parafusos(g)) == len(p.furos.posicoes)
    # na viga, a contar da face da alma (2,9 mm do eixo): começa a 10, com o topo 20 mm mais baixo, e a mesa volta a 90
    from estructo.geometria.solidos_metalicos import das_vigas
    v = np.array([q for s in das_vigas(g.e, {lugar.pecas[0]})[lugar.pecas[0]] for q in s.vertices])
    topo = v[:, 2].max()
    assert v[:, 1].min() == pytest.approx(0.0129, abs=1e-4) and v[v[:, 1] < 0.0925 - p.recorte_raio / 1000][:, 2].max() == pytest.approx(topo - 0.020, abs=1e-4)
    assert v[np.isclose(v[:, 2], topo)][:, 1].min() == pytest.approx(0.0929, abs=1e-4)


def test_vigas_em_viga_opostas_de_perfis_diferentes():
    g = com_viga_em_viga("W 150 × 13,0")
    lida = leitura(g)
    a, b = sorted(na_v1(g), key=lambda x: x.perfis[0] != W20)
    x = aprovada(g, lj.nova(lida, [a, b]))
    assert x.dois_detalhes and x.entrada["tipo"] == lt.CHAPA_SIMPLES and not lj.falta_o_outro_lado(lida, x)
    r = importar(g)
    assert not r.fora and r.lugares == 2 and il.situacao(g.e, do_projeto(g, x.id)).nome == il.NO_3D


def test_enrijecedor_atras_da_alma_nao_bate_na_viga_do_outro_lado():
    g = com_opostas(False)
    a, _b = no_meio(g, lgp.ALMA)
    x = dimensionada_no(g, lgp.ALMA, na_entrada(lgp.ALMA, lt.TOPO, enrijecedores=12.5), [a.pecas])
    s = il.situacao(g.e, x)
    assert s.nome == il.PRONTA and "do outro lado" in s.motivo and importar(g).diferenca is None


def test_macro_gravada_antes_dos_parametros_novos_continua_no_3d():
    g = galpao()
    lugar = do_no(g, lgp.MESA)[0]
    x = dimensionada(g, na_entrada(lgp.MESA, lt.TOPO), [lugar.pecas])
    importar(g)
    m = macro(g, do_projeto(g, x.id))
    del m.parametros["atras"]
    assert il.situacao(g.e, do_projeto(g, x.id)).nome == il.NO_3D


# --- o arquivo ----------------------------------------------------------------------------------------------------------
def test_o_lado_vai_e_volta_no_arquivo(tmp_path):
    from estructo.modelo import arquivo_provisorio as ap
    g = com_opostas(True)
    x = aprovada(g, lj.nova(leitura(g), no_meio(g, lgp.MESA)))
    ap.salvar(g.projeto, tmp_path / "x.estructo")
    lido = ap.abrir(tmp_path / "x.estructo")
    [volta] = getattr(lido, "projeto", lido).edificios[0].ligacoes_projeto
    assert volta == x and [q.lado for q in volta.lugares] == [0, 1]


def test_lado_1_sem_o_detalhe_dele_e_recusado():
    x = lgp.LigacaoDeProjeto("LG1", lgp.MESA, [lgp.LugarDaLigacao(["a", "b"], lado=1)], gd.guardar(na_entrada(lgp.MESA, lt.TOPO)))
    assert any("outro lado" in e for e in lgp.validar_ligacoes_de_projeto([x]))


def test_nos_de_tipos_diferentes_nao_se_juntam():
    g = com_viga_em_viga()
    lida = leitura(g)
    with pytest.raises(lm.LigacaoInvalida):
        lj.nova(lida, [do_no(g, lgp.MESA)[0], do_no(g, lgp.VIGA)[0]])

