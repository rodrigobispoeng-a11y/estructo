"""T.7f: o pilar em L, U, T e poligonal sai na opção «só com as armaduras do TQS», com a seção lida do desenho.

Oráculo: desenhos sintéticos, com a forma dos do TQS (contorno em polilinha, um símbolo por barra, estribo e grampo postos
na seção), montados aqui em cm; as posições esperadas são as digitadas e as quantidades, a soma à mão das dos ferros.
"""
from __future__ import annotations

import json
import math
import struct

import pytest
from test_tqs_armadura_pilares import _f
from test_tqs_dwg_ferros import _dwg, _ferro, _texto

from estructo.aplicacoes import pilar_desenho as pdz
from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.colisao import colocacao as co
from estructo.desenho import relacao_ferros as rf
from estructo.pilares import armacao as ap
from estructo.tqs import armadura_pilares as tp
from estructo.tqs import so_tqs
from estructo.tqs.dwg_ferros import ler_dwg_tqs

X0, Y0 = 22.2, 148.1                     # onde a seção fica no desenho


def _insercao(x, y, camada=224):
    return struct.pack("<BBHHHH4d", 14, 0, 50, camada, 0, 0, x, y, 2.5, 2.5) + b"\0" * 8


def _poli(pontos):
    v = b"".join(struct.pack("<BBHHH2d", 20, 0, 24, 1, 0, x, y) for x, y in pontos)
    return struct.pack("<BBHHH", 19, 0, 8, 1, 0) + v + struct.pack("<BBHHH", 17, 0, 8, 1, 0)


def _peca(n, qtd, pontos, lugares, y=60.0, phi=6.3, mult=None):
    """Ferro poligonal: a cópia ao lado (em 400; y) e as da seção, em `lugares` (x, y, giro) a partir do canto dela."""
    linhas = [(400.0, y, 0.0)] + [(X0 + a, Y0 + b, g) for a, b, g in lugares]
    b = bytearray(_ferro(n, 4, qtd, len(lugares) if mult is None else mult, phi, linhas=[(x, yy) for x, yy, _g in linhas]))
    # os giros: o 3º double de cada registro de linha (76 bytes: próximo, tamanho e 68 de dados)
    p = _inicio_das_linhas(b, len(linhas))
    for k, (_x, _y, g) in enumerate(linhas):
        struct.pack_into("<d", b, p + 76 * k + 24, g)
    struct.pack_into("<d", b, 0x108, 2.5)                        # o cobrimento
    q = len(b) + 16
    b += struct.pack("<3ii", 220, -1, -1, len(pontos))
    for x, yy in pontos:
        b += struct.pack("<ii", q + 44, 36) + struct.pack("<2d", x, yy) + b"\0" * 20
        q += 44
    return bytes(b + b"\0" * 32)


def _inicio_das_linhas(b, n):
    return next(o + 4 for o in range(0x1BC, len(b)) if struct.unpack_from("<i", b, o)[0] == n
                and struct.unpack_from("<2i", b, o + 4) == (o + 4 + 76, 68))


def _reto(n, qtd, phi, reto, y=0.0):
    return _ferro(n, 0, qtd, 1, phi, reto=reto, linhas=((250.0, y),))


def _desenho(ferros, contorno, barras, titulo="P5 Lance 1", lance=1, altura=300.0, s=15.0):
    textos = b"".join(_texto(x, y, 2.0, t) for x, y, t in (
        (224.9, 0.0, str(lance - 1)), (224.9, altura, str(lance)), (7.6, altura + 20, titulo), (5.0, -20.0, "1:25")))
    c = [(X0 + x, Y0 + y) for x, y in contorno]
    faixa = _ferro(0, 5, 0, 1, 0.0, faixas=((178.8, 178.8, 0.0, s),), linhas=())
    simbolos = b"".join(_insercao(X0 + x, Y0 + y) for x, y in barras) + _insercao(300.0, 500.0)      # o da legenda, fora
    moldura = [(-4.0, -30.0), (700.0, -30.0), (700.0, 700.0), (-4.0, 700.0), (-4.0, -30.0)]
    return _dwg([*ferros, faixa], extras=textos + _poli(moldura) + 2 * _poli([*c, c[0]]) + simbolos)


