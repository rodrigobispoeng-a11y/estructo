"""PRE.16d (24/12/2026, D-2822): o consolo na fôrma do pilar pré-moldado: vistas, cotas, níveis e cortes.

Oráculo à mão. Pilar 40 × 40 com 4,60 m (0,60 no cálice), topo na cota 4,00; a seção no canto, de 0 a 40 cm nos dois eixos. Vista 1
de baixo da planta (posição = u) e vista 2 da direita (posição = v). Consolo a 0,61 do nível: topo a 4,60 − 0,61 = 3,99 m da base.
"""
import math

import pytest

from estructo.aplicacoes import peca_pre_moldada_desenho as pd
from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.geometria import consolo_na_peca as cp
from estructo.modelo import Consolo, FamiliaConsolo
from estructo.modelo import pecas_pre_moldadas as pc
from tests.test_peca_pre_moldada_pre4 import portico

DIREITA, CIMA, ESQUERDA, BAIXO = 0.0, math.pi / 2, math.pi, -math.pi / 2
MISULA = FamiliaConsolo("CS1")                                                      # 40 × 40 × 20/40
RETO = FamiliaConsolo("CS2", b=0.20, comprimento=0.25, h_ponta=0.34, h_misula=0.0)


def edificio(*consolos):
    """`consolos`: (família, direção, afastamento, rebaixo) no primeiro pilar."""
    _p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0))
    e.familias_consolo += [MISULA, RETO]
    for k, (f, d, a, r) in enumerate(consolos, 1):
        e.pavimentos[1].consolos.append(Consolo(f"C{k}", familia_id=f.id, hospedeiro_id=e.pilares[0].id, direcao=d,
                                                afastamento=a, rebaixo=r))
    return e


def peca_de(e):
    return next(p for p in pc.pecas(e) if p.nome == "P1")


def documento(e):
    return next(d for d in pd.documentos(e) if "P1" in d.aplicacao["pecas"])


def textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


