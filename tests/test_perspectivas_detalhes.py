"""G.10b3: detalhes ampliados das perspectivas da estrutura (região tracejada na figura geral, a região sozinha
ampliada numa moldura tracejada com dois cantos arredondados, ligada por uma linha fina).

Oráculos: geometria analítica feita à mão em cada teste (interseção de retângulos, áreas, cotas, distâncias), sem
o código em teste.
"""
from __future__ import annotations

import math

import numpy as np
from types import SimpleNamespace

import pytest

from estructo import perspectiva as pv
from estructo.desenho import documento as dd
from estructo.desenho import perspectivas_detalhes as pd
from estructo.desenho import perspectivas_folha as pf
from estructo.geometria import poligonos as pg
from estructo.geometria.solidos import Prisma


def _caixa(ident, x0, y0, x1, y1, z0, z1, tipo="Pilar", pav="T", furos=()):
    return Prisma(ident, ident, tipo, pav, 1, ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), furos=furos, z0=z0, z1=z1)


def test_recorte_da_regiao_em_planta_e_nas_cotas():
    # laje 10 × 10 m, 0..0,2 m, com furo 1 × 1 em (4..5, 4..5); região x 3..6, y 3..6, z 0,1..5
    laje = _caixa("L", 0, 0, 10, 10, 0.0, 0.2, tipo="Laje",
                  furos=(((4, 4), (4, 5), (5, 5), (5, 4)),))
    pilar = _caixa("P", 5.5, 5.5, 5.7, 5.7, 0.2, 3.0)          # inteiro dentro em planta, cortado em z? não (3 < 5)
    fora = _caixa("F", 8, 8, 9, 9, 0.0, 3.0)
    r = pd.recortar_regiao([laje, pilar, fora], (3, 3, 0.1, 6, 6, 5.0))
    ids = {p.id: p for p in r}
    assert set(ids) == {"L", "P"}
    lc = ids["L"]
    # área = 3 × 3 − 1 × 1 = 8 m²; cotas 0,1..0,2 (o fundo cortado na caixa)
    assert pg.area(lc.contorno) - sum(pg.area(f) for f in lc.furos) == pytest.approx(8.0)
    assert (lc.z0, lc.z1) == pytest.approx((0.1, 0.2))
    assert lc.emendas == frozenset()
    assert ids["P"] == pilar                                     # dentro de tudo: o mesmo prisma
    # cortado no topo: o pilar até 3,0 numa caixa até 1,0
    alto = pd.recortar_regiao([pilar], (5, 5, 0.0, 6, 6, 1.0))[0]
    assert (alto.z0, alto.z1) == pytest.approx((0.2, 1.0))


def test_malha_entra_inteira_quando_toca():
    from estructo.geometria.solidos import SolidoMalha
    m = SolidoMalha("E", "E", "Escada", "T", 1, ((0, 0), (2, 0), (2, 2), (0, 2)), z0=0.0, z1=2.0,
                    vertices=((0, 0, 0), (2, 0, 0), (2, 2, 2), (0, 2, 2)), triangulos=((0, 1, 2), (0, 2, 3)))
    assert pd.recortar_regiao([m], (1, 1, 0, 5, 5, 5)) == [m]
    assert pd.recortar_regiao([m], (3, 3, 0, 5, 5, 5)) == []


def _predio():
    """Pilares em 0..6 × 0..4 de 0 a 3 m; reservatório (pavimento R) em cima; muro afastado; blocos sob os pilares."""
    pilares = [_caixa(f"P{i}", x, y, x + 0.2, y + 0.2, 0.0, 3.0) for i, (x, y) in
               enumerate([(0, 0), (5.8, 0), (0, 3.8), (5.8, 3.8)])]
    blocos = [_caixa(f"B{i}", x - 0.2, y - 0.2, x + 0.4, y + 0.4, -1.0, 0.0, tipo="Bloco", pav="F") for i, (x, y) in
              enumerate([(0, 0), (5.8, 0), (0, 3.8), (5.8, 3.8)])]
    res = [_caixa("R1", 2, 1, 4, 3, 3.0, 4.5, tipo="Pilar", pav="R"), _caixa("L9", 2, 1, 4, 3, 4.5, 4.62, "Laje", "R")]
    muros = [_caixa("M1", -3.0, 0.0, -2.8, 4.0, 0.0, 1.5, tipo="Muro"),
             _caixa("M2", -2.8, 3.8, 0.0, 4.0, 0.0, 1.5, tipo="Muro"),      # encosta no M1: mesmo grupo
             _caixa("M3", 20.0, 0.0, 20.2, 4.0, 2.0, 3.0, tipo="Muro")]     # longe e no alto: outro grupo
    edificio = SimpleNamespace(pavimentos=[
        SimpleNamespace(id="F", nome="Fundação", tipo="Fundação", cota=-1.0),
        SimpleNamespace(id="T", nome="Térreo", tipo="Térreo", cota=0.0),
        SimpleNamespace(id="R", nome="Reservatório superior", tipo="Cobertura", cota=3.0)])
    return edificio, pilares + blocos + res + muros