def ret(w, h):
    return [(0, 0), (0, h), (w, h), (w, 0)]


# --- a L de 100 × 100, pernas de 20 (c = 2,5; 12 ø12,5; estribos 15 × 95 e 95 × 15; 1 grampo em cada perna) --------
L = [(0, 100), (0, 0), (20, 0), (20, 80), (100, 80), (100, 100)]
BARRAS_L = [(3.8, 3.8), (16.2, 3.8), (3.8, 45.0), (16.2, 45.0), (3.8, 83.8), (16.2, 83.8), (3.8, 96.2), (16.2, 96.2),
            (55.0, 83.8), (55.0, 96.2), (96.2, 83.8), (96.2, 96.2)]
FERROS_L = [_reto(1, 12, 12.5, 340.0), _peca(2, 20, ret(15, 95), [(2.5, 2.5, 0.0)]),
            _peca(3, 20, ret(95, 15), [(2.5, 82.5, 0.0)]), _peca(4, 20, [(0, 0), (15, 0)], [(2.5, 45.0, 0.0)]),
            _peca(4, 20, [(0, 0), (0, 15)], [(55.0, 82.5, 0.0)])]


def _dados(ferros, contorno, barras, **k):
    return tp.dados_do_pilar(ler_dwg_tqs(_desenho(ferros, contorno, barras, **k)), "a.DWG")


def _perto(a, b, tol=0.01):
    """Os mesmos pontos, em qualquer ordem, um para um."""
    resto = [tuple(q) for q in b]
    for p in a:
        q = min(resto, key=lambda q: math.dist(p, q), default=None)
        if q is None or math.dist(p, q) > tol:
            return False
        resto.remove(q)
    return not resto


def test_os_simbolos_das_barras_saem_do_desenho():
    des = ler_dwg_tqs(_desenho([], L, BARRAS_L[:2]))
    assert des.simbolos == [(X0 + 3.8, Y0 + 3.8, 224), (X0 + 16.2, Y0 + 3.8, 224), (300.0, 500.0, 224)]


def test_secao_em_l_com_as_barras_estribos_e_grampos_no_lugar():
    (s,) = _dados(FERROS_L, L, BARRAS_L)["secoes"]
    assert s["lance"] == 1
    assert _perto(s["contorno"], L) and _perto(s["barras"], BARRAS_L)
    assert [n for n, _p in s["estribos"]] == [2, 3]
    assert _perto(s["estribos"][0][1], [(2.5, 2.5), (2.5, 97.5), (17.5, 97.5), (17.5, 2.5)])
    assert _perto(s["estribos"][1][1], [(2.5, 82.5), (2.5, 97.5), (97.5, 97.5), (97.5, 82.5)])
    assert s["grampos"] == [[4, 2.5, 45.0, 17.5, 45.0], [4, 55.0, 82.5, 55.0, 97.5]]


def test_peca_girada_na_secao_sai_girada():
    """O grampo de 15 posto a 90° em (55; 82,5): de (55; 82,5) a (55; 97,5)."""
    (s,) = _dados([_peca(4, 20, [(0, 0), (15, 0)], [(55.0, 82.5, 90.0)])], L, BARRAS_L)["secoes"]
    assert s["grampos"] == [[4, 55.0, 82.5, 55.0, 97.5]]


def test_retangulo_continua_sem_a_secao():
    r = [(0, 0), (40, 0), (40, 20), (0, 20)]
    assert "secoes" not in _dados([], r, [(4.0, 4.0), (36.0, 4.0), (36.0, 16.0), (4.0, 16.0)])


