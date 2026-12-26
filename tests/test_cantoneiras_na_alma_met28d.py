"""MET.28d: a macro «Cantoneiras na alma», no 3D, na fabricação, nas pranchas, no CNC e vinda da calculadora.

Oráculos à mão, com as medidas do catálogo em mm: HP 250 × 62,0 (tw 10,5), W 310 × 38,7 (d 310, bf 165, tw 5,8, tf 9,7), W 200 × 15,0 (d 200, tw 4,3)
e L 3.1/2" × 1/4" (aba 88,9, t 6,35; 8,56 kg/m). Parafuso de 3/4": 19,05 mm, com 26 mm de borda mínima (NBR 8800, Tabela 16).
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import replace

import pytest
from test_ligacoes_do_projeto_met29 import W, dimensionada, do_projeto, importar, macro
from test_ligacoes_do_projeto_met29d import W20, com_viga_em_viga, dimensionada_no, na_entrada, na_v1
from test_ligacoes_do_projeto_met29d import galpao as do_projeto_met29
from test_macros_de_ligacao_met28 import caixa, fazer, galpao

from estructo.aco import fabricacao as fb
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import exportar_cnc as ec
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_nos as mn
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import pecas_soldadas as ps

CL, PAR, SOL = lgm.CANTONEIRAS, lgm.PARAFUSADA, lgm.SOLDADA
L = 'L 3.1/2" × 1/4"'


@pytest.fixture
def g():
    return galpao()


def grupo(g, x, chave):
    """mm, os lugares dos parafusos da macro."""
    q = next(q for q in g.e.parafusos_metalicos if q.id == x.criadas[chave])
    return sorted(tuple(round(1000 * v, 1) for v in p) for p in q.lugares)


def pecas(g, x):
    return [c for c in g.e.chapas_metalicas if c.id in x.criadas.values()]


# --- a geometria --------------------------------------------------------------------------------------------------------
def test_na_alma_do_pilar(g):
    """A face da alma está a 5,25 do eixo do P1. O furo na viga: 10 de folga + 40 de borda = 50 da face. No apoio, 50 da quina ou mais, com as
    colunas de 10 em 10: 2 × (2,9 + 50) = 105,8, e ficam 110. A quina ao furo dá 55 − 2,9 = 52,1, e a aba pede 52,1 + 26 = 78,1: a de 3 1/2"."""
    [x] = fazer(g, CL, g.v1, g.p1)
    assert [(c.perfil, c.espessura) for c in pecas(g, x)] == [(L, 230.0)] * 2                     # 2 × 75 + 2 × 40
    zs = [3845.0 + k for k in (-75.0, 0.0, 75.0)]                                                  # o meio da viga: 4000 − 310/2
    assert [(a, z) for a, _y, z in grupo(g, x, "PF")] == [(55.2, z) for z in zs]
    assert {(y, z) for _a, y, z in grupo(g, x, "PA")} == {(y, z) for y in (-55.0, 55.0) for z in zs}
    # os da viga apertam a alma e as duas abas; os do apoio, a aba: a cabeça na face de fora da cantoneira
    assert {abs(y) for _a, y, _z in grupo(g, x, "PF")} == {9.2} and {a for a, _y, _z in grupo(g, x, "PA")} == {11.6}
    assert caixa(g, g.v1)[0] == pytest.approx(0.01525, abs=1e-5)                                   # 5,25 + 10


def test_na_viga_o_recorte_e_as_colunas_dos_dois_lados(g):
    """W 200 na W 310, topos no mesmo nível: a mesa de 9,7 mais 10 pede 20 de recorte, até (165 − 5,8)/2 + 10 = 89,6, de 5 em 5 para cima ou exato."""
    [x] = fazer(g, CL, g.v3, g.v1)
    f = gl.gerar(g.e, x)
    assert f.auto["recorte_cima"] == 20.0 and f.auto["recorte_baixo"] == 0.0 and 89.6 - 1e-6 <= f.auto["recorte_comprimento"] <= 95.0
    assert {z for *_a, z in grupo(g, x, "PF")} == {3862.5, 3937.5}                                 # 3900 ± 75/2
    assert {a for a, _y, _z in grupo(g, x, "PA")} == {2945.0, 3055.0}                              # 3000 ± 55
    assert {y for _a, y, _z in grupo(g, x, "PF")} == {52.9}                                        # 5,8/2 + 50


@pytest.mark.parametrize("lado, sinais", [(lgm.UM_LADO, {1}), (lgm.OUTRO_LADO, {-1}), (lgm.DOIS_LADOS, {1, -1})])
def test_de_um_lado_ou_dos_dois(g, lado, sinais):
    [x] = fazer(g, CL, g.v1, g.p1, lado=lado)
    assert len(pecas(g, x)) == len(sinais) and {math.copysign(1, y) for _a, y, _z in grupo(g, x, "PA")} == sinais
    assert len(grupo(g, x, "PF")) == 3 and len(grupo(g, x, "PA")) == 3 * len(sinais)


