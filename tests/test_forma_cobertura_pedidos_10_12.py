"""Pedidos do Eng. Rodrigo de 10/12/2026 na folha 023 (fôrma da Cobertura da OBRA-3 R02).

- face oculta da viga invertida com o traço do TQS (camada VIGAINV, ESTILO_TQS_0001: 0,7/−0,3 cm × LTSCALE 50 em 1:50
  = 7 mm de traço e 3 mm de vão no papel); o DASHED do ezdxf (1,27/0,25) saía como linha cheia no PDF;
- pilar que morre em cinza escuro no PDF (#727272, lido na entrega 021), não preto;
- título do pilar inclinado com « (INC)»; o P801 que chega sobre o P108 (mesma seção) tem o título posto em volta dos
  dois, fora do título da viga de baixo.
"""
from __future__ import annotations

import math

import ezdxf
import pytest

from estructo import planta as pl
from estructo.desenho import planta_dxf as pd
from estructo.modelo.pranchas import CriteriosPranchas, validar_criterios_pranchas


def _linha(objeto, parte):
    return pd.Traco(objeto, parte, "linha", (((0.0, 0.0), (1.0, 0.0)),))


def test_face_oculta_da_viga_com_o_traco_do_tqs():
    dxf, _rel = pd.gravar([_linha("Viga", "face"), _linha("Viga", "oculta")], unidade="cm", escala=50.0)
    camadas = {e.dxf.layer for e in dxf.modelspace()}
    tipos = {dxf.layers.get(c).dxf.linetype for c in camadas}
    assert pd.LINHA_VIGA_OCULTA in tipos
    lt = dxf.linetypes.get(pd.LINHA_VIGA_OCULTA)
    # 7 mm de traço e 3 mm de vão (padrão total 10)
    assert pd.PADRAO_VIGA_OCULTA == (10.0, 7.0, -3.0)
    assert lt is not None


def test_cor_do_pilar_que_morre_no_criterio():
    c = CriteriosPranchas()
    assert c.cor_pilar_morre_planta_pdf == "#727272"
    c.cor_pilar_morre_planta_pdf = "preto"
    assert any(campo == "cor_pilar_morre_planta_pdf" for campo, _m in validar_criterios_pranchas(c))


class _P:
    def __init__(self, nome, inclinado, estiramento):
        self.nome, self.titulo_tqs, self.inclinado, self.estiramento = nome, "", inclinado, estiramento


def test_titulo_do_pilar_inclinado_com_inc():
    assert pl.titulo_do_pilar_na_planta(_P("P801", True, (1.4, 1.0, 0.0))) == "P801 (INC)"
    assert pl.titulo_do_pilar_na_planta(_P("P108", False, None)) == "P108"


def _quadrado(x0, y0, b, h):
    return ((x0, y0), (x0 + b, y0), (x0 + b, y0 + h), (x0, y0 + h))


def test_pilar_sobre_outro_tem_o_titulo_fora_do_titulo_da_viga():
    # 1:50, k = 0,05 m por mm de papel. P108 e P801 14/40 no mesmo lugar; títulos no canto de baixo à direita.
    secao = _quadrado(0.0, 0.0, 0.14, 0.40)
    p108 = pl.Figura("a", "Pilar", "P108", (secao,), titulo="P108", dimensao="14/40", posicao_rotulo=(0.15, -0.02))
    p801 = pl.Figura("b", "Pilar", "P801", (secao,), titulo="P801 (INC)", dimensao="14/40",
                     posicao_rotulo=(0.15, -0.02))
    # V314 por baixo, título horizontal na linha y = −0,60 a partir de x = −0,2 (caixa ~ 3,2 mm × 50 = 0,16 m de alto)
    v314 = pl.Figura("v", "Viga", "V314", (_quadrado(-0.5, -0.80, 6.0, 0.10),), titulo="V314", dimensao="10/75",
                     posicao_rotulo=(-0.20, -0.75), ancora_rotulo="inicio")
    saida = {f.elemento_id: f for f in pl.afastar_titulos_de_pilares([p108, p801, v314], 50.0)}
    k = 0.05
    c108 = pl._caixa_titulo_pilar(saida["a"], saida["a"].posicao_rotulo, k)
    c801 = pl._caixa_titulo_pilar(saida["b"], saida["b"].posicao_rotulo, k)
    assert not pl._tocam(c108, c801)
    assert not pl._tocam(c801, pl._caixa_titulo_viga(v314, k))
    assert saida["b"].titulo_movido and not saida["a"].titulo_movido