def test_os_lances_juntos_levam_cada_um_a_sua_secao_com_os_numeros_novos():
    a = _dados(FERROS_L, L, BARRAS_L)
    outros = [_reto(1, 10, 16.0, 340.0), *(FERROS_L[1:])]
    b = _dados(outros, L, BARRAS_L[:10], titulo="P5 Lance 2", lance=2)
    d = tp.juntar_lances([a, b], {1: 300.0, 2: 300.0})
    assert [(s["lance"], len(s["barras"])) for s in d["secoes"]] == [(1, 12), (2, 10)]
    de_para = {n: m for n, m in d["partes"][1]["n"]}
    assert de_para == {1: 5, 2: 2, 3: 3, 4: 4}                                  # só a barra é outra (ø16)
    assert [n for n, _p in d["secoes"][1]["estribos"]] == [2, 3]
    c = _dados([_reto(9, 10, 16.0, 340.0), _peca(7, 20, ret(15, 95), [(2.5, 2.5, 0.0)]),
                _peca(8, 20, [(0, 0), (15, 0)], [(2.5, 45.0, 0.0)])], L, BARRAS_L[:10], titulo="P5 Lance 2", lance=2)
    (_s, s) = tp.juntar_lances([a, c], {1: 300.0, 2: 300.0})["secoes"]
    assert (s["estribos"][0][0], s["grampos"][0][0]) == (2, 4)                     # N7 e N8 do lance 2 = N2 e N4 do 1


# --- o detalhe ------------------------------------------------------------------------------------------------------
def _armar(dados, b, h, niveis=("L1",)):
    lances = [ap.LanceArmacao(n, 3.0 * i, 3.0 * i + 3.0, b, h, 4, 12.5, 6.3, 0.15, arranjo=(2, 2)) for i, n in enumerate(niveis)]
    return tp.armacao_importada(lances, ap.ArmacaoPilar(posicoes=(), traspasses_cm={}), dados, ["Fundacao", *niveis])


def _detalhe(dados, b, h, niveis=("L1",)):
    with so_tqs.coletando():
        la, arm, avisos = _armar(dados, b, h, niveis)
        docs = pdt.documentos("P5", la, arm, nivel_base="Fundacao", cobrimento=0.025, altura_max_cm=1000.0)
    return docs, la, arm, avisos


def _relacao(docs):
    q = {}
    for d in docs:
        for p in rf.posicoes(d):
            q[p.marca] = q.get(p.marca, 0) + p.quantidade * p.grupos
    return dict(sorted(q.items()))


def _na_secao(doc, escala=25):
    """(contorno, centros das barras) da seção desenhada, em cm da obra a partir do canto dela."""
    conts = [o.primitiva.pontos for o in doc.objetos if o.primitiva is not None and o.nivel == pdt.N_PILAR]
    c = conts[0]
    x0, y0 = min(p[0] for p in c), min(p[1] for p in c)
    k = 100.0 * escala / doc.escala                                # m do desenho → cm da obra na escala da seção
    cs = [o.primitiva.pontos[0] for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Círculo"
          and o.nivel == pdt.N_BARRA_CORTE]
    barras = [((x - x0) * k, (y - y0) * k) for x, y in cs]
    larg, alt = ((max(p[i] for p in c) - min(p[i] for p in c)) * k for i in (0, 1))
    return [((x - x0) * k, (y - y0) * k) for x, y in c[:-1]], [p for p in barras if 0 < p[0] < larg and 0 < p[1] < alt]


def test_detalhe_da_l_com_as_quantidades_e_as_barras_do_desenho():
    """12 barras, 20 camadas: 20 N2, 20 N3 e 2 × 20 N4."""
    docs, la, arm, avisos = _detalhe(_dados(FERROS_L, L, BARRAS_L), 1.0, 1.0)
    assert _relacao(docs) == {1: 12, 2: 20, 3: 20, 4: 40}
    assert (la[0].forma, la[0].n_barras, la[0].arranjo) == ("L", 12, None)
    assert {p.numero: p.medidas_cm for p in arm.posicoes if p.tipo == "estribo"} == {2: (15.0, 95.0), 3: (95.0, 15.0)}
    contorno, barras = _na_secao(docs[0])
    assert _perto(contorno, L)
    assert _perto(barras, BARRAS_L, tol=1.5)                       # as de face encostam no estribo, no raio do símbolo
    textos = [o.anotacao.texto for o in docs[0].objetos if getattr(o, "anotacao", None) is not None and o.anotacao.texto]
    assert "2XN4" in textos
    assert not any("TQS" in t for t in textos)
    assert not any("fora" in a or "símbolo" in a for a in avisos)


