"""AS.4j: a emenda, a chapa de topo e a chapa simples do I soldado de altura variável em «Ligações do projeto»: o que o modelo dá à calculadora e o que volta ao 3D.

Oráculos à mão: as retas das mesas, no modelo de `test_macros_altura_variavel_as4j`. A viga VX tem 800 mm em x = 0 e 400 em x = 8 m (perde 0,05 m por metro), a
z = 5 m; o pilar P é W 610 × 174,0 (d 616, tw 14 mm).
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest
from test_joelho_e_cumeeira_as4h import cantos
from test_ligacoes_do_projeto_met29 import chapa, do_projeto, importar, macro
from test_macros_altura_variavel_as4j import PILAR, VIGA, Y, Z, com_viga, faces, obra

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import perfis_metalicos as pf

CASOS = {"ELU 1": (5.0, 0.0, -30.0, 0.0, 20.0, 0.0)}


def lugar(g, no):
    """O da peça de altura variável; o galpão de apoio tem outros."""
    achados = [x for x in lp.lugares(g.e) if x.no == no and x.medidas]
    assert len(achados) == 1, [(x.no, x.motivo, x.perfis) for x in lp.lugares(g.e) if any("IV" in p for p in x.perfis)]
    return achados[0]


def leitura(g):
    return lj.Leitura(g.projeto, g.e, lp.lugares(g.e))


def no_3d(g, p, x):
    """A ligação calculada `p` posta no 3D, e a macro dela."""
    d = gd.guardar(replace(p, casos=CASOS))
    y = lgp.LigacaoDeProjeto(lgp.proximo_nome(g.e), x.no, [lgp.LugarDaLigacao(list(x.pecas))], d, lgp.DIGITADOS,
                             resultado={"ok": True, "aproveitamento": 0.8, "assinatura": lgp.assinatura(d)})
    g.h.executar(lgp.guardar(g.e, y))
    s = il.situacao(g.e, y)
    assert (s.nome, s.motivo) == (il.PRONTA, "")
    r = importar(g)
    assert r.fora == [] and r.lugares == 1
    y = do_projeto(g, y.id)
    assert il.situacao(g.e, y).nome == il.NO_3D
    return y, macro(g, y)


def faixa(pontos, eixo=2):
    v = [p[eixo] for p in pontos]
    return min(v), max(v)


def da_montagem(p, nome, o, sentido=1.0):
    """Os vértices de uma peça da calculadora levados ao edifício: X da ligação em X global."""
    q = lt.montar(replace(p, casos=CASOS)).peca(nome)
    v = np.vstack(q.poligonos)
    n = q.normal * q.t / 2
    return [np.array(o) + np.array([sentido * c[0], sentido * c[1], c[2]]) for w in (v - n, v + n) for c in w]


# --- a viga na alma do pilar -----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("posicao", ["Meio", "Abaixo", "Acima"])
@pytest.mark.parametrize("ao_contrario", [False, True])
def test_o_que_o_modelo_da_a_calculadora(posicao, ao_contrario):
    g = com_viga(posicao, giro="alma", ao_contrario=ao_contrario)
    x = lugar(g, lgp.ALMA)
    baixo, cima = faces(posicao, 0.007)                     # a face da alma do pilar está a 7 mm do eixo
    m = x.medida(0)
    assert m.perfil == VIGA and m.altura == pytest.approx(1000 * (cima - baixo), abs=0.1) and m.cone == pytest.approx(-0.05, abs=1e-5)
    assert m.reta == {"Meio": lt.NENHUMA, "Abaixo": lt.CIMA, "Acima": lt.BAIXO}[posicao]
    assert x.pontas[0].o == pytest.approx((0.007, Y, (baixo + cima) / 2), abs=1e-5)
    e = lj.nova(leitura(g), [x]).entrada
    assert lp.Medida.guardada(e["viga"]).difere(m, "") == "" and e["pilar"]["perfil"] == PILAR


@pytest.mark.parametrize("tipo, nome, chave", [(lt.TOPO, "Chapa de topo", "CH"), (lt.CHAPA_SIMPLES, "Chapa simples", "CH")])
@pytest.mark.parametrize("posicao", ["Meio", "Abaixo", "Acima"])
def test_na_alma_do_pilar_vai_ao_3d_igual_ao_calculado(tipo, nome, chave, posicao):
    g = com_viga(posicao, giro="alma")
    x = lugar(g, lgp.ALMA)
    p = gd.ler(lj.nova(leitura(g), [x], tipo).entrada)
    _y, m = no_3d(g, p, x)
    assert faixa(cantos(chapa(g, m, chave))) == pytest.approx(faixa(da_montagem(p, nome, x.pontas[0].o)), abs=2e-4)
    furos = [q for q in g.e.parafusos_metalicos if q.id == m.criadas["PF"]][0].lugares
    alturas = sorted({round(float(q[2]), 4) for q in furos})
    assert alturas == pytest.approx(sorted({round(x.pontas[0].o[2] + z / 1000, 4) for _a, z in p.furos.posicoes}), abs=2e-4)


@pytest.mark.parametrize("tipo, nome", [(lt.TOPO, "Chapa de topo"), (lt.CHAPA_SIMPLES, "Chapa simples")])
@pytest.mark.parametrize("L", [2.0, 4.0])
@pytest.mark.parametrize("sobe", [1, -1])
@pytest.mark.parametrize("h0, h1", [(800, 400), (400, 800)])
def test_linha_inclinada_com_a_mesa_em_nivel(tipo, nome, L, sobe, h0, h1):
    """Lançada pelo meio da altura, com a ponta de lá mais alta ou mais baixa em metade da diferença de altura, a viga fica com uma mesa em nível. A chapa
    e os furos ficam no meio da altura da face, sem subir com a linha. As alturas do nome ficam no esquadro da linha lançada, em cada ponta: daí saem as duas retas das mesas."""
    g = obra(("VX", (0.0, Y, 5.0), (L, Y, 5.0 + sobe * (h0 - h1) / 2000), f"IV {h0}/{h1} × 200 × 8 × 12,5", "Meio"), giro="alma")
    x = lugar(g, lgp.ALMA)
    assert g.P.perfil == PILAR and x.medida(0).reta == (lt.CIMA if sobe > 0 else lt.BAIXO)
    dz = sobe * (h0 - h1) / 2000
    c, s = L / math.hypot(L, dz), dz / math.hypot(L, dz)
    mesas = []
    for k in (0.5, -0.5):
        xa, za, xb, zb = -k * h0 / 1000 * s, 5.0 + k * h0 / 1000 * c, L - k * h1 / 1000 * s, 5.0 + dz + k * h1 / 1000 * c
        mesas.append(za + (0.007 - xa) * (zb - za) / (xb - xa))              # na face da alma, a 7 mm do eixo do pilar
    meio = sum(mesas) / 2
    p = gd.ler(lj.nova(leitura(g), [x], tipo).entrada)
    _y, m = no_3d(g, p, x)
    c = faixa(cantos(chapa(g, m, "CH")))
    assert c == pytest.approx(faixa(da_montagem(p, nome, x.pontas[0].o)), abs=2e-4)
    if tipo == lt.CHAPA_SIMPLES:
        assert sum(c) / 2 == pytest.approx(meio, abs=5e-4)
        assert c[1] - c[0] == pytest.approx(p.altura_chapa / 1000, abs=1e-5)


# --- a emenda -------------------------------------------------------------------------------------------------------------
def emendada(a="IV 800/600 × 200 × 8 × 12,5", b="IV 600/400 × 200 × 8 × 12,5", posicao="Abaixo", sobe=0.0, vira=False):
    """VX partida em x = 4 m, sem pilar perto; `sobe`: m por metro da linha lançada; `vira`: a segunda peça lançada ao contrário."""
    p = [(x, Y + 3.0, Z + sobe * x) for x in (0.5, 4.0, 7.5)]
    segunda = ("V2", p[2], p[1], pf.invertido(b), posicao) if vira else ("V2", p[1], p[2], b, posicao)
    return obra(("V1", p[0], p[1], a, posicao), segunda)


@pytest.mark.parametrize("posicao", ["Meio", "Abaixo", "Acima"])
@pytest.mark.parametrize("vira", [False, True])
def test_a_mesma_peca_partida(posicao, vira):
    """A altura perde 0,2 m em 3,5 m nos dois lados: a emenda não quebra as mesas, e a viga da calculadora é a que se estreita."""
    g = emendada(posicao=posicao, vira=vira)
    x = lugar(g, lgp.EMENDA)
    m = x.medida(0)
    assert m.perfil == "IV 600/400 × 200 × 8 × 12,5" and m.altura == pytest.approx(600.0, abs=0.1) and m.cone == pytest.approx(-0.2 / 3.5, abs=1e-5)
    assert m.reta == {"Meio": lt.NENHUMA, "Abaixo": lt.CIMA, "Acima": lt.BAIXO}[posicao] and x.cone_outro is None
    assert x.pontas[0].peca == g.V2.id and x.pontas[0].X == pytest.approx((1.0, 0.0, 0.0), abs=1e-9)
    assert x.pontas[0].o == pytest.approx((4.0, Y + 3.0, Z + {"Meio": 0.0, "Abaixo": -0.3, "Acima": 0.3}[posicao]), abs=1e-5)


@pytest.mark.parametrize("tipo, pares", [(lt.EMENDA_TOPO, [("Chapa de topo", "CHB"), ("Chapa de topo (outro lado)", "CH")]), (lt.EMENDA_TALAS, [("Tala superior", "TMC"), ("Tala inferior", "TMB")])])
@pytest.mark.parametrize("posicao", ["Meio", "Abaixo", "Acima"])
def test_a_emenda_vai_ao_3d_igual_a_calculada(tipo, pares, posicao):
    g = emendada(posicao=posicao)
    x = lugar(g, lgp.EMENDA)
    p = gd.ler(lj.nova(leitura(g), [x], tipo).entrada)
    if tipo == lt.EMENDA_TALAS:                             # a macro tem um só espaçamento e uma só distância à ponta
        xs = (33.5, 108.5)                                  # 1,75 d da ponta, onde a tala da calculadora acaba
        p = replace(p, furos=replace(p.furos, d=19.05, posicoes=[(a, z) for a in xs for z in (-150.0, -75.0, 0.0, 75.0, 150.0)]),
                    furos_mesa=replace(p.furos_mesa, d=19.05, posicoes=[(a, y) for a in xs for y in (-50.0, 50.0)]), altura_chapa=390.0)
    _y, m = no_3d(g, p, x)
    for nome, chave in pares:
        assert faixa(cantos(chapa(g, m, chave))) == pytest.approx(faixa(da_montagem(p, nome, x.pontas[0].o)), abs=5e-4), nome


def test_a_emenda_inclinada_corre_ao_longo_da_viga():
    """Um banzo de galpão que sobe 10 %: a chapa fica no esquadro da mesa de cima, e os esforços se leem nos eixos dela."""
    g = emendada(sobe=0.1)
    x = lugar(g, lgp.EMENDA)
    c = 1 / 1.01 ** 0.5
    assert x.pontas[0].X == pytest.approx((c, 0.0, 0.1 * c), abs=1e-6) and x.pontas[0].Z == pytest.approx((-0.1 * c, 0.0, c), abs=1e-6)
    assert x.medida(0).reta == lt.CIMA
    p = gd.ler(lj.nova(leitura(g), [x]).entrada)
    _y, m = no_3d(g, p, x)
    ao_longo = [(q - np.array(x.pontas[0].o)) @ np.array(x.pontas[0].Z) for q in cantos(chapa(g, m, "CHB"))]
    assert (min(ao_longo), max(ao_longo)) == pytest.approx(faixa(da_montagem(p, "Chapa de topo", (0.0, 0.0, 0.0))), abs=2e-4)


def test_a_outra_viga_de_altura_constante():
    """A mísula soldada que acaba na viga de altura constante: a de altura variável é a da calculadora, venha de que lado vier."""
    g = emendada("VS 400 × 44", "IV 400/800 × 200 × 4,8 × 9,5")
    x = [q for q in lp.lugares(g.e) if g.V1.id in q.pecas and g.V2.id in q.pecas][0]
    if x.motivo:
        pytest.fail(x.motivo)
    assert x.medida(0).cone == pytest.approx(0.4 / 3.5, abs=1e-5) and x.cone_outro == 0.0 and x.pontas[0].peca == g.V2.id
    p = gd.ler(lj.nova(leitura(g), [x]).entrada)
    assert p.tipo == lt.EMENDA_TOPO and lt.cunha_de_la(p).faces(1.0) == pytest.approx((-0.2, 0.2))
    no_3d(g, p, x)
    # a tala de baixo teria de ser dobrada
    y = lj.nova(leitura(g), [x], lt.EMENDA_TALAS)
    with pytest.raises(Exception, match="dobrada"):
        gd.montar(y.entrada)


@pytest.mark.parametrize("b, motivo", [("IV 600/400 × 150 × 8 × 12,5", "perfis diferentes"), ("IV 500/400 × 200 × 8 × 12,5", "mesma altura")])
def test_emendas_que_nao_se_calculam(b, motivo):
    g = emendada(b=b, posicao="Meio")
    x = [q for q in lp.lugares(g.e) if g.V1.id in q.pecas and g.V2.id in q.pecas][0]
    assert motivo in x.motivo


def test_as_emendas_dos_dois_lados_do_galpao_sao_o_mesmo_detalhe():
    g = emendada()
    b = [bm.BarraMetalica(n, inicio=(20.0 - v.inicio[0], *v.inicio[1:]), fim=(20.0 - v.fim[0], *v.fim[1:]), perfil=v.perfil, funcao=v.funcao, pos_altura=v.pos_altura)
         for n, v in (("V4", g.V2), ("V3", g.V1))]
    g.e.barras_metalicas += b
    xs = [x for x in lp.lugares(g.e) if x.no == lgp.EMENDA and x.medidas]
    assert len(xs) == 2 and len({x.forma for x in xs}) == 1 and xs[0].forma
    novas, _saem = lj.sugerir_grupos(leitura(g))
    assert [len(x.lugares) for x in novas if x.no == lgp.EMENDA and "IV" in x.entrada["viga"]["perfil"]] == [2]


# --- viga em viga e o pilar de altura variável ----------------------------------------------------------------------------
@pytest.mark.parametrize("posicao", ["Meio", "Abaixo", "Acima"])
def test_viga_na_alma_da_viga_variavel(posicao):
    """A W 310 × 38,7 (d = 310) chega em x = 2 m, onde VX tem 700 mm: o topo da VX fica acima do dela o que as retas dizem."""
    z = Z + {"Meio": 0.0, "Abaixo": -0.3, "Acima": 0.3}[posicao]
    g = obra(("VX", (0.0, Y, Z), (8.0, Y, Z), VIGA, posicao), ("T1", (2.0, Y, z), (2.0, Y + 4.0, z), "W 310 × 38,7", "Meio"))
    x = [q for q in lp.lugares(g.e) if q.pecas == (g.T1.id, g.VX.id)][0]
    assert x.no == lgp.VIGA and x.medida(1).altura == pytest.approx(700.0, abs=0.1) and abs(x.medida(1).cone) == pytest.approx(0.05, abs=1e-5)
    assert x.desnivel == pytest.approx(1000 * (faces(posicao, 2.0)[1] - z) - 155.0, abs=0.51)
    p = gd.ler(lj.nova(leitura(g), [x]).entrada)
    assert p.tipo == lt.CHAPA_SIMPLES
    _y, m = no_3d(g, p, x)
    assert faixa(cantos(chapa(g, m))) == pytest.approx(faixa(da_montagem(p, "Chapa simples", x.pontas[0].o)), abs=2e-4)


def pilar_variavel(giro=(0.0, 1.0, 0.0)):
    """O pilar PV vai de 400 mm em z = 0 a 800 em z = 8 m; a viga T1 chega à alma dele a z = 5 m, onde ele tem 650."""
    g = obra(("T1", (4.0, Y, Z), (8.0, Y, Z), "W 310 × 38,7", "Meio"))
    q = bm.BarraMetalica("PV", inicio=(4.0, Y, 0.0), fim=(4.0, Y, 8.0), perfil="IV 400/800 × 200 × 8 × 12,5", funcao="Pilar")
    q.angulo = bm.giro_para(q.inicio, q.fim, giro)
    g.e.barras_metalicas.append(q)
    g.PV = q
    return g


@pytest.mark.parametrize("tipo, nome", [(lt.TOPO, "Chapa de topo"), (lt.CHAPA_SIMPLES, "Chapa simples")])
def test_viga_na_alma_do_pilar_variavel(tipo, nome):
    g = pilar_variavel()
    x = [q for q in lp.lugares(g.e) if q.pecas == (g.T1.id, g.PV.id)][0]
    assert x.no == lgp.ALMA and x.medida(1).altura == pytest.approx(650.0, abs=0.1) and x.medida(1).cone == pytest.approx(-0.05, abs=1e-5)
    p = gd.ler(lj.nova(leitura(g), [x], tipo).entrada)
    _y, m = no_3d(g, p, x)
    assert faixa(cantos(chapa(g, m))) == pytest.approx(faixa(da_montagem(p, nome, x.pontas[0].o)), abs=2e-4)


def test_a_mesa_do_pilar_variavel_e_do_joelho():
    g = pilar_variavel((1.0, 0.0, 0.0))
    x = [q for q in lp.lugares(g.e) if q.pecas == (g.T1.id, g.PV.id)][0]
    assert x.no == lgp.JOELHO or "joelho de pórtico" in x.motivo


# --- o que desatualiza ----------------------------------------------------------------------------------------------------
def test_mudar_a_altura_desatualiza_e_reler_acerta():
    g = com_viga(giro="alma")
    x = lugar(g, lgp.ALMA)
    y, _m = no_3d(g, gd.ler(lj.nova(leitura(g), [x]).entrada), x)
    assert lj.reler(leitura(g), y).entrada == y.entrada
    g.VX.fim = (4.0, Y, Z)                                  # a mesma queda na metade do comprimento: 0,1 m por metro
    s = il.situacao(g.e, y)
    assert s.nome == il.DESATUALIZADA and "−100 mm por metro" in s.motivo and "−50 mm por metro" in s.motivo
    z = lj.reler(leitura(g), y)
    assert lp.Medida.guardada(z.entrada["viga"]).cone == pytest.approx(-0.1, abs=1e-5)
    assert il.situacao(g.e, z).nome == il.A_DIMENSIONAR
    g.VX.perfil = "W 610 × 174,0"
    y = lj.reler(leitura(g), y)
    assert set(y.entrada["viga"]) == {"nome", "perfil", "aco"}


def test_vigas_iguais_dos_dois_lados_da_alma_entram_na_mesma_conta():
    g = obra(("VX", (0.0, Y, Z), (8.0, Y, Z), VIGA, "Abaixo"), ("VY", (0.0, Y, Z), (-8.0, Y, Z), VIGA, "Abaixo"), giro="alma")
    xs = [x for x in lp.lugares(g.e) if x.no == lgp.ALMA and x.medidas]
    assert len(xs) == 2 and xs[0].forma == xs[1].forma and lp.lados(xs)[1] is None
    x = lj.nova(leitura(g), xs)
    assert "outra" in x.entrada and not x.dois_detalhes
    gd.montar(x.entrada)
    # a outra com mais altura: cada lado com o seu detalhe
    g.VY.perfil = "IV 700/400 × 200 × 8 × 12,5"
    xs = [x for x in lp.lugares(g.e) if x.no == lgp.ALMA and x.medidas]
    x = lj.nova(leitura(g), xs)
    assert x.dois_detalhes and {round(lp.Medida.guardada(e["viga"]).altura) for e in (x.entrada, x.entrada["outra"])} == {800, 700}
    gd.montar(x.entrada)
    assert lj.reler(leitura(g), x).entrada == x.entrada


@pytest.mark.parametrize("posicao", ["Meio", "Abaixo", "Acima"])
def test_a_chapa_simples_sugerida_na_ponta_baixa_cabe_na_macro(posicao):
    """A ponta de 400 mm tem 400 − 2 × (12,5 + 5) = 365 mm de alma plana: a chapa sugerida respeita o filete e vai ao 3D."""
    g = obra(("VX", (0.0, Y, 5.0), (4.0, Y, 5.0), "IV 400/800 × 200 × 8 × 12,5", posicao), giro="alma")
    x = lugar(g, lgp.ALMA)
    p = gd.ler(lj.nova(leitura(g), [x], lt.CHAPA_SIMPLES).entrada)
    assert p.altura_chapa <= 365.0
    no_3d(g, p, x)