def test_regioes_do_modelo():
    e, prismas = _predio()
    rs = pd.regioes(e, prismas)
    assert [r.texto for r in rs] == ["PAREDE DE CONTENÇÃO", "PAREDE DE CONTENÇÃO", "RESERVATÓRIO SUPERIOR"]
    m12, m3, res = rs
    assert m12.alvo_ids == {"M1", "M2"} and m3.alvo_ids == {"M3"}
    # M1+M2: caixa x −3..0, y 0..4 com 1 m em volta; nasce no pé (z0 = 0 = base) → desce ao fundo dos blocos (−1)
    assert m12.caixa == pytest.approx((-4.0, -1.0, -1.0, 1.0, 5.0, 1.5))
    # M3 começa a 2 m: fica na própria cota
    assert m3.caixa == pytest.approx((19.0, -1.0, 2.0, 21.2, 5.0, 3.0))
    # reservatório: todas as peças do pavimento R (2..4 × 1..3, 3,0..4,62)
    assert res.alvo_ids == {"R1", "L9"} and res.caixa == pytest.approx((1.0, 0.0, 3.0, 5.0, 4.0, 4.62))


def test_moldura_com_dois_cantos_arredondados_continua():
    prims = pd.moldura((0.0, 0.0, 10.0, 6.0), 1.0)
    tipos = [p.tipo for p in prims]
    assert tipos == ["Polilinha", "Arco", "Polilinha", "Arco"]
    pol1, arco1, pol2, arco2 = prims

    def ponta(a, t):
        cx, cy = a.pontos[0]
        ang = a.inicio + t * a.varredura
        return (cx + a.raio * math.cos(ang), cy + a.raio * math.sin(ang))
    # cadeia fechada: fim da polilinha = começo do arco (anti-horário: o arco vai da direita para cima)
    assert ponta(arco1, 0.0) == pytest.approx(pol2.pontos[0]) and ponta(arco1, 1.0) == pytest.approx(pol1.pontos[-1])
    assert ponta(arco2, 0.0) == pytest.approx(pol1.pontos[0]) and ponta(arco2, 1.0) == pytest.approx(pol2.pontos[-1])
    # o canto superior direito e o inferior esquerdo são os arredondados; os outros dois, vivos
    assert arco1.pontos[0] == pytest.approx((9.0, 5.0)) and arco2.pontos[0] == pytest.approx((1.0, 1.0))
    assert (0.0, 6.0) in pol1.pontos and (10.0, 0.0) in pol2.pontos


def test_ligacao_do_canto_mais_perto():
    # região 0..2 × 0..2; moldura à direita 5..9 × 3..6: canto (2, 2) → ponto mais perto da moldura (5, 3)
    lig = pd.ligacao((0, 0, 2, 2), (5, 3, 9, 6))
    assert lig.tipo == "Linha" and lig.pontos == [pytest.approx((5, 3)), pytest.approx((2, 2))]


def test_lugar_livre_mais_perto():
    # área 0..100 × 0..100 mm em 1:1000 (m = mm de papel); obstáculo 0..60 × 0..100 (com 3 mm de vão até 63)
    oc = pd.Ocupacao(0.0, 0.0, 100.0, 100.0, 1000)
    oc.retangulo((0.0, 0.0, 60.0, 100.0))
    lugar = pd.posicionar(oc, 20.0, 20.0, (30.0, 50.0))
    # o mais perto do alvo à direita do obstáculo: x a partir de 64 (vão 3 + a célula da borda), centrado em y = 50
    assert lugar[0] == pytest.approx(64.0, abs=1.0) and lugar[1] + 10.0 == pytest.approx(50.0, abs=1.0)
    assert oc.livre((lugar[0], lugar[1], lugar[0] + 20.0, lugar[1] + 20.0))
    assert pd.posicionar(oc, 40.0, 20.0, (30.0, 50.0)) is None        # 40 mm não cabem em 100 − 63