def test_grampo_soma_as_camadas_dentro_da_fundacao():
    """20 camadas no lance e 3 na fundação (45 cm a cada 15), um grampo em cada perna: 2 × 23 = 46 N4, como nos retangulares."""
    fs = [_reto(1, 12, 12.5, 340.0), _reto(5, 12, 12.5, 130.0, y=-45.0), *(
        _peca(n, 23, pts, lugares) for n, pts, lugares in (
            (2, ret(15, 95), [(2.5, 2.5, 0.0)]), (3, ret(95, 15), [(2.5, 82.5, 0.0)]),
            (4, [(0, 0), (15, 0)], [(2.5, 45.0, 0.0)]), (4, [(0, 0), (0, 15)], [(55.0, 82.5, 0.0)])))]
    d = _dados(fs, L, BARRAS_L)
    d["faixas"] = [[-45.0, 0.0, 15.0], [0.0, 300.0, 15.0]]
    docs, _la, arm, _a = _detalhe(d, 1.0, 1.0)
    assert arm.estribos_fundacao == 3 and _relacao(docs)[4] == 46
    textos = [o.anotacao.texto for o in docs[0].objetos if getattr(o, "anotacao", None) is not None and o.anotacao.texto]
    assert "2x23" in textos and "2x20" not in textos


def test_secao_composta_sem_barra_longitudinal_no_desenho_tambem_pede_a_importacao():
    d = _dados(FERROS_L[1:], L, BARRAS_L)
    d.pop("secoes", None)
    lances = [ap.LanceArmacao("L1", 0.0, 3.0, 1.0, 1.0, 4, 12.5, 6.3, 0.15, arranjo=(2, 2), forma="L")]
    with so_tqs.coletando(), pytest.raises(so_tqs.ErroSoTQS, match="importe de novo"):
        tp.armacao_importada(lances, ap.ArmacaoPilar(posicoes=(), traspasses_cm={}), d, ["F", "L1"])


def test_detalhe_da_u_com_dois_estribos_iguais_nas_abas():
    """U 100 × 200: abas de 95 × 15 («2 ×» na mesma posição) e alma de 15 × 195. 20 camadas: 40 N2 e 20 N3; as duas abas são
    dois estribos fechados, não dois em U."""
    u = [(0, 200), (0, 180), (80, 180), (80, 20), (0, 20), (0, 0), (100, 0), (100, 200)]
    barras = [(x, y) for y in (3.8, 16.2, 183.8, 196.2) for x in (3.8, 45.0, 83.8, 96.2)] + [(83.8, 100.0), (96.2, 100.0)]
    fs = [_reto(1, 18, 12.5, 340.0), _peca(2, 20, ret(95, 15), [(2.5, 2.5, 0.0), (2.5, 182.5, 0.0)]),
          _peca(3, 20, ret(15, 195), [(82.5, 2.5, 0.0)]), _peca(4, 20, [(0, 0), (15, 0)], [(82.5, 100.0, 0.0)]),
          _peca(4, 20, [(0, 0), (0, 15)], [(45.0, 2.5, 0.0), (45.0, 182.5, 0.0)])]
    docs, la, arm, _a = _detalhe(_dados(fs, u, barras), 1.0, 2.0)
    assert la[0].forma == "U" and not any(p.aberto for p in arm.posicoes)
    assert _relacao(docs) == {1: 18, 2: 40, 3: 20, 4: 60}
    contorno, achadas = _na_secao(docs[0])
    assert _perto(contorno, u) and _perto(achadas, barras, tol=1.5)
    est = next(o.ferro for o in docs[0].objetos if getattr(o, "ferro", None) is not None and o.ferro.marca == 3)
    assert est.faixa[-1] == 20
    textos = [o.anotacao.texto for o in docs[0].objetos if getattr(o, "anotacao", None) is not None and o.anotacao.texto]
    assert "2XN2" in textos and "N3" in textos                     # por camada: 2 nas abas e 1 na alma


