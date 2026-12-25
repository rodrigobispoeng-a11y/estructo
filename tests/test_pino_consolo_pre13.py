"""PRE.13 (25/12/2026, D-2972): o pino do aparelho de apoio nos consolos do pilar pré-moldado.

Oráculo à mão, no pilar 40 × 40 com 4,60 m de `test_forma_consolo_pre16d`. Folga da viga de 2 cm (critério). Consolo CS2 reto de 20 × 25 com
o topo a 61 cm do nível: o pino fica a (2 + 25)/2 = 13,5, ou seja, 14 cm da face e a 25 − 14 = 11 cm da ponta, no meio da largura, e sobe
35 cm, de 3,99 a 4,34 m da base.
"""
import math
from dataclasses import replace

import pytest

from estructo.aplicacoes import peca_pre_moldada_desenho as pd
from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.geometria import consolo_na_peca as cp
from estructo.geometria import vista_3d_peca as v3
from estructo.modelo import FamiliaConsolo
from estructo.modelo import consolos as cs
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo.pre_moldado import sem_dados_inativos
from tests.test_forma_consolo_pre16d import (BAIXO, CIMA, DIREITA, ESQUERDA, MISULA, RETO, cotas, documento, edificio, peca_de,
                                             textos)


def pinos(doc, tipo):
    return [o.primitiva for o in doc.objetos if o.primitiva is not None and o.nivel == pd.N_PINO and o.primitiva.tipo == tipo]


def com_familia(e, **campos):
    e.familias_consolo = [replace(f, **campos) for f in e.familias_consolo]
    return e


@pytest.mark.parametrize("direcao, centro", [(DIREITA, (0.54, 0.2)), (ESQUERDA, (-0.14, 0.2)), (CIMA, (0.2, 0.54)),
                                             (BAIXO, (0.2, -0.14))])
def test_lugar_do_pino(direcao, centro):
    c, = cp.do_pilar(peca_de(edificio((RETO, direcao, 0.0, 0.61))))
    assert c.pino.centro == pytest.approx(centro) and c.pino.diametro == 0.02 and c.pino.altura == pytest.approx(0.35)


@pytest.mark.parametrize("rebaixo, altura", [(0.61, 0.35), (0.38, 0.35), (0.36, 0.33), (0.26, 0.23), (0.13, 0.10), (0.12, 0.35), (0.0, 0.35)])
def test_altura_para_abaixo_do_topo_da_viga(rebaixo, altura):
    """O topo da viga fica no nível da planta: o pino para 3 cm abaixo. Sem 10 cm para isso, a viga está acima do nível."""
    assert RETO.do_pino(0.02, rebaixo)[2] == pytest.approx(altura)


def test_posicao_digitada_e_sem_pino():
    assert replace(RETO, pino_face=0.12).do_pino(0.02, 0.61) == (0.02, 0.12, 0.35)
    assert replace(RETO, pino=0.0).do_pino(0.02, 0.61) is None
    e = com_familia(edificio((RETO, DIREITA, 0.0, 0.61)), pino=0.0)
    doc = documento(e)
    assert not any(o.nivel == pd.N_PINO for o in doc.objetos) and not any("Pino" in x for x in textos(doc))


def test_vistas_cheio_de_lado_e_de_frente_tracejado_atras():
    """Vista 1 olha de baixo da planta e a 2, da direita: o da direita aparece nas duas; o da esquerda fica atrás só na vista 2; o de cima
    da planta, só na 1."""
    for direcao, na_1, na_2 in ((DIREITA, True, True), (ESQUERDA, True, False), (CIMA, False, True), (BAIXO, True, True)):
        c, = cp.do_pilar(peca_de(edificio((RETO, direcao, 0.0, 0.61))))
        trechos = peca_de(edificio()).trechos
        assert [[x[2] for x in cp.pino_na_vista(c, trechos, eixo)] for eixo in "uv"] == [[na_1], [na_2]]
    alturas = [y for p in pinos(documento(edificio((RETO, DIREITA, 0.0, 0.61))), "Polilinha") for _x, y in p.pontos]
    assert (min(alturas), max(alturas)) == pytest.approx((3.99, 4.34))


def test_acima_do_topo_do_pilar_o_pino_aparece():
    """O pilar acaba em 4,60 e não encobre o que passa dele. Rebaixo de 12 cm: o pino vai de 4,48 a 4,83."""
    e = edificio((RETO, CIMA, 0.0, 0.0), (RETO, ESQUERDA, 0.0, 0.12))
    peca = peca_de(e)
    no_topo, abaixo = cp.do_pilar(peca)
    (a, b, visivel), = cp.pino_na_vista(no_topo, peca.trechos, "u")
    assert (a, b, visivel) == (pytest.approx(4.60), pytest.approx(4.95), True)
    partes = cp.pino_na_vista(abaixo, peca.trechos, "v")
    assert [x[2] for x in partes] == [False, True] and partes[0][1] == pytest.approx(4.60) and partes[1][1] == pytest.approx(4.83)


def test_consolo_inclinado_com_o_pino_cotado():
    cs_ = cotas(documento(edificio((RETO, math.pi / 4, 0.0, 0.61))))
    assert {"14", "11", "25", "20"} <= set(cs_)


def test_corte_com_o_pino_cotado():
    """14 + 11 no comprimento e 20 + 20 na largura do pilar; o círculo na escala do corte, o dobro da vista (1:25 em 1:50)."""
    doc = documento(edificio((RETO, DIREITA, 0.0, 0.61)))
    assert {"14", "11"} <= set(cotas(doc))
    circulo, = pinos(doc, "Círculo")
    assert circulo.raio == pytest.approx(0.01 * 2)
    assert "Pino dos consolos, Ø20 mm, 35 cm acima do topo" in " ".join(textos(doc)).replace("ø", "Ø")