def test_documento_com_detalhe_ampliado_do_reservatorio():
    from tools.exemplo_3d import projeto_exemplo
    ed = projeto_exemplo().edificios[0]
    doc = pf.documento(ed, 700.0, 520.0, pv.estilo_pre_definido(pv.REFERENCIA_G10))   # referência G.10: com detalhes ampliados
    assert dd.validar(doc) == []
    figs = pf.figuras(doc)
    detalhes = [f for f in figs if f.recorte]
    assert len(figs) == 4 + len(detalhes) and detalhes
    linhas = [o.primitiva for o in doc.objetos if o.nivel == pf.NIVEL_DETALHES]
    assert any(n.numero == pf.NIVEL_DETALHES and "(tracejada)" in n.nome for n in doc.niveis)
    # cada detalhe: retângulo da região + 2 polilinhas e 2 arcos da moldura
    assert len(linhas) == 5 * len(detalhes)
    prismas = pv.prismas_da_perspectiva(ed)
    gerais = [f.caixa for f in figs if not f.recorte]
    for f in detalhes:
        pecas = pd.recortar_regiao(prismas, f.recorte)
        u0, v0, u1, v1 = pd.caixa_projetada(pecas, f.vista)
        w, h = f.caixa[2] - f.caixa[0], f.caixa[3] - f.caixa[1]
        # a imagem é a região ampliada sem distorção, por um dos fatores
        fator = w / (u1 - u0)
        assert h / (v1 - v0) == pytest.approx(fator) and min(abs(fator - k) for k in pd.FATORES) < 1e-6
        # dentro da área do documento
        c = dd.caixa(doc)
        assert c[0] - 1e-9 <= f.caixa[0] and f.caixa[2] <= c[2] + 1e-9
    # tudo cabe na área pedida (o detalhe não aumenta a folha)
    c = dd.caixa(doc)
    assert (c[2] - c[0]) * 1000 / doc.escala <= 700.0 + 1e-6 and (c[3] - c[1]) * 1000 / doc.escala <= 520.0 + 1e-6
    # desligado: nenhum
    sem = pf.documento(ed, 700.0, 520.0, pv.EstiloPerspectiva(detalhes_ampliados=0))
    assert not [f for f in pf.figuras(sem) if f.recorte] and len(gerais) == 4


def test_estilo_detalhes_validado_e_sem_novo_render():
    assert pv.EstiloPerspectiva(detalhes_ampliados=5).validar()
    assert pv.EstiloPerspectiva(detalhes_ampliados=0).validar() == []
    assert "detalhes_ampliados" not in pv.EstiloPerspectiva().para_render()


def test_bloquear_fora_e_linha_que_cruza():
    # 1:1000 e célula de 1 mm: 1 célula = 1 m do documento; mapa 10 × 10
    oc = pd.Ocupacao(0.0, 0.0, 10.0, 10.0, 1000)
    oc.bloquear_fora([(0.0, 0.0, 4.0, 10.0), (6.0, 2.0, 10.0, 5.0)])
    a = np.array(oc._img, dtype=bool)
    # livres: 4 × 10 = 40 células e 4 × 3 = 12 → ocupadas 100 − 52 = 48
    assert a.sum() == 48 and not a[0:10, 0:4].any() and not a[2:5, 6:10].any() and a[6, 7] and a[0, 5]
    oc2 = pd.Ocupacao(0.0, 0.0, 10.0, 10.0, 1000)
    oc2.retangulo((4.0, 4.0, 6.0, 6.0))
    assert oc2.cruza((0.5, 5.0), (9.5, 5.0))            # atravessa o quadrado
    assert not oc2.cruza((0.5, 8.5), (9.5, 8.5))        # passa acima dele


def test_lugar_mais_perto_que_o_filtro_aceita():
    # sem filtro, o lugar 20 × 20 mais perto de (50, 50) num mapa vazio é centrado nele (canto 40, 40); o filtro
    # recusa x < 60 e o mais perto aceito é o canto x = 60, y = 40
    oc = pd.Ocupacao(0.0, 0.0, 100.0, 100.0, 1000)
    assert pd.posicionar(oc, 20.0, 20.0, (50.0, 50.0)) == pytest.approx((40.0, 40.0))
    lugar = pd.posicionar(oc, 20.0, 20.0, (50.0, 50.0), aceita=lambda p: p[0] >= 60.0)
    assert lugar == pytest.approx((60.0, 40.0))
    assert pd.posicionar(oc, 20.0, 20.0, (50.0, 50.0), aceita=lambda p: False) is None
