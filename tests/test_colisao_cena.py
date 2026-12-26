"""P.4e1: cena 3D das armaduras e das colisões (`estructo.colisao.cena`). Oráculos à mão.

1. Tubo reto ø10 de 1 m com 8 lados: 2 anéis de 8 vértices + 2 centros de tampa = 18; cada vértice do anel a 5 mm do
   eixo; malha fechada (cada aresta em 2 triângulos) e volume = área do octógono × L = (8/2)·r²·sen(2π/8)·1 =
   4 · 25e-6 · 0,7071068 = 7,0710678e-5 m³ (positivo: triângulos virados para fora).
2. Barra em L ø10 CA-50, (0,0,0) → (1,0,0) → (1,1,0): pino 5ø = 50 mm (NBR 6118:2023 Tabela 9.1, ø < 20), raio no
   eixo r = 25 + 5 = 30 mm, recuo 30 mm; L = 2·(1 − 0,03) + 0,03·π/2 = 1,9871239 m. Volume ≈ A·L (Pappus) com
   A = (12/2)·r²·sen(30°) = 3r² = 3·25e-6 = 7,5e-5 m² (12 lados) → 1,4903e-4 m³ (1 %).
3. Estribo fechado: tubo sem tampa, fechado, todos os vértices nos anéis.
4. Viga 20 × 50 × 400 cm ao longo de x: volume 0,4 m³; caixa (0, 0, 0)–(4, 0,2, 0,5); 12 arestas.
5. Ir para colisão no ponto (1, 2, 3) com raio 0,25: alvo (1, 2, 3), câmera a 0,75 m na direção (1, −1, 1)/√3 =
   (1,4330127; 1,5669873; 3,4330127); caixa de corte (0,75; 1,75; 2,75)–(1,25; 2,25; 3,25).
6. Ferro do documento (0, 0) → (1, 0) no plano xz com origem (2, 3, 0): barra (2, 3, 0) → (3, 3, 0) com o ID do objeto.
"""
from __future__ import annotations

import math
from collections import Counter

import numpy as np
import pytest

from estructo.colisao import barra3d as b3
from estructo.colisao import cena
from estructo.colisao import hospedeiro as hp
from estructo.colisao import ocorrencias as oc
from estructo.colisao import propostas as pr
from estructo.desenho import documento as dc
from estructo.desenho.ferro_desenho import Ferro


def _volume(m) -> float:
    v, t = m.vertices, m.triangulos
    return float(np.einsum("ij,ij->i", v[t[:, 0]], np.cross(v[t[:, 1]], v[t[:, 2]])).sum() / 6.0)


def _fechada(m) -> bool:
    arestas = Counter()
    for a, b, c in m.triangulos.tolist():
        for p, q in ((a, b), (b, c), (c, a)):
            arestas[(p, q)] += 1
    # cada aresta orientada aparece uma vez e a oposta também (variedade fechada e orientada)
    return all(n == 1 and arestas.get((q, p)) == 1 for (p, q), n in arestas.items())


def test_tubo_reto():
    b = b3.Barra3D("N1", ((0, 0, 0), (1, 0, 0)), bitola=10.0)
    m = cena.tubo(b, lados=8)
    assert len(m.vertices) == 18
    raios = np.hypot(m.vertices[:16, 1], m.vertices[:16, 2])
    assert raios == pytest.approx([0.005] * 16)
    assert _fechada(m)
    assert _volume(m) == pytest.approx(4 * 25e-6 * math.sin(2 * math.pi / 8), rel=1e-9)


def test_tubo_com_dobra_segue_o_comprimento_desenvolvido():
    b = b3.Barra3D("N2", ((0, 0, 0), (1, 0, 0), (1, 1, 0)), bitola=10.0)
    L = 2 * (1 - 0.03) + 0.03 * math.pi / 2
    assert b3.comprimento_desenvolvido(b) == pytest.approx(L)
    m = cena.tubo(b, lados=12)
    assert _fechada(m)
    assert _volume(m) == pytest.approx(3 * 25e-6 * L, rel=0.01)


def test_estribo_fechado_sem_tampa():
    e = b3.Barra3D("E1", ((0, 0, 0), (0.15, 0, 0), (0.15, 0, 0.45), (0, 0, 0.45)), bitola=5.0, aco="60A", uso="estribo",
                   fechada=True, papel="estribo")
    m = cena.tubo(e, lados=6)
    assert len(m.vertices) % 6 == 0
    assert _fechada(m)
    assert _volume(m) > 0


def test_tubo_envolvente():
    b = b3.Barra3D("N1", ((0, 0, 0), (1, 0, 0)), bitola=10.0)
    m = cena.tubo(b, lados=8, envolvente=True)
    assert np.hypot(m.vertices[0, 1], m.vertices[0, 2]) == pytest.approx(0.00575)


VIGA = hp.Prisma("V1", contorno=((0, 0), (0.2, 0), (0.2, 0.5), (0, 0.5)), comprimento=4.0,
                 eixo_u=(0, 1, 0), eixo_v=(0, 0, 1))


def test_hospedeiro():
    m = cena.malha_hospedeiro(VIGA)
    assert _fechada(m)
    assert _volume(m) == pytest.approx(0.4)
    assert m.vertices.min(axis=0) == pytest.approx([0, 0, 0])
    assert m.vertices.max(axis=0) == pytest.approx([4, 0.2, 0.5])
    assert len(m.arestas) == 12