def test_caixa_do_titulo_da_viga_vertical():
    # «V1 14/50» a 90°, centrado em (0; 0): comprimento (2·3,2 + 6·2,4)·0,95 mm = 19,76 mm; altura 3,2 mm, para a
    # esquerda da linha de base (normal (−1; 0))
    v = pl.Figura("v", "Viga", "V1", (), titulo="V1", dimensao="14/50", angulo_rotulo=90.0)
    x0, y0, x1, y1 = pl._caixa_titulo_viga(v, 1.0)
    assert (x0, x1) == pytest.approx((-3.2, 0.0), abs=1e-9)
    assert (y0, y1) == pytest.approx((-9.88, 9.88), abs=1e-9)


def test_viga_quase_vertical_tem_o_titulo_na_ponta_de_baixo():
    # V320 da OBRA-3 R02: a última ponta 0,6 mm à esquerda (direção geral 90,005°) → título embaixo, lido para cima
    v320 = [(2.05328042, -9.60445859), (2.05328042, -8.65445859), (2.05328042, -2.64445859), (2.05267082, -2.61945859)]
    assert pl.ponta_do_titulo(v320) == 0
    _pos, angulo, ancora = pl.rotulo_da_viga(v320)
    assert angulo == pytest.approx(90.0) and ancora == "inicio"


def test_trecho_curto_na_ponta_nao_da_o_angulo_do_titulo():
    # trecho de 2,5 cm torto na ponta de início: o ângulo sai do trecho seguinte (horizontal)
    _pos, angulo, _a = pl.rotulo_da_viga([(0.0, 0.0), (0.02, 0.015), (5.0, 0.015)])
    assert angulo == pytest.approx(math.degrees(math.atan2(0.015, 5.0)), abs=1e-6)


def test_cortes_rebatidos_do_dxf_do_tqs(tmp_path):
    """Seção rebatida sintética: viga 20 × 50 com 50 cm de laje de 10 cm de cada lado, cortada por uma linha
    horizontal em y = 3 m (topo da laje), rebatida para cima (vista à esquerda de a → b, d = +x). Os prismas são os do
    `corte_rebatido` (z0, z1 absolutos, cota 0): viga x ∈ [1,0; 1,2], z ∈ [−0,5; 0]; laje z ∈ [−0,1; 0]. Rebatida em
    torno de y = 3: z → y = 3 + z (acima do nível, à esquerda). O contorno no DXF (cm) é a seção da viga e da laje."""
    from types import SimpleNamespace

    from estructo.tqs import cortes_rebatidos_dxf as crd
    doc = ezdxf.new()
    msp = doc.modelspace()
    # laje de x = 0,5 a 1,7 (y de 290 a 300 cm), viga de 1,0 a 1,2 descendo a y = 250
    pts = [(50, 300), (170, 300), (170, 290), (120, 290), (120, 250), (100, 250), (100, 290), (50, 290), (50, 300)]
    msp.add_lwpolyline(pts, dxfattribs={"layer": "SECVIGA"})
    msp.add_lwpolyline([(400, 400), (400, 400)], dxfattribs={"layer": "SECVIGA"})   # marca de 2 pontos: fora
    caminho = tmp_path / "021-FORMAS.DXF"
    doc.saveas(caminho)
    linhas = crd._polilinhas(caminho)
    assert len(linhas) == 1
    gs = crd.grupos(linhas)
    assert len(gs) == 1

    def prisma(tipo, x0, x1, y0, y1, z0, z1):
        return SimpleNamespace(tipo=tipo, elemento_id=tipo, contorno=((x0, y0), (x1, y0), (x1, y1), (x0, y1)),
                               furos=(), z0=z0, z1=z1)
    prismas = [prisma("Viga", 1.0, 1.2, -5.0, 5.0, -0.5, 0.0), prisma("Laje", -5.0, 5.0, -5.0, 5.0, -0.1, 0.0)]
    a, b, nota = crd.linha_do_grupo(gs[0], prismas, 0.0)
    assert nota <= crd.TOLERANCIA
    assert a[1] == pytest.approx(3.0) and b[1] == pytest.approx(3.0)
    assert sorted((a[0], b[0])) == pytest.approx([0.5, 1.7])