@pytest.mark.parametrize("na_viga, no_apoio, grupos, soldas", [
    (PAR, PAR, {"PF", "PA"}, {}), (SOL, PAR, {"PA"}, {"S": ("v1", ps.FABRICA)}), (PAR, SOL, {"PF"}, {"SA": ("p1", ps.FABRICA)}),
    (SOL, SOL, set(), {"S": ("v1", ps.FABRICA), "SA": ("p1", ps.OBRA)})])
def test_cada_aba_parafusada_ou_soldada(g, na_viga, no_apoio, grupos, soldas):
    [x] = fazer(g, CL, g.v1, g.p1, na_viga=na_viga, no_apoio=no_apoio)
    assert set(x.criadas) == {"CL", "CLB", *grupos, *soldas}
    for chave, (peca, uniao) in soldas.items():
        s = next(s for s in g.e.soldas_metalicas if s.id == x.criadas[chave])
        assert (s.principal, s.uniao, set(s.secundarias)) == (getattr(g, peca).id, uniao, {x.criadas["CL"], x.criadas["CLB"]})


@pytest.mark.parametrize("valores, motivo", [
    ({"perfil": 'L 2" × 1/4"'}, "não cabe na aba"), ({"altura": 290.0}, "não cabe na altura livre"), ({"perfil": L, "furo_na_viga": 75.0}, "não cabe na aba")])
def test_o_que_nao_cabe_e_recusado(g, valores, motivo):
    [x] = gl.candidatas(g.e, CL, [g.v1.id, g.p1.id], valores)
    with pytest.raises(lgm.LigacaoInvalida, match=motivo):
        gl.gerar(g.e, x)


def test_refaz_com_a_viga_e_desfaz(g):
    antes = len(g.e.chapas_metalicas)
    [x] = fazer(g, CL, g.v1, g.p1)
    assert len(g.e.chapas_metalicas) == antes + 2
    g.h.desfazer()
    assert len(g.e.chapas_metalicas) == antes and not g.e.ligacoes_metalicas and not g.e.parafusos_metalicos


def test_salvar_e_abrir(g, tmp_path):
    from estructo.modelo.arquivo_provisorio import abrir, salvar
    fazer(g, CL, g.v1, g.p1)
    salvar(g.projeto, tmp_path / "a.estructo")
    lido = abrir(tmp_path / "a.estructo")
    lido = getattr(lido, "projeto", lido).edificios[0]
    assert lido.chapas_metalicas == g.e.chapas_metalicas and lido.ligacoes_metalicas == g.e.ligacoes_metalicas


# --- a fabricação e as pranchas -----------------------------------------------------------------------------------------
def test_solta_tem_marca_propria_e_entra_na_lista(g):
    """Duas de cada ligação, iguais: uma marca só, com 0,230 × 8,56 = 1,97 kg por peça."""
    fazer(g, CL, g.v1, g.p1)
    fazer(g, CL, g.v1, g.p3)
    [m] = [m for m in fb.fabricacao(g.e).marcas if m.marca.startswith("CL")]
    assert (m.marca, m.quantidade, m.peca.perfil) == ("CL1", 4, L) and m.peca.peso == pytest.approx(1.97, abs=0.02)
    furos = m.peca.furos
    assert len(furos) == 6 and Counter(f.eixo for f in furos) in (Counter(u=3, v=3),)


def test_soldada_na_viga_que_passa_nao_junta_os_dois_trechos(g):
    """No P2 a V1 se corta em duas, cada uma com as suas duas cantoneiras: duas vigas de 6 m, nunca uma peça de 12 m com um vão no meio."""
    fazer(g, CL, g.v1, g.p2, na_viga=SOL)
    d = fb.fabricacao(g.e).do_modelo
    minhas = [p for p in d.pecas if any(q.elemento_id == g.v1.id for q in p.lugares)]
    assert sum(len(p.lugares) for p in minhas) == 2
    for p in minhas:
        [perfil] = [q for q in p.partes if q.tipo == pd.PERFIL and q.nome == W]
        ss = [x[0] for f in perfil.faces for x in f]
        # entre eixos 6000, menos 5,25 + 10 de folga no P2 e 5,25 + 16 da chapa de topo típica na outra ponta
        assert max(ss) - min(ss) == pytest.approx(5963.5, abs=0.1)
        assert [q.marca for q in p.partes if q.nome == L] == ["CL1", "CL1"]


def test_quadro_de_nos_conta_os_parafusos_das_duas_abas(g):
    """3 na alma da viga e 3 em cada aba no apoio: 9 no nó do P1."""
    fazer(g, CL, g.v1, g.p1)
    o = md.montar(g.e)
    [t] = [t for t in o.ligacoes if any(n.na_alma for n in t.nos)]
    [linha] = [x for x in mn.linhas_do_quadro(o.ligacoes) if x[0] == t.nome]
    assert linha[1] == "1" and linha[3] == "Viga em pilar" and linha[-1] == '9x ø3/4"x2"'          # 16,9 e 18,5 de pega: as duas dão 2"