@pytest.mark.parametrize("consolos", [
    ((RETO, DIREITA, 0.0, 0.61),), ((MISULA, ESQUERDA, 0.0, 0.61), (MISULA, DIREITA, 0.0, 0.61)),
    ((RETO, CIMA, 0.0, 0.61), (RETO, BAIXO, 0.0, 0.61), (RETO, DIREITA, 0.0, 0.61), (RETO, ESQUERDA, 0.0, 0.61)),
    ((RETO, DIREITA, 0.10, 0.61), (MISULA, CIMA, 0.0, 0.0)), ((RETO, math.pi / 4, 0.0, 0.61),), ((RETO, -math.pi / 4, 0.0, 0.61),),
    ((RETO, 3 * math.pi / 4, 0.0, 0.61),), ((RETO, -3 * math.pi / 4, 0.0, 0.61),),
    ((MISULA, DIREITA, 0.10, 0.61), (MISULA, CIMA, 0.10, 0.30))])
def test_nada_se_cobre(consolos):
    assert pdt.sobreposicoes(documento(edificio(*consolos))) == []


@pytest.mark.parametrize("face", [0.05, 0.14, 0.35])
@pytest.mark.parametrize("direcao", [DIREITA, CIMA, ESQUERDA, BAIXO])
def test_nada_se_cobre_com_a_posicao_digitada(direcao, face):
    assert pdt.sobreposicoes(documento(com_familia(edificio((MISULA, direcao, 0.0, 0.61)), pino_face=min(face, 0.24)))) == []


def test_consolo_no_topo_do_pilar_sobe_os_titulos():
    doc = documento(edificio((RETO, DIREITA, 0.0, 0.0)))
    titulo = next(o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == "Vista 1")
    assert min(y for _x, y in titulo.pontos) > 4.60 + 0.35


def test_vista_3d_mostra_o_pino():
    com = v3.Vista(peca_de(edificio((RETO, DIREITA, 0.0, 0.61))))
    sem = v3.Vista(peca_de(com_familia(edificio((RETO, DIREITA, 0.0, 0.61)), pino=0.0)))
    ys = [y for linha in com.pinos() for _x, y in linha]
    assert not sem.pinos() and max(ys) - min(ys) >= 0.35 * math.cos(v3.ELEVACAO) - 1e-6
    assert com.linhas() == sem.linhas()


def test_pino_diferente_separa_as_pecas_e_nao_muda_o_peso():
    a = peca_de(edificio((RETO, DIREITA, 0.0, 0.61)))
    b = peca_de(com_familia(edificio((RETO, DIREITA, 0.0, 0.61)), pino=0.025))
    assert a.forma != b.forma and a.peso == b.peso and len(pc.grupos([a, b])) == 2


@pytest.mark.parametrize("campos", [{"pino": -0.01}, {"pino_altura": 0.0}, {"pino_face": 0.245}, {"pino_face": 0.005},
                                    {"pino_face": -0.1}, {"pino": 0.3}, {"pino": float("nan")}])
def test_pino_que_nao_cabe(campos):
    assert cs.validar_familia(replace(RETO, **campos), "") and not cs.validar_familia(RETO, "")


def test_assinatura_do_projeto_antigo_nao_muda():
    """O processamento gravado antes do pino continua valendo; mudar o pino muda a assinatura."""
    from dataclasses import asdict
    antigo = {k: v for k, v in asdict(FamiliaConsolo("CS1", id="a")).items() if not k.startswith("pino")}
    novo = asdict(FamiliaConsolo("CS1", id="a"))
    assert sem_dados_inativos({"familias_consolo": [novo]}) == {"familias_consolo": [antigo]}
    assert sem_dados_inativos({"familias_consolo": [{**novo, "pino": 0.025}]})["familias_consolo"][0]["pino"] == 0.025


def test_assinaturas_do_detalhamento_antigo():
    """As assinaturas saem iguais às da família sem os campos do pino, e o pino mudado muda a da planta com o consolo."""
    from dataclasses import asdict, make_dataclass

    from estructo import processamento as pr
    e = edificio((RETO, DIREITA, 0.0, 0.61))
    novas = pr.assinaturas(e), pr.assinatura_do_detalhamento(e)
    familias = e.familias_consolo
    antigos = [{k: v for k, v in asdict(f).items() if not k.startswith("pino")} for f in familias]
    antiga = make_dataclass("FamiliaAntiga", [(k, type(v)) for k, v in antigos[0].items()])
    e.familias_consolo = [antiga(**x) for x in antigos]
    assert (pr.assinaturas(e), pr.assinatura_do_detalhamento(e)) == novas
    e.familias_consolo = [replace(f, pino=0.016) for f in familias]
    assert pr.assinaturas(e) != novas[0]


def test_tabela_nao_arredonda_o_pino(qtbot):
    """ø12,5: abrir e confirmar as duas janelas sem mexer não muda a família."""
    from estructo_ui.janelas.consolo import AUTOMATICO, JanelaConsolo, JanelaFamilias
    e = com_familia(edificio((RETO, DIREITA, 0.0, 0.61)), pino=0.0125)
    d = JanelaFamilias(e)
    qtbot.addWidget(d)
    textos_ = [d.tabela.item(0, k).text() for k in range(d.tabela.columnCount())]
    assert "1,25" in textos_ and AUTOMATICO in textos_
    assert not d.diferenca().alterados and d.barra.botao_aplicar.isEnabled()
    j = JanelaConsolo(e.pavimentos[1].consolos[0], e, e.pavimentos[1])
    qtbot.addWidget(j)
    assert j.familia() == j._original()