def test_l_de_pernas_iguais_com_um_numero_so():
    """Os dois estribos da L (15 × 95 e 95 × 15) na mesma posição N2, 20 em cada perna: 40 estribos em 20 camadas, «2XN2»."""
    fs = [FERROS_L[0], *(_peca(2, 20, p, [q]) for p, q in ((ret(15, 95), (2.5, 2.5, 0.0)), (ret(95, 15), (2.5, 82.5, 0.0)))),
          *(_peca(3, 20, p, [q]) for p, q in (([(0, 0), (15, 0)], (2.5, 45.0, 0.0)), ([(0, 0), (0, 15)], (55.0, 82.5, 0.0))))]
    docs, _la, _arm, _a = _detalhe(_dados(fs, L, BARRAS_L), 1.0, 1.0)
    assert _relacao(docs) == {1: 12, 2: 40, 3: 40}
    textos = [o.anotacao.texto for o in docs[0].objetos if getattr(o, "anotacao", None) is not None and o.anotacao.texto]
    assert "2XN2" in textos and "2XN3" in textos and "20" in textos


def test_detalhe_do_t():
    t = [(0, 80), (40, 80), (40, 0), (60, 0), (60, 80), (100, 80), (100, 100), (0, 100)]
    barras = [(x, y) for x in (3.8, 43.8, 56.2, 96.2) for y in (83.8, 96.2)] + [(43.8, 3.8), (56.2, 3.8)]
    fs = [_reto(1, 10, 12.5, 340.0), _peca(2, 20, ret(95, 15), [(2.5, 82.5, 0.0)]), _peca(3, 20, ret(15, 95), [(42.5, 2.5, 0.0)])]
    docs, la, _arm, _a = _detalhe(_dados(fs, t, barras), 1.0, 1.0)
    assert la[0].forma == "T" and _relacao(docs) == {1: 10, 2: 20, 3: 20}
    contorno, achadas = _na_secao(docs[0])
    assert _perto(contorno, t) and _perto(achadas, barras, tol=1.5)


def test_detalhe_do_poligono_sem_nome_com_grampo_inclinado():
    """Retângulo 60 × 40 com um canto cortado a 45° (20 × 20): não é L, U nem T. O estribo é um contorno de 4 lados, e o
    grampo de (2,5; 2,5) a (47,5; 27,5) mede √(45² + 25²) = 51,5 cm."""
    c = [(0, 0), (60, 0), (60, 20), (40, 40), (0, 40)]
    barras = [(3.8, 3.8), (56.2, 3.8), (36.0, 36.2), (3.8, 36.2), (47.5, 27.5)]
    fs = [_reto(1, 5, 12.5, 340.0), _peca(2, 20, ret(35, 35), [(2.5, 2.5, 0.0)]),
          _peca(3, 20, [(0, 0), (45, 25)], [(2.5, 2.5, 0.0)])]
    docs, la, arm, _a = _detalhe(_dados(fs, c, barras), 0.6, 0.4)
    assert la[0].forma == "poligonal" and _relacao(docs) == {1: 5, 2: 20, 3: 20}
    assert next(p for p in arm.posicoes if p.numero == 3).medidas_cm == (51.5,)
    with pytest.raises(ValueError, match="seção em polígono"):                       # as barras em 3D ainda não (U.13e3e2)
        co.barras_pilar(pdz.de_dados(docs[0].aplicacao["dados"]))
    contorno, achadas = _na_secao(docs[0])
    assert _perto(contorno, c) and _perto(achadas, barras, tol=1.5)