@pytest.mark.parametrize("na_viga", [PAR, SOL])
def test_cnc_tem_uma_linha_por_cantoneira(g, na_viga):
    fazer(g, CL, g.v1, g.p1, na_viga=na_viga)
    linhas = [x for x in ec.linhas(g.e) if x.descricao.startswith("L 3.1/2")]
    assert [(x.quantidade, x.peca is not None) for x in linhas][0][1] and sum(x.quantidade for x in linhas) == 2


# --- da calculadora ao 3D -----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("girado", [True, False])
def test_importar_no_pilar(girado):
    """Os furos do 3D são os da conta: na viga a 45 da face do apoio, no apoio a ±y do meio da viga, nas mesmas alturas."""
    g = do_projeto_met29(girado)
    no = lgp.MESA if girado else lgp.ALMA
    lugar = next(x for x in lp.lugares(g.e) if x.no == no and x.calculavel)
    p = na_entrada(no, lt.CANTONEIRAS)
    x = dimensionada(g, p, [lugar.pecas]) if girado else dimensionada_no(g, no, p, [lugar.pecas])
    assert not importar(g).fora and il.situacao(g.e, x := do_projeto(g, x.id)).nome == il.NO_3D
    m = macro(g, x)
    assert m.tipo == CL and m.parametros["perfil"] != lgm.AUTOMATICO
    passa = len(lugar.pontas)
    na_viga = [q for k, i in m.criadas.items() if k.startswith("PF") for q in next(y for y in g.e.parafusos_metalicos if y.id == i).lugares]
    no_apoio = [q for k, i in m.criadas.items() if k.startswith("PA") for q in next(y for y in g.e.parafusos_metalicos if y.id == i).lugares]
    face = (246.0 if girado else 10.5) / 2
    ponta = lugar.pontas[0]
    eixo = ponta.o[0] * 1000 - ponta.X[0] * face
    assert {round(abs(1000 * q[0] - eixo), 1) for q in na_viga} == {round(face + p.furos.posicoes[0][0], 1)} and len(na_viga) == passa * len(p.furos.posicoes)
    meio = ponta.o[1] * 1000
    assert {round(1000 * q[1] - meio, 1) for q in no_apoio} == {round(y, 1) for y, _z in p.furos_mesa.posicoes}
    altura = {round(1000 * q[2], 1) for q in no_apoio}
    assert altura == {round(1000 * q[2], 1) for q in na_viga} and len(altura) == len({z for _y, z in p.furos_mesa.posicoes})


def test_importar_na_viga_com_o_recorte():
    g = com_viga_em_viga()
    p = na_entrada(lgp.VIGA, lt.CANTONEIRAS, W20, W)
    x = dimensionada_no(g, lgp.VIGA, p, [na_v1(g)[0].pecas])
    assert not importar(g).fora and il.situacao(g.e, x := do_projeto(g, x.id)).nome == il.NO_3D
    v = macro(g, x).parametros
    assert (v["recorte_cima"], v["recorte_baixo"], v["recorte_comprimento"]) == (p.recorte_cima, p.recorte_baixo, p.recorte_comprimento) == (20.0, 0.0, 90.0)


def test_o_que_a_macro_nao_repete():
    p = na_entrada(lgp.MESA, lt.CANTONEIRAS)
    zs = sorted({z for _y, z in p.furos_mesa.posicoes})
    casos = [(replace(p, largura_chapa=100.0), "não está no catálogo"), (replace(p, t_chapa=7.0), "não está no catálogo"),
             (replace(p, furos_mesa=replace(p.furos_mesa, d=22.225)), "são diferentes"),
             (replace(p, furos_mesa=replace(p.furos_mesa, atrito=0.35)), "atrito"),
             (replace(p, furos_mesa=replace(p.furos_mesa, posicoes=[(y, z + 10) for y, z in p.furos_mesa.posicoes])), "alturas diferentes"),
             (replace(p, furos=replace(p.furos, posicoes=[(x, z) for x in (50.0, 110.0) for z in zs])), "uma coluna")]
    for q, motivo in casos:
        with pytest.raises(il.NaoVaiAo3D, match=motivo):
            il.parametros(q)
    assert il.parametros(p)["perfil"] == 'L 3" × 1/4"'                                             # furo a 50 − 2,9 da quina, + 26 = 73,1 ≤ 76,2


# --- a tela -------------------------------------------------------------------------------------------------------------
def test_o_painel_diz_cantoneiras(g):
    from estructo_ui.vista_trabalho import ligacoes as tela
    f = gl.gerar(g.e, gl.candidatas(g.e, CL, [g.v1.id, g.p1.id], {})[0])
    assert tela._resumo(f).startswith("2 cantoneiras e 9 parafusos")