def cotas(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Cota alinhada"]


def _vista(e, eixo):
    return cp.vista(cp.do_pilar(peca_de(e)), [(0.0, 0.0), (0.4, 0.0), (0.4, 4.6), (0.0, 4.6)], eixo)


def _caixas(linhas):
    return sorted((round(min(x for x, _s in q), 3), round(min(s for _x, s in q), 3), round(max(x for x, _s in q), 3),
                   round(max(s for _x, s in q), 3)) for q in linhas)


def test_de_lado_e_um_contorno_so_com_a_misula():
    e = edificio((MISULA, DIREITA, 0.0, 0.61))
    (contorno,), cheias, tracejadas = _vista(e, "u")
    assert not cheias and not tracejadas                       # da largura do pilar: tudo no mesmo plano
    pontos = {(round(x, 3), round(s, 3)) for x, s in contorno}
    assert pontos == {(0.0, 0.0), (0.4, 0.0), (0.4, 3.59), (0.8, 3.79), (0.8, 3.99), (0.4, 3.99), (0.4, 4.6), (0.0, 4.6)}


def test_de_frente_sai_cheio_e_atras_tracejado():
    """A vista 2 olha da direita: vê de frente o consolo da direita e, tracejado, o da esquerda. Com a largura do pilar, os lados
    ficam no contorno: sobram o topo, a quina da ponta e o fundo da mísula."""
    de_frente = _vista(edificio((MISULA, DIREITA, 0.0, 0.61)), "v")
    atras = _vista(edificio((MISULA, ESQUERDA, 0.0, 0.61)), "v")
    esperado = [(0.0, s, 0.4, s) for s in (3.59, 3.79, 3.99)]
    assert _caixas(de_frente[1]) == esperado and not de_frente[2]
    assert _caixas(atras[2]) == esperado and not atras[1]


def test_consolo_estreito_e_a_quina_do_pilar():
    """Reto de 20 cm para a esquerda, junto da face de baixo (v de 0 a 20): na vista 1 fica no plano do pilar e a quina some; junto da
    de cima (v de 20 a 40), a quina do pilar está na frente e aparece. Na vista 2, os dois ficam atrás."""
    rente = edificio((RETO, ESQUERDA, 0.10, 0.61))
    recuado = edificio((RETO, ESQUERDA, -0.10, 0.61))
    assert cp.do_pilar(peca_de(rente))[0].na_vista("v") == pytest.approx((0.0, 0.2))
    assert not _vista(rente, "u")[1]
    assert _caixas(_vista(recuado, "u")[1]) == [(0.0, 3.65, 0.0, 3.99)]
    _contornos, cheias, tracejadas = _vista(rente, "v")
    assert not cheias and _caixas([sum(tracejadas, [])]) == [(0.0, 3.65, 0.2, 3.99)]


def test_cotas_niveis_e_corte():
    """Dois retos no mesmo pilar: um para a esquerda com o topo a 4,60 − 0,26 = 4,34 m e outro para cima, a 4,60 − 0,36 = 4,24 m. As
    alturas se cruzam: um corte só, com 25 + 40 = 65 cm nos dois lados e 20 + 20 nas larguras."""
    doc = documento(edificio((RETO, ESQUERDA, 0.10, 0.26), (RETO, CIMA, -0.10, 0.36)))
    ts, cs = textos(doc), cotas(doc)
    assert {"434", "424", "460", "60"} <= set(ts)
    assert [x for x in ts if x.startswith("Corte")] == ["Corte A-A"]
    assert cs.count("65") == 2 and cs.count("25") == 2 and cs.count("20") == 4
    # na vista 1, à esquerda 60 | 340 | 34 | 26; à direita 60 | 330 | 34 | 36; e as mesmas cadeias trocadas na vista 2
    assert cs.count("34") == 4 and cs.count("26") == 2 and cs.count("36") == 2 and cs.count("340") == 2 and cs.count("330") == 2
    assert ts.count("CS2") == 4                                # uma vez em cada vista em que sai de lado e duas no corte
    assert not pdt.sobreposicoes(doc)


def test_niveis_iguais_repetem_a_letra():
    doc = documento(edificio((RETO, ESQUERDA, 0.0, 0.40), (RETO, ESQUERDA, 0.0, 2.0), (MISULA, DIREITA, 0.0, 3.0)))
    ts = textos(doc)
    assert sorted(x for x in ts if x.startswith("Corte")) == ["Corte A-A", "Corte B-B"]
    assert (ts.count("A"), ts.count("B")) == (4, 2)            # duas marcas por vista; e uma
    assert not pdt.sobreposicoes(doc)


def test_altura_da_ponta_so_com_misula():
    com, sem = documento(edificio((MISULA, DIREITA, 0.0, 0.61))), documento(edificio((RETO, DIREITA, 0.0, 0.61)))
    assert textos(com).count("20") == 1 and "20" not in textos(sem)
    assert cotas(sem).count("34") == 2                         # a cadeia da direita na vista 1 e a da vista 2, de frente


def test_pilar_circular_e_consolo_de_lado():
    """Direção de 45° num pilar redondo de 50 cm: largura e comprimento cotados ao longo do consolo."""
    e = edificio((RETO, math.pi / 4, 0.0, 0.61))
    poligono = [(0.25 * math.cos(k * math.pi / 32), 0.25 * math.sin(k * math.pi / 32)) for k in range(64)]
    for lance in e.pilares[0].lances:
        lance.poligono = list(poligono)
    doc = documento(e)
    assert {"20", "25"} <= set(cotas(doc))
    c, = cp.do_pilar(peca_de(e))
    fora = cp.em_planta(c)
    assert min(math.dist(p, (0.25, 0.25)) for p in fora) > 0.24
    for eixo in ("u", "v"):                                    # nenhuma aresta dentro do concreto do pilar
        cheias = cp.arestas(c, eixo)[0]
        assert not cheias.is_empty


def test_pilar_em_l_visto_de_baixo_e_da_direita():
    """L com a aba de pé à esquerda: na vista 1 (de baixo) a face é lisa e a quina de dentro fica atrás; na 2 (da direita) ela
    aparece. No corte, as abas cotadas: 30 + 50."""
    e = edificio()
    for lance in e.pilares[0].lances:
        lance.poligono = [(-0.4, -0.4), (0.4, -0.4), (0.4, -0.1), (-0.1, -0.1), (-0.1, 0.4), (-0.4, 0.4)]
    doc = documento(e)
    da_3d = next(o.anotacao.pontos[0][0] for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == "Vista 3D")
    em_pe = [o.nivel for o in doc.objetos if o.anotacao is None and o.primitiva is not None
             and len(o.primitiva.pontos) == 2 and abs(o.primitiva.pontos[0][1] - o.primitiva.pontos[1][1]) > 0.05
             and abs(o.primitiva.pontos[0][0] - o.primitiva.pontos[1][0]) < 1e-6 and o.nivel in (pd.N_SECAO, pd.N_AUXILIAR)
             and o.primitiva.pontos[0][0] < da_3d]                  # a vista 3D tem teste próprio (PRE.16f)
    assert em_pe.count(pd.N_SECAO) == 1 and em_pe.count(pd.N_AUXILIAR) > 5
    assert cotas(doc).count("30") == 2 and cotas(doc).count("50") == 2


def test_nome_da_familia_acompanha_o_consolo_e_nao_separa_pecas():
    e = edificio((RETO, ESQUERDA, 0.0, 0.40), (MISULA, DIREITA, 0.0, 2.0))
    peca = peca_de(e)
    assert [(c.nome, round(c.topo, 2)) for c in cp.do_pilar(peca)] == [("CS2", 4.20), ("CS1", 2.60)]
    from dataclasses import replace
    assert replace(peca, nomes_consolos=("X", "Y")).forma == peca.forma


def test_sem_consolo_a_forma_nao_muda():
    doc = documento(edificio())
    assert [x for x in textos(doc) if x.startswith("Corte")] == ["Corte A-A"]
    assert cotas(doc).count("40") == 2 and len(cotas(doc)) == 11


def test_nome_de_frente_desvia_do_furo_e_medida_curta_sai_por_fora():
    """Furo a 1,10 m do topo: o nome 20 cm abaixo do fundo do consolo cairia nele. As alturas dos dois da direita se cruzam em 8 cm."""
    doc = documento(edificio((RETO, CIMA, -0.10, 0.36), (MISULA, DIREITA, 0.0, 0.62)))
    assert pdt.sobreposicoes(doc) == []
    assert "8" in textos(doc) and "8" not in cotas(doc)


def test_consolo_acima_do_topo_sai_com_aviso():
    e = edificio((MISULA, DIREITA, 0.0, -0.20))                # topo a 4,80 m numa peça de 4,60 m
    assert "480" in textos(documento(e)) and "PRE-16" in dict(pc.avisos(e))
    assert "PRE-16" not in dict(pc.avisos(edificio((MISULA, DIREITA, 0.0, 0.61))))


def test_misula_na_face_curva():
    """Ø50 centrado em 25 cm e consolo de 40 para baixo da planta: a mísula começa na face (v = 0), 40 cm abaixo do topo, e não na raiz.
    De frente (vista 1), a largura inteira e o fundo fechado."""
    e = edificio((MISULA, BAIXO, 0.0, 2.5))
    for lance in e.pilares[0].lances:
        lance.poligono = [(0.25 * math.cos(k * math.pi / 32), 0.25 * math.sin(k * math.pi / 32)) for k in range(64)]
    c, = cp.do_pilar(peca_de(e))
    contorno = [(0.0, 0.0), (0.5, 0.0), (0.5, 4.6), (0.0, 4.6)]
    (de_lado,), _c, _t = cp.vista([c], contorno, "v")
    assert {(0.0, 1.70), (-0.4, 1.90), (-0.4, 2.10), (0.0, 2.10)} <= {(round(x, 3), round(s, 3)) for x, s in de_lado}
    _contornos, cheias, _t = cp.vista([c], contorno, "u")
    pontos = [q for linha in cheias for q in linha]
    assert min(s for _x, s in pontos) == pytest.approx(1.70, abs=1e-4)
    assert any(abs(p[1] - 1.70) < 1e-4 and abs(q[1] - 1.70) < 1e-4 and abs(abs(p[0] - q[0]) - 0.40) < 1e-4
               for linha in cheias for p, q in zip(linha, linha[1:]))
    doc = documento(e)
    assert cotas(doc).count("50") == 2 and cotas(doc).count("90") >= 2      # Ø50 e o conjunto de 40 + 50


@pytest.mark.parametrize("direcao, x", [(DIREITA, 0.4), (ESQUERDA, 0.0)])
def test_consolo_mais_largo_que_o_pilar_mostra_a_raiz(direcao, x):
    """60 cm de largura num pilar de 40: passa 10 cm de cada lado, e a aresta da raiz fica na frente do pilar."""
    largo = FamiliaConsolo("CS3", b=0.60, comprimento=0.30)
    e = edificio((largo, direcao, 0.0, 0.60))
    e.familias_consolo.append(largo)
    _contornos, cheias, tracejadas = _vista(e, "u")
    assert _caixas(cheias) == [(x, 3.6, x, 4.0)] and not tracejadas


@pytest.mark.parametrize("consolos", [
    ((MISULA, DIREITA, 0.0, 0.6), (RETO, ESQUERDA, 0.0, 0.6)),
    ((MISULA, DIREITA, 0.0, 3.6), (RETO, CIMA, 0.0, 3.7)),
    ((RETO, DIREITA, 0.10, 0.6), (RETO, DIREITA, -0.10, 0.6))], ids=["opostos", "perto do cálice", "lado a lado"])
def test_nomes_nao_se_cobrem(consolos):
    assert pdt.sobreposicoes(documento(edificio(*consolos))) == []


def test_cota_do_consolo_de_lado_fica_embaixo_do_titulo():
    doc = documento(edificio((RETO, math.radians(50), 0.0, 0.61)))
    titulo = next(o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == "Corte A-A")
    das_cotas = [p[1] for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Cota alinhada"
                 for p in o.anotacao.pontos if p[0] > titulo.pontos[0][0]]
    assert max(das_cotas) < titulo.pontos[0][1] - 0.05


def test_linha_encoberta_curta_tem_vao():
    """14 cm em 1:50 são 2,8 mm de papel, menos que um traço: dois traços e um vão, de ponta a ponta."""
    f = pd.sd._Folha(50)
    pd._linha(f, (0.0, 0.0), (0.14, 0.0), False)
    a, b = (o.primitiva.pontos for o in f.objetos)
    assert a[0] == pytest.approx((0.0, 0.0)) and b[1] == pytest.approx((0.14, 0.0)) and b[0][0] - a[1][0] > 0.02