def test_secao_que_vira_retangulo_no_lance_de_cima():
    """Lance 1 em L (12 barras, 20 + 20 estribos e 40 grampos) e lance 2 em retângulo 20 × 100 com 4 barras e 20 estribos."""
    est = _f(2, 4, 20, 6.3, 60.0, poligono=ret(15, 95))
    b = {"arquivo": "b.DWG", "avisos": [], "cobrimento": 2.5, "escala": 1.0, "niveis": [[1, 0.0], [2, 300.0]],
         "faixas": [[0.0, 300.0, 15.0]], "lances_tqs": [2, 2], "ferros": [_f(1, 0, 4, 12.5, 0.0, 300.0), est]}
    d = tp.juntar_lances([_dados(FERROS_L, L, BARRAS_L), b], {1: 300.0, 2: 300.0})
    with so_tqs.coletando():
        lances = [ap.LanceArmacao("L1", 0.0, 3.0, 1.0, 1.0, 4, 12.5, 6.3, 0.15, arranjo=(2, 2)),
                  ap.LanceArmacao("L2", 3.0, 6.0, 0.2, 1.0, 4, 12.5, 6.3, 0.15, arranjo=(2, 2))]
        la, arm, _a = tp.armacao_importada(lances, ap.ArmacaoPilar(posicoes=(), traspasses_cm={}), d, ["F", "L1", "L2"])
        docs = pdt.documentos("P5", la, arm, nivel_base="F", cobrimento=0.025, altura_max_cm=1000.0)
    assert [x.forma for x in la] == ["L", "retangular"]
    assert _relacao(docs) == {1: 12, 2: 40, 3: 20, 4: 40, 5: 4}


def test_secao_mais_alta_que_o_lance_nao_cai_sobre_a_do_vizinho():
    """A L de 100 × 100 (4 cm de papel em 1:25, mais os croquis) em três lances de 100 cm (2,9 cm em 1:35)."""
    from estructo.desenho import colisao_textos as ct
    niveis = ["01_PAV-LAZER", "TIPO-03 10", "TIPO-03 11"]                       # nomes compridos: a seção não fica sobre eles
    partes = [_dados([_reto(1, 12, 12.5, 140.0), *(_peca(n, 6, p, [q]) for n, p, q in (
        (2, ret(15, 95), (2.5, 2.5, 0.0)), (3, ret(95, 15), (2.5, 82.5, 0.0))))], L, BARRAS_L, titulo=f"P5 Lance {j}", lance=j,
        altura=100.0) for j in (1, 2, 3)]
    dados = tp.juntar_lances(partes, {j: 100.0 for j in (1, 2, 3)})
    lances = [ap.LanceArmacao(niveis[j - 1], j - 1.0, float(j), 1.0, 1.0, 4, 12.5, 6.3, 0.15, arranjo=(2, 2)) for j in (1, 2, 3)]
    with so_tqs.coletando():
        la, arm, _a = tp.armacao_importada(lances, ap.ArmacaoPilar(posicoes=(), traspasses_cm={}), dados, ["TOPO-FUND", *niveis])
        (doc,) = pdt.documentos("P5", la, arm, nivel_base="TOPO-FUND", cobrimento=0.025)
    assert ct.colisoes(doc) == []
    caixas = []
    for o in doc.objetos:
        if o.primitiva is not None and o.nivel == pdt.N_PILAR:
            xs, ys = zip(*o.primitiva.pontos)
            caixas.append((min(xs), min(ys), max(xs), max(ys)))
    assert len(caixas) == 3
    for i, a in enumerate(caixas):
        for b in caixas[i + 1:]:
            assert a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1]


def test_simbolos_a_menos_que_as_barras_avisam():
    _docs, la, _arm, avisos = _detalhe(_dados(FERROS_L, L, BARRAS_L[:11]), 1.0, 1.0)
    assert la[0].n_barras == 12 and len(la[0].barras_xy) == 11
    assert any("11 símbolos" in a and "12 barras" in a for a in avisos)


def test_a_secao_vai_e_volta_do_arquivo():
    docs, la, _arm, _a = _detalhe(_dados(FERROS_L, L, BARRAS_L), 1.0, 1.0)
    volta = pdz.de_dados(json.loads(json.dumps(docs[0].aplicacao["dados"])))["lances"][0]
    assert volta == la[0] and hash(volta) == hash(la[0])


def test_duas_l_com_a_mesma_caixa_e_outras_pernas_nao_sao_iguais():
    _docs, a, arm, _a = _detalhe(_dados(FERROS_L, L, BARRAS_L), 1.0, 1.0)
    fina = [(0, 100), (0, 0), (25, 0), (25, 80), (100, 80), (100, 100)]
    _docs, b, _arm, _a = _detalhe(_dados(FERROS_L, fina, BARRAS_L), 1.0, 1.0)
    assert pm.assinatura(a, [(0, 0)], "F", arm) != pm.assinatura(b, [(0, 0)], "F", arm)
    assert pm.assinatura(a, [(0, 0)], "F", arm) == pm.assinatura(a, [(0, 0)], "F", arm)


