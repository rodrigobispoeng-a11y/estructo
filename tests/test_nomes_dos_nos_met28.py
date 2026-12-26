"""MET.28: o nome dos nós da estrutura metálica.

Oráculos contados à mão, só com os nós das vigas; os dos contraventamentos estão em `test_chapas_de_no_met22b`. Galpão (`capturar_met21b`): eixos 1 a 3 por A e B, vigas em dois níveis, 3 × 2 × 2 = 12 nós; os do eixo 2 recebem
duas vigas longitudinais (4) e os dos eixos 1 e 3 uma só (8). A chapa simples fica sempre do mesmo lado da alma da viga; por isso o canto
1-A é o 3-B girado de meia-volta, e o 1-B é o 3-A: 4 e 4. Galpão de tesouras: 8 pilares, 4 de ponta com uma viga e 4 do meio com duas."""
import copy
import math
import random
import re
from collections import Counter
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import metalica_bases as mb
from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_elevacoes as me
from estructo.aplicacoes import metalica_nos as mn
from estructo.desenho import etapas_detalhamento as etapas
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import pecas_detalhadas as pd
from tests.test_macros_metalicas_met20d import _completo
from tools.bench.capturar_met21b import galpao


@pytest.fixture(scope="module")
def cena():
    p, e = galpao(contraventado=False)
    return mc.montar(e, fb.fabricacao(e, p.criterios), fb.regras(e, p.criterios))


@pytest.fixture(scope="module")
def desenhos():
    p, e = galpao(contraventado=False)
    cm.aplicar(e, etapas.estrutura_metalica(p, e).diferenca)
    return {d.nome: d for d in e.documentos}