def test_marcador_e_solidos_da_sessao():
    a = b3.Barra3D("A", ((0.05, 0.04, 0.04), (3.95, 0.04, 0.04)), bitola=10.0, elemento="V1")
    b = b3.Barra3D("B", ((0.05, 0.07, 0.04), (3.95, 0.07, 0.04)), bitola=10.0, elemento="V1")
    s = pr.SessaoColisao([a, b], [VIGA])
    sol = cena.solidos(s.barras, s.hospedeiros, s.itens)
    ids = [x.id for x in sol]
    assert ids[:3] == ["A", "B", "hosp:V1"]
    marcas = [x for x in sol if x.tipo == cena.TIPO_COLISAO]
    assert len(marcas) == len(s.itens) >= 1
    m = cena.malha_marcador((1, 2, 3), 0.03)
    assert _fechada(m) and _volume(m) == pytest.approx(4 / 3 * 0.03 ** 3)       # octaedro: (4/3)·a³
    assert m.vertices.mean(axis=0) == pytest.approx([1, 2, 3])
    assert next(x for x in sol if x.id == "hosp:V1").opacidade == cena.OPACIDADE_HOSPEDEIRO


def test_ir_para_colisao():
    o = oc.Ocorrencia("C1", "grave", ("A", "B"), (1.0, 2.0, 3.0), 0.009, 0.01, "")
    cam, caixa = cena.ir_para(o, 0.25)
    assert cam.alvo == pytest.approx((1, 2, 3))
    k = 0.75 / math.sqrt(3)
    assert cam.posicao == pytest.approx((1 + k, 2 - k, 3 + k))
    assert caixa.minimo == pytest.approx((0.75, 1.75, 2.75)) and caixa.maximo == pytest.approx((1.25, 2.25, 3.25))
    assert cena.barras_do_item(o) == ("A", "B")


def test_barras_do_documento():
    doc = dc.DocumentoDesenho(tipo="detalhe_tipico")
    o = dc.ObjetoDesenho(ferro=Ferro(pontos=[(0.0, 0.0), (1.0, 0.0)], bitola=10.0, marca=3))
    doc.objetos.append(o)
    (b,) = cena.barras_do_documento(doc, origem=(2, 3, 0), eixo_u=(1, 0, 0), eixo_v=(0, 0, 1))
    assert b.id == o.id and b.marca == 3
    assert [x for p in b.pontos for x in p] == pytest.approx([2, 3, 0, 3, 3, 0])
    doc.niveis[0].visivel = False
    assert cena.barras_do_documento(doc) == []


def _doc_com(*ferros):
    doc = dc.DocumentoDesenho(tipo="detalhe_tipico")
    for f in ferros:
        doc.objetos.append(dc.ObjetoDesenho(ferro=f))
    return doc


def test_proposta_no_plano_vira_mover_e_desfaz():
    """C2 de dois ferros ø10 paralelos com eixos a 3 cm no plano xy (livre 20 mm < 22,8 mm, NBR 6118 18.3.2.2 com
    dmáx 19 mm: 1,2 × 19 = 22,8): a proposta afasta B 3 mm em +y; no documento, `mover` de (0; 0,003) e o desfazer
    devolve o ferro. Os IDs dos objetos são sorteados: move o de ID maior (P.4d), para longe do outro."""
    from estructo.desenho import comandos_documento as cd
    doc = _doc_com(Ferro(pontos=[(0.0, 0.04), (3.9, 0.04)], marca=1), Ferro(pontos=[(0.0, 0.07), (3.9, 0.07)], marca=2))
    plano = cena.PlanoDocumento()
    barras = cena.barras_do_documento(doc)
    (o,) = oc.espacamentos(barras)
    p = pr.propor(o, barras)
    dif = cena.diferenca_no_documento(doc, plano, p)
    (e,) = dif.alterados
    cd.aplicar(doc, dif)
    movido = next(x for x in doc.objetos if x.id == e.id)
    y0 = 0.07 if movido.ferro.marca == 2 else 0.04
    y1 = y0 + (0.003 if y0 == 0.07 else -0.003)
    assert [c for q in movido.ferro.pontos for c in q] == pytest.approx([0.0, y1, 3.9, y1])
    cd.reverter(doc, dif)
    movido = next(x for x in doc.objetos if x.id == e.id)
    assert [c for q in movido.ferro.pontos for c in q] == pytest.approx([0.0, y0, 3.9, y0])


def test_proposta_fora_do_plano_e_recusada():
    from estructo.desenho import comandos_documento as cd
    doc = _doc_com(Ferro(pontos=[(0.0, 0.0), (1.0, 0.0)]))
    (b,) = cena.barras_do_documento(doc)
    p = pr.Proposta("deslocar", "subir 2 mm", ((b, pr.transladar(b, (0, 0, 0.002))),))
    with pytest.raises(cd.ComandoRecusado, match="plano"):
        cena.diferenca_no_documento(doc, cena.PlanoDocumento(), p)


def test_encurtar_no_plano_vira_editar_ferro():
    from estructo.desenho import comandos_documento as cd
    doc = _doc_com(Ferro(pontos=[(0.0, 0.0), (1.0, 0.0)]))
    (b,) = cena.barras_do_documento(doc)
    depois = b3.Barra3D(b.id, ((0.031, 0.0, 0.0), (1.0, 0.0, 0.0)), bitola=10.0)
    dif = cena.diferenca_no_documento(doc, cena.PlanoDocumento(), pr.Proposta("encurtar", "", ((b, depois),)))
    cd.aplicar(doc, dif)
    assert [c for q in doc.objetos[0].ferro.pontos for c in q] == pytest.approx([0.031, 0.0, 1.0, 0.0])