# --- o pilar do modelo ----------------------------------------------------------------------------------------------
def _pilar(**k):
    from estructo.modelo.elementos import LancePilar, Pilar
    from test_tqs_sapatas import _edificio
    e, _ = _edificio()
    p = next(p for p in e.pilares if p.nome == "P1")
    for c, v in k.items():
        setattr(p if c in ("forma", "angulo") else p.lances[0], c, v)
    assert isinstance(p, Pilar) and isinstance(p.lances[0], LancePilar)
    p.armadura_tqs = _dados(FERROS_L, L, BARRAS_L)
    return e, p


CANTO_CORTADO = [(0.0, 0.0), (1.0, 0.0), (1.0, 0.8), (0.8, 1.0), (0.0, 1.0)]


@pytest.mark.parametrize("campos", [
    {"forma": "Em L", "b": 1.0, "h": 1.0, "abas": [(1.0, 0.2), (1.0, 0.2)]},
    {"forma": "Poligonal", "b": 1.0, "h": 1.0, "poligono": [(x / 100.0, y / 100.0) for x, y in L]},
    {"forma": "Poligonal", "b": 1.0, "h": 1.0, "poligono": CANTO_CORTADO}])
def test_pilar_do_modelo_que_nao_e_retangulo_sai_com_a_secao_do_desenho(campos):
    e, p = _pilar(**campos)
    with so_tqs.coletando() as faltas:
        (feito,), avisos = pm._armados(e, so_pilares=frozenset({p.nome}))
    assert [f.motivo for f in faltas] == [] and avisos == []
    _p, lances, arranjos, _nb, cob, _arm = feito
    assert (lances[0].forma, len(lances[0].barras_xy), arranjos[0], cob) == ("L", 12, (0, 0), 0.025)


@pytest.mark.parametrize("campos", [
    {"forma": "Em L", "b": 1.0, "h": 1.0, "abas": [(1.0, 0.2), (1.0, 0.2)]},
    {"forma": "Poligonal", "b": 1.0, "h": 1.0, "poligono": CANTO_CORTADO}])
def test_sem_a_secao_guardada_o_pilar_fica_fora_e_pede_a_importacao_de_novo(campos):
    """Obra importada antes desta leitura: sem saber onde estão as barras, não sai retângulo nenhum."""
    e, p = _pilar(**campos)
    del p.armadura_tqs["secoes"]
    with so_tqs.coletando() as faltas:
        feitos, _avisos = pm._armados(e, so_pilares=frozenset({p.nome}))
    assert feitos == []
    assert [(f.situacao, f.nome) for f in faltas] == [(so_tqs.FORA, p.nome)] and "importe de novo" in faltas[0].motivo


def test_secao_que_falta_num_lance_so_nao_vira_retangulo():
    a, b = _dados(FERROS_L, L, BARRAS_L), _dados(FERROS_L, L, BARRAS_L, titulo="P5 Lance 2", lance=2)
    del b["secoes"]
    d = tp.juntar_lances([a, b], {1: 300.0, 2: 300.0})
    lances = [ap.LanceArmacao(f"L{j}", 3.0 * j - 3.0, 3.0 * j, 1.0, 1.0, 4, 12.5, 6.3, 0.15, arranjo=(2, 2), forma="L") for j in (1, 2)]
    with so_tqs.coletando(), pytest.raises(so_tqs.ErroSoTQS, match="seção do lance L2"):
        tp.armacao_importada(lances, ap.ArmacaoPilar(posicoes=(), traspasses_cm={}), d, ["F", "L1", "L2"])


def test_pilar_em_l_sem_as_armaduras_do_tqs_continua_pedindo_o_dimensionamento():
    e, p = _pilar(forma="Em L", b=1.0, h=1.0, abas=[(1.0, 0.2), (1.0, 0.2)])
    p.armadura_tqs = None
    with pytest.raises(pm.ArmacaoNaoCoberta, match="em l"):
        pm.lances_do_pilar(e, p)