def _textos(d) -> list[str]:
    return [o.anotacao.texto for o in d.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


def _levada(cena, M, t=(0.0, 0.0, 0.0)):
    """Outra cena, com tudo levado por x → M·x + t."""
    c, t = copy.deepcopy(cena), np.array(t, float)
    for p in c.pecas:
        for k in p.corpos:
            k.faces = [f @ M.T + t for f in k.faces]
            q = np.vstack(k.faces)
            k.caixa = (q.min(0), q.max(0))
        p.R, p.T = M @ p.R, M @ p.T + t
        p.__post_init__()
    for b in c.parafusos:
        b.p, b.d = M @ b.p + t, M @ b.d
    return c


def _giro(graus: float):
    a = math.radians(graus)
    return np.array([[math.cos(a), -math.sin(a), 0.0], [math.sin(a), math.cos(a), 0.0], [0.0, 0.0, 1.0]])


ESPELHO = np.diag([-1.0, 1.0, 1.0])


def _contagem(nos):
    return sorted((t.quantidade, t.espelhados) for t in mn.tipos(nos))


# --- quais são iguais -------------------------------------------------------------------------------------------------
def test_nos_do_galpao_contados_a_mao(cena):
    ts = mn.tipos(mc.nos(cena))
    assert [(t.nome, t.quantidade, t.espelhados, len(t.nos[0].vigas)) for t in ts] == [("DET. 01", 4, 0, 2), ("DET. 02", 4, 0, 2), ("DET. 03", 4, 0, 3)]
    onde = [{(round(n.ponto[0] / 1000), round(n.ponto[1] / 1000)) for n in t.nos} for t in ts]
    assert onde == [{(0, 0), (12, 8)}, {(12, 0), (0, 8)}, {(6, 0), (6, 8)}]


def test_nos_do_galpao_de_tesouras():
    p, e, *_ = _completo()
    c = mc.montar(e, fb.fabricacao(e, p.criterios), fb.regras(e, p.criterios))
    assert [(t.nome, t.quantidade, len(t.nos[0].vigas)) for t in mn.tipos(n for n in mc.nos(c) if n.tipo not in mc.DAS_BARRAS)] == [
        ("DET. 01", 4, 1), ("DET. 02", 4, 2)]                # os dos contraventamentos, em `test_chapas_de_no_met22b`


@pytest.mark.parametrize("graus", [15.0, 90.0, 137.0, 180.0])
def test_girado_em_planta_tem_o_mesmo_nome(cena, graus):
    outra = _levada(cena, _giro(graus), (50000.0, 0.0, 1200.0))
    assert _contagem(mc.nos(cena) + mc.nos(outra)) == [(8, 0)] * 3


def test_espelhado_tem_o_mesmo_nome_e_conta_a_parte(cena):
    """No espelho a chapa passa para o outro lado da alma: cada canto ganha 4 espelhados; o do meio, que não é simétrico, também."""
    outra = _levada(cena, ESPELHO, (-50000.0, 0.0, 0.0))
    ts = mn.tipos(mc.nos(cena) + mc.nos(outra))
    assert [(t.quantidade, t.espelhados) for t in ts] == [(8, 4)] * 3
    assert mn.titulo(ts[0]) == ("DET. 01 (8X)", "SENDO 4 ESPELHADOS")


def test_a_mao_desenhada_e_a_que_mais_se_repete(cena):
    outra = _levada(cena, ESPELHO, (-50000.0, 0.0, 0.0))                      # as espelhadas vêm antes em planta
    do_meio = [n for n in mc.nos(outra) if len(n.vigas) == 3][:1]
    nos = [n for n in mc.nos(cena) if len(n.vigas) == 3]
    (t,) = mn.tipos(do_meio + nos)
    assert (t.quantidade, t.espelhados) == (5, 1) and t.nos[0].ponto[0] > 0 and t.nos[-1] is do_meio[0]
    assert mn.titulo(t) == ("DET. 01 (5X)", "SENDO 1 ESPELHADO")


def test_a_ordem_das_pecas_nao_muda_os_nomes(cena):
    nos = mc.nos(cena)
    certo = {n.chave: t.nome for t in mn.tipos(nos) for n in t.nos}
    primeiro = [t.nos[0].chave for t in mn.tipos(nos)]
    for semente in range(3):
        outros = nos[:]
        random.Random(semente).shuffle(outros)
        ts = mn.tipos(outros)
        assert {n.chave: t.nome for t in ts for n in t.nos} == certo and [t.nos[0].chave for t in ts] == primeiro


def _mudar(cena, o_que: str, mm: float):
    """O nó 2-A de baixo com uma coisa diferente."""
    c = copy.deepcopy(cena)
    n = min((n for n in mc.nos(c) if len(n.vigas) == 3), key=lambda n: (n.ponto[2], n.ponto[1]))
    if o_que == "parafuso":
        for b in n.parafusos[:1]:
            b.comprimento = '4"'
    elif o_que == "furo":
        for b in n.parafusos:
            b.p = b.p + np.array([0.0, 0.0, mm])
    elif o_que == "aço":
        k = min((k for k in n.apoio.corpos if k.tipo == pd.CHAPA), key=lambda k: float(np.linalg.norm((k.caixa[0] + k.caixa[1]) / 2 - n.ponto)))
        k.dados = replace(k.dados, aco="ASTM A572 Gr. 50")
    elif o_que == "perfil":
        n.vigas[0].perfil = "W 360 × 51,0"
    elif o_que == "espessura":                               # a face de fora de uma chapa de topo
        k = next(k for v in n.vigas for k in v.corpos if k.tipo == pd.CHAPA and np.ptp(np.vstack(k.faces)[:, 1]) < 20)
        y = k.caixa[1][1]
        k.faces = [np.where((np.arange(3) == 1) & (np.abs(f - y) < 0.1), f + mm, f) for f in k.faces]
        k.caixa = (k.caixa[0], k.caixa[1] + np.array([0.0, mm, 0.0]))
    else:                                                    # a chapa mais perto do nó, do pilar
        k = min((k for k in n.apoio.corpos if k.tipo == pd.CHAPA), key=lambda k: float(np.linalg.norm((k.caixa[0] + k.caixa[1]) / 2 - n.ponto)))
        k.faces = [f + np.array([0.0, 0.0, mm]) for f in k.faces]
        k.caixa = (k.caixa[0] + np.array([0.0, 0.0, mm]), k.caixa[1] + np.array([0.0, 0.0, mm]))
    return mc.nos(c)


@pytest.mark.parametrize("o_que, mm, nomes", [("parafuso", 0, 4), ("aço", 0, 4), ("perfil", 0, 4), ("chapa", 12.0, 4), ("chapa", 2.0, 3),
                                             ("furo", 2.0, 3), ("espessura", 3.0, 4), ("espessura", 1.5, 4), ("espessura", 0.2, 3)])
def test_ligacao_diferente_tem_outro_nome(cena, o_que, mm, nomes):
    """O mesmo lugar tem 4,5 mm de tolerância: 2 mm são arredondamento da montagem, 12 mm são outra chapa. A espessura não tem essa
    folga: 16 e 19 mm são chapas diferentes, 12,5 e 12,7 são a mesma."""
    ts = mn.tipos(_mudar(cena, o_que, mm))
    assert len(ts) == nomes and sum(t.quantidade for t in ts) == 12


def test_cabeca_do_parafuso_do_outro_lado_e_o_mesmo_no(cena):
    c = copy.deepcopy(cena)
    for b in min(mc.nos(c), key=lambda n: tuple(n.ponto)).parafusos:
        b.p, b.d = b.p + 2 * (b.meio - b.p), -b.d
    assert _contagem(mc.nos(c)) == [(4, 0)] * 3


def _poste(x: float, graus: float):
    """Pilar W 200 × 22,5 (102 × 206) com chapa e furos em quadrado, sob uma viga que passa: só o giro do pilar muda."""
    def perfil_i(b, h, tw, tf):
        q = [(-b / 2, -h / 2), (b / 2, -h / 2), (b / 2, tf - h / 2), (tw / 2, tf - h / 2), (tw / 2, h / 2 - tf), (b / 2, h / 2 - tf)]
        return q + [(-a, -c) for a, c in q]
    z, a = np.array([0.0, 0.0, 1.0]), math.radians(graus)
    u = np.array([math.cos(a), math.sin(a), 0.0])
    E, T = np.column_stack([u, np.cross(z, u), z]), np.array([x, 0.0, 0.0])
    chapa = [(-125, -125), (125, -125), (125, 125), (-125, 125)]
    pilar = mc.Peca("P", pd.PILAR, "W 200 × 22,5", np.column_stack([z, u, np.cross(z, u)]), T, [
        vs.prisma(perfil_i(102, 206, 6.2, 8), 0, 2984, E, T, tipo=pd.PERFIL), vs.prisma(chapa, 2984, 3000, E, T, tipo=pd.CHAPA)], 0, 3000)
    tv = np.array([x - 3000.0, 0.0, 3158.5])
    viga = mc.Peca("V", pd.VIGA, "W 310 × 52,0", np.eye(3), tv, [
        vs.prisma(perfil_i(167, 317, 7.6, 13.2), 0, 6000, np.column_stack([[0, 1.0, 0], [0, 0, 1.0], [1.0, 0, 0]]), tv, tipo=pd.PERFIL)], 0, 6000)
    bs = [mc.Parafuso(np.array([x + i, j, 2984.0]), z, '3/4"', '2 1/4"', "ASTM A325", [pilar, viga]) for i in (-60, 60) for j in (-60, 60)]
    return mc.Cena(pecas=[pilar, viga], parafusos=bs)


def test_pilar_girado_sob_a_viga_e_outro_no():
    """Alma do pilar paralela à viga ou atravessada: outra ligação, ainda que chapa e furos coincidam; meia-volta não muda."""
    nos = [n for k, g in enumerate((0.0, 90.0, 180.0)) for n in mc.nos(_poste(20000.0 * k, g))]
    assert [n.tipo for n in nos] == [mc.NO_POSTE] * 3
    assert [t.quantidade for t in mn.tipos(nos)] == [2, 1]


def test_base_com_a_placa_mais_grossa_e_outra(cena):
    c = copy.deepcopy(cena)
    k = min((k for k in c.pilares[0].corpos if k.tipo == pd.CHAPA), key=lambda k: k.caixa[0][2])
    alto = k.caixa[1][2]
    k.faces = [np.where((np.arange(3) == 2) & (np.abs(f - alto) < 0.1), f + 6.5, f) for f in k.faces]           # 25 → 31,5 mm
    k.caixa = (k.caixa[0], k.caixa[1] + np.array([0.0, 0.0, 6.5]))
    assert Counter(b.numero for b in mb.bases(cena)) == {1: 6}
    assert sorted(Counter(b.numero for b in mb.bases(c)).values()) == [1, 5]


@pytest.fixture(scope="module")
def viga_em_viga():
    """O galpão com uma viga secundária W 200 na longitudinal, apoiada nas vigas dos eixos 1, 2 e 3."""
    p, e = galpao(contraventado=False)
    c = next(x for x in e.pavimentos if x.nome == "Cobertura")
    c.vigas.append(el.Viga(nome="V9", pontos=[(0.0, 2.5), (12.0, 2.5)], perfil="W 200 × 15,0", apoios=[v.id for v in c.vigas]))
    return mc.montar(e, fb.fabricacao(e, p.criterios), fb.regras(e, p.criterios))


def test_viga_em_viga_girada_e_espelhada(viga_em_viga):
    nos = [n for n in mc.nos(viga_em_viga) if n.tipo == mc.NA_VIGA]
    assert nos
    um = _contagem(nos)
    girada = [n for n in mc.nos(_levada(viga_em_viga, _giro(33.0), (90000.0, 0.0, 0.0))) if n.tipo == mc.NA_VIGA]
    assert _contagem(nos + girada) == [(2 * q, 2 * e) for q, e in um]
    espelhada = [n for n in mc.nos(_levada(viga_em_viga, ESPELHO, (-90000.0, 0.0, 0.0))) if n.tipo == mc.NA_VIGA]
    assert len(mn.tipos(nos + espelhada)) == len(um)


def test_elevacao_tem_o_no_da_viga_que_chega_noutra(viga_em_viga):
    """O apoio está atravessado e não é peça da elevação; o nó fica na ponta da viga desenhada e leva o nome. Longe do plano, não."""
    n = next(n for n in mc.nos(viga_em_viga) if n.tipo == mc.NA_VIGA)
    v = n.vigas[0]
    pl = me.Plano(v.pontas[0], v.R[:, 0], [v])
    assert n.chave in {m.chave for m, _x, _z in me._nos_do_plano(viga_em_viga, pl)}
    longe = me.Plano(v.pontas[0] + 500.0 * np.cross(v.R[:, 0], (0.0, 0.0, 1.0)), v.R[:, 0], [v])
    assert not me._nos_do_plano(viga_em_viga, longe)


def test_numeros_continuam_depois_dos_detalhes_das_torres(cena):
    """Com duas torres de escada («DETALHE 01» e «02»), o primeiro nó é o DET. 03: o número não se repete na obra."""
    assert [t.nome for t in mn.tipos(mc.nos(cena), 3)] == ["DET. 03", "DET. 04", "DET. 05"]
    assert mn.juntos(["DET. 29", "DET. 08"]) == "DET. 08/29"


# --- os desenhos ------------------------------------------------------------------------------------------------------
def test_detalhe_diz_o_nome_e_quantas_vezes_se_repete(desenhos):
    for k in (1, 2, 3):
        assert f"DET. {k:02d} (4X)" in _textos(desenhos[f"Detalhe {k:02d}"])
    assert "DETALHE BASE 01 (6X)" in [t for d in desenhos.values() for t in _textos(d)]


def test_cada_no_leva_o_nome_na_planta(desenhos):
    """Seis nós por nível: três com a chamada do detalhe e os outros três com a etiqueta."""
    ts = _textos(desenhos["Planta de montagem das vigas - Mezanino"])
    assert sorted(t for t in ts if re.fullmatch(r"DET\. \d+", t)) == ["DET. 01", "DET. 02", "DET. 03"]
    assert sorted(t for t in ts if "(TÍP.)" in t and t.startswith("DET. ")) == [f"DET. {k:02d} (TÍP.)" for k in (1, 2, 3)]


def test_cada_no_leva_o_nome_na_elevacao(desenhos):
    nomes = [t for t in _textos(desenhos["Elevação do eixo 1"]) if re.fullmatch(r"DET\. \d+", t)]
    assert sorted(nomes) == ["DET. 01", "DET. 01", "DET. 02", "DET. 02"]
    assert sorted(t for t in _textos(desenhos["Elevação do eixo 2"]) if re.fullmatch(r"DET\. \d+", t)) == ["DET. 03"] * 4


def test_quadro_soma_os_nos_da_obra(desenhos):
    ts = _textos(desenhos["Quadro de nós"])
    assert "TOTAL 12 NÓS" in ts and "TOTAL 6" in ts
    k = ts.index("DET. 03")
    assert ts[k:k + 7] == ["DET. 03", "4", "-", "Viga em pilar", "W 310 × 52,0", "W 360 × 44,6 + 2x W 310 × 38,7", '6x ø3/4"x2.1/2" + 6x ø3/4"x2"']


def test_parafuso_desenhado_com_o_comprimento_da_lista():
    """Chapa de topo de 16 mm na mesa de 13,2: pega de 29,2 mm e 2 1/2" na lista e no desenho; a cabeça encosta na face de fora."""
    p, e = galpao(contraventado=False)
    f = fb.fabricacao(e, p.criterios)
    c = mc.montar(e, f, fb.regras(e, p.criterios))
    da_mesa = [b for b in c.parafusos if any(abs(float(p.R[:, 0] @ b.d)) > 0.9 for p in b.pecas if p.elemento == pd.VIGA)]
    assert {b.comprimento for b in da_mesa} == {x.comprimento for x in f.ligacoes if x.onde == "mesa"} == {'2 1/2"'}
    for b in da_mesa:
        a, z = mc.aperto(b.p, b.d, b.pecas)
        assert (a, z) == (pytest.approx(0.0, abs=0.1), pytest.approx(16.0 + 13.2, abs=0.1))