def test_encaixe_pela_capa_antes_da_laje_cheia(tmp_path):
    """OBRA-3 R02, V306 (10/12/2026): o TQS corta a capa (5 cm) e o encaixe pelo prisma cheio da laje aceitava outra
    linha. Viga 20 × 50 em x ∈ [1,0; 1,2]; laje treliçada à direita com capa de 5 cm em toda parte e uma vigota de
    y ∈ [3,04; 3,13] (paralela ao corte). A seção do TQS pela linha y = 3,0 (capa só): (50 cm de capa). Pela laje
    desenhada (capa e nervuras) a linha é y = 3,0, com nota 0. Um grupo que o TQS traça com a laje cheia onde o
    modelo tem capa (simplificação do TQS, L304) não encaixa na laje desenhada e volta ao prisma cheio."""
    from types import SimpleNamespace

    from estructo.tqs import cortes_rebatidos_dxf as crd

    def prisma(tipo, x0, x1, y0, y1, z0, z1):
        return SimpleNamespace(tipo=tipo, elemento_id=tipo, contorno=((x0, y0), (x1, y0), (x1, y1), (x0, y1)),
                               furos=(), z0=z0, z1=z1)
    vigas = [prisma("Viga", 1.0, 1.2, -5.0, 5.0, -0.5, 0.0)]
    vista = [prisma("Laje", 1.2, 5.0, -5.0, 5.0, -0.05, 0.0), prisma("Laje", 1.2, 5.0, 3.04, 3.13, -0.2, -0.05)]
    macicas = [prisma("Laje", 1.2, 5.0, -5.0, 5.0, -0.2, 0.0)]
    capa = [[(1.0, 3.0), (1.7, 3.0), (1.7, 2.95), (1.2, 2.95), (1.2, 2.5), (1.0, 2.5), (1.0, 3.0)]]
    a, b, nota = crd.encaixe(capa, vigas, vista, macicas, 0.0)
    assert nota == pytest.approx(0.0, abs=1e-9)
    assert a[1] == pytest.approx(3.0) and b[1] == pytest.approx(3.0)
    cheia = [[(1.0, 3.0), (1.7, 3.0), (1.7, 2.8), (1.2, 2.8), (1.2, 2.5), (1.0, 2.5), (1.0, 3.0)]]
    so_capa = [prisma("Laje", 1.2, 5.0, -5.0, 5.0, -0.05, 0.0)]
    assert crd.linha_do_grupo(cheia, vigas + so_capa, 0.0) is None
    a, b, nota = crd.encaixe(cheia, vigas, so_capa, macicas, 0.0)
    assert nota <= crd.TOLERANCIA and a[1] == pytest.approx(3.0)


def test_corte_rebatido_na_laje_com_vazios_mostra_capa_e_nervuras():
    """Eng. Rodrigo, 10/12/2026: «quando o corte passa pela capa de concreto, a espessura indicada é da capa; se cruza
    nervuras, deve mostrar as nervuras». Laje 5,0 × 4,0 m com a cubeta T80 do `test_enchimentos_3d` (pegada 0,70,
    altura 0,20, capa 0,05; 6 × 4 vazios). Corte pelo meio de uma fileira de vazios: a capa (0,05) corre a laje toda e
    as nervuras (0,20) só entre os vazios, 7 delas (6 vazios na fileira); corte por uma nervura: a seção cheia."""
    from estructo import corte_rebatido as cr
    from tests.test_enchimentos_3d import _distribuida
    _h, ed, pav, laje = _distribuida()
    ys = sorted({round(v.centro[1], 4) for v in laje.nervura.vazios})
    y_vazio = ys[0]
    x0, x1 = -10.0, 10.0
    secoes = [s for s in cr.secoes_do_pavimento(ed, pav.id, (x0, y_vazio), (x1, y_vazio)) if s.tipo == "Laje"]
    alturas = sorted({round(s.z1 - s.z0, 4) for s in secoes})
    assert alturas == [0.05, 0.2]
    assert sum(1 for s in secoes if round(s.z1 - s.z0, 4) == 0.2) == 7
    assert sum(s.u1 - s.u0 for s in secoes if round(s.z1 - s.z0, 4) == 0.05) == pytest.approx(5.0)
    # entre duas fileiras de vazios (no meio da nervura): só a seção cheia, capa e nervura de ponta a ponta
    y_nervura = (ys[0] + ys[1]) / 2
    secoes = [s for s in cr.secoes_do_pavimento(ed, pav.id, (x0, y_nervura), (x1, y_nervura)) if s.tipo == "Laje"]
    assert sum(s.u1 - s.u0 for s in secoes if round(s.z1 - s.z0, 4) == 0.2) == pytest.approx(5.0)
